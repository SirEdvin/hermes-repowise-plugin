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
    monkeypatch.setattr(plugin, "_supports_guidance", lambda: True)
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


@pytest.mark.parametrize("options", [None, {}, {"adaptive": True}, {"server": "atlas"}, {"diagnostics": True}])
def test_guidance_only(plugin, host, tmp_path, options, monkeypatch, caplog):
    path = tmp_path / "repowise.json"
    if options is not None:
        path.write_text(json.dumps(options))
    (tmp_path / ".repowise-workspace.yaml").touch()
    monkeypatch.setattr(plugin, "_interfaces", lambda: pytest.fail("workspace interfaces requested"))
    plugin.register(host)
    assert set(host.hooks) == BRIDGE | {"llm_request"}
    assert not caplog.records
    assert host.hooks["pre_tool_call"](tool_name=SEARCH, args={}) is None
    assert request(host) == "Host instructions"
    assert (path.read_text() if path.exists() else None) == (json.dumps(options) if options is not None else None)
    monkeypatch.setenv("TERMINAL_ENV", "ssh")
    assert host.hooks["llm_request"](request={}, api_mode="codex_responses") is None


@pytest.mark.parametrize(
    "bad",
    [
        "", "{", "[]", "null", '{"adaptive":1}', '{"adaptive":"true"}',
        '{"diagnostics":1}', '{"diagnostics":null}', '{"workspace":null}', '{"workspace":"."}',
        '{"workspace":"/private-value","unknown":true}', '{"server":"bad.name"}', '{"server":3}',
        '{"workspace":"/private-value","workspace":"/second"}', '{"adaptive":false,"adaptive":true}',
        '{"routing":"manual"}', '{"routing":false}', '{"routing":null}', '{"workspace":"/a\\u0000b"}',
    ],
)
def test_invalid_settings(plugin, host, bad, tmp_path, caplog):
    (tmp_path / "repowise.json").write_text(bad)
    plugin.register(host)
    assert set(host.hooks) == BRIDGE
    assert caplog.messages == ["repowise: invalid settings"]


def test_unreadable_settings(plugin, host, tmp_path, caplog):
    (tmp_path / "repowise.json").mkdir()
    plugin.register(host)
    assert set(host.hooks) == BRIDGE
    assert caplog.messages == ["repowise: invalid settings"]


def test_disabled(plugin, host, tmp_path, hook, data, caplog):
    path = tmp_path / "repowise.json"
    path.write_text(json.dumps({"adaptive": False, "workspace": str(tmp_path), "diagnostics": True}))
    plugin.register(host)
    assert set(host.hooks) == BRIDGE and not caplog.records
    hook.stdout = data("session_start.json")
    assert "MUST call" in host.hooks["pre_llm_call"](is_first_turn=True)["context"]
    path.unlink()
    host.hooks.clear()
    plugin.register(host)
    assert set(host.hooks) == BRIDGE | {"llm_request"}


def test_missing_request_interface(plugin, host, monkeypatch, caplog):
    monkeypatch.delattr(host, "register_middleware")
    plugin.register(host)
    assert set(host.hooks) == BRIDGE and "unavailable" in caplog.text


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


@pytest.mark.parametrize("routing", ["auto", "off"])
def test_routing_setting(plugin, host, settings, tmp_path, routing):
    (tmp_path / "repowise.json").write_text(json.dumps(dict(settings, routing=routing)))
    plugin.register(host)
    assert set(host.hooks) == BRIDGE | EXTRA | MIDDLEWARE
    guard = host.hooks["pre_tool_call"](tool_name=SEARCH, args={})
    assert bool(guard) == (routing == "auto")
    assert host.hooks["tool_request"](tool_name=SEARCH, args={}) is None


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


