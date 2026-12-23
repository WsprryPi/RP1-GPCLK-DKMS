#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Canonical validation for the exact runtime-profile binding."""
import hashlib
import json
import re

from runtime_layout import INVENTORY, MODULES

CONTRACT = 'rp1-gpclk-runtime-binding-v1'
from version_identity import VERSION as PRODUCT_VERSION, COMPATIBILITY
from runtime_layout import SCRIPT_COMPANION as APPLICATION, PACKAGE_COMPANION
EXTERNAL_PATHS = {APPLICATION}


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
        separators=(',', ':')).encode()).hexdigest()


def validate(binding, *, product_version=PRODUCT_VERSION):
    fields = {'schemaVersion', 'contract', 'productVersion',
        'compatibilityIdentities', 'sourceCommit', 'kernel', 'files', 'modules',
        'externalFiles', 'uapiSha256', 'controllerNoteSha256',
        'consumerNoteSha256', 'artifactSetSha256'}
    if (not isinstance(binding, dict) or set(binding) != fields or
            type(binding.get('schemaVersion')) is not int or binding['schemaVersion'] != 1 or
            binding.get('contract') != CONTRACT or binding.get('productVersion') != product_version or
            not isinstance(binding.get('kernel'), str) or
            not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+~-]{0,127}', binding['kernel']) or
            binding.get('compatibilityIdentities') != {route: f'v{product_version}-rp1-{route}' for route in ('gpio4', 'gpio20')} or
            not isinstance(binding.get('sourceCommit'), str) or
            not re.fullmatch('[0-9a-f]{40}', binding['sourceCommit']) or
            not isinstance(binding.get('files'), dict) or set(binding['files']) != set(INVENTORY) or
            not isinstance(binding.get('modules'), dict) or set(binding['modules']) != set(MODULES) or
            not isinstance(binding.get('externalFiles'), dict) or set(binding['externalFiles']) not in (EXTERNAL_PATHS, {PACKAGE_COMPANION}) or
            not isinstance(binding.get('uapiSha256'), dict) or
            set(binding['uapiSha256']) != {'consumer', 'controller'}):
        raise ValueError('runtime binding schema/identity mismatch')
    module_fields = {'name', 'path', 'installedFileSha256', 'decompressedElfSha256',
                     'compression', 'buildNoteSha256', 'version', 'kernel'}
    kernel = binding['kernel']
    for name, module in binding['modules'].items():
        suffix = r'\.ko(?:\.(?:xz|gz|zst|bz2))?'
        if (not isinstance(module, dict) or set(module) != module_fields or
                module.get('name') != name or module.get('kernel') != kernel or
                module.get('version') != product_version or
                module.get('compression') not in {'none', 'xz', 'gz', 'zst', 'bz2'} or
                not re.fullmatch(rf'/lib/modules/{re.escape(kernel)}/updates/dkms/{re.escape(name)}{suffix}',
                                 module.get('path', ''))):
            raise ValueError('runtime binding module identity mismatch')
        expected_compression = ('none' if module['path'].endswith('.ko')
                                else module['path'].rsplit('.', 1)[1])
        if module['compression'] != expected_compression:
            raise ValueError('runtime binding module compression mismatch')
    digests = (list(binding['files'].values()) + list(binding['externalFiles'].values()) +
               [module[field] for module in binding['modules'].values()
                for field in ('installedFileSha256', 'decompressedElfSha256', 'buildNoteSha256')] +
               list(binding['uapiSha256'].values()) + [binding['controllerNoteSha256'],
               binding['consumerNoteSha256'], binding['artifactSetSha256']])
    if any(not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value)
           for value in digests):
        raise ValueError('runtime binding digest schema')
    if (binding['uapiSha256']['consumer'] != binding['files'][
            '/usr/lib/rp1-gpclk-dkms/runtime-uapi/rp1_gpclk.h'] or
            binding['uapiSha256']['controller'] != binding['files'][
            '/usr/lib/rp1-gpclk-dkms/runtime-uapi/rp1_route_admin.h']):
        raise ValueError('runtime binding UAPI identity mismatch')
    if (binding['controllerNoteSha256'] != binding['modules']['rp1_route_controller']['buildNoteSha256'] or
            binding['consumerNoteSha256'] != binding['modules']['rp1_gpclk_dkms']['buildNoteSha256']):
        raise ValueError('runtime binding module note identity mismatch')
    identity = dict(binding)
    identity.pop('artifactSetSha256')
    if canonical_digest(identity) != binding['artifactSetSha256']:
        raise ValueError('runtime binding artifact-set digest mismatch')
    return binding


# Retirement only. Each entry requires the active-runtime release test.
# A package receipt has no Git identity, so check its exact Debian revision
# separately and authenticate the source against the runtime binding.
PREDECESSORS = {
    '2.0.5': ('39ee92fa4cbac10c5bfe265e050d597848a1b725', '2.0.5-1'),
    '2.0.4': ('9a7b24f6ca141ac64235aec26c406480995558d6', '2.0.4-1'),
    '2.0.3': ('4120fa3509ecf6cd048f02c3075384f18a7dc3ea', '2.0.3-1'),
    '2.0.0': ('8a724016587a3ecccf038ee26067c01c15c8473f', '2.0.0-1'),
    '2.0.2': ('45c1bba8d545a9596d5b72a75178cc8580b14908', '2.0.2-1'),
    '2.0.1': ('1f2aeb641279888ab06733db0eb8b017d10ebc14', '2.0.1-1'),
}


def validate_for_update(binding):
    if isinstance(binding, dict):
        version = binding.get('productVersion')
        if version == PRODUCT_VERSION:
            return validate(binding)
        if isinstance(version, str) and version in PREDECESSORS and binding.get('sourceCommit') == PREDECESSORS[version][0]:
            value = validate(binding, product_version=version)
            if version == '2.0.0' and set(value['externalFiles']) != EXTERNAL_PATHS:
                raise ValueError('unsupported predecessor application layout')
            return value
    raise ValueError('unsupported predecessor runtime identity; use the owning provider for recovery')


def validate_for_removal(binding):
    return validate_for_update(binding)
