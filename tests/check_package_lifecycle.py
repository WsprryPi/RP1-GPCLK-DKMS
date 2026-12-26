#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline ownership/fault regressions; these are not dpkg lifecycle evidence."""
import sys as _identity_sys
from pathlib import Path as _IdentityPath
_identity_sys.path.insert(0, str(_IdentityPath(__file__).resolve().parents[1]/'scripts'))
from version_identity import VERSION, DEBIAN
import gzip
import hashlib
import lzma
import os
import json
import runpy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
sys.path.insert(0, str(ROOT/'tools'))
import lifecycle_metadata as module_metadata
import lifecycle_coverage as coverage
import lifecycle_results as results
import lifecycle_process as processes
import package_preflight as guard
import package_stage as stage
import package_indices as indices
import package_signatures as signatures


def put(root, name, data=b'fixture'):
    path = root/name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def owned_source(root):
    source = root/('usr/src/rp1-gpclk-dkms-' + VERSION + '')
    path = put(root, str(source.relative_to(root))+'/dkms.conf')
    database = root/'var/lib/dpkg/info'
    database.mkdir(parents=True, exist_ok=True)
    (database/'rp1-gpclk-dkms.list').write_text(
        '/'+str(source.relative_to(root))+'\n/'+str(path.relative_to(root))+'\n')
    (database/'rp1-gpclk-dkms.md5sums').write_text(
        hashlib.md5(path.read_bytes()).hexdigest()+'  '+str(path.relative_to(root))+'\n')
    return source


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.patch = patch.object(guard, 'OWNER_UID', os.getuid())
        self.patch.start()
        self.features = patch.object(guard, 'native_features', return_value={'+XZ', '+ZLIB', '+ZSTD'})
        self.features.start()

    def tearDown(self):
        self.features.stop()
        self.patch.stop()
        self.temp.cleanup()

    def test_historical_package_source_is_not_an_upgrade_input(self):
        for version in ('1.0.0', '1.1.5', '1.0.0-conflict'):
            source = self.root / 'usr/src' / ('rp1-gpclk-dkms-' + version)
            with self.assertRaisesRegex(ValueError, 'historical'):
                guard.installed_version(self.root, {source})

    def test_foreign_unbuilt_registration_and_different_version(self):
        root = self.root
        base = root/'var/lib/dkms/rp1-gpclk-dkms'
        for version in (VERSION, '0.9.0', '9.9.9'):
            path = base/version
            path.mkdir(parents=True)
            for operation in ('unpack', 'configure', 'remove'):
                with self.subTest(version=version, operation=operation), self.assertRaises(ValueError):
                    guard.check(root, operation)
                self.assertTrue(path.is_dir())
            path.rmdir()

    def test_orphan_kernel_link_and_foreign_cache_file_are_preserved(self):
        root = self.root
        source = owned_source(root)
        base = root/'var/lib/dkms/rp1-gpclk-dkms'
        base.mkdir(parents=True)
        metadata = base/'kernel-6.18.50+rpt-rpi-2712-aarch64'
        metadata.symlink_to(('' + VERSION + '/6.18.50+rpt-rpi-2712/aarch64'))
        with self.assertRaisesRegex(ValueError, 'orphan'):
            guard.check(root, 'remove')
        metadata.unlink()
        version = base/VERSION
        version.mkdir()
        (version/'source').symlink_to(source)
        foreign = put(root, str(version.relative_to(root))+'/foreign.txt', b'preserve')
        with self.assertRaises(ValueError):
            guard.check(root, 'remove')
        self.assertEqual(foreign.read_bytes(), b'preserve')
        foreign.unlink()
        copied = put(root, str(version.relative_to(root))+'/build/dkms.conf', b'changed source copy')
        with self.assertRaisesRegex(ValueError, 'modified DKMS source copy'):
            guard.check(root, 'remove')
        copied.write_bytes((source/'dkms.conf').read_bytes())
        guard.check(root, 'remove')
        copied.with_name('foreign').write_bytes(b'preserve cache evidence')
        with self.assertRaisesRegex(ValueError, 'foreign DKMS build file'):
            guard.check(root, 'remove')

    def test_drift_and_unlisted_files_are_preserved_before_removal(self):
        root = self.root
        source = owned_source(root)
        guard.check(root)
        config = source/'dkms.conf'
        config.write_bytes(b'administrator changes')
        for operation in ('unpack', 'configure', 'remove'):
            with self.assertRaisesRegex(ValueError, 'modified package'):
                guard.check(root, operation)
        self.assertEqual(config.read_bytes(), b'administrator changes')
        config.write_bytes(b'fixture')
        config.chmod(0o755)
        with self.assertRaisesRegex(ValueError, 'modified package mode'):
            guard.check(root, 'remove')
        config.chmod(0o644)
        foreign = source/'foreign'
        foreign.write_bytes(b'retain')
        with self.assertRaisesRegex(ValueError, 'foreign package descendant'):
            guard.check(root, 'remove')
        self.assertEqual(foreign.read_bytes(), b'retain')
        foreign.unlink()
        config.unlink()
        with self.assertRaisesRegex(ValueError, 'missing package'):
            guard.check(root)
        # dpkg may restore missing bytes on reinstall, or finish removal.
        guard.check(root, 'unpack')
        guard.check(root, 'remove')

    def test_runtime_development_and_application_ownership_refusal(self):
        root = self.root
        for name in (
            'var/lib/rp1-gpclk-dkms/update-application.json',
            'etc/rp1-gpclk-dkms/development/record.json',
            'usr/lib/rp1-gpclk-dkms/runtime_activation.py',
            'usr/lib/rp1-gpclk-dkms/package_preflight.py',
            'usr/lib/rp1-gpclk-dkms/runtime-uapi/rp1_gpclk.h',
            'usr/lib/rp1-gpclk-dkms/runtime-overlays/gpio20.dtbo',
            'etc/systemd/system/rp1-gpclk-route-manager@.service.d/95-runtime-controller.conf'):
            path = put(root, name, b'foreign or owning workflow evidence')
            for operation in ('unpack', 'configure', 'remove'):
                with self.subTest(name=name, operation=operation), self.assertRaises(ValueError):
                    guard.check(root, operation)
                self.assertEqual(path.read_bytes(), b'foreign or owning workflow evidence')
            path.unlink()
            # Empty directories remain residue too; remove only fixture parents.
            parent = path.parent
            while parent != root:
                try:
                    parent.rmdir()
                except OSError:
                    break
                parent = parent.parent

    def test_removal_refuses_overrides_without_executing_them(self):
        path = put(self.root, 'etc/dkms/rp1-gpclk-dkms.conf', b'PRE_REMOVE="foreign"\n')
        with patch('subprocess.run') as command:
            with self.assertRaisesRegex(ValueError, 'module override'):
                guard.check(self.root, 'remove')
            command.assert_not_called()
        self.assertEqual(path.read_bytes(), b'PRE_REMOVE="foreign"\n')

    def test_compressed_signed_identity_and_duplicate_refusal(self):
        root = self.root
        source = owned_source(root)
        base = root/('var/lib/dkms/rp1-gpclk-dkms/' + VERSION + '')
        base.mkdir(parents=True)
        (base/'source').symlink_to(source)
        kernel = '6.18.50+rpt-rpi-2712'
        (base.parent/('kernel-'+kernel+'-aarch64')).symlink_to(('' + VERSION + '/')+kernel+'/aarch64')
        put(root, 'lib/modules/'+kernel+'/build/.config', b'# unsigned header fixture\n')
        # Compact bytes test identity mechanics, not ELF/signature validity.
        elf = ('\x7fELF\x02\x01\x00version=' + VERSION + '\x00signed-fixture-trailer').encode()
        cache = put(root, str(base.relative_to(root))+'/'+kernel+'/aarch64/module/rp1_gpclk_dkms.ko', elf)
        stem = 'lib/modules/'+kernel+'/updates/dkms/rp1_gpclk_dkms.ko'
        for suffix, encode in (('', lambda x:x), ('.gz', gzip.compress), ('.xz', lzma.compress)):
            module = put(root, stem+suffix, encode(elf))
            guard.check(root, 'remove')
            cache.write_bytes(elf+b'drift')
            with self.assertRaisesRegex(ValueError, 'modified provider module'):
                guard.check(root, 'remove')
            cache.write_bytes(elf)
            module.unlink()
        first = put(root, stem, elf)
        second = put(root, stem+'.xz', lzma.compress(elf))
        with self.assertRaisesRegex(ValueError, 'duplicate compressed'):
            guard.check(root, 'remove')
        self.assertEqual(first.read_bytes(), elf)
        self.assertEqual(lzma.decompress(second.read_bytes()), elf)

    def test_incoming_guard_is_exact_source_and_before_debhelper(self):
        destination = self.root/'package'
        control = destination/'DEBIAN'
        control.mkdir(parents=True)
        path = control/'preinst'
        path.write_bytes((ROOT/'debian/rp1-gpclk-dkms.preinst').read_bytes())
        for name in ('postinst', 'prerm'):
            (control/name).write_bytes((ROOT/('debian/rp1-gpclk-dkms.'+name)).read_bytes())
        receipt_path = destination/guard.RECEIPT
        receipt_path.parent.mkdir(parents=True)
        receipt_path.write_text('{}')
        stage.preinst(destination)
        text = path.read_text()
        self.assertIn(stage.incoming_guard(ROOT, json.loads(receipt_path.read_text())), text)
        self.assertLess(text.index("python3 -I - unpack"), text.index('#DEBHELPER#'))
        for name in ('postinst', 'prerm'):
            self.assertIn('python3 -I /usr/libexec/rp1-gpclk-dkms/package_preflight.py',
                          (ROOT/('debian/rp1-gpclk-dkms.'+name)).read_text())
        with self.assertRaises(ValueError):
            stage.preinst(destination)

    def test_synthetic_version_fixture_preserves_passive_packaging(self):
        builder = runpy.run_path(str(ROOT/'scripts/build-lifecycle-version-fixture'))
        record = json.loads((ROOT/'release/lifecycle-version-fixture-v1.json').read_text())
        builder['select']('a'*40, record)
        for commit in ('main', 'a'*12, 'G'*40):
            with self.assertRaises(ValueError): builder['select'](commit, record)
        files = {'include/rp1_gpclk/version.h': (0o644,
            b'#define RP1_GPCLK_MODULE_VERSION "2.2.3"\n#define RP1_GPCLK_DEBIAN_REVISION "3"\n')}
        for name in ('rules', 'control', 'rp1-gpclk-dkms.preinst',
                     'rp1-gpclk-dkms.postinst', 'rp1-gpclk-dkms.prerm'):
            files['debian/'+name] = (0o644, (ROOT/'debian'/name).read_bytes())
        rendered, changes = builder['render'](files, record)
        self.assertIn(('"' + record['version'] + '"').encode(), rendered['include/rp1_gpclk/version.h'][1])
        for version, native in [('1.0.0', '1.0.0-1'), (VERSION, DEBIAN), (record['version'], '2.0.0-9')]:
            with self.assertRaises(ValueError):
                builder['render'](files, dict(record, version=version, debianVersion=native))
        self.assertIn(b'Synthetic passive version', rendered['debian/changelog'][1])
        for name in files:
            if name.startswith('debian/'):
                self.assertEqual(rendered[name], files[name])
        self.assertEqual(changes, ['include/rp1_gpclk/version.h', 'debian/changelog'])
        self.assertIn(b'RP1_GPCLK_DEBIAN_REVISION "1"', rendered[changes[0]][1])
        with self.assertRaises(ValueError):
            builder['render']({'include/rp1_gpclk/version.h': (0o644, b'no version')}, record)

    def test_removal_framework_cannot_redirect_compression_or_hooks(self):
        path = put(self.root, 'etc/dkms/framework.conf')
        for text in ('compress_zstd_opts="-o /boot/config.txt"',
                     'autoinstall_all_kernels=""', 'tmp_location="/foreign"',
                     'sign_tool="/foreign"'):
            path.write_text(text+'\n')
            with self.assertRaises(ValueError):
                guard.check(self.root, 'remove')

    def test_missing_native_compression_is_refused_before_mutation(self):
        path = put(self.root, 'lib/modules/6.18.50+rpt-rpi-2712/kernel/foreign.ko.gz', gzip.compress(b'fixture'))
        with patch.object(guard, 'native_features', return_value={'+XZ', '+ZSTD'}):
            with self.assertRaisesRegex(ValueError, 'compression support'):
                guard.check(self.root, 'remove')
        self.assertEqual(gzip.decompress(path.read_bytes()), b'fixture')

    def test_explicit_depmod_failure_and_retry_are_not_masked(self):
        import subprocess
        kernel = '6.18.50+rpt-rpi-2712'
        for name in ('rp1_gpclk_dkms', 'rp1_route_controller'):
            put(self.root, 'lib/modules/'+kernel+'/updates/dkms/'+name+'.ko')
        put(self.root, 'lib/modules/'+kernel+'/build/.config', b'# unsigned fixture\n')
        command = ['/usr/sbin/depmod', '-b', str(self.root), '-a', kernel]
        with patch.object(indices, 'check'), patch.object(indices.subprocess, 'run') as run:
            run.return_value = subprocess.CompletedProcess(command, 64, '', 'underlying depmod failure')
            with self.assertRaises(indices.IndexFailure) as caught:
                indices.update(self.root)
            self.assertEqual(caught.exception.result['exitStatus'], 64)
            self.assertEqual(caught.exception.result['command'], command)
            self.assertIn('underlying depmod failure', caught.exception.result['diagnostic'])
            run.return_value = subprocess.CompletedProcess(command, 0, '', '')
            self.assertEqual(indices.update(self.root)['status'], 'complete')
            for path in (self.root/'lib/modules'/kernel/'updates/dkms').iterdir():
                path.unlink()
            self.assertEqual(indices.update(self.root, 'remove')['status'], 'complete')
            self.assertEqual(run.call_count, 3)

    def test_package_helper_never_creates_unowned_bytecode(self):
        import shutil
        import subprocess
        directory = self.root/'installed-helpers'
        directory.mkdir()
        for name in ('package_indices.py', 'package_preflight.py', 'package_signatures.py', 'version_identity.py'):
            shutil.copyfile(ROOT/'scripts'/name, directory/name)
        shutil.copyfile(ROOT/'include/rp1_gpclk/version.h', directory/'version.h')
        subprocess.run([sys.executable, '-I', '-c',
                        'import runpy,sys; runpy.run_path(sys.argv[1])',
                        str(directory/'package_indices.py')], check=True)
        self.assertFalse((directory/'__pycache__').exists())

    def test_missing_malformed_and_unverifiable_signature_are_fail_closed(self):
        import struct
        import subprocess
        elf = b'\x7fELF\x02\x01fixture'
        cms = b'fixture CMS bytes'
        trailer = b'\0\0\x02\0\0\0\0\0'+struct.pack('>I', len(cms))
        signed = elf+cms+trailer+signatures.MAGIC
        self.assertEqual(signatures.split_signature(signed), (elf, cms))
        for data in (elf, signed[:-1], elf+cms+trailer[:8]+struct.pack('>I', 999999)+signatures.MAGIC):
            with self.assertRaises(ValueError):
                signatures.split_signature(data)
        certificate = put(self.root, 'public-certificate', b'fixture DER')
        with patch.object(signatures.subprocess, 'run') as command:
            command.return_value = subprocess.CompletedProcess(['openssl'], 7, '', 'bad certificate')
            with self.assertRaises(signatures.SignatureFailure) as caught:
                signatures.verify(signed, certificate, '/fixture/module.ko')
            self.assertEqual(caught.exception.result['exitStatus'], 7)
            self.assertEqual(caught.exception.result['stage'], 'signature')
            self.assertIn('bad certificate', caught.exception.result['diagnostic'])
            for error, status in ((FileNotFoundError('openssl missing'), 127),
                                  (subprocess.TimeoutExpired(['openssl'], 15), 124)):
                command.side_effect = error
                with self.assertRaises(signatures.SignatureFailure) as caught:
                    signatures.verify(signed, certificate, '/fixture/module.ko')
                self.assertEqual(caught.exception.result['exitStatus'], status)

    def test_private_board_inputs(self):
        import subprocess
        helper = ROOT/'tests/with_package_board.sh'
        for board, expected in [('pi5', 'eligible'), ('cm5', 'eligible'), ('pi4', 'inactive')]:
            root = self.root/board
            command = [helper, '--prepare', board, root]
            subprocess.run(command, check=True)
            tree = root/'devicetree/base'
            model = (tree/'model').read_bytes()
            compatible = (tree/'compatible').read_bytes()
            self.assertTrue(model.endswith(b'\0') and compatible.endswith(b'\0'))
            self.assertEqual(guard.classify(model[:-1].decode(), compatible[:-1].decode().split('\0')), expected)
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
        unknown = self.root/'unknown'
        self.assertNotEqual(subprocess.run([helper, '--prepare', 'unknown', unknown]).returncode, 0)
        self.assertFalse(unknown.exists())

    def test_exact_header_archive_inventory_is_consumed_by_provisioning(self):
        import re
        manifest = ROOT/'tools/lifecycle-headers.sha256'
        rows = [line.split() for line in manifest.read_text().splitlines() if line and not line.startswith('#')]
        expected = {'linux-base-6.18.50+rpt-rpi-2712', 'linux-base-6.18.50+rpt-rpi-v8',
                    'linux-base-rpi-2712', 'linux-base-rpi-v8', 'linux-headers-6.18.50+rpt-common-rpi',
                    'linux-headers-6.18.50+rpt-rpi-2712', 'linux-headers-6.18.50+rpt-rpi-v8',
                    'linux-headers-rpi-2712', 'linux-headers-rpi-v8', 'linux-kbuild-6.18.50+rpt'}
        self.assertEqual(len(rows), len(expected))
        self.assertEqual({name.split('_')[0] for digest, name in rows}, expected)
        self.assertEqual(len({name for digest, name in rows}), len(rows))
        for digest, name in rows:
            self.assertRegex(digest, r'^[0-9a-f]{64}$')
            self.assertRegex(name, r'^[a-z0-9.+-]+_6\.18\.50-1\+rpt1_(arm64|all)\.deb$')
        recipe = (ROOT/'tools/package-lifecycle.Containerfile').read_text()
        self.assertIn('COPY tools/lifecycle-headers.sha256 /opt/lifecycle-headers/SHA256SUMS', recipe)
        self.assertIn('sha256sum -c SHA256SUMS', recipe)
        self.assertIn('apt-get install -y --no-install-recommends ./*.deb', recipe)

    def test_dependency_fixture_is_a_direct_dependency(self):
        depends = (ROOT/'debian/control').read_text().split('\nDepends:')[1].split('\nDescription:')[0]
        self.assertIn('zstd', [name.strip() for name in depends.split(',')])
        recipe = (ROOT/'tools/package-lifecycle.Containerfile').read_text()
        self.assertIn('apt-get download "zstd=$(dpkg-query', recipe)
        self.assertIn('mv zstd_*_arm64.deb zstd.deb', recipe)

    def test_lifecycle_matrix_resolves_complete_expected_states(self):
        matrix = coverage.matrix()
        self.assertIs(matrix['invariants']['executionAuthorization'], False)
        self.assertEqual(set(coverage.catalog()), {str(i) for i in range(1, 70)})
        for case in matrix['cases']:
            self.assertIn(case['expectedState'], matrix['states'])
            self.assertIn(case['exitStatus'], (0, 1, 2))
            if case['startingState'].startswith(('partly-configured-or-interrupted-remove', 'partly-configured-or-interrupted-purge')):
                self.assertEqual(case['expectedState'], 'absent')

    def test_lifecycle_outputs_refuse_another_git_checkout_before_docker(self):
        import subprocess
        import contextlib
        import io
        repository = self.root/'another-repository'
        repository.mkdir()
        subprocess.run(['git', 'init', '-q', str(repository)], check=True)
        driver = runpy.run_path(str(ROOT/'tools/run-package-lifecycle.py'))
        arguments = ['run-package-lifecycle', '--image', 'unused', '--candidate', str(self.root),
                     '--predecessor', str(self.root), '--output', str(repository/'results')]
        with patch.object(sys, 'argv', arguments), patch('subprocess.check_output') as docker:
            with contextlib.redirect_stderr(io.StringIO()) as diagnostic:
                with self.assertRaises(SystemExit) as error:
                    driver['main']()
            self.assertEqual(error.exception.code, 2)
            self.assertIn('outside every Git checkout', diagnostic.getvalue())
            docker.assert_not_called()
        self.assertFalse((repository/'results').exists())

