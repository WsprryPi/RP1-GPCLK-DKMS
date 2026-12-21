#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""First APT installation only. Use the selected release's lifecycle implementation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

CLIENT = 'WsprryPi/WsprryPi'
ROOT = Path('/var/lib/wsprrypi-apt')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def verified_source(state, digest):
    require(state.parent == ROOT and re.fullmatch(r'first-[0-9a-f]{32}', state.name)
            and state.resolve(strict=True) == state, 'invalid first-install directory')
    for path in (ROOT, state):
        info = path.stat()
        require(info.st_uid == 0 and not info.st_mode & 0o077, 'private root state required')
    source = state/'provider-source'
    for name in ('client.json', 'plan.json'):
        path = state/name
        require(path.is_file() and not path.is_symlink(), 'invalid first-install input')
    client = json.loads((state/'client.json').read_bytes())
    plan = json.loads((state/'plan.json').read_bytes())
    canonical = json.dumps(plan, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
    require(hashlib.sha256(canonical).hexdigest() == digest
            and plan['resolved']['commit'] == client['commit'], 'unbound provider source')
    commit = client['commit']
    require(client['planSha256'] == digest and re.fullmatch('[0-9a-f]{40}', commit)
            and source.resolve(strict=True) == source, 'invalid provider source binding')
    def git(*args):
        return subprocess.check_output(['git', '-C', source, *args], text=True).strip()
    require(git('rev-parse', '--show-toplevel') == str(source)
            and git('rev-parse', 'HEAD') == commit
            and not git('status', '--porcelain', '--ignored', '--untracked-files=all')
            and all(line.startswith('H ') for line in git('ls-files', '-v').splitlines()),
            'provider checkout changed')
    return source, commit


def first_install(p, args, runner, commit):
    state = p.secure_state_dir(args.state)
    plan = p.load_plan(state)
    candidate = plan['resolved']
    require(p.sha256_bytes(p.canonical(plan)) == args.plan and plan['client'] == CLIENT
            and plan['decision']['install'] is True and not plan['dryRun']
            and plan.get('recordSha256') is None and candidate['channel'] == 'release'
            and candidate['commit'] == commit, 'first-install plan changed')
    manifest = candidate['manifest']
    archive = Path(candidate['packagePath'])
    require(archive.parent == state and manifest['package']['sha256'] == args.archive
            and p.sha256_file(archive) == args.archive, 'different APT archive')
    p.validate_candidate_before_update(candidate, runner)
    root, record = Path('/'), p.DEFAULT_RECORD
    require(p.apt_ticket() is None and not any(os.path.lexists(path) for path in
            (p.removal_pending_path(record), p.retirement_proof(record, root))),
            'provider retirement or handoff pending')
    proof = state/'first-install.json'
    witness = dict(plan=args.plan, archive=args.archive, commit=commit)
    if args.action == 'admit':
        p.verify_provider_absent(root, runner)
        p.secure_record_parent(record)
        p.ensure_new_ownership_record(record)
        p.package_preflight(candidate, 'unpack', runner)
        p.remember_route_group(record, root)
        p.atomic_json_new(proof, witness)
        return
    p.record_file_identity(proof)
    require(p.strict_json(proof.read_bytes()) == witness, 'first-install witness changed')
    status = runner.run(['dpkg-query','-W','-f=${Status} ${Version}',p.PACKAGE_NAME]).stdout
    require(status == 'install ok installed ' + manifest['debianVersion'], 'provider not configured')
    current, _, _ = p.load_ownership_record(record)
    # Retirement can leave the exact passive receipt again. A completed
    # first installation must never authorize another activation.
    completed = state/'first-complete.json'
    if os.path.lexists(completed):
        p.record_file_identity(completed)
        require(current is not None and 'runtime' in current
                and p.strict_json(completed.read_bytes()) == current,
                'completed first installation changed or retired')
    p.verify_installed_release(root, manifest, runner, allow_owned_runtime=current is not None)
    artifacts = p.module_artifacts(root)
    for item in p.validate_recorded_module_artifacts(artifacts):
        path = item['path']
        require(runner.run(['modinfo','-F','version',path]).stdout.strip() == manifest['productVersion']
                and runner.run(['modinfo','-F','vermagic',path]).stdout.split()[:1] == [Path(path).parts[3]],
                'kernel module identity mismatch')
    receipt = dict(schema=p.RECORD_SCHEMA, repository=p.REPOSITORY, owner='RP1-GPCLK-DKMS',
                   client=CLIENT, createdDirectories=plan.get('createdDirectories', []),
                   channel='release', installationMethod='debian-package', tag=candidate['tag'],
                   sourceCommit=commit, manifest=manifest, moduleArtifacts=artifacts,
                   routeActivation='disabled', output='disabled', qualificationClaim=False)
    expected = state/'first-receipt.json'
    if not os.path.lexists(expected):
        require(not os.path.lexists(record), 'foreign provider appeared')
        p.atomic_json_new(expected, receipt)
    require(p.strict_json(expected.read_bytes()) == receipt, 'initial inventory changed')
    if current is None:
        p.atomic_json_new(record, receipt)
    else:
        require({k:v for k,v in current.items() if k != 'runtime'} == receipt,
                'ownership changed during recovery')
    p.remember_route_group(record, root, complete=True)
    if current and 'runtime' in current:
        require(p.validate_resumable_neutral_activation(current, {}, runner) == current['runtime'],
                'neutral runtime changed')
    else:
        p.activate_runtime(argparse.Namespace(state_dir=state,record=record,root=root), runner)
    final, _, _ = p.load_ownership_record(record)
    require(final is not None and 'runtime' in final
            and {k:v for k,v in final.items() if k != 'runtime'} == receipt,
            'neutral activation receipt missing or changed')
    if not os.path.lexists(completed):
        p.atomic_json_new(completed, final)
    p.publish_facade()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('admit','accept'))
    parser.add_argument('state', type=Path)
    parser.add_argument('plan')
    parser.add_argument('archive')
    args = parser.parse_args()
    require(os.geteuid() == 0 and sys.flags.isolated, 'isolated root invocation required')
    source, commit = verified_source(args.state, args.plan)
    sys.path.insert(0, str(source/'scripts'))
    import provider_lifecycle as p
    p.ACTIVE_CLIENT = CLIENT
    with p.lifecycle_lock():
        first_install(p, args, p.Runner(False), commit)


if __name__ == '__main__':
    main()
