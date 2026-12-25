#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline tests of the actual kernel entrypoint and concrete admin sequencing."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_runtime_controller import generate
from overlay_builder import build_dtbo
import shutil


class Tests(unittest.TestCase):
    def test_runtime_overlay_only_removes_symbol_exports(self):
        def tree(path, node='/'):
            result = {}
            names = subprocess.check_output(['fdtget', '-p', str(path), node], text=True).splitlines()
            for name in names:
                result[node+':'+name] = subprocess.check_output(
                    ['fdtget', '-t', 'bx', str(path), node, name], text=True)
            children = subprocess.check_output(['fdtget', '-l', str(path), node], text=True).splitlines()
            for child in children:
                if node == '/' and child == '__symbols__': continue
                result.update(tree(path, node.rstrip('/')+'/'+child))
            return result
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            generate(root)
            for route in ('gpio4', 'gpio20'):
                canonical = root/(route+'-canonical.dtbo')
                build_dtbo(ROOT/'overlays'/('rp1-gpclk-'+route+'.dts'), canonical, shutil.which('dtc'))
                runtime = root/(route+'.dtbo')
                self.assertIn('__symbols__', subprocess.check_output(['fdtget','-l',str(canonical),'/'],text=True))
                self.assertNotIn('__symbols__', subprocess.check_output(['fdtget','-l',str(runtime),'/'],text=True))
                values = tree(runtime)
                self.assertTrue(any('/__fixups__:' in name for name in values))
                self.assertTrue(any(name.startswith('/__local_fixups__/') for name in values))
                self.assertEqual(values, tree(canonical))

    def test_actual_kernel_entrypoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            generate(tmp)
            (tmp / 'linux').mkdir()
            names = ('capability', 'compat', 'fs', 'miscdevice', 'module', 'mutex', 'of',
                     'random', 'uaccess', 'utsname', 'types', 'ioctl')
            stub = ROOT / 'tests/fixtures/runtime_controller_stubs.h'
            for name in names:
                (tmp / 'linux' / (name+'.h')).write_text(f'#include "{stub}"\n')
            binary = tmp / 'controller-test'
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
                            '-I'+str(tmp), '-I'+str(ROOT/'include'), '-I'+str(ROOT/'include/uapi'), '-I'+str(ROOT/'controller'),
                            str(ROOT/'tests/fixtures/runtime_controller_harness.c'), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)

    def test_admin_uapi_source_contract_names_zero_only_reserved0(self):
        header = (ROOT / 'include/uapi/linux/rp1_route_admin.h').read_text()
        controller = (ROOT / 'controller/main.c').read_text()
        self.assertNotIn('RP1_ROUTE_ADMIN_ABI', header)
        self.assertRegex(header, r'struct rp1_route_admin\s*\{\s*__u32 reserved0;')
        self.assertIn('if (request.reserved0 || request.reserved ||', controller)
        self.assertNotIn('"raspberrypi,rp1"', controller)
        for compatible in ('raspberrypi,rp1-clocks', 'raspberrypi,rp1-gpio',
                           'snps,axi-dma-1.01a'):
            self.assertIn(f'"{compatible}"', controller)


if __name__ == '__main__':
    __import__("nonempty_unittest").main()
