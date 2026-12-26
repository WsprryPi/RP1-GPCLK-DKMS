# SPDX-License-Identifier: MIT
"""Attribute matrix obligations to completed stages and independent state rules."""
import json
import re
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from version_identity import PACKAGE, VERSION, DEBIAN, DEB, expand
from lifecycle_results import decode, require, SCENARIOS

# Multiple obligations may share a transition; this does not count as independent
# fault executions. Every listed stage must occur, with its matrix exit status.
ROWS = '''
1 clean-cycle clean-install
2 clean-cycle repeat-install
3 clean-cycle apt-reinstall
4 clean-cycle repeat-install
5 clean-cycle missing-module-reinstall
6 clean-cycle reinstall-after-removal
7 foreign-state foreign-dkms-@PRODUCT_VERSION@
8 foreign-state foreign-dkms-9.9.9
9 foreign-state refuse-DEVELOPMENT_MANIFEST
10 foreign-state refuse-provider-installation
11 foreign-state refuse-foreign
12 foreign-state refuse-runtime-controller
13 foreign-state refuse-drifted-reinstall
14 foreign-state refuse-duplicate-module
15 missing-headers refuse-missing-headers
16 foreign-state refuse-unknown-hook
17 predecessor extract-incoming-upgrade refuse-incoming-upgrade admit-incoming-upgrade passive-version-upgrade
18 predecessor successor-clean-install
19 predecessor refuse-direct-downgrade-before-dpkg
20 multi-kernel one-kernel-purge
21 multi-kernel purge
22 compression-signing remove-.ko remove-.ko.gz remove-.ko.xz remove-.ko.zst
23 compression-signing remove-.ko remove-.ko.gz remove-.ko.xz remove-.ko.zst
24 clean-cycle remove purge
25 clean-cycle remove
26 clean-cycle purge
27 multi-kernel install-nonrunning-kernel
28 multi-kernel kernel-readdition
29 multi-kernel new-kernel-autoinstall
30 multi-kernel exact-autoinstall-noop
31 multi-kernel kernel-removal
32 dependency-recovery dependency-configure-refusal
33 dependency-recovery retry-after-dependency-repair
34 fault-preinstall interrupted-preinstall
35 fault-preinstall retry-preinstall
36 fault-unpack interrupted-overlay-unpack
37 fault-unpack retry-exact-unpack-configure
38 fault-configure interrupted-configure
39 fault-configure retry-configure
40 fault-add injected-add
41 fault-add retry-configure
42 fault-gcc injected-gcc
43 fault-gcc retry-configure
44 fault-build injected-build
45 fault-build retry-configure
46 fault-install injected-install
47 fault-install retry-configure
48 fault-depmod injected-depmod
49 fault-depmod retry-configure
50 fault-inventory interrupted-inventory
51 fault-inventory retry-inventory
52 fault-remove injected-remove
53 fault-remove retry-remove
54 fault-purge injected-purge
55 fault-purge retry-remove
56 predecessor failed-rollback
57 predecessor retry-exact-rollback-configure
58 predecessor retry-exact-rollback-configure
59 package-lock refuse-concurrent-same-version
60 missing-payload repair-missing-package_preflight.py repair-missing-dkms.conf
61 foreign-state refuse-foreign-cache-removal refuse-foreign-cache-reinstall
62 fault-signature refuse-native-signing-warning
63 fault-signature retry-after-signing-repair
64 fault-remove-depmod injected-remove-depmod
65 fault-remove-depmod retry-remove
66 predecessor failed-owning-predecessor-removal
67 predecessor successor-clean-install
68 packaged-runtime-baseline preserve-passive-baseline
69 packaged-runtime-baseline refuse-changed-passive-baseline refuse-foreign-passive-baseline
'''
ROWS = expand(ROWS)
RULES = {row[0]: (row[1], row[2:]) for row in (line.split() for line in ROWS.splitlines() if line)}
MATRIX = Path(__file__).resolve().parents[1]/'release/package-lifecycle-matrix-v1.json'
def fixture_identity():
    return json.loads((MATRIX.parent/'lifecycle-version-fixture-v1.json').read_text())
KERNELS = ('6.18.50+rpt-rpi-2712', '6.18.50+rpt-rpi-v8')


