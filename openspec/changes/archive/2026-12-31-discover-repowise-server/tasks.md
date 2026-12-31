# Tasks: Automatic discovery

Build both changes for `0.3.0`. Use the completed `enable-adaptive-defaults` tree as the baseline. Sync its specs first at archive time. Work in order. Do not edit the live installation or publish anything.

## 1. Prove discovery on the host

- [x] 1.1 Export the reviewed explicit-only baseline with `git archive`. Check its manifest and modules. Repeat the isolated baseline checks from `tests/host-probe.md`.
- [x] 1.2 Prove `ctx.call_mcp` with a disposable grant and a denied key. Compare a workspace, a filtered workspace and a single repository. Check registry ownership and local transport. Stop if the host cannot enforce the trust checks.
- [x] 1.3 Repeat `D1` with direct commands and the observer. Check separate profiles, delayed registration, reload and overlapping calls. Count internal and caller frames separately. Record redacted evidence in `tests/host-probe.md`. Stop if the safety checks fail.

## 2. Integrate discovery

- [x] 2.1 Test `routing` and server selection in `__init__.py`. Check invalid files, explicit opt-out, unsupported hosts and verified guidance without a binding.
- [x] 2.2 Implement `D5`. Prove the full access prompt, refusal, cancellation, profile isolation, concurrent edits and an idempotent grant. Test the setup command in a disposable profile.

## 3. Detect the server and protect workspace calls

- [x] 3.1 Connect the native client in `__init__.py`. Test absent and filtered tools, grants, denial, timeout, malformed envelopes, contradictory modes, unsafe paths and remote servers in `tests/test_policy.py`. Prove bounded attempts and no recursion.
- [x] 3.2 Test the `repowise` default, a custom `server`, an absent key, explicit workspaces and `routing: off`. Check no scans, no grants written during discovery, explicit calls without discovery and isolation on reload. Document grants and overrides in `README.md`.
- [x] 3.3 Update `adaptive.py` and `tests/test_policy.py` to separate server identity from routing. Verify single-repository calls remain unchanged. Test linked checkouts, hyphenated and shortened names, owner collisions, missing owners and mixed-case aliases.
- [x] 3.4 Test map loss, malformed maps, duplicate aliases, ambiguous checkouts and explicit retries in `tests/host_probe/run.py`. In direct and deferred batches, verify zero implicit dispatches on uncertainty. Check explicit `repo`, `all`, `list_repos`, unrelated tools, approvals, call IDs and result order.

- [x] 3.5 Verify the implicit query reaches `alpha` on the baseline, rollback and ungranted profiles. Verify `beta` from the linked checkout with authorized discovery or explicit settings. Check that only consenting profiles report totals.

## 4. Preserve feedback and consent

- [x] 4.1 Update `adaptive.py`, `evidence.py` and `tests/test_guidance.py` for single-repository evidence. Check result-only advice without a verified root. With a verified root, test stable repeats and invalidation after edits, revision changes, missing paths, unknown freshness or a failed call. Never suppress a retry.
- [x] 4.2 Exercise mixed results in both orders in `tests/host_probe/run.py`. Inspect the outgoing request for the correct result position, stale or partial targets and provider fallback. Test recovery, isolation, competing transformers and state eviction in `tests/test_policy.py`.
- [x] 4.3 Test `tests/test_diagnostics.py` with absent, false, true and malformed consent. Verify no timing or totals by default. Exclude discovery from totals and timing. Check concurrent, missing, duplicate, blocked and executed events. Verify redaction in errors and logs, including a failed reporter.
- [x] 4.4 Update `README.md` with single-repository feedback, limitations and measurement examples. Verify the documented settings against clean profiles and an unchanged explicit `0.2.0` profile. Compare requests with diagnostics on and off.

## 5. Verify the complete candidate

- [x] 5.1 Verify the manifest, package, lock, plugin validation and actual registrations. Repeat the isolated tests and strict validation.
- [x] 5.2 Compare the direct dispatches and requests with the baseline for default, explicit and rollback profiles. Check that live files and Git hooks did not change.
- [x] 5.3 Record the exact candidate tree, versions, commands, results and limitations for independent review. Map every scenario to evidence. Report simulated model responses separately from real Hermes and RepoWise execution. Leave merge, publication and catalog updates outside this change.
