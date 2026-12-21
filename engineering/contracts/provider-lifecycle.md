<!-- SPDX-License-Identifier: MIT -->

# Provider installation lifecycle

`scripts/provider_lifecycle.py` is the public installation facade. It owns
provider source/package verification, installation, repeat/replacement/upgrade
classification, predecessor recovery retention, native lifecycle operations,
runtime preparation, neutral activation, removal, and provider absence checks.
It composes the existing development, package, and runtime implementations.

The application selects a source channel or exact source/artifact and supplies
its interface requirements. It owns its configuration, executable, services,
web integration, application companions, and application file retirement.
Neither side reconstructs the other's private recovery plans.

## Public identity

`identity` returns one bounded JSON envelope with integer `schemaVersion: 1`,
`contract: rp1-gpclk-provider-lifecycle-v1`, the operation, and `status: ok`.
Its sole repository authority is `WsprryPi/RP1-GPCLK-DKMS`. Other repository
identities and application-owned receipt imports are rejected. Its `providerIdentity` has the `rp1-gpclk-provider-identity-v1` contract and
reports repository/module, product and Debian versions, runtime/lifecycle
interfaces, lifecycle capabilities, both route compatibility identities, and
canonical consumer/controller UAPI hashes. The canonical version header is the
only product-version declaration. Python assignment syntax is not an interface.

Online release selection checks the GitHub repository name and numeric ID
`1334244961`. Automatic and explicit selections require a `v`-prefixed product
tag with major version 2 or later. No historical release is a fallback.

Before invoking selected helpers, the trusted caller verifies that the exact
commit is a strict descendant of `3cbc438324d62d16bf325ea8a39e2f081a43ba7c`.
This applies to tagged sources, exact commits, devel and local snapshots.
The committed consumer contract must identify the same repository, ID and
runtime interfaces. The canonical header must identify a supported product.
Missing ancestry or conflicting evidence stops selection. Local verification
does not query GitHub. Consumers selecting the facade itself must enforce
the same boundary before executing it.

A historical receipt, including one with the current repository name, does
not establish ownership. Preserve its evidence and station data. Recover and
retire it with its original owner before a clean installation. Never rewrite
or import it into a current installation.

Consumer requirements contain an integer schema version, required interface
contracts, canonical UAPI hashes, and lifecycle capabilities. Product numbers
do not select a consumer implementation. A later or prerelease product can be
accepted only while its declared interfaces satisfy the consumer. Kernel query
sizes, limits, capabilities, resource identities, and safety state remain
independent runtime requirements; metadata does not grant execution authority.

## Planning and effects

Commands use `--client CLIENT_ID` before the operation. The provider receipt
records that client separately from provider ownership. A client cannot replace
or remove another client's instance. The default receipt is
`/var/lib/rp1-gpclk-dkms/provider-installation.json`.

1. `prepare --state-dir PRIVATE_DIRECTORY --install auto|true|false
   --source SELECTOR --source-policy development|production|explicit-source
   --requirements REQUIREMENTS_JSON` resolves a source once, validates identity,
   requirements, existing ownership and semantic/native ordering, and writes
   only caller-selected private staging data. It returns the installation
   decision, transition classification, and opaque `planSha256`.
2. `plan-status --state-dir PRIVATE_DIRECTORY` reads the staged plan. The caller
   must retain the digest acknowledged by `prepare` or the preceding successful
   effect and reject an unexpected digest change.
3. `prepare-runtime-update --state-dir PRIVATE_DIRECTORY --plan-sha256 DIGEST`
   prepares the installed runtime through its public update contract before
   application/provider replacement.
4. `apply --state-dir PRIVATE_DIRECTORY --plan-sha256 DIGEST` invokes native
   provider installation or owning predecessor removal and replacement. It
   loads neither module. The application can then install its own companions,
   configuration and executable.
5. `activate-runtime --state-dir PRIVATE_DIRECTORY --plan-sha256 DIGEST`
   establishes the exact neutral runtime through the existing runtime facade.
   It selects no route and grants no output authority.

Each successful effect returns the newly acknowledged plan digest. Plans bind
the frozen candidate and predecessor receipt digest; effects reject stale
receipts and revalidate exact source/package/runtime inputs. The global
existing `/run/lock` directory inode serializes provider effects without creating a dedicated lock file. If an older coordination file already exists, the provider also locks it and retains it until reboot so existing waiters cannot acquire a replacement inode. Native DKMS/package/runtime locks and guarded
recovery remain authoritative for their respective effects.

