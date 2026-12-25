<!-- SPDX-License-Identifier: MIT -->

# Check an installed system

Run `dpkg-query -W rp1-gpclk-dkms` and `dkms status -m rp1-gpclk-dkms`.
For the standalone package use `sudo rp1-route status`. Compare the result
with [status](status.md) before choosing a [route](routes.md).

## Make the transmitter idle

Disable scheduling and automatic startup in the client. Cancel active work,
wait for a terminal result and confirm clock, DMA and pins are safe through
the client’s passive snapshot. Release the lease and close the clock device.
Stop all clients before changing routes. A closed application window alone
cannot confirm shutdown. If state is unknown, follow [safety](safety.md).
