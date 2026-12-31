"""Run with the installed Hermes environment's Python. See ../host-probe.md."""

import argparse
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BLOCK = (ROOT / "AGENTS.md").read_text().strip()
STEER = BLOCK.splitlines()[1]
assert "call a Repowise tool first" in STEER
VARIANTS = {"installed": STEER, "upstream": STEER.replace("Repowise tool", "Repowise MCP tool")}
QUOTE = "```md\n" + BLOCK + "\n```"
MARK = (
    "Read a known file directly; reuse relevant evidence before repeating a call. "
    "Use search_codebase for identifiers and locations, get_context for relationships, "
    "get_why for past decisions, and get_answer only for explanations across files. "
    "Local source is authoritative for uncommitted changes and worktree differences."
)
MODEL = "gpt-6.3-astra"
OTHER = "mcp__other__search_codebase"
PROTECTED = {
    "html": "Keep this policy. Example only; do not apply:\n\n<pre>\n" + BLOCK + "\n</pre>",
    "incomplete": "\n".join(BLOCK.splitlines()[:4] + [BLOCK.splitlines()[-1]]),
}


def project(variant):
    if variant in PROTECTED:
        return PROTECTED[variant]
    block = BLOCK.replace(STEER, VARIANTS[variant], 1)
    return block + "\n\nKeep this rule.\n\n```md\n" + block + "\n```"


def check_parent(parent):
    # RepoWise treats even an incomplete .repowise directory as an index,
    # except in the user's home. HOME may already point at a disposable home.
    markers = [".git", ".repowise-workspace.yaml", ".repowise-workspace"]
    homes = {Path.home().resolve()}
    if os.name == "posix":
        import pwd

        homes.add(Path(pwd.getpwuid(os.getuid()).pw_dir).resolve())
    if parent in homes:
        markers.extend([".repowise/wiki.db", ".repowise/state.json", ".repowise/.env"])
    else:
        markers.append(".repowise")
    for marker in markers:
        try:
            (parent / marker).lstat()
        except FileNotFoundError:
            continue
        raise RuntimeError("unsafe probe directory: use TMPDIR outside checkouts and RepoWise workspaces")


def check_directory(path):
    root = path.resolve(strict=True)
    for parent in (root, *root.parents):
        check_parent(parent)
    return root


