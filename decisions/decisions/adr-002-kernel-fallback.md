---
schema_version: 1
id: ORCHARD-01K8W7PTVX42
type: decision
---
# ADR-002: Preserve a fallback across kernel upgrades

## Context

A package upgrade can remove the modules of the last bootable kernel.
The [boot contract](../../docs/boot-contract.md) defines how save and sync cooperate.

## Decision

Keep the package kernel and one saved fallback, preferring the running
kernel. Mark restored directories with `.orchard-kept`. Only prune
directories marked as kept.

## Consequences

Changing the marker can strand existing saved kernels. Review migration
before changing its spelling. The source check below only detects a change
to the marker assignment. Run `test_an_upgrade_keeps_the_previous_kernel_and_prunes_to_two`
and `test_only_kept_kernels_are_ever_removed` in [BootEntries](../../tests/test_install_device.py)
to verify behaviour.

## Status

Accepted

## Category

Architecture

## Alternatives Considered

Keeping every old kernel consumes limited space. Keeping only the newest
removes the fallback after an upgrade.

## Code Constraints

```yaml
version: 1
eligibility: eligible
reason: "The saved kernel marker is shared across package upgrades."
rules:
  - id: preserve-fallback-marker
    kind: require_pattern
    path_glob: "boot/initramfs/install/boot-entries"
    pattern: '(?m)^[ \t]*MARKER=["\x27]?\.orchard-kept["\x27]?[ \t]*(?:#.*)?$'
    message: "Check compatibility with existing .orchard-kept directories before changing the marker."
```