COMMIT = 'a' * 40
IMAGE = 'sha256:' + 'b' * 64


def result_inputs(root):
    candidate, predecessor = root/'candidate', root/'predecessor'
    candidate.mkdir(); predecessor.mkdir()
    for directory in (candidate, predecessor):
        (directory/'package.deb').write_bytes(b'package fixture, never installed')
    digest = hashlib.sha256((candidate/'package.deb').read_bytes()).hexdigest()
    (candidate/'rp1-gpclk-dkms-installation-manifest-v1.json').write_text(json.dumps({
        'sourceCommit': COMMIT, 'package': {'filename': 'package.deb', 'sha256': digest}}))
    (predecessor/'predecessor.json').write_text(json.dumps({
        'sourceCommit': COMMIT, 'classification': 'synthetic-lifecycle-fixture',
        'previouslyPublished': False, 'reproducible': True,
        'package': 'package.deb', 'packageSha256': digest}))
    return candidate, predecessor


def result_value(expected):
    # Independent wire fixture: do not derive its contract/keys from the producer.
    observed = {'endpointsAbsent': True, 'modulesUnloaded': True}
    return {'contract': 'rp1-gpclk-package-lifecycle-v1', 'schemaVersion': 1,
        **expected, 'status': 'PASS', 'error': None,
        'steps': [{'stage': 'checked-boundary', 'command': ['fixture'], 'exitStatus': 0,
                   'before': observed.copy(), 'after': observed.copy(), 'diagnosticTail': ''}],
        'realPackageManager': True, 'hardwareQualification': False, 'rfQualification': False}


class ResultTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.identity = {'sourceCommit': COMMIT, 'imageId': IMAGE,
            'candidatePackageSha256': 'c'*64, 'predecessorPackageSha256': 'd'*64}
        self.expected = results.context('e'*32, 'clean-cycle', self.identity)
        self.path = self.root/'result.json'

    def accept(self, value, code=0):
        self.path.write_text(json.dumps(value))
        return results.accept(self.path, self.expected, code)

    def test_positive_wire_and_producer_contract(self):
        value = result_value(self.expected)
        self.assertEqual(self.accept(value), value)
        self.assertEqual(results.envelope(self.expected, 'PASS', None, value['steps']), value)

    def test_attribution_types_safety_and_completed_work(self):
        import copy
        base = result_value(self.expected)
        mutations = [lambda v: v.update(schemaVersion=True),
            lambda v: v.update(schemaVersion=2), lambda v: v.update(schemaVersion=3),
            lambda v: v.update(contract='old'),
            lambda v: v.update(runId='f'*32), lambda v: v.update(scenario='foreign-state'),
            lambda v: v['identity'].update(sourceCommit='f'*40),
            lambda v: v['identity'].update(imageId='sha256:'+'f'*64),
            lambda v: v['identity'].update(candidatePackageSha256='f'*64),
            lambda v: v['identity'].update(predecessorPackageSha256='f'*64),
            lambda v: v.update(status='FAIL'), lambda v: v.update(error='failed'),
            lambda v: v.update(steps=[]), lambda v: v.update(realPackageManager=1),
            lambda v: v.update(hardwareQualification=True),
            lambda v: v.update(rfQualification=True), lambda v: v.update(extra=True),
            lambda v: v['steps'][0].update(exitStatus=True),
            lambda v: v['steps'][0]['after'].update(modulesUnloaded=1),
            lambda v: v['steps'][0]['before'].update(endpointsAbsent=False)]
        for change in mutations:
            value = copy.deepcopy(base); change(value)
            with self.subTest(change=change), self.assertRaises(ValueError): self.accept(value)
        for code in (1, -15, True):
            with self.subTest(code=code), self.assertRaises(ValueError): self.accept(base, code)

    def test_missing_unsafe_and_malformed_results(self):
        with self.assertRaises(OSError): results.accept(self.path, self.expected, 0)
        for data in ('{}', '{', '{"x":1,"x":2}', 'NaN'):
            self.path.write_text(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                results.accept(self.path, self.expected, 0)
        self.path.unlink(); self.path.symlink_to(self.root/'missing')
        with self.assertRaises(OSError): results.accept(self.path, self.expected, 0)
        self.path.unlink(); self.path.write_bytes(b'x'*(results.LIMIT+1))
        with self.assertRaises(ValueError): results.accept(self.path, self.expected, 0)

    def test_changed_result_during_read(self):
        self.path.write_text(json.dumps(result_value(self.expected)))
        real = results.os.fstat
        count = 0
        def observation(fd):
            nonlocal count
            count += 1
            if count == 2: self.path.write_bytes(b'changed')
            return real(fd)
        with patch.object(results.os, 'fstat', side_effect=observation):
            with self.assertRaisesRegex(ValueError, 'changed'): results.accept(self.path, self.expected, 0)

    def test_selection_context_and_package_substitution(self):
        for selected in ((), ('clean-cycle', 'clean-cycle'), ('unknown',)):
            with self.assertRaises(ValueError): results.selection(selected)
        self.assertEqual(results.selection(('clean-cycle',)), ('clean-cycle',))
        with self.assertRaises(ValueError): results.context('bad', 'clean-cycle', self.identity)
        candidate, predecessor = result_inputs(self.root)
        identity = results.input_identity(candidate, predecessor, IMAGE, COMMIT)
        self.assertEqual(identity['sourceCommit'], COMMIT)
        metadata = predecessor/'predecessor.json'
        original = json.loads(metadata.read_bytes())
        for field, changed in [('sourceCommit', '1'*40), ('previouslyPublished', True),
                               ('reproducible', False), ('classification', 'release')]:
            metadata.write_text(json.dumps({**original, field: changed}))
            with self.assertRaisesRegex(ValueError, 'predecessor'):
                results.input_identity(candidate, predecessor, IMAGE, COMMIT)
        metadata.write_text(json.dumps(original))
        (candidate/'package.deb').write_bytes(b'changed')
        with self.assertRaises(ValueError): results.input_identity(candidate, predecessor, IMAGE, COMMIT)

    def test_source_rejects_hidden_worktree_changes(self):
        import subprocess
        source = self.root/'source'; source.mkdir()
        (source/'input').write_text('reviewed')
        def git(*args):
            return subprocess.run(['git', '-C', str(source), *args], check=True,
                                  capture_output=True, text=True).stdout.strip()
        git('init', '-q'); git('add', 'input')
        git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
            'commit', '-qm', 'fixture')
        self.assertEqual(results.source_identity(source), git('rev-parse', 'HEAD'))
        git('update-index', '--assume-unchanged', 'input')
        (source/'input').write_text('substituted')
        with self.assertRaisesRegex(ValueError, 'differs'): results.source_identity(source)

    def test_driver_rejects_false_success_and_collects_all_requested_results(self):
        import contextlib
        import io
        import subprocess
        candidate, predecessor = result_inputs(self.root)
        driver = runpy.run_path(str(ROOT/'tools/run-package-lifecycle.py'))
        native = subprocess.run
        for fault in ('none', 'subset', 'input-drift', 'missing', 'empty', 'stale', 'source', 'exit', 'cleanup', 'launch-cleanup', 'cancel', 'log-symlink', 'coverage-omission'):
            output = self.root/fault
            calls = []
            def inputs(*args):
                identity = results.input_identity(*args)
                if calls and fault == 'input-drift':
                    identity['imageId'] = 'sha256:'+'e'*64
                return identity

            def command(argv, **kwargs):
                if argv[0] != 'docker': return native(argv, **kwargs)
                self.assertIn(str(output/'pi5-firmware')+':/rp1-board:ro', argv)
                self.assertIn('/sys:rw,nosuid,nodev,noexec,size=1m', argv)
                self.assertTrue((output/'pi5-firmware/devicetree/base/model').is_file())
                supplied = json.loads(next(a.split('=', 1)[1] for a in argv
                    if a.startswith('RP1_LIFECYCLE_CONTEXT=')))
                calls.append(supplied['scenario'])
                if fault == 'launch-cleanup': raise OSError('launch refused')
                if fault == 'cancel': raise KeyboardInterrupt('cancelled')
                value = result_value(supplied)
                broken = supplied['scenario'] == results.SCENARIOS[0]
                if broken and fault == 'log-symlink':
                    secret = self.root/'secret'; secret.write_text('PRIVATE DIAGNOSTIC MUST NOT LEAK')
                    (output/supplied['scenario']/'container.log').symlink_to(secret)
                if broken and fault == 'empty': value['steps'] = []
                if broken and fault == 'stale': value['runId'] = '0'*32
                if broken and fault == 'source': value['identity'] = dict(value['identity'], sourceCommit='0'*40)
                if not (broken and fault == 'missing'):
                    (output/supplied['scenario']/'result.json').write_text(json.dumps(value))
                return subprocess.CompletedProcess(argv, 1 if broken and fault in ('exit', 'log-symlink') else 0)
            args = ['driver', '--image', 'fixture', '--candidate', str(candidate),
                    '--predecessor', str(predecessor), '--output', str(output)]
            if fault == 'subset': args += ['--scenario', 'missing-headers']
            diagnostic = io.StringIO()
            with self.subTest(fault=fault), patch.object(sys, 'argv', args), \
                    patch('subprocess.run', side_effect=command), \
                    patch('subprocess.check_output', return_value=json.dumps([{'Id': IMAGE}])), \
                    patch.dict(driver['main'].__globals__, {'source_identity': lambda root: COMMIT, 'input_identity': inputs,
                    'attribute': lambda value: [], 'catalog': lambda: {'missing': {}} if fault == 'coverage-omission' else {},
                    'run_owned': command, 'cleanup_owned': lambda *args: {
                        'status': 'unresolved' if fault in ('cleanup', 'launch-cleanup') else 'absent',
                        'error': 'cleanup refused'}}), \
                    contextlib.redirect_stdout(diagnostic), self.assertRaises(SystemExit) as caught:
                driver['main']()
            self.assertEqual(caught.exception.code, 0 if fault in ('none', 'subset') else 1)
            expected = ('missing-headers',) if fault == 'subset' else results.SCENARIOS
            self.assertEqual(tuple(calls), expected[:1] if fault == 'cancel' else expected)
            self.assertEqual(output.stat().st_mode & 0o777, 0o700)
            self.assertEqual((output/calls[0]).stat().st_mode & 0o777, 0o777)
            report = json.loads((output/'result.json').read_text())
            self.assertEqual(len(report['scenarios']), len(calls))
            self.assertEqual(report['completeMatrix'], fault == 'none')
            self.assertNotIn('PRIVATE DIAGNOSTIC MUST NOT LEAK', diagnostic.getvalue())
            if fault == 'launch-cleanup':
                self.assertIn('launch refused', report['scenarios'][0]['error'])
                self.assertEqual(report['scenarios'][0]['cleanup']['error'], 'cleanup refused')


