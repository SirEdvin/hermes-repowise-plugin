"""Hermes plugin that bridges Hermes hooks to the RepoWise hook programs for Claude Code.

Supported local sessions get adaptive guidance and optional workspace discovery.
"""

import json
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

AUGMENT = "repowise-augment"
REWRITE = "repowise-rewrite"
TIMEOUTS = {AUGMENT: 10, REWRITE: 5}
GIT_HISTORY = re.compile(r"\bgit\s+(commit|pull|merge|rebase|cherry-pick)\b")


def run_hook(program, payload):
    """Send one Claude Code payload to a hook program; return its ``hookSpecificOutput`` or ``None``."""
    try:
        proc = subprocess.run(
            [program], input=json.dumps(payload), capture_output=True, text=True, check=False,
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
        except Exception:  # noqa: BLE001 - never expose hook exceptions or stop the host
            logger.debug("repowise hook %s failed", fn.__name__)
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


def _home():
    from hermes_constants import get_hermes_home
    return get_hermes_home()


def _interfaces():
    from agent.runtime_cwd import resolve_agent_cwd
    from hermes_sdk import hooks, middleware
    from hermes_yaml import safe_load
    from tools.registry import registry
    owner = registry.get_toolset_for_tool
    if not callable(resolve_agent_cwd) or not callable(owner):
        raise TypeError
    lifecycle = (hooks.tool.before_call, hooks.tool.started, hooks.tool.finished,
                 hooks.turn.end, hooks.session.close)
    return ({hook.name for hook in lifecycle}, {middleware.tool_request.name, middleware.llm_request.name},
            safe_load, owner)


def _unique_settings(pairs):
    options = dict(pairs)
    if len(options) != len(pairs):
        raise ValueError
    return options


def _settings():
    path = _home() / 'repowise.json'
    try:
        path.lstat()
    except FileNotFoundError:
        return {}
    if not path.is_file():
        raise ValueError
    options = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=_unique_settings)
    if (not isinstance(options, dict) or options.keys() - {'adaptive', 'workspace', 'server', 'diagnostics', 'routing'}
            or options.get('routing', 'auto') not in ('auto', 'off')
            or not isinstance(options.get('adaptive', True), bool)
            or not isinstance(options.get('diagnostics', False), bool)
            or not re.fullmatch(r'[A-Za-z0-9_-]+', options.get('server', 'repowise'))):
        raise ValueError
    if 'workspace' in options:
        root = options['workspace']
        if not isinstance(root, str) or '\0' in root or not Path(root).is_absolute():
            raise ValueError
    return options


def _supports_guidance():
    from agent.runtime_cwd import resolve_agent_cwd
    from hermes_sdk import middleware

    return callable(resolve_agent_cwd) and middleware.llm_request.name == 'llm_request'


def _guidance_request(request, api_mode, **_):
    from . import guidance

    return guidance.adapt(request, api_mode, _cwd, ())


def _discovery(ctx, server):
    from hermes_cli.config import ConfigStore
    from .onboarding import local_server, offer

    home = _home()
    store = ConfigStore.for_home(home)

    def fetch():
        if _home() != home or not local_server(store, server):
            return None
        try:
            return ctx.call_mcp(server, 'list_repos', {}, timeout=3)
        except PermissionError:
            offer(ctx, server)
            return None

    return fetch


def _policy(ctx):
    # Guidance needs no registry, inventory, or per-session result state.
    try:
        options = _settings()
    except (OSError, ValueError, TypeError, RecursionError):
        logger.warning('repowise: invalid settings')
        return None, None
    except ImportError:
        logger.warning('repowise: adaptive policy unavailable')
        return None, None
    if not options.get('adaptive', True):
        return None, None
    try:
        if not callable(getattr(ctx, 'register_middleware', None)):
            raise ValueError
        if 'workspace' not in options and not callable(getattr(ctx, 'call_mcp', None)):
            if not _supports_guidance():
                raise ValueError
            return _guidance_request, None
        hooks, middleware, load, owner = _interfaces()
        if (not callable(load) or not {'tool_request', 'llm_request'} <= middleware
                or not {'pre_tool_call', 'on_tool_start', 'post_tool_call', 'on_session_end', 'on_session_finalize'} <= hooks):
            raise ValueError
        from .adaptive import Policy
        root = Path(options['workspace']) if 'workspace' in options and options.get('routing') != 'off' else None
        server = options.get('server', 'repowise')
        policy = Policy(root, server, load, lambda: _cwd(), options.get('diagnostics', False), owner)
        if root is None and options.get('routing') != 'off' and callable(getattr(ctx, 'on_unload', None)):
            policy.fetch = _discovery(ctx, server)
            ctx.on_unload(policy.close)
        return policy.request, policy
    except Exception:  # noqa: BLE001 - optional host interfaces must not disable the bridge
        logger.warning('repowise: adaptive policy unavailable')
        return None, None


def register(ctx):
    missing = [p for p in (AUGMENT, REWRITE) if shutil.which(p) is None]
    if missing:
        logger.warning("repowise: %s not found on PATH; hooks not registered", ", ".join(missing))
        return
    if _local() and callable(getattr(ctx, 'register_cli_command', None)):
        try:
            from .onboarding import register_setup
            register_setup(ctx)
        except Exception:  # noqa: BLE001 - older hosts may lack the configuration store
            logger.warning('repowise: interactive setup unavailable')
    request, policy = _policy(ctx) if _local() else (None, None)
    if policy:
        ctx.register_middleware('tool_request', _fail_open(policy.route))
        ctx.register_hook('on_tool_start', _fail_open(policy.start))
        ctx.register_hook('post_tool_call', _fail_open(policy.finish))
        ctx.register_hook('on_session_end', _fail_open(policy.end))
        ctx.register_hook('on_session_finalize', _fail_open(policy.finalize))

    if request:
        ctx.register_middleware('llm_request', _fail_open(request))

    def startup(**kwargs):
        out = on_pre_llm_call(**kwargs)
        if out:
            from .guidance import startup as adapt_startup
            return {'context': adapt_startup(out['context'])}

    def guard(**kwargs):
        if policy and _local():
            refusal = policy.guard(**kwargs)
            if refusal:
                return refusal
        return on_pre_tool_call(**kwargs)

    ctx.register_hook("pre_llm_call", startup if request else on_pre_llm_call)
    ctx.register_hook("pre_tool_call", guard if policy else on_pre_tool_call)
    ctx.register_hook("transform_tool_result", on_transform_tool_result)
