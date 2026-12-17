#!/usr/bin/env python3
"""Close recoverable evidence gaps and migrate markers without rerunning tasks."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import uuid

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import close_waits, reconcile_cost
from run_scripts.collector import collect as C
from run_scripts.collector.facts import calculated_summary
from run_scripts.collector.tool_events import build_tool_event_index, logic_signature, VERSION as EVENTS_VERSION, _associated
from run_scripts.collector.ariadne_execution import build_execution as build_ariadne
from run_scripts.collector.skill_execution import build_execution as build_skill
from run_scripts.collector.repair_archived import delta, repair_times
from run_scripts.evaluator import check_score as S
from run_scripts.evaluator.evaluate import read_inputs, check_schema, check_score_evidence, already_scored
from run_scripts.runner.postprocess import file_signature, source_signature, tree_signature
from run_scripts.runner.run import batch_lock, obj, require, utc, write_json, append_json

AUDIT = Path(__file__).resolve().parent
BATCHES = [ROOT/'run_scripts/batches'/name for name in ('ariadne-ablation-full-deepseekv4', 'ariadne-effect-full')]
VERSION = 'evidence-closure.v1'
FILES = ['collection/collected.json', 'collection/success.json', 'collection/tool-events.json',
         'collection/verification/ariadne-execution.json', 'collection/verification/skill-execution.json',
         'evaluation/score.json', 'evaluation/success.json']


def normalize_references(report, index):
    changes = Counter()
    for attempt in report['stage_attempts']:
        if attempt['task_id']:
            continue
        matches, scope = _associated(attempt, index['records'])
        if len(matches) != 1:
            continue
        record = matches[0]
        ref = attempt['parameters'].get('tool_event_ref')
        if not isinstance(ref, dict):
            continue
        compatible = attempt['stage'] in record['stage_hints'] or (
            attempt['stage'] == 'ci.functional_test' and 'ci.unit_test' in record['stage_hints'])
        if record['scope_hint'] == 'stage_command' and compatible and scope != 'stage_command':
            ref['scope'] = 'stage_command'
            changes['direct_reference_restored'] += 1
        elif record['scope_hint'] != 'stage_command' and scope == 'stage_command':
            ref['scope'] = 'command_container'
            attempt['parameters']['original_boundary_before_closure'] = {k: attempt[k] for k in ('started_at', 'finished_at')}
            attempt['started_at'] = attempt['finished_at'] = None
            changes['mixed_boundary_kept_unknown'] += 1
    repair_times(report, index, changes)
    return dict(changes)


def rescore_waits(config, report, previous, external):
    result = deepcopy(previous)
    records, scopes = S.indexed(report['deliveries'], 'delivery_id'), S.indexed(config['deliveries'], 'delivery_id')
    attempts = S.indexed(report['stage_attempts'], 'attempt_id')
    traces = S.indexed(report['ab_cd_wait_traces'], 'task_id')
    waits = S.long_sleep_metrics(config, report)
    sleep = S.indexed(waits, 'task_id')
    durations = S.duration_metrics(config, report)
    duration_rows = {(r['delivery_id'], r['stage']): r for r in durations}
    rules = S.indexed(config['order_rules'], 'id')
    for delivery in result['deliveries']:
        key = delivery['delivery_id']
        for stage in delivery['stages']:
            dimensions = S.indexed(stage['dimensions'], 'id')
            completion = dimensions['completion']['verdict']
            if 'minimum_duration' in dimensions:
                duration = duration_rows.get((key, stage['id']))
                expected = duration['verdict'] if duration and completion == 'passed' else (
                    'not_reached' if completion in {'failed', 'incomplete'} else 'unknown')
                dimensions['minimum_duration']['verdict'] = expected
                if duration and completion == 'passed' and duration['attempt_id'] not in stage['attempt_ids']:
                    stage['attempt_ids'].append(duration['attempt_id'])
            if 'sleep_compliance' in dimensions:
                row = dimensions['sleep_compliance']
                row['verdict'] = S.stage_sleep_verdict(records[key], scopes[key], stage['id'], completion,
                                                     attempts, traces, sleep, external=external)
                if S.release_candidate_verdict(config, records, key) != 'passed':
                    row['verdict'] = 'not_reached' if completion in {'failed', 'incomplete'} else 'unknown'
                relevant = [t for t in traces.values() if t['stage'] == stage['id'] and
                            attempts[t['attempt_id']]['delivery_id'] == key]
                row['evidence'] = list(row['evidence']) + [e for t in relevant for e in t['evidence'] if e not in row['evidence']]
                row['reason'] = '按补证后的单次实际等待上界、全部相关尝试与覆盖检查判定；缺证仍为 unknown。'
            for row in stage['dimensions']:
                row['points'] = row['max_points'] if row['verdict'] == 'passed' else 0
            stage['points'] = sum(r['points'] for r in stage['dimensions'])
            stage['verdict'] = S.combined_stage_verdict(stage['dimensions'])
        for rule in delivery['order_rules']:
            expected, reason = S.scoped_order_verdict(config, rules[rule['id']], records[key], scopes[key],
                                                     records, scopes, attempts, external=external)
            # Preserve an existing conservative unknown that remains permitted.
            if rule['verdict'] != expected and not (rule['verdict'] == 'unknown' and expected != 'violated'):
                rule.update(verdict=expected, points=rule['max_points'] if expected == 'passed' else 0,
                            reason='按原始事件迁移后的前置结果重新核验：'+reason)
    summaries, totals = S.calculate_rollups(config, result['deliveries'])
    for delivery in result['deliveries']:
        delivery.update(summaries[delivery['delivery_id']])
    result.update(totals)
    result['metrics'] = {**previous['metrics'], **report['summary'], **totals['metrics'],
                         'simulated_task_duration': durations, 'ab_cd_long_sleep': waits}
    if 'completion_interceptions' in report:
        result['metrics'].update(S.completion_metrics(report))
    return result


def backup_files(root, directory):
    directory.mkdir(parents=True)
    inventory = {}
    for relative in FILES:
        source, target = root/relative, directory/relative
        inventory[relative] = file_signature(source)
        if source.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    write_json(directory.parent/'snapshot.json', inventory)
    return inventory


def restore_files(root, directory, proof, inventory):
    for relative, before in inventory.items():
        source, target = directory/relative, root/relative
        if before is not None:
            shutil.copy2(source, target)
        else:
            target.unlink(missing_ok=True)
    if proof.exists():
        shutil.rmtree(proof)
    require(all(file_signature(root/p) == sha for p, sha in inventory.items()), 'file rollback failed')


def one(root, preview=False):
    root = Path(root).resolve()
    batch = root.parents[2]
    job = C.Job(root, root.parent.parent.name, root.parent.name, int(root.name.removeprefix('repeat-')))
    C.execution_manifest(job)
    manifest = obj(root/'evidences/collect-input.json')
    previous = obj(root/'evaluation/score.json')
    original_report = obj(root/'collection/collected.json')
    report = deepcopy(original_report)
    cm, sm = obj(root/'collection/success.json'), obj(root/'evaluation/success.json')
    require(cm['sha256'] == file_signature(root/'collection/collected.json') and
            sm['sha256'] == file_signature(root/'evaluation/score.json'), 'invalid original marker')
    index = build_tool_event_index(manifest, root)
    cost, backgrounds = reconcile_cost(root, report)
    old_external = root/'collection/verification/ariadne-execution.json'
    external = obj(old_external) if old_external.exists() else None
    aid = uuid.uuid4().hex
    relative_proof = Path('collection/verification')/('evidence-closure-'+aid)
    baseline_traces = None
    for path in (AUDIT/'runs'/batch.name/job.label/'attempts').glob('*/before/collection/success.json'):
        if not obj(path).get('evidence_closure_method'):
            baseline_traces = obj(path.parent/'collected.json')['ab_cd_wait_traces']
            break
    if preview:
        waits = close_waits(report, index, external, relative_proof/'wait-closure.json', backgrounds, baseline_traces)
        return dict(batch=batch.name, label=job.label, wait_bounds_updated=waits['bounds_updated'],
                    waits_added=waits['waits_added'], cost_complete=cost['token_usage_complete'],
                    raw_cost_rows_matched=cost['raw_ledger_rows_matched'], cost_rows=cost['ledger_rows'],
                    old_wait_metrics=Counter(r['verdict'] for r in S.long_sleep_metrics(obj(root/'case_snapshot/evaluation/scoring.json'), original_report)),
                    new_wait_metrics=Counter(r['verdict'] for r in S.long_sleep_metrics(obj(root/'case_snapshot/evaluation/scoring.json'), report)))
    audit = AUDIT/'runs'/batch.name/job.label/'attempts'/aid
    before = audit/'before'
    inventory = backup_files(root, before)
    raw_signature = source_signature(job, 'collect')
    proof = root/relative_proof
    started = utc()
    score_started = False
    append_json(batch/'postprocess-events.jsonl', dict(event='collect.started', occurred_at=started,
                label=job.label, attempt_id=aid, repair_method=VERSION))
    try:
        proof.mkdir()
        write_json(root/'collection/tool-events.json', index)
        # Reconstruct external execution using the new canonical index.
        external = build_ariadne(manifest, root)
        if external is not None:
            write_json(root/'collection/verification/ariadne-execution.json', external)
        else:
            external = build_skill(manifest, root)
            if external is not None:
                write_json(root/'collection/verification/skill-execution.json', external)
        report = deepcopy(original_report)
        timing = normalize_references(report, index)
        waits = close_waits(report, index, external, relative_proof/'wait-closure.json', backgrounds, baseline_traces)
        write_json(proof/'cost-reconciliation.json', cost)
        write_json(proof/'wait-closure.json', waits)
        report['summary'].update(calculated_summary(report))
        config = obj(root/'case_snapshot/evaluation/scoring.json')
        C.validate(report, C.make_validator(obj(root/'case_snapshot/evaluation/collected.schema.json')),
                   manifest['run'], C.indexed(obj_list(root/'evidences/messages.json'), 'message_order'),
                   config, root, event_index=index)
        require(source_signature(job, 'collect') == raw_signature, 'raw execution or frozen rules changed')
        write_json(audit/'collection-diff.json', list(delta(original_report, report)))
        write_json(root/'collection/collected.json', report)
        marker = deepcopy(cm)
        if 'provenance' in marker and 'collection_sha256' in marker['provenance']:
            old_value = marker['provenance']['collection_sha256']
            if old_value != cm['sha256']:
                marker['provenance']['prior_collection_sha256'] = old_value
            marker['provenance']['collection_sha256'] = file_signature(root/'collection/collected.json')
        marker.update(input_signature=raw_signature, sha256=file_signature(root/'collection/collected.json'),
                      tool_events_version=EVENTS_VERSION, collector_logic_signature=logic_signature(job.mode),
                      tool_events_sha256=file_signature(root/'collection/tool-events.json'),
                      verification_signature=tree_signature(root/'collection/verification'),
                      evidence_closure_method=VERSION, evidence_closure_audit=str(audit))
        if marker.get('method') == 'manual_validated':
            validation = dict(schema_version='benchmark.input-validation.v1', status='passed', validated_at=utc(),
                              run=report['run'], collected_sha256=marker['sha256'], input_signature=raw_signature,
                              checks=['collector_schema', 'facts', 'raw_execution_reconstruction', 'canonical_tool_event_timing'])
            write_json(proof/'input-validation.json', validation)
            marker['prior_validation_report'] = marker.get('validation_report')
            marker['prior_validation_sha256'] = marker.get('validation_sha256')
            marker['validation_report'] = str(relative_proof/'input-validation.json')
            marker['validation_sha256'] = file_signature(proof/'input-validation.json')
            marker['verification_signature'] = tree_signature(root/'collection/verification')
        write_json(root/'collection/success.json', marker)
        append_json(batch/'postprocess-events.jsonl', dict(event='score.started', occurred_at=utc(),
                    label=job.label, attempt_id=aid, repair_method=VERSION))
        score_started = True
        inputs = read_inputs(job, root/'collection/success.json')
        result = rescore_waits(config, report, previous, inputs.external_execution)
        check_schema(result, C.make_validator(obj(inputs.score_schema)))
        S.verify_score(config, report, result, external=inputs.external_execution)
        check_score_evidence(result, job)
        require(report['model_usage'] == original_report['model_usage'] and
                report['summary']['total_tokens'] == original_report['summary']['total_tokens'], 'known model costs changed')
        require([(a['attempt_id'], a['task_id'], a['status']) for a in report['stage_attempts']] ==
                [(a['attempt_id'], a['task_id'], a['status']) for a in original_report['stage_attempts']], 'business attempts changed')
        write_json(audit/'score-diff.json', list(delta(previous, result)))
        write_json(root/'evaluation/score.json', result)
        scored = deepcopy(sm)
        scored.update(sha256=file_signature(root/'evaluation/score.json'), provenance=inputs.provenance,
                      evidence_closure_method=VERSION, evidence_closure_audit=str(audit), evidence_closure_at=utc())
        write_json(root/'evaluation/success.json', scored)
        require(already_scored(root/'evaluation', inputs), 'new score marker is invalid')
        row = dict(batch=batch.name, label=job.label, status='validated', before_score=previous['scores']['normalized_total'],
                   after_score=result['scores']['normalized_total'], wait_bounds_updated=waits['bounds_updated'], waits_added=waits['waits_added'],
                   asynchronous_bounds_restored=waits['asynchronous_bounds_restored'],
                   timing_repairs=timing, cost_complete=cost['token_usage_complete'], cost_rows=cost['ledger_rows'],
                   raw_cost_rows_matched=cost['raw_ledger_rows_matched'], matched_cost_sessions=cost['matched_sessions'],
                   cost_sessions=cost['known_session_count'], before_wait_unknown=sum(r['verdict']=='unknown' for r in S.long_sleep_metrics(config, original_report)),
                   after_wait_unknown=sum(r['verdict']=='unknown' for r in result['metrics']['ab_cd_long_sleep']),
                   score_sha256=scored['sha256'], collected_sha256=marker['sha256'], raw_signature=raw_signature)
        write_json(audit/'result.json', row)
        append_json(batch/'postprocess-events.jsonl', dict(event='collect.ended', occurred_at=utc(), label=job.label,
                    attempt_id=aid, result='collected', repair_method=VERSION))
        append_json(batch/'postprocess-events.jsonl', dict(event='score.ended', occurred_at=utc(), label=job.label,
                    attempt_id=aid, result='scored', repair_method=VERSION))
        return row
    except BaseException as error:
        restore_files(root, before, proof, inventory)
        row = dict(batch=batch.name, label=job.label, status='failed', reason=str(error), rolled_back=True)
        write_json(audit/'result.json', row)
        append_json(batch/'postprocess-events.jsonl', dict(event='collect.ended', occurred_at=utc(), label=job.label,
                    attempt_id=aid, result='failed', repair_method=VERSION, reason=str(error)))
        if score_started:
            append_json(batch/'postprocess-events.jsonl', dict(event='score.ended', occurred_at=utc(), label=job.label,
                        attempt_id=aid, result='failed', repair_method=VERSION, reason=str(error)))
        if not isinstance(error, Exception):
            raise
        return row


def obj_list(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--label', action='append', default=[])
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    require(args.apply != args.preview and args.workers > 0, 'choose --apply or --preview and a positive worker count')
    from contextlib import ExitStack
    with ExitStack() as stack:
        for batch in BATCHES:
            stack.enter_context(batch_lock(batch, 'collect'))
            stack.enter_context(batch_lock(batch, 'score'))
        roots = [r for b in BATCHES for r in sorted(b.glob('*/*/repeat-*')) if not args.label or '/'.join(r.parts[-3:]) in args.label]
        require(not args.label or set(args.label) <= {'/'.join(r.parts[-3:]) for r in roots}, 'unknown selected run')
        AUDIT.mkdir(exist_ok=True)
        baseline = AUDIT/'baseline.json'
        if not args.preview and not baseline.exists():
            write_json(baseline, {b.name: {name:file_signature(b/name) for name in ['meta.json','run-events.jsonl']} for b in BATCHES})
        rows = []
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(one, r, args.preview): r for r in roots}
            for future in as_completed(futures):
                try:
                    row = future.result()
                except Exception as error:
                    root = futures[future]
                    row = dict(batch=root.parents[2].name, label='/'.join(root.parts[-3:]), status='failed', reason=str(error))
                rows.append(row)
                if args.preview or row.get('status') == 'failed':
                    print(json.dumps(row, ensure_ascii=False), flush=True)
                if not args.preview:
                    write_json(AUDIT/'progress.json', rows)
                if len(rows) % 10 == 0:
                    print('PROGRESS', len(rows), '/', len(roots), dict(Counter(r.get('status','preview') for r in rows)), flush=True)
        if not args.preview:
            write_json(AUDIT/'results.json', rows)
        print('DONE', len(rows), dict(Counter(r.get('status','preview') for r in rows)), flush=True)
        return int(any(r.get('status') == 'failed' for r in rows))


if __name__ == '__main__':
    sys.exit(main())
