# workspace-routing Specification

## Purpose

Select the repository for a local query and distinguish indexed files from files in the active checkout.

## Requirements

### Requirement: Select the workspace member
When the adaptive policy is active, the plugin SHALL supply a missing `repo` argument for a repository query only when the checkout identifies one workspace member. It SHALL preserve an explicit selection. It SHALL apply the same rules to direct and deferred calls.

#### Scenario: Secondary repository
- **WHEN** a query omits `repo` in a subdirectory of member B and the default member is A
- **THEN** the server receives the alias for B exactly once
- **AND** all other arguments and the call identity stay the same

#### Scenario: Mixed batch
- **WHEN** `tool_call` includes an implicit query in B, an explicit query for A, `list_repos` and a tool from another server
- **THEN** only the implicit query gains `repo` for B
- **AND** the order and the result associations do not change

#### Scenario: Uncertain target
- **WHEN** a repository query has no usable selection and the checkout has no unique match, or the workspace data is unavailable
- **THEN** the plugin prevents the unscoped query before dispatch and requests an explicit alias
- **AND** the agent can still list repositories, read local files or retry with an explicit alias

#### Scenario: Explicit scope
- **WHEN** the caller selects another repository or a supported workspace search
- **THEN** the plugin preserves the selection and does not infer a replacement from the current directory

### Requirement: Respect the active checkout
The plugin SHALL associate a linked worktree with its primary repository. It SHALL distinguish the checkout from the indexed revision. It SHALL direct the agent to check local files when the index cannot establish their contents or existence.

#### Scenario: Branch-only file
- **WHEN** a worktree contains a new file and the primary index cannot find the target
- **THEN** the query uses the primary alias and the agent gets a local verification instruction for the missing target
- **AND** the plugin does not create an index or change either checkout

#### Scenario: Partial result or stale data
- **WHEN** an answer has a stale warning or a context result contains both resolved and missing targets
- **THEN** the agent retains the original result and receives a verification note that identifies the affected targets when known
- **AND** the plugin does not classify the full result as current or discard the resolved targets

#### Scenario: Changes without a new commit
- **WHEN** a requested tracked file has local changes but the indexed commit matches the checkout commit
- **THEN** the plugin identifies the need to verify that file locally
- **AND** an unknown revision does not produce a claim of freshness
