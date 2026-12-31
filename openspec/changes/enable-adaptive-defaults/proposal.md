# Proposal: Enable adaptive retrieval by default

## Why

With `0.2.0`, a normal installation still tells the agent to call RepoWise before it reads a known file. A query without `repo` can also search the wrong project.

## What Changes

- **BREAKING**: Give new and upgraded local installations adaptive guidance without a `repowise.json` file. Keep an explicit opt-out.
- Detect a compatible local RepoWise server from the active profile. Select a workspace member only for a verified workspace.
- Keep single-repository queries usable. Give feedback about repeated queries, stale results and unavailable providers without requiring workspace routing.
- Preserve valid explicit settings. Keep measurements off until the operator enables them.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `retrieval-guidance`: Change the activation rules and separate feedback from routing.
- `workspace-routing`: Detect the server and distinguish an unknown server from an unresolved workspace member.
- `retrieval-diagnostics`: Require explicit consent when the adaptive policy starts automatically.

## Impact

Target the public plugin at `0.3.0`. Change registration, repository selection, evidence checks, tests and operator instructions. Keep the existing `hook-bridge` contract, helper programs and approval rules. Do not modify Hermes, RepoWise, live profiles, the marketplace entry or a published release.