class ImportTests(unittest.TestCase):
    def test_real_entrypoint_ignores_poisoned_helper_cache_and_pythonpath(self):
        import importlib.util
        import py_compile
        import shutil
        import subprocess
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve();tools = root/'tools'
            shutil.copytree(ROOT/'tools', tools, ignore=shutil.ignore_patterns('__pycache__'))
            shutil.copytree(ROOT/'scripts', root/'scripts', ignore=shutil.ignore_patterns('__pycache__'))
            shutil.copytree(ROOT/'include', root/'include')
            poison = root/'poison.py';poison.write_text("raise RuntimeError('POISONED HELPER CACHE')\n")
            cache = Path(importlib.util.cache_from_source(str(tools/'lifecycle_results.py')))
            cache.parent.mkdir(parents=True)
            py_compile.compile(str(poison), cfile=str(cache),
                invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH, doraise=True)
            (root/'uuid.py').write_text("raise RuntimeError('POISONED PYTHONPATH')\n")
            result = subprocess.run([sys.executable, str(tools/'run-package-lifecycle.py'), '--help'],
                capture_output=True, text=True, timeout=30,
                env={**os.environ, 'PYTHONPATH': str(root), 'PYTHONPYCACHEPREFIX': str(root/'foreign-cache')})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('--candidate', result.stdout)
            self.assertNotIn('POISONED', result.stderr)


class SummaryTests(unittest.TestCase):
    def test_summary_cannot_turn_empty_or_rejected_work_into_pass(self):
        import copy
        summarize = runpy.run_path(str(ROOT/'tools/summarize-lifecycle.py'))['summary']
        value = {'status': 'PASS', 'completeMatrix': True, 'coveredCaseIds': list(coverage.catalog()),
                 'scenarios': [{'scenario': name, 'accepted': True, 'exitStatus': 0,
                                'cleanup': {'status': 'absent'}} for name in results.SCENARIOS]}
        self.assertEqual(len(summarize(value)), len(results.SCENARIOS))
        for name in ('header-profiles', 'unpack-recovery'):
            subset = dict(value, scenarios=[r for r in value['scenarios'] if r['scenario'] != name])
            with self.assertRaises(ValueError): summarize(subset)
            with self.assertRaises(ValueError): summarize(dict(subset, completeMatrix=False))
        for defect in ('empty', 'duplicate', 'missing', 'rejected', 'cleanup', 'coverage'):
            changed = copy.deepcopy(value)
            if defect == 'empty': changed['scenarios'] = []
            if defect == 'duplicate': changed['scenarios'][1] = changed['scenarios'][0]
            if defect == 'missing': changed['scenarios'].pop()
            if defect == 'rejected': changed['scenarios'][0]['accepted'] = False
            if defect == 'cleanup': changed['scenarios'][0]['cleanup']['status'] = 'unresolved'
            if defect == 'coverage': changed['coveredCaseIds'].pop()
            with self.subTest(defect=defect), self.assertRaises(ValueError): summarize(changed)


class MetadataTests(unittest.TestCase):
    def test_module_stamp_rejects_unsafe_files_and_detects_substitution(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)/'module.ko';path.write_bytes(b'fixture')
            before = module_metadata.module_stamp(path)
            replacement = path.with_name('replacement');replacement.write_bytes(b'fixture')
            replacement.replace(path)
            self.assertNotEqual(module_metadata.module_stamp(path), before)
            link = path.with_name('link');link.symlink_to(path)
            with self.assertRaises(ValueError): module_metadata.module_stamp(link)
            link.unlink();os.link(path, link)
            with self.assertRaises(ValueError): module_metadata.module_stamp(path)
            link.unlink()
            with path.open('wb') as stream: stream.truncate(64*1024*1024+1)
            with self.assertRaises(ValueError): module_metadata.module_stamp(path)

    def test_independent_native_record_and_refusals(self):
        from types import SimpleNamespace
        record = (('filename: /fixture.ko\x00version=' + VERSION + '\x00vermagic=kernel SMP\x00alias=first\x00alias=second\x00depends=controller\x00signature: AA:BB:\n CC:DD\x00'))
        def parse(text=record, code=0):
            return module_metadata.metadata(SimpleNamespace(returncode=code, stdout=text))
        value = parse()
        self.assertEqual(value, {'version': VERSION, 'vermagic': 'kernel SMP', 'aliases': 'first\nsecond',
            'depends': 'controller', 'signer': '', 'signatureKey': '', 'signatureAlgorithm': '',
            'signatureHash': '', 'controllerInterlock': ''})
        signed = record+'signer: Test signer\0sig_key: AB:CD\0sig_id: PKCS#7\0sig_hashalgo: sha256\0'
        self.assertEqual(parse(signed)['signer'], 'Test signer')
        for text, code in ((record, 1), (record[:-1], 0), ('bad\0', 0),
                (record.replace(('version=' + VERSION + '\x00'),''), 0),
                (record+'version=9.9.9\0', 0), (record+'depends=other\0', 0),
                (record+'signer=bad\nvalue\0', 0), (record+'x='+'x'*65536+'\0', 0)):
            with self.subTest(code=code, text=text[:60]), self.assertRaises(ValueError): parse(text, code)


def installed_snapshot(version=VERSION, debian=DEBIAN, kernels=coverage.KERNELS):
    return dict(packageManager='ii  '+debian, packageQueryExit=0, dkmsExit=0,
                sourceTrees=[f'/usr/src/rp1-gpclk-dkms-{version}'],
                modules=[dict(version=version, installedFileSha256='a'*64, decompressedElfSha256='a'*64,
                              signer='', signatureKey='', signatureAlgorithm='', signatureHash='',
                              vermagic=kernel+' SMP modversions aarch64', aliases='',
                              controllerInterlock='1' if module == 'rp1_gpclk_dkms' else '',
                              depends='rp1_route_controller' if module == 'rp1_gpclk_dkms' else '',
                              path=f'/lib/modules/{kernel}/updates/dkms/{module}.ko')
                         for kernel in kernels for module in ('rp1_gpclk_dkms', 'rp1_route_controller')],
                dkms='\n'.join(f'rp1-gpclk-dkms/{version}, {k}, aarch64: installed' for k in kernels))


def step(stage, command, before, after, code=0, diagnostic=''):
    return dict(stage=stage, command=command, before=before, after=after,
                exitStatus=code, diagnosticTail=diagnostic)


def assess_history(scenario, steps):
    identity = dict(sourceCommit=COMMIT, candidatePackageSha256='c'*64,
                    predecessorPackageSha256='d'*64, imageId=IMAGE)
    expected = results.context('1'*32, scenario, identity)
    wire = json.loads(json.dumps(steps))
    for step in wire:
        for obs in (step['before'], step['after']):
            obs.setdefault('bootSha256', hashlib.sha256(b'# administrator configuration\n').hexdigest())
            obs.setdefault('modulesUnloaded', True)
            obs.setdefault('endpointsAbsent', True)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/'result.json'
        path.write_text(json.dumps(results.envelope(expected, 'PASS', None, wire)))
        return coverage.attribute(results.accept(path, expected, 0))


def failure(stage, code, diagnostic, **details):
    return json.dumps(dict(contract='rp1-gpclk-package-indices-v1', status='failed',
                           executionAuthorized=False, stage=stage, exitStatus=code, diagnostic=diagnostic, **details))


def completion(operation='configure', modules=(), kernels=coverage.KERNELS):
    results = [dict(stage='depmod', command=['/usr/sbin/depmod', '-a', k], exitStatus=0, diagnostic='')
               for k in kernels]
    signatures = [dict(module=m['path'], certificateSha256='f'*64, signatureVerified=True,
                       certificateValidityVerified=True, kernelTrustVerified=False) for m in modules]
    return dict(contract='rp1-gpclk-package-indices-v1', status='complete', executionAuthorized=False,
                operation=operation, results=results, signatures=signatures)


