# SPDX-License-Identifier: MIT
"""Attribute matrix obligations to completed stages and independent state rules."""
from functools import cache
import hashlib
import json
import re
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from version_identity import PACKAGE, VERSION, DEBIAN, DEB, expand
from lifecycle_metadata import FIELDS, projected
from lifecycle_results import decode, require, SCENARIOS

MATRIX = Path(__file__).resolve().parents[1]/'release/package-lifecycle-matrix-v1.json'
KERNELS = ('6.18.50+rpt-rpi-2712', '6.18.50+rpt-rpi-v8')
INCOMING = Path('/tmp/incoming')
ARCHIVE = INCOMING/DEB
GUARD = ['python3', '-I', str(INCOMING/'root/usr/libexec/rp1-gpclk-dkms/package_preflight.py'),
         'unpack', '--package', str(ARCHIVE)]
BOOT = hashlib.sha256(b'# administrator configuration\n').hexdigest()
CLOCK = f'/lib/modules/{KERNELS[0]}/updates/dkms/rp1_gpclk_dkms.ko'
CANDIDATE = '/candidate/'+DEB
INSTALL = ['dpkg', '-i', CANDIDATE]
UNPACK = ['dpkg', '--unpack', CANDIDATE]
CONFIGURE = ['dpkg', '--configure', PACKAGE]
REMOVE = ['dpkg', '--remove', PACKAGE]
PURGE = ['dpkg', '--purge', PACKAGE]
FEATURES = ['modinfo', '--version']
FAULT_CASE = {'configure': 38, 'add': 40, 'gcc': 42, 'build': 44, 'install': 46,
              'depmod': 48, 'remove': 52, 'purge': 54, 'remove-depmod': 64}
INSTALL_FAULTS = {
    'fault-preinstall': (34, 'interrupted-preinstall', 'retry-preinstall', INSTALL,
                         'injected preinstall Python boundary failure'),
    'fault-unpack': (36, 'interrupted-overlay-unpack', 'retry-exact-unpack-configure', INSTALL,
                     'injected overlay payload'),
    'fault-inventory': (50, 'interrupted-inventory', 'retry-inventory', CONFIGURE, ''),
    'fault-signature': (62, 'refuse-native-signing-warning', 'retry-after-signing-repair', CONFIGURE, '')}
MODULES = ('rp1_gpclk_dkms', 'rp1_route_controller')
OBSERVATION = dict(packageManager=str, packageQueryExit=int, dkms=str, dkmsExit=int, modules=list, sourceTrees=list)
MODULE_FIELDS = set(FIELDS) | {'path', 'installedFileSha256', 'decompressedElfSha256'}
HASH = re.compile('[a-f0-9]{64}')
PREFLIGHT = dict(contract='rp1-gpclk-package-preflight-v1', operation='unpack', executionAuthorized=False)

# Transitions that run the outgoing index update before configuration.
REPLACEMENTS = {'replace-same-version-build': 'replace', 'passive-version-upgrade': 'upgrade',
                'upgrade-A-to-B': 'upgrade', 'upgrade-packaging-revision': 'upgrade',
                'interrupted-upgrade': 'upgrade'}

@cache
def fixture_identity():
    return decode(MATRIX.with_name('lifecycle-version-fixture-v1.json').read_text())

@cache
def matrix():
    return expand(decode(MATRIX.read_text()))

@cache
def catalog():
    rows = matrix()['cases']
    cases = {row['id']: row for row in rows}
    require(cases and len(cases) == len(rows), 'duplicate or missing matrix cases')
    return cases

def ordered(state):
    # Fixture edits use a private copy of the observation and its module list.
    return dict(state, dkms='\n'.join(sorted(state.get('dkms', '').splitlines())),
                modules=sorted(state.get('modules', []), key=lambda m: m['path']))

