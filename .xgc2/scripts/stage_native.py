#!/usr/bin/env python3
"""Package the individually reviewed native SDK paths and their notices."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from fetch_native import SOURCE_SHA256, tree_digest
from native_notices import ACADOS_COMMIT, NOTICE_SPECS, QPOASES_COMMIT, collect_source

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROOT = 'opt/xgc/acados'
LIBLINKS = {
    'lib/libblasfeo.so': 'libblasfeo.so.0',
    'lib/libblasfeo.so.0': 'libblasfeo.so.0.1.4.2',
}
ALLOWED = frozenset((HERE / 'native-files.txt').read_text().splitlines())


def files(directory):
    items = set()
    for f in directory.rglob('*'):
        path = f.relative_to(directory).as_posix()
        if f.is_symlink():
            if path not in LIBLINKS or os.readlink(str(f)) != LIBLINKS[path] or not f.is_file():
                raise ValueError('Unexpected symbolic link: ' + path)
        elif f.is_dir():
            continue
        elif not f.is_file():
            raise ValueError('Unexpected special file: ' + path)
        items.add(path)
    return items


def inspect(stage, arch):
    if not stage.is_dir() or stage.is_symlink():
        raise ValueError('Invalid stage root')
    actual = files(stage)
    if actual != ALLOWED:
        raise ValueError('Unreviewed SDK path set: ' + ', '.join(sorted(actual ^ ALLOWED)))
    for path in LIBLINKS:
        if not (stage / path).is_symlink():
            raise ValueError('Missing SONAME link: ' + path)
    for path in ALLOWED:
        if path.endswith(('.h', '.cmake')) and b'\0' in (stage / path).read_bytes():
            raise ValueError('Unexpected binary header or CMake input: ' + path)
    if (stage / 'lib/git_commit_hash').read_text().strip() != ACADOS_COMMIT:
        raise ValueError('Wrong source identity')
    arch_name = {'amd64': 'Advanced Micro Devices X86-64', 'arm64': 'AArch64'}[arch]
    external = set()
    for path in sorted(ALLOWED):
        if not path.startswith('lib/lib') or path in LIBLINKS:
            continue
        obj = str(stage / path)
        header = subprocess.check_output(['readelf', '-h', obj], universal_newlines=True)
        machine = set(re.findall(r'Machine:\s+([^\n]+)', header))
        if machine != {arch_name}:
            raise ValueError('Architecture mismatch: ' + path)
        if path.endswith('.a'):
            continue
        dynamic = subprocess.check_output(['readelf', '-d', obj], universal_newlines=True)
        if re.search(r'\((?:RPATH|RUNPATH)\)', dynamic):
            raise ValueError('Unexpected runtime search path: ' + path)
        needed = set(re.findall(r'\(NEEDED\).*?\[([^]]+)\]', dynamic))
        if path == 'lib/libacados.so' and 'libqpOASES_e.so' not in needed:
            raise ValueError('The qpOASES library must remain replaceable')
        external.update(x for x in needed if 'lib/' + x not in ALLOWED)
    return external


def dependencies(external, suite):
    shared = {lib: 'libc6' for lib in ('libc.so.6', 'libm.so.6', 'libdl.so.2', 'librt.so.1',
                                         'libpthread.so.0', 'ld-linux-aarch64.so.1', 'ld-linux-x86-64.so.2')}
    shared.update({'libgcc_s.so.1': 'libgcc1' if suite == 'bionic' else 'libgcc-s1',
                   'libgomp.so.1': 'libgomp1', 'libstdc++.so.6': 'libstdc++6'})
    unknown = external.difference(shared)
    if unknown:
        raise ValueError('Unreviewed library dependency: ' + ', '.join(sorted(unknown)))
    return ', '.join(sorted({shared[item] for item in external}))


def notices(source, root, docs):
    store = root / 'legal-notices/native'
    qdir = root / 'corresponding-source/qpoases'
    manifest = collect_source(source, store, qdir)
    info = manifest['qpoases_source']
    if info['commit'] != QPOASES_COMMIT:
        raise ValueError('qpOASES pin mismatch')
    text = [
        'acados native libraries, headers and CMake configuration',
        'Source https://github.com/acados/acados at ' + ACADOS_COMMIT,
        'Each component retains the license listed below.',
        'qpOASES is dynamically linked. Its corresponding source and instructions',
        'are installed under /opt/xgc/acados/corresponding-source/qpoases.',
        'Source archive SHA256 ' + info['archive_sha256'],
        '',
    ]
    for spec in NOTICE_SPECS:
        data = (store / spec['output_name']).read_bytes()
        if sha256(data).hexdigest() != spec['sha256']:
            raise ValueError('Changed license text: ' + spec['component'])
        text.extend([spec['component'] + ' (' + spec['license'] + ')', data.decode('utf-8'), ''])
    text.extend(['Packaging scripts and documentation only', (REPO / 'NOTICE').read_text(),
                 (REPO / 'LICENSE').read_text()])
    (docs / 'copyright').write_text('\n'.join(text))


def stage_native(source, stage, pkg, arch, suite, version):
    if tree_digest(source) != SOURCE_SHA256:
        raise ValueError('Source does not match the approved component set')
    if pkg.exists() or pkg.is_symlink():
        raise ValueError('Package destination already exists')
    native = stage / ROOT
    external = inspect(native, arch)
    deps = dependencies(external, suite)
    root = pkg / ROOT
    docs = pkg / 'usr/share/doc/xgc-acados'
    docs.mkdir(parents=True)
    for path in sorted(ALLOWED):
        dst = root / path
        dst.parent.mkdir(exist_ok=True, parents=True)
        if path in LIBLINKS:
            dst.symlink_to(LIBLINKS[path])
        else:
            shutil.copyfile(str(native / path), str(dst))
    cmake_dir = pkg / 'usr/lib/cmake/xgc_acados'
    cmake_dir.mkdir(parents=True)
    for cmake_name in ('xgc_acadosConfig.cmake', 'xgc_acadosConfigVersion.cmake'):
        shutil.copyfile(str(HERE / cmake_name), str(cmake_dir / cmake_name))
    loader = pkg / 'etc/ld.so.conf.d/xgc-acados.conf'
    loader.parent.mkdir(parents=True)
    loader.write_text('/' + ROOT + '/lib\n')
    lock = (REPO / 'acados.lock').read_text()
    if ('ACADOS_SHA=' + ACADOS_COMMIT) not in lock.splitlines():
        raise ValueError('Mismatched solver revision')
    (root / 'acados.lock').write_text(lock.rstrip() + '\nXGC_PACKAGE_VERSION=' + version + '\n')
    notices(source, root, docs)
    for staged in sorted(pkg.rglob('*')):
        rel = staged.relative_to(pkg).as_posix()
        if 'xgc2' in rel.lower():
            raise ValueError('Unexpected legacy xgc2 path in staged package: ' + rel)
    (pkg / 'DEBIAN').mkdir()
    (pkg / 'DEBIAN/control').write_text(
        'Package: xgc-acados\nVersion: {}~{}\nSection: devel\nPriority: optional\nArchitecture: {}\n'
        'Maintainer: XGroundControl Maintainers <apt@xgroundcontrol.com>\nDepends: {}\n'
        'Conflicts: ros-noetic-xgc2-acados\nReplaces: ros-noetic-xgc2-acados\n'
        'Description: Native acados optimization libraries and C/C++ headers\n'
        ' Includes CMake targets, shared libraries and qpOASES corresponding source.\n'.format(
            version, suite, arch, deps))
    (pkg / 'DEBIAN/triggers').write_text('activate-noawait ldconfig\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('stage', type=Path)
    parser.add_argument('package', type=Path)
    parser.add_argument('--architecture', choices=['amd64', 'arm64'], required=True)
    parser.add_argument('--distribution', choices=['bionic', 'focal', 'jammy', 'noble'], required=True)
    opts = parser.parse_args()
    version = re.search(r'^version: ([0-9]+\.[0-9]+\.[0-9]+-[1-9][0-9]*)$',
                        (REPO / '.xgc2/product.yml').read_text(), re.M)
    if not version:
        raise SystemExit('Missing package version')
    stage_native(opts.source, opts.stage, opts.package, opts.architecture, opts.distribution, version.group(1))
