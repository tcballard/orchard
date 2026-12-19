---
schema_version: 1
id: ORCHARD-01K8W7PTVX41
type: decision
---
# ADR-001: Limit entry cleanup to the installed system

## Context

Several systems can share one boot partition. A kernel missing from one
root may still be in use by another. See the [boot contract](../../docs/boot-contract.md).

## Decision

During sync, identify this system by its token in paths and the root
PARTUUID in entry options. Leave other systems' entries and files alone.

## Consequences

Check both the removal of obsolete entries and the survival of another
system's files. See `test_gone_kernels_lose_their_entries_and_other_systems_keep_theirs`
in [BootEntries](../../tests/test_install_device.py).

## Status

Accepted

## Category

Architecture

## Alternatives Considered

Rebuilding the whole partition from the current root would lose entries
for other installations.

## Code Constraints

```yaml
version: 1
eligibility: ineligible
reason: "Ownership depends on the contents of multiple entries. Run the BootEntries fixture."
```
