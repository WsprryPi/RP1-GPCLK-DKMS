<!-- SPDX-License-Identifier: MIT -->

# Read driver status

`sudo rp1-route status` reports the running pair and route as JSON.
Route 0 is neutral, 1 is GPIO4 and 2 is GPIO20. A healthy neutral pair has
flags 0 and overlay 0. A selected route has flags 6 and a positive overlay ID.
Session and generation identify the running route transaction.
A change between controller readbacks causes a nonzero exit.
Status and selection cross-check controller readback against the active
route parameter, live device tree and root-only device identities. A selected
route requires one enabled node with the expected name, route and pin plus
the clock device and all five pin settings for that GPIO. Neutral requires
no endpoint, clock device or leftover route pin settings. These observations do not
reserve a route. Verify the clock interface on the actual client descriptor.

`outputInhibited` equal to `Y` blocks submission. `N` alone never authorizes
transmission. Check the client’s current lease, capabilities and passive
safety observations. Route status cannot prove output is off.

`rebootRequired` is true when the tool cannot match both staged modules
to the running kernel and loaded build notes. A false value
only compares module build notes. Verify the running kernel, boot unit and
effective device tree separately. A nonzero exit means stop and investigate.
