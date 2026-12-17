import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from check_run_scripts_release import score_review_overlay


class ScoreReviewOverlayTests(unittest.TestCase):
    def test_revision_checks_both_original_copy_and_current_derived_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            location = root / 'analysis/score-review'
            location.mkdir(parents=True)
            (root / 'paper_artifacts').mkdir()
            original = b'original table'
            current = b'reviewed table'
            (location / 'original.tex').write_bytes(original)
            (root / 'paper_artifacts/result.tex').write_bytes(current)
            before = hashlib.sha256(original).hexdigest()
            after = hashlib.sha256(current).hexdigest()
            record = dict(path='paper_artifacts/result.tex', original_copy_path='analysis/score-review/original.tex',
                          original_sha256=before, reviewed_sha256=after)
            (location / 'paper-artifacts.json').write_text(json.dumps(dict(protected_changes=[record])))
            protected = {'paper_artifacts/result.tex': before}
            self.assertEqual(score_review_overlay(root, protected), 1)
            self.assertEqual(protected['paper_artifacts/result.tex'], after)
            (location / 'original.tex').write_bytes(b'changed original')
            with self.assertRaisesRegex(ValueError, 'original copy changed'):
                score_review_overlay(root, {'paper_artifacts/result.tex': before})

    def test_correction_overlay_cannot_change_raw_run_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            location = root / 'analysis/score-review'
            location.mkdir(parents=True)
            record = dict(path='run_scripts/batches/example/evaluation/score.json',
                          original_sha256='old', reviewed_sha256='new', original_copy_path='old.json')
            (location / 'paper-artifacts.json').write_text(json.dumps(dict(protected_changes=[record])))
            with self.assertRaisesRegex(ValueError, 'cannot override raw experiment evidence'):
                score_review_overlay(root, {record['path']: 'old'})


if __name__ == '__main__':
    unittest.main()
