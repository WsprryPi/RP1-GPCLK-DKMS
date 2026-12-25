<!-- SPDX-License-Identifier: MIT -->

# Resident route and clock modules

The packaged clock module registers start and stop functions with the route
module. Their shared read-only pair identity covers the source, headers, Kbuild
and embedded overlay content. Registration rejects mixed identities. Module
dependency protects the route module. APPLY pins the clock module before
overlay creation. No OF autoload alias or per-route module replacement is used.

The route lock serializes the session, generation, active overlay, file count
and registration. Open uses trylock to avoid waiting against misc deregistration.
An open clock descriptor prevents removal. Once the last file closes, REMOVE
quiesces the platform driver and unregisters only owned resources before
removing the overlay. Cleanup failure retains the overlay and latches a fault.
Overlay errors preserve the actual handle and errno. An ioctl return of zero
means response delivery. Always check flags, last_error and resulting route.

The controller requires one RP1 provider topology and refuses pre-existing
endpoint and pinctrl nodes. Embedded overlays omit exported symbols to avoid
leaving base-tree properties behind. External privileged overlay manipulation
is excluded during use. Verify both routes separately on target.
