# Trial of AsDecided for Orchard

Can a fresh contributor find the relevant rule before writing a patch?
Try this on boot entry changes for two weeks. No install is required for
normal contributions. There is no new CI job, merge condition or build step.

## Decision index

| When reviewing | Read | Check |
| --- | --- | --- |
| Cleanup on a shared boot partition | [Entry ownership](../decisions/decisions/adr-001-entry-ownership.md) | Another system keeps its entries and files |
| Package upgrade or removal | [Kernel fallback](../decisions/decisions/adr-002-kernel-fallback.md) | Keep one fallback and prune only marked directories |
| Claims about a board | [Device evidence](../decisions/decisions/adr-003-device-evidence.md) | Compare the claim with the hardware report |

Accepted describes the existing rules in the [boot contract](boot-contract.md)
and [contribution guide](../CONTRIBUTING.md). Adopting AsDecided is still a
proposal. If the sources change, update the corresponding record in the same PR.
If a patch conflicts with a rule, ask for review before changing the rule.

## Try it locally

From the checkout root with [AsDecided Core](https://github.com/asdecided/core)
installed, run each command separately. The last command runs the existing
host tests in temporary directories and needs no attached device.

```sh
decided validate decisions/
decided sentry decisions/ --repository . --full
PYTHONPATH="$PWD/src:$PWD/tests" python3 -m unittest test_install_device.BootEntries
```

Sentry checks the fallback marker assignment in
[boot-entries](../boot/initramfs/install/boot-entries). A failure is a prompt
to review compatibility. A refactor could trigger it even when behaviour is
unchanged. The tests check behaviour. Neither verifies a physical boot.

With a local AsDecided MCP client, start `decided-mcp --root .` from the
checkout root as its stdio server. Ask the agent to use `search_artifacts`
for "fallback" and `get_artifact` for the matching ID. A useful trial question
is "Which old kernel directories may be pruned, and which test proves it?"
Look for ORCHARD-01K8W7PTVX42, the marker and the relevant test in the answer.

## Review after two weeks

For each relevant PR note whether the contributor found the rule before
review, whether a reviewer had to repeat it and any false alarms or upkeep.
Compare with recent similar PRs. If no relevant PRs arrive, replay a past
change and label it as a replay. Keep the pilot only if maintainers find it
useful. Reverting the pilot commit removes the records and index without
changing the installer or the existing tests.
