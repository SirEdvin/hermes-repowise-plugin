import importlib
from types import SimpleNamespace

import pytest


@pytest.fixture
def setup(plugin, host, tmp_path, monkeypatch):
    module = importlib.import_module(plugin.__name__ + ".onboarding")
    target = {"command": "repowise"}
    grants = ["original"]
    writes = []
    config = {"mcp_servers": {"repowise": target},
              "plugins": {"entries": {"repowise": {"mcp_allowlist": grants}}}}
    store = SimpleNamespace(home=tmp_path, config_path=tmp_path / "config.yaml",
                            cas_version=lambda: 17, read=lambda *a, **k: config,
                            patch_keys=lambda **kwargs: writes.append(kwargs))
    tty = SimpleNamespace(isatty=lambda: True)
    monkeypatch.setattr(module, "sys", SimpleNamespace(stdin=tty, stdout=tty))
    return module, store, target, grants, writes


@pytest.mark.parametrize("answer", ["", "n", "no", "yes", "y", "always", "cancel", "no-tty"])
def test_setup(setup, monkeypatch, capsys, answer):
    """Only a positive interactive answer authorizes a persistent change."""
    module, store, target, grants, writes = setup

    def reply(prompt):
        assert "[y/N]" in prompt
        if answer == "cancel":
            raise EOFError
        return answer

    monkeypatch.setattr("builtins.input", reply)
    if answer == "no-tty":
        module.sys.stdin.isatty = lambda: False
        with pytest.raises(SystemExit):
            module._grant(store, "demo")
    elif answer == "cancel":
        with pytest.raises(EOFError):
            module._grant(store, "demo")
    else:
        module._grant(store, "demo")
        notice = capsys.readouterr().out
        assert all(word in notice for word in ("demo", "repowise", "persistent", "ALL tools", "writes"))
    assert grants == ["original"]
    if answer in ("yes", "y"):
        assert writes == [{"set_keys": {module.KEY: ["original", "repowise"]}, "expected_version": 17}]
        grants.append("repowise")
        module._grant(store, "demo")
        assert len(writes) == 1
    else:
        assert not writes


@pytest.mark.parametrize("case", ["profile", "changed", "disabled", "url", "transport", "malformed", "locked"])
def test_refuse_unsafe_setup(setup, monkeypatch, case):
    module, store, target, grants, writes = setup
    if case == "malformed":
        grants.append(1)
    if case == "disabled":
        target["enabled"] = False
    if case in ("url", "transport"):
        target[case] = "http"
    if case == "locked":
        def conflict(**kwargs):
            assert kwargs["expected_version"] == 17
            raise PermissionError
        store.patch_keys = conflict

    def reply(prompt):
        if case == "profile":
            monkeypatch.setattr(module, "_home", lambda: store.home / "other")
        if case == "changed":
            (store.home / "repowise.json").write_text('{"server":"other"}')
        return "yes"

    monkeypatch.setattr("builtins.input", reply)
    with pytest.raises((ValueError, PermissionError)):
        module._grant(store, "demo")
    assert not writes