def catalog():
    matrix = expand(json.loads(MATRIX.read_text()))
    cases = {case['id']: case for case in matrix['cases']}
    require(len([line for line in ROWS.splitlines() if line]) == len(RULES), 'duplicate coverage rule')
    require(cases and len(cases) == len(matrix['cases']) == len(RULES)
            and set(cases) == set(RULES), 'coverage mapping differs from matrix')
    require(all(scenario in SCENARIOS and stages for scenario, stages in RULES.values()),
            'unsupported coverage context')
    require({owner for owner, stages in RULES.values()} | {'header-profiles', 'unpack-recovery'} == set(SCENARIOS), 'scenario lacks an execution contract')
    return cases


def installed_build(state, version, kernels=KERNELS):
    registrations = [f'{PACKAGE}/{version}, {k}, aarch64: installed' for k in kernels]
    paths = {f'/lib/modules/{k}/updates/dkms/{module}.ko': k
             for k in kernels for module in ('rp1_gpclk_dkms', 'rp1_route_controller')}
    if (sorted(state['dkms'].splitlines()) != sorted(registrations)
            or len(state['modules']) != len(paths)):
        return False
    for module in state['modules']:
        path = re.sub(r'\.(?:gz|xz|zst)$', '', module.get('path', ''))
        kernel = paths.pop(path, None)
        if (not kernel or module.get('version') != version
                or module.get('vermagic', '').partition(' ')[0] != kernel
                or not re.fullmatch('[a-f0-9]{64}', module.get('installedFileSha256', ''))):
            return False
        if path.endswith('/rp1_gpclk_dkms.ko') and not (
                module.get('controllerInterlock') == '1' and module.get('depends') == 'rp1_route_controller'
                and module.get('aliases') == ''):
            return False
    return True


def cleanup_state(action):
    return {'--remove': 'absent', '--purge': 'purged'}[action]


def state_is(name, before, after, version=VERSION, debian=DEBIAN):
    modules, dkms = after.get('modules'), after.get('dkms')
    require(isinstance(modules, list) and isinstance(dkms, str), 'incomplete state observation')
    status = after.get('packageManager')
    if name in ('refused', 'refused-downgrade', 'refused-concurrent'):
        if name == 'refused-downgrade':
            return before == after and state_is('installed', {}, after)
        keys = ('modules', 'dkms', 'dkmsExit', 'sourceTrees', 'bootSha256', 'endpointsAbsent', 'modulesUnloaded')
        return all(key in before and before[key] == after.get(key) for key in keys)
    if after.get('dkmsExit') != 0:
        return False
    if name in ('absent', 'purged', 'preinstall-refused', 'unpack-aborted'):
        if modules or dkms or after.get('sourceTrees') != []:
            return False
        if after.get('packageQueryExit') == 1:
            return name != 'unpack-aborted' and status == f'dpkg-query: no packages found matching {PACKAGE}'
        if after.get('packageQueryExit') != 0:
            return False
        if name == 'unpack-aborted':
            return status == 'in'
        return status in ('in', 'un', 'pn') or (name == 'absent' and status == 'rc  '+debian)
    if name.startswith('version-fixture'):
        fixture = fixture_identity()
        version, debian = fixture['version'], fixture['debianVersion']
    if after.get('packageQueryExit') != 0 or after.get('sourceTrees') != [f'/usr/src/{PACKAGE}-{version}']:
        return False
    if name in ('installed', 'one-kernel', 'version-fixture'):
        kernels = KERNELS[:1] if name == 'one-kernel' else KERNELS
        return status == 'ii  '+debian and installed_build(after, version, kernels)
    if status != expand(json.loads(MATRIX.read_text()))['states'][name]['packageManager']:
        return False
    if name == 'version-fixture-remove-failed':
        # The injected remove fault fires before DKMS can change either module.
        return (state_is('version-fixture', {}, before) and modules == before['modules']
                and sorted(dkms.splitlines()) == sorted(before['dkms'].splitlines()))
    if name in ('failed-index', 'failed-inventory', 'failed-remove', 'failed-purge'):
        return installed_build(after, version)
    if name in ('failed-build', 'version-fixture-partial'):
        return not modules and dkms == f'{PACKAGE}/{version}: added'
    if name == 'failed-install':
        return not modules and dkms in (f'{PACKAGE}/{version}, {k}, aarch64: built' for k in KERNELS)
    require(name in ('failed-add', 'failed-remove-index', 'dependency-unconfigured', 'partial'),
            'unsupported matrix state oracle: '+name)
    return not modules and not dkms


