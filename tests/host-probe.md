# Adaptive integration: host probe

Baseline: Hermes Agent `1.1.2+2845.g958a682` (`958a682d22feafc6d93a7037f24b51b8128f000a`, Python `3.14.9`, OpenAI SDK `2.54.0`) and RepoWise `0.64.1`. Before the probe, `uv run --frozen --extra test pytest -q` passed all 39 bridge tests.

## Run the probe

Use a trusted checkout. Put Git, the installed `hermes` launcher, `repowise`, `repowise-augment` and `repowise-rewrite` on `PATH`. Use the Python interpreter from the active Hermes dependency environment, not the plugin's pytest environment. Run from the repository root:

```sh
hermes --version
repowise --version
python3 -I -c 'import mcp, openai, ruamel.yaml; print(openai.__version__)'
python3 -I tests/host_probe/run.py
```

This is an opt-in integration test. The launcher must support `hermes --print-runtime-command` with the Python bootstrap. The probe uses that bootstrap with the selected environment's interpreter and a temporary `HERMES_INSTALL_STATE_DIR`. It does not repair or install dependencies.

The probe creates a temporary home, profile, repositories and linked worktree for each run. It passes a fresh environment to the subprocesses. RepoWise runs offline with telemetry off. The test uses `repowise init --repos alpha,beta --no-prose --no-editor-setup --no-hook --no-save-key -y`. It checks the real `repowise-rewrite` response for `git status` without executing the returned command.

The local HTTP peer supplies scripted Responses events, not model inference. Hermes uses a test key and a loopback URL. The witness records synthetic request inputs and the stdio relay records fixture arguments only in the temporary directory. Never install the witness in a real profile. No gateway, external provider, API credentials or live workspace is required.

## What the boundary permits

- `AIAgent.run_conversation` uses the `openai-codex` provider with `codex_responses` and `gpt-6.3-astra`. `ctx.register_middleware('llm_request', ...)` sees the system instructions in the leading `developer` item, in `input[0].content[0].text`, not a top-level `instructions` field. This result is specific to the tested layout.
- The project boundary is rendered text, not a separate provenance field. Require the unique Hermes `# Project Context` introduction, the exact file label (`## ../AGENTS.md` here), and matching local file content. The witness checks the trusted fixture before it changes one line in a copy. A bare heading or marker is not sufficient. Leave ambiguous layouts alone.
- The HTTP input must equal the original input except for this line. The test includes a fenced block inside the project, another in `SOUL.md`, and protected user, assistant and tool content. It checks a real `delegate_task` child and resumes the same session in a new agent from `SessionDB`. `pre_llm_call` reports a first turn for the parent and child, not for the resume. The original bridge supplies real `repowise-augment` text. The resume replays the original user context without appending it to the new turn.
- The generated line in `0.64.1` says `Repowise tool first`. The second fixture uses `Repowise MCP tool first` from `repowise-dev/repowise` at `dfe474738e1026753a3674f7c360c540106b3ce1`, `packages/core/src/repowise/core/agent_steer.py`. The deferred startup rule already includes `MCP` in both versions. Only the installed binary runs; the second case tests upstream wording, not an upstream installation.

## Dispatch evidence

The probe sets `tools.tool_search.enabled` to `off` for the installed wording and `on` for the upstream wording. It checks the exposed schemas and uses the full agent path in both cases. `tap.py` forwards each frame unchanged into `repowise mcp <workspace> --transport stdio`. There are two connections to the same test workspace. Only `atlas` is in scope. `other` is a control.

1. The workspace default is `alpha`. The test verifies the linked checkout belongs to `beta`. The witness accepts a **fixture** list of candidates, not a production resolver. The test also supplies two candidates, a missing list and invalid JSON. It does not damage the server's workspace file.
2. Hermes splits the local `tool_call` batch and assigns call IDs. Use `tool_request` on the **underlying name** for the argument change. `pre_tool_call` sees the effective arguments. It can block an unresolved item or request native approval. Do not redispatch the wrapper or rely on a middleware exception to stop execution.
3. Compare the guard IDs, original arguments in replay, ordered results and actual `tools/call` frames. Independent servers can run concurrently. Successful results must identify `src/beta.py::OnlyBeta` or `src/alpha.py::OnlyAlpha`. Explicit `alpha`, `list_repos` and the other server pass unchanged, once each.
4. Check the frame snapshot before each explicit retry. The unresolved search must not reach either server. Its paired result must request an alias. The explicit `beta` retry must succeed. A separate `approve` directive must trigger Hermes's unattended refusal, including after routing. This checks denial, not an interactive grant.

Observed per run: five request-boundary checks, four dispatch cases, 23 guarded MCP items and 16 server calls. Three unresolved items and four approval challenges did not dispatch. This proves the host interfaces, not the adaptive implementation. When testing the candidate, replace the witness decisions with the candidate's policy. Keep the capture, approval challenge and server assertions independent of that policy.
