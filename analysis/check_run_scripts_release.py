"""Check retained paper evidence and the cleaned run_scripts release without writes."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import stat
from concurrent.futures import ThreadPoolExecutor
from evaluation_record_versions import promotion_records, resolve_version


DATA_ROOTS = ('batches', 'depends', 'repair-audits', 'reports')


def safe_path(repo, relative):
    relative = Path(relative)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Invalid repository-relative path: ' + str(relative))
    location = repo / relative
    if not location.parent.resolve().is_relative_to(repo):
        raise ValueError('Path escapes repository: ' + str(relative))
    if location.is_symlink() and not location.resolve().is_relative_to(repo):
        raise ValueError('Symlink escapes repository: ' + str(relative))
    return location


def file_digest(location):
    digest = hashlib.sha256()
    with location.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def inventory(repo, editable):
    digest = hashlib.sha256()
    revisions = promotion_records(repo)
    counts = {'file': 0, 'symlink': 0}

    def walk(location):
        for entry in sorted(os.scandir(location), key=lambda item: item.name):
            candidate = Path(entry.path)
            relative = str(candidate.relative_to(repo))
            info = entry.stat(follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                walk(candidate)
            elif relative not in editable and (stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)):
                kind = 'symlink' if stat.S_ISLNK(info.st_mode) else 'file'
                value = os.readlink(candidate) if kind == 'symlink' else info.st_size
                if relative in revisions:
                    record = revisions[relative]
                    if kind != 'file' or value != record['current_bytes']:
                        raise ValueError('Promoted record inventory mismatch: ' + relative)
                    value = record['original_bytes']
                digest.update(json.dumps([relative, kind, value], separators=(',', ':')).encode() + b'\n')
                counts[kind] += 1

    for root in DATA_ROOTS:
        walk(repo / 'run_scripts' / root)
    return digest.hexdigest(), counts


def privacy_overlay(repo, protected):
    location = repo / 'analysis/privacy-release.json'
    if not location.exists():
        return None
    manifest = json.loads(location.read_text())
    archive = manifest['changes_archive']
    archive_path = safe_path(repo, archive['path'])
    if file_digest(archive_path) != archive['sha256']:
        raise ValueError('Privacy hash archive mismatch')
    with gzip.open(archive_path, 'rt') as stream:
        changes = json.load(stream)
    if len(changes) != archive['files']:
        raise ValueError('Privacy change count mismatch')
    seen = set()
    for record in changes:
        relative = record['path']
        safe_path(repo, relative)
        if relative in seen:
            raise ValueError('Duplicate privacy change: ' + relative)
        seen.add(relative)
        if relative in protected and protected[relative] != record['original_sha256']:
            raise ValueError('Privacy change does not match original evidence: ' + relative)
        if record['published_sha256'] is None:
            if record['operation'] != 'remove_rebuildable_bytecode' or not relative.endswith('.pyc'):
                raise ValueError('Unexpected privacy removal: ' + relative)
            if (repo / relative).exists():
                raise ValueError('Private bytecode cache remains: ' + relative)
            protected.pop(relative, None)
        else:
            protected[relative] = record['published_sha256']
    return manifest


def score_review_overlay(repo, protected):
    publication = repo / 'paper_artifacts/publication.json'
    if publication.exists():
        current = json.loads(publication.read_text())
        changed = 0
        allowed_sources = {'README.md', 'RELEASE_CONTENTS.md', 'analysis/README.md',
                           'paper_artifacts/README.md', 'paper_artifacts/build_tables.py',
                           'paper_artifacts/test_build_tables.py'}
        for record in current.get('derived_source_revisions', []):
            relative = record['path']
            if relative not in allowed_sources or protected.get(relative) != record['protected_previous_sha256']:
                raise ValueError('Publication source revision cannot override experimental evidence: ' + relative)
            if record['public_previous_sha256'] != record['protected_previous_sha256']:
                raise ValueError('Public source predecessor differs from its historical protected hash: ' + relative)
            if file_digest(safe_path(repo, record['public_previous_copy_path'])) != record['public_previous_sha256']:
                raise ValueError('Preserved public source predecessor differs: ' + relative)
            if file_digest(safe_path(repo, relative)) != record['current_sha256']:
                raise ValueError('Current publication source differs: ' + relative)
            protected[relative] = record['current_sha256']
            changed += 1
        for relative, expected in current['artifact_sha256'].items():
            if relative not in protected:
                continue
            original = safe_path(repo, 'analysis/score-review/previous-paper-artifacts/' + relative)
            if file_digest(original) != protected[relative]:
                raise ValueError('Current publication original protected hash mismatch: ' + relative)
            if file_digest(safe_path(repo, relative)) != expected:
                raise ValueError('Current publication derived file mismatch: ' + relative)
            protected[relative] = expected
            changed += 1
        return changed
    location = repo / 'analysis/score-review/paper-artifacts.json'
    if not location.exists():
        return 0
    review = json.loads(location.read_text())
    changed = 0
    for record in review['protected_changes']:
        relative = record['path']
        if not relative.startswith('paper_artifacts/') or relative not in protected:
            raise ValueError('Score review cannot override raw experiment evidence: ' + relative)
        if protected[relative] != record['original_sha256']:
            raise ValueError('Score review original hash mismatch: ' + relative)
        backup = safe_path(repo, record['original_copy_path'])
        if file_digest(backup) != record['original_sha256']:
            raise ValueError('Score review original copy changed: ' + relative)
        if file_digest(safe_path(repo, relative)) != record['reviewed_sha256']:
            raise ValueError('Score review current file changed: ' + relative)
        protected[relative] = record['reviewed_sha256']
        changed += 1
    return changed


def check(repo, quick=False):
    manifest = json.loads((repo / 'analysis/run-scripts-cleanup.json').read_text())
    archive = manifest['protected_hashes_archive']
    hash_path = safe_path(repo, archive['path'])
    if file_digest(hash_path) != archive['sha256']:
        raise ValueError('Evidence hash archive mismatch')
    with gzip.open(hash_path, 'rt') as stream:
        protected = json.load(stream)
    if len(protected) != archive['files']:
        raise ValueError('Evidence hash archive count mismatch')
    privacy = privacy_overlay(repo, protected)
    review_changes = score_review_overlay(repo, protected)
    record_changes = 0
    for relative, record in promotion_records(repo).items():
        resolve_version(repo, relative, record['current_sha256'])
        if relative in protected:
            if protected[relative] != record['original_sha256']:
                raise ValueError('Promotion original protected hash mismatch: ' + relative)
            protected[relative] = record['current_sha256']
            record_changes += 1
    for record in manifest['removed']:
        location = safe_path(repo, record['path'])
        if not location.is_relative_to(repo / 'run_scripts'):
            raise ValueError('Removal outside run_scripts: ' + record['path'])
        if location.exists() or location.is_symlink():
            raise ValueError('Removed runtime material is present: ' + record['path'])

    def verify_file(record):
        relative, expected = record
        location = safe_path(repo, relative)
        if not location.is_file() or file_digest(location) != expected:
            raise ValueError('Retained evidence hash mismatch: ' + relative)

    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(verify_file, protected.items()):
            pass
    result = {'status': 'passed', 'protected_hashes': len(protected),
              'recorded_runs': manifest['recorded_runs'], 'removed_roots': len(manifest['removed']),
              'inventory_checked': not quick, 'rescored_runs': 0}
    result['reviewed_derived_files'] = review_changes
    publication_path = repo / 'paper_artifacts/publication.json'
    if publication_path.exists():
        publication = json.loads(publication_path.read_text())
        result.pop('rescored_runs')
        result['read_only_check'] = True
        result['record_revision'] = publication['record_revision']
        result['known_metadata_baseline_differences'] = [record['path'] for record in
            publication.get('derived_source_revisions', []) if not record['public_previous_matches_cleanup']]
    result['promoted_evaluation_files'] = record_changes
    if record_changes:
        result['inventory_scope'] = 'Historical release layout and original sizes; promoted live bytes and preserved copies verified separately.'
    if privacy:
        result['privacy_changes_checked'] = privacy['changes_archive']['files']
        result['hash_scope'] = 'Published sanitized evidence; historical hashes preserved in the original cleanup archive'
    if not quick:
        observed, counts = inventory(repo, set(manifest['editable_inventory_paths']))
        expected_inventory = privacy['run_scripts_inventory_sha256'] if privacy else manifest['retained_portable_inventory_sha256']
        if observed != expected_inventory:
            raise ValueError('Retained file inventory differs from the cleaned release')
        expected_counts = privacy['run_scripts_inventory_counts'] if privacy else manifest['retained_inventory_counts']
        expected = {key: expected_counts.get(key, 0) for key in counts}
        if counts != expected:
            raise ValueError('Retained file counts differ from the cleaned release')
        result['retained_inventory_counts'] = counts
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--check', action='store_true', help='Read-only check; also the default')
    parser.add_argument('--quick', action='store_true', help='Check evidence hashes and removals, omitting the full file inventory')
    arguments = parser.parse_args()
    try:
        result = check(arguments.repo.resolve(), arguments.quick)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, str(error) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
