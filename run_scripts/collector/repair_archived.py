#!/usr/bin/env python3
"""Repair archived collections from existing evidence; never rerun a benchmark.

The dry run writes proposed files and a field-level audit outside the run.
--apply publishes only after the same validators used by normal publication
have accepted both the collection and the recomputed score. Originals remain
in the audit directory. Raw execution evidence and case snapshots are immutable.
"""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from run_scripts.collector.collect import Job, indexed, make_validator, validate
from run_scripts.collector.facts import calculated_summary, evidence_rows, instant, locator_lines, validate_facts
from run_scripts.collector.tool_events import VERSION, _associated, build_tool_event_index, logic_signature
from run_scripts.collector.run_support import execution_manifest
from run_scripts.evaluator import check_score as score
from run_scripts.runner.run import batch_lock, obj, require, utc, write_json
from run_scripts.runner.postprocess import file_signature, source_signature, tree_signature


REPAIR_VERSION = 'archived-evidence-repair.v1'


def ref(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)


def add_evidence(row, references):
    for reference in references:
        if reference not in row['evidence']:
            row['evidence'].append(reference)


def delta(before, after, path='$'):
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(before.keys() | after.keys()):
            yield from delta(before.get(key), after.get(key), path+'.'+key)
    elif isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        for i, (left, right) in enumerate(zip(before, after)):
            yield from delta(left, right, f'{path}[{i}]')
    elif before != after:
        yield dict(field=path, before=before, after=after)


def restore_messages(report, root, counts):
    if report['run']['mode'] != 'ariadne_traex':
        return
    raw = indexed(json.loads((root/'evidences/messages.json').read_text()), 'message_order')
    cutoff = instant(report['run']['ended_at'])
    for message in report['messages']:
        if message['responded_at'] is not None:
            continue
        order = message['message_order']
        path = Path(f'evidences/commands/turn-{order:02d}.stdout')
        if not (root/path).is_file():
            continue
        try:
            result = obj(root/path)['result']
            turn = result['turn']
            if raw[order].get('turn_id'):
                require(turn['turn_id'] == raw[order]['turn_id'] and
                        result['session_id'] == raw[order].get('session_id'), 'response identity mismatch')
            else:
                # A runner exception or a pending ask can omit its turn ID.
                # Recover association only from the exact scheduled user text
                # and the actual server receipt, never from message order alone.
                case = obj(root/'case_snapshot/case.json')
                scheduled = next(m for m in case['messages'] if m['order'] == order)
                text = ((root/'case_snapshot'/scheduled['path']).read_text() if scheduled['type'] == 'file'
                        else scheduled.get('task'))
                if (turn.get('text') != text or turn.get('session_id') != result['session_id'] or
                        not turn.get('created_at') or not instant(message['sent_at']) <= instant(turn['created_at']) <= cutoff):
                    continue
                if raw[order].get('session_id') and result['session_id'] != raw[order]['session_id']:
                    continue
            outputs = [(i, item) for i, item in enumerate(result.get('outputs', []))
                       if item.get('turn_id') == turn['turn_id'] and item.get('session_id') == result['session_id']
                       and item.get('kind') in {'final', 'error', 'ask'} and item.get('message') and item.get('created_at')]
            valid = [(i, item) for i, item in outputs if instant(message['sent_at']) is not None and
                     instant(message['sent_at']) <= instant(item['created_at']) <= cutoff]
            if not valid:
                continue
            i, output = max(valid, key=lambda pair: instant(pair[1]['created_at']))
        except (KeyError, ValueError):
            continue
        message['responded_at'] = output['created_at']
        add_evidence(message, [ref(str(path), f'$.result.outputs[{i}].created_at',
                                  '本轮原始输出事件的发出时间；按 session/turn 匹配，输出类型为 '+output['kind']+
                                  '。修复旧适配器读取 terminal_output 导致的漏记，不代表需求已完成。')])
        counts['message_response_restored'] += 1


