# Tasks

The requirement names below refer to `specs/hook-bridge/spec.md`. The decision numbers refer to `design.md`.

## 1. Plugin skeleton

- [x] 1.1 Create `plugin.yaml` and `pyproject.toml` as in design D9, and verify that `uv run --extra test pytest -q` starts and collects zero tests without an error.
- [x] 1.2 Add the subprocess function to `__init__.py`: it sends one JSON payload, applies the time limit, sets `REPOWISE_HOOK_UPDATED_OUTPUT=0` and returns the parsed `hookSpecificOutput` or `None`. Verify with tests for the three scenarios of the requirement "Fail open".
- [x] 1.3 Add `register` and the terminal backend check from design D8. Verify with tests for the two scenarios of the requirement "Inactive conditions".
- [x] 1.4 Replace `README.md` with the installation steps and the upstream command for MCP and `AGENTS.md`. Verify that `hermes plugins list` shows `repowise` after the documented steps.

## 2. Session and subagent context

- [x] 2.1 Add the `pre_llm_call` callback from design D2 and D4. Verify with tests for all scenarios of the requirements "Session context" and "Subagent context".
- [x] 2.2 Store the `SessionStart` and `SubagentStart` outputs of `repowise` 0.64.0 in `tests/data/`. Verify that the tests of task 2.1 read these files.

## 3. Terminal command rewrite

- [x] 3.1 Add the `pre_tool_call` callback from design D6. Verify with tests for all scenarios of the requirement "Terminal command rewrite".
- [x] 3.2 Add the limits for the command rewrite to `README.md`: the `~/.claude/settings.json` rules, a second command rewriter, and `distill.commands.enabled`. Verify that each limit in the design section "Risks / Trade-offs" that names `README.md` for the rewrite has one sentence.

## 4. Tool result context

- [x] 4.1 Add the translation table from design D3. Verify with tests for all scenarios of the requirements "Tool name translation" and "Tool result translation".
- [x] 4.2 Add the `transform_tool_result` callback from design D2 and D5. Verify with tests for all scenarios of the requirements "Tool result context", "Failed tool context" and "Terminal result context".
- [x] 4.3 Add the limit for `transform_tool_result` to `README.md`. Verify that the sentence names `security-guidance` as an example.

## 5. Integration check

- [x] 5.1 Enable the plugin in a Hermes CLI session in a repository that has a `.repowise/` index. Verify that the first turn contains the `[repowise` context line.
- [x] 5.2 In that session, read a file, edit it with `patch`, and read it again. Verify that the second result ends with the stale-read notice.
- [x] 5.3 In that session, set `distill.commands.enabled` to true and run `git status` with the `terminal` tool. Verify that the executed command starts with `repowise distill`.
- [x] 5.4 In that session, call one RepoWise MCP tool and one `search_files` call with no match. Store the two payloads that the plugin sent in `tests/data/`, and verify that `repowise-augment` exits with code 0 for each.
- [x] 5.5 Record the value of `resolve_agent_cwd()` in a subagent from `delegate_task`. Verify that the value is the repository of the parent session, and add the result to `README.md` if it is not.

## Workflow follow-up

- Commit the change on a new branch and open a pull request. This repository has no remote and no commit at this time.
- Archive the change after the review.