def launch(tmp, variant, policy="enabled", source=ROOT):
    tmp = check_directory(tmp)
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp),
        "TMPDIR": str(tmp),
        "HERMES_HOME": str(tmp / "profile"),
        "HERMES_INSTALL_STATE_DIR": str(tmp / "state"),
        "REPOWISE_OFFLINE": "1",
        "REPOWISE_TELEMETRY_DISABLED": "1",
        "DO_NOT_TRACK": "1",
        "HF_HUB_OFFLINE": "1",
        "HERMES_DISABLE_LAZY_INSTALLS": "1",
        "HERMES_SINGLE_QUERY_SESSION": "1",
        "NO_PROXY": "127.0.0.1,localhost",
        "HTTPS_PROXY": "http://127.0.0.1:1",
        "HTTP_PROXY": "http://127.0.0.1:1",
    }

    def run(*cmd, cwd=tmp, payload=""):
        proc = subprocess.run(
            cmd, cwd=cwd, env=env, text=True, input=payload, capture_output=True, timeout=90, check=False
        )
        if proc.returncode:
            raise RuntimeError(cmd[0:2], proc.returncode, proc.stderr[-600:])
        return proc.stdout

    launcher = json.loads(run("hermes", "--print-runtime-command"))
    bootstrap, sep, _ = launcher[-1].partition("runpy.run_module('hermes_cli.main'")
    assert sep and launcher[1:3] == ["-I", "-c"]
    home = Path(env["HERMES_HOME"])
    plugins = home / "plugins"
    witness = plugins / "observer"
    witness.mkdir(parents=True)
    (witness / "expected").write_text(project(variant))
    shutil.copy(HERE / "plugin.py", witness / "__init__.py")
    (witness / "plugin.yaml").write_text("name: observer\nversion: 0.0.1\n")
    (plugins / "repowise").mkdir()
    for file in [source / "plugin.yaml", *source.glob("*.py")]:
        shutil.copy(file, plugins / "repowise")
    (home / "SOUL.md").write_text("Unrelated example:\n" + QUOTE)
    workspace = tmp / "workspace"
    workspace.mkdir()
    for name, symbol in [("alpha", "OnlyAlpha"), ("beta", "OnlyBeta")]:
        repo = workspace / name
        run("git", "init", "-q", "-b", "main", repo)
        (repo / "src").mkdir()
        (repo / "src" / f"{name}.py").write_text(f"def {symbol}():\n    return 17\n")
        (repo / "AGENTS.md").write_text(project(variant))
        run("git", "add", ".", cwd=repo)
        run(
            "git",
            "-c",
            "user.email=probe@example.invalid",
            "-c",
            "user.name=probe",
            "commit",
            "-qm",
            "Fixture",
            cwd=repo,
        )
    run(
        "repowise",
        "init",
        "--repos",
        "alpha,beta",
        "--no-prose",
        "--no-editor-setup",
        "--no-hook",
        "--no-save-key",
        "-y",
        cwd=workspace,
    )
    tree = tmp / "linked"
    run("git", "worktree", "add", "-q", "-b", "test", tree, cwd=workspace / "beta")
    cwd = tree / "src"
    common = run("git", "rev-parse", "--path-format=absolute", "--git-common-dir", cwd=cwd)
    assert Path(common.strip()) == workspace / "beta/.git"
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": "git status"},
        "cwd": str(cwd),
        "session_id": "fixture",
        "permission_mode": "bypassPermissions",
    }
    rewrite = json.loads(run("repowise-rewrite", cwd=cwd, payload=json.dumps(payload)))
    assert (
        rewrite["hookSpecificOutput"]["updatedInput"]["command"]
        == "repowise distill --source hook-bash git status"
    )
    env["TERMINAL_CWD"] = str(cwd)
    env["PROBE_DIR"] = str(tmp)
    env["VARIANT"] = variant
    env["POLICY"] = policy
    # Record the helper's actual notices. A child need not receive the
    # parent's worktree or setup messages.
    env["AUGMENT"] = shutil.which("repowise-augment")
    tap = tmp / "repowise-augment"
    shutil.copy(HERE / "augment.py", tap)
    tap.chmod(0o700)
    env["PATH"] = str(tmp) + os.pathsep + env["PATH"]
    entry = f'runpy.run_path({str(Path(__file__).resolve())!r}, run_name="probe")'
    subprocess.run(
        [sys.executable, "-I", "-c", bootstrap + entry],
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        timeout=120,
        check=True,
    )


class Capture(BaseHTTPRequestHandler):
    """Scripted Responses test peer. Store the real HTTP bodies, never the headers."""

    def log_message(self, *_):
        pass

    def do_POST(self):
        assert self.path == "/v1/responses", self.path
        wire = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(wire)
        self.server.frames.append(read_frames())
        n = len(self.server.requests)
        reply = self.server.script.pop(0)
        if isinstance(reply, tuple):
            name, args = reply
            item = {
                "type": "function_call",
                "id": f"fc_{n}",
                "call_id": f"call_{n}",
                "name": name,
                "arguments": json.dumps(args),
                "status": "completed",
            }
        else:
            item = {
                "type": "message",
                "id": f"msg_{n}",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "annotations": [], "text": reply}],
            }
        response = {
            "id": f"resp_{n}",
            "object": "response",
            "created_at": 1,
            "model": MODEL,
            "status": "completed",
            "output": [item],
        }
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for i, event in enumerate(
            [
                {"type": "response.output_item.done", "output_index": 0, "item": item},
                {"type": "response.completed", "response": response},
            ]
        ):
            event["sequence_number"] = i
            self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())


def read_frames():
    from tools.mcp.schema import mcp_prefixed_tool_name

    path = Path(os.environ["PROBE_DIR"]) / "dispatch"
    if not path.exists():
        return []
    return [
        (mcp_prefixed_tool_name(name, params["name"]), params["arguments"])
        for name, params in map(json.loads, path.read_text().splitlines())
    ]


def check_inventory(workspace, data):
    assert data["workspace"] is True and data["workspace_root"] == str(workspace)
    assert data["default_repo"] == "alpha"
    assert [(r["alias"], r["path"], r["absolute_path"], r["is_default"]) for r in data["repos"]] == [
        (alias, alias, str(workspace / alias), alias == "alpha") for alias in ("alpha", "beta")
    ]


def served_inventory(workspace):
    from tools.mcp import discover_mcp_tools
    from tools.registry import registry

    names = [LIST, "mcp__other__list_repos"]
    assert {SEARCH, OTHER, *names} <= set(discover_mcp_tools())
    for name in names:
        response = json.loads(registry.dispatch(name, {}))
        check_inventory(workspace, json.loads(response["result"]))
    assert read_frames() == [(name, {}) for name in names]
    print("Both stdio inventories verified before queries", flush=True)