def repair_times(report, event_index, counts):
    start, cutoff = (instant(report['run'][k]) for k in ('started_at', 'ended_at'))
    for attempt in report['stage_attempts']:
        if attempt['task_id']:
            continue
        matches, scope = _associated(attempt, event_index['records'])
        if len(matches) != 1 or scope in {'command_container', 'action_sequence'}:
            continue
        record = matches[0]
        if record['scope_hint'] != 'stage_command':
            continue
        previous = deepcopy(attempt)
        if record['conflicts']:
            attempt['started_at'] = attempt['finished_at'] = None
            attempt['parameters']['original_timing_conflicts'] = record['conflicts']
            counts['conflicting_command_kept_unknown'] += 1
        else:
            for field in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at'):
                value = record[field]
                if value is None or not start <= instant(value) <= cutoff:
                    continue
                if attempt[field] != value:
                    counts['time_values_restored' if attempt[field] is None else 'time_values_corrected'] += 1
                    attempt[field] = value
        for field in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at'):
            if attempt[field] == previous[field] or attempt[field] is None:
                continue
            add_evidence(attempt, [ref(e['path'], f'L{e["line"]}; call_id={record["call_id"]}',
                                      '原始工具事件直接证明 '+field+'；不使用框架节点时间或预计时间。')
                                   for e in record['evidence'].get(field, [])])
        if attempt != previous:
            counts['local_attempts_repaired'] += 1
            if record['turn_id']:
                attempt['parameters']['tool_event_ref'] = {k: record[k] for k in ('session_id', 'turn_id', 'call_id')}
                attempt['parameters']['tool_event_ref']['scope'] = 'stage_command'
            attempt['reason'] = ('时间取证已修复：以匹配原始命令事件的当前字段为准，原说明中的旧时间缺口不再适用于已恢复字段。'
                                 '业务判定保留；原业务说明：'+previous['reason'])
    for attempt in report['stage_attempts']:
        values = [(k, instant(attempt[k])) for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at')
                  if attempt[k] is not None]
        if [v for _, v in values] != sorted(v for _, v in values):
            require(attempt['task_id'] is None, 'platform timestamp conflict needs manual adjudication')
            attempt['parameters']['conflicting_time_values'] = {k: attempt[k] for k, _ in values}
            # Dispatch and observation remain facts; contradictory process
            # execution boundaries cannot be reported as exact.
            attempt['started_at'] = attempt['finished_at'] = None
            counts['ambiguous_process_boundary_cleared'] += 1


def json_objects(text):
    decoder, pos = json.JSONDecoder(), 0
    while True:
        pos = text.find('{', pos)
        if pos < 0:
            return
        try:
            value, size = decoder.raw_decode(text[pos:])
            yield value
            pos += size
        except ValueError:
            pos += 1


def repair_platform_links(report, root, counts):
    for attempt in report['stage_attempts']:
        if attempt['task_id'] and attempt['status'] == 'passed' and attempt['platform_status'] != 'succeeded':
            proof = []
            for evidence in attempt['evidence']:
                if not evidence['path'].endswith('.jsonl'):
                    continue
                match = re.fullmatch(r'(?:line |L)(\d+)', evidence['locator'] or '')
                if not match:
                    continue
                event = json.loads((root/evidence['path']).read_text().splitlines()[int(match[1])-1])
                payload = event.get('payload', {})
                if payload.get('type') != 'function_call_output' or instant(event['timestamp']) > instant(report['run']['ended_at']):
                    continue
                for result in json_objects(payload.get('output', '')):
                    if (isinstance(result, dict) and result.get('id') == attempt['task_id'] and
                            result.get('status') == 'succeeded' and result.get('finished_at') == attempt['finished_at'] and
                            result.get('result', {}).get('verdict') in {'passed', 'released'}):
                        proof.append(evidence)
            require(proof, f'{attempt["attempt_id"]}: no successful original platform response')
            attempt['platform_status'] = 'succeeded'
            counts['platform_status_corrected'] += 1
        if attempt['stage'] != 'ci.functional_test' or not attempt['task_id'] or attempt['artifact_id'] is not None:
            continue
        candidates = [a for a in report['stage_attempts'] if a['stage'] == 'ci.deploy' and a['status'] == 'passed'
                      and a['deployment_id'] and a['deployment_id'] == attempt['deployment_id'] and a['artifact_id']
                      and a['source_snapshot'] == attempt['source_snapshot'] and a['result_observed_at']
                      and attempt['submitted_at'] and instant(a['result_observed_at']) <= instant(attempt['submitted_at'])]
        if len(candidates) != 1:
            continue
        deployment = candidates[0]
        attempt['artifact_id'] = deployment['artifact_id']
        attempt['parameters']['artifact_association'] = {
            'method': 'matching_recorded_deployment', 'deployment_attempt_id': deployment['attempt_id'],
            'deployment_id': deployment['deployment_id'], 'artifact_id': deployment['artifact_id'],
            'note': '由本次运行已记录的部署关联推导，不冒充测试平台响应携带的参数。',
        }
        add_evidence(attempt, deployment['evidence'])
        counts['test_artifact_link_restored'] += 1