def observed(state):
    return all(type(state.get(k)) is t for k, t in OBSERVATION.items()) and all(
        isinstance(m, dict) and m.keys() == MODULE_FIELDS and all(isinstance(v, str) for v in m.values())
        and projected(m) and HASH.fullmatch(m['installedFileSha256']) and HASH.fullmatch(m['decompressedElfSha256'])
        for m in state['modules'])

def canonical(state):
    require(observed(state) and state.get('bootSha256') == BOOT and state.get('modulesUnloaded') is True
            and state.get('endpointsAbsent') is True, 'invalid or unsafe observation')
    return ordered(state)

def installed_build(state, version, kernels=KERNELS):
    expected = {f'/lib/modules/{k}/updates/dkms/{name}.ko': k for k in kernels for name in MODULES}
    for m in state['modules']:
        path = re.sub(r'\.(gz|xz|zst)$', '', m['path'])
        kernel = expected.pop(path, None)
        role = ('1', MODULES[1]) if path.endswith('/rp1_gpclk_dkms.ko') else ('', '')
        disk, elf = m['installedFileSha256'], m['decompressedElfSha256']
        if (not kernel or m['version'] != version or m['vermagic'].partition(' ')[0] != kernel
                or (path == m['path'] and disk != elf)
                or m['aliases'] or (m['controllerInterlock'], m['depends']) != role):
            return False
    return not expected and sorted(state['dkms'].splitlines()) == [
        f'{PACKAGE}/{version}, {k}, aarch64: installed' for k in kernels]

def cleanup_state(action):
    return {'--remove': 'absent', '--purge': 'purged'}[action]

def state_is(name, before, after, version=VERSION, debian=DEBIAN):
    if not observed(after) or after['dkmsExit'] != 0:
        return False
    modules, dkms = after['modules'], after['dkms']
    status, query = after['packageManager'], after['packageQueryExit']
    if name in ('unchanged', 'refused-concurrent'):
        return before == after
    if name == 'refused-downgrade':
        return before == after and state_is('installed', {}, after)
    if name == 'refused' and before.get('modules'):
        return status in ('ii  '+debian, 'ri  '+debian) and after == dict(before, packageManager=status)
    if name in ('refused', 'absent', 'purged', 'preinstall-refused', 'unpack-aborted'):
        trees = before['sourceTrees'] if name == 'refused' else []
        allowed = {(0, 'in'), (0, 'un'), (0, 'pn'), (1, f'dpkg-query: no packages found matching {PACKAGE}')}
        if name == 'absent':
            allowed.add((0, 'rc  '+debian))
        if name == 'unpack-aborted':
            allowed = {(0, 'in')}
        return not modules and not dkms and after['sourceTrees'] == trees and (query, status) in allowed
    if name.startswith('version-fixture'):
        version, debian = fixture_identity()['version'], fixture_identity()['debianVersion']
    if query != 0 or after.get('sourceTrees') != [f'/usr/src/{PACKAGE}-{version}']:
        return False
    if name in ('unpacked', 'dependency-unconfigured'):
        return status == 'iU  '+debian and not modules and not dkms
    if name in ('failed-build', 'version-fixture-partial'):
        return status == 'iF  '+debian and not modules and dkms == f'{PACKAGE}/{version}: added'
    configured = name in ('installed', 'one-kernel', 'version-fixture')
    expected = 'ii  '+debian if configured else matrix()['states'][name]['packageManager']
    if status != expected:
        return False
    if configured or name in ('failed-index', 'failed-inventory'):
        return installed_build(after, version, KERNELS[:1] if name == 'one-kernel' else KERNELS)
    if name in ('version-fixture-remove-failed', 'failed-remove', 'failed-purge'):
        origin = 'version-fixture' if name == 'version-fixture-remove-failed' else 'installed'
        return state_is(origin, {}, before) and ordered(after) == dict(ordered(before), packageManager=status)
    if name == 'failed-install':
        return not modules and dkms in (f'{PACKAGE}/{version}, {k}, aarch64: built' for k in KERNELS)
    return name in ('failed-add', 'failed-remove-index', 'partial') and not modules and not dkms

