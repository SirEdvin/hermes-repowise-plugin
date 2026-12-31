# Tasks: Adaptive defaults for `0.3.0`

Use the isolated worktree for `enable-adaptive-defaults`. Start from the baseline in `design.md`. Work in order. For each behavior, demonstrate the failing case first. Repeat that check after the change. Do not edit the live installation or publish anything.

## 1. Prove discovery on the host

- [ ] 1.1 Record the baseline with `uv run --frozen --extra test pytest -q` and `openspec validate --all --strict --no-interactive`. Check the isolation rules in `tests/host-probe.md` for the process directory and all fixture roots. Refuse an enclosing checkout, workspace or index.
- [ ] 1.2 Identify the supported interface in `D1` before writing production code. Check every required field and positive identification of a single repository. If the interface is absent, record the gap and stop. Do not substitute private state or raw configuration.
- [ ] 1.3 Update `tests/host-probe.md` and `tests/host_probe/run.py` to use the complete `0.2.0` baseline. Export it with `git archive f89c564cb9521fa5c2f4c57d85ac2d0334d206e9 | tar -x -C "$baseline"` into an empty isolated directory. Verify `plugin.yaml` and all top-level Python modules against the commit.
- [ ] 1.4 Prove `D1` with direct local commands and the independent observer. Verify both profiles, delayed registration, the reload and both server modes. Record the interface, versions, limitations and redacted evidence in `tests/host-probe.md`. Stop before group 2 if any evidence is missing.

## 2. Make guidance independent of routing

- [ ] 2.1 Update `tests/test_policy.py` and `__init__.py` for `D2`. Split `test_original` into default, malformed and disabled cases. Test all accepted keys, invalid types, duplicate keys, unreadable files, absent helpers, remote terminals and unsupported hosts.
- [ ] 2.2 Exercise the default parent and child in `tests/test_core.py` and `tests/test_guidance.py`. Check tool selection without a server. Verify protected quotes, unknown layouts, silent startup, repeated passes and unchanged history. Keep `guidance.py` recognition narrow.
- [ ] 2.3 Update `README.md`, `tests/host-probe.md` and `tests/host_probe/run.py`. Replace the old default and rollback equivalence. Without settings, verify adaptive guidance and no generated file. Only rollback must match the unconfigured baseline for startup, resume, approval and terminal behavior.
- [ ] 2.4 Define the routing comparison in the probe. For the direct workspace fixture, expect `alpha` on the unconfigured baseline and rollback. Expect `beta` from the linked checkout on the candidate default and explicit profiles. Run this comparison after group 3. Check that only the profile with explicit consent reports totals.

## 3. Detect the server and protect workspace calls

- [ ] 3.1 Connect the proven source to `__init__.py`. Test `D3` in `tests/test_policy.py` with direct and absolute commands, explicit transport, disabled entries, wrappers, remote endpoints, relative roots and misleading project data. Verify no side effects.
- [ ] 3.2 Test the precedence of the explicit workspace, default key, custom launcher, server selector and `routing: off`. Check zero, one and multiple candidates, a conflicting root and profile reload. Document each override in `README.md`.
- [ ] 3.3 Update `adaptive.py` and `tests/test_policy.py` to separate server identity from routing. Verify single-repository calls remain unchanged. Test linked checkouts, hyphenated and shortened names, owner collisions, missing owners and mixed-case aliases.
- [ ] 3.4 Test map loss, malformed maps, duplicate aliases, ambiguous checkouts and explicit retries in `tests/host_probe/run.py`. In direct and deferred batches, verify zero implicit dispatches on uncertainty. Check explicit `repo`, `all`, `list_repos`, unrelated tools, approvals, call IDs and result order.

## 4. Preserve feedback and consent

- [ ] 4.1 Update `adaptive.py`, `evidence.py` and `tests/test_guidance.py` for single-repository evidence. Verify stable repeats and invalidation after edits, revision changes, missing paths, unknown freshness or a failed call. Never suppress a retry.
- [ ] 4.2 Exercise mixed results in both orders in `tests/host_probe/run.py`. Inspect the outgoing request for the correct result position, stale or partial targets and provider fallback. Test recovery, isolation, competing transformers and state eviction in `tests/test_policy.py`.
- [ ] 4.3 Test `tests/test_diagnostics.py` with absent, false, true and malformed consent. Verify no timing or totals by default. Check concurrent, missing, duplicate, blocked and executed events. Verify redaction in errors and logs, including a failed reporter.
- [ ] 4.4 Update `README.md` with single-repository feedback, limitations and measurement examples. Verify the documented settings against clean profiles and an unchanged explicit `0.2.0` profile. Compare requests with diagnostics on and off.

## 5. Verify the complete candidate

- [ ] 5.1 Align `plugin.yaml`, `pyproject.toml`, `uv.lock` and the version assertion in `tests/host_probe/run.py` with `0.3.0`. Check `uv lock --check`, `hermes plugins validate . --json` and actual registrations for each mode. Explain warnings and reject undeclared capabilities.
- [ ] 5.2 Repeat group 1 checks on a clean export. Run `python3 -I tests/host_probe/run.py --baseline <absolute-baseline-export>` with the Hermes interpreter and the isolation procedure. Compare real server selections and serialized requests for default, explicit and rollback profiles. Verify that no live files or Git hooks changed.
- [ ] 5.3 Record the exact candidate tree, versions, commands, results and limitations for independent review. Map every scenario to evidence. Report simulated model responses separately from real Hermes and RepoWise execution. Leave merge, publication and catalog updates outside this change.
