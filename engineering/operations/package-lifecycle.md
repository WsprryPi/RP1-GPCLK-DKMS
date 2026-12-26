<!-- SPDX-License-Identifier: MIT -->

# Package transitions and recovery

The maintained [lifecycle matrix](../../release/package-lifecycle-matrix-v1.json)
defines supported states and results. It separates real Debian/DKMS operations,
controlled command failures and offline ownership fixtures. It is a test contract,
not a target or application qualification record.

## Identities and ownership

The maintained [synthetic version fixture](../../release/lifecycle-version-fixture-v1.json)
uses current passive packaging and both modules at a test-only version. It
exercises normal upgrades, removal, rollback, and retry in restricted containers.
Before changing versions the runner checks its private copy against the
original candidate digest and records extraction before running the helper.
Its unpack guard must refuse a foreign overlay without changing the installed
package, DKMS registrations or module hashes. After fixture cleanup the same
guard must permit an upgrade of the same archive before dpkg runs.
The fixture supplies no published predecessor identity or historical qualification.
The package owns the versioned source, guards, route tool, overlays, boot
unit and generator. Native DKMS owns the two modules and build caches.
Verify installed file ownership, integrity and signatures. Preserve administrator
configuration, signing keys and unrelated consumers. Legacy provider receipts
and runtime residue block mutation. Use the [managed exit](../../docs/maintenance.md).
A coherent resident pair can stay loaded during upgrade. Removal requires
an inactive host with neither module loaded.

## Preflight before the package manager

Authenticate the [candidate](release-candidate.md), retain the predecessor
and verify its installed scripts and files against authenticated bytes.
Exclude concurrent package, DKMS and route changes. Follow the
[operator procedure](../../docs/maintenance.md) and simulate the transaction.

Clean absence has no outgoing script. A verified identical standalone repeat
has a no-effect outgoing prerm. For these cases the embedded isolated preinst
suffices. Otherwise a standalone upgrade requires the incoming guard **before**
APT or dpkg because outgoing prerm can delete disk builds before preinst.
Use the helper extracted privately from that exact authenticated deb with
`unpack --package /absolute/candidate/PACKAGE.deb`. The matching reviewed
source helper is equivalent. Never execute an unauthenticated archive.
Require exit 0, `permitted` and the expected transition before installing
those same bytes. Refusal exits 1. The guard neither opens devices nor
reserves state. Configure and removal check again before DKMS effects.
Unknown or managed predecessors require owning recovery or retirement.
Same-version replacements are distinct from exact repeats and require
explicit review and external admission. Retry interrupted configuration
as described below.

Only packages using the current passive contract participate in ordinary
updates. Downgrades require explicit owning removal and verified absence before
reinstallation of an exact retained package. Version ordering alone grants no
rollback authority.

## Repeat, kernels, compression and signing

Exact repeated dpkg installation and APT reinstall verify the same payload and
retain intact installed modules. Missing attributable data may be restored.
Compatible newer passive packages upgrade through native dpkg/DKMS; their old
versioned artifacts must be absent afterward. See [versioning](../contracts/versioning.md). Dpkg's database lock refuses a concurrent
same-version request; independent privileged DKMS work must be excluded by its
owning orchestrator. A native `dkms install` or `autoinstall`
for an already installed exact kernel may be a no-op. Guard and audit those
operations; native DKMS registration alone does not prove installed-file identity.

For a separately approved kernel addition or native DKMS operation:

```sh
sudo python3 -I /usr/libexec/rp1-gpclk-dkms/package_preflight.py configure
sudo dkms autoinstall -k EXACT_KERNEL_RELEASE
sudo python3 -I /usr/libexec/rp1-gpclk-dkms/package_preflight.py configure
dkms status -m rp1-gpclk-dkms
```

