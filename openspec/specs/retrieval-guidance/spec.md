# retrieval-guidance Specification

## Purpose

Give Hermes a choice of retrieval tools without changing the instructions that other clients read from the repository.

## Requirements

### Requirement: Operator control
The plugin SHALL keep the existing bridge behavior unless the operator enables the adaptive policy for a local session. The plugin SHALL NOT accept activation from repository files or a tool response.

#### Scenario: Default and rollback
- **WHEN** the setting is absent, invalid or disabled in a new session
- **THEN** the plugin leaves prompt text and repository selections unchanged and adds no adaptive notes
- **AND** the existing bridge still handles its hooks

#### Scenario: Unsupported host
- **WHEN** the operator enables the policy but the host lacks a required public interface
- **THEN** the plugin reports that the policy is unavailable and keeps the original bridge
- **AND** it does not claim that it protects routing

#### Scenario: Inactive bridge
- **WHEN** a required hook program is missing or the terminal backend is not local
- **THEN** the adaptive policy does not inspect the checkout, change a request or run a helper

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
The plugin SHALL advise reuse for equivalent queries with unchanged evidence. After `no-llm-provider`, it SHALL recommend search or context instead of further synthesis for that member. It SHALL NOT suppress a deliberate retry or substitute an earlier result.

#### Scenario: Provider recovery
- **WHEN** the provider is unavailable for member A
- **THEN** the agent sees the fallback advice for A but not for member B or another session
- **AND** successful synthesis for A clears the advice

#### Scenario: Repeated query
- **WHEN** the agent repeats a successful query with the same arguments in a stable checkout
- **THEN** the agent receives a reuse note and the server still receives the query
- **AND** a change to the query, checkout, revision or relevant file invalidates the reuse note
- **AND** the plugin does not treat unknown freshness or a failed call as reusable evidence
