import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytest_plugins = ['test_policy']

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).parent / "data"


@pytest.fixture
def plugin(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("repowise_plugin", ROOT / "__init__.py")
    mod = importlib.util.module_from_spec(spec)
    for name in list(sys.modules):
        if name.startswith(spec.name + '.'):
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, spec.name, mod)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "_cwd", lambda: str(tmp_path))
    monkeypatch.delenv("TERMINAL_ENV", raising=False)
    return mod


class Hook:
    """Fake ``subprocess.run``: records each call and answers with ``stdout``."""

    def __init__(self):
        self.calls, self.stdout, self.returncode, self.raises = [], "", 0, None

    def __call__(self, argv, input, timeout, env, **_):
        self.calls.append({"program": argv[0], "payload": json.loads(input), "timeout": timeout, "env": env})
        if self.raises:
            raise self.raises
        return subprocess.CompletedProcess(argv, self.returncode, self.stdout, "")

    def answer(self, context=None, **fields):
        out = {"hookEventName": "x", **fields}
        if context:
            out["additionalContext"] = context
        self.stdout = json.dumps({"hookSpecificOutput": out})

    @property
    def payload(self):
        assert len(self.calls) == 1
        return self.calls[0]["payload"]


@pytest.fixture
def hook(plugin, monkeypatch):
    fake = Hook()
    monkeypatch.setattr(plugin.subprocess, "run", fake)
    return fake


@pytest.fixture
def data():
    return lambda name: (DATA / name).read_text()
