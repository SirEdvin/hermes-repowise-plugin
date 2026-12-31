# Adaptive integration: host probe

## 0.3.0 discovery preflight

The export of `f4bc5b9` differs from `f89c564` only in the OpenSpec change. In a network-disabled container with Python `3.12.3` and `uv 0.11.8`:

- `uv run --frozen --extra test pytest -q`: 113 passed.
- `openspec validate --all --strict --no-interactive`: 5 passed, 0 failed.

The checkout and the original scratch directory both failed the isolation check. Use a clean export outside any checkout for the process directory. Before starting helpers, apply `check_parent` to each resolved directory **and** its ancestors. Check the process directory, disposable home, temporary directory and each new fixture root before setup. These checks passed in the container. Git, workspace and index markers each caused rejection in disposable fixtures. This preflight did not launch a server.

### Automatic discovery preflight

The explicit-only `0.3.0` comparison tree was `6b1238038f764b6062f8d544a2cade3625611008` (temporary Git index, `git archive`, matching manifest and modules). Its 137 tests and five strict OpenSpec checks passed. The previous tag and this snapshot both reached `alpha` with no workspace setting. The two profiles passed the five request comparisons and unattended approval checks.

Hermes `f1efaf662a` does not expose trusted launch arguments. Use the original server key, registry owner, local `stdio` status and a granted native `list_repos` call instead. A disposable observer captured the real plugin context before MCP registration. On separate profiles, test `atlas-demo` through `tap.py` and `repowise` directly. Verify both registered tool owners after discovery. A denied control raises `PermissionError`. Single-repository and filtered workspace controls advertise search but not inventory. Two concurrent calls and another after `discover_plugins(force=True)` returned matching data. Compare the decoded `result` with `structuredContent.result` (an object, not another JSON string). The relay saw three internal calls and one independent caller control. Direct and relay runs passed. These checks exercise host facilities, not plugin deduplication.

## Run the 0.3.0 probe

Start in a trusted checkout. Use the Python interpreter from the active Hermes dependency environment, not the plugin's pytest environment. Put Git, `hermes`, `repowise`, `repowise-augment` and `repowise-rewrite` on `PATH`. Use an isolated `TMPDIR` outside Git checkouts, indexes and workspaces. If the profile directory is versioned, use an isolated runner. The example tests the committed candidate at `HEAD`, not uncommitted changes.

```sh
set -eu
hermes --version
repowise --version
python3 -I -c 'import mcp, openai, ruamel.yaml; print(openai.__version__)'
scratch=$(mktemp -d "${TMPDIR:?}/repowise-probe.XXXXXXXX")
baseline=$(mktemp -d "$scratch/base.XXXXXXXX")
candidate=$(mktemp -d "$scratch/candidate.XXXXXXXX")
base=f89c564cb9521fa5c2f4c57d85ac2d0334d206e9
git archive "$base" | tar -x -C "$baseline"
for path in plugin.yaml __init__.py adaptive.py evidence.py guidance.py; do
    test "$(git hash-object "$baseline/$path")" = "$(git rev-parse "$base:$path")"
done
git archive HEAD | tar -x -C "$candidate"
(cd "$candidate" && TMPDIR="$scratch" python3 -I tests/host_probe/run.py --baseline "$baseline")
```

This is an opt-in integration test. The launcher must support `hermes --print-runtime-command` with the Python bootstrap. The probe uses that bootstrap with the selected environment's interpreter and a temporary `HERMES_INSTALL_STATE_DIR`. It does not repair or install dependencies.

The probe checks resolved roots and their ancestors before starting a helper. It refuses Git directories and worktree pointers, workspace markers, indexes and RepoWise dotenv files. A user configuration directory alone is fine. It creates a temporary home, profile, repositories and linked worktree for each run. It passes a fresh environment to the subprocesses. RepoWise runs offline with telemetry off. The test uses `repowise init --repos alpha,beta --no-prose --no-editor-setup --no-hook --no-save-key -y`. It verifies the real rewrite for `git status` and runs the expected argument vector. It also checks background and PTY exclusions and expands all 800 lines of a compacted sequence.

Omit `--baseline` to test only the candidate. Use `--mode` with one candidate mode to restrict the run. The probe checks that settings stay byte-for-byte unchanged or absent.

