# Design: Ask the selected server for its inventory

## Context

Hermes does not expose a trusted launch description to plugins. Inventory discovery needs the original server key and a grant, not the command line. The selected key identifies the server. An inventory reply supplies data, not permission.

## Goals / Non-Goals

Reuse the current registration, guidance, ownership checks and workspace guard. Do not add a connection, daemon, configuration parser or server scan. Do not infer the executable, launcher or physical location from a reply. Do not inspect credentials or private host state.

## Decisions

### D1. Prove the native call

A disposable test used Hermes `f1efaf662a`, Python `3.14.9` and RepoWise `0.64.1`. It used real local servers in a container without external network access.

- The plugin called `ctx.call_mcp` with the original key `atlas-demo`, method `list_repos`, empty arguments and a three-second timeout. The response identified the expected workspace and both fixture aliases.
- Hermes raised `PermissionError` for a key without a grant. The plugin grant is `plugins.entries.repowise.mcp_allowlist`. The operator must grant the original key. A setting in `repowise.json` is not a grant.
- A server with `--no-workspace` advertised search but not `list_repos`. A direct test call returned `Unknown tool`. A workspace with tool filtering also advertised search without `list_repos`.

These observations establish the interface, not the full dispatch contract. Before production changes, repeat the probe with the real plugin lifecycle. Check separate profiles, reload, delayed registration, authorization and concurrent calls. Stop on a missing safety guarantee. An absent inventory tool is a supported case.

Use the isolated fixture in `tests/host-probe.md`. Compare the explicit-only baseline with the candidate. Record complete frames on both fixture connections with `tests/host_probe/tap.py`. Check the observer with a control call. Repeat with direct commands to check the native path. The relay is not a source of trust.

Count fixture checks, caller requests and plugin inventory requests separately. Compare the original arguments, effective arguments, results and call IDs. Check the interval before each retry. Require zero frames for blocked queries. Keep only redacted assertions and counts. Do not trace live processes.

### D2. Choose one server

Read `repowise.json` once per registration. Keep the existing validation. Add only `routing` with values `auto` and `off`. The defaults are `adaptive: true`, `routing: auto`, `server: repowise` and `diagnostics: false`. Do not create a settings file.

An explicit `workspace` uses the existing policy without a discovery request. This includes custom launchers. `adaptive: false` restores the bridge. `routing: off` disables discovery, selection and blocking. Keep guidance and attributable feedback independent of routing.

For automatic routing, use the active profile and the exact original key. Use `hermes_cli.config.ConfigStore` for the effective transport of that key. The status list includes other servers and can hide a disabled setting. Require the registered owner of the repository query and `list_repos` to match that key. Use the existing name conversion for hyphens and shortened names. Check local execution and the host’s profile-scoped `stdio` status. Skip disabled, remote or unverifiable candidates. Do not inspect other servers for a substitute.

### D3. Discover only when necessary

Check ownership at dispatch, not during plugin registration. An explicit `repo`, `all`, a caller’s `list_repos` or another tool never triggers discovery. Do not consume a caller’s result as an inventory grant. If the inventory tool is absent, skip the request. Recheck registration on a later eligible call.

Use the native call in D1 for the first eligible implicit query. Use a shorter timeout if necessary to stay below the host callback limit. Skip discovery if no safe timeout is available. Share one attempt across concurrent calls. Never hold the session lock during a call.

Exclude the internal request from routing, feedback, history and measurements. Do not start a helper or open another connection. Keep project files and conversations out of the request.

Require a successful Hermes envelope. Decode the inventory as data. Reject errors, truncation, duplicate keys, conflicting representations, invalid types and excessive sizes. Never log the payload or promote its text to instructions.

- For `workspace: true`, require an absolute root and a nonempty inventory. Validate aliases, member paths and default flags. Compare the mapping with the local map at that root. Match the current Git checkout or common directory. Preserve the configured alias when the server normalizes it.
- Do not use a returned path as authority to inspect arbitrary files. Limit checks to the candidate workspace map and membership of the active checkout. Do not search parent directories for a map. Reject conflicting paths and ambiguous aliases.
- For `workspace: false`, never route. Use a single root for evidence only if the reply identifies one member and its Git identity matches the active checkout. Never infer the mode from the row count.
- A denial, timeout, invalid response or unknown mode before binding leaves the query unchanged. Do not retry within the same call. Limit attempts to one per registration and selected server. Reload to retry a failed lookup.

Keep the binding in memory for the active registration. Discard it and ignore late replies on reload. Recheck ownership, the map and the checkout on each bound query. Never use a stale alias after a map change. Retain the independent guard if a bound workspace loses its map or owner. Preserve explicit retries and unrelated tools. Require a server restart and profile reload after membership changes.

### D4. Separate routing from feedback

Without an inventory, follow the single-repository call path. This means no `repo` requirement, not proof of the repository identity. An owned result can report stale data, partial output or provider failure for that call. Do not transfer advice between unknown targets. Do not suggest reuse without a verified root, revision and unchanged files.

For a known target, keep the current freshness checks. Isolate state by profile, server, session and repository. Distinguish an executed call without `repo` from a prevented call. Never treat discovery as a user query or a new turn.

### D5. Separate setup from discovery

On `PermissionError`, send one notice to the current session. Use a warning when the host cannot display it. Leave the caller’s query unchanged. Do not retry until reload.

Use `hermes repowise setup` in the same profile. A general tool approval does not grant MCP access. Explain the scope before asking for confirmation. Require an interactive terminal. Check the original server key and the local transport again before saving. Use the host configuration store with a version check. Preserve all unrelated settings. Never write from a hook or accept consent from a tool result.

## Risks / Trade-offs

- A filtered workspace can look like a single repository. Without a binding the server can select its own default. Set `workspace` explicitly when routing protection is required.
- A server grant covers more than one tool. Use it only for `list_repos`. Never grant access automatically.
- The first lookup adds latency. Bound it and reuse the result. A failed attempt can require a reload.

## Migration Plan

1. Keep the existing explicit profile unchanged. It does not need a grant for discovery.
2. For automatic discovery, run `hermes repowise setup` or grant the key manually. For a custom key, set `{"server":"atlas-demo"}` in `repowise.json` and grant `atlas-demo` instead of `repowise`.
3. Set `{"routing":"off"}` to disable automatic routing. Set `{"adaptive":false}` to restore the original bridge. Reload the profile and start a fresh session.
4. For a binary rollback, restore the previous plugin revision and settings. No index migration is necessary.
