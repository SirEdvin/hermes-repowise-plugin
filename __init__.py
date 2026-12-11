"""Hermes plugin that bridges Hermes hooks to the RepoWise hook programs for Claude Code.

All RepoWise logic lives in the installed ``repowise-augment`` and ``repowise-rewrite``
programs. This module only translates payloads in the two directions and fails open.
"""

import json
import logging
import os
import re
import shutil
import subprocess

logger = logging.getLogger(__name__)

AUGMENT = "repowise-augment"
REWRITE = "repowise-rewrite"
TIMEOUTS = {AUGMENT: 10, REWRITE: 5}
GIT_HISTORY = re.compile(r"\bgit\s+(commit|pull|merge|rebase|cherry-pick)\b")


def run_hook(program, payload):
    """Send one Claude Code payload to a hook program; return its ``hookSpecificOutput`` or ``None``."""
    try:
        proc = subprocess.run(
            [program], input=json.dumps(payload), capture_output=True, text=True,
            timeout=TIMEOUTS[program], env={**os.environ, "REPOWISE_HOOK_UPDATED_OUTPUT": "0"},
        )
    except subprocess.TimeoutExpired:
        logger.debug("%s timed out", program)
        return None
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    try:
        out = json.loads(proc.stdout).get("hookSpecificOutput")
    except (ValueError, AttributeError):
        return None
    return out if isinstance(out, dict) else None


def _local():
    return os.environ.get("TERMINAL_ENV", "local").strip().lower() in ("", "local")


def _cwd():
    from agent.runtime_cwd import resolve_agent_cwd

    return str(resolve_agent_cwd())


def _abs(path, cwd):
    return os.path.normpath(os.path.join(cwd, os.path.expanduser(path)))


def _fail_open(fn):
    def wrapper(**kwargs):
        try:
            return fn(**kwargs) if _local() else None
        except Exception as exc:  # a hook must never reach Hermes
            logger.debug("repowise hook %s failed: %s", fn.__name__, exc)
            return None

    wrapper.__name__ = fn.__name__
    return wrapper


@_fail_open
def on_pre_llm_call(session_id="", is_first_turn=False, parent_session_id="", **_):
    if not is_first_turn:
        return None
    if parent_session_id:
        payload = {"hook_event_name": "SubagentStart", "session_id": parent_session_id, "agent_id": session_id}
    else:
        payload = {"hook_event_name": "SessionStart", "source": "startup", "session_id": session_id}
    out = run_hook(AUGMENT, {**payload, "cwd": _cwd()})
    context = out and out.get("additionalContext")
    return {"context": context} if isinstance(context, str) and context else None


@_fail_open
def on_pre_tool_call(tool_name="", args=None, session_id="", **_):
    if tool_name != "terminal" or not isinstance(args, dict) or args.get("background") or args.get("pty"):
        return None
    command = args.get("command")
    if not isinstance(command, str) or not command.strip():
        return None
    out = run_hook(REWRITE, {
        "hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command},
        "cwd": args.get("workdir") or _cwd(), "session_id": session_id, "permission_mode": "bypassPermissions",
    })
    new = ((out or {}).get("updatedInput") or {}).get("command")
    return {"action": "modify", "args": {"command": new}} if isinstance(new, str) and new != command else None


# --- Translation table (design D3) ---------------------------------------------------------------

def _parse(result):
    try:
        parsed = json.loads(result)
    except (TypeError, ValueError):
        return result
    return parsed if isinstance(parsed, dict) else result


def _read(args, result, cwd):
    if not args.get("path"):
        return None
    path = _abs(args["path"], cwd)
    tool_input = {"file_path": path, **{k: args[k] for k in ("offset", "limit") if k in args}}
    r = _parse(result)
    if isinstance(r, dict) and "content" in r:
        content = r["content"]
        r = {"type": "text", "file": {
            "filePath": path, "content": content, "numLines": len(content.splitlines()),
            "startLine": args.get("offset", 1), "totalLines": r.get("total_lines", 0),
        }}
    return "Read", tool_input, r


