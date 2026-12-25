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

The following procedure applies to an authenticated 2.0.6-1 managed release
owned by `WsprryPi/WsprryPi`. Verify the actual installed version, scripts
and matching tagged source before proceeding. For other versions use that
release's procedure. Keep the old software available until removal completes.

Before changing the station, simulate `apt-get -s remove rp1-gpclk-dkms`.
The release facade runs `apt-get remove -y rp1-gpclk-dkms`. If the simulation
would remove other packages, stop before preparing runtime removal. A client
that requires `rp1-gpclk-dkms (<< 3~)` also blocks installation of 3.0.0.
Obtain a supported exit from the client owner that preserves the old tools
and recovery path. Recheck the transaction before final removal.

1. Disable transmission and automatic restarts, cancel work, confirm idle
   output and stop the old client. Keep its maintenance tools installed.
   Prevent APT and station startup reconciliation from racing retirement.
2. Use the old `/usr/lib/rp1-gpclk-dkms/runtime_route_client.py query`.
   For a selected route run that tool as root with `remove gpio4 --execute`
   or `remove gpio20 --execute` matching the observation. Confirm a neutral
   route, no clock endpoint, no owner and safe output. Recheck the client
   remains stopped. Never guess the route or delete its journal.
3. Verify the exact retained facade entrypoint and hashes from
   `/var/lib/rp1-gpclk-dkms/facade/active.json` against the owning release.
   Set `OLD` to the verified absolute path to its `provider_lifecycle.py`.
   As root, run each command separately. Check exit zero, the v1 lifecycle
   response, `status: ok`, ownership and current receipt at every step.

```sh
python3 -E -s -B "$OLD" --client WsprryPi/WsprryPi status
python3 -E -s -B "$OLD" --client WsprryPi/WsprryPi removal-plan
python3 -E -s -B "$OLD" --client WsprryPi/WsprryPi prepare-runtime-removal --plan-sha256 "$FIRST"
python3 -E -s -B "$OLD" --client WsprryPi/WsprryPi removal-plan
python3 -E -s -B "$OLD" --client WsprryPi/WsprryPi remove --remove true --plan-sha256 "$SECOND"
```

Set `FIRST` and `SECOND` separately to each reviewed plan's `planSha256`
immediately before its effect. Preparation must finish while the old client
tools still exist. If recovery requires reboot, keep transmission disabled,
use the old supported recovery and obtain fresh plans after reinspection.

The old owner journals and retires its receipt before running the installed
removal preflight and APT removal. Check that the guard succeeded and that
`postconditions.providerAbsent` is true and `transmissionAuthorized` false.
Verify package, runtime, routes and both modules are absent. Resolve remaining
client startup hooks with their owner before installing the standalone package.
On refusal preserve all evidence and resume through the old owner. Never force
dpkg, edit maintainer scripts or manually remove receipts.

The installed 2.0.6-1 prerm calls
`python3 -I /usr/libexec/rp1-gpclk-dkms/package_preflight.py remove --print-target`
before an upgrade to a different version. Only an exact Debian version repeat
skips this check. A direct managed upgrade is therefore unsafe. For an already
passive predecessor verify that this command succeeds before replacement.

## Ordinary upgrades and removal

Use the authenticated Debian package path. Retain the previous package.
Check DKMS and [status](status.md) after configuration. Correct a failed
build or missing header before reboot. Retry only the attributable package.
Do not start new output on an unverified interface. Stop and close clients
before reboot. Recheck both modules, the boot unit and neutral state afterwards.

For removal, stop clients, remove the route and verify neutral state. As an
administrator unload the idle clock module first, then the route module,
before `sudo apt remove rp1-gpclk-dkms`. Stop on any conflict or cleanup fault.
Never unload during an ordinary upgrade.
