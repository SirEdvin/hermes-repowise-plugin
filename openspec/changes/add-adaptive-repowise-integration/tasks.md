# Tasks

## 1. Verify the host interfaces

- [x] 1.1 Record the Hermes and RepoWise versions. Run `uv run --frozen --extra test pytest -q` and verify the existing bridge tests pass.
- [x] 1.2 Add an isolated probe under `tests/` for the provider adapter. Verify the project boundary and protected text in direct, resumed and child requests. Follow the stop rule in D1.
- [x] 1.3 Exercise direct and deferred calls with two disposable indexed repositories. Verify the received arguments, the ability to prevent an ambiguous query and the unchanged approval path. Document the supported interfaces and commands.

## 2. Route queries and check the checkout

- [x] 2.1 Add operator activation in `__init__.py`. Test missing settings, invalid settings, unsupported interfaces, missing programs and remote backends against the original bridge.
- [x] 2.2 Implement D2. Test nested paths, linked worktrees, a renamed alias and two members with similar names. Verify the effective `repo` at the server.
- [x] 2.3 Test explicit and absent selections in a mixed batch. Check argument order and call identities. Verify that an unresolved query cannot reach the default member.
- [x] 2.4 Add local verification notes for divergent revisions, dirty files, partial misses and stale results. Test each condition and a clean checkout. Check that results and indexes do not change.
- [x] 2.5 Document the trusted workspace settings and the explicit retry in `README.md`. Run both examples against the disposable workspace.

## 3. Adapt the retrieval guidance

- [x] 3.1 Apply D3 to the startup hooks. Extend `tests/test_core.py` for both event types. Verify all selection rules, original notices, absent output and later turns.
- [x] 3.2 Register `llm_request` through the public interface. Test complete blocks, unknown formats, multiple blocks, quoted examples, protected roles, cache fields, unsupported layouts and a second pass.
- [x] 3.3 Test both instruction sources together. Compare the effective request with the input. Verify the original project file and transcript remain intact.
- [x] 3.4 Implement D4 for repeated queries and `no-llm-provider`. Test deliberate retries, edits, failed queries, recovery and concurrent sessions. Verify isolation between members.
- [x] 3.5 Document activation, limits and rollback. Verify that fresh sessions show the documented differences and that another result transformer cannot cause silent data loss.

## 4. Measure outcomes and prepare the candidate

- [x] 4.1 Add optional local measurements. Test mixed outcomes, concurrent calls, duplicate events and missing start events. Compare counts and durations with known inputs.
- [x] 4.2 Bound temporary state. Test eviction, session end, disabled reporting and report failure. Check all diagnostics for confidential test values and verify no external reporting.
- [x] 4.3 Document diagnostics and the data available to middleware and external helpers. Verify the example summary contains only the permitted aggregates.
- [x] 4.4 Update `plugin.yaml`, `pyproject.toml` and `uv.lock` for `0.2.0`. Check version agreement, dependency changes and all registered capabilities with `hermes plugins validate`.

## 5. Verify the integrated candidate

- [x] 5.1 Run the full suite and strict OpenSpec validation. Compare a clean installation with the original bridge. Verify timeout handling, command approval, foreground distillation, expansion and the background exclusions.
- [x] 5.2 Repeat the probes from group 1 with the installed candidate. Check the actual server response for a unique symbol in the nondefault member. Verify a worktree-only file locally.
- [x] 5.3 Capture the outgoing instructions for both policy states and a subagent. Verify the preserved notices, fallback advice, private diagnostics and rollback. Record the tested tree, commands and results without secrets.

## Workflow follow-up

- Submit a separate request to RepoWise for independent control of retrieval guidance. Check for an existing request first.
- Verify the completed change, sync the specifications and archive the change. Validate the resulting specifications and review the exact candidate diff.
- Repeat the smoke tests on the release commit. Verify the remote tag and release. Install from the exact published commit and check the plugin again.
- Open a catalog update with the full verified commit, version, capabilities and disclosures. Check the pull request and leave it open for maintainers.
