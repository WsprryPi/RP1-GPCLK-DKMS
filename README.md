<!-- SPDX-License-Identifier: MIT -->

# RP1 DKMS

RP1-GPCLK-DKMS provides independent clock and route modules for Raspberry Pi 5
and Compute Module 5. DKMS builds both against stock Raspberry Pi headers.
The stock `clk-rp1` driver remains the clock provider.

**Stop if WsprryPi manages your RP1 driver or ownership is uncertain.** Do not upgrade either package, remove admission hooks, or run the installer. Keep the existing client, driver, receipts, and recovery tools together. A managed retirement procedure exists, but it has not been qualified for existing production stations. Contact the maintainer before attempting migration. The [managed exit procedure](docs/maintenance.md) is restricted to separately authorized disposable copies.

[Install the Debian package](docs/installation.md), reboot and inspect
`sudo rp1-route status`. The driver starts without a route. An administrator
can select GPIO4 or GPIO20 for a compatible client. No station software is required.

The standalone package cannot restore a managed application or its settings.
Reboot activation and physical operation require separate target verification.

[Published operator handbook](https://rp1docs.wsprrypi.net/) · [Documentation nexus](https://docs.wsprrypi.net/)

## Capabilities and use

The module supports finite tone/gap sequences, exclusive ownership, passive
status queries, and bounded cancellation. GPIO4 (standard header pin 7) and
GPIO20 (pin 38) are separate administrative routes; only one may be active.
Unknown identity, conflicting ownership, or uncertain cleanup blocks operation.
Use the carrier mapping for custom connectors.

The source package contains both modules, canonical userspace interfaces,
inactive overlays and a root-only route command. Package changes leave loaded
modules and routes alone. A GPIO clock signal requires suitable RF

interfacing, termination, and filtering.

The local operator handbook explains [setup](docs/getting-started.md),
[installation boundaries](docs/installation.md), [route administration](docs/routes.md),
[status](docs/status.md), [maintenance](docs/maintenance.md), and
[safety](docs/safety.md). WsprryPi owns production provider selection,
configuration, scheduling, operator workflow, and application qualification.

## Development

Read [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md), and the
[module contract](engineering/contracts/rp1-gpclk-dkms-module-contract.md).
[Engineering references](engineering/README.md) cover APIs, lifecycle,
packaging, tests, and release preparation. Run offline hardware-free checks with:

```sh
make check
make package-check
```

Use [documentation maintenance](engineering/documentation.md) for local handbook
builds. Target installation, module/overlay administration, GPIO, and RF work
require their own authorization. Releases use ordinary GitHub releases;
release/tag/asset locking and release immutability are not project requirements.

## Ownership and licensing

This repository owns the modules, canonical UAPI, overlays, DKMS packaging,
lifecycle tools, compatibility metadata, and module releases. WSPR-Transmitter
owns its userspace adapter; WsprryPi owns application and product policy.
Independent tools, tests, and documentation use MIT. Original kernel-facing
and device-tree source uses `GPL-2.0-only OR MIT`; canonical UAPI uses
`(GPL-2.0-only WITH Linux-syscall-note) OR MIT`. Reused scaffold assets retain
their notices. See [LICENSE.md](LICENSE.md).
