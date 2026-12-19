---
schema_version: 1
id: ORCHARD-01K8W7PTVX43
type: decision
---
# ADR-003: Reserve working status for observed device behaviour

## Context

A passing test can verify a boot entry without showing that the device
boots. Contributors rely on the [compatibility matrix](../../docs/compatibility.md)
when deciding what to try.

## Decision

Apply the [testing rule](../../CONTRIBUTING.md#testing) to each board.
Only report a feature as working after observing it on that device.
Record the image, command and result in review.

## Consequences

Keep untested boards enabled where the shared feature applies. Update the
device and chip data when evidence changes and regenerate the matrix as
described in [the agent guide](../../AGENTS.md#device-specs-and-capabilities).

## Status

Accepted

## Category

Architecture

## Alternatives Considered

Inferring success from a related board can conceal wiring differences.

## Code Constraints

```yaml
version: 1
eligibility: ineligible
reason: "A reviewer must confirm the hardware observation for the named board."
```