Identical source/artifact inputs retain attributable installed modules and the
original native removal receipt. A changed source or release payload at equal
SemVer precedence is a replacement. Increasing SemVer is an upgrade; release
transitions also require nondecreasing native Debian order and reject ordering
disagreement. Build metadata has no SemVer precedence. Downgrades require
explicit owning removal and reinstall. None of these classifications permits
overwriting unexplained changed installed files or adopting foreign state.

Forward release replacement retains the predecessor ownership receipt and
verifies its installed payload through native removal preflight. It does not
download or require the outgoing Debian package: ordinary editable releases
can replace that URL, and forward update does not consume that package or
automatically reinstall the predecessor. Previously cached packages remain
untouched. An explicit downgrade/reinstall separately requires a verified
package; development removal still retains its required owning rollback tools.

There is no automatic retry of a failed effect. Preserve the staged plan,
receipt, and recovery inputs. A fresh installation request observes the actual
interrupted state and uses the existing attributable recovery workflow.

When completed runtime preparation has removed its installed entrypoint and runtime receipt, the facade verifies an already-passive release against the installed predecessor's manifest and recorded module hashes. Complete package identity, absent runtime state and endpoints, an exact passive overlay directory, and inactive manager units are required. Incoming tooling does not substitute its own package version for the predecessor's identity. Remaining runtime state continues through the public runtime recovery interface; changed or unproven passive state is refused. This verification performs no package, module or service effect and does not change the predecessor receipt.

## Removal and retained tools

`status` validates and returns the provider receipt. `removal-plan` supplies an
opaque digest for the current receipt. Use `prepare-runtime-removal` with its
reviewed digest before application teardown, obtain a fresh `removal-plan`, then
use `remove --plan-sha256 DIGEST`. A successful removal proves
`postconditions.providerAbsent: true` and
`postconditions.transmissionAuthorized: false`. Nonzero exit status, malformed
JSON, unknown contracts, or contradictory postconditions are failures.

The provider retains a content-addressed complete facade closure under
`/var/lib/rp1-gpclk-dkms/facade`, independent of runtime inverse deployment.
`active.json` identifies its exact entry point and file hashes. Clients verify
the root-owned, non-writable, no-symlink closure before execution. Owning removal
retires verified facade copies after native absence is established. The
receipt also records dedicated configuration/drop-in directories absent before
installation; removal retires those only when still owned and empty. Existing
or nonempty directories are preserved.
Terminal removal validates and retires attributable runtime journals and predecessor recovery inputs after native absence. Unknown files, substituted paths, active locks and foreign ownership stop retirement and preserve recovery evidence. A root-owned retirement receipt outside the provider directory and a file inventory permit retry after partial deletion; remaining files must match that inventory and new or changed files stop the retry. Installation refuses an unresolved retirement. Internal predecessor removal during upgrade does not retire this state. The public status includes the boolean `retirementPending` so clients can discover that retry without interpreting private journals.

A separate ownership receipt records whether this installation created `rp1-gpclk-route`. Terminal removal deletes that group only when its GID is unchanged, it has no account members or primary users, and no remaining files on the root filesystem use it. Pre-existing or shared groups remain with a diagnostic. The empty runtime directory is retired only after native absence.

Production source selection requires actual eligible published artifacts.
Development selection can use exact authoritative commits or explicitly selected
clean local development checkouts with canonical origin and complete provenance.
Local fixture commits remain unpublished development evidence. Installation,
neutral administration, native lifecycle tests, and RF qualification are separate.

## Non-installing release acceptance

`verify-release --state-dir PRIVATE_DIRECTORY --requirements REQUIREMENTS_JSON`
verifies a published release through the provider's artifact/source parser. The
optional `--tag TAG` selects one eligible published release; otherwise selection
uses the latest eligible published release, including prereleases, by SemVer
precedence. `--compare-candidate DIRECTORY` requires
the independent local candidate's complete asset inventory and hashes to match
the publication. The `release-audit` capability advertises this interface.

The operation writes only private caller staging data. It performs no installed
inventory, runtime, package installation/removal, service, overlay, or module
operation. Its public result reports source commit/tree, provider identity,
publication verification, candidate comparison, and `installationPerformed: false`.
A release-profile rebuild alone never establishes publication or qualification.

