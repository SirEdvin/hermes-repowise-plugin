# Design

## Context

See `proposal.md` for the motivation. These facts shape the approach:

- The RepoWise plugin for Claude Code contains no logic. Its `hooks.json` sends the Claude Code payload to `repowise-augment` and `repowise-rewrite` on standard input.
- `repowise-augment --client` accepts only `codex` and `cursor`. The default dialect is Claude Code, with the tool names `Read`, `Edit`, `Write`, `Grep`, `Glob` and `Bash`.
- Hermes shell hooks cannot do this work. Their event names are different, and `post_tool_call` ignores the returned value.
- A Hermes `pre_tool_call` callback that raises an exception or exceeds `plugins.hook_callback_timeout` blocks the tool call.
- Hermes tool hooks do not carry a working directory.
- `transform_tool_result` uses the first string that a plugin returns. Hermes ignores the strings from other plugins for that call.
- `repowise` has the AGPL-3.0 license.

A test with `repowise` 0.64.0 and hand-made Claude Code payloads returned correct output for `SessionStart`, `SubagentStart`, the stale-read notice, the wrong-path notice and the command rewrite.

## Goals / Non-Goals

**Goals:**

- One Python module that translates in the two directions and holds no RepoWise logic.
- Behavior that follows upstream when `repowise` gets an update, without a change to the plugin.

**Non-Goals:**

- A `--client hermes` adapter in upstream `repowise`.
- Support for Windows and for the Hermes `PowerShell` path.

## Decisions

### D1. Speak the Claude Code dialect to the installed programs

The plugin builds a Claude Code payload and starts `repowise-augment` or `repowise-rewrite` with no `--client` option.

- Alternative: import `repowise.cli` in the Hermes process. Rejected: it binds the plugin to private functions, loads AGPL-3.0 code into Hermes and adds import time to each session.
- Alternative: add a `hermes` adapter upstream. Rejected for this change: it needs an upstream release. The payload translation stays the same if upstream adds the adapter later.

### D2. Hook mapping

| Claude Code event | Hermes hook | Condition |
|---|---|---|
| `SessionStart` | `pre_llm_call` | `is_first_turn` is true and `parent_session_id` is empty |
| `SubagentStart` | `pre_llm_call` | `is_first_turn` is true and `parent_session_id` is not empty |
| `PreToolUse` | `pre_tool_call` | tool is `terminal` |
| `PostToolUse` | `transform_tool_result` | `status` is not `error` |
| `PostToolUseFailure` | `transform_tool_result` | `status` is `error` |

- `pre_llm_call` adds text to the user message, so the system prompt cache stays valid.
- Alternative for the session context: `ctx.register_system_prompt_section`. Rejected: the block changes with the index state, and a change breaks the prompt cache.
- Alternative for the tool result: `post_tool_call`. Rejected: Hermes ignores its returned value.
- A resumed session has `is_first_turn` false, so the session context does not fire again. The context from the first turn is in the stored message.

### D3. One translation table

One dictionary maps each Hermes tool name to a Claude Code tool name and a function that builds `tool_input`. The specification lists the pairs in the requirement "Tool name translation".

- `search_files` selects `Grep` or `Glob` from the `target` argument.
- The plugin makes each `path` absolute against the working directory, because Claude Code sends absolute paths.
- The plugin parses the Hermes result string as JSON to build `tool_response`. If the result is not a JSON object, the plugin sends the string.
- Hermes reports a missing file as `File not found: <path>`. Upstream matches the exact Claude Code text `File does not exist.`, so the plugin sends that text.

### D4. Working directory

The plugin calls `agent.runtime_cwd.resolve_agent_cwd()` for the `cwd` field. This function is in the Hermes public API list for plugins. A `terminal` call with a `workdir` argument uses that directory.

### D5. Append context, do not replace output