Every eligible installed kernel must have usable headers. A missing configuration
refuses mutation. Excluded kernels remain outside the build filter and acquire
no qualification. A non-running kernel can be built/installed without loading.
Native removal for one kernel retains the others; package removal retires the
named package version across all kernels. Kernel hooks and privileged DKMS
commands are distribution-owned entry points: their orchestration must retain
the same preflight and post-operation audit. Changing global configuration or
running them outside this procedure invalidates the passive-state assumptions;
the package does not isolate arbitrary root activity.

Native installed `.ko`, `.ko.gz`, `.ko.xz` and `.ko.zst` are separate file
identities when the installed libkmod supports their compression. A `-ZLIB`
libkmod cannot inspect gzip modules: the guard refuses that state before native
DKMS effects. Unsupported bzip2 lifecycle is likewise refused. Record installed bytes and decompressed ELF hashes, version,
vermagic, signature and controller interlock for every kernel. Never conflate a
signed cache with another installed file or accept two suffixes for one module.
The bounded ELF decoder also recognizes `.ko.bz2` for identity inspection;
native creation/removal of that format is not claimed. Compression/signing fixture variants do not qualify
a kernel's signature enforcement or certificate trust.

Signing checks use DKMS's effective `include/config/auto.conf`, falling back to
`.config`. For signing-capable Debian/Raspberry Pi OS headers, a secure existing
administrator key/certificate and the canonical target signing command are
required. Dynamic framework configuration, unreviewed compression arguments,
module overrides and non-passive hooks are refused, including before removal.
Other signing distributions/mechanisms require a separate review. See
[signing](signing.md). No package operation generates a key or enrolls trust.

## Failure, removal, purge and rollback

Retain dpkg's exact state, DKMS status, failing command/stage/exit, full bounded
log and per-kernel module identities outside the checkout. After repairing only
the proven prerequisite, retry configuration:

```sh
sudo dpkg --configure rp1-gpclk-dkms
```

A missing payload file needs reinstall from the verified exact archive. Changed
or foreign files require ownership review; a retry cannot overwrite them. A
DKMS add/build/install/depmod failure leaves an attributable native prefix.
Retry removes/rebuilds that named version without duplicating registrations.
For signing-capable header configurations, the package verifies each installed
PKCS#7 signature cryptographically against only the selected public certificate
and checks that certificate's validity period. Native DKMS signing warnings do
not establish success: missing, corrupt or wrong-certificate signatures refuse
configuration. This never reads private key bytes or establishes kernel trust.

The package explicitly checks the installed module set and runs `depmod` after
native DKMS configure/removal. Its module-index verification result preserves
the command, stage, underlying exit status, signature results and diagnostic; it does not trust
DKMS's `do_depmod` success message, which can mask an index-command failure.
If removal fails, repair its prerequisite and repeat removal. Never force-remove
an unknown registration or clear a runtime journal to make recovery succeed.

After owning runtime recovery and verified module/endpoint absence:

```sh
sudo python3 -I /usr/libexec/rp1-gpclk-dkms/package_preflight.py remove
sudo dpkg --remove rp1-gpclk-dkms
sudo dpkg --purge rp1-gpclk-dkms
```

Run each selected operation separately and stop on failure. Removal and purge
are different requested outcomes; purge is not a workaround for failed removal.
Follow the original owning procedure for managed installations.

Remove and purge delete attributable package data and native DKMS artifacts;
there is no package-owned active configuration or postrm cleanup. Administrator
keys, trust, shared configuration, unrelated modules and any pre-existing groups remain.
Missing files may permit finishing interrupted removal. Modified present files
are preserved through refusal. Reinstall is a clean installation after removal.

Rollback is explicitly remove/reinstall, using the retained exact predecessor
archive and its manifest. First recover/remove any successor runtime, remove or
purge the inactive failed successor, verify its DKMS/source/modules absent, then
install the retained predecessor through its owning policy. This restores the
predecessor's package/module profile across installed kernels; it does not
restore runtime-controller sessions, routes, WsprryPi ownership/configuration,
services, a transmission or qualification. A failed predecessor configure is
retried with that exact package's own `dpkg --configure` path. Only versions using the current passive package contract are accepted.