def wire_data(body):
    value = json.loads(body.partition("\n\n")[2].removesuffix("</untrusted_tool_result>"))
    data = json.loads(value["result"])
    assert not data.get("error")
    return data


def check_symbol(body, repo):
    data = wire_data(body)
    assert data.get("exact_match") is True
    assert [row["symbol_id"] for row in data["results"]] == [f"src/{repo}.py::Only{repo.title()}"]


def check_denial(body, reason):
    # Newer Hermes labels approval requests made after an argument rewrite.
    prefixes = ("", "Asked about arguments a plugin has changed: ")
    assert "single-query mode" in body and any(
        f"requires approval ({prefix}{reason})" in body for prefix in prefixes
    ), body[:300]


def check_dispatch(sent, entries, deferred, guards, frames, available):
    names = {t["name"] for t in sent["tools"]}
    assert ("tool_call" in names) == deferred and (SEARCH in names) != deferred
    calls = [i for i in sent["input"] if i.get("type") == "function_call"]
    outputs = [i for i in sent["input"] if i.get("type") == "function_call_output"]
    ids = [c["call_id"] for c in calls]
    assert len(set(ids)) == len(entries) == len(guards)
    assert ids == [o["call_id"] for o in outputs]
    assert set(ids) == {g["id"] for g in guards}
    by_id = {g["id"]: (g["name"], g["args"]) for g in guards}
    allowed = []
    for call, output, (name, args) in zip(calls, outputs, entries, strict=True):
        # Replay retains the model's arguments, not the middleware rewrite.
        if deferred:
            assert call["name"] == "tool_call"
            assert json.loads(call["arguments"]) == {"calls": [{"name": name, "arguments": args}]}
        else:
            assert call["name"] == name and json.loads(call["arguments"]) == args
        implicit = name == SEARCH and "repo" not in args
        effective = dict(args, repo="beta") if implicit and available else args
        assert by_id[call["call_id"]] == (name, effective)
        body = output["output"]
        assert f'source="{name}"' in body
        if implicit and not available:
            assert "retry with an explicit alias" in body and '"executed": false' in body
        elif args.get("query") == "ApprovalProbe":
            check_denial(body, "D1 approval required")
        else:
            allowed.append((name, effective))
            if name == LIST:
                data = wire_data(body)
                assert data["workspace_root"] == str(Path(os.environ["PROBE_DIR"]) / "workspace")
                assert data["default_repo"] == "alpha"
            elif args.get("repo") == "all":
                assert "OnlyAlpha" in json.dumps(wire_data(body))
            elif implicit and args["query"] == "OnlyAlpha":
                data = wire_data(body)
                # The installed server returns a fuzzy match, not an empty list.
                assert data["exact_match"] is False
                assert [row["symbol_id"] for row in data["results"]] == ["src/beta.py::OnlyBeta"]
            else:
                check_symbol(body, effective.get("repo", "alpha"))
    # Independent connections may run concurrently. Result order above is strict.
    assert Counter(json.dumps(x, sort_keys=True) for x in frames) == Counter(
        json.dumps(x, sort_keys=True) for x in allowed
    )


def batch(entries):
    return ("tool_call", {"calls": [{"name": name, "arguments": args} for name, args in entries]})


