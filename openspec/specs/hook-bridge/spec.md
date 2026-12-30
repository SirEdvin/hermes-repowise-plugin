# hook-bridge Specification

## Purpose
The hook bridge gives a Hermes agent the hook-level help that RepoWise gives Claude Code. It translates Hermes plugin hook calls into Claude Code payloads for the installed RepoWise hook programs.

## Requirements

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

### Requirement: Tool name translation
The plugin SHALL translate each bridged Hermes tool call into the Claude Code tool name and input that the hook programs read. The plugin SHALL NOT start a hook program for a tool that is not in the translation.

#### Scenario: Read
- **WHEN** the tool is `read_file` with `path`, `offset` and `limit`
- **THEN** the payload has `tool_name` `Read` and `tool_input` `{"file_path": <absolute path>, "offset": <offset>, "limit": <limit>}`

#### Scenario: Content search
- **WHEN** the tool is `search_files` and `target` is `content` or is absent
- **THEN** the payload has `tool_name` `Grep` and `tool_input` with `pattern`, `path` and `glob` from `file_glob`

#### Scenario: File search
- **WHEN** the tool is `search_files` and `target` is `files`
- **THEN** the payload has `tool_name` `Glob` and `tool_input` with `pattern` and `path`

#### Scenario: Edit and write
- **WHEN** the tool is `patch` or `write_file`
- **THEN** the payload has `tool_name` `Edit` for `patch` and `Write` for `write_file`
- **AND** `tool_input.file_path` is the absolute path from `path`

#### Scenario: RepoWise MCP tool
- **WHEN** the tool name starts with `mcp__` and contains `repowise`
- **THEN** the payload has the same `tool_name` and the Hermes arguments as `tool_input`

#### Scenario: Other tool
- **WHEN** `transform_tool_result` fires for `web_search`
- **THEN** the plugin does not start a hook program
- **AND** the plugin returns `None`

### Requirement: Tool result translation
The plugin SHALL send the result of a bridged file or search tool as a `tool_response` in the Claude Code shape. The plugin SHALL send the result of a RepoWise MCP tool or of `terminal` without a change.

#### Scenario: Read result
- **WHEN** the `read_file` result has `content` and `total_lines`
- **THEN** `tool_response` is `{"type": "text", "file": {"filePath": <absolute path>, "content": <content>, "numLines": <line count of content>, "startLine": <offset>, "totalLines": <total_lines>}}`

#### Scenario: Content search result with no match
- **WHEN** the `search_files` result for a content search has `total_count` 0
- **THEN** `tool_response` is `{"mode": "content", "content": "", "numLines": 0}`

#### Scenario: File search result
- **WHEN** the `search_files` result for a file search has `files` and `total_count`
- **THEN** `tool_response` is `{"filenames": <files>, "numFiles": <total_count>}`

### Requirement: Tool result context
The plugin SHALL send a `PostToolUse` payload to `repowise-augment` after a bridged tool call that did not fail. The plugin SHALL append the returned context text to the tool result and SHALL keep the original result text.

#### Scenario: Stale read after an edit
- **WHEN** a session reads a file, edits that file with `patch`, and reads the file again
- **THEN** the second `read_file` result is the original result, a blank line, and the context text that `repowise-augment` returned

#### Scenario: No context text
- **WHEN** `repowise-augment` writes no output for a `PostToolUse` payload
- **THEN** the plugin returns `None`

#### Scenario: Replacement output is off
- **WHEN** the plugin starts `repowise-augment`
- **THEN** the environment of the subprocess has `REPOWISE_HOOK_UPDATED_OUTPUT=0`

### Requirement: Failed tool context
The plugin SHALL send a `PostToolUseFailure` payload to `repowise-augment` after a bridged file, search or edit tool call that failed. The payload SHALL carry the failure text in `error`. The plugin SHALL send a missing-file failure in the words that Claude Code uses.

