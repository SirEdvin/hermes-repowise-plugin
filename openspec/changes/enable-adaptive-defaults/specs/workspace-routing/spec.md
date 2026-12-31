# Spec Delta

## ADDED Requirements

### Requirement: Discover the local server
The plugin SHALL use only trusted information from the active profile to identify an enabled, local RepoWise server. It SHALL enable routing automatically for one unambiguous workspace. Discovery SHALL NOT run commands, start servers, send queries, read credentials, search parent directories or change files.

#### Scenario: Standard workspace
- **WHEN** the profile has one eligible `repowise mcp /srv/workspace` server with a valid workspace map and no plugin settings
- **THEN** the plugin selects that server and root without requiring the name `repowise`
- **AND** the same result applies with an absolute executable path and explicit `--transport stdio`
- **AND** a profile reload uses the new configuration and discards the previous binding

#### Scenario: No workspace binding
- **WHEN** the profile has no eligible server, more than one eligible server without a selector, or no trusted description of the server
- **THEN** the plugin neither adds `repo` nor prevents calls on that basis
- **AND** a project map, a matching tool name or a response cannot select a server
- **AND** no automatic discovery uses a remote endpoint, disabled server, shell wrapper or relative root

#### Scenario: One repository
- **WHEN** the selected server serves one repository without a workspace map
- **THEN** the plugin does not add or require `repo` and does not change approvals
- **AND** the plugin can use the server identity for feedback

#### Scenario: Explicit settings take precedence
- **WHEN** the operator supplies a valid `0.2.0` workspace and server selection
- **THEN** the plugin uses that combination without automatic substitution, including for a custom launcher
- **AND** an explicit workspace without a server uses the original key `repowise`
- **AND** a server key alone limits discovery to that key
- **AND** a missing or conflicting selection never redirects the call to another server

#### Scenario: Routing disabled independently
- **WHEN** the operator sets `routing` to `off` for an identified server
- **THEN** the plugin neither injects nor requires `repo`, even in a workspace
- **AND** the plugin keeps adaptive guidance and feedback for results it can attribute

## MODIFIED Requirements

### Requirement: Select the workspace member
When routing is active for a workspace, the plugin SHALL supply a missing `repo` argument for a repository query only when the checkout identifies one workspace member. It SHALL preserve an explicit selection. It SHALL apply the same rules to direct and deferred calls.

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

#### Scenario: Lost or ambiguous inventory
- **WHEN** a bound workspace loses its map or has an invalid map, duplicate aliases after normalization or multiple matches for the same checkout
- **THEN** the server receives no implicit repository query, including in a mixed batch
- **AND** valid siblings still run once, subject to normal approvals
- **AND** an explicit retry can proceed without a valid map

#### Scenario: Linked checkout and server identity
- **WHEN** a linked worktree identifies member B and the server key contains a hyphen or needs shortening
- **THEN** the registered owner receives the alias for B, even when the server lists the alias in lowercase
- **AND** a different registered owner with the same normalized name receives no changes
- **AND** if the owner of the bound tool cannot be verified, the plugin stops the implicit query