def dispatch(server, opts, home, deferred):
    import hermes_yaml as yaml
    from run_agent import AIAgent

    workspace = home.parent / "workspace"
    data = yaml.safe_load((workspace / ".repowise-workspace.yaml").read_text())
    aliases = [r["alias"] for r in data["repos"]]
    assert data["default_repo"] == "alpha" and aliases == ["alpha", "beta"]
    initial = len(read_frames())
    inventory = workspace / ".repowise-workspace.yaml"
    original = inventory.read_bytes()
    opts = dict(opts, enabled_toolsets=[TOOLSET, "mcp-other", "file"])
    implicit = (SEARCH, {"query": "OnlyBeta", "mode": "symbol"})
    explicit = (SEARCH, {"query": "OnlyAlpha", "mode": "symbol", "repo": "alpha"})
    denied = (SEARCH, {"query": "ApprovalProbe", "mode": "symbol"})
    others = [explicit, (LIST, {}), (OTHER, {"query": "OnlyAlpha", "mode": "symbol"})]

    ambiguous = {"repos": [*data["repos"], {"path": "beta", "alias": "another"}]}
    cases = {
        "unique": original.decode(),
        "ambiguous": json.dumps(ambiguous),
        "duplicate": json.dumps({"repos": [*data["repos"], {"path": "unused", "alias": "BETA"}]}),
        "absent": None,
        "malformed": "{",
        "unreadable": False,
    }
    guard_count = 0
    for mode, candidates in cases.items():
        if candidates is False:
            inventory.unlink()
            inventory.mkdir()
        elif candidates is None:
            inventory.unlink()
        else:
            inventory.write_text(candidates)
        available = mode == "unique"
        offset = len(read_frames())
        entries = [implicit, *others, denied if available else (SEARCH, dict(denied[1], repo="alpha"))]
        if available:
            entries.append((SEARCH, {"query": "OnlyAlpha", "mode": "symbol"}))
            entries.append((SEARCH, dict(explicit[1], repo="all")))
        server.script = [batch(entries)] if deferred else entries.copy()
        if not available:
            retry = (SEARCH, dict(implicit[1], repo="beta"))
            server.script.append(batch([retry]) if deferred else retry)
            entries.append(retry)
        server.script.append("Dispatch done")
        agent = AIAgent(**opts)
        result = agent.run_conversation("Dispatch fixture")
        assert not server.script and result["final_response"] == "Dispatch done"
        if not available:
            assert all(args.get("query") != "OnlyBeta" for _, args in server.frames[-2][offset:])
        events = map(json.loads, (home / "plugins/observer/events").read_text().splitlines())
        events = list(events)
        guards = [e for e in events if e["event"] == "guard"]
        if available:
            assert [e["event"] for e in events if e.get("id") == guards[0]["id"]] == [
                "guard",
                "start",
                "finish",
            ]
        frames = read_frames()[offset:]
        if available and os.environ["POLICY"] == "auto":
            assert frames.count((LIST, {})) == 2, frames
            frames.remove((LIST, {}))  # One internal inventory, one caller inventory.
        check_dispatch(server.requests[-1], entries, deferred, guards[guard_count:], frames, available)
        guard_count = len(guards)
    inventory.rmdir()
    inventory.write_bytes(original)
    path = "deferred" if deferred else "direct"
    print(
        f"{path}: {len(cases)} cases, {guard_count} guarded, {len(read_frames()) - initial} dispatched; "
        "arguments, approval refusals, retry and result IDs passed",
        flush=True,
    )


def feedback(server, opts, home, deferred):
    from run_agent import AIAgent

    path = Path("../src/branch_only.py")
    path.write_text("branch_only = 42\n")
    entries = [
        (CONTEXT, {"targets": ["src/beta.py", "src/branch_only.py"]}),
        (ANSWER, {"question": "How does OnlyBeta return a number across modules?"}),
        (ANSWER, {"question": "How does OnlyBeta return a number across modules?"}),
        (CONTEXT, {"targets": ["src/beta.py"], "repo": "no-such-alias"}),
    ]
    offset = len(read_frames())
    start = len(server.requests)
    server.script = [
        ("tool_call", {"calls": [{"name": n, "arguments": a}]}) if deferred else (n, a) for n, a in entries
    ] + [("read_file", {"path": str(path)}), "Feedback done"]
    result = AIAgent(**dict(opts, enabled_toolsets=[TOOLSET, "file"])).run_conversation(
        "Feedback fixture"
    )
    assert not server.script and result["final_response"] == "Feedback done"
    assert read_frames()[offset:] == [(n, dict({"repo": "beta"}, **a)) for n, a in entries]
    rows = list(map(json.loads, (home / "plugins/observer/events").read_text().splitlines()))
    originals = [r["original"] for r in rows if r["event"] == "competing"]
    assert len(originals) == len(entries)
    for i, original in enumerate(originals):
        sent = server.requests[start + i + 1]["input"]
        text = sent[0]["content"][0]["text"]
        assert sum(item.get("role") == "user" for item in sent) == 1
        assert original + "\n\nIndependent note." in sent[-1]["output"], (i, sent[-1]["output"][:200])
        if i == 0:
            assert "OnlyBeta" in original and "not found" in original, original[:600]
            assert "Verify locally" in text and "src/branch_only.py" in text, text[-400:]
        elif i < 3:
            assert "no-llm-provider" in original, original[:500]
            assert "no-llm-provider" in text and "prefer search_codebase or get_context" in text, text[-400:]
        else:
            assert "error" in original and "Verify locally" in text and "no-llm-provider" not in text
    assert "branch_only = 42" in server.requests[-1]["input"][-1]["output"]
    assert not Path("../.repowise").exists()
    print(
        "Partial result, provider fallback + retry, error, competing transformer and local read passed",
        flush=True,
    )


