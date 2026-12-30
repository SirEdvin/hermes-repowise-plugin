# Spec Delta

## MODIFIED Requirements

### Requirement: Session context
The plugin SHALL send a `SessionStart` payload to `repowise-augment` on the first turn of a new session. The plugin SHALL add the returned context text to that turn. When the adaptive policy is active, it SHALL first apply `retrieval-guidance` to that text.

#### Scenario: New session in an indexed repository
- **WHEN** `pre_llm_call` fires with `is_first_turn` true, an empty `parent_session_id` and a working directory in an indexed repository
- **THEN** the plugin sends `{"hook_event_name": "SessionStart", "source": "startup", "session_id": <session_id>, "cwd": <working directory>}`
- **AND** with the adaptive policy off, the plugin returns `{"context": <hookSpecificOutput.additionalContext>}`

#### Scenario: Later turn or resumed session
- **WHEN** `pre_llm_call` fires with `is_first_turn` false
- **THEN** the plugin does not start a hook program
- **AND** the plugin returns `None`

#### Scenario: No context text
- **WHEN** `repowise-augment` writes no output
- **THEN** the plugin returns `None`

#### Scenario: Adaptive session context
- **WHEN** the adaptive policy is active and the first turn receives a recognized instruction from `repowise-augment`
- **THEN** the plugin returns the adapted context with the original session association and all other lines intact

### Requirement: Subagent context
The plugin SHALL send a `SubagentStart` payload to `repowise-augment` on the first turn of a subagent. The plugin SHALL add the returned context text to that turn. When the adaptive policy is active, it SHALL first apply `retrieval-guidance` to that text.

#### Scenario: First turn of a subagent
- **WHEN** `pre_llm_call` fires with `is_first_turn` true and a non-empty `parent_session_id`
- **THEN** the plugin sends `{"hook_event_name": "SubagentStart", "session_id": <parent_session_id>, "agent_id": <session_id>, "cwd": <working directory>}`
- **AND** with the adaptive policy off, the plugin returns `{"context": <hookSpecificOutput.additionalContext>}`

#### Scenario: Adaptive subagent context
- **WHEN** the adaptive policy is active and the first turn receives a recognized instruction from `repowise-augment`
- **THEN** the plugin returns the adapted context with the original session association and all other lines intact