def unpack_report(report, transition=None, error=None):
    expected = (dict(PREFLIGHT, status='refused', error=error) if error else
                dict(PREFLIGHT, status='permitted', transition=transition, routeSelected=False))
    require(report == expected and report['executionAuthorized'] is False
            and report.get('routeSelected', False) is False, 'unexpected unpack report')

def check_admission(step, predecessor):
    require(state_is('version-fixture', {}, predecessor)
            and ordered(step['before']) == ordered(step['after']) == ordered(predecessor),
            'admission changed the predecessor')
    stage = step['stage']
    if stage == 'extract-incoming-upgrade':
        require(step['command'] == ['dpkg-deb', '-x', str(ARCHIVE), str(INCOMING/'root')]
                and step['exitStatus'] == 0, 'wrong incoming extraction')
        return
    refused = stage == 'refuse-incoming-upgrade'
    require((refused or stage == 'admit-incoming-upgrade') and step['command'] == GUARD
            and step['exitStatus'] == int(refused), 'wrong incoming guard or exit')
    error = 'foreign package descendant preserved: /usr/lib/rp1-gpclk-dkms/overlays/foreign.dtbo'
    unpack_report(decode(step['diagnosticTail']), 'upgrade', error if refused else None)

def preserved(before, after):
    require(ordered(before) == ordered(after), 'provider changed across exact operation')

def check_preservation(stage, before, after):
    if (stage in ('repeat-install', 'apt-reinstall', 'exact-autoinstall-noop')
            or stage.startswith('exact-dkms-noop-') or stage.endswith('-passive-baseline')):
        preserved(before, after)
    elif stage in ('new-kernel-autoinstall', 'kernel-removal', 'kernel-readdition'):
        def retained(state):
            return [m for m in ordered(state)['modules'] if m['path'].startswith('/lib/modules/'+KERNELS[0]+'/')]
        require(retained(before) == retained(after), 'retained pair changed')

def gzip_supported(step):
    words = step['diagnosticTail'].split()
    flags = words[3:]
    require(step['command'] == FEATURES and step['exitStatus'] == 0
            and words[:2] == ['kmod', 'version'] and flags and re.fullmatch(r'\d[\w.+~-]*', words[2])
            and all(re.fullmatch('[+-][A-Z0-9_]+', f) for f in flags)
            and len({f[1:] for f in flags}) == len(flags)
            and {'+XZ', '+ZSTD'} <= set(flags) and {'+ZLIB', '-ZLIB'}.intersection(flags),
            'unavailable or contradictory kmod capabilities')
    return '+ZLIB' in flags

