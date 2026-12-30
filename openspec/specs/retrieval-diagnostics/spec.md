# retrieval-diagnostics Specification

## Purpose

Measure retrieval outcomes and elapsed time without collecting repository contents or conversation text.

## Requirements

### Requirement: Local measurements
The plugin SHALL collect measurements only when the operator enables diagnostics with the adaptive policy. It SHALL report local totals by tool and elapsed time for matched calls. It SHALL distinguish a dispatch failure from a response that has missing targets or no synthesis.

#### Scenario: Mixed outcomes
- **WHEN** a session includes a successful search, an ambiguous route, a stale partial result, a provider fallback and a failed request
- **THEN** the local summary distinguishes each outcome and counts resolved and missing targets separately
- **AND** it distinguishes a prevented dispatch from an executed call
- **AND** it counts repeated queries separately from repeated notifications for one call

#### Scenario: Concurrent calls
- **WHEN** two calls finish out of order or one has no start event
- **THEN** each duration belongs to the matching call and a missing duration remains unknown
- **AND** the summary does not equate overlapping durations with user wait time

### Requirement: Limit retained data
The plugin SHALL limit diagnostic data to local aggregates and bounded temporary state. It SHALL discard temporary state at session end or eviction. It SHALL NOT send measurements to an external service.

#### Scenario: Confidential inputs
- **WHEN** a query contains a unique test value in the text, alias, path, environment or answer
- **THEN** neither the summary nor a diagnostic message contains that value, the raw payload or session identifiers
- **AND** the plugin creates no database or transcript file

#### Scenario: Disabled or unavailable diagnostics
- **WHEN** diagnostics are off or the local report cannot be written
- **THEN** the plugin emits no measurements and the tool behavior does not change
