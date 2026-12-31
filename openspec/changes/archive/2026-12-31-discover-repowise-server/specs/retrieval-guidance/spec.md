# Spec Delta

## MODIFIED Requirements

### Requirement: Feedback for the current session
For an identified repository on the selected server, the plugin SHALL advise reuse for equivalent queries with unchanged evidence. After `no-llm-provider`, it SHALL recommend search or context instead of further synthesis for that member. It SHALL NOT suppress a deliberate retry or substitute an earlier result.

#### Scenario: Provider recovery
- **WHEN** the provider is unavailable for member A
- **THEN** the agent sees the fallback advice for A but not for member B or another session
- **AND** successful synthesis for A clears the advice

#### Scenario: Repeated query
- **WHEN** the agent repeats a successful query with the same arguments in a stable checkout
- **THEN** the agent receives a reuse note and the server still receives the query
- **AND** a change to the query, checkout, revision or relevant file invalidates the reuse note
- **AND** the plugin does not treat unknown freshness or a failed call as reusable evidence

#### Scenario: Single repository without routing
- **WHEN** a confirmed single-repository server returns a partial result, stale evidence or a provider failure without a `repo` argument
- **THEN** the agent receives the applicable verification or fallback advice without a change to the result
- **AND** a verified repeat can receive reuse advice without a workspace map
- **AND** an absent `repo` alone does not count as a prevented call

#### Scenario: No inventory support
- **WHEN** an owned query runs without `repo` and the plugin cannot verify the server root
- **THEN** the plugin can report partial, stale or degraded output for that call
- **AND** it does not claim freshness, recommend reuse or apply the result to another target
- **AND** it never uses an internal inventory result as query evidence

#### Scenario: Mixed results and profiles
- **WHEN** one call fails and another succeeds in a batch with results from different repositories
- **THEN** the advice identifies the affected output even if the calls finish out of order
- **AND** no advice or evidence state transfers to a different profile, server, repository or session