@pytest.mark.parametrize("server", [None, "atlas"])
def test_explicit_workspace(checkout, host, plugin, tmp_path, server):
    options = {"workspace": str(tmp_path)}
    if server:
        options["server"] = server
    (tmp_path / "repowise.json").write_text(json.dumps(options))
    host.hooks.clear()
    host.owner = "mcp-" + (server or "repowise")
    plugin.register(host)
    assert set(host.hooks) == BRIDGE | EXTRA | MIDDLEWARE
    name = f"mcp__{server or 'repowise'}__search_codebase"
    route, guard = host.hooks["tool_request"], host.hooks["pre_tool_call"]
    assert route(tool_name=name, args={}) == {"args": {"repo": "second"}}
    checkout.unlink()
    assert route(tool_name=name, args={}) is None
    assert guard(tool_name=name, args={})["action"] == "block"
    assert guard(tool_name=name, args={"repo": "first"}) is None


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


@pytest.fixture
def automatic(checkout, host, plugin, tmp_path, monkeypatch):
    import sys
    import threading

    settings = tmp_path / "repowise.json"
    settings.write_text('{"server":"atlas"}')
    local = json.loads(checkout.read_text())
    local["default_repo"] = "first"
    local["repos"][1]["alias"] = "Second"
    checkout.write_text(json.dumps(local))
    body = dict(local, workspace=True, workspace_root=str(tmp_path), repos=[
        dict(row, alias=row["alias"].lower(), absolute_path=str(tmp_path / row["path"]), is_default=i == 0)
        for i, row in enumerate(local["repos"])
    ])
    config = {"mcp_servers": {"atlas": {"command": "repowise"}}}
    store = SimpleNamespace(read=lambda *a, **k: config)
    monkeypatch.setitem(sys.modules, "hermes_cli.config", SimpleNamespace(
        ConfigStore=SimpleNamespace(for_home=lambda home: store)))
    state = SimpleNamespace(body=body, config=config, calls=[], notices=[], settings=settings,
                            notified=threading.Event(), inventory=True, closed=[], change=None)
    def owner(name):
        return None if name.endswith("list_repos") and not state.inventory else host.owner
    monkeypatch.setattr(plugin, "_interfaces", lambda: (BRIDGE | EXTRA, MIDDLEWARE, json.loads, owner))

    def fetch(*args, **kwargs):
        state.calls.append((args, kwargs))
        if state.change:
            return state.change()
        return {"ok": True, "result": json.dumps(body), "structuredContent": {"result": body}}

    def notify(text):
        state.notices.append(text)
        state.notified.set()
        return SimpleNamespace(ok=True)

    host.call_mcp = fetch
    host.on_unload = state.closed.append
    host.post_message = notify
    plugin.register(host)
    state.route = lambda name=SEARCH, **args: host.hooks["tool_request"](tool_name=name, args=args)
    state.guard = lambda **args: host.hooks["pre_tool_call"](tool_name=SEARCH, args=args)
    return state


def test_discover_late_and_guard(automatic, checkout, host):
    a = automatic
    a.inventory = False
    assert a.route() is a.guard() is None
    a.inventory = True
    assert a.route(repo="all") is a.route(repo="explicit") is a.route("mcp__atlas__list_repos") is None
    assert a.route("mcp__other__search_codebase") is None and not a.calls
    assert a.route(query="x") == {"args": {"query": "x", "repo": "Second"}}
    assert a.route() and not a.notices
    host.owner = None
    assert not a.route() and a.guard()["action"] == "block"
    host.owner = "mcp-atlas"
    a.inventory = False
    assert not a.route() and a.guard()["action"] == "block"
    a.inventory = True
    checkout.write_text(checkout.read_text().replace("Second", "different"))
    assert not a.route() and a.guard()["action"] == "block"
    checkout.unlink()
    assert not a.route() and a.guard()["action"] == "block" and not a.guard(repo="manual")
    assert a.calls == [(("atlas", "list_repos", {}), {"timeout": 3})]


