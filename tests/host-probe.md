# Adaptive integration: host probe

Baseline: Hermes Agent `1.1.2+2845.g958a682` (`958a682d22feafc6d93a7037f24b51b8128f000a`, Python `3.14.9`, OpenAI SDK `2.54.0`) and RepoWise `0.64.1`. Before the probe, `uv run --frozen --extra test pytest -q` passed all 39 bridge tests.

## Run the probe

Use a trusted checkout. Put Git, the installed `hermes` launcher, `repowise`, `repowise-augment` and `repowise-rewrite` on `PATH`. Use the Python interpreter from the active Hermes dependency environment, not the plugin's pytest environment. Run from the repository root:

```sh
hermes --version
repowise --version
python3 -I -c 'import mcp, openai, ruamel.yaml; print(openai.__version__)'
baseline=$(mktemp -d)
git archive f98fcdfc4b40acd5c97fe3b085fb0214ea8dafff __init__.py plugin.yaml | tar -x -C "$baseline"
python3 -I tests/host_probe/run.py --baseline "$baseline"
```

This is an opt-in integration test. The launcher must support `hermes --print-runtime-command` with the Python bootstrap. The probe uses that bootstrap with the selected environment's interpreter and a temporary `HERMES_INSTALL_STATE_DIR`. It does not repair or install dependencies.

The probe creates a temporary home, profile, repositories and linked worktree for each run. It passes a fresh environment to the subprocesses. RepoWise runs offline with telemetry off. The test uses `repowise init --repos alpha,beta --no-prose --no-editor-setup --no-hook --no-save-key -y`. It verifies the real rewrite for `git status` and runs the expected argument vector. It also checks background and PTY exclusions and expands all 800 lines of a compacted sequence.

Omit `--baseline` to test only the candidate. Use `--mode default`, `--mode enabled` or `--mode rollback` for a subset. Default has no settings. Rollback explicitly disables the policy with diagnostics still requested. Both must match the original bridge, including an unscoped search and no measurement output.

The local HTTP peer supplies scripted Responses events, not model inference. Hermes uses a test key and a loopback URL. The witness records synthetic request inputs and the stdio relay records fixture arguments only in the temporary directory. Never install the witness in a real profile. No gateway, external provider, API credentials or live workspace is required.

## What the boundary permits

- `AIAgent.run_conversation` uses the `openai-codex` provider with `codex_responses` and `gpt-6.3-astra`. `ctx.register_middleware('llm_request', ...)` sees the system instructions in the leading `developer` item, in `input[0].content[0].text`, not a top-level `instructions` field. This result is specific to the tested layout.
- The project boundary is rendered text, not a separate provenance field. Require the unique Hermes `# Project Context` introduction, the exact file label (`## ../AGENTS.md` here), and matching local file content. The observer records the original input. Only the candidate edits a copy. A bare heading or marker is not sufficient.
- The HTTP input must equal the original input except for this line. The test includes a fenced block inside the project, another in `SOUL.md`, and protected user, assistant and tool content. It checks a real `delegate_task` child and resumes the same session in a new agent from `SessionDB`. `pre_llm_call` reports a first turn for the parent and child, not for the resume. The original bridge supplies real `repowise-augment` text. The resume replays the original user context without appending it to the new turn.
- The generated line in `0.64.1` says `Repowise tool first`. The second fixture uses `Repowise MCP tool first` from `repowise-dev/repowise` at `dfe474738e1026753a3674f7c360c540106b3ce1`, `packages/core/src/repowise/core/agent_steer.py`. The deferred startup rule already includes `MCP` in both versions. Only the installed binary runs; the second case tests upstream wording, not an upstream installation.

## Dispatch evidence

The probe sets `tools.tool_search.enabled` to `off` for the installed wording and `on` for the upstream wording. It checks the exposed schemas and uses the full agent path in both cases. `tap.py` forwards each frame unchanged into `repowise mcp <workspace> --transport stdio`. There are two connections to the same test workspace. Only `atlas` is in scope. `other` is a control.

1. The workspace default is `alpha`. The linked checkout belongs to `beta`. After server discovery, the probe changes the disposable inventory to test ambiguous, absent, malformed and unreadable maps. It restores the original before checking feedback. Only the candidate selects a repository.
2. Hermes splits the local `tool_call` batch and assigns call IDs. Use `tool_request` on the **underlying name** for the argument change. `pre_tool_call` sees the effective arguments. It can block an unresolved item or request native approval. Do not redispatch the wrapper or rely on a middleware exception to stop execution.
3. Compare the guard IDs, original arguments in replay, ordered results and actual `tools/call` frames. Independent servers can run concurrently. Successful results must identify `src/beta.py::OnlyBeta` or `src/alpha.py::OnlyAlpha`. Explicit `alpha`, `list_repos` and the other server pass unchanged, once each.
4. Check the frame snapshot before each explicit retry. The unresolved search must not reach either server. Its paired result must request an alias. The explicit `beta` retry must succeed. A separate `approve` directive must trigger Hermes's unattended refusal, including after routing. This checks denial, not an interactive grant.

Expect five request comparisons per profile. Each enabled route exercises five dispatch cases: 29 guarded items, 20 server calls, four unresolved items and five approval refusals. The observer also asks for native approval of a terminal call.

The feedback turn adds a worktree-only file. Check the partial context, two `no-llm-provider` replies, an invalid alias and the local read. The server name `atlas` does not match the legacy result helper. An independent transformer appends a note. Verify the original output plus that note, one user turn and the advice in the next developer text. Check the local counters against dispatches. The startup relay can also return no output or delay past the real timeout. A fresh session with no startup output repeats a context request. Both calls must reach the server. Unit tests cover controlled clocks, private sentinel values, provider recovery and concurrent sessions.