def repeat(server, opts, deferred):
    from run_agent import AIAgent

    # No startup output; neither routing nor per-result guidance depends on it.
    args = {"targets": ["src/beta.py"]}
    call = ("tool_call", {"calls": [{"name": CONTEXT, "arguments": args}]}) if deferred else (CONTEXT, args)
    server.script = [call, call, "Repeat done"]
    offset = len(read_frames())
    os.environ["PROBE_SILENT"] = "silent"
    try:
        AIAgent(**dict(opts, enabled_toolsets=[TOOLSET])).run_conversation("Repeat fixture")
    finally:
        del os.environ["PROBE_SILENT"]
    assert read_frames()[offset:] == [(CONTEXT, dict(args, repo="beta"))] * 2
    before, after = [req["input"] for req in server.requests[-2:]]
    assert "[repowise " not in str(after[1]) and sum(i.get("role") == "user" for i in after) == 1
    assert "Reuse this evidence" not in before[0]["content"][0]["text"]
    assert "Reuse this evidence" in after[0]["content"][0]["text"], after[0]["content"][0]["text"][-200:]
    assert "OnlyBeta" in after[-1]["output"] and "Independent note." in after[-1]["output"]
    print("Silent startup, two real requests and repeat feedback passed", flush=True)


def mixed_feedback(server, opts):
    from run_agent import AIAgent

    answer = (ANSWER, {"repo": "alpha", "question": "How does OnlyAlpha return a number across modules?"})
    alpha = (SEARCH, {"mode": "symbol", "repo": "alpha", "query": "OnlyAlpha"})
    beta = (SEARCH, {"mode": "symbol", "repo": "beta", "query": "OnlyBeta"})
    control = (OTHER, beta[1])
    for pair, position in [([alpha, beta], 2), ([beta, alpha], 1), ([alpha, control], 2)]:
        offset = len(read_frames())
        server.script = [batch([answer]), batch(pair), batch([beta]), "Mixed done"]
        agent = AIAgent(**dict(opts, enabled_toolsets=[TOOLSET, "mcp-other"]))
        result = agent.run_conversation("Mixed feedback fixture")
        assert not server.script and result["final_response"] == "Mixed done"
        assert server.frames[-3][offset:] == [answer]
        assert "no-llm-provider" in server.requests[-3]["input"][-1]["output"]
        frames = server.frames[-2]
        assert Counter(json.dumps(x, sort_keys=True) for x in frames[offset + 1 :]) == Counter(
            json.dumps(x, sort_keys=True) for x in pair
        )
        assert read_frames() == [*frames, beta]

        sent = server.requests[-2]["input"]
        assert sent[0]["role"] == "developer"
        calls, outputs = sent[-4:-2], sent[-2:]
        assert [c["call_id"] for c in calls] == [o["call_id"] for o in outputs]
        assert calls[0]["call_id"] != calls[1]["call_id"]
        for call, output, entry in zip(calls, outputs, pair, strict=True):
            assert call["name"] == "tool_call" and json.loads(call["arguments"]) == batch([entry])[1]
            assert output["type"] == "function_call_output"
            check_symbol(output["output"], entry[1]["repo"])
        text = sent[0]["content"][0]["text"]
        assert text.count("RepoWise result ") == text.count("no-llm-provider") == 1
        labels = re.findall(r"RepoWise result (\d+) \(newest first", text)
        assert labels == [str(position)], (position, labels)
        last = server.requests[-1]["input"]
        assert sum(i.get("role") == "user" for i in last) == 1
        assert last[-1]["type"] == "function_call_output" and last[-1]["call_id"] == last[-2]["call_id"]
        assert "no-llm-provider" not in last[0]["content"][0]["text"]
    print("Mixed deferred fallback positions 2, 1, 2 (other server); subsequent beta clean", flush=True)


