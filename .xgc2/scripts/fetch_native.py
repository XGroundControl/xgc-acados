#!/usr/bin/env python3
"""Export the exact reviewed native build inputs without recursive checkouts."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess as sp
import tempfile

# key, public source, parent Git object, parent-relative mount, commit, tree
REPOS = [
    ('acados', 'acados/acados', '', '', '503364817c872d474ab5bed219c26760ac267769', '15a7e5e4a204f349172fc95922d8929fc0037c97'),
    ('blasfeo', 'giaf/blasfeo', 'acados', 'external/blasfeo', 'd6251233923c9b475fe894fb729fb63ab693e301', '40ac373eb3d11c3edf964a83d7dae28ee64541bc'),
    ('hpipm', 'giaf/hpipm', 'acados', 'external/hpipm', 'e3a56c1caddd7f12d125d84f337b9a9e5c186271', '6b40851d66b3dc4a74661c10fdf244abda8d0a62'),
    ('osqp', 'osqp/osqp', 'acados', 'external/osqp', '0dd00a578cf1c2691c5c379965d504c75bf6cfad', '871bccf18d769cac83b0b19fdf3ef697452c6cef'),
    ('qdldl', 'osqp/qdldl', 'osqp', 'lin_sys/direct/qdldl/qdldl_sources', '7d16b70a10a152682204d745d814b6eb63dc5cd2', '1b01d63a2cd59c87a8f7f0d0f28ec0f50a34859b'),
    ('qpoases', 'acados/qpOASES', 'acados', 'external/qpoases', '125e94fa638f00350608871fc165789b1d1762f1', 'a5bf942306309add0b18dedd08ec7448ffb912e8'),
    ('catch', 'catchorg/Catch2', 'acados', 'external/catch', 'f3da715b4a4d075ea2f03b5908b360c64bff8cb0', 'e9762360f39a064850a36dc965f0dc46ad7343b7'),
]
GIT_ENV = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_NO_LAZY_FETCH='1',
               GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1', GIT_ALLOW_PROTOCOL='https')


def git(repo, *args):
    return sp.check_output(['git', '-C', str(repo), '-c', 'credential.helper=', *args],
                           env=GIT_ENV).decode().strip()


def tree_digest(root):
    digest = sha256()
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError('Unexpected non-regular input: ' + str(path))
        if path.is_file():
            digest.update(path.relative_to(root).as_posix().encode() + b'\0')
            digest.update(sha256(path.read_bytes()).digest())
            digest.update(b'1' if path.stat().st_mode & 0o111 else b'0')
    return digest.hexdigest()


def export(output, cache, network=False):
    records = {}
    for key, project, parent, dest, commit, tree in REPOS:
        repository = cache / key
        if not repository.exists():
            if not network:
                raise ValueError('Missing local source: ' + key)
            repository.mkdir()
            git(repository, 'init', '--bare', '-q')
            git(repository, 'fetch', '-q', '--depth=1', '--no-tags', '--no-recurse-submodules',
                'https://github.com/' + project + '.git', commit)
        if git(repository, 'rev-parse', commit + '^{tree}') != tree:
            raise ValueError('Source tree drift: ' + project)
        if parent:
            parent_repo, parent_commit, parent_dir = records[parent]
            line = git(parent_repo, 'ls-tree', parent_commit, '--', dest)
            if line != '160000 commit {}\t{}'.format(commit, dest):
                raise ValueError('Upstream dependency pin changed: ' + dest)
            target = parent_dir / dest
        else:
            target = output
        records[key] = (repository, commit, target)
        target.mkdir(parents=True, exist_ok=True)
        select = []
        if key == 'acados':
            select = ['CMakeLists.txt', 'cmake', 'acados', 'interfaces/acados_c',
                      'external/CMakeLists.txt', 'examples/c', 'test', 'LICENSE']
        elif key == 'hpipm':
            select = ['.', ':(exclude)experimental']
        with tempfile.TemporaryFile() as archive:
            sp.run(['git', '-C', str(repository), 'archive', '--format=tar', commit, '--'] + select,
                   env=GIT_ENV, stdout=archive, check=True)
            archive.seek(0)
            sp.run(['tar', '--no-same-owner', '-C', str(target), '-xf', '-'], stdin=archive, check=True)
        print(key, commit, flush=True)
    actual = tree_digest(output)
    print('native input SHA256', actual)
    if actual != SOURCE_SHA256:
        raise ValueError('The assembled native source is not the reviewed tree.')


SOURCE_SHA256 = '84ed33129699e887c955ba9b41158a18527d671207c183f992cbfb210bc6e776'

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--cache', type=Path)
    mode.add_argument('--network', action='store_true')
    mode.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        if not args.output.is_dir() or args.output.is_symlink() or tree_digest(args.output) != SOURCE_SHA256:
            raise SystemExit('Invalid native source export')
    else:
        if args.output.exists() or args.output.is_symlink():
            raise SystemExit('Native source destination must be new')
        args.output.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=str(args.output.parent)) as temp:
            area = Path(temp)
            export(area / 'source', args.cache or area, args.network)
            (area / 'source').rename(args.output)
