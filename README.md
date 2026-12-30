# RepoWise for Hermes

This Hermes plugin gives a Hermes agent the hook-level help that RepoWise gives Claude Code.
The plugin sends Claude Code hook payloads to the installed `repowise-augment` and `repowise-rewrite` programs. By default it only translates these payloads.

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

## Optional adaptive policy (0.2.0)

Use a trusted local profile and one RepoWise workspace server. Configure that server separately, for example as `atlas` running `repowise mcp /srv/workspace`. In the **profile directory** (`$HERMES_HOME`, not the project), create `repowise.json`:

```json
{"adaptive": true, "workspace": "/srv/workspace", "server": "atlas"}
```

Use the absolute root containing `.repowise-workspace.yaml`. The server name defaults to `repowise`. Both settings must refer to the same trusted inventory as the running server. Restart the server after changing membership. The plugin rereads the map; it cannot force a running server to reload it. Do not let untrusted projects write the profile or workspace map.

Use the **original** `mcp_servers` key (ASCII letters, digits, `_` and `-`), not a tool name. On the tested host `atlas-demo` becomes `atlas_demo` in tool names, and Hermes shortens names over 64 characters. The plugin matches that spelling per method and checks the registry's original toolset at call time. Avoid colliding keys such as `atlas-demo` and `atlas_demo`: Hermes can register only one owner for a name. The plugin leaves another owner's calls alone. If a matching name has no verifiable owner, an implicit query stops rather than using the default.

With `alpha` as the default and a linked worktree of `beta`, try these arguments to `mcp__atlas__search_codebase`:

1. From `beta/src`, send `{"query":"OnlyBeta","mode":"symbol"}`. The plugin adds `repo: beta` before dispatch. It uses Git's checkout and common directory, not the directory name.
2. If the inventory is unavailable or ambiguous, the unscoped call stops. Use `mcp__atlas__list_repos`, then retry with `{"query":"OnlyBeta","mode":"symbol","repo":"beta"}`. Local reads still work.

This applies to known repository queries on the named server, including items in a local `tool_call` batch. An explicit alias (including `repo: all` for workspace search) wins. It does not redirect other servers, workspace-only methods or writes. It is not an authorization boundary.

### What changes in a fresh session

Restart the Hermes process that loads the plugin, then start a **new** session. The tested host is Hermes `1.1.2+2845.g958a682` with RepoWise `0.64.1`. The policy needs Hermes request middleware, the start, finish and session-end hooks, its local cwd resolver and YAML reader. If an interface is missing, a warning says the policy is unavailable. Invalid or absent settings leave the original bridge in place, **without routing protection**.

- The first parent or child turn can read a known file directly. It gets guidance for discovery, relationships, decisions and cross-file synthesis. Other startup text stays intact. A resumed conversation retains its old startup text.
- The tested `codex_responses` layout has a leading developer `input_text`. The plugin checks the rendered header, relative label and local file. It recognizes the complete generated block with either `Repowise tool first` or `Repowise MCP tool first`. The block must lead the first `AGENTS.md` file, optionally after a plain alias line like `Alias: atlas.`. With other preambles, quotations or a changed body it leaves the rule alone. This is a text boundary, not a host provenance field. Other layouts do not get project changes or result advice.
- After a query, check the selected checkout when results are partial, stale, failed or uncertain. The plugin checks Git revisions and up to 32 affected paths without rebuilding the index. It does not claim that all files are current. After `no-llm-provider`, use search or context for that member until synthesis succeeds. A retry still runs. A repeat with unchanged evidence can get a reuse note.
- Advice accompanies recent results in a copy of the outgoing developer text. It never replaces a tool result or adds a user turn. The original helper still competes for the first result transformation. The adaptive advice does not depend on winning it. No plugin can prevent another transformer from discarding the original data.

To restore the original bridge, set `adaptive` to `false` or remove `repowise.json`, restart Hermes and start a fresh session. No checkout or index migration is necessary. For an installation rollback, restore the previous plugin pin.

### Optional diagnostics and data access

Set `"diagnostics": true` alongside `"adaptive": true` to request local INFO summaries. Restart the host. A turn with measurements can produce a line like this:

```text
repowise totals: {"search_codebase": {"duplicates": 1, "elapsed_ms": 6000, "executed": 3, "matched": 2, "prevented": 1, "repeated": 2, "success": 3, "unknown": 1}}
```

`matched` calls have both start and finish events. `elapsed_ms` sums their elapsed times; concurrent intervals overlap. It is not user wait time. `unknown` counts missing starts. `duplicates` counts repeat finish events, not repeated queries. The other outcomes are `failed`, `fallback`, `partial` and `miss`. `resolved`, `missing` and `stale` are independent counts. Zero counters can be absent.

The plugin reports only totals for known methods. It does not report identifiers, aliases, arguments, content, paths or environment values. It adds no external reporter, database or transcript. Hermes controls its log level, retention and any log forwarding. A report failure does not affect a tool. Without diagnostics, the plugin does not time calls or report totals.

Each registration keeps up to 64 sessions in memory. It evicts idle sessions after 30 minutes on access. Each session has up to 128 entries per table. Hermes `on_session_end` ends a turn: the plugin drops call records and verification notes. It keeps temporary query, evidence and member fingerprints until session finalization or eviction. No answers are cached.

The middleware can see tool arguments and the full outgoing model request. The hooks see session and call IDs, results and errors. Processing stays local. The next provider request can include advice and names from the requested targets. The original bridge sends startup IDs and the working directory to `repowise-augment`. It can also send matching tool arguments, file and search content, edits, commands, results and errors. `repowise-rewrite` receives foreground commands, session ID and working directory. Both local subprocesses inherit the host environment. Trust these programs and the configured server before enabling the plugin. Diagnostics do not change what the helpers receive.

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
uv run --frozen --extra test pytest -q
hermes plugins validate .
```

The bridge unit tests replace the subprocess call. `tests/data/` holds outputs and payloads recorded with `repowise` 0.64.0. The local paths and session IDs in the payloads are replaced with placeholders.

See [the isolated host probe](tests/host-probe.md) for real dispatch and request checks. The manifest declares all optional capabilities. The validator uses a clean profile, so it can warn that four hooks and two middleware registrations are absent. The enabled probe checks the complete lists.

The OpenSpec changes are in `openspec/`. Run `openspec list` to see them. The writing rules for proposals, designs, specs and tasks are in `openspec/config.yaml`.

## License

MIT. See `LICENSE`. The plugin runs the AGPL-3.0 `repowise` programs as separate processes and does not include or import their code.
