# SPDX-License-Identifier: MIT
"""Fixed runtime deployment destinations; kernel identity is binding-specific."""
from pathlib import Path
import hashlib
import os
import stat
import subprocess

SCRIPT_COMPANION = '/usr/local/lib/wsprrypi/route_application.py'
PACKAGE_COMPANION = '/usr/lib/wsprrypi/route_application.py'


def installed_companion(*, witness=False):
    """Resolve a single owner. Never substitute a second path on failure."""
    paths = [Path(p) for p in (SCRIPT_COMPANION, PACKAGE_COMPANION) if os.path.lexists(p)]
    if len(paths) != 1:
        raise ValueError('missing or ambiguous application companion')
    path = paths[0]
    packaged = str(path) == PACKAGE_COMPANION
    if witness:
        path = path.with_name('runtime_reconcile.py')
        alternate = Path(SCRIPT_COMPANION if packaged else PACKAGE_COMPANION)
        if os.path.lexists(alternate.with_name(path.name)):
            raise ValueError('ambiguous application witness')
    for directory in reversed(path.parents):
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid or info.st_mode & 0o022:
            raise ValueError('untrusted application companion directory')
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid or
            stat.S_IMODE(info.st_mode) != 0o755 or info.st_size > 4*1024*1024):
        raise ValueError('untrusted application companion')
    if packaged:
        def query(*args):
            return subprocess.check_output(['/usr/bin/dpkg-query', *args], text=True, timeout=10).strip()
        package = 'wsprrypi-core'
        if (query('-S', str(path)) != package + ': ' + str(path) or
                query('-W', '-f=${db:Status-Status}', package) != 'installed'):
            raise ValueError('unexpected application companion owner')
        sums = query('--control-show', package, 'md5sums')
        expected = [line.split()[0] for line in sums.splitlines()
                    if line.split(maxsplit=1)[-1] == str(path)[1:]]
        if expected != [hashlib.md5(path.read_bytes()).hexdigest()]:
            raise ValueError('modified application companion')
    return path


LIB = '/usr/lib/rp1-gpclk-dkms/'
MODULES = ('rp1_route_controller', 'rp1_gpclk_dkms')
INVENTORY = {LIB+name: 'scripts/'+name for name in (
    'runtime_controller_admin.py', 'runtime_manager.py', 'runtime_route_client.py',
    'runtime_layout.py', 'runtime_deployment.py', 'runtime_output.py',
    'runtime_application.py', 'runtime_activation.py', 'runtime_provider.py',
    'runtime_binding.py', 'version_identity.py')}
INVENTORY[LIB+'version.h'] = 'include/rp1_gpclk/version.h'
INVENTORY[LIB+'package_preflight.py'] = 'scripts/package_preflight.py'
BOOTSTRAP = {destination.removeprefix(LIB): source
             for destination, source in INVENTORY.items() if destination.startswith(LIB)}
INVENTORY['/usr/lib/systemd/system/rp1-gpclk-route-manager.socket'] = 'systemd/rp1-gpclk-route-manager.socket'
INVENTORY['/usr/lib/systemd/system/rp1-gpclk-route-manager@.service'] = 'systemd/rp1-gpclk-route-manager@.service'
INVENTORY['/etc/systemd/system/rp1-gpclk-route-manager@.service.d/95-runtime-controller.conf'] = 'systemd/95-runtime-controller.conf'
INVENTORY[LIB+'schema/rp1-gpclk-runtime-readiness-v1.schema.json'] = 'schema/rp1-gpclk-runtime-readiness-v1.schema.json'

for name in ('rp1_gpclk.h', 'rp1_route_admin.h'):
    INVENTORY[LIB+'runtime-uapi/'+name] = 'include/uapi/linux/'+name
for route in ('gpio4', 'gpio20'):
    INVENTORY[LIB+'runtime-overlays/'+route+'.dtbo'] = 'build/runtime-controller/'+route+'.dtbo'
