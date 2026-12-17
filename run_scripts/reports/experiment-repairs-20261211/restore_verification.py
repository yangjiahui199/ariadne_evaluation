"""Restore verification permissions and empty directories from the published layout."""

import argparse
from functools import lru_cache
import gzip
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tarfile


@lru_cache(maxsize=262144)
def resolved_parent(parent):
    return parent.resolve()


def safe_path(repo, relative):
    relative = Path(relative)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError(f'Invalid archived path: {relative}')
    path = repo / relative
    if not resolved_parent(path.parent).is_relative_to(repo):
        raise ValueError(f'Archived path escapes repository: {relative}')
    return path


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def tree_signature(root, entries):
    digest = hashlib.sha256()
    for parent, directories, files in os.walk(root, followlinks=False):
        directories.sort()
        for name in sorted([*directories, *files]):
            path = Path(parent) / name
            relative = str(path.relative_to(root))
            info = path.lstat()
            value = (['not-regular', entries[relative]['raw_mode'], entries[relative]['inode']]
                     if stat.S_ISFIFO(info.st_mode) and relative in entries else
                     os.readlink(path) if stat.S_ISLNK(info.st_mode) else
                     'directory' if stat.S_ISDIR(info.st_mode) else
                     entries[relative]['sha256'] if relative in entries else sha256(path))
            digest.update(json.dumps([relative, stat.S_IMODE(info.st_mode), value],
                                     ensure_ascii=True).encode() + b'\n')
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--check', action='store_true', help='Check without modifying files')
    parser.add_argument('--restore-bytes', action='store_true',
                        help='Also restore missing or checkout-converted files from archived Git blobs')
    args = parser.parse_args()
    if args.check and args.restore_bytes:
        parser.error('--check and --restore-bytes cannot be combined')
    repo = args.repo.resolve()
    layout_path = Path(__file__).with_name('verification-layout.json.gz')
    with gzip.open(layout_path, 'rt') as stream:
        layout = json.load(stream)
    checked = []
    repairs = []
    roots = []
    archives = {}
    fifo_inodes = []
    for verification in layout['verifications']:
        root = safe_path(repo, verification['root'])
        marker = json.loads((root.parent / 'success.json').read_text())
        if marker.get('verification_signature') != verification['expected_signature']:
            raise ValueError(f'Verification marker differs from archive: {root}')
        entries = {entry['path']: entry for entry in verification['entries']}
        roots.append((root, verification, entries))
        for entry in verification['entries']:
            path = safe_path(repo, str(Path(verification['root']) / entry['path']))
            try:
                info = path.lstat()
            except FileNotFoundError:
                info = None
            if entry['kind'] == 'directory':
                if info is not None and not stat.S_ISDIR(info.st_mode):
                    raise ValueError(f'Directory type mismatch: {path}')
                if info is None and args.check:
                    raise ValueError(f'Missing directory: {path}')
            elif entry['kind'] == 'symlink':
                if info is None or not stat.S_ISLNK(info.st_mode) or os.readlink(path) != entry['target']:
                    raise ValueError(f'Symlink mismatch: {path}')
            elif entry['kind'] == 'fifo':
                if info is not None and not stat.S_ISFIFO(info.st_mode):
                    raise ValueError(f'FIFO type mismatch: {path}')
                if info is None and args.check:
                    raise ValueError(f'Missing FIFO: {path}')
                fifo_inodes.append({'path': str(path.relative_to(repo)),
                                    'original_inode': entry['inode'],
                                    'actual_inode': info.st_ino if info is not None else None})
            else:
                if info is not None and not stat.S_ISREG(info.st_mode):
                    raise ValueError(f'File type mismatch: {path}')
                if info is None or sha256(path) != entry['sha256']:
                    if not args.restore_bytes and (info is not None or 'archive' not in entry):
                        raise ValueError(f'File content mismatch: {path}; use --restore-bytes to restore archived bytes')
                    if 'archive' in entry:
                        archive_path = safe_path(repo, entry['archive'])
                        if entry['archive'] not in archives:
                            archives[entry['archive']] = tarfile.open(archive_path, 'r:gz')
                        with archives[entry['archive']].extractfile(entry['archive_member']) as stream:
                            data = stream.read()
                    else:
                        result = subprocess.run(['git', '-C', str(repo), 'cat-file', 'blob', entry['oid']],
                                                capture_output=True, check=True)
                        data = result.stdout
                    if hashlib.sha256(data).hexdigest() != entry['sha256']:
                        raise ValueError(f'Archived Git blob mismatch: {path}')
                    repairs.append((path, data))
            if args.check and info is not None and stat.S_IMODE(info.st_mode) != entry['mode']:
                raise ValueError(f'Permission mismatch: {path}')
            checked.append((path, entry))
    if not args.check:
        for path, entry in sorted(checked, key=lambda item: len(item[0].parts)):
            if entry['kind'] == 'directory':
                path.mkdir(parents=True, exist_ok=True)
        for path, data in repairs:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        for path, entry in checked:
            if entry['kind'] == 'fifo' and not path.exists():
                os.mkfifo(path, entry['mode'])
        for path, entry in checked:
            if entry['kind'] != 'symlink':
                path.chmod(entry['mode'])
    for root, verification, entries in roots:
        if tree_signature(root, entries) != verification['expected_signature']:
            raise ValueError(f'Verification signature mismatch: {root}')
    for entry in fifo_inodes:
        entry['actual_inode'] = safe_path(repo, entry['path']).lstat().st_ino
    print(json.dumps({'status': 'passed', 'verifications': len(roots),
                      'portable_signature_trees': sum(not any(e['kind'] == 'fifo' for e in entries.values())
                                                      for _, _, entries in roots),
                      'entries': len(checked), 'restored_files': len(repairs),
                      'fifo_inode_metadata': fifo_inodes}, ensure_ascii=False))
    for archive in archives.values():
        archive.close()


if __name__ == '__main__':
    main()