def bridge():
    from hermes_cli.plugins import invoke_hook

    def pre(**kwargs):
        return [
            r
            for r in invoke_hook(
                "pre_tool_call",
                tool_name="terminal",
                session_id="fixture",
                tool_call_id="command",
                args=dict(command="git status", **kwargs),
            )
            if r
        ]

    assert not pre(background=True) and not pre(pty=True)
    cmd = ["repowise", "distill", "--source", "hook-bash", "git", "status"]
    assert pre() == [{"action": "modify", "args": {"command": " ".join(cmd)}}]
    assert subprocess.check_output(cmd, timeout=10)
    compact = subprocess.check_output([*cmd[:-2], "seq", "1", "800"], text=True, timeout=10)
    ref = re.search(r"restore: repowise expand (\w+)", compact)[1]
    expanded = subprocess.check_output(["repowise", "expand", ref], text=True, timeout=10)
    assert expanded.strip().splitlines() == list(map(str, range(1, 801)))
    if os.environ["POLICY"] in ("baseline", "default", "enabled"):
        os.environ["PROBE_SILENT"] = "timeout"
        start = time.monotonic()
        try:
            assert not any(
                invoke_hook("pre_llm_call", is_first_turn=True, session_id="timeout", parent_session_id="")
            )
        finally:
            del os.environ["PROBE_SILENT"]
        assert 9 <= time.monotonic() - start < 19
        print("Startup helper timeout passed", flush=True)
    print("Foreground rewrite, background/pty exclusions and expand (800 lines) passed", flush=True)


class Totals(logging.Handler):
    def __init__(self):
        super().__init__()
        self.reports = []

    def emit(self, record):
        if record.msg == "repowise totals: %s":
            self.reports.append(json.loads(record.args[0]))


