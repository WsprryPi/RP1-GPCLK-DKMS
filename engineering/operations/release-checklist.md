<!-- SPDX-License-Identifier: MIT -->

# Release checklist

Use this checklist for each module release. Keep the reusable source unchecked;
record release-specific decisions, identities, results, and exceptions in the
execution chat or release review. Completing a checkbox does not authorize a
Git operation, publication, installation, module administration, GPIO, or RF work.

## Readiness

- [ ] Review the [module contract](../contracts/rp1-gpclk-dkms-module-contract.md),
  intended release scope, compatibility limits, and known issues. Confirm that
  documentation describes current behavior without unsupported promises.
- [ ] Confirm the intended product and Debian packaging identities in the
  canonical header under the [version policy](../contracts/versioning.md).
  Confirm tag, module, DKMS, package, route, UAPI, and metadata identities agree
  where required; independent interface versions retain their own contracts.
- [ ] Select one reviewed, clean source commit from the canonical repository.
  Preserve unrelated work; obtain separate authorization for any required
  staging, commit, push, or tag operation. Record the exact commit and tree.
- [ ] Require passing applicable Linux offline, package, lifecycle, documentation,
  and representative-header checks for that source. Follow
  [testing guidance](../testing.md); inspect runners and record exact results,
  environments, skipped checks, and unresolved failures outside the checkout.
- [ ] Verify compatible upgrades preserve the loaded pair until reboot.
  Check both routes against [activation requirements](../contracts/runtime-update.md)
  with separate target authorization. Verify managed retirement independently.
- [ ] For driver or runtime compatibility changes, require the
  [two physical userspace checks](../testing.md#physical-runtime-compatibility)
  against the exact candidate. Count a qualifying native upgrade once.
  A patch number alone does not require unrelated platform reruns.

- [ ] Review licensing, source provenance, security implications, and support
  claims. Build compatibility, target administration, timing, waveform, and RF
  qualification remain separate. Require scoped evidence for every claim made.
- [ ] Develop release notes describing the product, significance, WsprryPi use,
  developer integration, operating limits, and documentation links. Keep the
  draft local and excluded from Git until it is used as the GitHub release text.
- [ ] Obtain the explicit user readiness decision for the first stable release.
  Keep module readiness separate from WsprryPi product acceptance.
- [ ] **Merge checkpoint:** obtain explicit authorization and merge the reviewed
  `devel` changes into `main`. Require passing applicable checks on the exact
  resulting `main` commit and record its commit and tree identities. Do not
  begin release artifact preparation until this checkpoint is complete. Build,
  validate, tag, and publish from that same clean source commit; a subsequent
  source change requires affected checks and artifact validation again.

## Artifact preparation and validation

- [ ] Use an identified Linux Debian packaging environment and a new output
  directory outside every source checkout. Record source, toolchain,
  dependencies, architecture, and representative kernel/header identities.
- [ ] Build the intended artifact profile using the
  [preparation procedure](release-candidate.md). For publication-shaped inputs,
  pass `--release` to both the builder and independent validator. Neither tool
  publishes a release or proves publication.
- [ ] Verify the complete seven-artifact set: source archive, Debian package,
  installation manifest, compatibility manifest, release metadata, candidate
  validation metadata, and `SHA256SUMS`. Check public filenames against the
  version policy and inspect package control, payload, modes, and lifecycle inputs.
- [ ] Require successful independent reconstruction and byte-for-byte
  reproducibility checks. Verify checksums, exact source attribution, both UAPI
  identities, overlays, compatibility, and packaged tool identities. Resolve
  validation failures before proceeding. Retain both route drive capability
  records from the independent validator for the exact consumer candidate review.
- [ ] Confirm that prepared metadata retains `published: false` and does not
  invent compatibility entries or qualification. Preparation status and observed
  publication are separate facts.
- [ ] Retain the validated bytes and their digests for publication. Review
  release notes for capabilities, prerequisites, limitations, update/recovery
  guidance, and artifact identity. A change to source or artifacts requires
  affected preparation and validation again.
  Retain the minimum supporting source, environment, validation, approval, and
  applicability records in persistent storage outside every checkout, separate
  from public assets, through dependent verification and consumer handoff.

## Publication

- [ ] Obtain explicit publication authorization for the reviewed source, intended
  tag, release classification, notes, and exact validated artifacts. Resolve an
  existing tag or asset conflict explicitly; do not silently move or replace it.
  Verify the pre-publication consumer candidate review and retained supporting
  evidence before requesting approval.
- [ ] Verify that the intended tag identifies the reviewed source commit. Use
  an ordinary editable GitHub release with the appropriate stable/prerelease
  classification. Do not enable release immutability, tag/asset locks, mandatory
  attestations, or equivalent permanent publication restrictions.
- [ ] Upload the exact validated artifact set, including checksums and provenance
  metadata, verify the completed release, then publish under the explicit
  publication authorization obtained above. Do not rebuild, rewrite metadata,
  or substitute bytes during upload.
- [ ] Download the published assets and compare every asset with the retained
  validated bytes and digests. Verify repository, tag, source commit, asset names,
  release classification, and consumer-visible URLs. Local `published: false`
  metadata remains unchanged; record observed publication separately.
- [ ] Confirm the published assets pass the independent validator with the
  matching profile and source commit. Resolve publication or download failures
  before declaring the module release available to consumers.

### Raspberry Pi OS provider qualification

Select physical cases from this matrix based on affected platforms and risks. Keep automated package coverage and the mandatory architecture checks above. For full platform qualification, exercise the same binary package in Bookworm and Trixie with armhf and arm64 userspace. Record the source lists, initial package inventory, stock DKMS version, kernel release and architecture, matching headers, compiler target, and package SHA-256. Install with APT recommendations disabled. On Bookworm armhf, Pi 5 and CM5 configure with RP1 automatically inactive. Exercise both board identities without an opt-out file. Verify that a failed or unreadable target policy disables DKMS autoinstall and excludes the provider from kernel builds. On armhf, verify that DKMS avoids the native strip tool for both AArch64 modules even when the kernel reports aarch64. Record older-board, explicitly disabled, offline-image, and eligible Pi 5/CM5 results separately. Run the [target lifecycle fixture](../../tests/package_target_linux.sh) inside a disposable guest with a read-only synthetic device tree. Inspect both modules after stock kernel and header updates. Capture failed transactions and recovery in addition to final state.

An explicitly offline image uses `SYSTEMD_OFFLINE=1` during configuration. On boot the provider detection service rechecks the target. An empty or single-`1` root-owned `/etc/rp1-gpclk-dkms/disable-dkms` file leaves the provider inactive. Complete existing provider retirement through its owning workflow before applying opt-out to a registered or active installation. For each eligible release under `/lib/modules`, use `apt-cache policy linux-headers-<release>:arm64` to identify the matching Raspberry Pi header package and verify its dependencies on the target userspace. Install the matching headers before configuring the provider. Include both `rpt-rpi-v8` and `rpt-rpi-2712` when both flavors are installed. The package requires an AArch64 compiler even when the userspace is armhf. Kernel and userspace dependency resolution must both pass before recording a supported configuration.
