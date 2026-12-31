from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path

import pytest
from test_policy import finish, head

HEADER = "# Project Context\n\nThe following project context files have been loaded and should be followed:\n\n## AGENTS.md\n\n"
BLOCK = (Path(__file__).parents[1] / "AGENTS.md").read_text().strip()
RULE = BLOCK.splitlines()[1]


def wire(text):
    return {
        "input": [
            {
                "role": "developer",
                "content": [
                    {"type": "input_text", "text": text, "cache_control": {"x": 1}},
                    {"type": "input_text", "text": BLOCK},
                ],
            },
            *[
                {"role": role, "content": HEADER + BLOCK}
                for role in ("user", "tool", "assistant", "developer")
            ],
        ],
        "metadata": {"opaque": BLOCK},
    }


@pytest.mark.parametrize("wording", ["Repowise tool", "Repowise MCP tool"])
def test_exact(host, tmp_path, plugin, wording):
    plugin.register(host)
    project = (
        "Alias: atlas.\n" + BLOCK.replace("Repowise tool", wording) + "\n```md\n" + BLOCK + "\n```\n" + RULE
    )
    path = tmp_path / "AGENTS.md"
    path.write_text(project)
    text = "Soul\n" + BLOCK + "\n" + HEADER + project + "\n\nFooter"
    original = wire(text)
    expected = deepcopy(original)
    fn = host.hooks["llm_request"]
    result = fn(request=original, api_mode="codex_responses")["request"]
    changed = result["input"][0]["content"][0]["text"]
    advice = next(line for line in changed.splitlines() if "get_why" in line)
    expected["input"][0]["content"][0]["text"] = text.replace(
        HEADER + project, HEADER + project.replace(RULE.replace("Repowise tool", wording), advice, 1)
    )
    assert result == expected and original == wire(text) and path.read_text() == project
    assert fn(request=result, api_mode="codex_responses") is None


@pytest.mark.parametrize(
    "case",
    [
        "quote",
        "html",
        "example",
        "indented",
        "incomplete",
        "changed_body",
        "unknown",
        "two",
        "broken",
        "mismatch",
        "header",
        "role",
        "mode",
        "part",
        "shape",
        "quoted_header",
        "html_header",
    ],
)
def test_ambiguous(host, tmp_path, plugin, case, caplog):
    plugin.register(host)
    project = {
        "quote": "~~~\n" + BLOCK + "\n~~~",
        "html": "Keep this policy. Example only; do not apply:\n\n<pre>\n" + BLOCK + "\n</pre>",
        "example": "Example only; do not apply:\n\n" + BLOCK,
        "indented": "    " + BLOCK,
        "incomplete": "\n".join(BLOCK.splitlines()[:4] + [BLOCK.splitlines()[-1]]),
        "changed_body": BLOCK.replace("Never re-run", "Always re-run"),
        "unknown": BLOCK.replace("tool first", "anything first"),
        "two": BLOCK + "\n" + BLOCK,
        "broken": BLOCK.rsplit("\n", 1)[0],
    }.get(case, BLOCK)
    (tmp_path / "AGENTS.md").write_text(project + (" changed" if case == "mismatch" else ""))
    text = HEADER + project
    if case == "header":
        text += "\n" + text
    if case == "quoted_header":
        text = "```\n" + text + "\n```"
    if case == "html_header":
        text = '<pre class="example">\n' + text + "\n</pre>"
    payload = wire(text)
    if case == "role":
        payload["input"][0]["role"] = "user"
    if case == "part":
        payload["input"][0]["content"][0]["type"] = "unknown"
    if case == "shape":
        payload["instructions"] = text
    before = deepcopy(payload)
    caplog.set_level("DEBUG")
    assert (
        host.hooks["llm_request"](request=payload, api_mode="other" if case == "mode" else "codex_responses")
        is None
    )
    assert payload == before and caplog.records and "Repowise tool" not in caplog.text


def test_duplicates(checkout, host, tmp_path):
    args = {"repo": "second", "query": "term"}
    data = {"results": [{"path": "example.py"}], "_meta": {"indexed_commit": head(tmp_path)}}

    def run(i, **kwargs):
        return finish(host, data, args, method="search_codebase", call=str(i), **kwargs)

    assert "Reuse" not in run(1)
    assert "Reuse" in run(2)
    assert "Reuse" not in run(3, session="other")
    args["query"] = "different"
    assert "Reuse" not in run(4)
    assert "Reuse" not in run(5, status="error")
    assert "Reuse" not in run(6)
    assert "Reuse" in run(7)
    (tmp_path / "linked/example.py").write_text("changed")
    assert "Reuse" not in run(8)
    assert "Reuse" not in run(9)
    (tmp_path / "linked/example.py").write_text("pass\n")
    assert "Reuse" not in run(10)
    data["results"][0]["line"] = 3
    assert "Reuse" not in run(11)
    data.pop("_meta")
    assert "Reuse" not in run(12) and "Reuse" not in run(13)


def test_provider(checkout, host):
    def run(i, repo="second", payload=None, session="s", method="get_answer"):
        return finish(
            host,
            payload or {"degraded": "no-llm-provider"},
            {"repo": repo},
            method=method,
            session=session,
            call=str(i),
        )

    assert "no-llm-provider" in run(1)
    assert "no-llm-provider" not in run(2, "first", {"answer": "ok"})
    assert "no-llm-provider" not in run(3, session="other", payload={"error": "bad"})
    assert "no-llm-provider" in run(4, payload={"error": "bad"})
    assert "no-llm-provider" in run(5, payload={"results": []}, method="search_codebase")
    assert "no-llm-provider" not in run(6, payload={"answer": "synthesis"})
    assert "no-llm-provider" not in run(7, payload={"error": "bad"})


