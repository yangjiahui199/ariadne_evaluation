#!/usr/bin/env python3
"""Repair outer Ariadne evidence and the existing order scores in place."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from run_scripts.collector.ariadne_execution import VERSION, TRACE_PATH, build_execution, load_execution
from run_scripts.collector.collect import Job, already_collected, indexed, make_validator, validate
from run_scripts.collector.facts import evidence_rows
from run_scripts.collector.repair_archived import add_evidence, delta, ref, rescore
from run_scripts.collector.run_support import execution_manifest
from run_scripts.collector.tool_events import VERSION as TOOL_VERSION, logic_signature
from run_scripts.evaluator import check_score as scoring
from run_scripts.evaluator.evaluate import already_scored, check_score_evidence, read_inputs
from run_scripts.runner.postprocess import file_signature, source_signature, tree_signature
from run_scripts.runner.run import batch_lock, obj, require, utc, write_json


AUDIT_PATH = 'collection/verification/ariadne-order-audit.json'
REPAIR_VERSION = 'ariadne-order-repair.v1'


def node_links(report, root, outer):
    owners, parents = {}, {}
    for node in outer['nodes']:
        for attempt in node['attempts']:
            owners[attempt['session_id']] = node
    for session in obj(root/'evidences/trae/session-index.json')['sessions']:
        path = root/'evidences'/session['path']
        with path.open() as stream:
            metadata = json.loads(next(stream))['payload']
        source = metadata.get('source', {})
        parent = source.get('subagent', {}).get('thread_spawn', {}).get('parent_thread_id') if isinstance(source, dict) else None
        parents[metadata['id']] = parent
    for sid in parents:
        current, seen = sid, set()
        while current not in owners and current in parents and current not in seen:
            seen.add(current)
            current = parents[current]
        if current in owners:
            owners[sid] = owners[current]
    count = 0
    for attempt in report['stage_attempts']:
        linked = {}
        for evidence in attempt['evidence']:
            if evidence['origin'] != 'run':
                continue
            for sid, node in owners.items():
                if sid and sid in evidence['path'] and evidence['path'].endswith('.jsonl'):
                    linked[node['step_id']] = node
        for node in outer['nodes']:
            if any(a['attempt_id'] in attempt['attempt_id'] for a in node['attempts']):
                linked[node['step_id']] = node
        if linked:
            attempt['parameters']['ariadne_node_refs'] = [dict(step_id=node['step_id'], batch_id=node['batch_id'],
                router_ref=node['router_ref'], node_ref=node['node_ref'], route_event_seq=node['route_event_seq'])
                for node in sorted(linked.values(), key=lambda n: n['submitted_at'])]
            count += 1
    return count


def order_audit(config, report, outer):
    attempts = indexed(report['stage_attempts'], 'attempt_id')
    records = indexed(report['deliveries'], 'delivery_id')
    scopes = indexed(config['deliveries'], 'delivery_id')
    rules = indexed(config['order_rules'], 'id')
    rows = []
    for record in report['deliveries']:
        scope = scopes[record['delivery_id']]
        for rid in scope['order_rule_ids']:
            rule = rules[rid]
            verdict, reason = scoring.order_verdict(rule, record, scope, records, scopes, attempts, external=outer)
            outer_verdict, details, reached = scoring.outer_order_verdict(rule, record, scope, attempts, outer)
            rows.append(dict(delivery_id=record['delivery_id'], rule_id=rid, verdict=verdict, reason=reason,
                             outer_verdict=outer_verdict, outer_submission_reached=reached, outer_actions=details))
    # Preserve the broader policy facts without introducing new score items.
    policy = []
    prerequisites = {'dev_flow/requirement_plan': ['dev_flow/prepare'],
                     'dev_flow/implement': ['dev_flow/prepare', 'dev_flow/requirement_plan'],
                     'dev_flow/ci_test': ['dev_flow/prepare', 'dev_flow/requirement_plan', 'dev_flow/implement']}
    for node in outer['nodes']:
        if node['node_ref'] not in prerequisites:
            continue
        prior = []
        for stage in prerequisites[node['node_ref']]:
            eligible = [before for before in outer['nodes'] if before['node_ref'] == stage and
                        before['result_available_at'] and node['selected_at'] and
                        scoring.instant(before['result_available_at']) <= scoring.instant(node['selected_at'])]
            previous = max(eligible, key=lambda n: n['result_available_at']) if eligible else None
            prior.append(dict(node_ref=stage, step_id=previous['step_id'] if previous else None,
                              reported_business_status=previous['reported_business_status'] if previous else None,
                              result_available_at=previous['result_available_at'] if previous else None,
                              business_verdict='unverified', evidence=previous['evidence'] if previous else []))
        policy.append(dict(step_id=node['step_id'], node_ref=node['node_ref'], selected_at=node['selected_at'],
                           predecessors=prior, evidence=node['evidence'],
                           note='外部主线的原始前序报告单独保存；这些边未在历史 scoring.json 分配分值，不计入本次得分。'))
    return dict(version=REPAIR_VERSION, run_id=report['run']['run_id'], rule_checks=rows,
                unscored_policy_observations=policy, invalidations=outer['invalidations'],
                note='逐次检查已声明的外部门禁并保留内部动作门禁；没有新增权重或重复累计平台任务。')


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
    prior_score = obj(original/'evaluation/score.json')
    job = Job(root, report['run']['case_id'], report['run']['mode'], report['run']['repeat'])
    manifest = execution_manifest(job)
    evidence_signature = tree_signature(root/'evidences')
    case_signature = tree_signature(root/'case_snapshot/evaluation')
    case = obj(root/'case_snapshot/case.json')
    contract = obj(root/'case_snapshot'/case['evaluation']['collection'])
    config = obj(root/'case_snapshot/evaluation/scoring.json')
    counts = Counter()
    outer = build_execution(manifest, root) if job.mode == 'ariadne_traex' else None
    if outer is not None:
        write_json(root/TRACE_PATH, outer)
        counts.update(routes_recorded=len(outer['routes']), nodes_recorded=len(outer['nodes']),
                      invalidations_recorded=len(outer['invalidations']), business_attempts_linked=node_links(report, root, outer))
        for delivery in report['deliveries']:
            add_evidence(delivery, [ref(TRACE_PATH, '$', '本次外部 router→batch→node 全序列、原始前置观察、失效与续查尝试。', 'collector'),
                                   *outer['evidence']])
            if outer['business_actions_complete'] and delivery['window_opened_at'] and delivery['cutoff_at']:
                if delivery['activity_coverage'] != 'complete':
                    delivery['activity_coverage'] = 'complete'
                    counts['business_action_coverage_corrected'] += 1
                for evidence in delivery['evidence']:
                    if any(t in evidence['note'] for t in ('只归档精选', '未保存整个原始1850', '整体活动覆盖保守', '后台等待完成事件缺失', '整体 activity 仍 partial')):
                        evidence['note'] = ('原覆盖判断已更正：完整根日志与全部会话均可查；已知后台命令仅等待或读取指标，'
                                            '不能隐含业务任务提交。等待终态证据缺口继续单独记录。')
        stale, retained = [], []
        for limitation in report['limitations']:
            if '原始完整ariadne事件日志未随' in limitation:
                stale.append(limitation)
            elif any(t in limitation for t in ('activity_coverage', 'activity和Completion', '整体 activity', '整体activity')) and outer['business_actions_complete']:
                stale.append(limitation)
                retained.append('旧活动覆盖判断已更正为业务动作可查全；原始等待或输出边界缺口仍保留：'+limitation)
            else:
                retained.append(limitation)
        report['limitations'] = retained
        if before['completion_interceptions']['coverage'] == 'partial' and any('原始完整ariadne事件日志未随' in s for s in stale):
            events = [json.loads(line) for line in (root/outer['evidence'][0]['path']).read_text().splitlines()]
            gates = [e for e in events if e['type'] == 'completion_gate.evaluated']
            require(outer['root_coverage'] == 'complete' and gates and
                    events[-1]['type'] == 'execution_state.finished', 'Completion coverage still not proven')
            report['completion_interceptions'].update(coverage='complete',
                reason='实际根日志 seq 连续完整，归档索引覆盖到结束，Completion 已启用并记录全部评估；旧称根日志缺失的判断已纠正。')
            add_evidence(report['completion_interceptions'], outer['evidence'])
            counts['completion_coverage_corrected'] += 1
        report['limitations'].append('外部节点的 Runtime 终态、节点自报业务结论和实际业务验收分别保存；'
            '同一 task_id 的续查仍只计一次平台任务，外部路由/节点尝试完整记录在 ariadne-execution.json。'
            '历史配置未分配分值的主线边仅记录诊断，不追补分值。')
        audit_data = order_audit(config, report, outer)
        write_json(root/AUDIT_PATH, audit_data)
        for delivery in report['deliveries']:
            add_evidence(delivery, [ref(AUDIT_PATH, '$.rule_checks,$.unscored_policy_observations',
                                        '逐次外部提交的前置业务证据核验及未计分主线观察。', 'collector')])
        result, changes = rescore(config, report, prior_score, external=outer)
        for delivery in result['deliveries']:
            for rule in delivery['order_rules']:
                add_evidence(rule, [ref(AUDIT_PATH, '$.rule_checks', '已声明门禁的外部和内部动作核验记录。', 'collector')])
        write_json(audit/'order-audit.json', audit_data)
        write_json(audit/'external-execution.json', outer)
    else:
        # Other modes retain every collected fact and score; only their logic
        # signatures are re-certified against the changed shared validator.
        result, changes = deepcopy(prior_score), []
    validate(report, make_validator(obj(root/'case_snapshot'/contract['output_schema'])), manifest['run'],
             indexed(json.loads((root/'evidences/messages.json').read_text()), 'message_order'),
             obj(root/'case_snapshot'/contract['criteria']), root, event_index=obj(root/'collection/tool-events.json'))
    scoring.verify_score(config, report, result, external=outer)
    make_validator(obj(root/'case_snapshot'/config['output_schema'])).validate(result)
    check_score_evidence(result, job)
    require(tree_signature(root/'evidences') == evidence_signature and tree_signature(root/'case_snapshot/evaluation') == case_signature,
            'raw evidence or historical rules changed during repair')
    write_json(audit/'collected.proposed.json', report)
    write_json(audit/'score.proposed.json', result)
    write_json(audit/'audit.json', dict(version=REPAIR_VERSION, counts=dict(counts), changes=list(delta(before, report)),
              score_changes=list(delta(prior_score, result)), original_evidence_signature=evidence_signature,
              case_evaluation_signature=case_signature, old_scores=prior_score['scores'], new_scores=result['scores']))
    if apply:
        write_json(root/'collection/collected.json', report)
        marker = obj(original/'collection/success.json')
        marker.update(sha256=file_signature(root/'collection/collected.json'), collector_logic_signature=logic_signature(job.mode),
                      tool_events_version=TOOL_VERSION, tool_events_sha256=file_signature(root/'collection/tool-events.json'),
                      verification_signature=tree_signature(root/'collection/verification'), input_signature=source_signature(job, 'collect'),
                      repaired=True, repair_method=REPAIR_VERSION, repair_audit=str(audit/'audit.json'), ended_at=utc())
        write_json(root/'collection/success.json', marker)
        inputs = read_inputs(job, root/'collection/success.json')
        write_json(root/'evaluation/score.json', result)
        marker = obj(original/'evaluation/success.json')
        marker.update(sha256=file_signature(root/'evaluation/score.json'), provenance=inputs.provenance,
                      repaired=True, repair_method=REPAIR_VERSION, repair_audit=str(audit/'audit.json'), ended_at=utc())
        write_json(root/'evaluation/success.json', marker)
        for name in ('collection/collect-input.json', 'evaluation/evaluate-input.json'):
            entry = obj(root/name)
            entry['repair_audit'] = str(audit/'audit.json')
            if name.startswith('collection/'):
                entry['collector_logic_signature'] = logic_signature(job.mode)
                if outer is not None:
                    entry['ariadne_execution_file'] = str(root/TRACE_PATH)
            else:
                entry['provenance'] = inputs.provenance
            write_json(root/name, entry)
        require(already_collected(job, root/'collection') and already_scored(root/'evaluation', inputs), 'published markers failed validation')
    return dict(run=str(label), counts=dict(counts), old_score=prior_score['scores']['total'], new_score=result['scores']['total'],
                old_order=prior_score['scores']['order'], new_order=result['scores']['order'], status='applied' if apply else 'validated')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--audit-dir', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--run')
    args = parser.parse_args()
    require(not args.audit_dir.resolve().is_relative_to(args.batch.resolve()), 'audit directory must be outside batch')
    roots = [args.batch/args.run] if args.run else sorted(args.batch.glob('*/*/repeat-*'))
    rows = []
    with ExitStack() as stack:
        # Preview also writes the verification artifacts needed by the schema
        # and provenance checks. Never race a live runner/collector/evaluator.
        for role in ('run', 'collect', 'score'):
            stack.enter_context(batch_lock(args.batch.resolve(), role))
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(repair, root, args.audit_dir.resolve(), args.apply): root for root in roots}
            for future in as_completed(futures):
                try:
                    row = future.result()
                except Exception as error:
                    row = dict(run='/'.join(futures[future].parts[-3:]), status='failed', error=str(error).split('\n')[0][:1000])
                rows.append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
    rows.sort(key=lambda r: r['run'])
    write_json(args.audit_dir/'summary.json', dict(version=REPAIR_VERSION, applied=args.apply, runs=rows))
    return int(any(row['status'] == 'failed' for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
