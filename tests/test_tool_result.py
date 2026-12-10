import json

import pytest


def transform(plugin, tool_name, args, result, **kw):
    return plugin.on_transform_tool_result(tool_name=tool_name, args=args, result=result, session_id="s", **kw)


# --- Tool name translation ---------------------------------------------------------------------

@pytest.mark.parametrize("tool, args, name, tool_input", [
    ("read_file", {"path": "a.py", "offset": 5, "limit": 10}, "Read", {"file_path": "{d}/a.py", "offset": 5, "limit": 10}),
    ("search_files", {"pattern": "x", "path": "src", "file_glob": "*.py"}, "Grep", {"pattern": "x", "path": "{d}/src", "glob": "*.py"}),
    ("search_files", {"pattern": "x", "target": "content"}, "Grep", {"pattern": "x", "path": "{d}"}),
    ("search_files", {"pattern": "*.py", "target": "files", "path": "/abs"}, "Glob", {"pattern": "*.py", "path": "/abs"}),
    ("patch", {"path": "a.py", "old_string": "a", "new_string": "b"}, "Edit", {"file_path": "{d}/a.py", "old_string": "a", "new_string": "b"}),
    ("write_file", {"path": "a.py", "content": "c"}, "Write", {"file_path": "{d}/a.py", "content": "c"}),
    ("mcp__repowise__get_context", {"targets": ["a"]}, "mcp__repowise__get_context", {"targets": ["a"]}),
])
def test_tool_name_translation(plugin, hook, tmp_path, tool, args, name, tool_input):
    transform(plugin, tool, args, "{}")
    expected = {k: v.replace("{d}", str(tmp_path)) if isinstance(v, str) else v for k, v in tool_input.items()}
    assert (hook.payload["tool_name"], hook.payload["tool_input"]) == (name, expected)


@pytest.mark.parametrize("tool, args", [
    ("web_search", {"query": "x"}),
    ("patch", {"mode": "patch", "patch": "*** Begin Patch"}),
    ("mcp__github__search", {}),
])
def test_other_tool(plugin, hook, tool, args):
    assert transform(plugin, tool, args, "{}") is None
    assert hook.calls == []


# --- Tool result translation -------------------------------------------------------------------

def test_read_result(plugin, hook, tmp_path):
    transform(plugin, "read_file", {"path": "a.py", "offset": 3}, json.dumps({"content": "3|x\n4|y", "total_lines": 9}))
    assert hook.payload["tool_response"] == {"type": "text", "file": {
        "filePath": f"{tmp_path}/a.py", "content": "3|x\n4|y", "numLines": 2, "startLine": 3, "totalLines": 9}}


def test_content_search_no_match(plugin, hook):
    transform(plugin, "search_files", {"pattern": "zz"}, json.dumps({"total_count": 0}))
    assert hook.payload["tool_response"] == {"mode": "content", "content": "", "numLines": 0}


def test_content_search_matches(plugin, hook):
    matches = [{"path": "a.py", "line": 1, "content": "x"}, {"path": "b.py", "line": 2, "content": "y"}]
    transform(plugin, "search_files", {"pattern": "x"}, json.dumps({"total_count": 2, "matches": matches}))
    assert hook.payload["tool_response"] == {"mode": "content", "content": "a.py:1:x\nb.py:2:y", "numLines": 2}


def test_file_search_result(plugin, hook):
    transform(plugin, "search_files", {"pattern": "*.py", "target": "files"}, json.dumps({"total_count": 2, "files": ["a", "b"]}))
    assert hook.payload["tool_response"] == {"filenames": ["a", "b"], "numFiles": 2}


def test_mcp_and_terminal_results_unchanged(plugin, hook):
    transform(plugin, "mcp__repowise__get_answer", {}, '{"answer": 1}')
    transform(plugin, "terminal", {"command": "git pull"}, '{"output": "ok"}')
    assert [c["payload"]["tool_response"] for c in hook.calls] == ['{"answer": 1}', '{"output": "ok"}']


# --- Tool result context -----------------------------------------------------------------------

def test_stale_read_appends_context(plugin, hook):
    result = json.dumps({"content": "1|x", "total_lines": 1})
    hook.answer("Earlier excerpts are stale.")
    out = transform(plugin, "read_file", {"path": "a.py"}, result)
    assert out == result + "\n\nEarlier excerpts are stale."
    assert hook.payload["hook_event_name"] == "PostToolUse"
    assert hook.calls[0]["env"]["REPOWISE_HOOK_UPDATED_OUTPUT"] == "0"


def test_no_context_text(plugin, hook):
    assert transform(plugin, "read_file", {"path": "a.py"}, "{}") is None
    assert len(hook.calls) == 1


# --- Failed tool context -----------------------------------------------------------------------

def test_missing_file(plugin, hook):
    hook.answer("Did you mean src/a.py?")
    result = '{"error": "File not found: a.py"}'
    out = transform(plugin, "read_file", {"path": "a.py"}, result, status="error", error_message="File not found: a.py")
    assert hook.payload["hook_event_name"] == "PostToolUseFailure"
    assert (hook.payload["tool_name"], hook.payload["error"]) == ("Read", "File does not exist.")
    assert "tool_response" not in hook.payload
    assert out == result + "\n\nDid you mean src/a.py?"


def test_other_failure(plugin, hook):
    transform(plugin, "search_files", {"pattern": "("}, '{"error": "bad regex"}', status="error", error_message="bad regex")
    assert (hook.payload["hook_event_name"], hook.payload["error"]) == ("PostToolUseFailure", "bad regex")


def test_failed_mcp_or_terminal(plugin, hook):
    transform(plugin, "terminal", {"command": "git commit -m x"}, "{}", status="error", error_message="x")
    transform(plugin, "mcp__repowise__get_answer", {}, "{}", status="error", error_message="x")
    assert hook.calls == []


# --- Terminal result context -------------------------------------------------------------------

def test_commit(plugin, hook):
    transform(plugin, "terminal", {"command": 'git commit -m "x"', "workdir": "/repo"}, '{"output": ""}')
    assert hook.payload["tool_name"] == "Bash"
    assert hook.payload["tool_input"] == {"command": 'git commit -m "x"'}
    assert hook.payload["cwd"] == "/repo"


def test_command_without_history_change(plugin, hook):
    assert transform(plugin, "terminal", {"command": "ls -la"}, "{}") is None
    assert hook.calls == []
