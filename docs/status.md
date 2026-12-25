<!-- SPDX-License-Identifier: MIT -->

# Read driver status

`sudo rp1-route status` reports the running pair and route as JSON.
Route 0 is neutral, 1 is GPIO4 and 2 is GPIO20. A healthy neutral pair has
flags 0 and overlay 0. A selected route has flags 6 and a positive overlay ID.
Session and generation identify the running route transaction.

`outputInhibited` equal to `Y` blocks submission. `N` alone never authorizes
transmission. Check the client’s current lease, capabilities and passive
safety observations. Route status cannot prove output is off.

`rebootRequired` means a staged module differs or is missing. A false value
only compares module build notes. Verify the running kernel, boot unit and
effective device tree separately. A nonzero exit means stop and investigate.