### Release tags and public availability

Release verification resolves the selected Git tag and requires the installation manifest's source commit to match it. Missing tags do not permit a fallback to release prose, a moving branch, or an alternative source-identity record. Package, source, product-version and UAPI checks remain mandatory.

Keep origin release tags required for public hosting. Deleting a GitHub release's tag can automatically convert that release to a draft and withdraw its public asset URLs. Restoring public status can reset publication timestamps; record that effect without presenting the reset time as original publication history. Removing an unused local tag does not remove the origin tag or affect GitHub hosting.

## Native package handoff

For a WsprryPi-managed release predecessor, the enrollment coordinator can call `apt-release` and `apt-accept` with the same private prepared release directory and plan digest. The coordinator runs outside APT. Before station quiescence, `apt-check` verifies the reviewed plan, predecessor identity, and absence of a conflicting provider retirement. The provider requires its station client's live, persistent idle attestation before each effect. It retires the bound runtime through the provider update protocol, verifies the passive predecessor, and journals ownership before retiring its receipt. A retirement retry revalidates the installed predecessor files and modules while the journal still withholds permission to unpack, including after the receipt has been removed. The released package's outgoing and incoming preflights still run.

The coordinator owns the native APT invocation. Acceptance requires evidence that the reviewed archive passed to dpkg and APT completed, the configured candidate version, installed manifest inventory, and matching DKMS modules. The provider records the successor, activates its neutral runtime through the normal lifecycle, and publishes its retained facade. Acceptance checks the version and kernel release of each installed module and requires a complete pair for every predecessor kernel. Acceptance retries recheck the installed package files and module hashes. A retry after neutral activation also checks the confirmed runtime receipt digest before station handback. Route selection remains under station operator control.

The incoming authenticated provider handles the next upgrade before unpack. A completed journal remains valid for retries of its exact plan and state directory. A different plan requires a strictly newer Debian release or packaging revision, valid version ordering, the current reviewed ownership digest, agreement with the completed successor and runtime digest, the configured package version and installed file inventory, and the recorded module pairs. The previous plan directory may be absent. The coordinator must retain the journal.

`apt-check` only checks admission. Under the lifecycle lock, `apt-release` obtains fresh station inhibition evidence, rechecks the journal and ownership, and atomically replaces the completed journal with the new predecessor in the releasing phase before teardown. An interruption leaves either the original completion or a resumable new transaction. Incomplete work excludes other plans. `apt-accept` cannot start retirement or replace a ticket.

### First-install APT release interface

Starting with v2.0.4, the distribution includes `apt_first_install.py` as a separate release asset. It must run before Debian unpacks the package. The client authenticates the release repository and exact commit independently, compares the download with `scripts/apt_first_install.py` from that commit, and verifies both `SHA256SUMS` and the `aptFirstInstall` entry in `release-metadata.json`. A matching checksum from the same download alone does not establish trust. Pin the reviewed SHA-256 in the enrollment record and verify it on both calls. Keep the file root-owned and protected from non-root writes. Preserve the verified helper and private state until recovery completes. The command imports the selected release's provider lifecycle under isolated Python. Git and the reviewed source checkout must be available before admission. Invoke it with isolated Python as root using `python3 -IB apt_first_install.py admit STATE PLAN_SHA256 DEB_SHA256` before unpack and the identical arguments with `accept` after configuration. The client prepares the authenticated release in private transaction storage and supplies the SHA-256 of the exact Debian archive from the authenticated Packages index. PLAN_SHA256 is the canonical prepared plan digest. STATE is a private root-owned directory named `/var/lib/wsprrypi-apt/first-` followed by 32 lowercase hexadecimal digits. Only an absent provider with no pending handoff qualifies. Both steps verify the prepared source and release under provider control. Neither step invokes APT.

Admission records absence and the reviewed identities. Acceptance requires that witness, the configured package, installed release inventory, and matching kernel module pairs. It establishes passive ownership before deploying the neutral runtime and publishing the facade. Recovery rechecks the same evidence, ownership, and inventory. A completed runtime must still be neutral and match its sealed receipt. An old completed request cannot restore the runtime after retirement. Existing deployments use the replacement protocol. The command cannot adopt arbitrary installed packages, select a route, or enable transmission. A nonzero exit blocks the handoff. Do not substitute a newer release during recovery.
