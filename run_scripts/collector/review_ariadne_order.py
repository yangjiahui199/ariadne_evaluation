#!/usr/bin/env python3
"""Independently verify outer-order repair without changing archived data."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from run_scripts.collector.ariadne_execution import TRACE_PATH, build_execution, load_execution
from run_scripts.collector.collect import Job, already_collected
from run_scripts.collector.repair_ariadne_order import AUDIT_PATH, order_audit
from run_scripts.evaluator.check_score import verify_score
from run_scripts.evaluator.evaluate import already_scored, check_score_evidence, read_inputs
from run_scripts.runner.postprocess import tree_signature
from run_scripts.runner.run import obj, require, write_json


def review(root, audit_root):
    root = root.resolve()
    label = Path(*root.parts[-3:])
    original = audit_root/label/'original'
    before = obj(original/'collection/collected.json')
    after = obj(root/'collection/collected.json')
    score = obj(root/'evaluation/score.json')
    prior_score = obj(original/'evaluation/score.json')
    audit = obj(audit_root/label/'audit.json')
    job = Job(root, after['run']['case_id'], after['run']['mode'], after['run']['repeat'])
    for key in ('run', 'messages', 'requirement_checks', 'model_usage', 'summary', 'ab_cd_wait_traces'):
        require(after[key] == before[key], f'repair changed original {key}')
    require(len(after['stage_attempts']) == len(before['stage_attempts']), 'business attempts were added or lost')
    for previous, current in zip(before['stage_attempts'], after['stage_attempts']):
        require({k: v for k, v in previous.items() if k != 'parameters'} ==
                {k: v for k, v in current.items() if k != 'parameters'}, 'business facts changed during outer linkage')
        require({k: v for k, v in current['parameters'].items() if k != 'ariadne_node_refs'} == previous['parameters'],
                'existing parameters changed')
    for old, new in zip(before['deliveries'], after['deliveries']):
        require({k: v for k, v in old.items() if k not in {'evidence', 'activity_coverage'}} ==
                {k: v for k, v in new.items() if k not in {'evidence', 'activity_coverage'}},
                'checkpoint snapshot, time or business references changed')
    require(before['completion_interceptions']['events'] == after['completion_interceptions']['events'],
            'Completion events changed')
    require(tree_signature(root/'evidences') == audit['original_evidence_signature'], 'raw archive changed')
    require(tree_signature(root/'case_snapshot/evaluation') == audit['case_evaluation_signature'], 'historical scoring rules changed')
    outer = load_execution(after, root, verify_raw=True)
    node_count = route_count = 0
    if job.mode == 'ariadne_traex':
        require(outer is not None, 'outer evidence not referenced')
        require(outer == obj(audit_root/label/'external-execution.json'), 'published outer timeline differs from audit')
        regenerated = order_audit(obj(root/'case_snapshot/evaluation/scoring.json'), after, outer)
        require(regenerated == obj(root/AUDIT_PATH), 'per-submission gate audit is inconsistent')
        # Count actual event submissions independently of the final session snapshot.
        events = [json.loads(line) for line in (root/outer['evidence'][0]['path']).read_text().splitlines()]
        actual_nodes = {e['step_id'] for e in events if e['type'] == 'node_execution.pending_created' and
                        e['created_at'] <= after['run']['ended_at']}
        require(actual_nodes == {n['step_id'] for n in outer['nodes']}, 'outer node attempts missing or fabricated')
        actual_routes = {e['seq'] for e in events if e['type'] == 'routing.decided' and e['created_at'] <= after['run']['ended_at']}
        require(actual_routes == {r['event_seq'] for r in outer['routes']}, 'routing decisions missing or duplicated')
        route_map = {r['event_seq']: r for r in outer['routes']}
        batch_ends = {e['batch_id']: e['created_at'] for e in events if e['type'] in {'batch.completed', 'batch.failed'}}
        for node in outer['nodes']:
            route = route_map[node['route_event_seq']]
            require(node['node_ref'] in route['selected_nodes'] or node['node_ref'] == 'workflow/node_update',
                    'node submission is not linked to its actual router selection')
            require(route['selected_at'] <= node['submitted_at'], 'node predates router selection')
            if route['trigger']['kind'] == 'after_batch':
                require(batch_ends.get(route['trigger'].get('batch_id'), '') <= route['selected_at'] and
                        route['trigger'].get('batch_id') in batch_ends, 'router selected before prior batch result became available')
        node_count, route_count = len(actual_nodes), len(actual_routes)
        if before['completion_interceptions']['coverage'] != after['completion_interceptions']['coverage']:
            require(outer['root_coverage'] == 'complete' and after['completion_interceptions']['coverage'] == 'complete' and
                    any(e['type'] == 'completion_gate.evaluated' for e in events) and
                    events[-1]['type'] == 'execution_state.finished', 'new Completion coverage not proven')
    else:
        require(after == before and score == prior_score, 'non-Ariadne data or scores changed')
    for old_delivery, new_delivery in zip(prior_score['deliveries'], score['deliveries']):
        old_rules = {rule['id']: rule for rule in old_delivery['order_rules']}
        require(old_rules.keys() == {rule['id'] for rule in new_delivery['order_rules']}, 'new scoring gates were introduced')
        for rule in new_delivery['order_rules']:
            require(rule['max_points'] == old_rules[rule['id']]['max_points'], 'order weights changed')
            if old_rules[rule['id']]['verdict'] == 'violated':
                require(rule['verdict'] == 'violated' and rule['points'] == 0, 'a previously established violation was erased')
    require(score['scores']['max_total'] == prior_score['scores']['max_total'], 'run score allocation changed')
    inputs = read_inputs(job, root/'collection/success.json')
    verify_score(inputs.scoring, after, score, external=outer)
    from run_scripts.evaluator.input_checks import make_validator
    make_validator(obj(root/'case_snapshot'/inputs.scoring['output_schema'])).validate(score)
    check_score_evidence(score, job)
    require(already_collected(job, root/'collection') and already_scored(root/'evaluation', inputs), 'success marker is stale')
    return dict(run=str(label), status='passed', nodes=node_count, routes=route_count,
                old_score=prior_score['scores']['total'], new_score=score['scores']['total'],
                old_order=prior_score['scores']['order'], new_order=score['scores']['order'])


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
            try:
                row = future.result()
            except Exception as error:
                row = dict(run='/'.join(futures[future].parts[-3:]), status='failed', error=str(error).split('\n')[0][:1000])
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    rows.sort(key=lambda r: r['run'])
    write_json(args.audit_dir/'review.json', dict(status='passed' if all(r['status'] == 'passed' for r in rows) else 'failed',
        counts=dict(Counter(r['status'] for r in rows)), routes=sum(r.get('routes', 0) for r in rows),
        nodes=sum(r.get('nodes', 0) for r in rows), runs=rows))
    return int(any(r['status'] != 'passed' for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
