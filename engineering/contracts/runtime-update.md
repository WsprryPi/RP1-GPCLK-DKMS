<!-- SPDX-License-Identifier: MIT -->

# Activation and recovery

An ordinary upgrade replaces disk artifacts only. The boot generator requests
`rp1-gpclk-boot.service` after local filesystems and deferred detection.
An eligible target with installed modules and no loaded pair passes the
package guard before modprobe resolves the clock module's route dependency.
Both start neutral. No client or saved route is activated.

The running pair must agree internally. Its v1 interface can remain usable
across compatible disk upgrades. Never require equality with the incoming
product version for output. Matching build notes only compare loaded and
installed modules for the running kernel. Missing, mismatched or unreadable
evidence requires investigation. A newer kernel also needs its own checks.

For each authorized route record host, kernel, boot ID, package, DKMS state,
both loaded GNU build notes, pair identities, corresponding on-disk ELF
hashes, effective tree, boot unit, interface, inhibit and passive state before
upgrade, before reboot and after reboot. The running identities and route
must persist until reboot. Verify a new boot with the intended kernel, both
expected notes, effective neutral configuration, fresh controller session and
safe idle state before reselecting a route. Stop on any inconsistency. Retain
the prior authenticated package and recovery access. Treat actual boot
activation as unverified without these observations.

Use [managed exit](../../docs/maintenance.md) only for an attributable legacy
installation. An ordinary upgrade has no migration hooks.