## Disposable integration harness

Use ARM64 Linux/Docker. The [image recipe](../../tools/package-lifecycle.Containerfile)
pins its base, Raspberry Pi archive key and representative header versions.
APT tools may receive distribution updates at image construction; retain the
immutable image ID and recorded tool versions. Package tests run without a
network. They require no host boot/module/service/device mounts and no module,
reboot or hardware capabilities. Only filesystem ownership and APT user-switch
capabilities are retained. The harness prepares the selected board identity outside the container and mounts it read-only at `/rp1-board`. A link in the private `/sys` tmpfs exposes it at `/sys/firmware`. The container checks both device-tree properties before starting the test. Each scenario is removed with its container; results
and logs stay in the new external output directory. Its mode is `0700`;
individual scenario bind-mount directories use `0777` beneath it so both users
can record results without `CAP_DAC_OVERRIDE`.

```sh
docker build -t rp1-package-lifecycle -f tools/package-lifecycle.Containerfile .
./scripts/build-lifecycle-version-fixture \
  --source-commit "$(git rev-parse HEAD)" \
  --output /absolute/new/predecessor
python3 tools/run-package-lifecycle.py --image rp1-package-lifecycle \
  --candidate /absolute/verified/candidate \
  --predecessor /absolute/new/predecessor --output /absolute/new/results
```

The synthetic version-fixture builder runs in the provisioned Linux build environment, not on
macOS. Use the current exact clean source commit; no historical tag or Git object is required.
Use `--scenario` for a focused rerun. The harness records distribution,
architecture, package manager, DKMS/compiler/compression tools, header configs,
candidate/predecessor digests and every before/after transition. All service and module-loader attempts fail the test. Native DKMS is real; command faults and signing/compression
header variants are explicitly controlled test inputs.

The `packaged-runtime-baseline` scenario verifies the installed guard accepts
the owned package and preserves changed or foreign overlays through refusal.
Actual boot, service operation, target rollback, binding and RF remain separate.

## Attributable scenario results

The disposable runner requires a nonempty explicit scenario selection and one
accepted result per requested scenario. Single-scenario execution is not full
lifecycle acceptance. The lifecycle result binds a fresh
host run ID, scenario, source commit, candidate and predecessor package SHA-256,
and immutable container image ID. The container verifies source/package inputs
before and after scenario execution; the host rechecks them before final success.
Source checks compare tracked bytes and executable modes with Git objects,
including changes hidden by index flags.

Acceptance requires a bounded stable single-linked regular result file, unique
JSON keys, exact envelope fields and integer version, matching attribution,
zero container exit, PASS without an error, nonempty completed steps, and
explicit absent endpoints/unloaded modules in each step observation. Hardware
and RF qualification remain false. Expected refusal steps can have nonzero
command exits; scenario success requires their existing independent oracles.
Missing, stale, malformed, contradictory or substituted results fail aggregation.
The result envelope establishes attribution and basic completed work; the
lifecycle matrix and scenario assertions retain ownership of behavioral coverage.

Both entry points restart with isolated Python and use a fresh temporary cache
before importing local helpers. Ignored bytecode and `PYTHONPATH` cannot supply
those imports. Cache output stays outside the source tree.

## Owned cleanup

Each scenario has fresh run/scenario labels and a host-owned, bounded CID file
outside the container-writable result directory. Docker output logs also stay
outside that directory, preventing substituted container paths from redirecting
host diagnostic reads. Cleanup inspects matching
containers and their image/labels before removal. A fresh successful engine
query must prove their absence; daemon errors and ambiguous ownership fail
acceptance. An auto-removal race can succeed only with this absence evidence.
The aggregate keeps the initiating error separate from cleanup diagnostics.

Docker clients and package-lock children use dedicated process groups. Their
owner reaps them on exit, exceptions, or cancellation, escalating only within
that group. File-backed output avoids pipe backpressure. Package-lock holds
are released on every exit. SIGINT/SIGTERM cancel execution; signals received
during cleanup are deferred until cleanup finishes. This proves harness resource
cleanup only, without establishing kernel, hardware, or RF safety.

