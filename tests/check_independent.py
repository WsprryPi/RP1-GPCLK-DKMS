#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the installed interfaces with a fake sysfs and ioctl boundary."""
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import package_preflight as guard
import rp1_route as route
from version_identity import VERSION


class Tests(unittest.TestCase):
    kernel = '6.18.50+rpt-rpi-2712'
    pair = 'v1-' + 'a'*64

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        for target, key, value in ((guard, 'OWNER_UID', os.getuid()),
                                   (route, 'verify_device', lambda fd: None),
                                   (guard.subprocess, 'run', self.forbidden),
                                   (guard.subprocess, 'check_output', self.forbidden),
                                   (route.fcntl, 'ioctl', self.ioctl)):
            mock = patch.object(target, key, value)
            mock.start()
            self.addCleanup(mock.stop)
        self.put(f'lib/modules/{self.kernel}/build/.config', b'CONFIG_COMPAT=y')
        self.active = 0
        self.gen = 0
        self.put('dev/rp1-route-admin', b'')
        self.put('sys/module/rp1_gpclk_dkms/parameters/output_inhibit', b'Y')
        for i, name in enumerate(guard.MODULES):
            self.put(f'sys/module/{name}/parameters/pair_id', self.pair.encode())
            self.put(f'sys/module/{name}/initstate', b'live')
            note = bytes.fromhex('040000001400000003000000474e5500') + bytes([i+1])*20
            self.put(f'sys/module/{name}/notes/.note.gnu.build-id', note)
            self.put(f'lib/modules/{self.kernel}/updates/dkms/{name}.ko',
                     b'\x7fELF\x02\x01\0version='+VERSION.encode()+b'\0'+note)

    def put(self, name, data):
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def forbidden(self, *args, **kwargs):
        self.fail('unexpected subprocess')

    def ioctl(self, fd, cmd, buf):
        self.assertEqual(cmd, 0xc040b801)
        zero, op, pin, unused, session, gen, *rest = route.ADMIN.unpack(buf)
        self.assertFalse(any([zero, unused, *rest]))
        self.assertEqual((session, gen), (7, self.gen) if op else (0, 0))
        if op:
            self.assertIn((op, pin), ((1, 1), (1, 2), (2, 0)))
            self.active = pin
            self.gen += 1
        buf[:] = route.ADMIN.pack(0, 0, 0, 0, 7, self.gen, 9 if self.active else 0,
                                  0, self.active, 6 if self.active else 0, 0, 0)

    def test_station_independence(self):
        for station in (False, True):
            if station:
                self.put('var/lib/wsprrypi-apt/enrollment.json', b'wrong')
                self.put('var/lib/wsprrypi/application-state/db', b'private')
            original = Path.open
            def checked(path, mode='r', *args, **kwargs):
                self.assertNotIn('wsprrypi', str(path))
                self.assertIn(mode, ('r', 'rb'))
                return original(path, mode, *args, **kwargs)
            with patch.object(Path, 'open', checked):
                for pin in ('gpio4', 'gpio20'):
                    self.assertEqual(route.run(pin, self.root)['outputInhibited'], 'Y')
                    with self.assertRaises(ValueError):
                        route.run(pin, self.root)
                    self.assertEqual(route.run('remove', self.root)['route'], 0)
                with self.assertRaises(KeyError):
                    route.run('gpio5', self.root)

    def test_incompatible_or_interrupted_allows_shutdown(self):
        for name in guard.MODULES:
            self.put(f'sys/module/{name}/parameters/pair_id', b'v2-'+b'b'*64)
            with self.assertRaises(ValueError):
                route.run('gpio20', self.root)
        self.assertEqual(self.gen, 0)
        self.active = 1  # An existing route must still be removable.
        route.run('remove', self.root)
        self.assertFalse(self.active)

    def test_merged_usr_keeps_module_symlink_refusal(self):
        (self.root/'usr').mkdir()
        (self.root/'lib').rename(self.root/'usr/lib')
        (self.root/'lib').symlink_to('usr/lib')
        self.assertFalse(guard.reboot_required(self.root, self.kernel))
        module = self.root/f'usr/lib/modules/{self.kernel}/updates/dkms/rp1_gpclk_dkms.ko'
        module.rename(module.parent/'foreign')
        module.symlink_to('foreign')
        with self.assertRaises(ValueError):
            guard.reboot_required(self.root, self.kernel)

    def test_notes_reinstall_multiple_upgrades_and_missing_build(self):
        self.assertFalse(guard.reboot_required(self.root, self.kernel))
        for name in guard.MODULES:
            path = self.root/f'lib/modules/{self.kernel}/updates/dkms/{name}.ko'
            data = path.read_bytes()
            for suffix in (b'A', b'B'):
                path.write_bytes(data[:-1]+suffix)
                self.assertTrue(guard.reboot_required(self.root, self.kernel))
                self.assertEqual(guard.running_pair(self.root), self.pair)
            path.unlink()
            self.assertTrue(guard.reboot_required(self.root, self.kernel))
            path.write_bytes(data)
            self.assertFalse(guard.reboot_required(self.root, self.kernel))

    def test_upgrade_preserves_foreign_incoming_source(self):
        old = self.root/'usr/src'/f'{guard.PACKAGE}-2.0.6'
        old.mkdir(parents=True)
        foreign = self.put(f'usr/src/{guard.PACKAGE}-{VERSION}/Kbuild', b'foreign')
        with self.assertRaisesRegex(ValueError, 'foreign or development source'):
            guard.registration_ownership(self.root, {old})
        self.assertEqual(foreign.read_bytes(), b'foreign')

    def test_upgrade_preserves_active_route_and_rejects_stale_boot(self):
        with patch.object(guard, 'payload_ownership', return_value={self.root/guard.RECEIPT}), \
                patch.object(guard, 'module_ownership'), patch.object(Path, 'is_char_device', return_value=True):
            for pin in ('gpio4', 'gpio20'):
                node = self.put(f'sys/firmware/devicetree/base/rp1-gpclk-dkms-{pin}/compatible',
                                b'wsprrypi,rp1-gpclk-dkms-v1\0')
                number = 1 if pin == 'gpio4' else 2
                self.put('sys/module/rp1_route_controller/parameters/active_route', str(number).encode())
                prop = node.parent/'wsprrypi,route'
                prop.write_bytes((3-number).to_bytes(4, 'big'))
                with self.assertRaises(ValueError):
                    guard.check(self.root, 'upgrade')
                prop.write_bytes(number.to_bytes(4, 'big'))
                self.put('dev/rp1-gpclk', b'')
                for operation in ('upgrade', 'unpack', 'configure', 'configure', 'upgrade'):
                    guard.check(self.root, operation)
                with self.assertRaises(ValueError):
                    guard.check(self.root, 'remove')
                config = self.put('boot/config.txt', b'dtoverlay=rp1-gpclk-gpio4')
                with self.assertRaises(ValueError):
                    guard.check(self.root, 'upgrade')
                config.unlink()
                node.unlink()

    def test_unsafe_interlock_and_reserved_response(self):
        inhibit = 'sys/module/rp1_gpclk_dkms/parameters/output_inhibit'
        self.put(inhibit, b'?')
        with self.assertRaises(ValueError):
            route.run('gpio4', self.root)
        self.assertEqual(self.gen, 0)
        self.put(inhibit, b'Y')
        def bad_request(fd, command, buf):
            self.ioctl(fd, command, buf)
            buf[0] = 1
        with patch.object(route.fcntl, 'ioctl', bad_request), self.assertRaises(ValueError):
            route.run('gpio20', self.root)
        self.assertEqual(self.gen, 0)

    def test_payload_excludes_station_and_replacement(self):
        import package_stage
        sources = package_stage.payload_sources()
        self.assertEqual(sources['usr/sbin/rp1-route'], 'scripts/rp1_route.py')
        for target, source in sources.items():
            if source.startswith('debian/build/'):
                continue
            text = (ROOT/source).read_text()
            for forbidden in ('wsprrypi.service', '/var/lib/wsprrypi', 'systemctl', 'sqlite3',
                              'urllib.request', 'runtime_provider.py', 'rmmod ', 'insmod '):
                self.assertNotIn(forbidden, text, target)
        unit = (ROOT/'systemd/rp1-gpclk-boot.service').read_text()
        self.assertIn('RefuseManualStart=yes', unit)
        self.assertIn('ConditionPathExists=!/sys/module/rp1_gpclk_dkms', unit)
        self.assertIn('ConditionPathExists=!/sys/module/rp1_route_controller', unit)
        self.assertNotIn('ExecStop', unit)

    def test_absence_and_managed_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            guard.check(root, 'unpack')
            receipt = root/'var/lib/rp1-gpclk-dkms/provider-installation.json'
            receipt.parent.mkdir(parents=True)
            receipt.write_text('managed')
            with self.assertRaises(ValueError):
                guard.check(root, 'unpack')
            self.assertEqual(receipt.read_text(), 'managed')


if __name__ == '__main__':
    __import__("nonempty_unittest").main()