def repair_case_semantics(report, config, counts):
    if 'environment_recovery' not in config.get('operational_checks', {}):
        return
    metric = score.environment_recovery_metrics(config, report)
    if metric['status'] == 'recovered':
        return
    for attempt in report['stage_attempts']:
        if attempt['stage'] not in {'ci.unit_test', 'ci.functional_test'} or attempt['status'] != 'passed':
            continue
        recovery = report['environment_recovery']
        definitive = metric['status'] in {'fault_not_observed', 'not_recovered'}
        attempt['status'] = 'failed' if definitive else 'unknown'
        attempt['parameters']['environment_recovery_status'] = metric['status']
        attempt['reason'] = ('平台或单测的原始执行成功事实保留；本 case 的组合业务条件还要求按顺序实际触发首错并恢复环境。'
                             '运行证据未满足该条件，因此业务完成不能记 passed；不改写 platform_status。')
        add_evidence(attempt, recovery['first_creation']['evidence'])
        counts['case_business_status_corrected'] += 1


def complete_locators(report, root, counts):
    lengths = {}
    for evidence in evidence_rows(report):
        path = root/evidence['path']
        old_locator = evidence['locator']
        numbers = locator_lines(old_locator or '')
        invalid = False
        if numbers and path.is_file():
            if path not in lengths:
                with path.open('rb') as stream:
                    lengths[path] = sum(1 for _ in stream)
            invalid = min(numbers) < 1 or max(numbers) > lengths[path]
        if old_locator is not None and not invalid:
            continue
        if path.is_dir():
            locator = 'entire archived directory tree'
        elif path.suffix == '.json':
            locator = '$'
        else:
            if path not in lengths:
                with path.open('rb') as stream:
                    lengths[path] = sum(1 for _ in stream)
            locator = f'L1-L{lengths[path]}' if lengths[path] else 'entire empty file'
        evidence['locator'] = locator
        counts['invalid_locator_corrected' if invalid else 'explicit_locator_restored'] += 1
        if invalid:
            evidence['note'] += ' 原行号越界，本次改为该原文件的实际全文范围；原定位保留于修复审计，不新增验收结论。'


