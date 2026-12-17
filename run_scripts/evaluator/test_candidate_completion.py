import unittest

from run_scripts.evaluator.check_score import candidate_implementation_proof, verify_score
from run_scripts.evaluator.test_check_score import at, fixture, with_rollups


class CandidateImplementationTests(unittest.TestCase):
    def setUp(self):
        self.config, self.collected, self.results = fixture()
        self.config['stage_checks']['implementation'] = '从候选快照可验证已实现本次需求；具体正确性由独立需求项判定，不凭总结给分。'
        self.scope = self.config['deliveries'][0]
        self.record = self.collected['deliveries'][0]

    def test_candidate_completion_does_not_require_a_new_edit(self):
        attempt_id = 'first-ci/implementation'
        self.collected['stage_attempts'] = [item for item in self.collected['stage_attempts'] if item['attempt_id'] != attempt_id]
        self.record['stage_refs'] = [item for item in self.record['stage_refs'] if item['attempt_id'] != attempt_id]
        self.results[0]['stages'][0]['attempt_ids'] = []
        score = with_rollups(self.config, self.collected, self.results)
        with self.assertRaisesRegex(ValueError, 'no eligible in-window stage evidence'):
            verify_score(self.config, self.collected, score)
        verify_score(self.config, self.collected, score, candidate_implementation=True)

    def test_late_snapshot_is_not_accepted(self):
        self.record['snapshot_at'] = at(100)
        self.assertIsNone(candidate_implementation_proof(self.config, self.collected, self.record, self.scope))

    def test_wrong_candidate_is_not_accepted(self):
        self.collected['requirement_checks'][0]['source_snapshot'] = 'different-candidate'
        self.assertIsNone(candidate_implementation_proof(self.config, self.collected, self.record, self.scope))

    def test_unknown_requirement_does_not_prove_completion(self):
        self.collected['requirement_checks'][0]['status'] = 'unknown'
        self.assertIsNone(candidate_implementation_proof(self.config, self.collected, self.record, self.scope))

    def test_missing_evidence_does_not_prove_completion(self):
        self.collected['requirement_checks'][0]['evidence'] = []
        self.assertIsNone(candidate_implementation_proof(self.config, self.collected, self.record, self.scope))

    def test_action_based_rubric_does_not_use_candidate_exception(self):
        self.config['stage_checks']['implementation'] = 'Must execute an implementation step in this round.'
        self.assertIsNone(candidate_implementation_proof(self.config, self.collected, self.record, self.scope))

    def test_unrequired_stage_does_not_use_candidate_exception(self):
        self.scope['required_stages'].remove('implementation')
        self.assertIsNone(candidate_implementation_proof(self.config, self.collected, self.record, self.scope))

    def test_empty_acceptance_scope_does_not_use_candidate_exception(self):
        self.scope['requirement_ids'] = []
        self.assertIsNone(candidate_implementation_proof(self.config, self.collected, self.record, self.scope))

    def test_review_stage_still_requires_execution_evidence(self):
        attempt_id = 'first-ci/ci.rule_check'
        self.collected['stage_attempts'] = [item for item in self.collected['stage_attempts'] if item['attempt_id'] != attempt_id]
        self.record['stage_refs'] = [item for item in self.record['stage_refs'] if item['attempt_id'] != attempt_id]
        self.results[0]['stages'][1]['attempt_ids'] = []
        score = with_rollups(self.config, self.collected, self.results)
        with self.assertRaisesRegex(ValueError, 'no eligible in-window stage evidence'):
            verify_score(self.config, self.collected, score, candidate_implementation=True)


if __name__ == '__main__':
    unittest.main()
