# Spec Delta

## MODIFIED Requirements

### Requirement: Select the workspace member
When guidance is active and the profile explicitly sets `workspace`, the plugin SHALL supply a missing `repo` argument for a repository query only when the checkout identifies one workspace member. It SHALL preserve an explicit selection. It SHALL apply the same rules to direct and deferred calls.

#### Scenario: No explicit workspace
- **WHEN** the profile has no `workspace`, even if it sets a server key or the checkout has a workspace map
- **THEN** the plugin does not add or require `repo` and gives no adaptive result feedback

#### Scenario: Workspace alone
- **WHEN** the profile contains only an absolute `workspace`
- **THEN** the plugin routes queries for the original key `repowise` without requiring `adaptive: true`
- **AND** an explicit `server` overrides that key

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
