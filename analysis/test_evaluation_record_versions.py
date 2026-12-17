import json
from pathlib import Path
import tempfile
import unittest

from analysis.evaluation_record_versions import PROMOTION, digest, resolve_version


class EvaluationRecordVersionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        self.live = self.root / 'evaluation/score.json'
        self.backup = self.root / 'history/score.json'
        self.live.parent.mkdir()
        self.backup.parent.mkdir()
        self.live.write_bytes(b'current\n')
        self.backup.write_bytes(b'original\n')
        self.record = dict(path='evaluation/score.json', current_sha256=digest(b'current\n'),
                           original_sha256=digest(b'original\n'), original_copy_path='history/score.json')
        manifest = self.root / PROMOTION
        manifest.parent.mkdir(parents=True)
        manifest.write_text(json.dumps(dict(status='local_evaluation_records_promoted_not_published',
                                            files=[self.record])))

    def test_historical_hash_resolves_preserved_original(self):
        self.assertEqual(resolve_version(self.root, self.record['path'], self.record['original_sha256']), self.backup)

    def test_current_hash_resolves_live_record(self):
        self.assertEqual(resolve_version(self.root, self.record['path'], self.record['current_sha256']), self.live)

    def test_original_reader_uses_history(self):
        self.assertEqual(resolve_version(self.root, self.record['path']), self.backup)

    def test_live_drift_is_not_hidden_by_valid_backup(self):
        self.live.write_bytes(b'drift\n')
        with self.assertRaisesRegex(ValueError, 'Promoted evaluation record changed'):
            resolve_version(self.root, self.record['path'], self.record['original_sha256'])

    def test_backup_drift_is_rejected(self):
        self.backup.write_bytes(b'drift\n')
        with self.assertRaisesRegex(ValueError, 'Historical evaluation record changed'):
            resolve_version(self.root, self.record['path'], self.record['current_sha256'])

    def test_unknown_hash_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            resolve_version(self.root, self.record['path'], digest(b'other'))

    def test_intermediate_diagnostic_predecessor_resolves(self):
        predecessor = self.root / 'history/diagnostics.json'
        predecessor.write_bytes(b'intermediate\n')
        self.record['previous_versions'] = [dict(path='history/diagnostics.json', sha256=digest(b'intermediate\n'))]
        manifest = self.root / PROMOTION
        manifest.write_text(json.dumps(dict(status='local_evaluation_records_promoted_not_published',
                                            files=[self.record])))
        self.assertEqual(resolve_version(self.root, self.record['path'], digest(b'intermediate\n')), predecessor)
        predecessor.write_bytes(b'drift\n')
        with self.assertRaisesRegex(ValueError, 'Historical'):
            resolve_version(self.root, self.record['path'], digest(b'intermediate\n'))

    def test_path_escape_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Invalid evaluation record path'):
            resolve_version(self.root, '../outside')

    def test_duplicate_records_are_rejected(self):
        manifest = self.root / PROMOTION
        data = json.loads(manifest.read_text())
        data['files'].append(self.record)
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            resolve_version(self.root, self.record['path'])

    def test_original_internal_evidence_symlink_is_valid(self):
        link = self.root / 'original-evidence'
        link.symlink_to(self.backup)
        self.assertEqual(resolve_version(self.root, 'original-evidence', digest(b'original\n')), link)

    def test_external_evidence_symlink_is_rejected(self):
        link = self.root / 'external-evidence'
        link.symlink_to('/etc/hosts')
        with self.assertRaisesRegex(ValueError, 'External'):
            resolve_version(self.root, 'external-evidence')

    def test_promoted_record_cannot_be_replaced_by_a_symlink(self):
        target = self.root / 'current-copy'
        target.write_bytes(self.live.read_bytes())
        self.live.unlink()
        self.live.symlink_to(target)
        with self.assertRaisesRegex(ValueError, 'Symlinked promoted'):
            resolve_version(self.root, self.record['path'], self.record['current_sha256'])


if __name__ == '__main__':
    unittest.main()
