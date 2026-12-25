<!-- SPDX-License-Identifier: MIT -->

# Troubleshooting

Collect [the package and boot inventory](command-line.md).
A missing route device can mean a failed build, an unsupported board,
a signing refusal or a pending reboot. A missing clock device is expected
while neutral. Check the boot journal and kernel log before changing anything.

If a client holds the clock device, stop it cleanly. If the device tree
already contains a route, identify its owner. Avoid forcing removal or
adding another overlay. Preserve failure details for [support](support.md).