## Failure budgets and diagnostics

The driver uses one monotonic one-hour deadline and a 15-minute guard per
scenario. Command output never renews those deadlines. Cleanup runs after the
execution guard and uses 30-second Docker control guards and ten-second process
reaping guards. Container commands have ten-minute guards; package-lock release
has a three-minute completion guard. These generous hang guards exceed the
observed eight-minute complete serial run and are not readiness or product timing
requirements. Different runner provisioning can still require investigation.

Workflow provisioning, input preparation, and lifecycle steps have separate
20-, 15-, and 65-minute guards within a 105-minute job guard. Ordinary offline
and documentation jobs have 45- and 20-minute guards. APT acquisition uses two
retries and 30-second I/O guards; the pinned key and exact header-archive downloads also have three-minute
whole-transfer limits. Pip uses two retries and a 30-second socket guard. The job
and step guards bound continued slow progress across individual acquisitions.
Missing tools or exhausted acquisition budgets remain failures.

Owned command output is file-backed, checked during execution, and rejected if
it exceeds its byte budget (64 MiB for Docker, 4 MiB for container commands).
The polling interval limits detection delay, not a strict disk quota: a burst can
exceed that size before termination. Only bounded tails enter failure summaries.
The harness copies at most eight 64-KiB DKMS logs per recorded step; it does not
recursively retain the container filesystem. Private signing keys are excluded.
The always-run workflow summary reads only the bounded aggregate result and
prints scenario names, statuses, and exit codes. Empty, duplicated, rejected,
or unresolved summaries fail; complete-matrix summaries require all scenarios
and case IDs. Selected subsets are identified explicitly. Missing or invalid
results fail. Original failing steps retain their failure status. No artifact-upload
action is installed: temporary runner files expire with the runner, and bounded
job-log summaries provide diagnostics subject to the service's log retention.
Cancellation before summary execution can still prevent its publication; it
cannot establish successful validation.

## Obligation attribution

The lifecycle matrix records shared invariants once. Each case specifies
the expected exit, state and evidence class. A nonzero expected exit denotes
refusal or an injected failure.
`tools/lifecycle_coverage.py` maps each case to a scenario and required stages.
The host driver derives attribution from actual completed commands, exit codes,
and before/after observations; the container cannot add case IDs to certify its
own completeness. Each history must follow the scenario in order, from its initial empty state
through prerequisites, deliberate fixture changes, failures, retries and
applicable cleanup. A full campaign also requires both supplemental scenarios.
The header check extracts the candidate and builds and validates the clock
alone in profile 0 and the pair in profile 1 on each kernel. Unpack recovery
requires the candidate source and matching unconfigured Debian record without
DKMS effects, then successful configuration and purge.
The aggregate distinguishes a selected subset from complete matrix coverage.
Shared transitions can exercise several obligations without becoming multiple
independent fault executions.

Controlled Python-boundary failures exercise incoming pre-install and configure
interruptions. Inventory failure injects a foreign DKMS-cache member immediately
before the real inventory validator; the helper must refuse it, retain its
evidence, and converge only after the fixture removes that exact member.
Filesystem-only passive-runtime checks have explicit in-process observations,
not invented external command executions. Their service/endpoint observations
remain stubs, and they do not qualify live runtime retirement.

## Snapshot metadata

For a configured build, the runner and host check the Debian version separately
from the product version. Exactly one matching source directory must remain
under `/usr/src`. Native DKMS status must report one unqualified
`package/version, kernel, aarch64: installed` line per expected kernel in any
order, with no other registrations or warnings. Both module paths, versions,
kernel vermagic, installed hashes and the consumer interlock must agree.
A packaging revision can reuse the same product version. A rollback must
restore the retained predecessor identity. Failed builds can leave the
registration added without installed modules.