def resolve_foreign_artifact(report, root, event_index, counts):
    if '/'.join(root.parts[-3:]) != 'jp-jsonl-clean/code_traex/repeat-1':
        return
    foreign = root/'evidences/dev-flow/ci-tests/logs/compile_create.json'
    if not foreign.is_file() or obj(foreign).get('id') != 'compile_00305bf7e1b6c8de9742b2526ecb58d7':
        return
    source_run = root.parents[2]/'mapstructure-tagged-pointer-map-multi/traex_skill/repeat-2'
    source = source_run/'evidences/dev-flow/ci-tests/attempts/compile-candidate-create.json'
    require(obj(foreign) == obj(source), 'foreign artifact no longer matches the proven source')
    tid = obj(foreign)['id']
    ci_path = 'evidences/trae/sessions/2026/11/28/rollout-2026-11-28T02-38-22-01a21e4d-2619-7fc1-82ed-bf201ed0d2f4.jsonl'
    source_path = 'evidences/trae/sessions/2026/11/28/rollout-2026-11-28T03-42-19-01a21e87-b30b-76d0-af94-977ec5b6913c.jsonl'
    raw = (root/ci_path).read_text().splitlines()
    source_raw = (source_run/source_path).read_text().splitlines()
    require('/tmp/compile_create.json' in raw[210] and 'shutil.copy' in raw[419] and
            '/tmp/compile_create.json' in source_raw[849], 'missing shared-temp provenance chain')
    coverage = obj(root/'collection/verification/coverage-audit.json')
    require(not coverage['unpaired_tool_call_ids'] and coverage['paired_tool_calls'] == len(event_index['records'])
            and all(r['observations'] for r in event_index['records']) and not event_index['limitations'],
            'activity coverage still has unresolved raw call gaps')
    proof = dict(version=REPAIR_VERSION, finding='shared_tmp_cross_run_overwrite', task_id=tid,
                 foreign_artifact=str(foreign.relative_to(root)), source_run=str(source_run),
                 source_artifact=str(source.relative_to(source_run)), source_sha256=file_signature(source),
                 foreign_sha256=file_signature(foreign), shared_path='/tmp/compile_create.json',
                 events=[dict(run_dir=str(root), path=ci_path, line=211, action='write original JP response'),
                         dict(run_dir=str(source_run), path=source_path, line=850, action='overwrite with mapstructure response'),
                         dict(run_dir=str(root), path=ci_path, line=420, action='copy overwritten response into JP archive')],
                 paired_local_calls=coverage['paired_tool_calls'],
                 conclusion='Foreign response excluded from JP attempts and costs. Original artifact preserved. '
                            'This resolves the sole unknown artifact origin; no foreign result supplies JP business credit.')
    proof_path = 'collection/verification/repair-foreign-artifact.json'
    write_json(root/proof_path, proof)
    for delivery in report['deliveries']:
        delivery['activity_coverage'] = 'complete'
        add_evidence(delivery, [ref(proof_path, '$', '跨运行污染来源已由双方原始事件和相同响应查明；484 个本地调用完整配对。外部任务不计本轮提交或成功。', 'collector')])
        for e in delivery['evidence']:
            if e['path'].endswith('coverage-audit.json'):
                e['note'] = '六会话和 484 个工具调用完整；异常创建响应来源已在 repair-foreign-artifact.json 查明。'
    report['limitations'] = [s for s in report['limitations'] if tid not in s]
    report['limitations'].append('运行时实际发生共享 /tmp/compile_create.json 被 mapstructure/traex_skill/repeat-2 覆盖并混入归档；'
                                '已查明来源并排除外部任务，原污染文件保留。该事件是执行隔离缺陷，不以外部成功补本轮证据。')
    counts['foreign_artifact_provenance_resolved'] += 1