class CoverageTests(unittest.TestCase):
    def check_failure(self, scenario, steps, index, report):
        item = steps[index]
        text = item['diagnosticTail']
        rows = assess_history(scenario, steps)
        self.assertEqual(coverage.diagnostic_tail(item['stage'], text+'\n'+'x'*9000), report)
        data = json.loads(report)
        for bad in ('', '[]', report+'\n[{}]', report+'\n'+report, report+'\n'+failure('depmod', 64, 'failed'),
                    report.replace('"failed"', '"failed", "status":"failed"'),
                    *(json.dumps(dict(data, **change)) for change in (
                        dict(exitStatus=0), dict(exitStatus=True), dict(exitStatus=1.0), dict(status='complete'),
                        dict(executionAuthorized=0), dict(stage='depmod'), dict(stage='inventory' if data['stage']=='signature' else 'signature'), dict(command=[]), dict(command=None),
                        dict(diagnostic='CMS Verification successful\nno CMS Verification failure'),
                        dict(command=['signature-trailer', coverage.CLOCK])))):
            changed = json.loads(json.dumps(steps))
            changed[index]['diagnosticTail'] = text.replace(report, bad)
            with self.subTest(scenario=scenario, bad=bad), self.assertRaisesRegex(ValueError, 'report|failure|signature|JSON'):
                assess_history(scenario, changed)
        return rows

    def test_install_faults(self):
        c = coverage
        full = installed_snapshot()
        failed = dict(full, packageManager='iF  '+DEBIAN)
        gone = dict(packageManager='pn', packageQueryExit=0, modules=[], sourceTrees=[], dkms='', dkmsExit=0)
        permit = json.dumps(dict(c.PREFLIGHT, status='permitted', routeSelected=False, transition='install'))
        for name, report in (
            ('inventory', failure('inventory', 1, 'unsafe DKMS cache directory preserved: '
                f'/var/lib/dkms/{c.PACKAGE}/{VERSION}/foreign-inventory-fault')),
            ('signature', failure('signature', 1, 'Could not find certificate from /var/lib/dkms/mok.pub\n',
                command=['/usr/bin/openssl', 'x509', '-inform', 'DER', '-in', '/var/lib/dkms/mok.pub',
                         '-out', '/tmp/rp1-package-signature-abc123_x/signer.pem']))):
            scenario = 'fault-'+name
            number, stage, retry, command, _ = c.INSTALL_FAULTS[scenario]
            steps = [step(stage, c.INSTALL, gone, failed, 1, 'Preparing to unpack ...\n'+permit+'\n'+report+'\ndpkg: error'),
                     step(retry, command, failed, full), step('purge', c.PURGE, full, gone)]
            rows = self.check_failure(scenario, steps, 0, report)
            self.assertEqual([(r['caseId'], r['stepIndices']) for r in rows], [(str(number), [0]), (str(number+1), [1])])
            steps[1]['diagnosticTail'] = report
            with self.assertRaisesRegex(ValueError, 'index operation mismatch'):
                assess_history(scenario, steps)
            steps[1]['diagnosticTail'] = ''
            if name == 'signature':
                steps[0]['diagnosticTail'] = failure('signature', 1, 'required module signature is absent',
                                                      command=['signature-trailer', c.CLOCK])
                self.assertEqual(assess_history(scenario, steps), rows)
                compressed = json.loads(json.dumps(steps))
                for obs in (compressed[0]['after'], compressed[1]['before']):
                    obs['modules'][0]['path'] += '.xz'
                with self.assertRaisesRegex(ValueError, 'wrong module'):
                    assess_history(scenario, compressed)
                compressed[0]['diagnosticTail'] = steps[0]['diagnosticTail'].replace(c.CLOCK, c.CLOCK+'.xz')
                self.assertEqual(assess_history(scenario, compressed), rows)
            steps[1]['after'] = failed
            with self.assertRaisesRegex(ValueError, 'wrong result'):
                assess_history(scenario, steps)

    def test_index_completions(self):
        c = coverage
        full = installed_snapshot()
        gone = dict(packageManager='pn', packageQueryExit=0, modules=[], sourceTrees=[], dkms='', dkmsExit=0)
        unpacked = dict(full, packageManager='iU  '+DEBIAN, modules=[], dkms='')
        report = completion()
        results = report['results']
        steps = [step('interrupted-before-configure', c.UNPACK, gone, unpacked),
                 step('recover-configure', c.CONFIGURE, unpacked, full, 0, json.dumps(report)),
                 step('purge', c.PURGE, full, gone, 0, json.dumps(dict(report, operation='remove')))]
        self.assertEqual(assess_history('unpack-recovery', steps), [])
        for change in (dict(operation='remove'), dict(operation='upgrade'), dict(executionAuthorized=True),
                       dict(results=results[:1]), dict(results=results[::-1]), dict(signatures=[{}]),
                       completion(modules=full['modules']),
                       dict(results=[dict(results[0], exitStatus=64), results[1]])):
            steps[1]['diagnosticTail'] = json.dumps(dict(report, **change))
            with self.assertRaisesRegex(ValueError, 'index|depmod|signed module'):
                assess_history('unpack-recovery', steps)
        for text in (failure('inventory', 1, 'unexpected'), '\n'.join([json.dumps(report)]*2)):
            steps[1]['diagnosticTail'] = text
            with self.assertRaisesRegex(ValueError, 'index'):
                assess_history('unpack-recovery', steps)

    def test_external_admission(self):
        import package_lifecycle_linux as life
        from package_upgrade_linux import admit
        state = installed_snapshot()
        permit = dict(coverage.PREFLIGHT, status='permitted', transition='upgrade', routeSelected=False)
        refused = dict(coverage.PREFLIGHT, status='refused',
                       error='downgrade requires explicit owning removal and reinstall')
        with tempfile.TemporaryDirectory() as tmp, patch.object(life, 'STEPS', []):
            path = put(Path(tmp), 'candidate.deb')
            def run(stage, cmd, expected):
                self.assertEqual(cmd[-1], path)
                self.assertEqual(expected, int(stage == 'refuse-downgrade'))
                life.STEPS.append(step(stage, cmd, state, state, expected, text))
                if swap:
                    path.write_bytes(b'changed')
            with patch.object(life, 'run', run):
                swap = False
                for transition in ('install', 'same', 'replace', 'upgrade', None):
                    text = json.dumps(dict(permit, transition=transition) if transition else refused)
                    admit(life, path.parent, path, transition)
                for text in ('', json.dumps(refused), json.dumps(dict(permit, transition='same')),
                             json.dumps(permit)+'\n'+json.dumps(refused)):
                    with self.assertRaises(ValueError):
                        admit(life, path.parent, path, 'upgrade')
                swap, text = True, json.dumps(permit)
                with self.assertRaisesRegex(ValueError, 'admitted package changed'):
                    admit(life, path.parent, path, 'upgrade')

    def test_dependency_identity_before_removal(self):
        import package_lifecycle_linux as life
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp, patch.object(life, 'run', side_effect=AssertionError('remove')) as run:
            path = put(Path(tmp), 'zstd.deb')
            link = path.with_suffix('.link')
            link.symlink_to(path)
            for bad in (link, path.with_suffix('.missing')):
                with self.assertRaisesRegex(ValueError, 'repair archive'):
                    life.dependency_recovery(bad)
            name = 'zstd 1.2-3 arm64'
            for code, archived in [(1, name), (0, ''), (0, 'zstd 1.2-4 arm64'), (0, 'other 1.2-3 arm64'),
                                   (0, 'zstd 1.2-3 armhf'), (0, name)]:
                with patch.object(life, 'raw', side_effect=[
                        SimpleNamespace(returncode=0, stdout='installed '+name),
                        SimpleNamespace(returncode=code, stdout=archived)]):
                    if code or archived != name:
                        with self.assertRaisesRegex(ValueError, 'dependency archive'):
                            life.dependency_recovery(path)
                        run.assert_not_called()
                    else:
                        with self.assertRaisesRegex(AssertionError, 'remove'):
                            life.dependency_recovery(path)
                        run.assert_called_once_with('remove-test-dependency', ['dpkg', '--remove', 'zstd'])

    def test_recovery(self):
        import package_lifecycle_linux as life
        import package_upgrade_linux as upgrade
        from version_identity import parse, debian_version
        core = parse(VERSION)[0]
        successor = f'{core[0]}.{core[1]}.{core[2]+1}'
        revision = debian_version(successor, DEBIAN.rsplit('-', 1)[1])
        new = installed_snapshot(successor, revision)
        old = installed_snapshot(life.FIXTURE['version'], life.FIXTURE['debianVersion'])
        def added(state):
            return dict(state, packageManager='iF'+state['packageManager'][2:], modules=[],
                        dkms=state['dkms'].split(',')[0]+': added')
        failed = added(new)
        def run(stage, command, expected=0):
            calls.append(stage)
            if expected:
                point = marker.read_text()
                self.assertEqual(point, 'remove' if stage.startswith('failed-owning') else 'build')
                if skip != point:
                    marker.unlink()
                life.STEPS.append(dict(before=old))
            return states[stage]

        with tempfile.TemporaryDirectory() as tmp, patch.object(life, 'STEPS', []), patch.object(
                life, 'run', run), patch.object(life, 'cleanup', lambda *args: calls.append('cleanup')):
            marker = Path(tmp)/'marker'
            with patch.object(life, 'MARKER', marker):
                for skip, change, retry in [('', {}, new), ('build', {}, new), ('', {}, old),
                        *(('', change, new) for change in (dict(dkms=''), dict(sourceTrees=old['sourceTrees']),
                          dict(packageManager='iF  '+revision+'0'), dict(modules=new['modules']),
                          dict(dkms=new['dkms'].splitlines()[0].replace('installed', 'built')),
                          dict(packageQueryExit=1), dict(dkmsExit=1)))]:
                    states = {'interrupted-upgrade': dict(failed, **change), 'retry-upgrade-configure': retry}
                    calls = []
                    if skip or change or retry is old:
                        with self.assertRaisesRegex(ValueError, 'injection point|wrong failure state|incorrect configured'):
                            upgrade.recover(life, 'B.deb', successor, revision)
                    else:
                        upgrade.recover(life, 'B.deb', successor, revision)
                    self.assertEqual(calls, list(states)[:1 if skip or change else 2])
                    if skip:
                        self.assertEqual(marker.read_text(), skip)
                        marker.unlink()
                states = {'failed-rollback': added(old), 'retry-exact-rollback-configure': old,
                          'failed-owning-predecessor-removal': dict(old, packageManager='pi  '+life.FIXTURE['debianVersion']),
                          'successor-clean-install': installed_snapshot()}
                for skip in ('build', 'remove', ''):
                    calls = []
                    if skip:
                        with self.assertRaisesRegex(ValueError, 'injection point'):
                            life.rollback()
                        self.assertEqual(calls, list(states)[:1 if skip == 'build' else 3])
                        self.assertEqual(marker.read_text(), skip)
                        marker.unlink()
                    else:
                        life.rollback()
                        self.assertEqual(calls, list(states)[:3]+['cleanup', 'successor-clean-install', 'cleanup'])

    def check_history(self, scenario, steps, mutations=()):
        rows = assess_history(scenario, steps)
        for i, step in enumerate(steps):
            for defect in ('command', 'exit', 'omit', 'duplicate', 'order'):
                changed = json.loads(json.dumps(steps))
                if defect == 'command': changed[i]['command'][-1] = 'foreign'
                if defect == 'exit': changed[i]['exitStatus'] ^= 1
                if defect == 'omit': changed.pop(i)
                if defect == 'duplicate': changed.insert(i, step)
                if defect == 'order': changed[i-1], changed[i] = changed[i], changed[i-1]
                with self.subTest(stage=step['stage'], defect=defect), self.assertRaises(ValueError):
                    assess_history(scenario, changed)
        for index, mutation in enumerate(mutations):
            changed = json.loads(json.dumps(steps))
            mutation(changed)
            with self.subTest(scenario=scenario, mutation=index), self.assertRaises(ValueError):
                assess_history(scenario, changed)
        return rows

    def test_upgrade_admission(self):
        import copy
        fixture = coverage.fixture_identity()
        old = installed_snapshot(fixture['version'], fixture['debianVersion'])
        new = installed_snapshot()
        absent = dict(modules=[], dkms='', dkmsExit=0, sourceTrees=[], packageQueryExit=1,
                      packageManager='dpkg-query: no packages found matching rp1-gpclk-dkms')
        partial = dict(old, packageManager='iF  '+fixture['debianVersion'], modules=[],
                       dkms='rp1-gpclk-dkms/'+fixture['version']+': added')
        failed = dict(old, packageManager='pi  '+fixture['debianVersion'])
        purge = ['dpkg', '--purge', coverage.PACKAGE]
        original = ['dpkg', '-i', '/predecessor/rp1-gpclk-dkms_'+fixture['debianVersion']+'_all.deb']
        report = dict(contract='rp1-gpclk-package-preflight-v1', operation='unpack', executionAuthorized=False)
        refusal = dict(report, status='refused',
                       error='foreign package descendant preserved: /usr/lib/rp1-gpclk-dkms/overlays/foreign.dtbo')
        permit = dict(report, status='permitted', transition='upgrade', routeSelected=False)
        steps = [
            step('version-fixture-install', original, absent, old),
            step('extract-incoming-upgrade', ['dpkg-deb', '-x', str(coverage.ARCHIVE), str(coverage.INCOMING/'root')], old, old),
            step('refuse-incoming-upgrade', coverage.GUARD, old, old, 1, json.dumps(refusal)),
            step('admit-incoming-upgrade', coverage.GUARD, old, old, 0, json.dumps(permit)),
            step('passive-version-upgrade', ['dpkg', '-i', str(coverage.ARCHIVE)], old, new),
            step('refuse-direct-downgrade-before-dpkg', ['sh', '/tmp/old-control/preinst', 'upgrade', DEBIAN], new, new, 1),
            step('rollback-remove-successor', purge, new, absent),
            step('failed-rollback', original, absent, partial, 1),
            step('retry-exact-rollback-configure', ['dpkg', '--configure', coverage.PACKAGE], partial, old),
            step('failed-owning-predecessor-removal', purge, old, failed, 1),
            step('final-predecessor-cleanup', purge, failed, absent),
            step('successor-clean-install', ['dpkg', '-i', '/candidate/'+coverage.DEB], absent, new),
            step('purge', purge, new, absent)]
        def assess(sequence):
            rows = assess_history('predecessor', sequence)
            self.assertEqual([r['caseId'] for r in rows], ['17', '18', '19', '56', '57', '58', '66', '67'])
            return rows[0]['stepIndices']
        self.assertEqual(assess(steps), [1, 2, 3, 4])
        for i, allowed in ((9, False), (11, True)):
            sequence = json.loads(json.dumps(steps))
            for snapshot in (sequence[i]['after'], sequence[i+1]['before']):
                snapshot['modules'][0].update(installedFileSha256='b'*64, decompressedElfSha256='b'*64)
            if allowed:
                assess(sequence)
            else:
                with self.assertRaises(ValueError):
                    assess(sequence)
        for index, other in ((0, new), (4, old)):
            state = steps[index]['after']
            first, second = state['dkms'].splitlines()
            for lines in ((first,), (first, first), (first, second, first), (first, other['dkms'].splitlines()[1]),
                          (first, second.replace('aarch64', 'x86_64')), (first, second.replace('rp1-gpclk-dkms', 'other')),
                          (first, second.replace('installed', 'built')), (first, second+'-weak'),
                          (first, second+' (Differences between built and installed modules)'),
                          (first, second, 'rp1-gpclk-dkms/9.9.9: added')):
                sequence = copy.deepcopy(steps)
                sequence[index]['after']['dkms'] = '\n'.join(lines)
                with self.subTest(index=index, lines=lines), self.assertRaises(ValueError):
                    assess(sequence)
            for change in (dict(sourceTrees=[]), dict(sourceTrees=other['sourceTrees']),
                           dict(sourceTrees=state['sourceTrees']+other['sourceTrees']),
                           dict(packageManager=other['packageManager']), dict(dkmsExit=1), dict(packageQueryExit=1)):
                sequence = copy.deepcopy(steps)
                sequence[index]['after'].update(change)
                with self.subTest(index=index, change=change), self.assertRaises(ValueError):
                    assess(sequence)
            for change in (dict(vermagic='other SMP'), dict(version='9.9.9'), dict(controllerInterlock='0'),
                           dict(depends=''), dict(aliases='foreign'), dict(path=state['modules'][1]['path'])):
                sequence = copy.deepcopy(steps)
                sequence[index]['after']['modules'][0].update(change)
                with self.subTest(index=index, change=change), self.assertRaises(ValueError):
                    assess(sequence)
        new['dkms'] = '\n'.join(reversed(new['dkms'].splitlines()))
        old['modules'][0]['path'] += '.xz'
        self.assertEqual(assess(steps), [1, 2, 3, 4])
        self.check_history('predecessor', steps)
        for key in ('path', 'installedFileSha256'):
            sequence = copy.deepcopy(steps)
            del sequence[0]['after']['modules'][0][key]
            with self.assertRaises(ValueError):
                assess(sequence)
        for index, change in ((2, dict(after=absent)), (2, dict(diagnosticTail='{}')), (3, dict(after=new)),
                              (3, dict(diagnosticTail=json.dumps(dict(permit, transition='same')))),
                              (3, dict(diagnosticTail=json.dumps(dict(permit, error='conflict')))),
                              (4, dict(before=new)), (9, dict(command=purge+['other'])), (11, dict(command=original)),
                              (12, dict(after=dict(absent, packageManager='iF  '+DEBIAN, packageQueryExit=0)))):
            sequence = copy.deepcopy(steps)
            sequence[index].update(change)
            with self.assertRaises(ValueError):
                assess(sequence)

    def test_ordered_transitions(self):
        gone = dict(modules=[], dkms='', dkmsExit=0, sourceTrees=[], packageQueryExit=1,
                    packageManager='dpkg-query: no packages found matching rp1-gpclk-dkms')
        removed = dict(gone, packageManager='rc  '+DEBIAN, packageQueryExit=0)
        full = installed_snapshot()
        one = installed_snapshot(kernels=coverage.KERNELS[:1])
        package = coverage.PACKAGE
        install = ['dpkg', '-i', '/candidate/'+coverage.DEB]
        purge = ['dpkg', '--purge', package]
        auto = ['dkms', 'autoinstall', '-k', coverage.KERNELS[1]]
        clean = [
            step('extract-incoming-control', ['dpkg-deb', '-e', install[-1], '/tmp/incoming-control'], gone, gone),
            step('isolated-incoming-preflight', ['env', 'PYTHONPATH=/tmp/foreign-python', 'sh', '-c',
                 'cd /tmp/foreign-python && exec /tmp/incoming-control/preinst install'], gone, gone),
            step('clean-install', install, gone, full),
            step('repeat-install', install, full, full),
            step('apt-reinstall', ['apt-get', '-o', 'Acquire::Retries=0', '--reinstall', '-y', 'install', install[-1]], full, full),
            step('missing-module-reinstall', install, dict(full, modules=full['modules'][1:]), full),
            step('remove', ['dpkg', '--remove', package], full, removed),
            step('purge', purge, removed, gone),
            step('reinstall-after-removal', install, gone, full),
            step('final-purge', purge, full, gone)]
        multi = [
            step('install-nonrunning-kernel', install, gone, one),
            step('one-kernel-purge', purge, one, gone, 0,
                 json.dumps(completion('remove', kernels=coverage.KERNELS[:1]))),
            step('reinstall-one-kernel', install, gone, one),
            step('new-kernel-autoinstall', auto, one, full),
            step('exact-autoinstall-noop', auto, full, full),
            step('kernel-removal', ['dkms', 'remove', '-m', package, '-v', VERSION, '-k', coverage.KERNELS[1]], full, one),
            step('kernel-readdition', auto, one, full),
            step('purge', purge, full, gone)]
        held = dict(full, packageManager='iF  '+DEBIAN, modules=[], dkms=f'{package}/{VERSION}: added')
        lock = 'dpkg: error: dpkg frontend lock was locked by '
        contention = [step('initial-install', install, gone, full),
            step('refuse-concurrent-same-version', install, held, held, 2, lock+'another process'), multi[-1]]
        assess_history('package-lock', contention)
        contention[1]['diagnosticTail'] = lock+'/usr/bin/dpkg process with pid 2449'
        self.check_history('package-lock', contention, [
            lambda s, msg=msg: s[1].update(diagnosticTail=msg) for msg in (
                'clock failed', 'dpkg: error: cannot access archive /tmp/lock: No such file or directory',
                lock+'/tmp/dpkg process with pid 2449', lock+'/usr/bin/dpkg process with pid 0')])

        unpacked = dict(full, packageManager='iU  '+DEBIAN, modules=[], dkms='')
        permit = json.dumps(dict(coverage.PREFLIGHT, status='permitted', transition='install', routeSelected=False))
        refusal = json.dumps(dict(coverage.PREFLIGHT, status='refused', error='foreign overlay'))
        wrong = json.dumps(dict(json.loads(refusal), operation='configure'))
        for prefix in (permit, refusal, wrong, permit+'\n'+refusal):
            clean[2]['diagnosticTail'] = prefix+'\n'+json.dumps(completion())
            if prefix == permit:
                assess_history('clean-cycle', clean)
            else:
                with self.assertRaisesRegex(ValueError, 'unpack'):
                    assess_history('clean-cycle', clean)
        clean[2]['diagnosticTail'] = ''
        probe = dict(json.loads(refusal), operation='installed', error='module missing; native DKMS repair required')
        same = dict(json.loads(permit), transition='same')
        clean[5]['diagnosticTail'] = '\n'.join(map(json.dumps, [same, probe, completion()]))
        assess_history('clean-cycle', clean)
        self.check_history('dependency-recovery', [
            step('remove-test-dependency', ['dpkg', '--remove', 'zstd'], gone, gone),
            step('dependency-configure-refusal', install, gone, unpacked, 1, ' '+package+' depends on zstd; however:'),
            step('restore-exact-dependency', ['dpkg', '-i', '/opt/lifecycle-inputs/zstd.deb'], unpacked, unpacked),
            step('retry-after-dependency-repair', ['dpkg', '--configure', package], unpacked, full), multi[-1]],
            [lambda s: s[1].update(diagnosticTail=refusal+'\n'+s[1]['diagnosticTail']),
             lambda s: s[1].update(diagnosticTail='other depends on zstd; however:'),
             lambda s: s[1].update(diagnosticTail=package+' depends on zstd-extra; however:'),
             lambda s: s[2]['command'].__setitem__(-1, '/opt/lifecycle-inputs/other.deb')])

        def propagate(i, **fields):
            def mutate(steps):
                for obs in (steps[i]['after'], steps[i+1]['before']):
                    obs.update(fields)
            return mutate

        def drift(i, *fields):
            def mutate(steps):
                for obs in (steps[i]['after'], steps[i+1]['before']):
                    obs['modules'][0].update(dict.fromkeys(fields, 'b'*64))
            return mutate

        error = ('\nError! Could not locate dkms.conf file.\nFile: '
                 f'/var/lib/dkms/{package}/{VERSION}/source/dkms.conf does not exist.\n')
        missing = dict(full, dkms='\n'.join(line+error for line in full['dkms'].splitlines()).strip())
        repairs = [step('initial-install', install, gone, full),
                   step('repair-missing-package_preflight.py', install, full, full),
                   step('repair-missing-dkms.conf', install, missing, full), multi[-1]]
        assess_history('missing-payload', repairs)
        helper = ("/usr/bin/python3: can't open file '/usr/libexec/rp1-gpclk-dkms/package_preflight.py': "
                  "[Errno 2] No such file or directory")
        damaged = '\n\n'.join(line+helper for line in full['dkms'].splitlines())
        repairs[1]['before'] = dict(full, dkms=damaged)
        self.check_history('missing-payload', repairs, [
            lambda s: s[1]['before'].update(dkms=damaged.replace(helper, '', 1)),
            lambda s: s[1]['before'].update(dkms=damaged.replace('package_preflight', 'other')),
            lambda s: s[1]['before'].update(dkms=missing['dkms']),
            lambda s: s[1]['before'].update(dkms=damaged.replace('installed', 'built')),
            lambda s: s[2]['before'].update(dkms=missing['dkms'].replace('installed', 'built')),
            lambda s: s[2]['before'].update(dkms=missing['dkms'].replace('dkms.conf', 'other'))])

        wrong = 'ii  9.9.9-1'
        hashes = ('installedFileSha256', 'decompressedElfSha256')
        self.check_history('clean-cycle', clean, [
            lambda s: s.insert(6, s.pop(8)), lambda s: s[3]['before'].update(packageManager=wrong),
            propagate(2, packageManager=wrong), drift(3, *hashes), propagate(7, **removed),
            lambda s: s[5]['before']['modules'].__setitem__(1, s[5]['before']['modules'][0]),
            lambda s: s[5]['before'].update(modules=full['modules'][:-1]),
            lambda s: s[5]['before'].update(dkms=''), lambda s: s[4]['after'].update(bootSha256='0'*64)])
        damaged = clean[5]['before']
        damaged['dkms'] = damaged['dkms'].replace('installed\n', 'installed (Differences between built and installed modules)\n')
        assess_history('clean-cycle', clean)
        multi[4]['after'] = dict(full, dkms='\n'.join(reversed(full['dkms'].splitlines())))
        self.check_history('multi-kernel', multi, [
            lambda s: s.insert(3, s.pop(5)), propagate(1, **removed), propagate(2, **full),
            *(drift(i, *keys) for i in (3, 4, 5, 6) for keys in (hashes[:1], hashes[1:], hashes))])
        failed = dict(full, modules=[], dkms='', packageManager='ri  '+DEBIAN)
        remove = ['dpkg', '--remove', package]
        retry = [step('install-before-remove-fault', install, gone, full),
                 step('injected-remove-depmod', remove, full, failed, 1, failure('depmod', 64,
                      f'injected depmod failure (exit 64): -a {coverage.KERNELS[0]}\n',
                      command=['/usr/sbin/depmod', '-a', coverage.KERNELS[0]])),
                 step('retry-remove', remove, failed, removed, 0, json.dumps(completion('remove'))),
                 step('purge', purge, removed, gone)]
        self.check_history('fault-remove-depmod', retry, [lambda s: s[1].update(diagnosticTail='')])
        unpacked = dict(full, modules=[], dkms='', packageManager='iU  '+DEBIAN)
        unpack = [step('interrupted-before-configure', ['dpkg', '--unpack', install[-1]], gone, unpacked),
                  step('recover-configure', ['dpkg', '--configure', package], unpacked, full), multi[-1]]
        for field, value in (('vermagic', full['modules'][1]['vermagic']+'\nextra'), ('signatureKey', 'x\ny'),
                ('depends', '\nextra'), ('aliases', 'of:N*T*Cwsprrypi,rp1-gpclk-dkms-v1'),
                ('depends', 'rp1_gpclk_dkms'), ('controllerInterlock', '1'), ('signer', 'a\0b'),
                ('signer', 'a'*65536), ('signatureKey', 'x\vy'), ('signatureKey', 'x\u2028y')):
            changed = json.loads(json.dumps(unpack))
            for obs in (changed[1]['after'], changed[2]['before']):
                obs['modules'][1][field] = value
            with self.assertRaisesRegex(ValueError, 'unsafe observation|wrong result'):
                assess_history('unpack-recovery', changed)
        self.assertEqual(self.check_history('unpack-recovery', unpack, [
            propagate(0, **gone), propagate(1, **gone), propagate(0, packageManager='iF  '+DEBIAN),
            propagate(0, sourceTrees=[]), propagate(0, dkms=full['dkms']), propagate(0, modules=full['modules'])]), [])
        headers = [step('extract-build-inputs', ['dpkg-deb', '-x', install[-1], '/tmp/profile-payload'], gone, gone)]
        for k in coverage.KERNELS:
            for profile in ('0', '1'):
                directory = '/tmp/profile-'+k+'-'+profile
                headers.append(step('build-'+k+'-'+profile, ['make', '-C', directory, 'KERNEL_BUILD=/lib/modules/'+k+'/build',
                                    'RP1_RUNTIME_CONTROLLER='+profile], gone, gone))
                for module in ['rp1_gpclk_dkms']+(['rp1_route_controller'] if profile == '1' else []):
                    headers.append(step('validate-'+k+'-'+module+'-'+profile, ['python3', '/source/tests/check_built_module.py',
                                        directory+'/'+module+'.ko', '--kernel-release', k], gone, gone))
        self.assertEqual(self.check_history('header-profiles', headers, [
            lambda s: s[-1]['command'].__setitem__(-1, coverage.KERNELS[0]),
            lambda s: s[1]['command'].__setitem__(2, '/other')]), [])

        signed = [step('build-foreign-fixture-'+k, ['make', '-C', '/lib/modules/'+k+'/build',
                        'M=/tmp/foreign-module-'+k, 'modules'], gone, gone) for k in coverage.KERNELS]
        for ext in ('', '.gz', '.xz', '.zst'):
            build = installed_snapshot()
            for m in build['modules']:
                m.update(path=m['path']+ext, signer='Disposable-lifecycle-test', signatureAlgorithm='PKCS#7',
                         signatureKey='01:23', signatureHash='sha256', installedFileSha256=('c' if ext else 'a')*64)
            if ext == '.gz':
                signed.append(step('compression-capabilities', ['modinfo', '--version'], gone, gone,
                                   0, 'kmod version 34.2\n+ZSTD +XZ +ZLIB +OPENSSL'))
            signed.append(step('signed-install-.ko'+ext, install, gone, build, 0, json.dumps(completion(modules=build['modules']))))
            if not ext:
                broken = json.loads(json.dumps(build))
                broken['modules'][0].update(dict.fromkeys(hashes, 'd'*64))
                root = '/tmp/rp1-package-signature-fixt_123/'
                cms = failure('signature', 4, 'CMS Verification failure\nerror', command=['/usr/bin/openssl',
                    'cms', '-verify', '-binary', '-inform', 'DER', '-in', root+'signature.der', '-content',
                    root+'module.elf', '-certfile', root+'signer.pem', '-nointern', '-noverify', '-out', '/dev/null'])
                signed.append(step('refuse-corrupt-signature', ['python3', '-I',
                    '/usr/libexec/rp1-gpclk-dkms/package_indices.py'], broken, broken, 4, cms))
            signed.append(step('exact-dkms-noop-.ko'+ext, ['dkms', 'install', '-m', package, '-v', VERSION,
                               '-k', coverage.KERNELS[0]], build, build))
            signed.append(step('remove-.ko'+ext, purge, build, gone))
        report = json.loads(signed[2]['diagnosticTail'])
        changed = json.loads(json.dumps(signed))
        other = json.loads(changed[10]['diagnosticTail'])
        for sig in other['signatures']:
            sig['certificateSha256'] = 'e'*64
        changed[10]['diagnosticTail'] = json.dumps(other)
        with self.assertRaisesRegex(ValueError, 'certificate changed'):
            assess_history('compression-signing', changed)
        for change in (dict(signatures=[]), dict(signatures=[dict(report['signatures'][0], certificateSha256='e'*64),
                                                           *report['signatures'][1:]])):
            changed = json.loads(json.dumps(signed))
            changed[2]['diagnosticTail'] = json.dumps(dict(report, **change))
            with self.assertRaisesRegex(ValueError, 'signed modules|signature verification'):
                assess_history('compression-signing', changed)

        def blank_key(steps):
            for item in steps:
                for side in ('before', 'after'):
                    for module in item[side]['modules']:
                        module['signatureKey'] = ' '

        self.check_failure('compression-signing', signed, 3, cms)
        rows = self.check_history('compression-signing', signed, [
            blank_key, lambda s: s[3].update(diagnosticTail='notcms verification failures'),
            lambda s: s[3].update(diagnosticTail=''), lambda s: s[3].update(before=s[2]['after'], after=s[2]['after']),
            lambda s: s[8]['after']['modules'][0].update(signer=''),
            lambda s: [x['modules'][0].update(signer='') for x in (s[8]['after'], s[9]['before'])],
            *(drift(i, *keys) for i in (4, 8, 11, 14) for keys in (hashes[:1], hashes[1:], hashes)),
            lambda s: s[15].update(after=removed), *(propagate(i, **removed) for i in (5, 9, 12))])
        self.assertEqual([r['stepIndices'] for r in rows], [[5, 9, 12, 15]]*2)
        report = dict(contract='rp1-gpclk-package-preflight-v1', operation='unpack', executionAuthorized=False,
                      status='refused', error='native kmod lacks required compression support: +ZLIB')
        query = dict(signed[6], diagnosticTail=signed[6]['diagnosticTail'].replace('+ZLIB', '-ZLIB'))
        refusal = step('refuse-native-gzip-without-zlib', install, gone, gone, 1,
                       'dpkg: preparing unpack\n'+json.dumps(report)+'\ndpkg: error')
        unsupported = signed[:6]+[query, refusal]+signed[10:]
        self.check_failure('compression-signing', unsupported, 3, cms)
        rows = self.check_history('compression-signing', unsupported, [
            lambda s: s.__setitem__(6, signed[6]), lambda s: s[6].update(diagnosticTail=''),
            lambda s: s[6].update(diagnosticTail=query['diagnosticTail']+' +ZLIB'),
            lambda s: s[7].update(after=full),
            *(lambda s, text=text: s[7].update(diagnosticTail=text) for text in (
                'dpkg: error: cannot access archive: No such file or directory', json.dumps(dict(report, error='unrelated')),
                json.dumps(dict(report, executionAuthorized=True)), refusal['diagnosticTail']+'\n'+json.dumps(report)))])
        self.assertEqual([r['stepIndices'] for r in rows], [[5, 10, 13]]*2)

    def test_runner_evidence(self):
        stage = 'refuse-native-gzip-without-zlib'
        report = json.dumps(dict(contract='rp1-gpclk-package-preflight-v1', operation='unpack',
            executionAuthorized=False, status='refused', error='native kmod lacks required compression support: +ZLIB'))
        output = 'preparing\n'+report+'\n'+'x'*9000
        self.assertEqual(coverage.diagnostic_tail(stage, output), report)
        with self.assertRaises(ValueError): coverage.diagnostic_tail(stage, output+'\n'+report)
        with self.assertRaises(ValueError): coverage.diagnostic_tail('compression-capabilities', output)

    def test_native_states(self):
        removed = dict(modules=[], dkms='', dkmsExit=0, sourceTrees=[], packageQueryExit=0,
                       packageManager='rc  '+DEBIAN)
        self.assertTrue(coverage.state_is('absent', {}, removed))
        self.assertFalse(coverage.state_is('purged', {}, removed))
        for status in ('iF  '+DEBIAN, 'iU  '+DEBIAN, 'ii  '+DEBIAN, ''):
            self.assertFalse(coverage.state_is('absent', {}, dict(removed, packageManager=status)))
        self.assertFalse(coverage.state_is('absent', {}, dict(removed, packageQueryExit=2)))
        first, second = coverage.KERNELS
        self.assertTrue(coverage.state_is('one-kernel', {}, installed_snapshot(kernels=[first])))
        self.assertFalse(coverage.state_is('one-kernel', {}, installed_snapshot(kernels=[second])))
        revision = DEBIAN.rsplit('-', 1)[0]+'-2'
        self.assertTrue(coverage.state_is('absent', {}, dict(removed, packageManager='rc  '+revision), debian=revision))
        revised = installed_snapshot(debian=revision)
        self.assertTrue(coverage.state_is('installed', {}, revised, VERSION, revision))
        fixture = coverage.fixture_identity()
        old = installed_snapshot(fixture['version'], fixture['debianVersion'])
        self.assertTrue(coverage.state_is('version-fixture', {}, old))
        failed = dict(old, packageManager='pi  '+fixture['debianVersion'])
        self.assertTrue(coverage.state_is('version-fixture-remove-failed', old, failed))
        old.update(packageManager='iF  '+fixture['debianVersion'], modules=[],
                   dkms='rp1-gpclk-dkms/'+fixture['version']+': added')
        self.assertTrue(coverage.state_is('version-fixture-partial', {}, old))
        old.update(sourceTrees=revised['sourceTrees'])
        self.assertFalse(coverage.state_is('version-fixture-partial', {}, old))
        failed = dict(installed_snapshot(), packageManager='iF  '+DEBIAN, modules=[])
        for name, status in [('failed-add', ''), ('failed-build', ': added'), ('failed-install', f', {first}, aarch64: built')]:
            failed['dkms'] = 'rp1-gpclk-dkms/'+VERSION+status if status else ''
            self.assertTrue(coverage.state_is(name, {}, failed))
            self.assertFalse(coverage.state_is(name, {}, dict(failed, dkms='other/1: added')))

    def test_independent_preinstall_vector_and_adversaries(self):
        absent = dict(packageManager='in', packageQueryExit=0, modules=[], dkms='', dkmsExit=0, sourceTrees=[])
        full = installed_snapshot()
        install = ['dpkg', '-i', '/candidate/'+coverage.DEB]
        steps = [step('interrupted-preinstall', install, absent, absent, 1, 'injected preinstall Python boundary failure'),
                 step('retry-preinstall', install, absent, full),
                 step('purge', ['dpkg', '--purge', coverage.PACKAGE], full, absent)]
        rows = self.check_history('fault-preinstall', steps, [
            lambda s: s[1]['after'].update(modules=[]), lambda s: s[0]['before'].update(modules=[{}])])
        self.assertEqual([r['caseId'] for r in rows], ['34', '35'])
        with self.assertRaises(ValueError): assess_history('fault-inventory', steps)


