<!-- SPDX-License-Identifier: MIT -->

# Install the standalone driver

**Stop if WsprryPi manages your RP1 driver or ownership is uncertain.** Do not upgrade either package, remove admission hooks, or run the installer. Keep the existing client, driver, receipts, and recovery tools together. A managed retirement procedure exists, but it has not been qualified for existing production stations. Contact the maintainer before attempting migration.

The [managed exit procedure](maintenance.md) is restricted to separately authorized disposable copies. An application built
for the old provider cannot manage this driver.

Use a supported Pi 5 or CM5, stock 64-bit Raspberry Pi kernel, matching
headers for every installed eligible kernel, AArch64 compiler and DKMS.
Bookworm armhf remains inactive. Trixie armhf requires a 64-bit kernel
with compat support. Keep administrator signing keys and trust policy intact.
Keep output disconnected during initial verification.

Use an authenticated package from a trusted signed APT source. Check
`apt-cache policy rp1-gpclk-dkms` for the intended source and candidate.
Verify [installation state](maintenance.md) and simulate the exact transaction.
Stop on unexpected changes. Only on a clean host with no predecessor or
residue, run `sudo apt install rp1-gpclk-dkms` for that verified candidate.
For an existing driver follow [maintenance](maintenance.md) first.
Configuration needs no GitHub download or station enrollment.
Check both modules with `dkms status`.

Reboot in a maintenance window. The boot unit requests the pair without a
route. Check [status](status.md) and the [boot log](command-line.md).
Do not add a firmware overlay. If either module or the unit failed, leave
output disabled. Physical reboot activation remains unverified.
