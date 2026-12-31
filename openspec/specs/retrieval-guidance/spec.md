# retrieval-guidance Specification

## Purpose

Give Hermes a choice of retrieval tools without changing the instructions that other clients read from the repository.

## Requirements

### Requirement: Operator control
The plugin SHALL enable adaptive guidance in supported local sessions without a settings file. It SHALL read overrides only from the active profile. It SHALL NOT accept activation from repository files or a tool response. Guidance SHALL NOT require a workspace.

#### Scenario: Default and rollback
- **WHEN** a new or upgraded profile has no `repowise.json`, an empty object or only `{"adaptive": true}`
- **THEN** the agent can read a known file directly and receives the existing tool selection guidance for recognized instructions
- **AND** the plugin does not create a settings file
- **WHEN** the operator sets `adaptive` to `false` and starts a fresh session after reload
- **THEN** the original bridge runs without adaptive notes, instruction changes, repository selection or measurements
- **AND** removing the file restores the new defaults after reload

#### Scenario: Invalid settings
- **WHEN** an existing file is unreadable, malformed, not an object or contains an unknown key, invalid value or duplicate key
- **THEN** the plugin retains only the original bridge and gives a warning without the settings or paths
- **AND** it does not treat the error as permission to enable guidance or routing

#### Scenario: Unsupported host
- **WHEN** the policy is on by default or by explicit selection and the host lacks a required public interface
- **THEN** the plugin reports that the policy is unavailable and keeps the original bridge
- **AND** it does not claim that it protects routing

#### Scenario: Inactive bridge
- **WHEN** a required hook program is missing or the terminal backend is not local
- **THEN** the adaptive policy does not inspect the checkout, change a request or run a helper

#### Scenario: Independent guidance
- **WHEN** the host supports adaptive guidance but the profile has no explicit workspace
- **THEN** the plugin still adapts recognized instructions for the parent and child sessions
- **AND** it preserves unrelated text, quoted blocks, stored history and tool results
- **AND** it does not claim that it routes queries or attach feedback to an unidentified tool

### Requirement: Limit the instruction change
With the adaptive policy active, the plugin SHALL replace only a recognized mandatory retrieval instruction in RepoWise startup context or in a complete generated `REPOWISE_DISTILL` block from project instructions. It SHALL preserve the other text and the source files.

#### Scenario: Both sources present
- **WHEN** the outgoing request includes the generated project instruction and the startup context includes its mandatory counterpart
- **THEN** neither source requires a RepoWise call for every question
- **AND** the agent retains the project rules, alias, decisions, setup messages, freshness notices and instructions for `distill` and `expand`
- **AND** a second pass yields the same content without duplicate advice

#### Scenario: Protected text
- **WHEN** the same wording occurs in a user message, a quoted example, an assistant reply, a tool result or outside the generated section
- **THEN** the plugin leaves those occurrences and all unrelated request fields unchanged
- **AND** the stored transcript and project files remain unchanged

#### Scenario: Unrecognized input
- **WHEN** a block has an unknown instruction, incomplete markers, ambiguous origin or an unsupported request layout
- **THEN** the plugin leaves the affected input unchanged and emits a diagnostic without prompt text
- **AND** a processing failure does not interrupt the model request

### Requirement: Select a retrieval tool
The replacement instruction SHALL let the agent read a known file directly. It SHALL distinguish discovery, relationships, decisions and synthesis. It SHALL treat local source as authoritative for uncommitted changes and worktree differences.

#### Scenario: Select a method
- **WHEN** a session or a subagent receives the replacement instruction
- **THEN** it recommends `search_codebase` for identifiers and locations, `get_context` for relationships and `get_why` for prior decisions
- **AND** it reserves `get_answer` for questions that need an explanation across files
- **AND** it advises the agent to reuse relevant evidence before repeating a call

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
