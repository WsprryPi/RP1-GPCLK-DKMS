<!-- SPDX-License-Identifier: MIT -->

# Common questions

## Is WsprryPi required?

No. The driver exposes Linux device interfaces to compatible privileged clients.
Older clients that require a managed provider cannot manage the standalone driver.

**Stop if WsprryPi manages your RP1 driver or ownership is uncertain.** Do not upgrade either package, remove admission hooks, or run the installer. Keep the existing client, driver, receipts, and recovery tools together. A managed retirement procedure exists, but it has not been qualified for existing production stations. Contact the maintainer before attempting migration.

## Does upgrading stop an active route?

Ordinary standalone upgrades change files on disk. The running modules stay
in memory. Schedule a safe shutdown and reboot to activate the new build.

## Does a route survive reboot?

No. The client or administrator selects one route after boot checks.
