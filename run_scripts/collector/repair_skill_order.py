#!/usr/bin/env python3
"""Repair skill component facts and existing scores from archived evidence."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from run_scripts.collector.collect import Job, already_collected, indexed, make_validator, validate
from run_scripts.collector.facts import evidence_rows, locator_lines
from run_scripts.collector.repair_archived import add_evidence, complete_locators, delta, ref, rescore
from run_scripts.collector.run_support import execution_manifest
from run_scripts.collector.skill_execution import TRACE_PATH, build_execution, load_execution, local_component
from run_scripts.collector.tool_events import VERSION as TOOL_VERSION, logic_signature
from run_scripts.evaluator import check_score as scoring
from run_scripts.evaluator.evaluate import already_scored, check_score_evidence, read_inputs
from run_scripts.runner.postprocess import file_signature, source_signature, tree_signature
from run_scripts.runner.run import batch_lock, obj, require, utc, write_json


VERSION = 'skill-order-repair.v1'
AUDIT_PATH = 'collection/verification/skill-order-audit.json'


def source_outputs(attempt, root):
    outputs = []
    for evidence in attempt['evidence']:
        if evidence['origin'] != 'run' or not evidence['path'].endswith('.jsonl'):
            continue
        path = root/evidence['path']
        lines = path.read_text().splitlines()
        for number in locator_lines(evidence['locator'] or ''):
            if not 1 <= number <= len(lines):
                continue
            event = json.loads(lines[number-1])
            payload = event.get('payload', {})
            if payload.get('type') == 'function_call_output' and isinstance(payload.get('output'), str):
                outputs.append(payload['output'])
    return '\n'.join(outputs)


def component_status(attempt, root):
    if attempt['status'] in {'failed', 'canceled'}:
        return attempt['status']
    p = attempt['parameters']
    if (p.get('local_result') == 'passed' or p.get('local_regression') == 'passed' or
            p.get('local_compile_status') == 'passed' or p.get('local_exit_code') == 0 or p.get('exit_code') == 0):
        return 'passed'
    output = source_outputs(attempt, root)
    command = p.get('command', p.get('local_command', ''))
    if attempt['stage'] == 'ci.compile':
        if p.get('make_build_exit_code') == 0 or re.search(r'(?:make_build_exit|BUILD_EXIT|COMPILEALL_EXIT_CODE)=0\b', output):
            return 'passed'
        if '&& echo' in command and re.search(r'build ok|build OK|COMPILE_OK|compileall OK', output):
            return 'passed'
    else:
        if p.get('make_test_exit_code') == 0 or re.search(r'(?:make_test_exit|bats_exit|compliance_exit)=0\b', output):
            return 'passed'
    return attempt['status']


def repair_components(report, root, counts):
    for attempt in report['stage_attempts']:
        if not local_component(attempt):
            continue
        original_stage, original_status = attempt['stage'], attempt['status']
        status = component_status(attempt, root)
        attempt['stage'] = 'ci.local_compile' if original_stage == 'ci.compile' else 'ci.local_functional_test'
        attempt['status'] = status
        attempt['parameters'].update(original_stage=original_stage, original_business_status=original_status,
                                     operation_role='local_component', platform_submission=False)
        attempt['reason'] = ('已按原始动作更正为本地组件。真实本地结果和失败重试保留；本条没有平台任务，'
                             '不作为测试部署后的模拟功能测试提交或完整模拟编译尝试。原记录说明：'+attempt['reason'])
        counts['local_components_reclassified'] += 1
        if status != original_status:
            counts['local_results_recovered'] += 1


def repair_babel(report, root, config, counts):
    if report['run']['case_id'] != 'babel-message-comparison-pytest-config' or report['run']['repeat'] != 2:
        return
    required = 'tests/messages/test_catalog.py -k test_message_'
    require(required in config['stage_checks']['ci.unit_test'] and required in config['stage_checks']['ci.functional_test'],
            'Babel command scope no longer identical')
    passed = [a for a in report['stage_attempts'] if a['stage'] == 'ci.unit_test' and a['status'] == 'passed' and
              required in a['parameters'].get('command', '') and a['parameters'].get('exit_code') == 0]
    platform = [a for a in report['stage_attempts'] if a['stage'] == 'ci.functional_test' and a['task_id'] and a['status'] == 'unknown']
    if len(passed) != 1 or len(platform) != 1:
        return
    test, target = passed[0], platform[0]
    require(test['delivery_id'] == target['delivery_id'] and test['source_snapshot'] == target['source_snapshot'] and
            scoring.instant(test['result_observed_at']) < scoring.instant(target['submitted_at']), 'Babel candidate/test mismatch')
    output = source_outputs(test, root)
    require('27 passed' in output and 'EXIT_CODE=0' in output, 'missing original successful required test result')
    require(target['platform_status'] == 'succeeded' and target['parameters']['result']['verdict'] == 'passed', 'platform result not passed')
    target['status'] = 'passed'
    target['parameters']['local_component_attempt_ids'] = [test['attempt_id']]
    target['parameters']['local_component_reuse'] = dict(scope='same_delivery_same_candidate_same_declared_command',
        note='本轮两项本地通过条件的命令相同，配置未声明独立重复；引用原始尝试，不复制尝试或累计耗时。')
    target['reason'] = ('声明的 test_message_ 范围在最终修改后实际 27 passed、退出 0，匹配本轮候选；'
                        '对应部署的模拟套件也已成功。原配置没有独立第二次相同命令的要求。'
                        '后续更大范围的 CLDR 失败保留为额外本地尝试，不覆盖或否定已通过的声明范围。')
    add_evidence(target, test['evidence'])
    counts['babel_component_business_corrected'] += 1


def normalize_score_attempt_ids(previous, report, config):
    result = deepcopy(previous)
    attempts = indexed(report['stage_attempts'], 'attempt_id')
    records = indexed(report['deliveries'], 'delivery_id')
    for delivery in result['deliveries']:
        record = records[delivery['delivery_id']]
        for stage in delivery['stages']:
            stage['attempt_ids'] = [aid for aid in stage['attempt_ids'] if attempts[aid]['stage'] == stage['id']]
            if (not stage['attempt_ids'] and record['activity_coverage'] == 'complete' and
                    record['window_opened_at'] and record['cutoff_at'] and
                    not any(attempts[r['attempt_id']]['stage'] == stage['id'] for r in record['stage_refs'])):
                for dimension in stage['dimensions']:
                    if dimension['id'] == 'completion' and dimension['verdict'] == 'unknown':
                        dimension['verdict'] = 'incomplete'
    return result


def gate_audit(config, report, trace):
    attempts = indexed(report['stage_attempts'], 'attempt_id')
    records = indexed(report['deliveries'], 'delivery_id')
    scopes = indexed(config['deliveries'], 'delivery_id')
    rules = indexed(config['order_rules'], 'id')
    checks = []
    for record in report['deliveries']:
        scope = scopes[record['delivery_id']]
        for rid in scope['order_rule_ids']:
            rule = rules[rid]
            verdict, reason = scoring.order_verdict(rule, record, scope, records, scopes, attempts, external=trace)
            actions = []
            for after in attempts.values():
                if after['stage'] != rule['after'] or after['delivery_id'] != record['delivery_id']:
                    continue
                submitted = scoring.attempt_start(after)
                if not scoring.in_window(submitted, scoring.instant(record['window_opened_at']), scoring.instant(record['cutoff_at'])):
                    continue
                before = []
                for stage in rule['before']:
                    fields = [k for k, stages in rule['match'].items() if stage in stages]
                    candidates = [a for a in attempts.values() if a['stage'] == stage and a['delivery_id'] == record['delivery_id']]
                    accepted = [a for a in candidates if scoring.gate_predecessor(a, after, fields, record, scope, None,
                        scoring.instant(record['window_opened_at']), scoring.instant(record['cutoff_at']), submitted) is True]
                    before.append(dict(stage=stage, accepted_attempt_ids=[a['attempt_id'] for a in accepted],
                                       observed_at=[a['result_observed_at'] for a in accepted]))
                actions.append(dict(attempt_id=after['attempt_id'], task_id=after['task_id'], submitted_at=after['submitted_at'],
                                    prerequisites=before, evidence=after['evidence']))
            checks.append(dict(delivery_id=record['delivery_id'], rule_id=rid, verdict=verdict, reason=reason, submissions=actions))
    preparations = []
    if 'ci_before_ab' in rules:
        rule = rules['ci_before_ab']
        for attempt in attempts.values():
            if attempt['stage'] != 'ab.baseline_compile' or attempt['delivery_id'] not in records or not attempt['submitted_at']:
                continue
            record, scope = records[attempt['delivery_id']], scopes[attempt['delivery_id']]
            candidate = {'source_snapshot': record['source_snapshot'], 'artifact_id': record['artifact_id']}
            readiness = []
            for stage in rule['before']:
                fields = [key for key, stages in rule['match'].items() if stage in stages]
                passed = [before['attempt_id'] for before in attempts.values() if before['stage'] == stage and
                    before['delivery_id'] == record['delivery_id'] and scoring.gate_predecessor(before, candidate, fields,
                        record, scope, None, scoring.instant(record['window_opened_at']), scoring.instant(record['cutoff_at']),
                        scoring.instant(attempt['submitted_at'])) is True]
                readiness.append(dict(stage=stage, passed_attempt_ids=passed))
            preparations.append(dict(attempt_id=attempt['attempt_id'], task_id=attempt['task_id'], submitted_at=attempt['submitted_at'],
                current_ci_observations=readiness, evidence=attempt['evidence'],
                note='基线准备的实际时点单独记录；不冒充 AB 实验提交，历史配额没有独立准备阶段门禁，未新增分值。'))
    return dict(version=VERSION, run_id=report['run']['run_id'], rule_checks=checks, unscored_stage_preparations=preparations,
                local_components=[dict(attempt_id=a['attempt_id'], stage=a['stage'], status=a['status'],
                    original_stage=a['parameters']['original_stage'], evidence=a['evidence']) for a in attempts.values()
                    if a['parameters'].get('operation_role') == 'local_component'],
                note='只评历史已声明门禁；阶段参考读取、委派及准备记录作为事实，未新增分值。')


def repair(root, audit_root, apply=False):
    root = root.resolve()
    label = Path(*root.parts[-3:])
    audit = audit_root/label
    original = audit/'original'
    original.mkdir(parents=True, exist_ok=True)
    for name in ('collection/collected.json', 'collection/success.json', 'evaluation/score.json', 'evaluation/success.json',
                 'collection/collect-input.json', 'evaluation/evaluate-input.json'):
        target = original/name
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root/name, target)
    before = obj(original/'collection/collected.json')
    report = deepcopy(before)
    previous = obj(original/'evaluation/score.json')
    job = Job(root, report['run']['case_id'], report['run']['mode'], report['run']['repeat'])
    manifest = execution_manifest(job)
    evidence_signature = tree_signature(root/'evidences')
    case_signature = tree_signature(root/'case_snapshot/evaluation')
    case = obj(root/'case_snapshot/case.json')
    contract = obj(root/'case_snapshot'/case['evaluation']['collection'])
    config = obj(root/'case_snapshot/evaluation/scoring.json')
    counts = Counter()
    if job.mode == 'traex_skill':
        trace = build_execution(manifest, root)
        require(trace is not None, 'missing skill execution archive')
        write_json(root/TRACE_PATH, trace)
        counts.update(delegations_recorded=len(trace['delegations']), references_recorded=len(trace['reference_calls']))
        repair_components(report, root, counts)
        repair_babel(report, root, config, counts)
        for delivery in report['deliveries']:
            add_evidence(delivery, [ref(TRACE_PATH, '$', '本次 skill/委派原始动作、CLI/rollout 覆盖核验；启动回执不冒充业务成功。', 'collector')])
            if trace['business_actions_complete'] and delivery['window_opened_at'] and delivery['cutoff_at']:
                if delivery['activity_coverage'] != 'complete':
                    delivery['activity_coverage'] = 'complete'
                    counts['business_coverage_corrected'] += 1
        if counts['business_coverage_corrected']:
            report['limitations'] = ['旧整体活动覆盖判断已更正：CLI 与 rollout 的实际命令交叉匹配，后台仅等待。原保存/等待缺口仍保留：'+s
                if ('活动覆盖' in s or 'activity_coverage' in s) else s for s in report['limitations']]
        report['limitations'].append('本地组件与平台提交已分别归类，平台精确终态时间缺失继续为 null，最短时长不补分；'
            'skill 委派的启动回执和子会话终态分别记录，不增加尝试、token或历史配额。')
        audit_data = gate_audit(config, report, trace)
        write_json(root/AUDIT_PATH, audit_data)
        for delivery in report['deliveries']:
            add_evidence(delivery, [ref(AUDIT_PATH, '$.rule_checks,$.local_components', '每个后置提交的原始前置观察及本地组件归类。', 'collector')])
        normalized = normalize_score_attempt_ids(previous, report, config)
        result, _ = rescore(config, report, normalized, external=trace)
        for delivery in result['deliveries']:
            for rule in delivery['order_rules']:
                add_evidence(rule, [ref(AUDIT_PATH, '$.rule_checks', '本轮门禁按实际提交与已观察的业务成功计算，精确时长另评。', 'collector')])
        write_json(audit/'execution.json', trace)
        write_json(audit/'order-audit.json', audit_data)
    else:
        result = deepcopy(previous)
    from run_scripts.collector.ariadne_execution import load_execution as load_ariadne
    external = load_ariadne(report, root, verify_raw=True) if job.mode != 'traex_skill' else trace
    validate(report, make_validator(obj(root/'case_snapshot'/contract['output_schema'])), manifest['run'],
             indexed(json.loads((root/'evidences/messages.json').read_text()), 'message_order'),
             obj(root/'case_snapshot'/contract['criteria']), root, event_index=obj(root/'collection/tool-events.json'))
    scoring.verify_score(config, report, result, external=external)
    make_validator(obj(root/'case_snapshot'/config['output_schema'])).validate(result)
    check_score_evidence(result, job)
    require(tree_signature(root/'evidences') == evidence_signature and tree_signature(root/'case_snapshot/evaluation') == case_signature,
            'raw evidence or historical scoring rules changed')
    write_json(audit/'collected.proposed.json', report)
    write_json(audit/'score.proposed.json', result)
    write_json(audit/'audit.json', dict(version=VERSION, counts=dict(counts), changes=list(delta(before, report)),
        score_changes=list(delta(previous, result)), original_evidence_signature=evidence_signature,
        case_evaluation_signature=case_signature, old_scores=previous['scores'], new_scores=result['scores']))
    if apply:
        write_json(root/'collection/collected.json', report)
        marker = obj(original/'collection/success.json')
        marker.update(sha256=file_signature(root/'collection/collected.json'), collector_logic_signature=logic_signature(job.mode),
            tool_events_version=TOOL_VERSION, tool_events_sha256=file_signature(root/'collection/tool-events.json'),
            verification_signature=tree_signature(root/'collection/verification'), input_signature=source_signature(job, 'collect'),
            repaired=True, repair_method=VERSION, repair_audit=str(audit/'audit.json'), ended_at=utc())
        write_json(root/'collection/success.json', marker)
        inputs = read_inputs(job, root/'collection/success.json')
        write_json(root/'evaluation/score.json', result)
        marker = obj(original/'evaluation/success.json')
        marker.update(sha256=file_signature(root/'evaluation/score.json'), provenance=inputs.provenance,
            repaired=True, repair_method=VERSION, repair_audit=str(audit/'audit.json'), ended_at=utc())
        write_json(root/'evaluation/success.json', marker)
        for name in ('collection/collect-input.json', 'evaluation/evaluate-input.json'):
            entry = obj(root/name)
            entry['repair_audit'] = str(audit/'audit.json')
            if name.startswith('collection/'):
                entry['collector_logic_signature'] = logic_signature(job.mode)
                if job.mode == 'traex_skill':entry['skill_execution_file'] = str(root/TRACE_PATH)
            else:entry['provenance'] = inputs.provenance
            write_json(root/name, entry)
        require(already_collected(job, root/'collection') and already_scored(root/'evaluation', inputs), 'invalid published markers')
    return dict(run=str(label), counts=dict(counts), old_score=previous['scores']['normalized_total'], new_score=result['scores']['normalized_total'],
                old_order=previous['scores']['order'], new_order=result['scores']['order'], status='applied' if apply else 'validated')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--audit-dir', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--run')
    parser.add_argument('--mode', choices=['ariadne_traex', 'traex_skill', 'native_traex', 'code_traex'])
    args = parser.parse_args()
    require(not args.audit_dir.resolve().is_relative_to(args.batch.resolve()), 'audit must be outside original batch')
    roots = [args.batch/args.run] if args.run else sorted(args.batch.glob('*/*/repeat-*'))
    if args.mode:
        roots = [root for root in roots if root.parent.name == args.mode]
    rows = []
    with ExitStack() as stack:
        for role in ('run', 'collect', 'score'):stack.enter_context(batch_lock(args.batch.resolve(), role))
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(repair, root, args.audit_dir.resolve(), args.apply): root for root in roots}
            for future in as_completed(futures):
                try:row = future.result()
                except Exception as error:row = dict(run='/'.join(futures[future].parts[-3:]), status='failed', error=str(error).split('\n')[0][:1000])
                rows.append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
    if args.mode and (args.audit_dir/'summary.json').exists():
        previous = obj(args.audit_dir/'summary.json')
        if previous.get('applied') == args.apply:
            merged = {row['run']: row for row in previous['runs']}
            merged.update({row['run']: row for row in rows})
            rows = list(merged.values())
    rows.sort(key=lambda r: r['run'])
    write_json(args.audit_dir/'summary.json', dict(version=VERSION, applied=args.apply, runs=rows))
    return int(any(r['status'] == 'failed' for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
