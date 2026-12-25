<!-- SPDX-License-Identifier: MIT -->

# Common questions

## Is WsprryPi required?

No. The driver exposes Linux device interfaces to compatible privileged clients.
Older clients that require a managed provider need a client update.

## Does upgrading stop an active route?

Ordinary standalone upgrades change files on disk. The running modules stay
in memory. Schedule a safe shutdown and reboot to activate the new build.

## Does a route survive reboot?

No. The client or administrator selects one route after boot checks.
