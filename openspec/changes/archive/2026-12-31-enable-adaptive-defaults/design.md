# Design: Separate guidance from explicit routing

## Context

This design describes the explicit-only comparison tree. The second change, `discover-repowise-server`, extends it in the same `0.3.0` candidate.

The `0.2.0` baseline is `f89c564cb9521fa5c2f4c57d85ac2d0334d206e9`. Hermes does not expose a trusted launch description. See `tests/host-probe.md` for the discovery check.

## Goals / Non-Goals

Reuse the existing bridge, instruction checks and workspace policy. Do not discover servers, add a `routing` key, query the registry for unconfigured tools or infer a workspace from a checkout. `discover-repowise-server` owns those discovery decisions.

## Decisions

### D1. Validate once per registration

Read `repowise.json` only from the active profile. Treat an absent file as an empty object. Reject duplicate or unknown keys. Accept only Boolean `adaptive` and `diagnostics`, an absolute `workspace` and a `server` matching `[A-Za-z0-9_-]+`. Default to guidance on and diagnostics off. Never create or rewrite settings.

### D2. Register only the required callbacks

Use the existing local and helper checks. Require the public request interface for guidance. Adapt startup and the verified model request without storing session state when there is no workspace. Do not weaken the instruction checks. A server key alone cannot bind a workspace.

With a workspace, require all existing policy interfaces. Reuse its request callback for guidance and feedback. Keep the independent dispatch guard. Reject invalid settings or unavailable interfaces with a generic warning and retain the original bridge.

### D3. Compare with the complete baseline

Use clean exports and isolated fixture roots. Run the existing observer with the original bridge, no settings, an explicit workspace, the original enabled profile and rollback. Compare startup, request copies, approvals, terminal behavior and dispatches. Distinguish scripted model replies from live helper and server execution.

## Risks / Trade-offs

A profile with `workspace` but no `adaptive` now routes queries. Explain the opt-out before setup. A missing workspace leaves the choice of repository to the caller or server. A changed inventory requires a server restart and profile reload.

## Migration Plan

Restart Hermes and start a fresh session. Set `adaptive` to `false` for the original bridge. Removing the file restores default guidance. A binary rollback uses the previous plugin revision and settings. No index migration is necessary.
