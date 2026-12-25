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

Status and selection require agreement with active_route, the unique enabled
DT endpoint name, route and pin, and clock device presence. Neutral requires
no route node, reserved pinctrl child or clock device. Each selected route
requires exactly its five named pinctrl states with matching pins under
the unique enabled RP1 GPIO provider on the endpoint’s bus. Its compatible
list must contain `raspberrypi,rp1-gpio`. Each entry, including the last,
must be nonempty and NUL-terminated. The kernel
validates the referenced resources. APPLY checks neutral state before mutation.
Status and selection reread the controller after inspection to reject session
or generation changes. The snapshot cannot reserve future state.
Package inspection checks devices without opening them.
Both endpoints require root:root 0600 and the named misc sysfs major/minor
(major 10), with distinct device numbers. Administration also checks the
opened descriptor against the observed device number. REMOVE still
requires trusted administration but skips compatibility, disk and live route
checks so failures cannot block shutdown. Verify the resulting neutral state
separately. Build-note equality covers only the running kernel's module files.
See [activation](runtime-update.md) and [output checks](runtime-output.md).