| Mode | Profile settings | Recognized guidance | Implicit query from linked `beta` | Totals |
| --- | --- | --- | --- | --- |
| `0.2.0` baseline | absent | original | `alpha` | none |
| `default` | absent, no grant | adaptive | `alpha` | none |
| `granted` | absent, `repowise` granted | adaptive | `beta` | none |
| `auto` | `atlas-demo` granted, diagnostics on | adaptive | `beta` | local |
| `off` | `routing: off`, `repowise` granted | adaptive | `alpha` | none |
| `workspace` | only `workspace` | adaptive | `beta`, server key `repowise` | none |
| `enabled` | original explicit profile with diagnostics | adaptive | `beta`, custom server key | local |
| `rollback` | `adaptive: false` with workspace and diagnostics | original | `alpha` | none |

The local HTTP peer supplies scripted Responses events, not model inference. Hermes uses a test key and a loopback URL. The witness records synthetic request inputs and the stdio relay records fixture arguments only in the temporary directory. Never install the witness in a real profile. No gateway, external provider, API credentials or live workspace is required.

## 0.3.0 candidate results

The host export used Git tree `8623264ea6033e9126797fb069d558f0aaa35a83` based on `f4bc5b9`. Only the checklist and this evidence file changed afterwards. Compare the runnable files with `export LC_ALL=C; sha256sum AGENTS.md plugin.yaml pyproject.toml uv.lock *.py tests/*.py tests/host_probe/*.py tests/data/*.json | sha256sum`. The digest was `783e6c38319c19287f9721f39b32f2ebdcba87e71abca55728a351f243ab76f2`.

- Python `3.14.9`, `uv 0.11.8`: `uv lock --check` passed. `uv run --frozen --extra test python -m pytest -q` passed 193 tests. `openspec validate --all --strict --no-interactive` passed both changes and all four specs. Apply the adaptive-defaults delta before the discovery delta. Both belong to the same candidate.
- Hermes `f1efaf662a`, OpenAI SDK `2.54.0`, RepoWise `0.64.1`: `hermes plugins validate . --json` passed with no validator warnings. The chat handle requires in-process execution. The CLI registers the setup action locally. The container launcher alone lacked `ruamel.yaml`; validation and setup used the installed dependency interpreter with the bootstrap from `hermes --print-runtime-command`.
- Ran `python3 -I tests/host_probe/run.py` with `--baseline <export> --mode default` and each other mode above. Checked the full manifest against the explicit configuration. The real client, servers and helpers ran in network-disabled containers. A loopback service supplied scripted model events. We did not test live gateway message delivery, external inference or an installed user profile.

### Discovery scenario evidence

| Behavior | Checks |
| --- | --- |
| Default server, no binding, explicit precedence, independent routing switch | Mode table; `test_select_key`, `test_no_lookup`, `test_unsupported_target`, `test_routing_setting` |
| One repository, hidden tool, failed first lookup, delayed registration, concurrent calls and reload | Preflight, `test_discover_late_and_guard`, `test_inventory_rejection`, `test_overlapping_reload`. The positive single-root envelope is synthetic because this server hides the tool. |
| Grant, refusal, cancellation and unsafe config | `tests/test_onboarding.py` and the CLI exercise below; `test_inventory_rejection` captures the denial notice with a fake chat handle. |
| Secondary member, linked checkout, explicit scope, mixed batches, ambiguous or lost map, owner mismatch | `dispatch` and `check_dispatch` in both modes, `test_mapping`, `test_wire_name`, `test_registry_failure`, `test_select_key`, `test_uncertain` |
| Provider recovery, repeats, single-root freshness, unknown targets, mixed results and isolation | `feedback`, `repeat`, `mixed_feedback`, `test_provider`, `test_single_evidence`, `test_result_only`, `test_freshness` and concurrent session tests |
| Consent, ownership, internal inventory exclusion, mixed and overlapping calls, errors, redaction | Mode table, `test_select_key`, `tests/test_diagnostics.py` and the host totals checked against the relay |

For setup, use a disposable profile with `atlas-demo`, an unrelated existing grant and a comment. Run `hermes repowise setup` in a pseudo-terminal. The prompt named the profile, key, persistent scope and write access. Noninteractive input, Enter and No preserved every byte. Yes appended only `atlas-demo`. A second run did not rewrite the file. Changing the file while the prompt was open preserved the concurrent edit and refused the stale grant. The test supplied synthetic answers, not real operator consent.