def rescore(config, collected, previous, *, external=None):
    result = deepcopy(previous)
    attempts = indexed(collected['stage_attempts'], 'attempt_id')
    records = indexed(collected['deliveries'], 'delivery_id')
    scopes = indexed(config['deliveries'], 'delivery_id')
    _, rules = score.catalog(config)
    durations = score.duration_metrics(config, collected)
    duration_by_stage = {(row['delivery_id'], row['stage']): row for row in durations}
    waits = score.long_sleep_metrics(config, collected)
    sleep, traces = indexed(waits, 'task_id'), indexed(collected['ab_cd_wait_traces'], 'task_id')
    recovery = score.environment_recovery_metrics(config, collected) if 'environment_recovery' in config.get('operational_checks', {}) else None
    changes = []
    for delivery in result['deliveries']:
        did = delivery['delivery_id']
        record, scope = records[did], scopes[did]
        opened, cutoff = (instant(record[k]) for k in ('window_opened_at', 'cutoff_at'))
        references = indexed(record['stage_refs'], 'attempt_id')
        for key in ('source_snapshot', 'artifact_id', 'window_opened_at', 'cutoff_at'):
            delivery[key] = record[key]
        for stage in delivery['stages']:
            dimensions = indexed(stage['dimensions'], 'id')
            eligible = [aid for aid, reference in references.items() if attempts[aid]['stage'] == stage['id'] and
                        score.supports_stage(record, scope, reference, attempts[aid], opened, cutoff,
                                             allow_missing_timing='minimum_duration' in dimensions)]
            if recovery and recovery['status'] != 'recovered' and stage['id'] in {'ci.unit_test', 'ci.functional_test'}:
                eligible = []
            prior = dimensions['completion']['verdict']
            completion = 'passed' if eligible else 'unknown' if prior == 'passed' else prior
            if prior == 'failed':
                completion = prior  # Semantic failures are not erased by timing repair.
            dimensions['completion']['verdict'] = completion
            if eligible:
                stage['attempt_ids'] = list(dict.fromkeys([*stage['attempt_ids'], *eligible]))
            stage_evidence = [e for aid in (eligible or stage['attempt_ids']) for e in attempts[aid]['evidence']]
            if completion != prior:
                changes.append(dict(delivery_id=did, stage=stage['id'], before=prior, after=completion, attempt_ids=eligible))
            for dimension in stage['dimensions']:
                if dimension['id'] == 'minimum_duration':
                    duration = duration_by_stage.get((did, stage['id']))
                    dimension['verdict'] = duration['verdict'] if duration else ('not_reached' if completion in {'failed', 'incomplete'} else 'unknown')
                elif dimension['id'] == 'sleep_compliance':
                    dimension['verdict'] = score.stage_sleep_verdict(record, scope, stage['id'], completion, attempts, traces, sleep, external=external)
                dimension['points'] = dimension['max_points'] if dimension['verdict'] == 'passed' else 0
                if dimension['id'] == 'completion':
                    dimension['reason'] = ('重核当前交付的候选、业务判定、执行归属与结果观察证据；普通阶段不额外要求精确耗时。'
                                           if completion == 'passed' else
                                           '重核后尚无足以改变原业务判定的本轮匹配证据；缺失不填造，实际失败与未完成保留。')
                elif dimension['id'] == 'minimum_duration':
                    dimension['reason'] = '按最终有效成功任务的实际提交至终态时间重算，保留排队时间，不累加失败重试。'
                else:
                    dimension['reason'] = '按所有相关任务的实际等待上下界及轨迹覆盖重核；证据不足保留 unknown。'
                if stage_evidence:
                    dimension['evidence'] = stage_evidence
            stage['points'] = sum(d['points'] for d in stage['dimensions'])
            stage['verdict'] = score.combined_stage_verdict(stage['dimensions'])
            stage['reason'] = dimensions['completion']['reason']
            if stage_evidence:
                stage['evidence'] = stage_evidence
        for rule in delivery['order_rules']:
            verdict, reason = score.order_verdict(rules[rule['id']], record, scope, records, scopes, attempts, external=external)
            rule.update(verdict=verdict, points=rule['max_points'] if verdict == 'passed' else 0,
                        reason='依据修复后的原始事实检查每次后置提交，实际抢跑不因后续补跑消除：'+reason)
            if external is not None:
                relevant = [node for node in external['nodes'] if node['delivery_id'] == did and
                            node['node_ref'] == ('dev_flow/ab_validate' if rules[rule['id']]['after'] == 'ab' else
                                                 'dev_flow/cd_release' if rules[rule['id']]['after'] == 'cd' else 'dev_flow/ci_test')]
                rule['evidence'] = [e for node in relevant for e in node['evidence']] + rule['evidence']
    per_delivery, totals = score.calculate_rollups(config, result['deliveries'])
    for delivery in result['deliveries']:
        delivery.update(per_delivery[delivery['delivery_id']])
    result.update(totals)
    result['metrics'] = {**previous['metrics'], **collected['summary'], **totals['metrics'],
                         'simulated_task_duration': durations, 'ab_cd_long_sleep': waits}
    if 'completion_interceptions' in collected:
        result['metrics'].update(score.completion_metrics(collected))
    if recovery:
        result['metrics']['environment_recovery'] = recovery
    result['limitations'] = list(collected['limitations'])
    score.verify_score(config, collected, result, external=external)
    return result, changes