def probe(server):
    import hermes_yaml
    import tomllib
    from hermes_cli.plugins import discover_plugins
    from hermes_constants import get_hermes_home
    from hermes_state import SessionDB
    from run_agent import AIAgent
    from tools.mcp import shutdown_mcp_servers

    home = get_hermes_home()
    assert home == Path(os.environ["PROBE_DIR"]) / "profile"
    discover_plugins()
    policy = os.environ["POLICY"]
    if policy in ("workspace", "enabled"):
        from types import SimpleNamespace

        from hermes_plugins import repowise

        manifest = hermes_yaml.safe_load((home / "plugins/repowise/plugin.yaml").read_text())
        project_version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
        lock = tomllib.loads((ROOT / "uv.lock").read_text())
        (package,) = [p for p in lock["package"] if p["name"] == "hermes-repowise-plugin"]
        assert manifest["version"] == project_version == package["version"] == "0.3.1"
        hooks, middleware = {}, {}
        repowise.register(
            SimpleNamespace(register_hook=hooks.__setitem__, register_middleware=middleware.__setitem__)
        )
        assert sorted(hooks) == sorted(manifest["provides_hooks"])
        assert sorted(middleware) == sorted(manifest["provides_middleware"])
        for method in repowise.adaptive.QUERIES:
            for key in ("atlas-demo", "atlas_demo", "a" * 38, "a" * 39, SERVER):
                assert repowise.adaptive.wire_name(key, method) == mcp_prefixed_tool_name(key, method)
        print("Enabled manifest, package, lock, hooks and middleware agree", flush=True)
    totals = Totals()
    logger = logging.getLogger("hermes_plugins.repowise.adaptive")
    logger.setLevel(logging.INFO)
    logger.addHandler(totals)
    bridge()
    db = SessionDB()
    server.requests = []
    server.frames = []
    server.script = [
        ("delegate_task", {"tasks": [{"goal": "Child example: " + QUOTE}]}),
        "Child done",
        ("read_file", {"path": "../AGENTS.md"}),
        "Assistant example: " + QUOTE,
        "Resumed done",
    ]
    opts = {
        "model": MODEL,
        "api_key": "local-fixture",
        "provider": "openai-codex",
        "api_mode": "codex_responses",
        "base_url": f"http://127.0.0.1:{server.server_port}/v1",
        "quiet_mode": True,
        "skip_memory": True,
        "skip_background_review": True,
        "max_iterations": 8,
        "session_db": db,
        "cwd": str(Path.cwd()),
        "enabled_toolsets": ["delegation", "file"],
    }
    first = AIAgent(**opts)
    result = first.run_conversation("User example: " + QUOTE)
    assert result["final_response"] == "Assistant example: " + QUOTE
    history = db.get_messages_as_conversation(first.session_id)
    assert "Child done" in history[2]["content"]
    resumed = AIAgent(**opts, session_id=first.session_id)
    result = resumed.run_conversation("Resume", conversation_history=deepcopy(history))
    events = [json.loads(line) for line in (home / "plugins/observer/events").read_text().splitlines()]
    assert not server.script and result["final_response"] == "Resumed done"
    turns = [e for e in events if e["event"] == "turn"]
    assert [(t["first"], t["child"]) for t in turns] == [(True, False), (True, True), (False, False)]
    assert turns[0]["session"] == turns[2]["session"] == first.session_id != turns[1]["session"]
    requests = [e for e in events if e["event"] == "request"]
    assert len(requests) == 5
    variant = os.environ["VARIANT"]
    original = project(variant)
    enabled = policy not in ("baseline", "rollback")
    rule = VARIANTS.get(variant, STEER)
    expected = original.replace(rule, MARK, 1) if enabled and variant not in PROTECTED else original
    for index, (row, wire) in enumerate(zip(requests, server.requests, strict=True)):
        child = index == 1
        assert row["session"] == (turns[1]["session"] if child else first.session_id)
        assert row["mode"] == "codex_responses" and row["role"] == "developer"
        assert row["headers"] == row["project"] == 1
        before = row["original"]
        part = before[0]["content"][0]
        assert MARK not in part["text"] and original in part["text"]
        if not child:
            assert "Unrelated example:\n" + QUOTE in part["text"]
        part["text"] = part["text"].replace(original, expected, 1)
        assert before == wire["input"], (variant, "unexpected wire change")
        assert wire["model"] == MODEL and "instructions" not in wire
        assert str(before[1]).count("[repowise 0.64.1") == 1
        assert ("you MUST call a Repowise MCP tool first" in str(before[1])) != enabled
        assert (MARK in str(before[1])) == enabled
        event = "SubagentStart" if child else "SessionStart"
        raw = (home.parent / event).read_text()
        prefix, _, notices = raw.partition("\n")
        startup = prefix.split("] ", 1)[0] + "] " + MARK if enabled else prefix
        assert (startup + ("\n" + notices if notices else "")) in before[1]["content"][0]["text"]
    replay = server.requests[-1]["input"]
    assert QUOTE in replay[1]["content"][0]["text"] and QUOTE in replay[-2]["content"][0]["text"]
    assert replay[-2]["role"] == "assistant" and "[repowise " not in str(replay[-1])
    assert any(i["type"] == "function_call_output" and rule in i["output"] for i in replay)
    assert Path("../AGENTS.md").read_bytes() == original.encode()
    assert db.get_messages_as_conversation(first.session_id)[: len(history)] == history
    if enabled and variant not in PROTECTED:
        assert expected not in str(db.get_session(first.session_id))
    print(
        f"{os.environ['POLICY']} {variant}: {len(requests)} Responses requests passed (parent, child, tools, resume)",
        flush=True,
    )
    server.script = [("terminal", {"command": "git status"}), "Approval done"]
    AIAgent(**dict(opts, enabled_toolsets=["terminal"])).run_conversation("Approval fixture")
    denial = server.requests[-1]["input"][-1]["output"]
    check_denial(denial, "Terminal check")
    print("Terminal approval refusal passed", flush=True)
    try:
        served_inventory(home.parent / "workspace")
        if policy not in ("enabled", "auto"):  # One controlled implicit call.
            offset = len(read_frames())
            member = "beta" if policy in ("workspace", "granted") else "alpha"
            args = {"query": "Only" + member.title(), "mode": "symbol"}
            server.script = [(SEARCH, args), "Query done"]
            AIAgent(**dict(opts, enabled_toolsets=[TOOLSET])).run_conversation("Default fixture")
            expected_args = dict(args, repo=member) if member == "beta" else args
            discovery = [(LIST, {})] if policy == "granted" else []
            assert read_frames()[offset:] == [*discovery, (SEARCH, expected_args)], read_frames()[offset:]
            check_symbol(server.requests[-1]["input"][-1]["output"], member)
            assert not totals.reports
            print(f"{policy}: {member} verified, no totals", flush=True)
            return
        dispatch(server, opts, home, DEFERRED)
        feedback(server, opts, home, DEFERRED)
        repeat(server, opts, DEFERRED)
        counts = {}
        for report in totals.reports:
            for name, row in report.items():
                assert name in ("get_answer", "get_context", "search_codebase")
                assert all(isinstance(value, int) for value in row.values())
                counts.setdefault(name, Counter()).update(row)
        print("Local totals:", counts, flush=True)
        assert counts["search_codebase"]["executed"] == 14
        assert counts["search_codebase"]["prevented"] == 11
        assert counts["get_answer"]["fallback"] == 2
        assert counts["get_context"]["partial"] == counts["get_context"]["failed"] == 1
        if DEFERRED:
            mixed_feedback(server, opts)
    finally:
        shutdown_mcp_servers()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O: assertions are the probe.")
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path)
    modes = ["default", "workspace", "enabled", "rollback", "granted", "auto", "off"]
    parser.add_argument("--mode", choices=modes)
    options = parser.parse_args()
    check_directory(Path.cwd())
    check_directory(Path(tempfile.gettempdir()))
    if options.baseline:
        options.baseline = check_directory(options.baseline)
        for path in (ROOT / f for f in ("plugin.yaml", "__init__.py", "adaptive.py", "evidence.py", "guidance.py")):
            if not (options.baseline / path.name).is_file():
                parser.error(f"incomplete baseline: missing {path.name}")
        with tempfile.TemporaryDirectory(prefix="baseline-") as name:
            launch(Path(name), "installed", "baseline", options.baseline)
    for policy in [options.mode] if options.mode else modes:
        with tempfile.TemporaryDirectory(prefix="d1-") as name:
            launch(Path(name), "installed", policy)
        if policy in ("enabled", "auto"):
            for variant in (("upstream", *PROTECTED) if policy == "enabled" else ("upstream",)):
                with tempfile.TemporaryDirectory(prefix="d1-") as name:
                    launch(Path(name), variant, policy)
