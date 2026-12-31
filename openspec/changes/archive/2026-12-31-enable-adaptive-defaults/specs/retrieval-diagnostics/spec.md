# Spec Delta

## MODIFIED Requirements

### Requirement: Local measurements
The plugin SHALL collect measurements only when explicit workspace routing is active and the profile explicitly sets `diagnostics` to the Boolean `true`. It SHALL report local totals by tool and elapsed time for matched calls. It SHALL distinguish a dispatch failure from a response that has missing targets or no synthesis.

#### Scenario: Mixed outcomes
- **WHEN** a session includes a successful search, an ambiguous route, a stale partial result, a provider fallback and a failed request
- **THEN** the local summary distinguishes each outcome and counts resolved and missing targets separately
- **AND** it distinguishes a prevented dispatch from an executed call
- **AND** it counts repeated queries separately from repeated notifications for one call

#### Scenario: Concurrent calls
- **WHEN** two calls finish out of order or one has no start event
- **THEN** each duration belongs to the matching call and a missing duration remains unknown
- **AND** the summary does not equate overlapping durations with user wait time

#### Scenario: No consent
- **WHEN** a new or upgraded profile omits `diagnostics` or sets it to `false`
- **THEN** the plugin collects no measurement counters or call durations and emits no usage totals
- **AND** guidance and configured routing remain available without those measurements

#### Scenario: No verified server
- **WHEN** the operator enables diagnostics without a workspace
- **THEN** the plugin collects no measurements and emits no totals

#### Scenario: Explicit local consent
- **WHEN** an operator enables diagnostics for an explicit workspace
- **THEN** the plugin reports aggregate measurements for identified calls in that profile only
- **AND** the same query and result reach the server and the agent with or without diagnostics
- **AND** setting `adaptive` to `false` disables measurements even when `diagnostics` is `true`