def starting_context(case_id, step):
    number = int(case_id)
    groups = {
        0: (1, 6, 7, 8, 9, 10, 11, 12, 15, 16, 18, 27, 32, 33, 34, 35, 36,
            37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 50, 56, 57, 58, 62, 26, 65, 67),
        2: (20, 28, 29),
        3: (5,),
        4: (17, 66, 2, 3, 4, 13, 19, 21, 22, 23, 25, 30, 31, 49, 51, 52, 53,
            54, 55, 60, 61, 63, 64, 68, 69),
        5: (14,),
    }
    if number == 24:
        return len(step['before']['modules']) == (4 if step['stage'] == 'remove' else 0)
    if number == 59:
        return step['before'] == step['after'] and 'lock' in step['diagnosticTail']
    expected = [count for count, members in groups.items() if number in members]
    require(len(expected) == 1, 'missing starting context rule')
    before = step['before']
    if len(before.get('modules', [])) != expected[0]:
        return False
    if number in (20, 28, 29):
        return state_is('one-kernel', {}, before)
    if number in (22, 23):
        return signed_state(before, step['stage'].removeprefix('remove-'))
    return True


def signed_state(state, suffix):
    return state_is('installed', {}, state) and all(
        m['path'].endswith(suffix) and m.get('signer') for m in state['modules'])


def command_is(case_id, step):
    number = int(case_id)
    command = step['command']
    if number == 17:
        return command == ['dpkg', '-i', str(ARCHIVE)]
    if number == 19:
        return command == ['sh', '/tmp/old-control/preinst', 'upgrade', DEBIAN]
    if number == 56:
        return command == predecessor_install()
    if number in (68, 69):
        return command == ['in-process', 'package_preflight.check']
    if number == 3:
        return command == ['apt-get', '-o', 'Acquire::Retries=0', '--reinstall', '-y', 'install', '/candidate/'+DEB]
    if number in (28, 29, 30):
        return command == ['dkms', 'autoinstall', '-k', KERNELS[1]]
    if number == 31:
        return command == ['dkms', 'remove', '-m', PACKAGE, '-v', VERSION, '-k', KERNELS[1]]
    if number in (20, 21, 22, 23, 26, 54, 55, 66) or (number == 24 and step['stage'] == 'purge'):
        return command == ['dpkg', '--purge', PACKAGE]
    if number in (24, 25, 52, 53, 64, 65) or (number == 61 and 'removal' in step['stage']):
        return command == ['dpkg', '--remove', PACKAGE]
    if number in (33, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 51, 57, 58, 63):
        return command == ['dpkg', '--configure', PACKAGE]
    return command == ['dpkg', '-i', '/candidate/'+DEB]


def predecessor_install():
    return ['dpkg', '-i', '/predecessor/'+PACKAGE+'_'+fixture_identity()['debianVersion']+'_all.deb']


INCOMING = Path('/tmp/incoming')
ARCHIVE = INCOMING/DEB
GUARD = ['python3', '-I', str(INCOMING/'root/usr/libexec/rp1-gpclk-dkms/package_preflight.py'),
         'unpack', '--package', str(ARCHIVE)]


def check_admission(step, predecessor):
    require(step['before'] == step['after'] == predecessor and state_is('version-fixture', {}, predecessor),
            'admission changed the predecessor')
    if step['stage'] == 'extract-incoming-upgrade':
        require(step['command'] == ['dpkg-deb', '-x', str(ARCHIVE), str(INCOMING/'root')]
                and step['exitStatus'] == 0, 'wrong incoming extraction')
        return
    refused = step['stage'] == 'refuse-incoming-upgrade'
    require(step['command'] == GUARD and step['exitStatus'] == int(refused),
            'wrong incoming guard or exit')
    expected = dict(contract='rp1-gpclk-package-preflight-v1', operation='unpack', executionAuthorized=False)
    if refused:
        expected.update(status='refused',
                        error='foreign package descendant preserved: /usr/lib/rp1-gpclk-dkms/overlays/foreign.dtbo')
    else:
        expected.update(status='permitted', transition='upgrade', routeSelected=False)
    report = decode(step['diagnosticTail'])
    require(report == expected and report['executionAuthorized'] is False
            and report.get('routeSelected', False) is False, 'unexpected upgrade admission report')


