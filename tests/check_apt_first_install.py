# SPDX-License-Identifier: MIT
"""Hardware-free first-install boundaries. Never execute package or runtime commands."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import apt_first_install as first
from version_identity import DEBIAN, VERSION


class Admission(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name).resolve()/('first-'+'a'*32)
        self.state.mkdir(mode=0o700)
        self.provider = p = Mock()
        p.DEFAULT_RECORD = self.state/'owner'
        p.secure_state_dir.return_value = self.state
        p.removal_pending_path.return_value = self.state/'pending'
        p.retirement_proof.return_value = self.state/'retired'
        p.apt_ticket.return_value = None
        self.commit = 'c'*40
        manifest = dict(package=dict(sha256='archive'), debianVersion=DEBIAN, productVersion=VERSION)
        candidate = dict(channel='release', commit=self.commit, manifest=manifest,
                         packagePath=str(self.state/'driver.deb'), tag='v'+VERSION)
        p.load_plan.return_value = dict(client=first.CLIENT, resolved=candidate,
                                        decision=dict(install=True), dryRun=False)
        p.sha256_bytes.return_value = 'plan'
        p.sha256_file.return_value = 'archive'
        p.strict_json = json.loads
        p.RECORD_SCHEMA = 1
        p.REPOSITORY = 'RP1'
        p.atomic_json_new.side_effect = lambda path, value: path.write_text(json.dumps(value))
        p.load_ownership_record.side_effect = lambda path: (
            json.loads(path.read_bytes()) if path.is_file() and path.stat().st_size else None,
            None, None)
        def activate(args, runner):
            record = json.loads(args.record.read_bytes())
            record['runtime'] = {'binding':'test'}
            args.record.write_text(json.dumps(record))
        p.activate_runtime.side_effect = activate
        p.validate_recorded_module_artifacts.return_value = p.module_artifacts.return_value = [
            dict(path='/lib/modules/kernel/module.ko')]
        self.runner = Mock()
        self.runner.run.side_effect = self.query

    def query(self, cmd):
        if cmd[0] == 'dpkg-query':
            return SimpleNamespace(stdout='install ok installed '+DEBIAN)
        self.assertEqual(cmd[0], 'modinfo')
        return SimpleNamespace(stdout={'version':VERSION, 'vermagic':'kernel SMP'}[cmd[2]])

    def invoke(self, action):
        args = SimpleNamespace(action=action, state=self.state, plan='plan', archive='archive')
        first.first_install(self.provider, args, self.runner, self.commit)

    def test_client_cannot_substitute_source_before_import(self):
        plan = json.dumps({'resolved':{'commit':self.commit}}, separators=(',', ':'))
        digest = hashlib.sha256(plan.encode()).hexdigest()
        (self.state/'plan.json').write_text(plan)
        (self.state/'client.json').write_text(json.dumps({'commit':'d'*40, 'planSha256':digest}))
        original = Path.stat
        def stat(path, *args, **kwargs):
            if path in (self.state, self.state.parent):
                return SimpleNamespace(st_uid=0, st_mode=0o40700)
            return original(path, *args, **kwargs)
        with patch.object(first, 'ROOT', self.state.parent), patch.object(Path, 'stat', stat), \
                patch.object(first.subprocess, 'check_output') as git:
            with self.assertRaisesRegex(ValueError, 'unbound'):
                first.verified_source(self.state, digest)
            git.assert_not_called()

    def test_first_install(self):
        self.invoke('admit')
        self.provider.verify_provider_absent.assert_called_once()
        self.provider.activate_runtime.assert_not_called()
        self.invoke('accept')
        self.provider.activate_runtime.assert_called_once()
        self.provider.publish_facade.assert_called_once()
        self.assertEqual(json.loads(self.provider.DEFAULT_RECORD.read_bytes())['output'], 'disabled')

    def test_retry_requires_same_inventory_and_neutral_receipt(self):
        self.invoke('admit')
        self.invoke('accept')
        p = self.provider
        current = json.loads(p.DEFAULT_RECORD.read_bytes())
        p.validate_resumable_neutral_activation.return_value = current['runtime']
        self.invoke('accept')
        p.activate_runtime.assert_called_once()
        p.validate_resumable_neutral_activation.return_value = {}
        with self.assertRaisesRegex(ValueError, 'neutral'):
            self.invoke('accept')
        p.module_artifacts.return_value = []
        with self.assertRaisesRegex(ValueError, 'inventory'):
            self.invoke('accept')

    def test_completed_request_cannot_reactivate_retired_runtime(self):
        self.invoke('admit')
        self.invoke('accept')
        p = self.provider
        p.DEFAULT_RECORD.write_bytes((self.state/'first-receipt.json').read_bytes())
        with self.assertRaisesRegex(ValueError, 'retired'):
            self.invoke('accept')
        p.activate_runtime.assert_called_once()

    def test_missing_or_changed_witness(self):
        with self.assertRaises(FileNotFoundError):
            self.invoke('accept')
        (self.state/'first-install.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'witness'):
            self.invoke('accept')
        self.provider.activate_runtime.assert_not_called()

    def test_refuse_foreign_owner(self):
        self.invoke('admit')
        self.provider.DEFAULT_RECORD.touch()
        with self.assertRaisesRegex(ValueError, 'foreign'):
            self.invoke('accept')
        self.provider.activate_runtime.assert_not_called()

    def test_wrong_module(self):
        self.invoke('admit')
        self.runner.run.side_effect = lambda cmd: self.query(cmd) if cmd[0]=='dpkg-query' else SimpleNamespace(stdout='wrong')
        with self.assertRaisesRegex(ValueError, 'module'):
            self.invoke('accept')
        self.provider.activate_runtime.assert_not_called()

    def test_refuse_drift(self):
        self.provider.apt_ticket.return_value = {}
        with self.assertRaisesRegex(ValueError, 'pending'):
            self.invoke('admit')
        self.provider.sha256_file.return_value = 'other'
        with self.assertRaisesRegex(ValueError, 'archive'):
            self.invoke('admit')
        self.provider.load_plan.return_value['recordSha256'] = 'existing'
        with self.assertRaisesRegex(ValueError, 'plan'):
            self.invoke('admit')
        self.provider.verify_provider_absent.assert_not_called()


if __name__ == '__main__':
    if sys.argv[1:] == ['--release-gate']:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(Admission)
        result = unittest.TextTestRunner().run(suite)
        if (not result.wasSuccessful() or result.testsRun < 8 or result.skipped
                or result.expectedFailures):
            raise SystemExit(1)
        print('APT first install PASS')
    else:
        __import__("nonempty_unittest").main()
