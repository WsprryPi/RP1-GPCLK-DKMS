<!-- SPDX-License-Identifier: MIT -->

# Driver ownership

Debian owns the package. DKMS owns one registration and both modules on disk.
The route module owns the temporary overlay and the clock module owns device
leases. No client has installation ownership. A client supplies its own policy,
shutdown and recovery. Compatible clients and driver releases are independent.

See [package transitions](../operations/package-lifecycle.md), [runtime updates](runtime-update.md)
and [route control](route-manager.md). Use authenticated packages with exact
source and checksum attribution. Keep origin release tags available for
reconstruction. Historical managed installations require
[owning retirement](../../docs/maintenance.md) before transition.
