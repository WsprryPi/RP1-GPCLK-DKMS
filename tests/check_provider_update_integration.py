#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the actual provider/installer JSON boundary without hardware.

Pass an explicit RP1-GPCLK-DKMS checkout. Only its offline test adapters run.
"""
import contextlib
import importlib.util
import io
from itertools import product
import json
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

PROVIDER = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROVIDER / "scripts"), str(PROVIDER / "tests")]
import runtime_provider as provider
from check_runtime_provider import UpdateHost
import check_runtime_provider as provider_fixture

spec = importlib.util.spec_from_file_location("wsprrypi_installer", PROVIDER / "scripts/provider_lifecycle.py")
installer = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = installer
spec.loader.exec_module(installer)


class PublicRunner:
    def __init__(self, host):
        self.host = host
        self.calls = []

    def run(self, command, **unused):
        self.calls.append(command[2])
        if command[:2] != ["python3", str(PROVIDER / "scripts/runtime_provider.py")]:
            raise AssertionError("unexpected operational command")
        output = io.StringIO()
        with mock.patch.object(sys, "argv", command[1:]), contextlib.redirect_stdout(output):
            result = provider.main(self.host)
        return installer.CommandResult(output.getvalue(), "", result)


class ContractTests(unittest.TestCase):
    def test_generated_provider_bundle_passes_installer_validation(self):
        import build_runtime_binding as builder
        import build_runtime_bundle as bundler
        from check_runtime_provider import KERNEL
        # Synthetic module images/notes and a mapped companion keep this
        # hardware-free. Build real bindings, payloads and bootstrap helpers.
        bundler.generate(PROVIDER / 'build/runtime-controller')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modules = root / 'lib/modules' / KERNEL / 'updates/dkms'
            modules.mkdir(parents=True)
            prefix = (b'\x7fELF\x02\x01\0version=' + builder.PRODUCT_VERSION.encode() +
                      b'\0vermagic=' + KERNEL.encode() + b' ')
            consumer = prefix + b'\0rp1_runtime_controller=1\0rp1_route_controller\0'
            controller = prefix + b''.join((PROVIDER / 'build/runtime-controller' /
                (route + '.dtbo')).read_bytes() for route in ('gpio4', 'gpio20'))
            (modules / 'rp1_gpclk_dkms.ko').write_bytes(consumer)
            (modules / 'rp1_route_controller.ko').write_bytes(controller)
            companion = root / 'companion.py'
            companion.write_bytes(b'# independent application companion fixture\n')
            output = root / 'bundle'
            with mock.patch.object(builder, 'module_note', return_value=b'offline ELF note'):
                bound = bundler.bundle(modules, output, companion, KERNEL)
            installed_companion = mock.MagicMock(spec=Path)
            installed_companion.__str__.return_value = builder.APPLICATION
            installed_companion.is_file.side_effect = companion.is_file
            installed_companion.is_symlink.side_effect = companion.is_symlink
            installed_companion.open.side_effect = companion.open
            resolved = {'channel': 'development', 'commit': bound['sourceCommit'],
                        'version': bound['productVersion']}
            with mock.patch.object(installer.platform, 'release', return_value=KERNEL):
                checked = installer.validate_runtime_bundle(output, resolved,
                    companion=installed_companion, module_root=root)
                self.assertEqual(checked['binding'], bound)
                manager = output / 'runtime_manager.py'
                original = manager.read_bytes()
                manager.unlink()
                with self.assertRaisesRegex(installer.ContractError, 'unsupported or missing member'):
                    installer.validate_runtime_bundle(output, resolved,
                        companion=installed_companion, module_root=root)
                manager.write_bytes(original + b'\n# changed helper\n')
                with self.assertRaisesRegex(installer.ContractError, 'bootstrap digest differs'):
                    installer.validate_runtime_bundle(output, resolved,
                        companion=installed_companion, module_root=root)
                manager.write_bytes(original)
            helpers = sorted(path.stem for path in output.glob('runtime_*.py'))
            subprocess.run([sys.executable, '-I', '-c',
                'import importlib,pathlib,sys; root=pathlib.Path(sys.argv[1]).resolve(); '
                'sys.path.insert(0,str(root)); '
                'modules=[importlib.import_module(name) for name in sys.argv[2:]]; '
                'assert all(pathlib.Path(module.__file__).parent == root for module in modules)',
                str(output), *helpers], cwd=root, check=True)

    def test_real_json_contract_and_lifecycle_planners(self):
        for channel, route in product(('development', 'release'), (None, 4, 20, "removed")):
            for active, masked in ((True, False), (False, False), (False, True)):
                if route in (4, 20) and not active:
                    continue
                with self.subTest(channel=channel, route=route, active=active, masked=masked):
                    host = UpdateHost(active, masked, removed=route == "removed")
                    receipt = provider.installation_status(host)["receipt"]
                    if route in (4, 20):
                        host.select_route(route)
                    record = {"schema": installer.RECORD_SCHEMA, "channel": channel,
                              "sourceCommit": host.value["sourceCommit"], "productVersion": receipt["productVersion"],
                              "runtime": receipt}
                    if channel == 'release':
                        record['manifest'] = {'productVersion': receipt['productVersion']}
                    runner = PublicRunner(host)
                    with tempfile.TemporaryDirectory() as tmp, \
                         mock.patch.object(installer, "RUNTIME_PROVIDER", PROVIDER / "scripts/runtime_provider.py"), \
                         mock.patch.object(installer.platform, "release", return_value=host.running_kernel()), \
                         mock.patch.object(installer, "require_unchanged_ownership"):
                        installer.recover_and_remove_owned_runtime(Path(tmp) / "record.json", record, object(), runner)
                    self.assertTrue(host.absent)
                    self.assertIn("update-execute", runner.calls)
                    self.assertTrue(set(runner.calls) <= {"capabilities", "update-plan", "update-execute"})

    def test_active_release_2_0_0(self):
        self.check_predecessor('2.0.0', '8a724016587a3ecccf038ee26067c01c15c8473f')

    def test_active_release_2_0_1(self):
        self.check_predecessor('2.0.1', '1f2aeb641279888ab06733db0eb8b017d10ebc14')

    def test_active_release_2_0_2(self):
        self.check_predecessor('2.0.2', '45c1bba8d545a9596d5b72a75178cc8580b14908')

    def test_active_release_2_0_3(self):
        self.check_predecessor('2.0.3', '4120fa3509ecf6cd048f02c3075384f18a7dc3ea')

    def test_active_release_2_0_4(self):
        self.check_predecessor('2.0.4', '9a7b24f6ca141ac64235aec26c406480995558d6')

    def test_active_release_2_0_5(self):
        self.check_predecessor('2.0.5', '39ee92fa4cbac10c5bfe265e050d597848a1b725')

    def check_predecessor(self, version, commit):
        from version_identity import REPOSITORY, LIFECYCLE, VERSION, DEBIAN
        def release(product_version, debian):
            return dict(channel='release', manifest=dict(productVersion=product_version, debianVersion=debian))

        candidate = release(VERSION, DEBIAN)
        with self.assertRaisesRegex(installer.ContractError, 'historical provider'):
            installer.classify_transition(release('1.1.5', '1.1.5-1'), candidate)
        if sys.platform == 'linux':
            self.assertEqual(installer.classify_transition(release(version, version+'-1'), candidate), 'upgrade')
        receipt = dict(repository=REPOSITORY, lifecycle=LIFECYCLE, productVersion=version,
                       debianVersion=version+'-1', payload={}, uapi={}, scripts={})
        files = provider.deployment.RemovalFiles()
        with mock.patch.object(provider.deployment.package_preflight, 'regular',
                               side_effect=lambda path: json.dumps(receipt).encode()):
            self.assertEqual(files.package_version(Path('/fixture')), version+'-1')
            production = provider.UpdatePreparationHost()
            sample = provider_fixture.RemovalHost(activated=True, source_commit=commit,
                                                  product_version=version).value
            with mock.patch.object(provider.deployment.package_preflight, 'present', return_value=True):
                self.assertEqual(production.binding_validator(sample), sample)
                other = '2.0.1' if version == '2.0.0' else '2.0.0'
                receipt.update(productVersion=other, debianVersion=other+'-1')
                with self.assertRaises(ValueError):
                    production.binding_validator(sample)
            for product_version, debian in ((version, version+'-2'), ('1.1.5', '1.1.5-1'), ([], None)):
                receipt.update(productVersion=product_version, debianVersion=debian)
                with self.assertRaises(ValueError):
                    files.package_version(Path('/fixture'))
        for interrupted in (False, True):
            host = provider_fixture.RemovalHost(activated=True, source_commit=commit,
                                                product_version=version)
            self.assertTrue(host.system.controller)
            self.assertTrue(host.system.application_active)
            binding = provider.runtime_binding
            with self.assertRaises(ValueError):
                binding.validate(host.value)
            packaged = dict(host.value, externalFiles={binding.PACKAGE_COMPANION: 'd'*64})
            packaged.pop('artifactSetSha256')
            packaged['artifactSetSha256'] = binding.canonical_digest(packaged)
            if version == '2.0.0':
                with self.assertRaisesRegex(ValueError, 'layout'):
                    binding.validate_for_update(packaged)
            else:
                self.assertEqual(binding.validate_for_update(packaged), packaged)
            for changes in (dict(sourceCommit='f'*40), dict(externalFiles=42)):
                invalid = dict(host.value, **changes)
                invalid.pop('artifactSetSha256')
                invalid['artifactSetSha256'] = binding.canonical_digest(invalid)
                with self.assertRaises(ValueError):
                    binding.validate_for_update(invalid)
            self.check_bound_inspection(host)
            self.check_release(host, interrupted)

    def check_bound_inspection(self, host):
        app = provider.application
        path = provider.runtime_binding.APPLICATION
        value = dict(host.value, externalFiles={path: provider.admin.digest(b'companion')})
        value.pop('artifactSetSha256')
        value['artifactSetSha256'] = provider.runtime_binding.canonical_digest(value)
        def read(name, *args):
            return json.dumps(value).encode() if name == provider.admin.BINDING else b'companion'
        with mock.patch.object(app, 'installed_companion', return_value=Path(path)), \
             mock.patch.object(provider.admin, 'read_regular', side_effect=read), \
             mock.patch.object(provider.admin, 'run', return_value='{"contract":"wsprrypi-route-application-v1"}'):
            with app.update_inspection():
                app.helper('inspect')
                app.helper('inspect-stopped')
                with self.assertRaises(ValueError):
                    app.helper('configure', 'gpio4')
            with self.assertRaises(ValueError):
                app.helper('inspect')
            original = host.system.capture_application
            def observe():
                app.helper('inspect')
                return original()
            with mock.patch.object(host.system, 'capture_application', side_effect=observe):
                provider.update_plan(host, provider_fixture.UpdateTests().request(host))

    def test_interrupted_managed_release_retries_from_neutral_restored(self):
        self.check_release(provider_fixture.RemovalHost(activated=True, source_commit='a'*40), True)

    def check_release(self, host, interrupted):
        receipt = provider.installation_status(host)['receipt']
        record = {'schema': installer.RECORD_SCHEMA, 'channel': 'release',
                  'sourceCommit': receipt['sourceCommit'], 'manifest': {'productVersion': receipt['productVersion']},
                  'runtime': receipt}
        if interrupted:
            host.fixture.Tests().recovered_route(host.system, removal=True)
            application = host.system.records['application.json']
            application['previousIdle'] = '00000000-0000-0000-0000-000000000099'
            captured = host.system.records['manager.json']['response']['state']['application']
            captured['previousIdle'] = application['previousIdle']
            host.system.idle = provider.application.idle_bytes(dict(application, token=application['previousIdle']))
            host.files.crash = host.files.count + 1
        else:
            host.select_route(4)
            self.assertTrue(host.system.consumer)
        with mock.patch.object(installer, 'require_unchanged_ownership'), \
             mock.patch.object(installer, 'replace_owned_record') as replaced, \
             mock.patch.object(installer, 'remove_empty_runtime_dropin'), \
             mock.patch.object(installer.platform, 'release', return_value=host.running_kernel()):
            args = (Path('/fixture/record.json'), record, object())
            def release():
                installer.retire_bound_runtime(*args, PublicRunner(host), PROVIDER/'scripts/runtime_provider.py')
            if interrupted:
                with self.assertRaisesRegex(ValueError, 'crash after durable write'):
                    release()
                replaced.assert_not_called()
            release()
            replaced.assert_called_once_with(*args, {k: v for k, v in record.items() if k != 'runtime'})
            self.assertTrue(host.update_absent())
            self.assertFalse(host.system.consumer)
            self.assertTrue(host.system.application_active)
            self.assertFalse(host.system.app['companion']['transmit'])

    def test_normal_upgrade_uses_incoming_adapter_for_previous_kernel(self):
        fixture = provider_fixture.UpdateTests()
        with fixture.previous_kernel_host(activated=True) as host:
            value = host.value
            journal = host.system.journal
            receipt = {
                'readinessContract': provider.CONTRACT,
                'bindingSha256': provider.admin.digest(host.system.raw),
                'artifactSetSha256': value['artifactSetSha256'],
                'sourceCommit': value['sourceCommit'], 'productVersion': value['productVersion'],
                'targetKernel': value['kernel'], 'compatibilityIdentities': value['compatibilityIdentities'],
                'deploymentPlanSha256': provider.deployment.plan_hash(host.system.deployed),
                'activationPlanSha256': journal['planSha256'], 'activationRequestId': journal['requestId'],
                'controllerSession': journal['controller']['session'], 'controllerGeneration': 0,
                'state': 'neutral_ready', 'route': None, 'output': 'disabled'}
            record = {'schema': installer.RECORD_SCHEMA, 'channel': 'release',
                      'sourceCommit': value['sourceCommit'],
                      'manifest': {'productVersion': value['productVersion']}, 'runtime': receipt}
            runner = PublicRunner(host)
            with tempfile.TemporaryDirectory() as tmp:
                old = Path(tmp)/'installed-v1.0.0.py'; old.write_text('# old helper must not run')
                with mock.patch.object(installer, 'RUNTIME_PROVIDER', old), \
                     mock.patch.object(installer.platform, 'release', return_value=host.running_kernel()), \
                     mock.patch.object(installer, 'require_unchanged_ownership'):
                    installer.recover_and_remove_owned_runtime(Path(tmp)/'record.json', record,
                        object(), runner, PROVIDER/'scripts/runtime_provider.py')
            self.assertTrue(host.update_absent())
            self.assertIn('update-execute', runner.calls)
            self.assertFalse(host.files.restored['companion']['transmit'])

    def test_installer_cannot_override_provider_identity_or_unsafe_state(self):
        for channel, bad in product(('development', 'release'), ("identity", "owner", "artifact")):
            host = UpdateHost()
            receipt = provider.installation_status(host)["receipt"]
            if bad == "identity": receipt["bindingSha256"] = "0" * 64
            elif bad == "owner": host.system.controller_open = True
            else: host._artifacts[next(iter(host._artifacts))]["status"] = "changed"
            record = {"schema": installer.RECORD_SCHEMA, "channel": channel,
                      "sourceCommit": host.value["sourceCommit"], "productVersion": receipt["productVersion"], "runtime": receipt}
            if channel == 'release':
                record['manifest'] = {'productVersion': receipt['productVersion']}
            runner = PublicRunner(host)
            with mock.patch.object(installer, "RUNTIME_PROVIDER", PROVIDER / "scripts/runtime_provider.py"), \
                 mock.patch.object(installer.platform, "release", return_value=host.running_kernel()), \
                 mock.patch.object(installer, "require_unchanged_ownership"):
                with self.assertRaises(ValueError):
                    installer.recover_and_remove_owned_runtime(Path("/offline"), record, object(), runner)
            self.assertNotIn("update-execute", runner.calls)
            self.assertEqual(host.effects, [])


if __name__ == "__main__":
    if sys.argv[1:] == ['--active-release-gate']:
        suite = unittest.TestSuite(ContractTests(name) for name in
                                   ('test_active_release_2_0_0', 'test_active_release_2_0_1',
                                    'test_active_release_2_0_2', 'test_active_release_2_0_3',
                                    'test_active_release_2_0_4', 'test_active_release_2_0_5'))
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        if result.testsRun != 6 or not result.wasSuccessful() or result.skipped:
            sys.exit(1)
        print('active-runtime upgrades: 2.0.0 2.0.1 2.0.2 2.0.3 2.0.4 2.0.5 PASS')
        sys.exit(0)
    __import__("nonempty_unittest").main()
