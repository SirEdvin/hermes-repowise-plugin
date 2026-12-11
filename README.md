# RepoWise for Hermes

This Hermes plugin gives a Hermes agent the hook-level help that RepoWise gives Claude Code.
The plugin sends Claude Code hook payloads to the installed `repowise-augment` and `repowise-rewrite` programs. It holds no RepoWise logic.

| Hermes hook | RepoWise event | Effect |
|---|---|---|
| `pre_llm_call` | `SessionStart`, `SubagentStart` | Adds the RepoWise session context to the first turn of a session or a subagent. |
| `transform_tool_result` | `PostToolUse`, `PostToolUseFailure` | Appends the RepoWise context text to the results of `read_file`, `search_files`, `patch`, `write_file`, RepoWise MCP tools and Git history commands in `terminal`. |
| `pre_tool_call` | `PreToolUse` | Replaces a foreground `terminal` command with the `repowise distill` command that `repowise-rewrite` returns. |

## Installation

1. Install `repowise` 0.64.0 or later, so that `repowise-augment` and `repowise-rewrite` are on `PATH`:

   ```sh
   uv tool install repowise
   ```

2. Index each repository:

   ```sh
   cd /path/to/repository
   repowise init
   ```

3. Add the RepoWise MCP server entry and the `AGENTS.md` block for Hermes. This plugin does not write them:

   ```sh
   repowise agents add --target=hermes
   ```

4. Link this directory into the Hermes plugin directory. For a profile, use `~/.hermes/profiles/<profile>/plugins/repowise`:

   ```sh
   ln -s /path/to/hermes-repowise-plugin ~/.hermes/plugins/repowise
   ```

5. Enable the plugin and check that `hermes plugins list` shows `repowise`:

   ```sh
   hermes plugins enable repowise
   hermes plugins list
   ```

To roll back, run `hermes plugins disable repowise`. The plugin writes no Hermes state.

## Limits

- The plugin registers no hooks when `repowise-augment` or `repowise-rewrite` is not on `PATH`. It writes one warning to the Hermes log.
- The plugin does nothing when the Hermes terminal backend is not `local`, because the hook programs read the repository from the Hermes host.
- A hook program that fails, writes output that is not valid, or exceeds its time limit (10 s for `repowise-augment`, 5 s for `repowise-rewrite`) changes nothing.
- The plugin appends the RepoWise context text and never replaces a tool result. It sets `REPOWISE_HOOK_UPDATED_OUTPUT=0` for the hook programs.

### Command rewrite

- `repowise-rewrite` reads the permission rules in `~/.claude/settings.json`, so a Claude Code `deny` or `ask` rule for a command stops its rewrite in Hermes too.
- Enable one command rewriter in a profile: with a second rewriter such as `rtk-rewrite`, Hermes keeps the command from the plugin that runs later.
- `distill.commands.enabled` in `.repowise/config.yaml` is true by default; run `repowise config set distill.commands.enabled false` to stop the rewrite in one repository.
- The plugin does not rewrite a `background` or `pty` call, because `repowise distill` buffers the output.
- Hermes applies its own command approval to the rewritten command.

### Tool result context

- Hermes keeps only the first string that a plugin returns from `transform_tool_result`, so another plugin that changes the same result, for example `security-guidance` on an edit, causes one of the two notes to be lost.

## Development

```sh
uv run --extra test pytest -q
```

The tests in `tests/` replace the subprocess call. `tests/data/` holds outputs and payloads recorded with `repowise` 0.64.0. The local paths and session IDs in the payloads are replaced with placeholders.

The OpenSpec changes are in `openspec/`. Run `openspec list` to see them. The writing rules for proposals, designs, specs and tasks are in `openspec/config.yaml`.

## License

MIT. See `LICENSE`. The plugin runs the AGPL-3.0 `repowise` programs as separate processes and does not include or import their code.
