"""Restore archived verification permissions, or verify them with --check."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat


def signature(root):
    digest = hashlib.sha256()
    for parent, directories, files in os.walk(root, followlinks=False):
        directories.sort()
        for name in sorted([*directories, *files]):
            path = Path(parent) / name
            info = path.lstat()
            value = (os.readlink(path) if stat.S_ISLNK(info.st_mode) else
                     'directory' if stat.S_ISDIR(info.st_mode) else
                     hashlib.sha256(path.read_bytes()).hexdigest())
            digest.update(json.dumps([str(path.relative_to(root)), stat.S_IMODE(info.st_mode), value],
                                     ensure_ascii=True).encode() + b'\n')
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[5])
    parser.add_argument('--check', action='store_true', help='Verify contents and modes without changing files')
    args = parser.parse_args()
    repo = args.repo.resolve()
    layout = json.loads((Path(__file__).resolve().parent.parent / 'verification-layout.json').read_text())
    checked = []
    # Check every path and all content before changing any permission.
    for verification in layout['verifications']:
        root = (repo / verification['root']).resolve()
        if not root.is_relative_to(repo):
            raise ValueError(f'Verification root outside repository: {root}')
        marker = json.loads((root.parent / 'success.json').read_text())
        if marker['verification_signature'] != verification['expected_signature']:
            raise ValueError(f'Verification marker has changed: {root}')
        for entry in verification['entries']:
            relative = Path(entry['path'])
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError(f'Invalid relative path: {relative}')
            path = root / relative
            try:
                info = path.lstat()
            except FileNotFoundError:
                if entry['type'] == 'directory' and not args.check:
                    checked.append((path, entry))
                    continue
                raise
            if entry['type'] == 'symlink':
                if not stat.S_ISLNK(info.st_mode) or os.readlink(path) != entry['value']:
                    raise ValueError(f'Symlink mismatch: {path}')
            elif entry['type'] == 'directory':
                if not stat.S_ISDIR(info.st_mode):
                    raise ValueError(f'Directory mismatch: {path}')
            elif not stat.S_ISREG(info.st_mode) or hashlib.sha256(path.read_bytes()).hexdigest() != entry['value']:
                raise ValueError(f'File content mismatch: {path}')
            if args.check and stat.S_IMODE(info.st_mode) != entry['mode']:
                raise ValueError(f'Permission mismatch: {path}')
            checked.append((path, entry))
    if not args.check:
        for path, entry in checked:
            if entry['type'] == 'directory':
                path.mkdir(parents=True, exist_ok=True)
            if entry['type'] != 'symlink':
                path.chmod(entry['mode'])
    for verification in layout['verifications']:
        root = repo / verification['root']
        if signature(root) != verification['expected_signature']:
            raise ValueError(f'Verification signature mismatch: {root}')
        print(f'Verified {root}')


if __name__ == '__main__':
    main()
