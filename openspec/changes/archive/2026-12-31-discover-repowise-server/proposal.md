# Proposal: Discover a RepoWise workspace with `list_repos`

## Why

A query without `repo` can reach the default member instead of the active checkout. Hermes can ask the selected server for its inventory. The plugin does not need the launch command.

## What Changes

- **BREAKING**: Route implicit queries when the selected server confirms a workspace and the checkout identifies one member.
- Use the existing `server` setting. Default to `repowise`. Do not scan servers.
- Ask only for `list_repos` through Hermes. Respect the grant for that server. Offer a separate interactive command for full access to the selected server.
- Keep single-repository queries unchanged. Do not require inventory support for this behavior.
- Preserve explicit settings. Permit `routing: off` without disabling guidance. Keep diagnostics optional.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `workspace-routing`: Select the server, check its inventory and protect bound workspaces.
- `retrieval-guidance`: Give feedback only to the extent that the result identifies its target.
- `retrieval-diagnostics`: Count user queries separately from discovery.

## Impact

Include both changes in `0.3.0`. Sync `enable-adaptive-defaults` first at archive time. Replace its explicit-only binding rules. Use the existing Hermes plugin interface. Do not modify Hermes, live profiles or RepoWise. No new runtime dependency is necessary.
