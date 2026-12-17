import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from check_run_scripts_release import privacy_overlay


class PrivacyOverlayTests(unittest.TestCase):
    def fixture(self, root, records):
        folder = root / 'analysis'
        folder.mkdir(exist_ok=True)
        archive = folder / 'privacy-changes.json.gz'
        with gzip.open(archive, 'wt') as stream:
            json.dump(records, stream)
        (folder / 'privacy-release.json').write_text(json.dumps({'changes_archive': {
            'path': 'analysis/privacy-changes.json.gz',
            'sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
            'files': len(records)}}))

    def test_override_preserves_original_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            self.fixture(root, [dict(path='evidence.json', original_sha256='old',
                                     published_sha256='new', operation='redact_identifiers')])
            protected = {'evidence.json': 'old', 'unchanged.json': 'same'}
            privacy_overlay(root, protected)
            self.assertEqual(protected, {'evidence.json': 'new', 'unchanged.json': 'same'})

    def test_mismatched_original_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            self.fixture(root, [dict(path='evidence.json', original_sha256='wrong',
                                     published_sha256='new', operation='redact_identifiers')])
            with self.assertRaisesRegex(ValueError, 'original evidence'):
                privacy_overlay(root, {'evidence.json': 'old'})

    def test_removing_evidence_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            self.fixture(root, [dict(path='evidence.json', original_sha256='old',
                                     published_sha256=None, operation='remove_rebuildable_bytecode')])
            with self.assertRaisesRegex(ValueError, 'Unexpected privacy removal'):
                privacy_overlay(root, {'evidence.json': 'old'})

    def test_duplicate_change_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            record = dict(path='evidence.json', original_sha256='old',
                          published_sha256='new', operation='redact_identifiers')
            self.fixture(root, [record, record])
            with self.assertRaisesRegex(ValueError, 'Duplicate privacy change'):
                privacy_overlay(root, {})

    def test_path_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            self.fixture(root, [dict(path='../outside', original_sha256='old',
                                     published_sha256='new', operation='redact_identifiers')])
            with self.assertRaisesRegex(ValueError, 'Invalid repository-relative path'):
                privacy_overlay(root, {})

    def test_no_overlay_is_backwards_compatible(self):
        with tempfile.TemporaryDirectory() as directory:
            protected = {'evidence.json': 'old'}
            self.assertIsNone(privacy_overlay(Path(directory), protected))
            self.assertEqual(protected, {'evidence.json': 'old'})


if __name__ == '__main__':
    unittest.main()
