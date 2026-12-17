import json
import unittest

from analysis.promote_evaluation_records import csv_bytes, record_marker


class EvaluationPromotionTests(unittest.TestCase):
    def test_marker_revision_does_not_invent_new_session_or_times(self):
        original = dict(status='success', session_id='original-session', started_at='original-start',
                        ended_at='original-end', sha256='old', provenance=dict(checker_sha256='old-checker'))
        revision = dict(reliable_complete=False, model_or_platform_rerun=False)
        result = json.loads(record_marker(json.dumps(original).encode(), revision, 'current',
                                          dict(collection_sha256='current-collection')))
        self.assertEqual(result['status'], 'success')
        for key in ('session_id', 'started_at', 'ended_at'):
            self.assertEqual(result[key], original[key])
        self.assertEqual(result['provenance']['checker_sha256'], 'old-checker')
        self.assertEqual(result['evidence_adjudication'], revision)
        self.assertEqual(result['sha256'], 'current')
        self.assertEqual(original['sha256'], 'old')

    def test_unknown_partial_leaves_are_not_erased_for_failed_run(self):
        revision = dict(reliable_complete=False, unknown_leaf_counts=dict(sleep_compliance=2))
        result = json.loads(record_marker(b'{"sha256":"old"}', revision, 'new'))
        self.assertEqual(result['evidence_adjudication']['unknown_leaf_counts']['sleep_compliance'], 2)
        self.assertFalse(result['evidence_adjudication']['reliable_complete'])

    def test_index_encoding_is_deterministic_lf(self):
        rows = [dict(run_id='one', reliable_complete='false'), dict(run_id='two', reliable_complete='true')]
        self.assertEqual(csv_bytes(rows), b'run_id,reliable_complete\none,false\ntwo,true\n')


if __name__ == '__main__':
    unittest.main()
