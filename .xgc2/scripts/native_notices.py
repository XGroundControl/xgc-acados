#!/usr/bin/env python3
"""Collect pinned native solver licenses and complete qpOASES source."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tarfile

ACADOS_COMMIT = '503364817c872d474ab5bed219c26760ac267769'
QPOASES_COMMIT = '125e94fa638f00350608871fc165789b1d1762f1'

NOTICE_SPECS = [
    {
        'component': 'acados', 'source_path': 'LICENSE', 'output_name': 'acados-LICENSE',
        'license': 'BSD-2-Clause', 'sha256': '43c978e77d8d3721cbd701539724b3460e68f9d0dddfad76902237dc706f7fcc',
        'role': 'native solver library, public C headers and CMake metadata',
    },
    {
        'component': 'blasfeo', 'source_path': 'external/blasfeo/LICENSE.txt', 'output_name': 'blasfeo-LICENSE.txt',
        'license': 'BSD-2-Clause', 'sha256': '03bf34700337cb892d143a84398e43319a11cab1494fd78aa047b55972129542',
        'role': 'linked linear-algebra library and public headers',
    },
    {
        'component': 'hpipm', 'source_path': 'external/hpipm/LICENSE.txt', 'output_name': 'hpipm-LICENSE.txt',
        'license': 'BSD-2-Clause', 'sha256': '9d35e846dd1c2f122c7edf1512cf2952c14574c3b773be76c3d1e4ad749d9d07',
        'role': 'linked QP solver library and public headers',
    },
    {
        'component': 'qpoases', 'source_path': 'external/qpoases/LICENSE.txt', 'output_name': 'qpoases-LICENSE.txt',
        'license': 'LGPL-2.1-or-later', 'sha256': '5df07007198989c622f5d41de8d703e7bef3d0e79d62e24332ee739a452af62a',
        'role': 'dynamically linked dense-QP solver library and public headers',
    },
    {
        'component': 'osqp', 'source_path': 'external/osqp/LICENSE', 'output_name': 'osqp-LICENSE',
        'license': 'Apache-2.0', 'sha256': 'ae5e69b1fea4c316b80e4bc2cb49ac82c0e9b34785415e128e00c975bd10f687',
        'role': 'linked QP solver library, static archive and public headers',
    },
    {
        'component': 'osqp-notice', 'source_path': 'external/osqp/NOTICE', 'output_name': 'osqp-NOTICE',
        'license': 'redistribution notice', 'sha256': '3fdcb6e49c21d6aee32e1b09c7a9f7890511cdef83abe141915036f1f49f8dd6',
        'role': 'required OSQP redistribution notice naming QDLDL and AMD',
    },
    {
        'component': 'osqp-amd', 'source_path': 'external/osqp/lin_sys/direct/qdldl/amd/LICENSE', 'output_name': 'osqp-amd-LICENSE',
        'license': 'BSD-3-Clause', 'sha256': '09d5c2e5ee64fd5fd338ca8d0fce940385ef61bb0d36b855531a675a46176f00',
        'role': 'AMD ordering code used by the OSQP linear solver',
    },
    {
        'component': 'qdldl', 'source_path': 'external/osqp/lin_sys/direct/qdldl/qdldl_sources/LICENSE', 'output_name': 'qdldl-LICENSE',
        'license': 'Apache-2.0', 'sha256': 'c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4',
        'role': 'linked QDLDL solver library, static archive and public headers',
    },
]


def sha256_file(path):
    h = hashlib.sha256()
    with open(str(path), 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def read_text_bytes(path):
    return path.read_bytes().replace(b'\r\n', b'\n').replace(b'\r', b'\n').decode('utf-8')


def clean_dir(path):
    if path.exists():
        if not path.is_dir() or path.is_symlink():
            raise RuntimeError('refusing to replace non-directory: ' + str(path))
        shutil.rmtree(str(path))
    path.mkdir(parents=True)


def collect_source(source_dir, notice_dir, source_out):
    source_dir = Path(source_dir)
    notice_dir = Path(notice_dir)
    source_out = Path(source_out)
    if not (source_dir / 'LICENSE').is_file():
        raise SystemExit('source directory is not an acados checkout: ' + str(source_dir))
    clean_dir(notice_dir)
    rows = []
    errors = []
    for spec in NOTICE_SPECS:
        src = source_dir / spec['source_path']
        if not src.is_file():
            errors.append('missing {} evidence file: {}'.format(spec['component'], spec['source_path']))
            continue
        digest = sha256_file(src)
        if digest != spec['sha256']:
            errors.append('{} evidence hash drift: {} sha256 {} != pinned {}'.format(
                spec['component'], spec['source_path'], digest, spec['sha256']))
            continue
        dest = notice_dir / spec['output_name']
        shutil.copyfile(str(src), str(dest))
        os.chmod(str(dest), 0o644)
        row = dict(spec)
        row.update({'bytes': src.stat().st_size, 'package_path': 'opt/xgc/acados/legal-notices/native/' + spec['output_name']})
        rows.append(row)
    if errors:
        raise SystemExit('\n'.join(errors))
    source_manifest = bundle_qpoases_source(source_dir / 'external/qpoases', source_out)
    manifest = {
        'schema': 'xgc.acados-native-notices.v1',
        'acados_commit': ACADOS_COMMIT,
        'notices': rows,
        'qpoases_source': source_manifest,
    }
    (notice_dir / 'NOTICE-MANIFEST.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
    return manifest


def bundle_qpoases_source(source_dir, out_dir):
    source_dir = Path(source_dir)
    out_dir = Path(out_dir)
    if not (source_dir / 'LICENSE.txt').is_file():
        raise SystemExit('missing qpOASES source tree: ' + str(source_dir))
    clean_dir(out_dir)
    prefix = 'qpoases-' + QPOASES_COMMIT
    archive = out_dir / (prefix + '-source.tar.gz')
    entries = []
    for base, dirs, files in os.walk(str(source_dir)):
        dirs[:] = sorted(d for d in dirs if d not in {'.git', 'build', 'debian'})
        for name in sorted(files):
            rel = (Path(base) / name).relative_to(source_dir).as_posix()
            if rel == '.git' or rel.startswith('.git/'):
                continue
            if '/.git/' in rel or rel.endswith('/.git'):
                continue
            p = source_dir / rel
            st = p.lstat()
            if not stat.S_ISREG(st.st_mode):
                raise SystemExit('unsafe non-regular qpOASES source entry: ' + rel)
            entries.append((rel, p, st))
    entries.sort(key=lambda row: row[0])
    with open(str(archive), 'wb') as raw:
        with gzip.GzipFile(filename='', mode='wb', fileobj=raw, compresslevel=9, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode='w', format=tarfile.GNU_FORMAT) as tar:
                for rel, p, st in entries:
                    info = tarfile.TarInfo(prefix + '/' + rel)
                    info.size = st.st_size
                    info.mode = 0o755 if st.st_mode & 0o111 else 0o644
                    info.mtime = 0
                    info.uid = info.gid = 0
                    info.uname = info.gname = 'root'
                    with open(str(p), 'rb') as f:
                        tar.addfile(info, f)
    archive_sha = sha256_file(archive)
    license_sha = sha256_file(source_dir / 'LICENSE.txt')
    build = '''# qpOASES_e corresponding source and relinking notes

Upstream https://github.com/acados/qpOASES
Exact commit: {commit}
License: GNU Lesser General Public License v2.1 or later; see `LICENSE.txt` in the archive.

The xgc-acados native payload links qpOASES_e dynamically. `libacados.so` has
a DT_NEEDED entry for `libqpOASES_e.so`; recipients can rebuild or modify this
exact source and substitute the resulting shared library at load time.

Build:

    tar -xzf {archive_name}
    cmake -S {prefix} -B build-qpoases -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=ON -DQPOASES_BUILD_EXAMPLES=OFF
    cmake --build build-qpoases --parallel 2

Put the resulting `libqpOASES_e.so` earlier in `LD_LIBRARY_PATH` or use it in a
separate test installation. Do not overwrite the library in-place on a robot.
'''.format(commit=QPOASES_COMMIT, archive_name=archive.name, prefix=prefix)
    (out_dir / 'BUILD.md').write_text(build)
    manifest = {
        'schema': 'xgc.acados-corresponding-source.v1',
        'component': 'qpOASES_e',
        'upstream': 'https://github.com/acados/qpOASES',
        'commit': QPOASES_COMMIT,
        'license': 'LGPL-2.1-or-later',
        'license_sha256': license_sha,
        'archive': archive.name,
        'archive_sha256': archive_sha,
        'archive_size': archive.stat().st_size,
        'file_count': len(entries),
        'dynamic_relinking': {
            'consumer': 'opt/xgc/acados/lib/libacados.so',
            'needed': 'libqpOASES_e.so',
            'replacement_library': 'opt/xgc/acados/lib/libqpOASES_e.so',
        },
    }
    (out_dir / 'SOURCE-MANIFEST.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
    sums = '{}  {}\n'.format(archive_sha, archive.name)
    sums += '{}  BUILD.md\n'.format(sha256_file(out_dir / 'BUILD.md'))
    sums += '{}  SOURCE-MANIFEST.json\n'.format(sha256_file(out_dir / 'SOURCE-MANIFEST.json'))
    (out_dir / 'SOURCE-SHA256SUMS').write_text(sums)
    return manifest
