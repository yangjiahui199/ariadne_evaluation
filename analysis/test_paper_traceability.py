import csv
import json
from pathlib import Path
import tempfile
import unittest

from check_paper_traceability import metric_digest, without_hashes


class MetricInvariantTests(unittest.TestCase):
    def test_only_hash_metadata_is_excluded(self):
        original = {'score': 87.5, 'tokens': 12345, 'run_id': 'run-1',
                    'source_sha256': 'old', 'source': {'sha256': 'old', 'path': 'evidence.json'}}
        updated = dict(original, source_sha256='new', source={'sha256': 'new', 'path': 'evidence.json'})
        self.assertEqual(without_hashes(original), without_hashes(updated))
        self.assertNotEqual(without_hashes(original), without_hashes(dict(updated, score=87.6)))
        self.assertNotEqual(without_hashes(original), without_hashes(dict(updated, run_id='run-2')))

    def test_nested_csv_source_hashes_are_excluded(self):
        before = [{'node_count': '8', 'node_count_sources': json.dumps([{'step_index_sha256': 'old', 'session_id': 's1'}])}]
        after = [{'node_count': '8', 'node_count_sources': json.dumps([{'step_index_sha256': 'new', 'session_id': 's1'}])}]
        self.assertEqual(without_hashes(before), without_hashes(after))

    def test_csv_numeric_changes_are_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'metrics.csv'
            with source.open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=['score', 'score_sha256'])
                writer.writeheader()
                writer.writerow({'score': '85.0', 'score_sha256': 'old'})
            original = metric_digest(source)
            source.write_text('score,score_sha256\n85.0,new\n')
            self.assertEqual(original, metric_digest(source))
            source.write_text('score,score_sha256\n85.1,new\n')
            self.assertNotEqual(original, metric_digest(source))


if __name__ == '__main__':
    unittest.main()