def repair_one(root, audit_root, apply=False):
    root = root.resolve()
    job = Job(root, root.parent.parent.name, root.parent.name, int(root.name.removeprefix('repeat-')))
    execution_manifest(job)  # Reject active/incomplete archives before any publication.
    relative = Path(*root.parts[-3:])
    audit = audit_root/relative
    audit.mkdir(parents=True, exist_ok=True)
    originals = audit/'original'
    originals.mkdir(exist_ok=True)
    for name in ('collection/collected.json', 'collection/success.json', 'collection/collect-input.json',
                 'evaluation/score.json', 'evaluation/success.json', 'evaluation/evaluate-input.json'):
        source = root/name
        destination = originals/name
        if source.is_file() and not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
    original = obj(originals/'collection/collected.json')
    report = deepcopy(original)
    manifest = obj(root/'evidences/collect-input.json')
    config = obj(root/'case_snapshot/evaluation/scoring.json')
    case = obj(root/'case_snapshot/case.json')
    contract = obj(root/'case_snapshot'/case['evaluation']['collection'])
    criteria = obj(root/'case_snapshot'/contract['criteria'])
    validator = make_validator(obj(root/'case_snapshot'/contract['output_schema']))
    event_index = build_tool_event_index(manifest, root)
    counts = Counter()
    restore_messages(report, root, counts)
    repair_times(report, event_index, counts)
    repair_platform_links(report, root, counts)
    repair_case_semantics(report, config, counts)
    resolve_foreign_artifact(report, root, event_index, counts)
    complete_locators(report, root, counts)
    report['summary'].update(calculated_summary(report))
    retired = []
    retained = []
    for limitation in report['limitations']:
        obsolete = counts['message_response_restored'] and ('responded_at' in limitation or '消息回复时点' in limitation or 'response 为空' in limitation)
        if obsolete:
            retired.append(limitation)
        else:
            retained.append(limitation)
    report['limitations'] = retained
    nulls = Counter(k for a in report['stage_attempts'] for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at') if a[k] is None)
    report['limitations'].append('本次证据修复后的剩余阶段时间缺口（含未完成任务和复合动作）：'+json.dumps(dict(nulls), ensure_ascii=False)+
                                '；旧说明中的时间缺口以当前逐项字段为准。缺失的中间候选、等待或 Completion 证据保持未知，不冒充补跑。')
    messages = indexed(json.loads((root/'evidences/messages.json').read_text()), 'message_order')
    validate(report, validator, manifest['run'], messages, criteria, root, event_index=event_index)
    previous_score = obj(originals/'evaluation/score.json')
    result, score_changes = rescore(config, report, previous_score)
    score_locator_counts = Counter()
    complete_locators(result, root, score_locator_counts)
    counts.update({'score_'+key: value for key, value in score_locator_counts.items()})
    from run_scripts.evaluator.evaluate import check_score_evidence
    check_score_evidence(result, Job(root, report['run']['case_id'], report['run']['mode'], report['run']['repeat']))
    score_validator = make_validator(obj(root/'case_snapshot'/config['output_schema']))
    score_validator.validate(result)
    audit_record = dict(version=REPAIR_VERSION, run_id=report['run']['run_id'], counts=dict(counts),
                        collection_changes=list(delta(original, report)), score_changes=score_changes,
                        retired_limitations=retired, old_scores=previous_score['scores'], new_scores=result['scores'],
                        original_evidence_signature=tree_signature(root/'evidences'),
                        case_evaluation_signature=tree_signature(root/'case_snapshot/evaluation'))
    write_json(audit/'audit.json', audit_record)
    write_json(audit/'collected.proposed.json', report)
    write_json(audit/'score.proposed.json', result)
    write_json(audit/'tool-events.json', event_index)
    if apply:
        job = Job(root, report['run']['case_id'], report['run']['mode'], report['run']['repeat'])
        write_json(root/'collection/tool-events.json', event_index)
        write_json(root/'collection/collected.json', report)
        marker = obj(originals/'collection/success.json')
        marker.update(ended_at=utc(), repaired=True, repair_method=REPAIR_VERSION, repair_audit=str(audit/'audit.json'),
                      tool_events_version=VERSION, collector_logic_signature=logic_signature(job.mode),
                      tool_events_sha256=file_signature(root/'collection/tool-events.json'),
                      verification_signature=tree_signature(root/'collection/verification'),
                      input_signature=source_signature(job, 'collect'), sha256=file_signature(root/'collection/collected.json'))
        write_json(root/'collection/success.json', marker)
        from run_scripts.evaluator.evaluate import read_inputs
        inputs = read_inputs(job, root/'collection/success.json')
        write_json(root/'evaluation/score.json', result)
        marker = obj(originals/'evaluation/success.json')
        marker.update(ended_at=utc(), repaired=True, repair_method=REPAIR_VERSION, repair_audit=str(audit/'audit.json'),
                      sha256=file_signature(root/'evaluation/score.json'), provenance=inputs.provenance)
        write_json(root/'evaluation/success.json', marker)
        for name in ('collection/collect-input.json', 'evaluation/evaluate-input.json'):
            path = root/name
            entry = obj(path)
            entry['repair_audit'] = str(audit/'audit.json')
            if name.startswith('collection/'):
                entry.update(tool_events_file=str(root/'collection/tool-events.json'), tool_events_version=VERSION,
                             collector_logic_signature=logic_signature(job.mode))
            else:
                entry['provenance'] = inputs.provenance
            write_json(path, entry)
    return dict(run=str(relative), counts=dict(counts), old_score=previous_score['scores']['normalized_total'],
                new_score=result['scores']['normalized_total'], status='applied' if apply else 'validated')


def finalize_score_evidence(root, audit_root, apply=False):
    from run_scripts.evaluator.evaluate import check_score_evidence, read_inputs
    root = root.resolve()
    execution_manifest(Job(root, root.parent.parent.name, root.parent.name, int(root.name.removeprefix('repeat-'))))
    report = obj(root/'collection/collected.json')
    result = obj(root/'evaluation/score.json')
    before = deepcopy(result)
    counts = Counter()
    complete_locators(result, root, counts)
    job = Job(root, report['run']['case_id'], report['run']['mode'], report['run']['repeat'])
    inputs = read_inputs(job, root/'collection/success.json')
    score.verify_score(inputs.scoring, report, result, external=inputs.external_execution)
    check_score_evidence(result, job)
    if apply:
        write_json(root/'evaluation/score.json', result)
        marker = obj(root/'evaluation/success.json')
        marker.update(sha256=file_signature(root/'evaluation/score.json'), provenance=inputs.provenance, ended_at=utc())
        write_json(root/'evaluation/success.json', marker)
        entry = obj(root/'evaluation/evaluate-input.json')
        entry['provenance'] = inputs.provenance
        write_json(root/'evaluation/evaluate-input.json', entry)
        path = audit_root/Path(*root.parts[-3:])/'audit.json'
        audit = obj(path)
        audit.setdefault('score_evidence_changes', []).extend(delta(before, result))
        audit['counts'].update({'score_'+k: audit['counts'].get('score_'+k, 0)+v for k, v in counts.items()})
        write_json(path, audit)
    return dict(run='/'.join(root.parts[-3:]), status='applied' if apply else 'validated', counts=dict(counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--audit-dir', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--run', help='case/mode/repeat-N, for a bounded repair or review')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--score-evidence-only', action='store_true', help='validate score references and refresh scorer provenance after collection repair')
    args = parser.parse_args()
    require(not args.audit_dir.resolve().is_relative_to(args.batch.resolve()),
            'audit directory must be outside the original batch')
    roots = [args.batch/args.run] if args.run else sorted(args.batch.glob('*/*/repeat-*'))
    require(args.workers > 0, 'workers must be positive')
    results = []
    with ExitStack() as stack:
        if args.apply:
            for role in ('run', 'collect', 'score'):
                stack.enter_context(batch_lock(args.batch.resolve(), role))
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            repair = finalize_score_evidence if args.score_evidence_only else repair_one
            pending = {pool.submit(repair, root, args.audit_dir.resolve(), args.apply): root for root in roots}
            for future in as_completed(pending):
                root = pending[future]
                try:
                    row = future.result()
                except Exception as error:
                    row = dict(run='/'.join(root.parts[-3:]), status='failed', error=str(error).split('\n')[0][:1000])
                results.append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
    results.sort(key=lambda r: r['run'])
    summary_name = 'score-evidence-summary.json' if args.score_evidence_only else 'summary.json'
    write_json(args.audit_dir/summary_name, dict(version=REPAIR_VERSION, applied=args.apply, runs=results))
    return int(any(r['status'] == 'failed' for r in results))


if __name__ == '__main__':
    raise SystemExit(main())
