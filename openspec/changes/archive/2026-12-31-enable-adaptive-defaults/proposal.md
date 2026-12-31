# Proposal: Enable adaptive guidance by default

## Why

`0.2.0` requires an explicit workspace to relax mandatory retrieval instructions. Users of one repository should also be able to read a known file directly.

## What Changes

- **BREAKING**: Enable guidance by default in supported local sessions. A valid `workspace` enables routing even if `adaptive` is absent.
- Keep `adaptive: false` as the opt-out. Keep measurements off unless an operator explicitly enables them for a workspace.
- Leave queries unchanged without an explicit workspace. Defer automatic discovery and single-repository feedback to `discover-repowise-server`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `retrieval-guidance`: Adapt recognized instructions independently of routing. Limit result feedback to the configured workspace.
- `workspace-routing`: Use only an explicit workspace for routing.
- `retrieval-diagnostics`: Require explicit consent and an active workspace.

## Impact

This change is the first step of `0.3.0`. Apply `discover-repowise-server` second in the same version. Update registration, tests and operator instructions. Keep the existing hook bridge, helpers and approval rules. Do not modify Hermes, RepoWise, live profiles, the marketplace entry or a published release.
