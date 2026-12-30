import json
import subprocess

import pytest


@pytest.mark.parametrize('parent', ['', 'parent'])
def test_adaptive_startup(plugin, host, settings, parent, hook, data):
    plugin.register(host)
    start = host.hooks['pre_llm_call']
    kwargs = {'session_id': 's', 'parent_session_id': parent}
    assert start(**kwargs) is None and not hook.calls
    assert start(**kwargs, is_first_turn=True) is None
    original = json.loads(data('session_start.json'))['hookSpecificOutput']['additionalContext']
    original += '\nDecision. Keep alias. Setup.'
    hook.answer(original)
    adapted = start(**kwargs, is_first_turn=True)['context']
    assert 'MUST call' not in adapted and adapted.splitlines()[1:] == original.splitlines()[1:]
    for word in ('known file', 'search_codebase', 'get_context', 'get_why', 'get_answer', 'across files', 'reuse', 'worktree'):
        assert word in adapted
    for text in (original.replace('MUST', 'might'), 'quote: '+original, adapted):
        hook.answer(text)
        assert start(**kwargs, is_first_turn=True)['context'] == text


# --- Fail open ---------------------------------------------------------------------------------

def test_run_hook_sets_env_and_limits(plugin, hook):
    hook.answer("ctx")
    assert plugin.run_hook(plugin.AUGMENT, {"a": 1}) == {"hookEventName": "x", "additionalContext": "ctx"}
    plugin.run_hook(plugin.REWRITE, {"a": 1})
    assert [c["timeout"] for c in hook.calls] == [10, 5]
    assert all(c["env"]["REPOWISE_HOOK_UPDATED_OUTPUT"] == "0" for c in hook.calls)


def test_time_limit(plugin, hook):
    hook.raises = subprocess.TimeoutExpired("repowise-rewrite", 5)
    assert plugin.on_pre_tool_call(tool_name="terminal", args={"command": "git status"}) is None
    assert hook.calls[0]["timeout"] == 5


def test_output_that_is_not_valid(plugin, hook):
    for stdout, code in (('{"hookSpecificOutput": {}}', 1), ("not json", 0), ("[1]", 0), ('{"hookSpecificOutput": 3}', 0)):
        hook.stdout, hook.returncode = stdout, code
        assert plugin.run_hook(plugin.AUGMENT, {}) is None


def test_error_in_plugin(plugin, hook, monkeypatch):
    monkeypatch.setattr(plugin, "_cwd", lambda: 1 / 0)
    assert plugin.on_pre_llm_call(session_id="s", is_first_turn=True) is None
    assert plugin.on_transform_tool_result(tool_name="read_file", args={"path": "a"}, result="{}") is None


# --- Inactive conditions -----------------------------------------------------------------------

class Ctx:
    def __init__(self):
        self.hooks = []

    def register_hook(self, name, fn):
        self.hooks.append(name)


def test_not_installed(plugin, monkeypatch, caplog):
    monkeypatch.setattr(plugin.shutil, "which", lambda p: None if p == "repowise-rewrite" else "/bin/x")
    ctx = Ctx()
    plugin.register(ctx)
    assert ctx.hooks == []
    assert [r.levelname for r in caplog.records] == ["WARNING"]


def test_installed(plugin, monkeypatch):
    monkeypatch.setattr(plugin.shutil, "which", lambda p: "/bin/x")
    ctx = Ctx()
    plugin.register(ctx)
    assert ctx.hooks == ["pre_llm_call", "pre_tool_call", "transform_tool_result"]


def test_remote_terminal_backend(plugin, hook, monkeypatch):
    monkeypatch.setenv("TERMINAL_ENV", "docker")
    hook.answer("ctx", updatedInput={"command": "x"})
    assert plugin.on_pre_llm_call(session_id="s", is_first_turn=True) is None
    assert plugin.on_pre_tool_call(tool_name="terminal", args={"command": "git status"}) is None
    assert plugin.on_transform_tool_result(tool_name="read_file", args={"path": "a"}, result="{}") is None
    assert hook.calls == []


# --- Session and subagent context (recorded repowise 0.64.0 output) -----------------------------

def test_new_session(plugin, hook, data, tmp_path):
    hook.stdout = data("session_start.json")
    out = plugin.on_pre_llm_call(session_id="s1", is_first_turn=True, parent_session_id="")
    assert hook.payload == {"hook_event_name": "SessionStart", "source": "startup", "session_id": "s1", "cwd": str(tmp_path)}
    assert out == {"context": json.loads(hook.stdout)["hookSpecificOutput"]["additionalContext"]}
    assert out["context"].startswith("[repowise")


def test_later_turn(plugin, hook):
    assert plugin.on_pre_llm_call(session_id="s1", is_first_turn=False) is None
    assert hook.calls == []


def test_no_context_text(plugin, hook):
    assert plugin.on_pre_llm_call(session_id="s1", is_first_turn=True) is None
    assert len(hook.calls) == 1


def test_subagent(plugin, hook, data, tmp_path):
    hook.stdout = data("subagent_start.json")
    out = plugin.on_pre_llm_call(session_id="child", is_first_turn=True, parent_session_id="parent")
    assert hook.payload == {"hook_event_name": "SubagentStart", "session_id": "parent", "agent_id": "child", "cwd": str(tmp_path)}
    assert out == {"context": json.loads(hook.stdout)["hookSpecificOutput"]["additionalContext"]}
