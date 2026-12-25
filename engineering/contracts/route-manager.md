<!-- SPDX-License-Identifier: MIT -->

# Route control

Use `/usr/sbin/rp1-route status|gpio4|gpio20|remove` as root.
The command opens the mode 0600 misc device `/dev/rp1-route-admin` and
uses the fixed 64-byte `RP1_ROUTE_ADMIN` ioctl. It reads STATUS before each
effect and submits the observed session and generation. Zero exit returns
JSON with session, generation, overlay, error, route and flags. Status and
selection also report the running pair, reboot comparison and output interlock.
A nonzero exit may follow a completed effect. Query again and never retry blind.

Only a neutral controller accepts APPLY. Route 1 means GPIO4 and 2 means GPIO20.
Close all clock descriptors before REMOVE. The kernel rejects concurrent
administration, stale requests and unknown routes. No socket or persistent
preference is involved. See [controller lifetime](runtime-controller.md).
