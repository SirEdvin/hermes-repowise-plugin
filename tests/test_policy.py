import json
import subprocess
from types import SimpleNamespace

import pytest

BRIDGE = {"pre_llm_call", "pre_tool_call", "transform_tool_result"}
EXTRA = {"post_tool_call", "on_tool_start", "on_session_end", "on_session_finalize"}
MIDDLEWARE = {"tool_request", "llm_request"}
SEARCH = "mcp__atlas__search_codebase"


@pytest.fixture
def host(plugin, tmp_path, monkeypatch):
    monkeypatch.setattr(plugin.shutil, "which", lambda _: "/bin/program")
    monkeypatch.setattr(plugin, "_home", lambda: tmp_path)
    hooks = {}
    ctx = SimpleNamespace(
        register_hook=hooks.__setitem__, register_middleware=hooks.__setitem__, hooks=hooks, owner="mcp-atlas"
    )
    monkeypatch.setattr(
        plugin, "_interfaces", lambda: (BRIDGE | EXTRA, MIDDLEWARE, json.loads, lambda _: ctx.owner)
    )
    return ctx


@pytest.fixture
def settings(tmp_path):
    options = {"adaptive": True, "workspace": str(tmp_path), "server": "atlas"}
    (tmp_path / "repowise.json").write_text(json.dumps(options))
    return options


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "{",
        "[]",
        "{}",
        '{"adaptive":true}',
        '{"adaptive":true,"workspace":".","server":"atlas"}',
        '{"adaptive":"true","workspace":"/tmp"}',
    ],
)
def test_original(plugin, host, bad, tmp_path, hook):
    if bad:
        (tmp_path / "repowise.json").write_text(bad)
    plugin.register(host)
    assert set(host.hooks) == BRIDGE
    hook.answer("unchanged")
    assert host.hooks["pre_llm_call"](is_first_turn=True) == {"context": "unchanged"}


def test_unsupported(plugin, host, settings, monkeypatch, caplog):
    monkeypatch.setattr(plugin, "_interfaces", lambda: (BRIDGE | EXTRA, {"tool_request"}, json.loads, str))
    plugin.register(host)
    assert set(host.hooks) == BRIDGE and "unavailable" in caplog.text


def test_missing_program_or_remote(plugin, host, settings, monkeypatch, hook):
    monkeypatch.setenv("TERMINAL_ENV", "docker")
    plugin.register(host)
    assert set(host.hooks) == BRIDGE
    assert host.hooks["pre_llm_call"](is_first_turn=True) is None and not hook.calls
    host.hooks.clear()
    monkeypatch.delenv("TERMINAL_ENV")
    monkeypatch.setattr(plugin.shutil, "which", lambda _: None)
    plugin.register(host)
    assert not host.hooks


def test_enabled(plugin, host, settings, monkeypatch):
    plugin.register(host)
    assert set(host.hooks) == BRIDGE | EXTRA | MIDDLEWARE
    monkeypatch.setenv("TERMINAL_ENV", "ssh")
    assert all(fn(tool_name=SEARCH, args={}) is None for fn in host.hooks.values())


@pytest.fixture
def checkout(tmp_path, plugin, host, settings, monkeypatch):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    for repo in ("tree", "tree-tools"):
        git("init", "-q", repo)
    (tmp_path / "tree/example.py").write_text("pass\n")
    git("-C", "tree", "add", "example.py")
    git("-C", "tree", "-c", "user.email=a@example.invalid", "-c", "user.name=A", "commit", "-qm", "one")
    git("-C", "tree", "worktree", "add", "--detach", "../linked")
    inventory = tmp_path / ".repowise-workspace.yaml"
    inventory.write_text(
        json.dumps({"repos": [{"alias": "first", "path": "tree-tools"}, {"alias": "second", "path": "tree"}]})
    )
    plugin.register(host)
    (tmp_path / "linked/src").mkdir()
    monkeypatch.setattr(plugin, "_cwd", lambda: str(tmp_path / "linked/src"))
    return inventory


def test_mapping(checkout, host, tmp_path, monkeypatch, plugin):
    route = host.hooks["tool_request"]
    args = {"query": "example"}
    assert route(tool_name=SEARCH, args=args) == {"args": dict(args, repo="second")}
    assert "repo" not in args
    checkout.write_text(checkout.read_text().replace("second", "renamed"))
    assert route(tool_name=SEARCH, args=args)["args"]["repo"] == "renamed"
    monkeypatch.setattr(plugin, "_cwd", lambda: str(tmp_path / "tree-tools"))
    assert route(tool_name=SEARCH, args=args)["args"]["repo"] == "first"
    for name in ("tool_call", "mcp__atlas__list_repos", "mcp__atlas2__get_answer", "mcp__atlas__unknown"):
        assert route(tool_name=name, args=args) is None
        assert host.hooks["pre_tool_call"](tool_name=name, args=args) is None


