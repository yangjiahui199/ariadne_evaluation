"""Resolve explicitly preserved evaluation versions without hiding live-file drift."""

import hashlib
import json
from functools import lru_cache
from pathlib import Path


PROMOTION = 'analysis/evidence-adjudication/record-promotion/promotion.json'


def digest(content):
    return hashlib.sha256(content).hexdigest()


def safe_file(root, relative, allow_symlink=False):
    root = Path(root).resolve()
    relative = Path(relative)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Invalid evaluation record path: ' + str(relative))
    location = root / relative
    if not location.resolve().is_relative_to(root) or (location.is_symlink() and not allow_symlink):
        raise ValueError('External or symlinked evaluation record: ' + str(relative))
    return location


def promotion_records(root):
    location = safe_file(root, PROMOTION)
    if not location.exists():
        return {}
    stat = location.stat()
    return load_promotion_records(location, stat.st_mtime_ns, stat.st_size)


@lru_cache(maxsize=8)
def load_promotion_records(location, modified_at, size):
    manifest = json.loads(location.read_text())
    if manifest['status'] != 'local_evaluation_records_promoted_not_published':
        raise ValueError('Unsupported evaluation record revision')
    rows = manifest['files']
    records = {row['path']: row for row in rows}
    if len(records) != len(rows):
        raise ValueError('Duplicate promoted evaluation path')
    return records


def resolve_version(root, relative, expected=None, records=None):
    location = safe_file(root, relative, allow_symlink=True)
    observed = digest(location.read_bytes())
    records = promotion_records(root) if records is None else records
    record = records.get(str(relative))
    if record is not None:
        if location.is_symlink():
            raise ValueError('Symlinked promoted evaluation record: ' + str(relative))
        if observed != record['current_sha256']:
            raise ValueError('Promoted evaluation record changed: ' + str(relative))
        historical = safe_file(root, record['original_copy_path'])
        if digest(historical.read_bytes()) != record['original_sha256']:
            raise ValueError('Historical evaluation record changed: ' + str(relative))
        if expected is None or expected == record['original_sha256']:
            return historical
        for version in record.get('previous_versions', []):
            predecessor = safe_file(root, version['path'])
            if digest(predecessor.read_bytes()) != version['sha256']:
                raise ValueError('Historical evaluation record changed: ' + str(relative))
            if expected == version['sha256']:
                return predecessor
    if expected is not None and observed != expected:
        raise ValueError('Evaluation record hash mismatch: ' + str(relative))
    return location


def historical_file(root, location):
    return resolve_version(root, str(Path(location).relative_to(root)))