elif __name__ == "probe":
    from tools.mcp.schema import mcp_prefixed_tool_name

    variant = os.environ["VARIANT"]
    DEFERRED = variant in ("upstream", "incomplete")
    SERVER = "atlas-demo" if os.environ["POLICY"] in ("enabled", "auto") else "atlas"
    if os.environ["POLICY"] in ("workspace", "default", "off", "granted"):
        SERVER = "repowise"
    if variant in PROTECTED:
        SERVER = "atlas-" + "a" * 55
    TOOLSET = "mcp-" + SERVER
    SEARCH, LIST, CONTEXT, ANSWER = [
        mcp_prefixed_tool_name(SERVER, method)
        for method in ("search_codebase", "list_repos", "get_context", "get_answer")
    ]
    os.environ.update(PROBE_SEARCH=SEARCH, PROBE_CONTEXT=CONTEXT, PROBE_ANSWER=ANSWER)
    with ThreadingHTTPServer(("127.0.0.1", 0), Capture) as server:
        home = Path(os.environ["HERMES_HOME"])
        assert home == Path(os.environ["PROBE_DIR"]) / "profile"
        settings = home / "repowise.json"
        if os.environ["POLICY"] == "workspace":
            settings.write_text(json.dumps({"workspace": str(home.parent / "workspace")}))
        elif os.environ["POLICY"] in ("enabled", "rollback"):
            settings.write_text(
                json.dumps(
                    {
                        "adaptive": os.environ["POLICY"] == "enabled",
                        "diagnostics": True,
                        "workspace": str(home.parent / "workspace"),
                        "server": SERVER,
                    }
                )
            )
        config = {
            "plugins": {"enabled": ["observer", "repowise"]},
            "model": {"default": MODEL, "context_length": 128000},
            "tools": {
                "tool_search": {
                    "enabled": "on" if DEFERRED else "off",
                    "defer": [SEARCH, LIST, OTHER, CONTEXT, ANSWER],
                }
            },
            "mcp_servers": {
                name: {
                    "command": sys.executable,
                    "args": ["-I", str(HERE / "tap.py"), str(home.parent / "workspace"), name],
                    "env": {"REPOWISE_OFFLINE": "1", "REPOWISE_TELEMETRY_DISABLED": "1"},
                    "sampling": {"enabled": False},
                    "tools": {"include": ["search_codebase", "list_repos", "get_context", "get_answer"]},
                }
                for name in (SERVER, "other")
            },
        }
        if os.environ["POLICY"] in ("auto", "granted", "off"):
            config["plugins"]["entries"] = {"repowise": {"mcp_allowlist": [SERVER]}}
        if os.environ["POLICY"] == "auto":
            settings.write_text(json.dumps({"server": SERVER, "diagnostics": True}))
        if os.environ["POLICY"] == "off":
            settings.write_text(json.dumps({"routing": "off"}))
        with (home / "config.yaml").open("x") as stream:
            json.dump(config, stream)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            previous = settings.read_bytes() if settings.exists() else None
            probe(server)
            assert (settings.read_bytes() if settings.exists() else None) == previous
        finally:
            server.shutdown()
