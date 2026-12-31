# retrieval-diagnostics Specification

## Purpose

Measure retrieval outcomes and elapsed time without collecting repository contents or conversation text.

## Requirements

### Requirement: Local measurements
The plugin SHALL collect measurements only when the adaptive policy is active and the profile explicitly sets `diagnostics` to the Boolean `true`. It SHALL report local totals by tool and elapsed time for matched calls. It SHALL exclude internal inventory requests. It SHALL distinguish a dispatch failure from a response that has missing targets or no synthesis.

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
- **AND** adaptive feedback and automatic routing remain available without those measurements

#### Scenario: No verified server
- **WHEN** the operator enables diagnostics but the selected server does not own the query
- **THEN** the plugin collects no measurements and emits no totals

#### Scenario: Discovery is not a user query
- **WHEN** an inventory lookup precedes a user query with diagnostics enabled
- **THEN** the summary excludes the internal lookup and any lookup failure
- **AND** an executed query without `repo` is not a prevented query
- **AND** the plugin does not log the inventory, server paths or credentials

#### Scenario: Explicit local consent
- **WHEN** an operator sets only `{"diagnostics": true}` or retains a valid `0.2.0` profile with diagnostics enabled
- **THEN** the plugin reports aggregate measurements for identified calls in that profile only
- **AND** a successful single-repository call without `repo` counts as executed
- **AND** the same query and result reach the server and the agent with or without diagnostics
- **AND** setting `adaptive` to `false` disables measurements even when `diagnostics` is `true`

### Requirement: Limit retained data
The plugin SHALL limit diagnostic data to local aggregates and bounded temporary state. It SHALL discard temporary state at session end or eviction. It SHALL NOT send measurements to an external service.

#### Scenario: Confidential inputs
- **WHEN** a query contains a unique test value in the text, alias, path, environment or answer
- **THEN** neither the summary nor a diagnostic message contains that value, the raw payload or session identifiers
- **AND** the plugin creates no database or transcript file

#### Scenario: Disabled or unavailable diagnostics
- **WHEN** diagnostics are off or the local report cannot be written
- **THEN** the plugin emits no measurements and the tool behavior does not change