## What the boundary permits

- `AIAgent.run_conversation` uses the `openai-codex` provider with `codex_responses` and `gpt-6.3-astra`. `ctx.register_middleware('llm_request', ...)` sees the system instructions in the leading `developer` item, in `input[0].content[0].text`, not a top-level `instructions` field. This result is specific to the tested layout.
- The project boundary is rendered text, not a separate provenance field. Require the unique Hermes `# Project Context` introduction, the exact file label (`## ../AGENTS.md` here), and matching local file content. The observer records the original input. Only the guidance-enabled modes edit a copy. A bare heading or marker is not sufficient.
- The HTTP input must equal the original input except for this line. The test includes a fenced block inside the project, another in `SOUL.md`, and protected user, assistant and tool content. It checks a real `delegate_task` child and resumes the same session in a new agent from `SessionDB`. `pre_llm_call` reports a first turn for the parent and child, not for the resume. The original bridge supplies real `repowise-augment` text. The resume replays the original user context without appending it to the new turn.
- The generated line in `0.64.1` says `Repowise tool first`. The second fixture uses `Repowise MCP tool first` from `repowise-dev/repowise` at `dfe474738e1026753a3674f7c360c540106b3ce1`, `packages/core/src/repowise/core/agent_steer.py`. The deferred startup rule already includes `MCP` in both versions. Only the installed binary runs; the second case tests upstream wording, not an upstream installation.

## Dispatch evidence

In `enabled` mode, the installed and upstream cases use `atlas-demo` in direct and deferred mode respectively. A long key forces 64-character clamping in both modes, paired with an HTML `<pre>` example and a missing-body block. Both protected inputs must stay unchanged on the wire. The probe obtains names from the installed host, independently of the plugin. `tap.py` forwards each frame unchanged into `repowise mcp <workspace> --transport stdio`. The second server, `other`, is a control. Before repository queries in **every** mode, including baseline, both servers must report the synthetic workspace root, default, aliases, paths and default flags via `list_repos`.

1. The workspace default is `alpha`. The linked checkout belongs to `beta`. After server discovery, the probe changes the disposable inventory to test ambiguous, absent, malformed and unreadable maps. It restores the original before checking feedback. Explicit and verified automatic workspaces select a repository.
2. Hermes splits the local `tool_call` batch and assigns call IDs. Use `tool_request` on the **underlying name** for the argument change. `pre_tool_call` sees the effective arguments. It can block an unresolved item or request native approval. Do not redispatch the wrapper or rely on a middleware exception to stop execution.
3. Compare the guard IDs, original arguments in replay, ordered results and actual `tools/call` frames. Independent servers can run concurrently. Successful results must identify `src/beta.py::OnlyBeta` or `src/alpha.py::OnlyAlpha`. Explicit `alpha`, `repo: all`, `list_repos` and the other server pass unchanged, once each.
4. Check the frame snapshot before each explicit retry. The unresolved search must not reach either server. Its paired result must request an alias. The explicit `beta` retry must succeed. A separate `approve` directive must trigger Hermes's unattended refusal, including after routing. This checks denial, not an interactive grant.

Expect five request comparisons per profile. Each full matrix exercises six dispatch cases: 37 guarded items, 26 caller frames, five unresolved items and six approval refusals. Automatic discovery adds exactly one inventory frame. These counts exclude the two independent inventory controls. The implicit `OnlyAlpha` search from beta must return only the fuzzy beta symbol, not the exact alpha hit. The baseline, default and rollback must return the exact alpha symbol, not just echo the query. The observer also asks for native approval of a terminal call.

The feedback turn adds a worktree-only file. Check the partial context, two `no-llm-provider` replies, an invalid alias and the local read. The test server names do not match the legacy result helper. An independent transformer appends a note. Verify the original output plus that note, one user turn and the advice in the next developer text. Check the local counters against dispatches. The startup relay can also return no output or delay past the real timeout. A fresh session with no startup output repeats a context request. Both calls must reach the server. Unit tests cover controlled clocks, private sentinel values, provider recovery and concurrent sessions.
