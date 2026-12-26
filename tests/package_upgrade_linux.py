#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real passive package upgrade/retry/absence tests in a restricted container.

Run only in the lifecycle image with a read-only /source and a new /results.
No host device/system mounts, networking, module or service capabilities.
"""
from typing import NamedTuple
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, '/source/scripts')
from version_identity import VERSION, DEBIAN, PACKAGE, parse, debian_version
from release_contract import inventory, package_members, sha


class Build(NamedTuple):
    source: Path
    archive: Path
    version: str
    debian: str


def admit(lifecycle, source, archive, transition):
    from lifecycle_coverage import decode, preserved, require, unpack_report
    digest = lifecycle.sha(archive)
    error = None if transition else 'downgrade requires explicit owning removal and reinstall'
    lifecycle.run('preflight' if transition else 'refuse-downgrade',
                  ['python3', '-I', source/'scripts/package_preflight.py', 'unpack', '--package', archive],
                  int(error is not None))
    step = lifecycle.STEPS[-1]
    preserved(step['before'], step['after'])
    unpack_report(decode(step['diagnosticTail']), transition, error)
    require(lifecycle.sha(archive) == digest, 'admitted package changed')


def recover(lifecycle, package, successor, debian):
    lifecycle.inject('build', 'interrupted-upgrade', ['dpkg', '-i', package], 'failed-build', successor, debian)
    lifecycle.installed(lifecycle.run('retry-upgrade-configure', ['dpkg', '--configure', PACKAGE]), successor, debian)


def main():
    sys.path.insert(0, '/source/tests')
    import package_lifecycle_linux as lifecycle
    lifecycle.check_container()
    output = Path('/results')
    assert output.is_dir() and not any(output.iterdir()), 'new external results directory required'
    core, _, _ = parse(VERSION)
    successor = f'{core[0]}.{core[1]}.{core[2]+1}'
    revision = DEBIAN.rsplit('-',1)[1]
    versions = (VERSION,successor)
    with tempfile.TemporaryDirectory(prefix='rp1-real-upgrade-') as temporary:
        base=Path(temporary)
        def build(number, version, selected_revision=revision, *, replacement=False):
            source = base/str(number)/'source'
            shutil.copytree('/source', source, ignore=shutil.ignore_patterns('.git', '__pycache__', 'build'))
            header = source/'include/rp1_gpclk/version.h'
            header.write_text(header.read_text().replace('"'+VERSION+'"','"'+version+'"').replace(
                '#define RP1_GPCLK_DEBIAN_REVISION "'+revision+'"',
                '#define RP1_GPCLK_DEBIAN_REVISION "'+selected_revision+'"'))
            if replacement:
                member=source/'src/rp1_gpclk_compatibility.c'
                member.write_text(member.read_text()+'\n#include <linux/module.h>\nMODULE_INFO(developer_replacement, "fixture");\n')
            with (output/('build-'+str(number)+'.log')).open('wb') as log:
                subprocess.run(['python3',str(source/'scripts/version_identity.py'),'prepare-debian','--root',str(source)],check=True,stdout=log,stderr=log)
                subprocess.run(['dpkg-buildpackage','--no-sign','-b'],cwd=source,stdout=log,stderr=log,check=True,timeout=600,
                    env={**os.environ,'SOURCE_DATE_EPOCH':'1700000000','LC_ALL':'C','PYTHONDONTWRITEBYTECODE':'1'})
            debian = debian_version(version, selected_revision)
            archive = source.parent/f'{PACKAGE}_{debian}_all.deb'
            assert archive.is_file()
            return Build(source, archive, version, debian)

        first = build(0, VERSION)
        next_build = build(1, successor)
        conflict = build(2, VERSION, replacement=True)
        revised = build(3, successor, str(int(revision)+1))
        candidate = output/'candidate'
        candidate.mkdir()
        package = candidate/next_build.archive.name
        shutil.copyfile(next_build.archive, package)
        next_build = next_build._replace(archive=package)
        members,_=package_members(package)
        (candidate/'rp1-gpclk-dkms-installation-manifest-v1.json').write_text(json.dumps({
            'sourceCommit':subprocess.check_output(['git','-c','safe.directory=/source','-C','/source','rev-parse','HEAD'],text=True).strip(),
            'package':{'sha256':sha(package.read_bytes())},'packageInventory':inventory(members)}))
        lifecycle.DEB, lifecycle.OLD = package, first.archive
        Path('/candidate').symlink_to(candidate)
        lifecycle.setup()
        from lifecycle_coverage import preserved

        def install(stage, item, transition):
            admit(lifecycle, item.source, item.archive, transition)
            return lifecycle.installed(lifecycle.run(stage, ['dpkg', '-i', item.archive]), item.version, item.debian)

        def repeat(stage, item, state):
            stamps = {m['path']: Path(m['path']).stat().st_mtime_ns for m in state['modules']}
            if stage == 'repair-missing-identity-helper':
                Path('/usr/libexec/rp1-gpclk-dkms/version_identity.py').unlink()
            preserved(state, install(stage, item, 'same'))
            assert stamps == {p: Path(p).stat().st_mtime_ns for p in stamps}, stage+' rebuilt installed modules'

        original = install('install-A', first, 'install')
        repeat('repeat-A', first, original)
        replacement = install('replace-same-version-build', conflict, 'replace')
        assert any(m['installedFileSha256'] != n['installedFileSha256']
                   for m,n in zip(replacement['modules'],original['modules'])), 'changed source was not rebuilt'
        repeat('repair-missing-identity-helper', conflict, replacement)
        assert not Path('/usr/libexec/rp1-gpclk-dkms/__pycache__').exists(), 'unowned helper bytecode'
        install('upgrade-A-to-B', next_build, 'upgrade')
        assert not Path('/var/lib/dkms',PACKAGE,VERSION).exists(), 'old DKMS retained'
        assert not Path('/usr/share',PACKAGE,VERSION).exists(), 'old versioned schema retained'
        install('upgrade-packaging-revision', revised, 'upgrade')
        admit(lifecycle, conflict.source, conflict.archive, None)
        lifecycle.installed(lifecycle.snapshot(), successor, revised.debian)
        lifecycle.cleanup('remove-B', '--remove', revised.debian)
        lifecycle.cleanup('purge-B')
        install('reinstall-A', conflict, 'install')
        admit(lifecycle, next_build.source, package, 'upgrade')
        recover(lifecycle, package, successor, next_build.debian)
        lifecycle.cleanup('final-remove', '--remove', next_build.debian)
        lifecycle.cleanup('final-purge')
        result={'status':'PASS','versions':list(versions),'steps':lifecycle.STEPS,
                'hardwareQualification':False,'rfQualification':False}
        (output/'upgrade-result.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps({'status':'PASS','versions':list(versions),'completedSteps':len(lifecycle.STEPS)}))


if __name__ == '__main__':
    main()
