import json

REWRITTEN = "repowise distill --source hook-bash git status"


def test_rewrite(plugin, hook, tmp_path):
    hook.answer(updatedInput={"command": REWRITTEN}, permissionDecision="ask")
    out = plugin.on_pre_tool_call(tool_name="terminal", args={"command": "git status"}, session_id="s")
    assert out == {"action": "modify", "args": {"command": REWRITTEN}}
    assert hook.calls[0]["program"] == "repowise-rewrite"
    assert hook.payload == {
        "hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git status"},
        "cwd": str(tmp_path), "session_id": "s", "permission_mode": "bypassPermissions",
    }


def test_rewrite_uses_workdir(plugin, hook):
    plugin.on_pre_tool_call(tool_name="terminal", args={"command": "ls", "workdir": "/repo"})
    assert hook.payload["cwd"] == "/repo"


def test_no_rewrite(plugin, hook):
    assert plugin.on_pre_tool_call(tool_name="terminal", args={"command": "git status"}) is None
    assert len(hook.calls) == 1


def test_background_or_pty(plugin, hook):
    for flag in ("background", "pty"):
        assert plugin.on_pre_tool_call(tool_name="terminal", args={"command": "git status", flag: True}) is None
    assert hook.calls == []


def test_output_without_command(plugin, hook):
    for out in ({}, {"updatedInput": {}}, {"updatedInput": {"command": 3}}):
        hook.stdout = json.dumps({"hookSpecificOutput": out})
        assert plugin.on_pre_tool_call(tool_name="terminal", args={"command": "git status"}) is None


def test_other_tool(plugin, hook):
    assert plugin.on_pre_tool_call(tool_name="read_file", args={"path": "a"}) is None
    assert hook.calls == []
