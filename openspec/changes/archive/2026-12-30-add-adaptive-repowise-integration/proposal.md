# Proposal

## Why

A query without a repository can return code and decisions from a different project. The generated instructions also request a full answer for simple file searches, even when the repository has no answer provider.

## What Changes

- Add an optional policy for local Hermes sessions. Keep the current bridge as the default.
- Select the repository from the checkout. Identify when the index cannot describe a linked worktree.
- Replace only the known RepoWise instruction that requires a tool call. Keep the project rules, index notices, decisions and instructions for output distillation.
- Recommend a tool for each type of question. Warn about repeated searches, missing targets and unavailable answer providers.
- Offer local counts and timing without storing questions or responses.

## Capabilities

### New Capabilities

- `workspace-routing`: Select a workspace member and detect an unreliable index.
- `retrieval-guidance`: Adapt the generated instructions and give feedback for the current session.
- `retrieval-diagnostics`: Measure calls and outcomes without recording their contents.

### Modified Capabilities

- `hook-bridge`: Adapt the first turn of a session or subagent only when the operator enables the policy.

## Impact

Update the plugin, its tests, the installation instructions and the version declarations. Test the candidate with Hermes and RepoWise before the release. Submit the new commit and capability list to the Hermes catalog for review.

Do not change Hermes, RepoWise, the installed profiles or the files in an indexed project. The proposal does not depend on a change to RepoWise.