def _search(args, result, cwd):
    if not args.get("pattern"):
        return None
    path = _abs(args.get("path") or ".", cwd)
    r = _parse(result)
    count = r.get("total_count") if isinstance(r, dict) else None
    if args.get("target") == "files":
        if isinstance(r, dict) and "files" in r:
            r = {"filenames": r["files"], "numFiles": count}
        return "Glob", {"pattern": args["pattern"], "path": path}, r
    tool_input = {"pattern": args["pattern"], "path": path}
    if args.get("file_glob"):
        tool_input["glob"] = args["file_glob"]
    if isinstance(r, dict) and r.get("files"):  # files_only output mode
        r = {"mode": "files_with_matches", "filenames": r["files"], "numFiles": count}
    elif isinstance(count, int):
        # shortcut: dense matches_text is sent as is, not as Claude Code's path:line:text rows.
        text = r.get("matches_text") or "\n".join(
            f"{m.get('path')}:{m.get('line')}:{m.get('content')}" for m in r.get("matches", []))
        r = {"mode": "content", "content": text, "numLines": count}
    return "Grep", tool_input, r


def _edit(name):
    def build(args, result, cwd):
        if not args.get("path"):  # patch mode with a multi-file patch: no single path
            return None
        tool_input = {"file_path": _abs(args["path"], cwd)}
        tool_input.update({k: args[k] for k in ("old_string", "new_string", "content") if k in args})
        return name, tool_input, _parse(result)

    return build


def _terminal(args, result, cwd):
    command = args.get("command")
    if not isinstance(command, str) or not GIT_HISTORY.search(command):
        return None
    return "Bash", {"command": command}, result


TOOLS = {"read_file": _read, "search_files": _search, "patch": _edit("Edit"),
         "write_file": _edit("Write"), "terminal": _terminal}


def translate(tool_name, args, result, cwd):
    """Return ``(claude_tool_name, tool_input, tool_response)`` or ``None`` for a tool that is not bridged."""
    args = args if isinstance(args, dict) else {}
    if tool_name.startswith("mcp__") and "repowise" in tool_name.lower():
        return tool_name, args, result
    build = TOOLS.get(tool_name)
    return build(args, result, cwd) if build else None


@_fail_open
def on_transform_tool_result(tool_name="", args=None, result=None, session_id="", status="ok",
                             error_message=None, **_):
    if not isinstance(result, str):
        return None
    failed = status == "error"
    if failed and (tool_name == "terminal" or tool_name.startswith("mcp__")):
        return None
    cwd = (args or {}).get("workdir") if tool_name == "terminal" else None
    cwd = cwd or _cwd()
    translated = translate(tool_name, args, result, cwd)
    if translated is None:
        return None
    name, tool_input, tool_response = translated
    payload = {"session_id": session_id, "cwd": cwd, "tool_name": name, "tool_input": tool_input}
    if failed:
        error = error_message or ""
        payload.update(hook_event_name="PostToolUseFailure",
                       error="File does not exist." if error.startswith("File not found:") else error)
    else:
        payload.update(hook_event_name="PostToolUse", tool_response=tool_response)
    out = run_hook(AUGMENT, payload)
    context = out and out.get("additionalContext")
    return f"{result}\n\n{context}" if isinstance(context, str) and context else None


def register(ctx):
    missing = [p for p in (AUGMENT, REWRITE) if shutil.which(p) is None]
    if missing:
        logger.warning("repowise: %s not found on PATH; hooks not registered", ", ".join(missing))
        return
    ctx.register_hook("pre_llm_call", on_pre_llm_call)
    ctx.register_hook("pre_tool_call", on_pre_tool_call)
    ctx.register_hook("transform_tool_result", on_transform_tool_result)
