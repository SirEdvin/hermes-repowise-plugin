# Design: Separate guidance from routing

## Context

The baseline is `0.2.0` at `f89c564cb9521fa5c2f4c57d85ac2d0334d206e9`. In `__init__.py`, `_policy` currently requires both `adaptive: true` and a workspace. In `adaptive.py`, `Policy.finish` treats an absent selection as a blocked call. Neither rule fits a single repository.

## Goals / Non-Goals

Keep one policy per profile registration. Reuse the current hooks, request middleware and bounded session state. Do not introduce a daemon, an index, a new runtime dependency or a second source of settings. Do not change upstream instructions on disk.

## Decisions

### D1. Prove discovery before implementation

At Hermes `958a682`, `PluginContext.get_config` reads plugin settings. `HostSettings.get` exposes selected scalar values. `McpService.call` invokes a tool. Server readiness and registry ownership do not establish the launch command or root. None of these interfaces proves the required binding.

First identify a supported host interface for the active profile, original server key, enabled state, executable, transport and absolute root. Require positive evidence for single-repository mode. Stop if the contract is absent. Otherwise use a disposable probe before changing production code. Test two profiles with the same key and different roots, delayed registration and a reload.

#### Observe the direct launch independently

1. Run the isolated fixture twice with the same direct server command. Use the original bridge as the control. Use the discovery probe for the second run.
2. Use an external observer such as `strace` on the disposable test process and its own children only. Do not change the configured executable, arguments or transport. Never trace a live profile.
3. Identify each server process and its input pipe from launch. Reassemble complete JSON messages from that pipe across partial reads. Include all servers, startup, preflight, discovery, queries and shutdown.
4. Check the observer with a known `list_repos` call and an explicit query. Compare the ordered requests per connection with the control. Account separately for the fixture calls. Require no extra processes, connections or requests from discovery.
5. Check the real argument values, call counts and unique returned symbols. For blocked calls, inspect the interval before the explicit retry. Require zero calls for the blocked item.
6. Use synthetic data and a clean environment. Keep only redacted counts and assertions. Delete temporary traces. Fail the gate on missing, incomplete or ambiguous evidence. Never infer dispatch counts from callbacks or symbols alone.

The observer is a test instrument, not a discovery source or a plugin dependency. An alternative observer must meet the same checks. Do not change host permissions to collect evidence.

Prefer metadata from the host over a second configuration parser. Do not load raw profile configuration, expand variables, copy environments, use private host state or start an extra connection. Reject a project map as the source of trust. If no supported path passes, stop for review. Report the missing interface and a minimal upstream request. Do not ship manual configuration as automatic discovery.

### D2. Resolve settings once per registration

Use the existing profile file. These are effective defaults, not a file to generate:

```json
{"adaptive": true, "routing": "auto", "diagnostics": false}
```

Accept only those keys plus the existing `workspace` and `server`. Use strict Booleans for both switches. Accept only `auto` and `off` for `routing`. Retain absolute paths and the existing server key syntax. A missing file differs from an unreadable file. Validate before discovery. An explicit opt-out overrides all other valid settings.

Keep startup guidance independent of server selection. Use the existing checks for host support, local execution and helper availability. Use the verified request layout only. Do not create a replacement rule when the source has none.

### D3. Bind a server before selecting a member

Use the precedence rules in `workspace-routing`. An explicit pair remains an operator declaration, not a hint. Preserve the existing custom launcher path with the registry ownership check. Reject a known conflict with the effective server root. Never switch to a different candidate.

For automatic discovery, accept a direct `repowise mcp <absolute-root>` invocation on local `stdio`. Accept its absolute executable path and the optional `--transport stdio` pair. Reject unrecognized launch arguments. Count eligible servers after applying a server selector. Do not use order or a name substring to choose between them.

| State | Result |
| --- | --- |
| No verified server | Adapt recognized instructions only. Leave calls unchanged. |
| Confirmed single repository | Associate results with that root. Never add or require `repo`. |
| Known workspace, `routing: off` | Leave calls unchanged. Use only attributable results. |
| Known workspace, `routing: auto` | Use the existing selection and guard for each eligible call. |

Read the inventory only at the selected root. A valid map identifies a workspace. An explicit root or a recognized workspace marker also establishes workspace intent if the map is unreadable. Do not classify a missing map alone as proof of a single repository. Require evidence of single-repository mode from the server configuration or a supported host interface. An unclassified root has no verified binding.

Keep the workspace guard active if the inventory subsequently fails. Resolve the current checkout for each request. Preserve the configured alias. Reject aliases that collide under server normalization. Retain the independent pre-dispatch guard because request middleware can return no change after an exception.

### D4. Verify before suggesting reuse

Separate the actual dispatch outcome from argument presence. For a single repository, verify the Git root or common directory against the trusted root. Use an indexed revision from the result or a documented local revision source. Unknown freshness requires local verification. Do not infer a provider failure for a different member.

Keep the existing evidence checks and result positions. Isolate state by profile, session, server and target. Use no repository guess for a result that lacks a reliable target. Discard state on reload. Separate the timestamps for bounded state eviction from optional call timing.

## Risks / Trade-offs

- An upgrade changes instructions → Show the explicit opt-out before the setup examples.
- A running server can retain an old inventory → Require a server restart and profile reload after membership changes. Never claim that a file read reloads the server.
- A launcher can hide the real command → Use direct commands for automatic tests. Reserve `tests/host_probe/tap.py` for explicit settings and negative controls.
- A host can forward its logs → Keep summaries optional. Test warnings and failures with confidential test values.

## Migration Plan

1. Test the same fresh profile with the original and the proposed version. Expect only the specified differences.
2. Test an existing explicit profile without rewriting it. Verify the default path without that file in a separate profile.
3. For rollback, set `{"adaptive": false}`, reload and start a fresh session. Compare with the original bridge. Deleting the file now restores automatic behavior.
4. For a binary rollback, restore the previous plugin revision and its original settings. No index migration is necessary.