def diagnostic_tail(stage, output, step=None, validate=None, certificates=None):
    reports = [decode(line) for line in output.splitlines() if re.match(r'\s*(?:\{|\[\s*[\]{}])', line)]
    require(all(isinstance(r, dict) for r in reports), 'invalid report type')
    if validate:
        for report in reports:
            validate(report)
    if step and step['command'][:2] == ['python3', '-I'] and 'unpack' in step['command']:
        require(len(output) <= 8192 and len(reports) == 1, 'missing or conflicting admission')
        return output
    if stage == 'compression-capabilities':
        require(len(output) <= 8192, 'truncated capability query')
    if stage == 'refuse-concurrent-same-version':
        errors = [line for line in output.splitlines() if line.startswith('dpkg: error:')]
        require(not reports and len(errors) == 1 and re.fullmatch(r'dpkg: error: dpkg frontend lock was locked by '
                r'(another process|(?:another|(?:/usr/bin/)?dpkg) process with pid [1-9][0-9]*)', errors[0]), 'missing frontend contention')
        return errors[0]
    if stage not in ('refuse-native-gzip-without-zlib', 'refuse-corrupt-signature',
                     'interrupted-inventory', 'refuse-native-signing-warning',
                     'injected-depmod', 'injected-remove-depmod'):
        indices = [r for r in reports if r.get('contract') == 'rp1-gpclk-package-indices-v1']
        guards = [r for r in reports if r.get('contract') == PREFLIGHT['contract']]
        if guards and step and (not step['exitStatus'] or stage == 'dependency-configure-refusal'):
            transition = REPLACEMENTS.get(stage, 'same' if step['before']['modules'] else 'install')
            # postinst probes installed files before deciding whether to rebuild.
            if guards[-1].get('operation') == 'installed':
                probe = guards.pop()
                require(transition in ('same', 'replace') and probe.get('executionAuthorized') is False
                        and probe.get('status') in ('permitted', 'refused'), 'unexpected installed probe')
            require(len(guards) <= 1, 'conflicting unpack reports')
            if guards:
                unpack_report(guards[0], transition)
        if indices or stage.startswith('signed-install-'):
            check_indices(indices, step, certificates)
            output = '\n'.join(map(json.dumps, indices))
            require(len(output) <= 8192, 'oversized index evidence')
        if stage == 'dependency-configure-refusal':
            reason = PACKAGE+' depends on zstd; however:'
            require(reason in map(str.strip, output.splitlines()), 'missing zstd dependency refusal')
            return reason
        return output[-8192:]
    if stage == 'refuse-native-gzip-without-zlib':
        expected = dict(PREFLIGHT, status='refused', error='native kmod lacks required compression support: +ZLIB')
    else:
        if stage in ('interrupted-inventory', 'refuse-native-signing-warning') and len(reports) == 2:
            unpack_report(reports.pop(0), 'install')
        expected = index_failure(stage, reports[0] if reports else None, step and step['after'])
    require(reports == [expected] and reports[0]['executionAuthorized'] is False, 'wrong report '+stage)
    evidence = json.dumps(reports[0])
    require(len(evidence) <= 8192, 'oversized failure report')
    return evidence

def check_indices(reports, step, certificates):
    require(step is not None, 'missing index context')
    stage, command = step['stage'], step['command']
    old, new = step['before']['modules'], step['after']['modules']
    # A removal retry can have no modules left after the first depmod failed.
    kernels = KERNELS[:1] if stage in ('install-nonrunning-kernel', 'reinstall-one-kernel', 'one-kernel-purge') else KERNELS
    expected = ['upgrade'] if stage in REPLACEMENTS else []
    if not step['exitStatus']:
        if command in (REMOVE, PURGE) and (old or stage == 'retry-remove'):
            expected.append('remove')
        elif new and (command[:2] == ['dpkg', '-i'] or command == CONFIGURE or command[0] == 'apt-get'):
            expected.append('configure')
    require([r.get('operation') for r in reports] == expected, 'index operation mismatch')
    for report in reports:
        require(report.get('status') == 'complete' and report.get('executionAuthorized') is False
                and report.keys() == {'contract', 'status', 'executionAuthorized', 'operation', 'results', 'signatures'},
                'invalid index completion report')
        results = report['results']
        require(isinstance(results, list) and len(results) == len(kernels), 'wrong depmod coverage')
        for result, kernel in zip(results, kernels):
            require(isinstance(result, dict) and isinstance(result.get('diagnostic'), str)
                    and type(result.get('exitStatus')) is int
                    and result == dict(stage='depmod', command=['/usr/sbin/depmod', '-a', kernel],
                                       exitStatus=0, diagnostic=result['diagnostic']), 'invalid depmod completion')
        signatures = report['signatures']
        if signatures == [] and not stage.startswith('signed-install-'):
            continue
        require(report['operation'] == 'configure' and isinstance(signatures, list)
                and len(signatures) == len(new) and signatures and isinstance(signatures[0], dict),
                'wrong signed modules')
        cert = signatures[0].get('certificateSha256')
        require(isinstance(cert, str) and HASH.fullmatch(cert), 'invalid signing certificate')
        if certificates is not None:
            certificates.add(cert)
            require(len(certificates) == 1, 'signing certificate changed')
        for sig, module in zip(signatures, sorted(new, key=lambda m: m['path'])):
            require(module['signatureAlgorithm'] == 'PKCS#7' and module['signatureKey'].strip()
                    and module['signatureHash'].strip(), 'missing signed module metadata')
            require(isinstance(sig, dict) and len(sig) == 5 and sig.get('module') == module['path']
                    and sig.get('certificateSha256') == cert and sig.get('signatureVerified') is True
                    and sig.get('certificateValidityVerified') is True and sig.get('kernelTrustVerified') is False,
                    'invalid signature verification')

