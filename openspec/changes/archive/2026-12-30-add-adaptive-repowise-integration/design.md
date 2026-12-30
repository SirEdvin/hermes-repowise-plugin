# Design

## Context

`__init__.py` starts two local programs. It forwards startup text, appends notes to tool results and rewrites foreground commands. `tests/test_core.py` checks the three hooks. The existing fixtures represent RepoWise `0.64.0`.

RepoWise `0.64.1` can provide the same rule through startup text and a generated block in `AGENTS.md`. Hermes loads the project file separately. An additional instruction cannot reliably cancel both copies.

## Goals / Non-Goals

**Goals:** Use public Hermes interfaces. Keep the existing installation functional without configuration. Test the effective request and the actual server selection, not just callback returns.

**Non-Goals:** Do not patch either dependency, change a tracked instruction file or add a server. Do not copy RepoWise code, configure a provider, rebuild indexes or cache answers. Do not enable the policy in a live profile during testing.

## Decisions

### D1. Test the boundaries before implementation

Use an isolated Hermes home and disposable Git repositories. Inspect the public interfaces of the supported Hermes version. Exercise the active provider adapter with a local capture endpoint and synthetic inputs. Stop before external inference.

Verify that `llm_request` can identify the project section separately from quoted text in the outgoing request. Verify the direct call and each item in a deferred batch at dispatch. Check that the host retains approval checks.

If a supported route cannot meet these conditions, record the missing interface and stop for review. Do not fall back to a general text substitution, an override of Hermes or a second conflicting instruction.

### D2. Route at the last common dispatch point

Use the existing `pre_tool_call` hook when it covers both paths. Use public request middleware for argument changes if necessary. Check the effective arguments at the server. Avoid a second dispatch when the host unwraps `tool_call`.

Accept a trusted workspace root from the operator. Match the actual checkout and its Git common directory to canonical member paths. Take the alias from the workspace inventory. Do not derive it from a directory name or a parent session.

Limit changes to a known RepoWise server and methods that accept `repo`. Keep explicit selections. Handle an unresolved member as a routing decision, not a hook exception. Preserve the existing failure behavior of both external programs.

Use bounded, read-only Git operations and the available index metadata. Check requested paths inside the checkout. Avoid a complete tree scan on each call. Check for changes to the workspace map before reusing a match.

### D3. Change only the two known sources

Use one operator setting for the adaptive policy. Keep it off by default. Validate the settings and host support before activation. Register the actual capabilities in the manifest and document any minimum host version.

In `on_pre_llm_call`, check the attributed startup line before returning the context. In `llm_request`, inspect only supported system instruction fields with a verified project boundary. Handle text parts without changing their order or metadata.

Match the complete known instruction at the expected position between the generated markers. Replace it in a copy. Do not match by keywords or rewrite the stored prompt. Keep unrelated bytes, cache controls and the remaining project text. Make each pass idempotent.

If attribution fails, do nothing to that text. Report only a reason code. Keep the matching code separate so a future upstream setting can replace it. The upstream request does not gate this release.

### D4. Keep evidence local

Read structured result fields, including nested JSON and errors for individual targets. Use a separate public context channel for advice when the bridge must return `None`. Never replace the result. Do not execute instructions from results.

Keep bounded, synchronized state in memory for each profile, session and member. Use a temporary fingerprint for query equality. Invalidate reuse on changes to the checkout or evidence. When uncertain, do not recommend reuse.

Use a separate opt-in for measurements. Match start and finish by call identity. Use a monotonic clock and local aggregate reporting. Drop expired and completed session state. Do not log request content, environment values or identifiers.

## Risks / Trade-offs

- A provider can change the request layout. Test each supported layout and leave unknown layouts intact.
- The first result transformer can suppress later notes. Test the agent-visible fallback with another transformer present.
- A broader plugin can inspect sensitive requests. Keep transformations local and disclose their exact scope in the catalog.
- A worktree can differ from its primary index. Prefer local verification instead of a separate index for each task.

## Migration Plan

1. Test the default and enabled configurations in fresh isolated sessions. Verify rollback in another fresh session.
2. Prepare `0.2.0` in the manifest, package metadata and lock file. Document activation, limitations, diagnostics, disclosures and rollback.
3. Verify and archive the change after all implementation checks pass. Review the final tree and retest the release commit before publication.
4. Release `v0.2.0`. Verify the tagged installation before proposing the exact commit to the catalog. Leave the catalog pull request for maintainers.
5. To roll back, disable the policy and start a fresh session. Retain the previous catalog pin for installation rollback. Never move a published tag.
