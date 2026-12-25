<!-- SPDX-License-Identifier: MIT -->

# Debian DKMS packaging

The canonical package is `rp1-gpclk-dkms`; its generated filename is recorded in the candidate manifest. Use the
[complete candidate procedure](release-candidate.md) to build and independently
validate its exact source, package, inventory, checksums and provenance.
For a direct build, render the changelog in a disposable copy with
`python3 scripts/version_identity.py prepare-debian` before running
`dpkg-buildpackage --no-sign -b`. This builds only a local package, without candidate
identity or publication status.

## Package contents

One DKMS instance, the exact instance recorded by DKMS, owns `rp1_gpclk_dkms` and
`rp1_route_controller`. The package stages their complete source closure below
the versioned `/usr/src` destination recorded by its installation manifest: Kbuild, Makefile, rendered DKMS configuration,
consumer/controller sources, internal headers, both canonical UAPIs, both DTS
sources and the deterministic embedded-overlay generator. DKMS uses the explicit
runtime-controller profile; the consumer has its controller dependency/interlock
and no OF autoload alias. Direct ordinary source builds remain available.

Both overlays remain inactive:

- `/usr/lib/rp1-gpclk-dkms/overlays/rp1-gpclk-gpio4.dtbo`;
- `/usr/lib/rp1-gpclk-dkms/overlays/rp1-gpclk-gpio20.dtbo`.

Systemd unit files are staged directly as data; no systemd debhelper lifecycle
generator is invoked.

The package installs `/usr/sbin/rp1-route`, package guards, signature and
index verification, deferred detection and the [boot unit](../contracts/runtime-update.md).

The generated installation manifest inventories every data member, including
directories, modes and SHA-256. Provenance independently records root ownership,
control members and hashes. No system UAPI is installed under `/usr/include`.
No application source or qualification harness is packaged.

## Prerequisites and passive lifecycle

The package requires a supported DKMS installation, Python, OpenSSL,
device-tree-compiler and zstd. Native DKMS must support the package build,
signing and removal hooks. Check the expanded maintainer scripts before
installation, external orchestration supplies exact stock Raspberry Pi headers
for the required kernels. `BUILD_EXCLUSIVE_KERNEL` uses standard exclusion
behavior for kernels outside `+rpt-rpi-2712` and `+rpt-rpi-v8`; it is a build-scope
filter, not qualification. Configuration builds every eligible installed header
tree rather than only the running/newest pair.

Preflight rejects foreign files, unverified loaded state, stale firmware
routes, unsafe includes and legacy ownership. Removal requires unloaded modules.

DKMS configuration must be static and use canonical trees;
nonempty `modprobe_on_install`, `post_transaction` or `symlink_modules`, and
package-specific override files, are refused. Even the string `false` is
nonempty to DKMS. Dynamic configuration is not executed by the guard.

For signing-capable effective DKMS header configurations, the guard requires an existing administrator
key and certificate before DKMS can generate replacements. Filesystem keys must
be root-owned mode 0600; public certificates must be root-owned and not writable
by group/others. The guard neither reads private key bytes nor creates keys.
Unrecognized signing mechanisms need separate review. See [signing](signing.md).

Installation never selects a route, loads either module, applies an overlay,
changes boot files, operates a service, opens an endpoint or submits output.
A compatible running pair can remain active during disk changes.

## Transitions, removal and rollback

The supported transition policy is [package lifecycle and recovery](package-lifecycle.md).
The maintained synthetic version fixture uses the same passive package contract
as the candidate. It exercises ordinary upgrades, explicit removal and rollback,
and interrupted configuration without importing historical package behavior.
Unknown repository and lifecycle identities confer no transition authority.
Before a standalone version change run the extracted incoming guard as
described above. Clean absence and verified exact repeats use embedded checks.

Exact repeated installation retains the attributable installed modules; missing
data is repaired through native DKMS convergence. Compatible package upgrades
replace the outgoing instance across all eligible installed kernels. Product and
Debian ordering are defined by the [version contract](../contracts/versioning.md). Incoming preinst embeds the
exact new read-only guard. Complete dpkg data hashes, modes, private directories,
DKMS source/kernel links and installed/cache ELF identities must agree. Present
modified or foreign objects are preserved through refusal; missing data may be
restored by an exact reinstall. Removal and purge retain administrator signing
material, trust, shared configuration, the route group and unrelated state.
Runtime/development/application-owned records require their owning cleanup first.

The maintained disposable Linux harness exercises real dpkg/APT and native DKMS;
command failures and header signing/compression variants are recorded separately.
It does not establish target module loading, service-manager behavior, trust
enforcement, application acceptance or RF qualification.

Target-built modules are not package payloads. For each installed kernel and
both module names, record the actual `.ko`, `.ko.xz`, `.ko.gz`, `.ko.zst` or
`.ko.bz2` file SHA-256 separately from the decompressed ELF SHA-256, build note,
vermagic and signing identity. Stripping, signing and compression are explicit
target transforms. The release manifest does not fabricate those values.
