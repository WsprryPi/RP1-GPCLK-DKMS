<!-- SPDX-License-Identifier: MIT -->

# Select or remove a route

[Make the transmitter idle](getting-started.md#make-the-transmitter-idle).
Confirm wiring against [the header pin mapping](safety.md). Start from
`sudo rp1-route status` showing a neutral pair. Use exactly one command.

| Command | Connection |
| --- | --- |
| `sudo rp1-route gpio4` | GPIO4, standard header pin 7 |
| `sudo rp1-route gpio20` | GPIO20, standard header pin 38 |

Recheck status and verify the client sees the same route before any output.
To switch, close the clock device, run `sudo rp1-route remove`, confirm
route zero, then select the other route. A busy device blocks removal.
A failed command may have changed the overlay. Inspect status before retrying.
Routes expire at reboot. The driver never saves a client preference.
