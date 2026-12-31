# Tasks: Adaptive guidance for `0.3.0`

Use the isolated worktree. Test each changed behavior before and after the change. Do not edit live installations or publish anything.

## 1. Establish the baseline

- [x] 1.1 Record the baseline with `uv run --frozen --extra test pytest -q` and `openspec validate --all --strict --no-interactive`. Check the isolation rules in `tests/host-probe.md` for the process directory and all fixture roots. Refuse an enclosing checkout, workspace or index.

## 2. Separate guidance from routing

- [x] 2.1 Test and implement D1 and D2 in `tests/test_policy.py`, `tests/test_core.py`, `tests/test_guidance.py` and `__init__.py`. Cover default parent and child sessions, protected text, unknown layouts, silent startup, repeated passes and unchanged history. Check malformed settings, opt-out, missing helpers, remote terminals and unsupported hosts.
- [x] 2.2 Verify workspace-only consent, custom and default keys, explicit retries and existing `0.2.0` settings. Test absent, false, true and malformed diagnostic consent, redaction and failed reports. Keep unconfigured calls unchanged.

## 3. Verify the candidate

- [x] 3.1 Align `plugin.yaml`, `pyproject.toml`, `uv.lock` and the probe with `0.3.0`. Check `uv lock --check`, `hermes plugins validate . --json` and registrations. Explain optional capability warnings.
- [x] 3.2 Update `tests/host_probe/run.py` and `tests/host-probe.md` for D3. Export the complete baseline with `git archive` and verify all plugin modules and the manifest. Run the isolated probe. Require `alpha` without a workspace and `beta` from its linked checkout with routing. Verify consent, approvals, history and no generated settings.
- [x] 3.3 Update `README.md` for upgrade, rollback, limitations and measurements. Repeat the baseline checks on a clean export. Record versions, commands, candidate identity, evidence and limitations for review.
