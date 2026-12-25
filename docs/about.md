<!-- SPDX-License-Identifier: MIT -->

# How RP1 support works

The route module owns the temporary device-tree overlay. The clock module
validates the selected hardware and supplies an exclusive output lease.
Both stay resident between route changes. Selecting a route creates the clock
endpoint and leaves output idle. Clients own scheduling, settings and shutdown.

The package supplies no station service, automatic route selection or fallback.
A successful build alone gives no assurance of boot, timing or RF performance.