class ProcessTests(unittest.TestCase):
    def test_engine_observation_and_ownership(self):
        cid, run, scenario = 'c'*64, 'd'*32, 'clean-cycle'
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)/'owned.cid'
            for fault in ('absent', 'normal', 'rm-race', 'daemon', 'foreign', 'stale', 'remains', 'symlink'):
                with self.subTest(fault=fault):
                    path.unlink(missing_ok=True)
                    if fault == 'symlink': path.symlink_to(Path(name)/'unknown')
                    else: path.write_text(('e'*64 if fault == 'stale' else cid)+'\n')
                    remaining = fault != 'absent'
                    removed = []
                    def docker(args):
                        nonlocal remaining
                        if fault == 'daemon': raise ValueError('daemon unavailable')
                        if args[0] == 'ps': return cid+'\n' if remaining else ''
                        if args[0] == 'inspect':
                            return json.dumps([{'Id': cid, 'Image': IMAGE,
                                'Config': {'Labels': {processes.RUN_LABEL: 'other' if fault == 'foreign' else run,
                                    processes.SCENARIO_LABEL: scenario}}}])
                        self.assertEqual(args, ['rm', '-f', cid])
                        removed.append(cid)
                        remaining = fault == 'remains'
                        if fault == 'rm-race': raise ValueError('already removed')
                        return ''
                    with patch.object(processes, 'docker', side_effect=docker):
                        outcome = processes.cleanup_owned(path, run, scenario, IMAGE)
                    self.assertEqual(outcome['status'], 'absent' if fault in ('absent', 'normal', 'rm-race') else 'unresolved')
                    if fault in ('foreign', 'stale', 'symlink', 'daemon'): self.assertFalse(removed)
                    if fault == 'rm-race': self.assertTrue(outcome['diagnostics'])

    def test_real_process_reaped_on_failure_with_bounded_file_output(self):
        import time
        import subprocess
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            ready = root/'ready'
            code = ("import pathlib, signal, sys; sys.stdout.write('x'*100000); sys.stdout.flush(); "
                    "pathlib.Path(sys.argv[1]).touch(); signal.pause()")
            with (root/'output').open('w') as stream:
                with self.assertRaisesRegex(RuntimeError, 'initiating failure'):
                    with processes.owned_process([sys.executable, '-c', code, str(ready)], stream) as child:
                        deadline = time.monotonic()+30
                        while not ready.exists():
                            self.assertIsNone(child.poll())
                            if time.monotonic() >= deadline: self.fail('child readiness watchdog')
                            time.sleep(0.01)
                        raise RuntimeError('initiating failure')
                self.assertIsNotNone(child.poll())
                self.assertFalse(processes.group_exists(child.pid))
            self.assertEqual((root/'output').stat().st_size, 100000)
            with (root/'output').open('w') as stream:
                outcome = processes.run_owned([sys.executable, '-c', 'raise SystemExit(7)'], stream, timeout=30)
                self.assertEqual(outcome.returncode, 7)

    def test_output_and_overall_deadline_are_failure_guards(self):
        import contextlib
        import subprocess
        with tempfile.TemporaryFile() as stream:
            stream.write(b'x'*100)
            stream.flush()
            with self.assertRaisesRegex(ValueError, 'byte budget'):
                processes.run_owned([sys.executable, '-c', 'pass'], stream, 30, output_limit=10)
        class Child:
            def wait(self, timeout):
                raise subprocess.TimeoutExpired(['progressing-child'], timeout)
        with tempfile.TemporaryFile() as stream, \
                patch.object(processes, 'owned_process', return_value=contextlib.nullcontext(Child())), \
                patch.object(processes.time, 'monotonic', side_effect=[0, 1, 2, 3, 6]):
            with self.assertRaises(subprocess.TimeoutExpired) as caught:
                processes.run_owned(['progressing-child'], stream, timeout=5)
            self.assertEqual(caught.exception.timeout, 5)

    def test_cancellation_is_deferred_only_for_cleanup(self):
        import signal
        with processes.cancellation_signals() as state:
            handler = signal.getsignal(signal.SIGTERM)
            state.deferred = True
            handler(signal.SIGTERM, None)
            self.assertTrue(state.requested)
            state.deferred = False
            with self.assertRaises(KeyboardInterrupt): handler(signal.SIGINT, None)


if __name__ == '__main__':
    __import__("nonempty_unittest").main()
