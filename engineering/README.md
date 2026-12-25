<!-- SPDX-License-Identifier: MIT -->

# Engineering reference

The [operator handbook](../docs/index.md) covers standalone installation and use.

## Start with the management profile

Read the [module contract](contracts/rp1-gpclk-dkms-module-contract.md).
Use Debian for installation and `rp1-route` for privileged route control.
Keep exact-source development separate.

For hardware-free work, start with [testing](testing.md#run-the-offline-checks).
For an existing WsprryPi installation, use the operator handbook before reaching
for lower-level tools. Command examples with mutation are alternatives for a
reviewed state, not a script to execute in sequence.

[Source provenance](source-provenance.md) identifies imported source and adapted fixtures.

## Contracts

- [Module ownership, safety, compatibility and distribution](contracts/rp1-gpclk-dkms-module-contract.md)
- [Canonical userspace interface](contracts/uapi.md)
- [Route manager](contracts/route-manager.md)
- [Runtime controller](contracts/runtime-controller.md)
- [Runtime output reconciliation](contracts/runtime-output.md)
- [Runtime updates](contracts/runtime-update.md)
- [Exact development identity](contracts/development-identity.md)
- [External qualification harness integration](contracts/qualification-harness-integration.md)

## Development and administration

- [Testing and maintained inventory](testing.md)
- [Exact-source development](operations/source-development.md)
- [Debian packaging](operations/debian-packaging.md)
- [Package transitions, recovery and rollback](operations/package-lifecycle.md)
- [Module lifecycle](operations/lifecycle.md)
- [Signing and trust](operations/signing.md)
- [Diagnostics implementation and limits](operations/diagnostics.md)
- [Release build and publication](operations/release-candidate.md)
- [Reusable release checklist](operations/release-checklist.md)
- [Route qualification evidence](operations/qualification-metadata.md)
- [Documentation maintenance and publication](documentation.md)
- [Reusable repository cleanup instructions](development/repository-cleanup-prompt.md)

These procedures do not grant installation, module/overlay, GPIO, transmission
or RF authorization. Follow the applicable ownership and safety contract.