def index_failure(stage, report, after):
    require(isinstance(report, dict) and type(report.get('exitStatus')) is int, 'missing index failure')
    failure = dict(contract='rp1-gpclk-package-indices-v1', status='failed', executionAuthorized=False, exitStatus=1)
    if stage == 'interrupted-inventory':
        return dict(failure, stage='inventory', diagnostic='unsafe DKMS cache directory preserved: '
                    f'/var/lib/dkms/{PACKAGE}/{VERSION}/foreign-inventory-fault')
    if stage.endswith('depmod'):
        return dict(failure, stage='depmod', command=['/usr/sbin/depmod', '-a', KERNELS[0]], exitStatus=64,
                    diagnostic=f'injected depmod failure (exit 64): -a {KERNELS[0]}\n')
    command, message = report.get('command'), report.get('diagnostic')
    require(isinstance(command, list) and all(isinstance(x, str) for x in command)
            and isinstance(message, str), 'invalid signature evidence')
    if stage == 'refuse-native-signing-warning' and command[:1] == ['signature-trailer']:
        require(after and len(command) == 2 and command[1:] == [m['path'] for m in after['modules']
                                                               if m['path'].startswith(CLOCK)],
                'signature failure on wrong module')
        return dict(failure, stage='signature', command=command,
                    diagnostic='required module signature is absent')
    require(len(command) > 7 and re.fullmatch(r'/tmp/rp1-package-signature-[a-z0-9_]+/[^/]+', command[7]),
            'invalid signature path')
    root = command[7].rsplit('/', 1)[0]+'/'
    if stage == 'refuse-native-signing-warning':
        return dict(failure, stage='signature', command=['/usr/bin/openssl', 'x509', '-inform', 'DER',
                    '-in', '/var/lib/dkms/mok.pub', '-out', root+'signer.pem'],
                    diagnostic='Could not find certificate from /var/lib/dkms/mok.pub\n')
    require(message.partition('\n')[0] == 'CMS Verification failure' and 'CMS Verification successful' not in message,
            'missing CMS failure')
    return dict(failure, stage='signature', exitStatus=4, diagnostic=message, command=['/usr/bin/openssl',
                'cms', '-verify', '-binary', '-inform', 'DER', '-in', root+'signature.der', '-content',
                root+'module.elf', '-certfile', root+'signer.pem', '-nointern', '-noverify', '-out', '/dev/null'])

