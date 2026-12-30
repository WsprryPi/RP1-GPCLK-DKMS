<!-- SPDX-License-Identifier: MIT -->

# Maintenance and recovery

## Identify the installation

Inspect `dpkg-query -W -f='${Status} ${Version}\n' rp1-gpclk-dkms`, the
installed package inventory, DKMS state, loaded modules, route and provider
receipts. If all are absent, skip retirement. For a verified standalone
installation use ordinary upgrades. If ownership is ambiguous, a transaction
is pending or files have changed, stop and use the original owner's recovery
procedure. Preserve configuration, signing material and recovery inputs.

## Managed exit

**Qualification procedure only.** Use a disposable copy of the station only with separate authorization. Preserve the original installation. Migration of existing production stations has not been qualified. Contact the maintainer before attempting migration.

Do not upgrade either package, remove admission hooks, or run the installer. Keep the existing client, driver, receipts, and recovery tools together.

The following procedure applies to an authenticated 2.0.6-1 managed release
owned by `WsprryPi/WsprryPi`. Verify the actual installed version, scripts
and matching tagged source before proceeding. For other versions use that
release's procedure. Keep the old software available until removal completes.

Simulate `apt-get -s remove rp1-gpclk-dkms` before touching the runtime.
The old facade runs `apt-get remove -y rp1-gpclk-dkms`. **Stop provider
removal if any other package would change.** A core dependency below
`3~` also prevents installing 3.0.0. Never force dependencies or start
standalone runtime preparation on a dependent station.

On the authorized copy, verify installed
enrollment support for `remove-station --prepare-rp1`, the authenticated
facade, matching requirements and client before proceeding. Source support
alone proves nothing about installed tools. If unavailable, stop.

1. Disable transmission, confirm idle output, finish recovery and exclude
   competing administration. Retain authenticated copies of
   `rp1_gpclk_dkms_install.py` and `rp1-provider-requirements.json` together
   in a private directory. Preserve station data and service records.
2. Review the station-only removal plan. Use the owning enrollment tool's
   `remove-station --prepare-rp1`. It saves service choices and stops the
   daemon before retiring the runtime with the companion still installed.
   Standalone preparation can restart the daemon. Require route release,
   no lease, safe output, no restart and completed station removal.
3. Recheck the simulation immediately. Only with provider-only removal,
   use the retained client as root with `remove --remove true`. Require
   `providerAbsent=true`, `transmissionAuthorized=false` and verified
   absence of the package, runtime, routes, modules and handoff records.
   Recheck for startup attempts and new failed units before clean installation.

On refusal preserve records and use the same owner's recovery at the failed
operation. Reboot only if required and authorized, then verify state again.
Never edit scripts, delete receipts or bypass checks.

The installed 2.0.6-1 prerm calls
`python3 -I /usr/libexec/rp1-gpclk-dkms/package_preflight.py remove --print-target`
before an upgrade to a different version. Only an exact Debian version repeat
skips this check. A direct managed upgrade is therefore unsafe. For a verified passive
2.0.6-1 predecessor require this check and external incoming admission.

## Ordinary upgrades and removal

Retain the previous archive. Exclude concurrent package, DKMS and route
changes. Verify the installed scripts and payload against that archive.
An exact authenticated repeat of the standalone package can use APT
reinstall of those bytes. Its outgoing script exits without mutation.

For a different standalone version, first authenticate the exact incoming
Debian archive against signed repository metadata. Store it as a root-owned
regular file in a private root directory. Verify prerequisites and simulate
installation of that file. The old removal script runs before the new
package can check it. Run the incoming guard from the archive first.
In a root shell set `deb` to its absolute path. Run each line separately,
stopping on any error.

```sh
work=$(mktemp -d)
dpkg-deb -x "$deb" "$work"
python3 -I "$work/usr/libexec/rp1-gpclk-dkms/package_preflight.py" unpack --package "$deb"
```

Require exit zero, `permitted` and the expected upgrade. Recheck the digest
and unchanged transaction before `apt install "$deb"` in that shell.
Discard only the temporary extraction afterwards. No source checkout is
needed. For an interrupted but attributable unpacked successor, repair
the proven prerequisite and retry `sudo dpkg --configure rp1-gpclk-dkms`.
Restore missing attributable payload only from the exact verified package.
Stop on changed files, uncertain ownership or a different build under the
same version.

Check DKMS and [status](status.md) after configuration. Correct a failed
build or missing header before reboot. Retry only the attributable package.
Do not start new output on an unverified interface. Stop and close clients
before reboot. Recheck both modules, the boot unit and neutral state afterwards.

For removal, stop clients, remove the route and verify neutral state. As an
administrator unload the idle clock module first, then the route module,
before `sudo apt remove rp1-gpclk-dkms`. Stop on any conflict or cleanup fault.
Never unload during an ordinary upgrade.