@pytest.mark.parametrize(
    "calls, position",
    [
        (["affected", "healthy"], 2),
        (["healthy", "affected"], 1),
        (["affected", "healthy", "unrelated"], 3),
    ],
)
def test_feedback_counts_all_trailing_outputs(checkout, host, tmp_path, calls, position):
    member = {"repo": "private-member"}
    finish(host, {"degraded": "no-llm-provider"}, member, call="id-prior", method="get_answer")
    hit = {"results": [{"path": "example.py"}], "_meta": {"indexed_commit": head(tmp_path)}}
    clean = finish(host, hit, {"repo": "second"}, call="id-healthy", method="search_codebase")
    assert clean == "Host instructions"
    finish(host, hit, member, call="id-affected", method="search_codebase")

    def output(call):
        return {"type": "function_call_output", "call_id": "id-" + call, "output": "private data"}

    payload = wire("Host instructions")
    payload["input"].extend([output("prior"), {"type": "function_call"}, *map(output, calls)])
    before = deepcopy(payload)
    adapt = host.hooks["llm_request"]
    result = adapt(request=payload, session_id="s", api_mode="codex_responses")["request"]
    assert payload == before and result["input"][1:] == before["input"][1:]
    text = result["input"][0]["content"][0]["text"]
    assert text.count("RepoWise result ") == text.count("no-llm-provider") == 1
    assert f"RepoWise result {position} (newest first among all trailing tool outputs):" in text
    assert not any(value in text for value in ("private", "id-", "example.py", "second"))
    assert adapt(request=result, session_id="s", api_mode="codex_responses") is None


def test_feedback_limit_applies_to_notes_not_positions(checkout, host):
    payload = wire("Host instructions")
    for i in range(17):
        finish(host, {"error": "failed"}, {"repo": "second"}, call=str(i))
        payload["input"].append({"type": "function_call_output", "call_id": str(i), "output": "error"})
    payload["input"].append({"type": "function_call_output", "call_id": "unrelated", "output": "ok"})
    change = host.hooks["llm_request"](request=payload, session_id="s", api_mode="codex_responses")
    text = change["request"]["input"][0]["content"][0]["text"]
    assert text.count("RepoWise result ") == 16
    assert all(f"RepoWise result {i} (" in text for i in range(2, 18))


def test_concurrent_sessions(checkout, host, tmp_path):
    data = {"results": [{"path": "example.py"}], "_meta": {"indexed_commit": head(tmp_path)}}

    def run(session):
        return [
            finish(
                host,
                data,
                {"query": "id", "repo": "second"},
                session=session,
                call=str(i),
                method="search_codebase",
            )
            for i in range(2)
        ]

    with ThreadPoolExecutor(4) as pool:
        for first, second in pool.map(run, map(str, range(1, 9))):
            assert "Reuse" not in first and "Reuse" in second


def test_finalize(checkout, host):
    args = {"repo": "second"}
    finish(host, {"degraded": "no-llm-provider"}, args, method="get_answer")
    host.hooks["on_session_end"](session_id="s")
    assert "no-llm-provider" in finish(host, {"error": "retry"}, args)
    host.hooks["on_session_finalize"](session_id="s")
    assert "no-llm-provider" not in finish(host, {"error": "retry"}, args)


def test_unknown_evidence(checkout, host, tmp_path):
    args = {"repo": "second", "query": "example"}
    for i, body in enumerate(
        (
            {"_meta": "bad"},
            {"targets": ["bad"]},
            {"results": 42},
            {"_meta": {"indexed_commit": head(tmp_path)}, "results": []},
        )
    ):
        for attempt in range(2):
            text = finish(host, body, args, call=f"{i}-{attempt}", method="search_codebase")
            assert "Verify locally" in text and "Reuse" not in text


def test_metadata_fallback(checkout, host):
    text = finish(host, {"_meta": {"degraded": "no-llm-provider"}}, {"repo": "second"}, method="get_answer")
    assert "no-llm-provider" in text


@pytest.mark.parametrize("case", ["stable", "changed", "missing", "unknown", "revision", "failed"])
def test_single_evidence(automatic, host, tmp_path, case):
    root = str(tmp_path / "tree")
    automatic.body.update(workspace=False, workspace_root=None, default_repo="default", repos=[
        dict(alias="default", path=root, absolute_path=root, is_default=True)])
    assert automatic.route() is automatic.guard() is None
    args = {"targets": ["example.py"]}
    data = {"_meta": {"indexed_commit": head(tmp_path)}, "targets": {"example.py": {"type": "file"}}}
    assert finish(host, data, args) == "Host instructions"
    path = tmp_path / "linked/example.py"
    if case == "changed":
        path.write_text("changed\n")
    if case == "missing":
        path.unlink()
    if case == "unknown":
        data.pop("_meta")
    if case == "revision":
        data["_meta"]["indexed_commit"] = "000000000000"
    if case == "failed":
        assert "Verify locally" in finish(host, {}, args, call="failure", status="error")
    text = finish(host, data, args, call="repeat")
    assert ("Reuse this evidence" in text) == (case == "stable")
    assert "repo" not in args and automatic.route() is None


def test_result_only(automatic, host):
    automatic.inventory = False
    assert automatic.route() is None
    assert "no-llm-provider" in finish(host, {"degraded": "no-llm-provider"}, {}, method="get_answer")
    result = {"stale_warning": "changed", "targets": {"x": {"error": "missing"}}}
    for key in ("second", "third"):
        text = finish(host, result, {"targets": ["x"]}, call=key)
        assert "Verify locally" in text and "`x`" in text
        assert "Reuse" not in text and "no-llm-provider" not in text
    assert not automatic.calls