def attribute(value):
    scenario, steps = value['scenario'], value['steps']
    require(scenario in SCENARIOS and steps, 'unknown or empty scenario')
    cases, indices = catalog(), {}
    pos = 0

    def peek():
        require(pos < len(steps), 'incomplete '+scenario)
        return steps[pos]

    def start(name):
        state = canonical(peek()['before'])
        require(state_is(name, {}, state), 'expected '+name)
        return state

    previous = start('purged')
    certificates = set() if scenario == 'compression-signing' else None

    def take(stage, command=INSTALL, *ids, state='unchanged', code=0, diagnostic=''):
        nonlocal pos, previous
        step = peek()
        before, after = canonical(step['before']), canonical(step['after'])
        require(step['stage'] == stage and before == previous, 'unexpected stage or start '+stage)
        for i in ids:
            indices.setdefault(str(i), []).append(pos)
        previous, pos = after, pos+1
        diagnostic_tail(stage, step['diagnosticTail'], step, certificates=certificates)
        if command is None:
            return check_admission(step, before)
        require(step['command'] == command, 'wrong command '+stage)
        if diagnostic:
            pattern = r'(?<![\w.+-])'+diagnostic+r'(?![\w+-]|\.\w)'
            require(re.search(pattern, step['diagnosticTail']), 'missing diagnostic '+stage)
        check_preservation(stage, before, after)
        if ids:
            outcomes = {(cases[str(i)]['exitStatus'], cases[str(i)]['expectedState']) for i in ids}
            require(len(outcomes) == 1, 'conflicting obligations')
            code, state = outcomes.pop()
        if state == 'absent':
            state = cleanup_state(command[1])
        require(step['exitStatus'] == code and state_is(state, before, after), 'wrong result '+stage)
        return step

    if scenario == 'clean-cycle':
        take('extract-incoming-control', ['dpkg-deb', '-e', CANDIDATE, '/tmp/incoming-control'])
        take('isolated-incoming-preflight', ['env', 'PYTHONPATH=/tmp/foreign-python', 'sh', '-c',
             'cd /tmp/foreign-python && exec /tmp/incoming-control/preinst install'])
        take('clean-install', INSTALL, 1)
        take('repeat-install', INSTALL, 2, 4)
        take('apt-reinstall', ['apt-get', '-o', 'Acquire::Retries=0', '--reinstall', '-y', 'install', CANDIDATE], 3)
        clock = previous['modules'].pop(0)
        require(clock['path'] == CLOCK, 'missing repair target')
        warning = ' (Differences between built and installed modules)'
        if warning in canonical(peek()['before'])['dkms']:
            previous['dkms'] = previous['dkms'].replace(': installed', ': installed'+warning, 1)
        take('missing-module-reinstall', INSTALL, 5)
        take('remove', REMOVE, 24, 25)
        take('purge', PURGE, 24, 26)
        take('reinstall-after-removal', INSTALL, 6)
        take('final-purge', PURGE, state='purged')
    elif scenario == 'multi-kernel':
        auto = ['dkms', 'autoinstall', '-k', KERNELS[1]]
        take('install-nonrunning-kernel', INSTALL, 27)
        take('one-kernel-purge', PURGE, 20)
        take('reinstall-one-kernel', state='one-kernel')
        take('new-kernel-autoinstall', auto, 29)
        take('exact-autoinstall-noop', auto, 30)
        take('kernel-removal', ['dkms', 'remove', '-m', PACKAGE, '-v', VERSION, '-k', KERNELS[1]], 31)
        take('kernel-readdition', auto, 28)
        take('purge', PURGE, 21)
    elif scenario == 'header-profiles':
        take('extract-build-inputs', ['dpkg-deb', '-x', CANDIDATE, '/tmp/profile-payload'])
        for kernel in KERNELS:
            for profile in ('0', '1'):
                label = kernel+'-'+profile
                directory = '/tmp/profile-'+label
                take('build-'+label, ['make', '-C', directory, 'KERNEL_BUILD=/lib/modules/'+kernel+'/build',
                                      'RP1_RUNTIME_CONTROLLER='+profile])
                for name in MODULES[:1+int(profile)]:
                    take('validate-'+kernel+'-'+name+'-'+profile, ['python3', '/source/tests/check_built_module.py',
                         directory+'/'+name+'.ko', '--kernel-release', kernel])
    elif scenario == 'unpack-recovery':
        take('interrupted-before-configure', UNPACK, state='unpacked')
        take('recover-configure', CONFIGURE, state='installed')
    elif scenario == 'compression-signing':
        for kernel in KERNELS:
            take('build-foreign-fixture-'+kernel, ['make', '-C', '/lib/modules/'+kernel+'/build',
                                                  'M=/tmp/foreign-module-'+kernel, 'modules'])
        signature = dict(signer='Disposable-lifecycle-test', signatureAlgorithm='PKCS#7', signatureHash='sha256')
        for suffix in ('.ko', '.ko.gz', '.ko.xz', '.ko.zst'):
            if suffix == '.ko.gz' and not gzip_supported(take('compression-capabilities', FEATURES)):
                take('refuse-native-gzip-without-zlib', code=1, state='preinstall-refused')
                continue
            take('signed-install-'+suffix, state='installed')
            signed = previous
            key = signature.setdefault('signatureKey', signed['modules'][0]['signatureKey'])
            require(key.strip() and all(m['path'].endswith(suffix) and signature.items() <= m.items()
                                for m in signed['modules']), 'unexpected signing or compression')
            if suffix == '.ko':
                clock, *rest = signed['modules']
                modules = canonical(peek()['before'])['modules']
                require(clock['path'] == CLOCK and modules, 'missing damaged clock')
                digest = modules[0]['installedFileSha256']
                require(digest != clock['installedFileSha256'], 'undamaged clock')
                damaged = dict(clock, installedFileSha256=digest, decompressedElfSha256=digest)
                previous = dict(signed, modules=[damaged, *rest])
                take('refuse-corrupt-signature', ['python3', '-I', '/usr/libexec/rp1-gpclk-dkms/package_indices.py'],
                     code=4)
            previous = signed
            take('exact-dkms-noop-'+suffix, ['dkms', 'install', '-m', PACKAGE, '-v', VERSION, '-k', KERNELS[0]])
            take('remove-'+suffix, PURGE, 22, 23)
    elif scenario == 'predecessor':
        old = ['dpkg', '-i', f"/predecessor/{PACKAGE}_{fixture_identity()['debianVersion']}_all.deb"]
        take('version-fixture-install', old, state='version-fixture')
        for stage in ('extract-incoming-upgrade', 'refuse-incoming-upgrade', 'admit-incoming-upgrade'):
            take(stage, None, 17)
        take('passive-version-upgrade', ['dpkg', '-i', str(ARCHIVE)], 17)
        take('refuse-direct-downgrade-before-dpkg', ['sh', '/tmp/old-control/preinst', 'upgrade', DEBIAN], 19)
        take('rollback-remove-successor', PURGE, state='purged')
        take('failed-rollback', old, 56)
        take('retry-exact-rollback-configure', CONFIGURE, 57, 58)
        take('failed-owning-predecessor-removal', PURGE, 66)
        take('final-predecessor-cleanup', PURGE, state='purged')
        take('successor-clean-install', INSTALL, 18, 67)
    elif scenario == 'dependency-recovery':
        take('remove-test-dependency', ['dpkg', '--remove', 'zstd'])
        take('dependency-configure-refusal', INSTALL, 32)
        take('restore-exact-dependency', ['dpkg', '-i', '/opt/lifecycle-inputs/zstd.deb'])
        take('retry-after-dependency-repair', CONFIGURE, 33)
    elif scenario == 'packaged-runtime-baseline':
        take('clean-install', state='installed')
        check = ['in-process', 'package_preflight.check']
        take('preserve-passive-baseline', check, 68)
        take('refuse-changed-passive-baseline', check, 69)
        take('refuse-foreign-passive-baseline', check, 69)
        take('purge-after-payload-check', PURGE, state='purged')
    elif scenario == 'missing-payload':
        take('initial-install', state='installed')
        # DKMS can append the missing file diagnostic to each kernel registration.
        for name, error in (
            ('package_preflight.py', "/usr/bin/python3: can't open file '/usr/libexec/rp1-gpclk-dkms/"
                                     "package_preflight.py': [Errno 2] No such file or directory"),
            ('dkms.conf', '\nError! Could not locate dkms.conf file.\nFile: '
                          f'/var/lib/dkms/{PACKAGE}/{VERSION}/source/dkms.conf does not exist.')):
            status = peek()['before'].get('dkms')
            if isinstance(status, str) and error in status:
                require(sorted(status.split('\n\n')) == [line+error for line in previous['dkms'].splitlines()],
                        'wrong damaged registrations')
                previous = ordered(dict(previous, dkms=status))
            take('repair-missing-'+name, INSTALL, 60)
    elif scenario == 'missing-headers':
        take('refuse-missing-headers', INSTALL, 15)
        take('install-after-header-repair', state='installed')
    elif scenario == 'package-lock':
        take('initial-install', state='installed')
        previous = start('failed-build')
        take('refuse-concurrent-same-version', INSTALL, 59)
        previous = start('installed')
    elif scenario == 'foreign-state':
        take('refuse-provider-installation', INSTALL, 10)
        take('refuse-runtime-controller', INSTALL, 12)
        take('refuse-foreign', INSTALL, 11)
        previous['sourceTrees'] = [f'/usr/src/{PACKAGE}-{VERSION}']
        take('refuse-DEVELOPMENT_MANIFEST', INSTALL, 9)
        previous['sourceTrees'] = []
        take('foreign-dkms-'+VERSION, INSTALL, 7)
        take('foreign-dkms-9.9.9', INSTALL, 8)
        take('refuse-unknown-hook', INSTALL, 16)
        take('install-after-foreign-cleanup', state='installed')
        clock = previous['modules'][0]
        modules = canonical(peek()['before'])['modules']
        require(clock['path'] == CLOCK and len(modules) == 5, 'missing duplicate clock')
        extra = dict(clock, path=CLOCK+'.xz', installedFileSha256=modules[1]['installedFileSha256'])
        previous['modules'].insert(1, extra)
        take('refuse-duplicate-module', INSTALL, 14)
        previous['modules'].pop(1)
        for _ in range(2):
            take('refuse-foreign-cache-removal', REMOVE, 61)
            take('refuse-foreign-cache-reinstall', INSTALL, 61)
        take('refuse-drifted-removal', REMOVE, state='refused', code=1)
        take('refuse-drifted-reinstall', INSTALL, 13)
        take('purge-restored-fixture', PURGE, state='purged')
    elif scenario in INSTALL_FAULTS:
        number, failed, retry, recovery, message = INSTALL_FAULTS[scenario]
        take(failed, INSTALL, number, diagnostic=message)
        take(retry, recovery, number+1)
    else:
        fault = scenario.removeprefix('fault-')
        number = FAULT_CASE[fault]
        stage = 'injected-'+fault
        message = ''
        action, retry = CONFIGURE, 'retry-configure'
        if fault in ('remove', 'purge', 'remove-depmod'):
            take('install-before-remove-fault', state='installed')
            action, retry = PURGE if fault == 'purge' else REMOVE, 'retry-remove'
        elif fault == 'configure':
            take('unpack-before-configure-fault', UNPACK, state='unpacked')
            stage, message = 'interrupted-configure', 'injected configure Python boundary failure'
        else:
            take('unpack', UNPACK, state='unpacked')
        take(stage, action, number, diagnostic=message)
        take(retry, action, number+1)
    if scenario not in ('clean-cycle', 'multi-kernel', 'header-profiles', 'compression-signing',
                        'packaged-runtime-baseline', 'foreign-state'):
        take('purge', PURGE, state='purged')
    require(pos == len(steps), 'extraneous lifecycle steps')
    return [dict(caseId=key, stepIndices=indices[key], evidenceClass=cases[key]['evidenceClass'],
                 expectedState=cases[key]['expectedState']) for key in sorted(indices, key=int)]
