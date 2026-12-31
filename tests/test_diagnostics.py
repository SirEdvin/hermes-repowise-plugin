import json
import socket
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from test_policy import SEARCH, finish, head

SECRET = "do-not-report-1357"


def enable(host, settings, plugin, tmp_path):
    settings["diagnostics"] = True
    (tmp_path / "repowise.json").write_text(json.dumps(settings))
    plugin.register(host)
    return host.hooks


def summaries(caplog):
    return [
        json.loads(r.message.removeprefix("repowise totals: "))
        for r in caplog.records
        if r.message.startswith("repowise totals: ")
    ]


def test_counts(checkout, host, settings, plugin, tmp_path, caplog, monkeypatch):
    connections = []
    monkeypatch.setattr(socket.socket, "connect", lambda *args: connections.append(True))
    hooks = enable(host, settings, plugin, tmp_path)
    caplog.set_level("DEBUG")
    clock = [0]
    monkeypatch.setattr(plugin.adaptive, "clock", lambda: clock[0], raising=False)
    event = {"tool_name": SEARCH, "args": {"query": SECRET, "repo": "second"}, "session_id": SECRET}
    payload = {"results": [{"path": "example.py"}], "_meta": {"indexed_commit": head(tmp_path)}}
    for key in ("one", "two", "one"):
        hooks["on_tool_start"](**event, tool_call_id=key)
        clock[0] += 1
    for key in ("two", "one", "one", "missing"):
        hooks["post_tool_call"](**event, tool_call_id=key, result=json.dumps(payload))
        clock[0] += 1
    hooks["post_tool_call"](**dict(event, args={}), tool_call_id="blocked", status="blocked", result="{}")
    finish(
        host,
        {"degraded": "no-llm-provider", "answer": SECRET},
        {"repo": SECRET},
        SECRET,
        "provider",
        "get_answer",
    )
    finish(
        host,
        {"targets": {"a": {"type": "file"}, SECRET: {"error": SECRET}}, "stale_warning": SECRET},
        {"repo": "second", "targets": ["a", SECRET]},
        SECRET,
        "partial",
    )
    finish(host, {"error": SECRET}, {"repo": "second"}, SECRET, "failure", status="error")
    hooks["on_session_end"](session_id=SECRET)
    hooks["on_session_end"](session_id=SECRET)
    (report,) = summaries(caplog)
    assert report["search_codebase"] == {
        "executed": 3,
        "prevented": 1,
        "success": 3,
        "matched": 2,
        "elapsed_ms": 6000,
        "unknown": 1,
        "repeated": 2,
        "duplicates": 1,
    }
    example = (
        (Path(__file__).parents[1] / "README.md").read_text().split("repowise totals: ")[1].splitlines()[0]
    )
    assert json.loads(example) == {"search_codebase": report["search_codebase"]}
    assert not connections
    assert report["get_answer"]["fallback"] == 1
    context = report["get_context"]
    assert (
        context["resolved"]
        == context["missing"]
        == context["stale"]
        == context["partial"]
        == context["failed"]
        == 1
    )
    assert SECRET not in caplog.text


def test_workspace_consent(checkout, host, plugin, tmp_path, caplog):
    caplog.set_level("INFO")
    for consent in (None, False, True):
        options = {"workspace": str(tmp_path), "server": "atlas"}
        if consent is not None:
            options["diagnostics"] = consent
        (tmp_path / "repowise.json").write_text(json.dumps(options))
        host.hooks.clear()
        plugin.register(host)
        args = {"query": SECRET}
        routed = host.hooks["tool_request"](tool_name=SEARCH, args=args)["args"]
        assert routed == {"query": SECRET, "repo": "second"} and "repo" not in args
        result = {"results": [{"path": "example.py"}], "_meta": {"indexed_commit": head(tmp_path)}}
        assert finish(host, result, routed, method="search_codebase") == "Host instructions"
        host.hooks["on_session_end"](session_id="s")
        if consent:
            (report,) = summaries(caplog)
            assert report["search_codebase"]["executed"] == 1
        else:
            assert not summaries(caplog)
        assert SECRET not in caplog.text


def test_disabled_and_failure(checkout, host, settings, plugin, tmp_path, monkeypatch, caplog):
    caplog.set_level("DEBUG")
    monkeypatch.setenv("PRIVATE_VALUE", SECRET)

    def fail(*args, **kwargs):
        raise OSError(SECRET)

    def query():
        return finish(host, {"error": SECRET}, {"repo": SECRET, "targets": [SECRET]}, SECRET)

    monkeypatch.setattr(plugin.adaptive, "git", fail)
    monkeypatch.setattr(plugin, "run_hook", fail)
    assert host.hooks["pre_llm_call"](session_id=SECRET, is_first_turn=True) is None
    assert host.hooks["tool_request"](tool_name=SEARCH, args={"query": SECRET}) is None
    baseline = query()
    host.hooks["on_session_end"](session_id=SECRET)
    assert not summaries(caplog)
    hooks = enable(host, settings, plugin, tmp_path)
    before = set(tmp_path.rglob("*"))
    attempted = []

    def unavailable(*a):
        attempted.append(True)
        fail()

    monkeypatch.setattr(plugin.adaptive.logger, "info", unavailable)
    assert query() == baseline
    hooks["on_session_end"](session_id=SECRET)
    assert attempted == [True] and not summaries(caplog)
    assert set(tmp_path.rglob("*")) == before
    assert SECRET not in caplog.text


def test_bounded_and_concurrent(checkout, host, settings, plugin, tmp_path, caplog, monkeypatch):
    hooks = enable(host, settings, plugin, tmp_path)
    caplog.set_level("INFO")
    clock = [0]
    monkeypatch.setattr(plugin.adaptive, "clock", lambda: clock[0])

    def event(i):
        return {"tool_name": SEARCH, "session_id": str(i), "tool_call_id": "call", "args": {}}

    for i in range(65):
        hooks["post_tool_call"](**event(i), result="{}", status="blocked")
    hooks["on_session_end"](session_id="0")
    assert not summaries(caplog)
    clock[0] = 1801
    hooks["on_tool_start"](**event(66))
    hooks["on_session_end"](session_id="64")
    assert not summaries(caplog)
    with ThreadPoolExecutor(4) as pool:
        list(
            pool.map(lambda i: hooks["post_tool_call"](**event(66), result="{}", status="blocked"), range(12))
        )
    hooks["on_session_end"](session_id="66")
    (report,) = summaries(caplog)
    assert report["search_codebase"]["prevented"] == 1
    assert report["search_codebase"]["duplicates"] == 11


def test_unscoped_execution(automatic, host, plugin, caplog, monkeypatch):
    automatic.settings.write_text('{"server":"atlas","diagnostics":true}')
    plugin.register(host)
    caplog.set_level("INFO")
    now = [0]
    monkeypatch.setattr(plugin.adaptive, "clock", lambda: now[0])
    def lookup():
        now[0] += 3
        raise TimeoutError(SECRET)
    automatic.change = lookup
    assert automatic.route() is None
    finish(host, {"results": []}, {}, method="search_codebase")
    host.hooks["on_session_end"](session_id="s")
    assert summaries(caplog) == [{"search_codebase": {
        "executed": 1, "matched": 1, "elapsed_ms": 0, "success": 1}}]
    assert SECRET not in caplog.text