@pytest.mark.parametrize("server", ["repowise", "atlas-demo", "atlas-" + "a" * 55])
def test_select_key(automatic, host, plugin, server):
    a = automatic
    a.settings.unlink()
    if server != "repowise":
        a.settings.write_text(json.dumps({"server": server}))
        host.owner = "mcp-" + server.replace("-", "_")
    else:
        host.owner = "mcp-other"
    a.config["mcp_servers"] = {server: {"command": "repowise"}}
    plugin.register(host)
    name = plugin.adaptive.wire_name(server, "search_codebase")
    assert a.route(name) is None and not a.calls
    host.owner = "mcp-" + server
    assert a.route(name)["args"]["repo"] == "Second"
    assert a.calls[0][0][0] == server
    assert a.settings.exists() == (server != "repowise")


@pytest.mark.parametrize("target", [{}, {"url": "remote"}, {"command": "x", "enabled": False},
                                   {"command": "x", "transport": "http"}, {"command": "x", "disabled": True}])
def test_unsupported_target(automatic, target):
    a = automatic
    a.config["mcp_servers"]["atlas"] = target
    assert a.route() is a.guard() is None and not a.calls and not a.notices


@pytest.mark.parametrize("options", [{"routing": "off"}, {"workspace": "local"}, {"server": "absent"}])
def test_no_lookup(automatic, host, plugin, options, tmp_path):
    a = automatic
    if "workspace" in options:
        options["workspace"] = str(tmp_path)
    a.settings.write_text(json.dumps(dict({"server": "atlas"}, **options)))
    plugin.register(host)
    assert bool(a.route()) == ("workspace" in options)
    assert not a.calls


@pytest.mark.parametrize("case", ["denied", "timeout", "truncated", "invalid", "duplicate", "conflict", "error",
                                 "huge", "unknown", "relative", "escape", "alias", "mode", "default", "path", "symlink"])
def test_inventory_rejection(automatic, case, checkout, caplog):
    a = automatic
    def reply():
        if case == "denied":
            raise PermissionError("hidden-body")
        if case == "timeout":
            raise TimeoutError("hidden-body")
        body = a.body
        if case == "mode":
            body["workspace"] = False
        if case == "unknown":
            body["workspace"] = 1
        if case == "relative":
            body["workspace_root"] = "."
        if case == "path":
            body["repos"][0]["absolute_path"] = "/wrong"
        if case == "escape":
            body["repos"][0]["path"] = "../outside"
        if case == "alias":
            body["repos"][0]["alias"] = "SECOND"
        if case == "default":
            body["repos"][0]["is_default"] = 1
        if case == "symlink":
            path = checkout.rename(checkout.parent / "hidden-body")
            checkout.symlink_to(path)
        response = {"ok": True, "result": json.dumps(body)}
        if case == "conflict":
            response["structuredContent"] = dict(body, workspace=1)
        if case == "error":
            response["error"] = "hidden-body"
        if case == "huge":
            response["result"] += " " * (1024 * 1024)
        if case == "duplicate":
            response["result"] = '{"workspace":false,' + response["result"][1:]
        if case == "truncated":
            response["truncated"] = True
        if case == "invalid":
            response["result"] = "hidden-body"
        return response
    a.change = reply
    assert a.route() is a.route() is a.guard() is None and len(a.calls) == 1
    if case == "denied":
        assert a.notified.wait(2) and len(a.notices) == 1
        assert all(s in a.notices[0] for s in ("atlas", "hermes repowise setup", "writes"))
    else:
        assert not a.notices
    assert "hidden-body" not in str(a.notices) + caplog.text


def test_overlapping_reload(automatic, host, plugin):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    a = automatic
    entered, release = Event(), Event()
    def pause():
        assert a.route("mcp__atlas__list_repos") is None
        entered.set()
        assert release.wait(2)
        return {"ok": True, "result": a.body}
    a.change = pause
    with ThreadPoolExecutor(4) as pool:
        pending = [pool.submit(a.route) for _ in range(4)]
        assert entered.wait(2)
        a.closed[-1]()
        release.set()
        assert all(f.result() is None for f in pending)
        assert len(a.calls) == 1
        plugin.register(host)
        assert all(pool.map(lambda i: a.route(), range(8)))
        assert len(a.calls) == 2
