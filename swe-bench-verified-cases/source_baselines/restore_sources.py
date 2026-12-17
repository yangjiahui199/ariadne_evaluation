import argparse
import hashlib
import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def digest(file_path):
    with file_path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description='Verify or restore the fixed SWE source archives.')
    parser.add_argument('--check', action='store_true', help='Verify archives without writing files.')
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'manifest.json').read_text())
    rows = manifest['instances']
    if len(rows) != 35 or len({row['instance_id'] for row in rows}) != 35:
        raise ValueError('Expected 35 distinct baseline instances')
    runtime = ROOT.parent / 'local_runtime/source-archives'
    planned = []
    for row in rows:
        if row['path'] != row['instance_id'] + '.tar.gz' or Path(row['path']).name != row['path']:
            raise ValueError('Invalid baseline archive path')
        source = ROOT / row['path']
        if digest(source) != row['sha256']:
            raise ValueError(f'Archive hash mismatch: {source.name}')
        target = runtime / source.name
        metadata = target.with_suffix('.json')
        content = dict(source_commit=row['base_commit'], url=row['upstream_url'], archive_sha256=row['sha256'])
        if not args.check:
            if target.exists() and digest(target) != row['sha256']:
                raise ValueError(f'Refusing to overwrite different source archive: {target}')
            if metadata.exists() and json.loads(metadata.read_text()) != content:
                raise ValueError(f'Refusing to overwrite different source metadata: {metadata}')
        planned.append((source, target, metadata, content))
    if not args.check:
        runtime.mkdir(parents=True, exist_ok=True)
        for source, target, metadata, content in planned:
            if not target.exists():
                shutil.copy2(source, target)
            if not metadata.exists():
                metadata.write_text(json.dumps(content, indent=2) + '\n')
    print(f'{"Verified" if args.check else "Restored"} {len(rows)} fixed source archives.')


if __name__ == '__main__':
    main()
