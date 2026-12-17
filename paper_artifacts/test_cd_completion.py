import unittest

import build_tables


class CDCompletionTests(unittest.TestCase):
    def score(self, completion, verdict='passed', points=10):
        return {'deliveries': [{'id': 'final', 'stages': [{
            'id': 'cd', 'verdict': verdict, 'points': points,
            'attempt_ids': ['release-1'], 'dimensions': [
                {'id': 'completion', 'verdict': completion},
                {'id': 'minimum_duration', 'verdict': 'passed'},
            ],
        }]}]}

    def test_successful_release_counts_as_completed(self):
        result = build_tables.cd_completion(self.score('passed'))
        self.assertEqual(result['cd_completed'], 1)
        self.assertEqual(result['cd_completion_pointer'], '/deliveries/0/stages/0/dimensions/0')

    def test_submitted_but_incomplete_release_does_not_count(self):
        result = build_tables.cd_completion(self.score('incomplete', 'incomplete', 0))
        self.assertEqual(result['cd_completed'], 0)

    def test_release_completion_is_distinct_from_other_stage_dimensions(self):
        result = build_tables.cd_completion(self.score('passed', 'incomplete', 6))
        self.assertEqual(result['cd_completed'], 1)

    def test_missing_cd_is_not_treated_as_success(self):
        with self.assertRaises(ValueError):
            build_tables.cd_completion({'deliveries': [{'stages': []}]})

    def test_ambiguous_cd_is_rejected(self):
        score = self.score('passed')
        score['deliveries'][0]['stages'] *= 2
        with self.assertRaises(ValueError):
            build_tables.cd_completion(score)


if __name__ == '__main__':
    unittest.main()
