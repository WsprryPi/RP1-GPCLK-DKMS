#!/usr/bin/python3 -I
# SPDX-License-Identifier: MIT
"""Root-only route control. Never start services or load modules."""
import argparse
import fcntl
import json
import os
import struct
from pathlib import Path
import sys

sys.dont_write_bytecode = True
if __name__ == '__main__':
    sys.path.insert(0, '/usr/libexec/rp1-gpclk-dkms')
import package_preflight as guard

ADMIN = struct.Struct('=4I2QiiII2Q')


def request(fd, op=0, route=0, session=0, generation=0):
    buf = bytearray(ADMIN.pack(0, op, route, 0, session, generation, *([0]*6)))
    fcntl.ioctl(fd, 0xc040b801, buf)
    zero, operation, selected, reserved, sid, gen, ident, error, active, flags, a, b = ADMIN.unpack(buf)
    if (zero or operation or selected or reserved or a or b or not sid or
            active not in (0, 1, 2) or flags & ~7 or
            (op and (sid != session or gen != generation + 1))):
        raise ValueError('invalid controller response')
    return dict(session=sid, generation=gen, overlay=ident, error=error,
                route=active, flags=flags)


def control(fd, action):
    state = request(fd)
    if action != 'status':
        remove = action == 'remove'
        route = {'gpio4': 1, 'gpio20': 2, 'remove': 0}[action]
        if not remove and any(state[k] for k in ('overlay', 'error', 'route', 'flags')):
            raise ValueError('controller is not neutral')
        state = request(fd, 2 if remove else 1, route, state['session'], state['generation'])
        if state['route'] != route:
            raise ValueError('route effect failed, inspect status')
    return state


def run(action, root=Path('/')):
    pair = None
    if action != 'remove':
        pair = guard.running_pair(root)
        if not pair or not pair.startswith('v1-'):
            raise ValueError('incompatible or missing running interface, reboot required')
        inhibited = (root/'sys/module/rp1_gpclk_dkms/parameters/output_inhibit').read_text().strip()
        if inhibited not in ('Y', 'N'):
            raise ValueError('unknown output interlock')
        pending = guard.reboot_required(root, os.uname().release)
    admin = guard.verify_device(root, 'rp1-route-admin')
    if action in ('gpio4', 'gpio20'):
        if guard.active_route(root):
            raise ValueError('active route is not neutral')
        guard.verify_route(root, 0, admin)
    fd = os.open(root/'dev/rp1-route-admin', os.O_RDWR | os.O_NOFOLLOW)
    try:
        if guard.verify_device(root, 'rp1-route-admin', fd) != admin:
            raise ValueError('administration device changed')
        state = control(fd, action)
        if (state['error'] or state['flags'] != (6 if state['route'] else 0)
                or (state['overlay'] <= 0 if state['route'] else state['overlay'] != 0)):
            raise ValueError(f'unsafe route state: {state}')
        if action != 'remove':
            guard.verify_route(root, state['route'], admin)
            if guard.active_route(root) != state['route'] or request(fd) != state:
                raise ValueError('controller route changed')
            if guard.running_pair(root) != pair:
                raise ValueError('running pair changed')
            state['pair'] = pair
            state['rebootRequired'] = pending
            state['outputInhibited'] = inhibited
        return state
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('status', 'gpio4', 'gpio20', 'remove'))
    args = parser.parse_args()
    print(json.dumps(run(args.action)))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
