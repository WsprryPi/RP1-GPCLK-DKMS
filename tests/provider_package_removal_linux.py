#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Native provider removal through the real package guard in a disposable container.

Reuse the lifecycle harness's filesystem-only capabilities, exact package
inputs, representative kernel headers, and forbidden module/service operations.
Only the running-kernel identity is substituted; package validation, ownership,
directory retirement, preflight subprocesses, APT, dpkg, and DKMS all execute.
"""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, '/source/scripts')
sys.path.insert(0, '/source/tests')
import package_lifecycle_linux as lifecycle
import provider_lifecycle as provider
import version_identity


def fixture_manifest(candidate, fixture, package):
    policy = json.loads((Path(__file__).resolve().parents[1]/'release/lifecycle-version-fixture-v1.json').read_bytes())
    assert all(fixture[key] == value for key, value in policy.items())
    assert fixture['reproducible'] is True and fixture['sourceCommit'] == candidate['sourceCommit']
    assert package.name == fixture['package'] and provider.sha256_file(package) == fixture['packageSha256']
    version, native = fixture['version'], fixture['debianVersion']
    inventory = fixture['packageInventory']
    uapi = dict(candidate['uapi'], path=f'usr/src/{provider.PACKAGE_NAME}-{version}/include/uapi/linux/rp1_gpclk.h')
    manifest = dict(candidate, productVersion=version, debianVersion=native, releaseTag='v'+version,
                    package=dict(name=provider.PACKAGE_NAME, filename=version_identity.package_filename(native),
                                 sha256=fixture['packageSha256']),
                    packageInventory=inventory, uapi=uapi,
                    packageInventorySha256=provider.sha256_bytes(provider.canonical(inventory)))
    return provider.validate_manifest(manifest, tag='v'+version, tag_commit=fixture['sourceCommit'])


def fixture_guard(source, directory, fixture):
    # Reproduce the fixture's exact guard from the reviewed checkout. Never
    # substitute the successor's version header or execute an archive helper.
    builder = runpy.run_path(str(source/'scripts/build-lifecycle-version-fixture'))
    header = 'include/rp1_gpclk/version.h'
    rendered, _ = builder['render']({header: (0o644, (source/header).read_bytes())}, fixture)
    digests = {item['path']: item['sha256'] for item in fixture['packageInventory']}
    for name in ('package_preflight.py', 'version_identity.py', 'version.h'):
        payload = rendered[header][1] if name == 'version.h' else (source/'scripts'/name).read_bytes()
        assert provider.sha256_bytes(payload) == digests['usr/libexec/rp1-gpclk-dkms/'+name]
        (directory/name).write_bytes(payload)
    return directory/'package_preflight.py'


def main():
    output = Path('/results')
    assert output.is_dir() and not any(output.iterdir()), 'fresh external results required'
    lifecycle.setup()  # Checks container, capability, mount, network, and input identities.
    manifest = json.loads(Path('/candidate', provider.MANIFEST_NAME).read_text())
    record = provider.DEFAULT_RECORD
    record.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    assert not record.exists()
    directories = [Path(name) for name in sorted(provider.DIRECTORY_SCOPE)]
    assert all(not path.exists() for path in directories)
    with tempfile.TemporaryDirectory(prefix='rp1-real-removal-') as temporary:
        state = Path(temporary)
        source = state/'source'
        # The read-only Actions checkout belongs to the runner UID, while
        # this package-test container runs as root. Trust only this input Git
        # directory; the cloned checkout must still match the candidate commit.
        subprocess.run(['git', 'config', '--global', '--add', 'safe.directory',
                        '/source/.git'], check=True)
        subprocess.run(['git', 'clone', '--no-local', '/source', str(source)], check=True)
        subprocess.run(['git', '-C', str(source), 'remote', 'set-url', 'origin',
                        provider.REPOSITORY_URL], check=True)
        runner = provider.Runner()
        checkout = provider.validate_checkout(str(source), runner)
        assert checkout['commit'] == manifest['sourceCommit']
        package = state/manifest['package']['filename']
        shutil.copyfile(Path('/candidate')/package.name, package)
        package.chmod(0o600)
        resolved = {'channel':'release', 'tag':manifest['releaseTag'],
                    'commit':manifest['sourceCommit'], 'manifest':manifest,
                    'packagePath':str(package), 'checkout':checkout}
        provider.ACTIVE_CREATED_DIRECTORIES = [str(path) for path in directories]
        args = argparse.Namespace(remove='true', record=record, root=Path('/'))
        with mock.patch.object(provider.platform, 'release', return_value=lifecycle.KERNELS[0]):
            # Build a test-only receipt from the independently rebuilt passive
            # fixture. Both packages derive from this checkout, at distinct versions.
            previous_state = state/'previous'
            previous_state.mkdir(mode=0o700)
            fixture = json.loads((lifecycle.OLD.parent/'predecessor.json').read_bytes())
            previous_manifest = fixture_manifest(manifest, fixture, lifecycle.OLD)
            previous_version = previous_manifest['productVersion']
            previous_commit = previous_manifest['sourceCommit']
            transition = version_identity.transition(previous_version, previous_manifest['debianVersion'],
                manifest['productVersion'], manifest['debianVersion'])
            assert transition == 'upgrade'
            previous_package = previous_state/previous_manifest['package']['filename']
            shutil.copyfile(lifecycle.OLD, previous_package)
            previous_package.chmod(0o600)
            # The predecessor is a synthetic build, with no separate Git ref.
            # Seed its receipt only after native installation and verification.
            provider.validate_candidate_before_update(resolved, runner)
            provider.validate_package(previous_package, previous_manifest, runner)
            guard = fixture_guard(source, previous_state, fixture)
            provider.run_package_preflight(guard, 'unpack', runner, package=previous_package)
            runner.run(['apt-get', 'install', '--no-install-recommends', '-y', str(previous_package)],
                       passthrough=True)
            provider.verify_installed_release(Path('/'), previous_manifest, runner)
            artifacts = provider.validate_recorded_module_artifacts(provider.module_artifacts(Path('/')))
            provider.atomic_json_new(record, {
                'schema': provider.RECORD_SCHEMA, 'repository': provider.REPOSITORY,
                'owner': 'RP1-GPCLK-DKMS', 'client': provider.ACTIVE_CLIENT,
                'createdDirectories': provider.ACTIVE_CREATED_DIRECTORIES,
                'channel': 'release', 'installationMethod': 'debian-package',
                'tag': previous_manifest['releaseTag'], 'sourceCommit': previous_commit,
                'manifest': previous_manifest, 'moduleArtifacts': artifacts,
                'routeActivation': 'disabled', 'output': 'disabled', 'qualificationClaim': False})
            previous_receipt = record.read_bytes()
            previous_package.unlink()
            shutil.rmtree(previous_state)  # private, disposable guard inputs only
            assert not list(record.parent.glob('rp1-provider-migration.*'))
            provider.atomic_json(state/'plan.json', {
                'schema':provider.STATE_SCHEMA, 'providerRepository':provider.REPOSITORY,
                'dryRun':False, 'decision':{'install':True}, 'resolved':resolved,
                'createdDirectories':[str(path) for path in directories]})
            provider.apply(argparse.Namespace(state_dir=state, record=record, root=Path('/')), runner)
            assert json.loads(record.read_bytes())['sourceCommit'] == manifest['sourceCommit']
            retained = list(record.parent.glob('rp1-provider-migration.*/previous-installation.json'))
            assert len(retained) == 1 and retained[0].read_bytes() == previous_receipt
            assert not (retained[0].parent/previous_package.name).exists()
            original = record.read_bytes()
            modules = provider.module_artifacts(Path('/'))
            for path in directories:
                path.mkdir(mode=0o755, parents=True, exist_ok=True)
            manager = Path('/etc/systemd/system/rp1-gpclk-route-manager@.service.d')
            foreign = manager/'administrator.conf'
            foreign.write_bytes(b'foreign administrator data\n')
            try:
                provider.remove_owned_provider(args, runner)
            except provider.ContractError as error:
                assert 'preflight refused' in str(error), str(error)
            else:
                raise AssertionError('nonempty administrator directory was removed')
            assert foreign.read_bytes() == b'foreign administrator data\n'
            assert record.read_bytes() == original
            assert not provider.removal_pending_path(record).exists()
            assert provider.module_artifacts(Path('/')) == modules
            foreign.unlink()  # Only this test's deliberately created fixture.
            # These empty directories model the result of reviewed runtime removal.
            # No preflight, ownership, package-manager, or absence checks are mocked.
            provider.remove_owned_provider(args, runner)
            provider.verify_provider_absent(Path('/'), runner)
            assert not record.exists() and not provider.removal_pending_path(record).exists()
            assert all(not path.exists() for path in directories)
    result = {'status':'PASS', 'sourceCommit':manifest['sourceCommit'],
              'syntheticPredecessor':True,
              'versionUpgradeWithoutOldPackage':version_identity.compare(
                  previous_version, manifest['productVersion']) < 0,
              'nativeTransition':transition,
              'predecessorProductVersion':previous_version,
              'predecessorSourceCommit':previous_commit,
              'realPreflight':True, 'nativePackageRemoval':True,
              'nonemptyDirectoryPreserved':True, 'ownershipRecoveredOnRefusal':True,
              'hardwareQualification':False, 'rfQualification':False}
    (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