#### Scenario: Read of a path that does not exist
- **WHEN** `transform_tool_result` fires for `read_file` with `status` `error` and an `error_message` that starts with `File not found:`
- **THEN** the payload has `hook_event_name` `PostToolUseFailure`, `tool_name` `Read` and `error` `File does not exist.`
- **AND** the plugin appends the returned context text to the tool result

#### Scenario: Other failure
- **WHEN** `transform_tool_result` fires for `search_files` with `status` `error` and an `error_message` that does not start with `File not found:`
- **THEN** the payload has `hook_event_name` `PostToolUseFailure` and `error` equal to `error_message`

#### Scenario: Failed RepoWise MCP tool or terminal command
- **WHEN** `transform_tool_result` fires with `status` `error` for `terminal` or for a RepoWise MCP tool
- **THEN** the plugin does not start a hook program

### Requirement: Terminal result context
The plugin SHALL send a `PostToolUse` payload with `tool_name` `Bash` after a `terminal` call only when the command changes the Git history. Those commands contain `git commit`, `git pull`, `git merge`, `git rebase` or `git cherry-pick`.

#### Scenario: Commit
- **WHEN** `transform_tool_result` fires for `terminal` with the command `git commit -m "x"`
- **THEN** the plugin sends a `PostToolUse` payload with `tool_name` `Bash` and `tool_input.command` equal to the command

#### Scenario: Command that does not change the Git history
- **WHEN** `transform_tool_result` fires for `terminal` with the command `ls -la`
- **THEN** the plugin does not start a hook program

### Requirement: Terminal command rewrite
The plugin SHALL send a `PreToolUse` payload with `tool_name` `Bash` and `permission_mode` `bypassPermissions` to `repowise-rewrite` before a foreground `terminal` call. The plugin SHALL replace the command when the program returns `updatedInput.command`.

#### Scenario: Rewrite
- **WHEN** `pre_tool_call` fires for `terminal` with the command `git status`
- **AND** `repowise-rewrite` returns `updatedInput.command` `repowise distill --source hook-bash git status`
- **THEN** the plugin returns `{"action": "modify", "args": {"command": "repowise distill --source hook-bash git status"}}`

#### Scenario: No rewrite
- **WHEN** `repowise-rewrite` writes no output
- **THEN** the plugin returns `None`
- **AND** Hermes runs the original command

#### Scenario: Background or pseudo-terminal command
- **WHEN** `pre_tool_call` fires for `terminal` with `background` true or `pty` true
- **THEN** the plugin does not start a hook program

#### Scenario: Output without a command
- **WHEN** `repowise-rewrite` returns a JSON object that has no `hookSpecificOutput.updatedInput.command` string
- **THEN** the plugin returns `None`

### Requirement: Fail open
A failure of a hook program SHALL NOT change, block or delay a Hermes tool call or turn beyond the time limit. The time limit SHALL be 10 seconds for `repowise-augment` and 5 seconds for `repowise-rewrite`.

#### Scenario: Time limit
- **WHEN** `repowise-rewrite` does not exit in 5 seconds
- **THEN** the plugin stops the subprocess and returns `None`

#### Scenario: Output that is not valid
- **WHEN** a hook program exits with a non-zero code or writes output that is not a JSON object
- **THEN** the plugin returns `None`

#### Scenario: Error in the plugin
- **WHEN** a hook callback of the plugin raises an exception
- **THEN** the callback returns `None` and the exception does not reach Hermes

### Requirement: Inactive conditions
The plugin SHALL register no hooks when a hook program is not on `PATH`. The plugin SHALL start no hook program when the Hermes terminal backend is not `local`.

#### Scenario: RepoWise is not installed
- **WHEN** Hermes loads the plugin and `repowise-augment` or `repowise-rewrite` is not on `PATH`
- **THEN** the plugin registers no hooks
- **AND** the plugin writes one warning to the Hermes log

#### Scenario: Remote terminal backend
- **WHEN** a bridged hook fires and the terminal backend is `docker`
- **THEN** the plugin does not start a hook program
- **AND** the plugin returns `None`
