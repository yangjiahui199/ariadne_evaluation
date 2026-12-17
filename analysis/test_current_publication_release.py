from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from analysis.check_run_scripts_release import score_review_overlay


class PublicationSourceRevisionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repository = Path(self.directory.name).resolve()
        (self.repository / 'paper_artifacts').mkdir()
        self.record = dict(path='README.md', public_previous_copy_path='previous.md',
                           public_previous_sha256=sha256(b'public predecessor').hexdigest(),
                           protected_previous_sha256=sha256(b'public predecessor').hexdigest(),
                           current_sha256=sha256(b'current documentation').hexdigest(),
                           public_previous_matches_cleanup=True)
        (self.repository / 'previous.md').write_bytes(b'public predecessor')
        (self.repository / 'README.md').write_bytes(b'current documentation')

    def manifest(self):
        (self.repository / 'paper_artifacts/publication.json').write_text(json.dumps(
            dict(artifact_sha256={}, derived_source_revisions=[self.record])))

    def test_explicit_documentation_revision_preserves_both_baselines(self):
        self.manifest()
        protected = {'README.md': self.record['protected_previous_sha256']}
        self.assertEqual(score_review_overlay(self.repository, protected), 1)
        self.assertEqual(protected['README.md'], self.record['current_sha256'])

    def test_changed_predecessor_is_rejected(self):
        self.manifest()
        (self.repository / 'previous.md').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            score_review_overlay(self.repository, {'README.md': self.record['protected_previous_sha256']})

    def test_source_revision_cannot_override_raw_run_evidence(self):
        self.record['path'] = 'run_scripts/batches/example/evaluation/score.json'
        self.manifest()
        with self.assertRaises(ValueError):
            score_review_overlay(self.repository, {self.record['path']: self.record['protected_previous_sha256']})

    def test_public_predecessor_must_match_the_historical_protected_hash(self):
        self.record['protected_previous_sha256'] = sha256(b'different historical bytes').hexdigest()
        self.manifest()
        with self.assertRaises(ValueError):
            score_review_overlay(self.repository, {'README.md': self.record['protected_previous_sha256']})


if __name__ == '__main__':
    unittest.main()