The plugin returns `result + "\n\n" + additionalContext` from `transform_tool_result`. The plugin sets `REPOWISE_HOOK_UPDATED_OUTPUT=0`, so upstream never offers a replacement.

- Alternative: translate `updatedToolOutput` back to the Hermes result shape. Rejected for this change: it needs a reverse translation for each tool and no test data exists.

### D6. Rewrite without a second prompt

The plugin sends `permission_mode: "bypassPermissions"` and returns `{"action": "modify", "args": {"command": ...}}`. Hermes then applies its own command approval to the new command.

- With this mode, upstream leaves the command unchanged when the repository rules ask for a prompt.
- Alternative: return `{"action": "approve"}` when upstream answers `ask`. Rejected: one callback returns one directive, so the plugin cannot return `modify` and `approve` together.
- Alternative: rewrite only when upstream answers `allow` in the default mode. Rejected: test and build commands answer `ask`, and they give the largest output saving.
- The plugin does not rewrite a `background` or `pty` call. `repowise distill` buffers the output, and that breaks live output and interactive input.

### D7. Fail open in the plugin

Each callback has one `try`/`except` that returns `None`. The subprocess time limits are in the specification, in the requirement "Fail open". These limits are below the Hermes default of 30 seconds for `plugins.hook_callback_timeout`, so the fail-closed path of `pre_tool_call` does not start.

### D8. Inactive conditions

- `register` calls `shutil.which` for the two programs one time. The installed `rtk-rewrite` plugin uses the same pattern.
- Each callback reads `TERMINAL_ENV` and returns `None` when the value is not `local`. The hook programs read the repository from the Hermes host, and a remote backend has a different file system.

### D9. Files

- `plugin.yaml`: `name: repowise` and `provides_hooks` with the three hooks.
- `__init__.py`: `register`, three callbacks, the translation table and one subprocess function.
- `tests/`: `pytest` tests that replace the subprocess function and assert on the payload and on the returned value.
- `pyproject.toml`: test configuration only, as in `hermes-memos-posting-plugin`.
- `README.md`: installation, the upstream command for MCP and `AGENTS.md`, and the limits.

## Risks / Trade-offs

- [Another plugin returns a string from `transform_tool_result` for the same call, for example `security-guidance` on an edit] → One of the two notes is lost. The `README.md` states this limit.
- [The quoting in `repowise distill '<chain>'` hides a dangerous command from the Hermes approval patterns] → Checked: `detect_dangerous_command` flags `rm -rf` and `git push --force` inside the rewritten form. Upstream also does not rewrite a chain that contains `rm -rf` or `git push --force`.
- [`repowise-rewrite` reads the permission rules in `~/.claude/settings.json`] → Claude Code rules change the rewrite decision in Hermes. The `README.md` states this.
- [A second plugin, for example `rtk-rewrite`, also rewrites the `terminal` command] → Hermes keeps the command from the later plugin. The `README.md` tells the user to enable one command rewriter in a profile.
- [`resolve_agent_cwd()` returns the wrong directory in a subagent, a gateway session or a Kanban worker] → A task records the value in a subagent. This change does not test a gateway session or a Kanban worker. A wrong directory makes the hook programs silent; it does not make them wrong.
- [Each bridged tool call starts a subprocess] → 0.1 s for most calls and 1 s for a search. Upstream has the same cost in Claude Code.
- [An upstream release changes the payload] → The tests use recorded payloads from version 0.64.0. A failure after an update shows as silence, not as an error.
- [The search rescue returned no output in the test] → The `tool_response` shape for `Grep` comes from the upstream source only. A task records a live result.

## Migration Plan

1. Install `repowise` and run `repowise init` in a repository.
2. Link this directory into the Hermes plugin directory and enable the plugin `repowise`.
3. To roll back, disable the plugin. The plugin writes no Hermes state.

## Open Questions

- Does the shape of a Hermes MCP tool result let `repowise-augment` read the RepoWise response? A wrong shape loses only the served-read credit.