The predecessor scenario requires continuous observations through downgrade
refusal, successor purge, rollback, retry, predecessor purge and fresh install.
Removal can leave a matching Debian configuration record. Every successful
purge must clear that record immediately, including intermediate and retry
operations. The controlled predecessor removal fault occurs before DKMS
mutation. Its registration and installed module observations must remain
unchanged across the failed purge. A successful rebuild can change hashes.
Exact repeats and DKMS no-ops must preserve the installed and ELF digests,
metadata and registrations. Adding or removing v8 must preserve the 2712 pair.
Stable bytes alone cannot establish that no build command ran. Missing-module
repair starts with only the 2712 clock file removed. Its registration can carry
the native difference warning until repair.

One-shot build and removal faults must consume their marker before recovery.
Interrupted upgrades require only the successor source and added registration,
the exact half-configured Debian revision, successful queries and no modules.
Persistent compiler and depmod injections remain active through the failed command.

The image build obtains `/opt/lifecycle-inputs/zstd.deb` from authenticated APT inputs. Before removing zstd, the fixture requires a regular file without a symlink and compares its package name, version, and architecture with the installed dependency. The incoming guard can run without zstd on this uncompressed image. Restoration requires the package-specific dependency refusal and an unpacked package without DKMS effects.

External admission requires one unpack result matching the intended transition, unchanged provider observations, and unchanged archive bytes before dpkg runs. A downgrade must return the owning-removal refusal. Embedded unpack reports must agree with successful operations and dependency refusals before output is shortened. A failed installed-file probe can trigger a legitimate same-version repair.

When an operation reports completed index updates, each reported depmod
command must succeed for the observed kernels. Failed updates cannot establish
a successful install, retry or removal.

The runner retains the unique failure report before shortening command output.
The host checks its stage, command when applicable, inner exit and diagnostic.
A damaged clock requires OpenSSL CMS verification failure. The invalid certificate
fixture can instead leave an unsigned clock or fail certificate decoding.
The inventory fault identifies the injected file in the DKMS cache. Lock
contention requires the dpkg frontend lock error.

Each signed variant must report successful verification of every observed module with the same certificate across the entire fixture. Each variant must survive its exact DKMS install before immediate purge.
The raw clock corruption must trigger CMS verification failure and be restored
before that install. A successful kmod query selects the gzip branch. Without
zlib the runner retains the unique unpack guard report from the merged output
before truncation. Only an explicit compression refusal without provider residue
can substitute for the signed gzip cycle.
A failed package query cannot establish absence unless it reports the named
package missing.

Each installed module is queried once with native `modinfo --null`. The bounded
parser accepts raw `key=value` and generated `key: value` records, preserves
repeated alias ordering, requires one nonempty version and vermagic, rejects
duplicate scalar fields, and permits absent optional signing/interlock fields.
Neither resident module advertises an autoload alias. Only the clock declares
the controller interlock and depends on the controller. The controller has no
module dependency. Multiline signature material is outside the projected field set; projected
scalar fields cannot contain line breaks. Nonzero status, malformed framing,
missing identity, and oversized output fail the snapshot.

Snapshots retain installed-file and decompressed-ELF digests. Regular-file,
link-count, size, inode, mode, and timestamp checks bracket metadata collection,
and file digests must remain equal. Native compression and independent PKCS#7
verification remain separate checks; metadata is not cryptographic evidence.
Before/after observation frequency and all header/profile contexts are retained.

## Exact header provisioning

The lifecycle image downloads the exact ten representative header/base/kbuild
archives listed in `tools/lifecycle-headers.sha256` from the official Raspberry Pi
package pool. It verifies every SHA-256 before installing local archives, then
checks both header metapackage versions. The selected kernels and their matching
dependencies remain pinned even when the moving APT index omits older versions.
Download size, retries, connection, and total-transfer guards are finite; missing
or substituted archives fail provisioning. Replacing a pin requires review of
the actual archive identity and dependency closure. Header archives are build
inputs only and confer no target or RF qualification.
