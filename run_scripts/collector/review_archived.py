#!/usr/bin/env python3
"""Independently check repaired data against frozen originals and raw events."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from run_scripts.collector.collect import Job, already_collected
from run_scripts.collector.facts import evidence_rows
from run_scripts.collector.tool_events import build_tool_event_index
from run_scripts.evaluator.check_score import verify_score
from run_scripts.evaluator.evaluate import already_scored, check_score_evidence, read_inputs
from run_scripts.runner.postprocess import tree_signature
from run_scripts.runner.run import obj, require, write_json


def review(root, audit_root):
    root = root.resolve()
    label = '/'.join(root.parts[-3:])
    audit = audit_root/label
    old = obj(audit/'original/collection/collected.json')
    new = obj(root/'collection/collected.json')
    record = obj(audit/'audit.json')
    result = obj(root/'evaluation/score.json')
    job = Job(root, new['run']['case_id'], new['run']['mode'], new['run']['repeat'])
    require(new['run'] == old['run'], 'execution identity or cutoff changed')
    require(new['model_usage'] == old['model_usage'], 'model costs changed during evidence repair')
    require(new['summary']['total_tokens'] == old['summary']['total_tokens'], 'token total changed')
    require([(a['attempt_id'], a['task_id']) for a in new['stage_attempts']] ==
            [(a['attempt_id'], a['task_id']) for a in old['stage_attempts']], 'attempts fabricated, removed or duplicated')
    require([(c['delivery_id'], c['requirement_id'], c['source_snapshot'], c['status']) for c in new['requirement_checks']] ==
            [(c['delivery_id'], c['requirement_id'], c['source_snapshot'], c['status']) for c in old['requirement_checks']],
            'requirement verdict or checkpoint candidate changed')
    for before, after in zip(old['deliveries'], new['deliveries']):
        for key in ('source_snapshot', 'snapshot_at', 'window_opened_at', 'cutoff_at'):
            require(before[key] == after[key], f'checkpoint {key} changed')
    for before, after in zip(old['stage_attempts'], new['stage_attempts']):
        require(not (before['status'] in {'failed', 'canceled'} and after['status'] == 'passed'), 'actual failure erased')
        require(before['source_snapshot'] == after['source_snapshot'], 'intermediate candidate invented')
    def wait_facts(report):
        return [(trace['task_id'], trace['coverage'], [
            {k: v for k, v in wait.items() if k != 'evidence'} for wait in trace['waits']])
                for trace in report['ab_cd_wait_traces']]
    require(wait_facts(new) == wait_facts(old), 'wait duration or coverage fabricated')
    require(new['completion_interceptions']['coverage'] == old['completion_interceptions']['coverage'] and
            new['completion_interceptions']['events'] == old['completion_interceptions']['events'],
            'Completion interception facts changed')
    require(record['original_evidence_signature'] == tree_signature(root/'evidences'), 'original execution evidence modified')
    require(record['case_evaluation_signature'] == tree_signature(root/'case_snapshot/evaluation'), 'historical rubric modified')
    require(all(ref['locator'] for ref in evidence_rows(new)), 'unlocated collection evidence remains')
    # Rebuild the navigation index from raw archives; do not trust the repaired index.
    rebuilt = build_tool_event_index(obj(root/'evidences/collect-input.json'), root)
    require(rebuilt == obj(root/'collection/tool-events.json'), 'tool index diverges from raw archives')
    require(already_collected(job, root/'collection'), 'collection success marker is stale')
    inputs = read_inputs(job, root/'collection/success.json')
    verify_score(inputs.scoring, new, result)
    check_score_evidence(result, job)
    require(already_scored(root/'evaluation', inputs), 'score success marker is stale')
    old_score = obj(audit/'original/evaluation/score.json')
    return dict(run=label, status='passed', raw_tool_records=len(rebuilt['records']),
                old_score=old_score['scores']['normalized_total'], new_score=result['scores']['normalized_total'],
                unknown_items=result['metrics']['unknown_item_count'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--audit-dir', required=True, type=Path)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(review, root, args.audit_dir.resolve()): root
                   for root in sorted(args.batch.glob('*/*/repeat-*'))}
        for future in as_completed(pending):
            root = pending[future]
            try:
                row = future.result()
            except Exception as error:
                row = dict(run='/'.join(root.parts[-3:]), status='failed', error=str(error).split('\n')[0][:1000])
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    rows.sort(key=lambda r: r['run'])
    write_json(args.audit_dir/'review.json', dict(status='passed' if all(r['status'] == 'passed' for r in rows) else 'failed',
                                               counts=dict(Counter(r['status'] for r in rows)), runs=rows))
    return int(any(r['status'] != 'passed' for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