@pytest.mark.parametrize(
    "server,name",
    [
        ("atlas-demo", "mcp__atlas_demo__search_codebase"),
        ("atlas-" + "a" * 55, "mcp__atlas_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa_634b77a9"),
    ],
)
def test_wire_name(checkout, host, tmp_path, settings, plugin, server, name):
    (tmp_path / "repowise.json").write_text(json.dumps(dict(settings, server=server)))
    host.owner = "mcp-" + server
    plugin.register(host)
    route, guard = host.hooks["tool_request"], host.hooks["pre_tool_call"]
    assert route(tool_name=name, args={}) == {"args": {"repo": "second"}}
    assert guard(tool_name=name, args={})["action"] == "block"
    for fn in (route, guard):
        assert fn(tool_name=name, args={"repo": "first"}) is None
    host.owner = "mcp-" + server.replace("-", "_")
    for fn in (route, guard):
        assert fn(tool_name=name, args={}) is None
    host.owner = None
    assert route(tool_name=name, args={}) is None
    assert guard(tool_name=name, args={})["action"] == "block"


def test_registry_failure(checkout, host):
    del host.owner
    assert host.hooks["tool_request"](tool_name=SEARCH, args={}) is None
    assert host.hooks["pre_tool_call"](tool_name=SEARCH, args={})["action"] == "block"
    assert host.hooks["pre_tool_call"](tool_name=SEARCH, args={"repo": "second"}) is None


@pytest.mark.parametrize(
    "bad",
    [
        "{",
        "{}",
        '{"repos":[{}]}',
        '{"repos":[{"alias":"a","path":"tree"},{"alias":"b","path":"tree"}]}',
        '{"repos":[{"alias":"a","path":"tree"},{"alias":"a","path":"tree-tools"}]}',
    ],
)
def test_uncertain(checkout, host, bad):
    checkout.write_text(bad)
    for selection in (None, "", "  ", 1, "all", "second"):
        args = {"repo": selection}
        assert host.hooks["tool_request"](tool_name=SEARCH, args=args) is None
        out = host.hooks["pre_tool_call"](tool_name=SEARCH, args=args)
        if selection in ("all", "second"):
            assert out is None
        else:
            assert out["action"] == "block" and "explicit alias" in out["message"]


def request(host, session="s", text="Host instructions", call="one"):
    wire = {
        "input": [
            {"role": "developer", "content": [{"type": "input_text", "text": text}]},
            {"type": "function_call_output", "call_id": call, "output": "untouched"},
        ]
    }
    change = host.hooks["llm_request"](request=wire, api_mode="codex_responses", session_id=session)
    assert wire["input"][0]["content"][0]["text"] == text
    result = change["request"] if change else wire
    assert result["input"][1:] == wire["input"][1:]
    return result["input"][0]["content"][0]["text"]


def finish(host, payload, args, session="s", call="one", method="get_context", status="ok"):
    name = "mcp__atlas__" + method
    raw = json.dumps({"result": json.dumps(payload)})
    kwargs = {"tool_name": name, "args": args, "session_id": session, "tool_call_id": call}
    host.hooks["on_tool_start"](**kwargs)
    assert host.hooks["post_tool_call"](**kwargs, result=raw, status=status) is None
    return request(host, session, call=call)


def head(root):
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root / "linked", text=True).strip()


@pytest.mark.parametrize(
    "case", ["clean", "dirty", "missing", "partial", "diverged", "unknown", "stale", "error"]
)
def test_freshness(checkout, host, tmp_path, case):
    file = tmp_path / "linked/example.py"
    data = {"_meta": {"indexed_commit": head(tmp_path)[:12]}, "targets": {"example.py": {"type": "file"}}}
    if case == "dirty":
        file.write_text("change\n")
    if case == "missing":
        file.unlink()
    if case == "partial":
        data["targets"]["new.py"] = {"error": "Target not found"}
    if case == "diverged":
        data["_meta"]["indexed_commit"] = "0" * 12
    if case == "unknown":
        data.pop("_meta")
    if case == "stale":
        data["targets"]["example.py"]["stale_warning"] = "changed"
    before = checkout.read_bytes()
    text = finish(
        host,
        data,
        {"repo": "second", "targets": list(data["targets"])},
        status="error" if case == "error" else "ok",
    )
    if case == "clean":
        assert text == "Host instructions"
    else:
        assert "Verify locally" in text
        assert ("new.py" if case == "partial" else "example.py") in text
    assert checkout.read_bytes() == before and not (file.parent / ".repowise").exists()
