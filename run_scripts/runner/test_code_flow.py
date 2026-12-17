"""Exercise CodeFlow's fixed result gates without calling model or platform services."""

from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


ENTRY = Path(__file__).resolve().parents[1] / 'depends/.code_flow/run.py'


class CodeFlowGateTest(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('minimal_code_flow', ENTRY)
        self.flow = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.flow)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name)
        self.trace = self.workspace / 'trace'
        self.trace.mkdir()

    def publish(self, node, result):
        path = self.flow.result_path(self.workspace, node)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result), encoding='utf-8')

    def predecessors(self, node, requested=()):
        for previous in self.flow.STAGES:
            if previous == node:
                break
            if previous not in self.flow.OPTIONAL or previous in requested:
                self.publish(previous, {'conclusion': 'succeeded'})

    def test_minimal_results_run_full_pipeline_and_independent_ab_cd(self):
        for ab, cd in [(False, False), (True, False), (False, True), (True, True)]:
            with self.subTest(ab=ab, cd=cd):
                calls = []

                def execute(trace, workspace, prompt, lock):
                    node = trace.name
                    calls.append(node)
                    self.assertEqual(json.loads(self.flow.result_path(workspace, node).read_text()),
                                     {'conclusion': 'running'})
                    result = {'conclusion': 'succeeded'}
                    if node == 'requirement_plan':
                        result.update(ab_required=ab, cd_required=cd)
                    self.publish(node, result)

                with (patch.object(self.flow, 'bootstrap_skills'),
                      patch.object(self.flow, 'run_traex', side_effect=execute),
                      patch.object(sys, 'argv', [str(ENTRY), '--workspace', str(self.workspace),
                                                 '--task', 'complete requested work']),
                      redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
                    self.assertEqual(self.flow.main(), 0)
                expected = ['prepare', 'requirement_plan', 'implement', 'ci_test']
                if ab:
                    expected.append('ab_validate')
                if cd:
                    expected.append('cd_release')
                self.assertEqual(calls, expected)
                for node in expected:
                    directory, primary = self.flow.STAGES[node]
                    self.assertFalse((self.workspace / self.flow.ARTIFACTS / directory / primary).exists())
                    self.assertFalse((self.workspace / self.flow.ARTIFACTS / directory / 'gate.json').exists())
                markers = list((self.workspace / self.flow.ARTIFACTS / 'code-flow').glob('run-*/turn-result.json'))
                self.assertTrue(markers)
                self.assertTrue(all(json.loads(p.read_text())['status'] == 'success' for p in markers))

    def test_business_report_details_do_not_block_success(self):
        self.predecessors('ci_test')
        result = {'conclusion': 'succeeded', 'stages': {'compile': {
            'compile_report_ref': 'not-present/meta.json'}}, 'gate': {'checks': {'compile': 'passed'}},
            'source_snapshot': 'unstructured-business-detail'}
        with (patch.object(self.flow, 'run_traex', side_effect=lambda *a: self.publish('ci_test', result)),
              redirect_stdout(io.StringIO())):
            self.flow.run_node('ci_test', self.workspace, 'task', self.trace, None, set())
        self.assertEqual(self.flow.passed_result(self.workspace, 'ci_test'), result)

    def test_old_success_and_final_reply_cannot_replace_current_result(self):
        self.publish('prepare', {'conclusion': 'succeeded'})
        with (patch.object(self.flow, 'run_traex'), redirect_stdout(io.StringIO())):
            with self.assertRaisesRegex(self.flow.TurnFailed, 'running'):
                self.flow.run_node('prepare', self.workspace, 'task', self.trace, None, set())

    def test_invalid_or_unfinished_result_cannot_advance(self):
        for content in ['not-json', '[]', '{}', '{"conclusion":"failed"}', '{"conclusion":"running"}']:
            with self.subTest(content=content):
                def execute(*args):
                    self.flow.result_path(self.workspace, 'prepare').write_text(content)

                with (patch.object(self.flow, 'run_traex', side_effect=execute),
                      redirect_stdout(io.StringIO())):
                    with self.assertRaises(self.flow.TurnFailed):
                        self.flow.run_node('prepare', self.workspace, 'task', self.trace, None, set())

    def test_missing_current_file_cannot_advance(self):
        def execute(*args):
            self.flow.result_path(self.workspace, 'prepare').unlink()

        with (patch.object(self.flow, 'run_traex', side_effect=execute), redirect_stdout(io.StringIO())):
            with self.assertRaises(self.flow.TurnFailed):
                self.flow.run_node('prepare', self.workspace, 'task', self.trace, None, set())

    def test_failed_prerequisite_blocks_submission(self):
        self.predecessors('ci_test')
        self.publish('implement', {'conclusion': 'failed'})
        with patch.object(self.flow, 'run_traex') as execute:
            with self.assertRaisesRegex(self.flow.TurnFailed, 'implement'):
                self.flow.run_node('ci_test', self.workspace, 'task', self.trace, None, set())
            execute.assert_not_called()

    def test_cd_checks_ab_only_when_required(self):
        self.predecessors('cd_release', {'ab_validate'})
        self.publish('ab_validate', {'conclusion': 'failed'})
        with patch.object(self.flow, 'run_traex') as execute:
            with self.assertRaisesRegex(self.flow.TurnFailed, 'ab_validate'):
                self.flow.run_node('cd_release', self.workspace, 'task', self.trace, None, {'ab_validate'})
            execute.assert_not_called()
        with (patch.object(self.flow, 'run_traex', side_effect=lambda *a: self.publish(
                'cd_release', {'conclusion': 'succeeded'})), redirect_stdout(io.StringIO())):
            self.flow.run_node('cd_release', self.workspace, 'task', self.trace, None, set())

    def test_planner_decisions_come_only_from_fixed_result(self):
        plan = self.workspace / self.flow.ARTIFACTS / 'requirement-plans/plan.json'
        plan.parent.mkdir(parents=True)
        plan.write_text('{"ab":{"required":true},"cd":{"required":true}}')
        self.publish('requirement_plan', {'conclusion': 'succeeded', 'ab_required': False, 'cd_required': False})
        self.assertEqual(self.flow.requested_stages(self.workspace), set())
        for result in [
            {'conclusion': 'succeeded'},
            {'conclusion': 'succeeded', 'ab_required': 'false', 'cd_required': False},
            {'conclusion': 'succeeded', 'ab_required': False, 'cd_required': 1},
        ]:
            self.publish('requirement_plan', result)
            with self.assertRaises(self.flow.TurnFailed):
                self.flow.requested_stages(self.workspace)

    def test_gate_failure_writes_failed_terminal_and_stops_flow(self):
        calls = []

        def execute(trace, workspace, prompt, lock):
            calls.append(trace.name)
            self.publish(trace.name, {'conclusion': 'failed', 'reason': 'not completed'})

        with (patch.object(self.flow, 'bootstrap_skills'),
              patch.object(self.flow, 'run_traex', side_effect=execute),
              patch.object(sys, 'argv', [str(ENTRY), '--workspace', str(self.workspace), '--task', 'task']),
              redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
            self.assertEqual(self.flow.main(), 1)
        self.assertEqual(calls, ['prepare'])
        marker, = (self.workspace / self.flow.ARTIFACTS / 'code-flow').glob('run-*/turn-result.json')
        self.assertEqual(json.loads(marker.read_text())['status'], 'failed')

    def test_missing_planner_flags_stop_before_implementation(self):
        calls = []

        def execute(trace, workspace, prompt, lock):
            calls.append(trace.name)
            self.publish(trace.name, {'conclusion': 'succeeded'})

        with (patch.object(self.flow, 'bootstrap_skills'),
              patch.object(self.flow, 'run_traex', side_effect=execute),
              patch.object(sys, 'argv', [str(ENTRY), '--workspace', str(self.workspace), '--task', 'task']),
              redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
            self.assertEqual(self.flow.main(), 1)
        self.assertEqual(calls, ['prepare', 'requirement_plan'])
        marker, = (self.workspace / self.flow.ARTIFACTS / 'code-flow').glob('run-*/turn-result.json')
        self.assertEqual(json.loads(marker.read_text())['status'], 'failed')

    def test_all_prompts_and_schemas_require_fixed_minimal_results(self):
        for node in self.flow.STAGES:
            with self.subTest(node=node):
                prompt = self.flow.make_prompt(node, self.workspace, 'task')
                self.assertIn(str(self.flow.result_path(self.workspace, node)), prompt)
                self.assertIn('后续阶段不会执行', prompt)
                self.assertIn('必须落盘', prompt)
                schema = json.loads((self.flow.FLOW / 'contracts' / node / 'output.schema.json').read_text())
                self.assertEqual(schema['required'], ['conclusion'])
                self.assertTrue(schema['additionalProperties'])
                self.assertNotIn('gate', schema['properties'])
                if node == 'requirement_plan':
                    self.assertIn('ab_required', prompt)
                    self.assertIn('cd_required', prompt)
                    self.assertEqual(schema['allOf'][0]['then']['required'], ['ab_required', 'cd_required'])


if __name__ == '__main__':
    unittest.main()