def attribute(value):
    cases = catalog()
    scenario, steps = value['scenario'], value['steps']
    if scenario == 'predecessor':
        # No step between these transactions changes the observed package state.
        order = ['version-fixture-install', *RULES['17'][1], *RULES['19'][1],
                 'rollback-remove-successor', *RULES['56'][1], *RULES['57'][1], *RULES['66'][1],
                 'final-predecessor-cleanup', *RULES['18'][1], 'purge']
        require([s['stage'] for s in steps] == order and all(
            a['after'] == b['before'] for a, b in zip(steps, steps[1:])), 'broken predecessor sequence')
        require(steps[0]['command'] == predecessor_install() and steps[0]['exitStatus'] == 0
                and state_is('purged', {}, steps[0]['before']), 'unexpected predecessor installation')
        for step in steps:
            if step['stage'] in ('rollback-remove-successor', 'final-predecessor-cleanup', 'purge'):
                require(step['command'] == ['dpkg', '--purge', PACKAGE] and step['exitStatus'] == 0
                        and state_is('purged', {}, step['after']), 'incomplete predecessor cleanup')
    if scenario == 'compression-signing':
        # Each supported installation needs its own purge. Without zlib the
        # preinstall guard refuses gzip before any module is installed.
        refused = 'refuse-native-gzip-without-zlib'
        events = [step for step in steps if step['stage'] == refused
                  or step['stage'].startswith(('signed-install-', 'remove-'))]
        gzip_refused = False
        for purge in RULES['22'][1]:
            suffix = purge.removeprefix('remove-')
            require(events, 'missing compression observation')
            step = events.pop(0)
            require(step['command'] == ['dpkg', '-i', '/candidate/'+DEB], 'wrong compression package')
            if suffix == '.ko.gz' and step['stage'] == refused:
                require(step['exitStatus'] == 1 and state_is('preinstall-refused', {}, step['after']),
                        'invalid gzip refusal')
                gzip_refused = True
                continue
            require(step['stage'] == 'signed-install-'+suffix and step['exitStatus'] == 0
                    and signed_state(step['after'], suffix), 'invalid signed installation')
            require(events and events.pop(0)['stage'] == purge, 'missing signed purge')
        require(not events, 'unexpected compression observation')
    attributed = []
    for case_id, (owner, stages) in RULES.items():
        if owner != scenario:
            continue
        case = cases[case_id]
        if owner == 'compression-signing' and gzip_refused:
            stages = [stage for stage in stages if stage != 'remove-.ko.gz']
        indices = []
        for stage in stages:
            matched = [(i, step) for i, step in enumerate(steps) if step['stage'] == stage]
            count = 2 if case_id == '61' else 1
            require(len(matched) == count, 'missing/duplicate obligation stage: '+case_id+' '+stage)
            for index, step in matched:
                if case_id == '17' and stage != 'passive-version-upgrade':
                    check_admission(step, steps[0]['after'])
                    indices.append(index)
                    continue
                require(starting_context(case_id, step), 'obligation starting context differs: '+case_id)
                require(command_is(case_id, step), 'obligation command differs: '+case_id)
                require(step['exitStatus'] == case['exitStatus'], 'obligation exit differs: '+case_id)
                expected = case['expectedState']
                if expected == 'absent':
                    expected = cleanup_state(step['command'][1])
                require(state_is(expected, step['before'], step['after']),
                        'obligation state differs: '+case_id+' '+stage)
                indices.append(index)
        attributed.append({'caseId': case_id, 'stepIndices': indices,
                           'evidenceClass': case['evidenceClass'], 'expectedState': case['expectedState']})
    if scenario == 'header-profiles':
        for kernel in KERNELS:
            for profile in (0, 1):
                stages = ['build-'+kernel+'-'+str(profile)]
                stages += ['validate-'+kernel+'-'+module+'-'+str(profile) for module in
                           (('rp1_gpclk_dkms', 'rp1_route_controller') if profile else ('rp1_gpclk_dkms',))]
                require(all(sum(step['stage'] == stage and step['exitStatus'] == 0 for step in steps) == 1
                            for stage in stages), 'header/profile execution missing')
    if scenario == 'unpack-recovery':
        require([step['stage'] for step in steps] == ['interrupted-before-configure', 'recover-configure', 'purge'], 'unpack recovery stages differ')
    final = {'clean-cycle': 'final-purge', 'foreign-state': 'purge-restored-fixture',
             'packaged-runtime-baseline': 'purge-after-payload-check',
             'compression-signing': 'remove-.ko.zst'}
    if scenario not in ('header-profiles', 'predecessor'):
        require(steps[-1]['stage'] == final.get(scenario, 'purge') and steps[-1]['exitStatus'] == 0
                and steps[-1]['command'] == ['dpkg', '--purge', PACKAGE]
                and state_is('purged', steps[-1]['before'], steps[-1]['after']), 'final cleanup stage missing')
    return attributed
