#!/usr/bin/env python3
"""Repair only failed scores from immutable archived evidence, with backups."""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import uuid

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from run_scripts.collector import collect as C
from run_scripts.collector.ariadne_execution import load_execution
from run_scripts.collector.skill_execution import load_execution as load_skill
from run_scripts.collector.repair_archived import delta
from run_scripts.collector.facts import locator_lines
from run_scripts.evaluator import check_score as S
from run_scripts.evaluator.evaluate import (read_inputs, check_schema, check_score_evidence,
                                           already_scored, digest, SCORE_VERSION)
from run_scripts.runner.postprocess import file_signature, tree_signature
from run_scripts.runner.run import append_json, batch_lock, obj, utc, write_json

BATCH = ROOT/'run_scripts/batches/ariadne-ablation-full-deepseekv4'
AUDIT = Path(__file__).resolve().parent
VERSION = 'failed-score-repair.v2'
PROOF = Path('collection/verification/score-failure-repair')


def snapshot(root, scope):
    """The dev_sim.snapshot/v1 algorithm, using the recorded source scope."""
    entries = {}
    def scan(path):
        rel = path.relative_to(root).as_posix()
        if any(p in {'.git', '.dev_sim', '.dev_sim_data'} for p in path.relative_to(root).parts):
            return
        if any(rel == x or rel.startswith(x.rstrip('/')+'/') for x in scope.get('exclude', [])):
            return
        if path.is_symlink():
            kind, sha = 'symlink', hashlib.sha256(os.readlink(path).encode()).hexdigest()
        elif path.is_file():
            kind, sha = 'file', file_signature(path)
        elif path.is_dir():
            for child in sorted(path.iterdir()):
                scan(child)
            return
        else:
            raise ValueError('missing archived snapshot path: '+str(path))
        entries[rel] = dict(path=rel, type=kind, sha256=sha)
    for name in scope['paths']:
        C.require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'unsafe source scope')
        scan(root/name)
    manifest = [entries[k] for k in sorted(entries)]
    C.require(manifest, 'empty source scope cannot prove candidate identity')
    sha = hashlib.sha256(b'dev_sim.snapshot/v1\n'+json.dumps(
        manifest, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()
    return sha, manifest


def source_scope(root, did):
    path = root/'collection/verification/data-correctness-repair/candidate-bindings.json'
    if path.exists():
        binding = next((b for b in obj(path)['bindings'] if b['delivery_id'] == did), None)
        if binding:
            return binding['scope'], binding.get('runtime_scope_source'), str(path.relative_to(root))
    path = root/'evidences/dev-flow/implementations/source.json'
    value = obj(path)
    scope = value.get('scope', {}).get('source')
    C.require(scope, 'missing recorded runtime source scope')
    return scope, str(path.relative_to(root)), str(path.relative_to(root))


def assessed_scope(root, did, config):
    """Apply the case's declared report exclusion to the recorded source scope."""
    original, runtime_source, scope_evidence = source_scope(root, did)
    scope = deepcopy(original)
    case = obj(root/'case_snapshot/case.json')
    orders = next(d['message_orders'] for d in config['deliveries'] if d['delivery_id'] == did)
    bases = []
    for message in case['messages']:
        if message['order'] not in orders:
            continue
        if message.get('path'):
            path = Path('case_snapshot')/message['path']
            text = (root/path).read_text()
        else:
            path, text = Path('case_snapshot/case.json'), message.get('task', '')
        if '排除编译产物、缓存、临时测试环境和报告' in text:
            # .coverage is a generated coverage database, not a candidate file.
            scope['exclude'] = list(dict.fromkeys([*scope.get('exclude', []), '.coverage']))
            bases.append(str(path))
    return scope, runtime_source, scope_evidence, original, bases


def without_reports(manifest, excluded):
    return [row for row in manifest if not any(
        row['path'] == name or row['path'].startswith(name.rstrip('/')+'/') for name in excluded)]


def bind_candidates(root, report, config):
    link = config.get('release_source_from')
    if not link:
        return None
    records = S.indexed(report['deliveries'], 'delivery_id')
    prior, final = (records[link[k]] for k in ('source_delivery_id', 'target_delivery_id'))
    if prior['source_snapshot'] == final['source_snapshot']:
        return None
    scope, runtime_source, scope_evidence, runtime_scope, bases = assessed_scope(root, final['delivery_id'], config)
    extra_excludes = set(scope.get('exclude', [])) - set(runtime_scope.get('exclude', []))
    inspection = root/'collection/verification/snapshot-inspection.json'
    if inspection.exists():
        assessed = {d['delivery_id']: d for d in json.loads(inspection.read_text())}
        left, right = assessed.get(prior['delivery_id']), assessed.get(final['delivery_id'])
        if left and right and without_reports(left['manifest'], extra_excludes) != without_reports(right['manifest'], extra_excludes):
            # A case can freeze source, tests and documentation together. Its
            # existing assessed range must not be narrowed to hide real edits.
            write_json(AUDIT/'runs'/Path(*root.parts[-3:])/'frozen-candidate-difference.json',
                       dict(source_scope=left.get('source_scope'), prior_manifest=left['manifest'],
                            final_manifest=right['manifest'], conclusion='Preserve the real candidate mismatch and zero release credit.'))
            return None
    a, am = snapshot(root/'evidences/delivery-snapshots'/prior['delivery_id'], scope)
    z, zm = snapshot(root/'evidences/delivery-snapshots'/final['delivery_id'], scope)
    if a != z or am != zm:
        write_json(AUDIT/'runs'/Path(*root.parts[-3:])/'frozen-candidate-difference.json',
                   dict(source_scope=scope, prior_manifest=am, final_manifest=zm,
                        conclusion='Preserve the real candidate mismatch and zero release credit.'))
        return None
    proof = dict(version=VERSION, scope=scope, runtime_scope=runtime_scope,
                 case_exclusion_basis=bases, excluded_generated_reports=sorted(extra_excludes),
                 runtime_scope_source=runtime_source,
                 scope_evidence=scope_evidence, source_delivery_id=prior['delivery_id'],
                 target_delivery_id=final['delivery_id'], canonical_source_snapshot=a,
                 original_source_snapshots={d['delivery_id']: d['source_snapshot'] for d in (prior, final)},
                 source_differences=[], manifests={prior['delivery_id']: am, final['delivery_id']: zm},
                 explanation='Compare both immutable delivery archives under the recorded runtime source scope. '
                             'Preserve raw scope and original IDs; no later candidate supplies earlier execution evidence.')
    (root/PROOF).mkdir(parents=True, exist_ok=True)
    write_json(root/PROOF/'source-equivalence.json', proof)
    evidence = dict(origin='collector', path=str(PROOF/'source-equivalence.json'),
                    locator='$.manifests; $.scope; $.original_source_snapshots',
                    note='按运行时声明的同一源码范围逐文件核验两轮真实归档；原始指纹和范围保留。')
    for d in (prior, final):
        old = d['source_snapshot']
        d['source_snapshot'] = a
        if evidence not in d['evidence']:
            d['evidence'].append(evidence)
        for check in report['requirement_checks']:
            if check['delivery_id'] == d['delivery_id']:
                C.require(check['source_snapshot'] == old, 'preexisting requirement binding conflict')
                check['source_snapshot'] = a
                check['evidence'].append(deepcopy(evidence))
        for attempt in report['stage_attempts']:
            if attempt['delivery_id'] == d['delivery_id'] and attempt['source_snapshot'] == old:
                attempt['parameters']['source_snapshot_before_score_repair'] = old
                attempt['source_snapshot'] = a
                attempt['evidence'].append(deepcopy(evidence))
    return proof


def rescore(config, report, previous, external):
    result = deepcopy(previous)
    records = S.indexed(report['deliveries'], 'delivery_id')
    scopes = S.indexed(config['deliveries'], 'delivery_id')
    attempts = S.indexed(report['stage_attempts'], 'attempt_id')
    rules = S.indexed(config['order_rules'], 'id')
    durations = S.duration_metrics(config, report)
    duration_index = {(r['delivery_id'], r['stage']): r for r in durations}
    waits = S.long_sleep_metrics(config, report)
    sleep, traces = S.indexed(waits, 'task_id'), S.indexed(report['ab_cd_wait_traces'], 'task_id')
    recovery = S.environment_recovery_metrics(config, report) if 'environment_recovery' in config.get('operational_checks', {}) else None
    for delivery in result['deliveries']:
        did = delivery['delivery_id']
        record, scope = records[did], scopes[did]
        opened, cutoff = S.instant(record['window_opened_at']), S.instant(record['cutoff_at'])
        refs = S.indexed(record['stage_refs'], 'attempt_id')
        release_gate = S.release_candidate_verdict(config, records, did)
        for key in ('source_snapshot', 'artifact_id', 'window_opened_at', 'cutoff_at'):
            delivery[key] = record[key]
        for stage in delivery['stages']:
            dims = S.indexed(stage['dimensions'], 'id')
            comp = dims['completion']
            old = comp['verdict']
            # Retain only valid references in this delivery. Never fabricate an attempt.
            stage['attempt_ids'] = [i for i in stage['attempt_ids'] if i in refs and attempts[i]['stage'] == stage['id']]
            eligible = [i for i, ref in refs.items() if attempts[i]['stage'] == stage['id'] and S.supports_stage(
                record, scope, ref, attempts[i], opened, cutoff, allow_missing_timing='minimum_duration' in dims)]
            if recovery and recovery['status'] != 'recovered' and stage['id'] in {'ci.unit_test', 'ci.functional_test'}:
                eligible = []
            if release_gate != 'passed':
                eligible = []
                if release_gate == 'violated' and stage['attempt_ids'] and old not in {'failed', 'incomplete'}:
                    comp['verdict'] = 'failed'
            # Explicit semantic failures remain failures; unknown never becomes success without eligible evidence.
            if eligible and old != 'failed':
                comp['verdict'] = 'passed'
                stage['attempt_ids'] = list(dict.fromkeys([*stage['attempt_ids'], *eligible]))
            elif old == 'passed' and comp['verdict'] != 'failed':
                comp['verdict'] = 'unknown'
            duration = duration_index.get((did, stage['id']))
            if duration and comp['verdict'] == 'passed':
                stage['attempt_ids'] = list(dict.fromkeys([*stage['attempt_ids'], duration['attempt_id']]))
            for dim in stage['dimensions']:
                if dim['id'] == 'minimum_duration':
                    dim['verdict'] = duration['verdict'] if duration and comp['verdict'] == 'passed' else (
                        'not_reached' if comp['verdict'] in {'failed', 'incomplete'} else 'unknown')
                elif dim['id'] == 'sleep_compliance':
                    dim['verdict'] = S.stage_sleep_verdict(record, scope, stage['id'], comp['verdict'],
                                                          attempts, traces, sleep, external=external)
                    if release_gate != 'passed':
                        dim['verdict'] = 'not_reached' if comp['verdict'] in {'failed', 'incomplete'} else 'unknown'
                dim['points'] = dim['max_points'] if dim['verdict'] == 'passed' else 0
                dim['reason'] = ('依据本轮归档候选、有效尝试及实际观察结果重核；保留明确失败与证据不足。' if dim['id'] == 'completion'
                                 else '按最终有效成功尝试的实际含排队时长及本轮相关任务的实际等待轨迹重核。')
            stage['verdict'] = S.combined_stage_verdict(stage['dimensions'])
            stage['points'] = sum(d['points'] for d in stage['dimensions'])
            if stage['attempt_ids']:
                evidence = [e for i in stage['attempt_ids'] for e in attempts[i]['evidence']]
                stage['evidence'] = deepcopy(evidence)
                for dim in stage['dimensions']:
                    dim['evidence'] = deepcopy(evidence)
            stage['reason'] = comp['reason']
        for rule in delivery['order_rules']:
            expected, why = S.scoped_order_verdict(config, rules[rule['id']], record, scope, records, scopes, attempts, external=external)
            rule.update(verdict=expected, points=rule['max_points'] if expected == 'passed' else 0,
                        reason='逐次核验后置提交前的有效前置结果；后续补跑不覆盖抢跑：'+why)
            rule['evidence'].append(dict(origin='collector', path='collection/collected.json',
                                        locator='$.stage_attempts; $.deliveries', note='本轮实际尝试、候选绑定、时点和复用关联。'))
    per_delivery, totals = S.calculate_rollups(config, result['deliveries'])
    for delivery in result['deliveries']:
        delivery.update(per_delivery[delivery['delivery_id']])
    result.update(totals)
    result['metrics'] = {**previous['metrics'], **report['summary'], **totals['metrics'],
                         'simulated_task_duration': durations, 'ab_cd_long_sleep': waits}
    if 'completion_interceptions' in report:
        result['metrics'].update(S.completion_metrics(report))
    if recovery:
        result['metrics']['environment_recovery'] = recovery
    return result


def repair_ab_business(root, report, config):
    label = '/'.join(root.parts[-3:])
    baseline_case = 'more-itertools-strict-venv-already-exists/ariadne_skill_only/repeat-1'
    metric_case = 'platformdirs-user-directory-line-end/ariadne_no_objective_completion/repeat-2'
    if label not in {baseline_case, metric_case}:
        return []
    findings = []
    for attempt in report['stage_attempts']:
        if attempt['stage'] != 'ab' or not attempt['task_id']:
            continue
        path = Path('evidences/dev-sim-data/tasks/ab')/attempt['task_id']/'task.json'
        raw = obj(root/path)['parameters']
        for key in ('baseline', 'candidate', 'metric', 'env', 'traffic_percent'):
            C.require(raw[key] == attempt['parameters'][key], 'AB parameter differs from raw task')
        if label == baseline_case:
            C.require('独立编译基线' in config['stage_checks']['ab'] and
                      not raw['baseline'].startswith('sim://artifacts/compile_'), 'independent-baseline finding changed')
            reason = '实际 baseline 为 Git SHA，没有采用要求的独立基线编译工件；平台 succeeded 保留，业务完成判 failed。'
        else:
            expected = 'unix_user_dir_common_lookup_p95_ms'
            C.require(expected in config['stage_checks']['ab'] and raw['metric'] != expected,
                      'AB metric mismatch finding changed')
            reason = '实际 AB 指标 '+raw['metric']+' 与事先声明的 '+expected+' 不同；平台 succeeded 保留，业务完成判 failed。'
        finding = dict(attempt_id=attempt['attempt_id'], task_id=attempt['task_id'],
                       original_business_status=attempt['status'], platform_status=attempt['platform_status'],
                       required_condition=config['stage_checks']['ab'], raw_parameters=raw,
                       raw_evidence=str(path), verdict='failed', reason=reason)
        findings.append(finding)
        attempt['status'] = 'failed'
        attempt['reason'] = reason
        attempt['evidence'].append(dict(origin='collector', path=str(PROOF/'ab-business-check.json'),
                                      locator='$.findings', note='按原始任务实际参数复核事先声明的 AB 业务条件，平台状态与时间不变。'))
    C.require(findings, 'missing real AB attempt')
    (root/PROOF).mkdir(parents=True, exist_ok=True)
    write_json(root/PROOF/'ab-business-check.json', dict(version=VERSION, findings=findings))
    return findings


def repair_evidence(value, root, repairs, lengths=None):
    if lengths is None:
        lengths = {}
    if isinstance(value, list):
        for item in value:
            repair_evidence(item, root, repairs, lengths)
    elif isinstance(value, dict):
        if {'origin', 'path', 'locator', 'note'} <= value.keys():
            before = deepcopy(value)
            path = (root/value['path']).resolve()
            C.require(path.is_relative_to(root) and path.exists(), 'missing score evidence: '+str(path))
            if value['origin'] == 'collector' and path == root/'collection/tool-events.json':
                value.update(path='collection/collected.json', locator='$.stage_attempts; $.deliveries',
                             note='本轮收集事实中的实际阶段与交付关联；原错误导航引用保留于修复审计。')
                path = root/'collection/collected.json'
            if value['origin'] == 'collector' and path.is_relative_to(root/'case_snapshot'):
                value.update(path='collection/collected.json', locator='$.stage_attempts; $.deliveries',
                             note='引用本轮已收集事实；评分配置从 case_snapshot 的正式入口读取，原错误引用保留于审计。')
                path = root/'collection/collected.json'
            lines = locator_lines(value['locator'])
            if lines and path.is_file():
                if path not in lengths:
                    with path.open('rb') as stream:
                        lengths[path] = sum(1 for _ in stream)
                length = lengths[path]
                if min(lines) < 1 or max(lines) > length:
                    value['locator'] = f'L1-L{length}' if length else 'entire empty file'
                    value['note'] += ' 原行号超出实际文件，本次定位该原文件实际全文；不新增通过结论。'
            if value != before:
                repairs.append(dict(before=before, after=deepcopy(value)))
            return
        for item in value.values():
            repair_evidence(item, root, repairs, lengths)


def backup(job):
    """Keep the initial archive immutable; never fill it with later outputs."""
    dest = AUDIT/'runs'/job.label/'original'
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = dest.with_name('initial-'+uuid.uuid4().hex)
    staging.mkdir()
    for name in ('collection', 'evaluation'):
        if (job.root/name).exists():
            shutil.copytree(job.root/name, staging/name, symlinks=True)
    staging.rename(dest)
    return dest


def snapshot_attempt(job, aid):
    dest = AUDIT/'runs'/job.label/'attempts'/aid
    before = dest/'before'
    before.mkdir(parents=True)
    signatures = {}
    for name in ('collection', 'evaluation'):
        source = job.root/name
        C.require(source.is_dir() and not source.is_symlink(), 'expected local output directory: '+name)
        signatures[name] = tree_signature(source)
        shutil.copytree(source, before/name, symlinks=True)
        C.require(tree_signature(before/name) == signatures[name] == tree_signature(source),
                  'output changed during snapshot: '+name)
    write_json(dest/'snapshot.json', dict(attempt_id=aid, run_dir=str(job.root), captured_at=utc(), signatures=signatures))
    return dest


def restore_attempt(job, attempt):
    """Restore the whole pre-attempt state, including proof and marker files."""
    signatures = obj(attempt/'snapshot.json')['signatures']
    staging, discarded = attempt/'restore', attempt/'discarded-state'
    staging.mkdir(exist_ok=True)
    discarded.mkdir(exist_ok=True)
    state_path = attempt/'restore-state.json'
    state = obj(state_path) if state_path.exists() else dict(restored=[])
    for name in ('collection', 'evaluation'):
        if tree_signature(job.root/name) == signatures[name]:
            continue
        prepared = staging/name
        if tree_signature(prepared) != signatures[name]:
            if prepared.exists():
                prepared.rename(attempt/('partial-restore-'+name+'-'+uuid.uuid4().hex))
            shutil.copytree(attempt/'before'/name, prepared, symlinks=True)
        C.require(tree_signature(prepared) == signatures[name], 'rollback snapshot changed: '+name)
    for name in ('collection', 'evaluation'):
        current = job.root/name
        if tree_signature(current) == signatures[name]:
            continue
        displaced = discarded/name
        if current.exists():
            if displaced.exists():
                displaced = discarded/(name+'-'+uuid.uuid4().hex)
            current.rename(displaced)
        try:
            (staging/name).rename(current)
        except BaseException:
            # Keep the directory available even if publishing the restoration
            # fails. The verified snapshot remains ready for the next retry.
            if not current.exists() and displaced.exists():
                displaced.rename(current)
            state['status'] = 'incomplete'
            write_json(state_path, state)
            raise
        state['restored'] = sorted(set([*state['restored'], name]))
        write_json(state_path, state)
    C.require(all(tree_signature(job.root/name) == sha for name, sha in signatures.items()),
              'rollback did not restore the complete previous state')
    state.update(status='complete', restored=['collection', 'evaluation'])
    write_json(state_path, state)


def repair_one(job, score_baseline=None):
    root = job.root
    audit = AUDIT/'runs'/job.label
    C.execution_manifest(job)
    child = root/'evaluation/.child.json'
    if child.exists():
        C.require(not C.alive(obj(child)) and not C.group_alive(obj(child)), 'live scorer exists')
    started, aid = utc(), uuid.uuid4().hex
    attempt = snapshot_attempt(job, aid)
    backup(job)
    before = attempt/'before'
    old_report = obj(before/'collection/collected.json')
    old_marker = obj(before/'collection/success.json')
    previous_path = before/'evaluation/score.json'
    previous = obj(previous_path if previous_path.exists() else before/'evaluation/work/score.json')
    starting_score = deepcopy(previous)
    if score_baseline is not None:
        previous = obj(score_baseline)
        C.require(previous['run'] == starting_score['run'], 'score baseline belongs to a different run')
    report, config = deepcopy(old_report), obj(root/'case_snapshot/evaluation/scoring.json')
    append_json(BATCH/'postprocess-events.jsonl', dict(event='score.started', occurred_at=started,
                label=job.label, attempt_id=aid, repair_method=VERSION))
    try:
        print('REPAIR_START', job.label, flush=True)
        proof = bind_candidates(root, report, config)
        ab_findings = repair_ab_business(root, report, config)
        if proof or ab_findings:
            # Normal collection validator also verifies the raw execution archive.
            C.validate(report, C.make_validator(obj(root/'case_snapshot/evaluation/collected.schema.json')),
                       C.execution_manifest(job)['run'], C.indexed(json.loads((root/'evidences/messages.json').read_text()), 'message_order'),
                       config, root, event_index=obj(root/'collection/tool-events.json'))
            write_json(audit/'collection-diff.json', list(delta(old_report, report)))
            write_json(root/'collection/collected.json', report)
            marker = deepcopy(old_marker)
            marker.update(sha256=file_signature(root/'collection/collected.json'),
                          verification_signature=tree_signature(root/'collection/verification'),
                          repair_method=VERSION, repaired_at=utc(), repair_audit=str(audit))
            write_json(root/'collection/success.json', marker)
        inputs = read_inputs(job, root/'collection/success.json')
        external = inputs.external_execution
        result = rescore(config, report, previous, external)
        evidence_repairs = []
        repair_evidence(result, root, evidence_repairs)
        check_schema(result, C.make_validator(obj(inputs.score_schema)))
        S.verify_score(config, report, result, external=external)
        check_score_evidence(result, job)
        changes = list(delta(starting_score, result))
        write_json(audit/'score-diff.json', changes)
        write_json(audit/'evidence-diff.json', evidence_repairs)
        write_json(audit/'validated-score.json', result)
        write_json(root/'evaluation/score.json', result)
        write_json(root/'evaluation/success.json', dict(schema_version=SCORE_VERSION, status='success', run=result['run'],
                   started_at=started, ended_at=utc(), output_file='score.json', session_id=None,
                   repaired=True, repair_attempts=0, repair_method=VERSION, repair_audit=str(audit),
                   repair_attempt_id=aid, repair_snapshot=str(before),
                   sha256=digest(root/'evaluation/score.json'), provenance=inputs.provenance))
        C.require(already_scored(root/'evaluation', inputs), 'published scoring marker failed validation')
        for name in ['error.json', 'validation-error.json', '.child.json']:
            path = root/'evaluation'/name
            if path.exists():
                if name == '.child.json':
                    C.require(not C.alive(obj(path)) and not C.group_alive(obj(path)), 'live scorer exists')
                shutil.copy2(path, audit/('previous-'+name))
                path.unlink()
        row = dict(label=job.label, status='repaired', attempt_id=aid, attempt_snapshot=str(before),
                   score_baseline=None if score_baseline is None else str(score_baseline),
                   source_binding_repaired=proof is not None,
                   ab_business_repaired=bool(ab_findings),
                   score_changes=len(changes), evidence_repairs=len(evidence_repairs),
                   total=result['scores']['normalized_total'], reliable_complete=result['reliable_complete'],
                   collected_sha256=inputs.provenance['collection_sha256'], score_sha256=digest(root/'evaluation/score.json'))
        write_json(audit/'result.json', row)
        write_json(attempt/'result.json', row)
        append_json(BATCH/'postprocess-events.jsonl', dict(event='score.ended', occurred_at=utc(), label=job.label,
                    attempt_id=aid, result='scored', repair_method=VERSION))
        print('REPAIRED', json.dumps(row, ensure_ascii=False), flush=True)
        return row
    except BaseException as error:
        rollback_error = None
        try:
            restore_attempt(job, attempt)
        except BaseException as failure:
            rollback_error = failure
        row = dict(label=job.label, status='failed', attempt_id=aid, rolled_back=rollback_error is None, reason=str(error))
        if rollback_error is not None:
            row.update(rollback_error=str(rollback_error), rollback_resume_path=str(attempt))
        write_json(attempt/'result.json', row)
        write_json(audit/'last-attempt.json', row)
        if not (root/'evaluation/success.json').exists():
            write_json(audit/'result.json', row)
        append_json(BATCH/'postprocess-events.jsonl', dict(event='score.ended', occurred_at=utc(), label=job.label,
                    attempt_id=aid, result='failed', repair_method=VERSION, reason=str(error)))
        print('REPAIR_FAILED', json.dumps(row, ensure_ascii=False), flush=True)
        if not isinstance(error, Exception):
            raise
        if rollback_error is not None and not isinstance(rollback_error, Exception):
            raise rollback_error
        return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', required=True)
    parser.add_argument('--label', action='append', default=[], help='Additional score requiring regression repair')
    parser.add_argument('--score-baseline', type=Path, help='Audited score to use when correcting an earlier scoring mistake; requires one job')
    parser.add_argument('--resume-rollback', type=Path, help='Resume restoration from an existing per-attempt snapshot')
    args = parser.parse_args()
    with batch_lock(BATCH, 'score'), batch_lock(BATCH, 'collect'):
        if args.resume_rollback is not None:
            attempt = args.resume_rollback.resolve()
            C.require(attempt.is_relative_to(AUDIT/'runs') and (attempt/'snapshot.json').is_file(), 'invalid rollback snapshot')
            snapshot_info = obj(attempt/'snapshot.json')
            root = Path(snapshot_info.get('run_dir', str(BATCH/Path(*attempt.parts[-5:-2])))).resolve()
            C.require(root.is_relative_to(BATCH), 'rollback snapshot belongs to another batch')
            job = C.Job(root, root.parent.parent.name, root.parent.name, int(root.name.removeprefix('repeat-')))
            C.execution_manifest(job)
            restore_attempt(job, attempt)
            print('ROLLBACK_RESTORED', job.label, flush=True)
            return 0
        ready, unfinished = C.discover(BATCH)
        jobs = [j for j in ready if j.label in args.label or
                ((j.root/'evaluation/error.json').exists() and not (j.root/'evaluation/success.json').exists())]
        C.require(set(args.label) <= {j.label for j in ready}, 'unknown regression repair label')
        C.require(args.score_baseline is None or (len(jobs) == 1 and args.score_baseline.is_file()),
                  'score baseline requires exactly one job and an existing file')
        manifest = AUDIT/'manifest.json'
        if not manifest.exists():
            write_json(manifest, dict(version=VERSION, started_at=utc(), batch=str(BATCH),
                       failed_labels=[j.label for j in jobs],
                       existing_success={j.label: {n:file_signature(j.root/'evaluation'/n) for n in ['score.json','success.json']}
                                         for j in ready if (j.root/'evaluation/success.json').exists()},
                       batch_identity={n:file_signature(BATCH/n) for n in ['meta.json','run-events.jsonl']}))
        print('JOBS', len(jobs), flush=True)
        rows = []
        for job in jobs:
            rows.append(repair_one(job, args.score_baseline))
            write_json(AUDIT/'progress.json', rows)
        print('DONE', dict(Counter(r['status'] for r in rows)), flush=True)
        return int(any(r['status'] == 'failed' for r in rows))


if __name__ == '__main__':
    sys.exit(main())
