# Proposal

## Why

RepoWise gives Claude Code hook-level help: session context, tool-result context and shell command rewrites.
RepoWise gives Hermes only an MCP server and an `AGENTS.md` block, so a Hermes agent does not get that help.
Hermes plugin hooks now carry the data that the RepoWise hook programs need.

## What Changes

- Add a Hermes plugin with the name `repowise`.
- The plugin sends Claude Code payloads to the installed `repowise-augment` and `repowise-rewrite` programs.
- The plugin adds the RepoWise session context to the first turn of a session and of a subagent.
- The plugin appends the RepoWise context text to the results of file, search, edit and RepoWise MCP tools.
- The plugin replaces a `terminal` command with the command that `repowise-rewrite` returns.
- The plugin does nothing when the hook programs are not installed.

Out of scope:

- The MCP server entry and the `AGENTS.md` block. The upstream command `repowise agents add --target=hermes` writes them.
- The RepoWise skills and slash commands.
- The Claude Code `Stop` hook (`repowise-augment --decision-stop`).
- Replacement of a tool result (`updatedToolOutput`).
- Plugin settings. `.repowise/config.yaml` in each repository controls the RepoWise behavior.
- A non-local terminal backend.

## Capabilities

### New Capabilities

- `hook-bridge`: Translation between Hermes plugin hooks and the RepoWise hook programs for Claude Code.

### Modified Capabilities

None.

## Impact

- New files in this repository: `plugin.yaml`, `__init__.py`, `pyproject.toml`, `tests/` and an updated `README.md`.
- Runtime dependency: the `repowise` package, version 0.64.0 or later, installed on `PATH`. The plugin starts its programs as subprocesses and does not import them.
- Hermes hooks in use: `pre_llm_call`, `pre_tool_call` and `transform_tool_result`.
- Each bridged tool call starts one subprocess. The measured time is 0.1 s for most calls and 1 s for a search.
- No change to Hermes, to RepoWise or to a Hermes configuration file.
