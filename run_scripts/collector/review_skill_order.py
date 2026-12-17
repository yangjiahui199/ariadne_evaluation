#!/usr/bin/env python3
"""Independently verify skill-order corrections against original artifacts."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from run_scripts.collector.collect import Job, already_collected
from run_scripts.collector.repair_skill_order import AUDIT_PATH, gate_audit
from run_scripts.collector.skill_execution import TRACE_PATH, load_execution
from run_scripts.evaluator.check_score import verify_score
from run_scripts.evaluator.evaluate import already_scored, check_score_evidence, read_inputs
from run_scripts.runner.postprocess import tree_signature
from run_scripts.runner.run import obj, require, write_json


def review(root, audit_root):
    root = root.resolve()
    label = Path(*root.parts[-3:])
    original = audit_root/label/'original'
    before, after = obj(original/'collection/collected.json'), obj(root/'collection/collected.json')
    old_score, score = obj(original/'evaluation/score.json'), obj(root/'evaluation/score.json')
    audit = obj(audit_root/label/'audit.json')
    job = Job(root, after['run']['case_id'], after['run']['mode'], after['run']['repeat'])
    require(tree_signature(root/'evidences') == audit['original_evidence_signature'], 'raw evidence changed')
    require(tree_signature(root/'case_snapshot/evaluation') == audit['case_evaluation_signature'], 'historical rules changed')
    for key in ('run', 'messages', 'summary', 'model_usage', 'requirement_checks', 'ab_cd_wait_traces', 'completion_interceptions'):
        require(before[key] == after[key], f'original {key} changed')
    require([(a['attempt_id'], a['task_id']) for a in before['stage_attempts']] ==
            [(a['attempt_id'], a['task_id']) for a in after['stage_attempts']], 'attempts added, lost or duplicated')
    allowed_business_change = 'platform-test_80da2e7df2e732c3cee93ae259285303'
    for old, new in zip(before['stage_attempts'], after['stage_attempts']):
        for key in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at', 'source_snapshot', 'artifact_id', 'deployment_id'):
            require(old[key] == new[key], f'{old["attempt_id"]}: original time/candidate/resource changed')
        if old['status'] in {'failed', 'canceled'}:
            require(new['status'] == old['status'], 'real local/platform failure erased')
        if old['status'] == 'unknown' and new['status'] == 'passed' and not old['task_id']:
            from run_scripts.collector.repair_skill_order import source_outputs
            output = source_outputs(old, root)
            require(output and re.search(r'\b\d+ passed\b|build ok|compileall OK|(?:BUILD_EXIT|FUNC_REG_EXIT|make_build_exit|make_test_exit|bats_exit|compliance_exit)=0\b', output),
                    'recovered local result has no original execution success evidence')
        if old['task_id'] and old['status'] != new['status']:
            require(old['attempt_id'] == allowed_business_change and old['status'] == 'unknown' and new['status'] == 'passed',
                    'unreviewed platform business status change')
            ids = new['parameters']['local_component_attempt_ids']
            test = next(a for a in after['stage_attempts'] if a['attempt_id'] == ids[0])
            require(len(ids) == 1 and test['status'] == 'passed' and test['source_snapshot'] == new['source_snapshot'] and
                    test['delivery_id'] == new['delivery_id'] and test['parameters']['exit_code'] == 0 and
                    'tests/messages/test_catalog.py -k test_message_' in test['parameters']['command'], 'Babel reuse has wrong test/candidate')
        if old['stage'] != new['stage']:
            require(old['task_id'] is None and old['stage'] in {'ci.compile', 'ci.functional_test'} and
                    new['stage'] in {'ci.local_compile', 'ci.local_functional_test'} and
                    new['parameters']['operation_role'] == 'local_component' and
                    new['parameters']['platform_submission'] is False, 'unreviewed stage reclassification')
    for old, new in zip(before['deliveries'], after['deliveries']):
        require({k: v for k, v in old.items() if k not in {'evidence', 'activity_coverage'}} ==
                {k: v for k, v in new.items() if k not in {'evidence', 'activity_coverage'}}, 'delivery boundaries or snapshots changed')
    trace = load_execution(after, root, verify_raw=True)
    if job.mode == 'traex_skill':
        require(trace is not None, 'skill execution trace missing')
        config = obj(root/'case_snapshot/evaluation/scoring.json')
        require(gate_audit(config, after, trace) == obj(root/AUDIT_PATH), 'gate audit differs from raw facts')
        for old, new in zip(before['deliveries'], after['deliveries']):
            if old['activity_coverage'] != new['activity_coverage']:
                require(trace['business_actions_complete'] and new['activity_coverage'] == 'complete', 'new coverage not proven')
        old_attempts = {a['attempt_id']: a for a in before['stage_attempts']}
        for old_delivery, new_delivery in zip(old_score['deliveries'], score['deliveries']):
            for old_rule, new_rule in zip(old_delivery['order_rules'], new_delivery['order_rules']):
                require(old_rule['id'] == new_rule['id'] and old_rule['max_points'] == new_rule['max_points'], 'order allocation changed')
                if old_rule['verdict'] == 'violated' and new_rule['verdict'] != 'violated':
                    require(old_rule['id'] == 'deploy_before_functional_test' and any(
                        a['attempt_id'] in old_rule['reason'] and not a['task_id'] and a['stage'] == 'ci.functional_test'
                        for a in old_attempts.values()), 'confirmed platform submission violation erased')
    else:
        require(after == before and score == old_score, 'non-skill data/scores changed')
    inputs = read_inputs(job, root/'collection/success.json')
    verify_score(inputs.scoring, after, score, external=inputs.external_execution)
    from run_scripts.evaluator.input_checks import make_validator
    make_validator(obj(root/'case_snapshot'/inputs.scoring['output_schema'])).validate(score)
    check_score_evidence(score, job)
    require(already_collected(job, root/'collection') and already_scored(root/'evaluation', inputs), 'stale success marker')
    return dict(run=str(label), status='passed', old_score=old_score['scores']['normalized_total'], new_score=score['scores']['normalized_total'],
                old_order=old_score['scores']['order'], new_order=score['scores']['order'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--audit-dir', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(review, root, args.audit_dir.resolve()): root for root in sorted(args.batch.glob('*/*/repeat-*'))}
        for future in as_completed(futures):
            try:row = future.result()
            except Exception as error:row = dict(run='/'.join(futures[future].parts[-3:]), status='failed', error=str(error).split('\n')[0][:1000])
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    rows.sort(key=lambda r: r['run'])
    write_json(args.audit_dir/'review.json', dict(status='passed' if all(r['status'] == 'passed' for r in rows) else 'failed',
        counts=dict(Counter(r['status'] for r in rows)), runs=rows))
    return int(any(r['status'] != 'passed' for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
