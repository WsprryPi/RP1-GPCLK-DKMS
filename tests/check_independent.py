#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the installed interfaces with a fake sysfs and ioctl boundary."""
from pathlib import Path
import os
import re
import shutil
import stat
import sys
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import package_preflight as guard
import rp1_route as route
from version_identity import VERSION


def pin_nodes(pin):
    overlay = (ROOT/f'overlays/rp1-gpclk-{pin}.dts').read_text()
    return re.findall(r': (rp1-gpclk-gpio[^ ]+) [{]', overlay)


class Tests(unittest.TestCase):
    kernel = '6.18.50+rpt-rpi-2712'
    pair = 'v1-' + 'a'*64

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        fstat = os.fstat
        def descriptor(fd):
            info = fstat(fd)
            return self.devices['rp1-route-admin'] if stat.S_ISREG(info.st_mode) else info
        for target, key, value in ((guard, 'OWNER_UID', os.getuid()),
                                   (os, 'fstat', descriptor),
                                   (guard.subprocess, 'run', self.forbidden),
                                   (guard.subprocess, 'check_output', self.forbidden),
                                   (route.fcntl, 'ioctl', self.ioctl)):
            mock = patch.object(target, key, value)
            mock.start()
            self.addCleanup(mock.stop)
        self.put(f'lib/modules/{self.kernel}/build/.config', b'CONFIG_COMPAT=y')
        self.active = 0
        self.gen = 0
        self.devices = {}
        original = Path.lstat
        def lstat(path):
            info = original(path)
            if path.parent == self.root/'dev' and stat.S_ISREG(info.st_mode):
                return self.devices[path.name]
            return info
        mock = patch.object(Path, 'lstat', lstat)
        mock.start()
        self.addCleanup(mock.stop)
        self.device('rp1-route-admin', 99)
        self.live(0)
        self.put('sys/module/rp1_gpclk_dkms/parameters/output_inhibit', b'Y')
        for i, name in enumerate(guard.MODULES):
            self.put(f'sys/module/{name}/parameters/pair_id', self.pair.encode())
            self.put(f'sys/module/{name}/initstate', b'live')
            note = bytes.fromhex('040000001400000003000000474e5500') + bytes([i+1])*20
            self.put(f'sys/module/{name}/notes/.note.gnu.build-id', note)
            self.put(f'lib/modules/{self.kernel}/updates/dkms/{name}.ko',
                     b'\x7fELF\x02\x01\0version='+VERSION.encode()+b'\0'+note)

    def device(self, name, minor):
        self.devices[name] = SimpleNamespace(st_mode=stat.S_IFCHR | 0o600, st_uid=0,
                                             st_gid=0, st_rdev=os.makedev(10, minor))
        self.put('dev/'+name, b'')
        self.put(f'sys/class/misc/{name}/dev', f'10:{minor}\n'.encode())

    def live(self, number):
        self.active = number
        self.put('sys/module/rp1_route_controller/parameters/active_route', str(number).encode())
        tree = self.root/'sys/firmware/devicetree/base'
        tree.mkdir(parents=True, exist_ok=True)
        if (tree/'gpio').exists():
            shutil.rmtree(tree/'gpio')
        for node in tree.glob('*/compatible'):
            for member in node.parent.iterdir():
                member.unlink()
            node.parent.rmdir()
        identity = self.root/'sys/class/misc/rp1-gpclk/dev'
        if identity.exists():
            identity.unlink()
            identity.parent.rmdir()
        (self.root/'dev/rp1-gpclk').unlink(missing_ok=True)
        if number:
            self.device('rp1-gpclk', 98)
            pin = ('', 'gpio4', 'gpio20')[number]
            self.put(tree/'gpio/compatible', b'raspberrypi,rp1-gpio\0')
            for name in pin_nodes(pin):
                self.put(tree/'gpio'/name/'pins', pin.encode()+b'\0')
            node = tree/('rp1-gpclk-dkms-'+pin)
            self.put(node/'compatible', b'wsprrypi,rp1-gpclk-dkms-v1\0')
            self.put(node/'wsprrypi,pin', (4 if number == 1 else 20).to_bytes(4, 'big'))
            self.put(node/'status', b'okay\0')
            self.put(node/'wsprrypi,route', number.to_bytes(4, 'big'))
            return node

    def put(self, name, data):
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'wb') as stream:
            stream.write(data)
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
            self.live(pin)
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
                if path.name not in ('wsprrypi,route', 'wsprrypi,pin') or not path.is_relative_to(self.root/'sys/firmware/devicetree/base'):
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

    def admission(self, operation='upgrade'):
        with patch.object(guard, 'payload_ownership', return_value={self.root/guard.RECEIPT}), \
                patch.object(guard, 'module_ownership'), patch.object(os, 'open', self.forbidden):
            guard.check(self.root, operation)

    def test_upgrade_and_removal(self):
        for number in (0, 1, 2):
            self.live(number)
            for operation in ('upgrade', 'unpack', 'configure', 'configure', 'upgrade'):
                self.admission(operation)
            with self.assertRaises(ValueError):
                self.admission('remove')
            config = self.put('boot/config.txt', b'dtoverlay=rp1-gpclk-gpio4')
            with self.assertRaises(ValueError):
                self.admission()
            config.unlink()

    def refused(self):
        with self.assertRaises((OSError, ValueError)):
            self.admission()
        with self.assertRaises((OSError, ValueError)):
            route.run('status', self.root)

    def test_foreign_endpoints_without_modules(self):
        for name in guard.MODULES:
            (self.root/'sys/module'/name).rename(self.root/name)
        for name in ('rp1-route-admin', 'rp1-gpclk'):
            self.device(name, 99)
            for operation in ('upgrade', 'remove'):
                with self.assertRaises(ValueError):
                    self.admission(operation)
            (self.root/'dev'/name).unlink()
            identity = self.root/'sys/class/misc'/name
            (identity/'dev').unlink()
            identity.rmdir()
        self.admission('remove')

    def test_reserved_nodes(self):
        tree = self.root/'sys/firmware/devicetree/base/gpio'
        names = pin_nodes('gpio4') + pin_nodes('gpio20')
        controller = (ROOT/'controller/main.c').read_text()
        self.assertEqual(len(names), 10)
        self.assertCountEqual(names, re.findall(r'"(rp1-gpclk-gpio[^"]+)"', controller))
        for loaded in (True, False):
            if not loaded:
                shutil.rmtree(self.root/'sys/module')
                shutil.rmtree(self.root/'sys/class')
                (self.root/'dev/rp1-route-admin').unlink()
                self.admission('configure')
            for name in names + [names[0]+'@0', names[1].upper(), 'rp1-gpclk-dkms-gpio20@1']:
                with self.subTest(name=name, loaded=loaded):
                    self.put(tree/name/'pins', name.split('-')[2].encode()+b'\0')
                    if loaded:
                        self.refused()
                        for action in ('gpio4', 'gpio20'):
                            with self.assertRaises(ValueError):
                                route.run(action, self.root)
                        self.assertEqual(self.gen, 0)
                    else:
                        with self.assertRaises(ValueError):
                            self.admission('configure')
                    shutil.rmtree(tree/name)

    def test_selected_provider(self):
        for number in (1, 2):
            tree = self.live(number).parent
            gpio = tree/'gpio'
            status = self.put(gpio/'status', b'disabled\0')
            self.refused()
            status.write_bytes(b'okay\0')
            duplicate = self.put(tree/'duplicate/compatible', b'raspberrypi,rp1-gpio\0')
            self.refused()
            duplicate.unlink()
            gpio.rename(tree/'duplicate/gpio')
            self.refused()
            (tree/'duplicate/gpio').rename(gpio)
            self.admission()
            (gpio/'compatible').write_bytes(b'other\0')
            self.refused()
            self.assertEqual(route.run('remove', self.root)['route'], 0)

    def test_provider_framing(self):
        provider = b'raspberrypi,rp1-gpio'
        for number in (1, 2):
            for data in (None, provider, b'other\0'+provider, provider+b'\0fallback',
                         b'\0'+provider+b'\0', provider+b'\0\0fallback\0'):
                prop = self.live(number).parent/'gpio/compatible'
                if data is None:
                    prop.unlink()
                else:
                    prop.write_bytes(data)
                self.refused()
                self.assertEqual(route.run('remove', self.root)['route'], 0)
            for data in (provider+b'\0fallback\0', b'other\0'+provider+b'\0'):
                (self.live(number).parent/'gpio/compatible').write_bytes(data)
                self.admission()
                self.assertEqual(route.run('status', self.root)['route'], number)
                self.assertEqual(route.run('remove', self.root)['route'], 0)

    def test_selected_pinctrl(self):
        tree = self.root/'sys/firmware/devicetree/base'
        for number, pin, other in ((1, 'gpio4', 'gpio20'), (2, 'gpio20', 'gpio4')):
            self.live(number)
            alias = self.put(tree/'alias/compatible', b'other\0WsprryPi,rp1-gpclk-dkms-v1\0')
            self.refused()
            alias.unlink()
            for name in pin_nodes(pin):
                node = tree/'gpio'/name
                status = self.put(node/'status', b'disabled\0')
                self.refused()
                status.unlink()
                node.rename(tree/name)
                self.refused()
                node.mkdir()
                self.put(node/'pins', pin.encode()+b'\0')
                self.refused()
                shutil.rmtree(tree/name)
                (node/'pins').write_bytes(other.encode()+b'\0')
                self.refused()
                (node/'pins').write_bytes(pin.encode()+b'\0')
                shutil.rmtree(node)
                self.refused()
                self.put(node/'pins', pin.encode()+b'\0')
            self.admission()
            self.put(tree/'gpio'/pin_nodes(other)[0]/'pins', other.encode()+b'\0')
            self.refused()
            self.assertEqual(route.run('remove', self.root)['route'], 0)

    def test_route_conflict_before_apply(self):
        self.put('sys/module/rp1_route_controller/parameters/active_route', b'2')
        with self.assertRaises(ValueError):
            route.run('gpio4', self.root)
        self.assertEqual(self.gen, 0)

    def test_duplicate_device_number(self):
        self.live(1)
        self.device('rp1-gpclk', 99)
        self.refused()
        self.assertEqual(route.run('remove', self.root)['route'], 0)

    def test_same_route_new_generation(self):
        self.live(1)
        def changed(fd, cmd, buf):
            self.ioctl(fd, cmd, buf)
            self.gen += 2
        with patch.object(route.fcntl, 'ioctl', changed), self.assertRaises(ValueError):
            route.run('status', self.root)

    def test_descriptor_substitution(self):
        with patch.object(os, 'fstat', return_value=SimpleNamespace(st_mode=stat.S_IFREG)), \
                patch.object(route.fcntl, 'ioctl', self.forbidden), self.assertRaises(ValueError):
            route.run('remove', self.root)

    def test_device_identity(self):
        for name, number in (('rp1-route-admin', 0), ('rp1-gpclk', 1)):
            self.live(number)
            info = self.devices[name]
            for key, value in (('st_uid', 1001), ('st_gid', 1001),
                               ('st_mode', stat.S_IFCHR | 0o666), ('st_mode', stat.S_IFREG | 0o600),
                               ('st_rdev', os.makedev(1, os.minor(info.st_rdev))),
                               ('st_rdev', os.makedev(10, 97))):
                with self.subTest(name=name, key=key, value=value), patch.object(info, key, value):
                    self.refused()
            identity = self.root/f'sys/class/misc/{name}/dev'
            data = identity.read_bytes()
            identity.write_bytes(data+b'\n')
            self.refused()
            identity.unlink()
            self.refused()
            identity.symlink_to(self.put('foreign', data))
            self.refused()
            identity.unlink()
            os.mkfifo(identity)
            with patch.object(Path, 'read_bytes', self.forbidden), self.assertRaises(ValueError):
                guard.verify_device(self.root, name)
            identity.unlink()
            identity.write_bytes(data)
            endpoint = self.root/'dev'/name
            endpoint.rename(endpoint.with_suffix('.real'))
            endpoint.symlink_to(endpoint.with_suffix('.real'))
            self.refused()
            endpoint.unlink()
            endpoint.with_suffix('.real').rename(endpoint)
            self.admission()

    def test_status_checks_live_route_even_with_matching_notes(self):
        with patch.object(os, 'uname', return_value=SimpleNamespace(release=self.kernel)):
            for number in (0, 1, 2):
                node = self.live(number)
                self.assertFalse(route.run('status', self.root)['rebootRequired'])
                if not number:
                    (self.root/'sys/firmware/devicetree/base').rmdir()
                    self.refused()
                    self.live(0)
                    self.device('rp1-gpclk', 98)
                    with self.assertRaises(ValueError):
                        route.run('gpio4', self.root)
                    self.assertEqual(self.gen, 0)
                    self.refused()
                    continue
                for prop, wrong in (('wsprrypi,route', (3-number).to_bytes(4, 'big')),
                                    ('wsprrypi,pin', (20 if number == 1 else 4).to_bytes(4, 'big')),
                                    ('compatible', b'wsprrypi,rp1-gpclk-dkms-v1'),
                                    ('status', b'disabled\0'), ('compatible', b'other\0')):
                    path = node/prop
                    data = path.read_bytes()
                    path.write_bytes(wrong)
                    self.refused()
                    path.write_bytes(data)
                parameter = self.root/'sys/module/rp1_route_controller/parameters/active_route'
                parameter.write_text('0')
                self.refused()
                parameter.write_text(str(number))
                self.active = 3-number
                with self.assertRaises(ValueError):
                    route.run('status', self.root)
                self.active = number
                (self.root/'dev/rp1-gpclk').unlink()
                self.refused()
                self.assertEqual(route.run('remove', self.root)['route'], 0)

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
