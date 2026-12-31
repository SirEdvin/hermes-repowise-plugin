# workspace-routing Specification

## Purpose

Select the repository for a local query and distinguish indexed files from files in the active checkout.

## Requirements

### Requirement: Select the workspace member
When routing is active for a workspace, the plugin SHALL supply a missing `repo` argument for a repository query only when the checkout identifies one workspace member. It SHALL preserve an explicit selection. It SHALL apply the same rules to direct and deferred calls.

#### Scenario: No explicit workspace
- **WHEN** no explicit workspace is configured
- **THEN** only a verified workspace with automatic routing can change or prevent implicit calls

#### Scenario: Workspace alone
- **WHEN** the profile contains only an absolute `workspace`
- **THEN** the plugin uses `repowise` without requiring `adaptive: true` and does not discover a substitute

#### Scenario: Secondary repository
- **WHEN** a query omits `repo` in a subdirectory of member B and the default member is A
- **THEN** the server receives the alias for B exactly once
- **AND** all other arguments and the call identity stay the same

#### Scenario: Mixed batch
- **WHEN** `tool_call` includes an implicit query in B, an explicit query for A, `list_repos` and a tool from another server
- **THEN** only the implicit query gains `repo` for B
- **AND** the caller’s `list_repos` runs once and remains separate from any discovery request
- **AND** the order and the result associations do not change

#### Scenario: Uncertain target
- **WHEN** a bound workspace query has no usable selection and the checkout or inventory cannot identify one member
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

### Requirement: Discover the local server
The plugin SHALL use only the selected server in the active profile. It SHALL default to `repowise` and honor `server` instead when set. It SHALL use only `list_repos` with empty arguments for discovery. It SHALL use the native Hermes client and respect the server grant. Discovery SHALL NOT scan other servers, start a separate connection, run commands, read credentials or change files.

#### Scenario: Standard workspace
- **WHEN** the local `repowise` server owns the query and advertises `list_repos`, and Hermes permits the call
- **THEN** the first eligible implicit query triggers one inventory request without a `repowise.json` file
- **AND** a valid workspace reply and matching local map enable selection
- **AND** one visible member does not make a workspace a single repository

#### Scenario: No workspace binding
- **WHEN** the selected server is missing, disabled, remote or has an unverified owner
- **THEN** the plugin makes no discovery request and does not change or block the query
- **AND** a project file, a tool name or another server cannot select a substitute

#### Scenario: One repository
- **WHEN** the selected server does not advertise `list_repos`
- **THEN** the plugin sends no discovery request and leaves repository selection and approvals unchanged
- **AND** the same behavior applies to a workspace that hides the tool
- **AND** a valid single-repository reply also leaves `repo` optional

#### Scenario: Explicit settings take precedence
- **WHEN** the operator supplies `workspace` with or without a `server` override
- **THEN** the plugin preserves the explicit binding without a discovery request or a new grant
- **AND** a `server` override alone selects only that original key for discovery
- **AND** a missing override target never causes a retry on `repowise`

#### Scenario: Routing disabled independently
- **WHEN** the operator sets `routing` to `off`
- **THEN** the plugin makes no discovery request and neither injects nor requires `repo`
- **AND** the plugin keeps guidance and feedback for attributable results
- **AND** `adaptive: false` disables all adaptive behavior

#### Scenario: First lookup fails
- **WHEN** Hermes denies the call, the deadline expires or the inventory is invalid before binding
- **THEN** the plugin leaves the query unchanged without a repository guess or a retry on another server
- **AND** it does not treat the failure as evidence of a single repository

#### Scenario: Concurrent calls and reload
- **WHEN** eligible calls overlap after delayed registration
- **THEN** they share one bounded inventory attempt per selected server and profile registration
- **AND** no internal call triggers another lookup or appears as a user call
- **AND** reload discards prior state and rejects late replies from the earlier registration

### Requirement: Offer full access to the selected server
On a missing grant, the plugin SHALL offer `hermes repowise setup` once per registration. Only this interactive command SHALL append the selected key to `plugins.entries.repowise.mcp_allowlist` after explicit confirmation. It SHALL identify the active profile and server. It SHALL explain that the persistent grant covers all available tools, including writes. It SHALL default to refusal.

#### Scenario: Operator agrees
- **WHEN** the operator confirms full access to the selected local server
- **THEN** the command preserves other grants and settings and adds the key once
- **AND** discovery can use the grant after a reload without further prompts

#### Scenario: No confirmation
- **WHEN** the operator declines, cancels or cannot answer
- **THEN** the plugin leaves the profile and the original query unchanged
- **AND** it does not ask again on subsequent queries in the same registration

#### Scenario: Unsafe or changed configuration
- **WHEN** a setting is invalid, the profile or server changes during setup, or Hermes refuses the write
- **THEN** setup does not overwrite the configuration or grant a different server
