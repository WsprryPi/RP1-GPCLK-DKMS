<!-- SPDX-License-Identifier: MIT -->

# Output admission and shutdown

Clients check the running [route](route-manager.md), paired interface, exact
device and [clock UAPI](uapi.md) before new output. Verify route, capabilities,
limits, structural readiness, immutable inhibit and stable quiescent state.
An open file holds at most one lease. Never infer permission from a package
version, successful administration or metadata. Reject unknown state.

Keep the owning file available for STOP, bounded drain, terminal observation,
release and close even when new work is refused. Closing the owner requests
cancellation. A cleanup fault prevents further use. No service state or
external receipt grants authority.
