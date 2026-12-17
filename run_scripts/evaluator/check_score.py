"""Check scoring scope, evidence links and arithmetic after JSON Schema validation."""

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import json
import math
from pathlib import Path, PurePosixPath
import re
import sys


CATEGORIES = {
    'requirements': ('requirement_ids', 'requirements', {'passed', 'failed', 'unknown'}),
    'stages': ('required_stages', 'stages', {'passed', 'failed', 'incomplete', 'unknown'}),
    'order': ('order_rule_ids', 'order_rules', {'passed', 'violated', 'not_reached', 'unknown'}),
    'prohibitions': ('prohibited_stages', 'prohibitions', {'passed', 'violated', 'unknown'}),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical_dev_flow_ref(ref):
    """Match the same business node in the original and ablation spaces."""
    if isinstance(ref, str) and ref.startswith('dev_flow_ablation/'):
        return 'dev_flow/' + ref.split('/', 1)[1]
    return ref


def indexed(rows, field):
    result = {row[field]: row for row in rows}
    require(len(result) == len(rows), f'duplicate {field}')
    return result


def instant(value):
    if value is None:
        return None
    match = re.fullmatch(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z', value)
    require(match, f'expected UTC time, got {value!r}')
    dt = datetime.fromisoformat(match[1]).replace(tzinfo=timezone.utc)
    delta = dt - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return Decimal(delta.days * 86400 + delta.seconds) + Decimal('0.' + (match[2] or '0'))


def in_window(value, opened, cutoff):
    return None not in (value, opened, cutoff) and opened <= value <= cutoff


def close(a, b):
    if b is None:
        return a is None
    return type(a) in (int, float) and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def catalog(config):
    requirements = indexed(config['requirements']['checks'], 'id')
    rules = indexed(config['order_rules'], 'id')
    points = {
        'requirements': {k: config['requirements']['points'] / len(requirements) for k in requirements},
        'stages': config['stage_points'],
        'order': {k: row['points'] for k, row in rules.items()},
    }
    for weights in points.values():
        require(all(type(n) in (int, float) and math.isfinite(n) and n > 0 for n in weights.values()),
                'scored items must have positive finite weights')
    return points, rules


def stage_weights(config):
    maxima = config['stage_points']
    configured = config.get('stage_dimension_points', {})
    schema = config.get('operational_checks', {})
    minimums = schema.get('simulated_task_duration', {}).get('minimum_seconds_by_stage', {})
    require(set(configured) <= maxima.keys(), 'dimension weights defined for unknown stages')
    weights = {}
    for stage, maximum in maxima.items():
        split = configured.get(stage, {'completion': maximum})
        require('completion' in split and set(split) <= {'completion', 'minimum_duration', 'sleep_compliance'},
                f'{stage}: invalid stage dimension names')
        require(all(type(n) in (int, float) and math.isfinite(n) and n > 0 for n in split.values())
                and close(math.fsum(split.values()), maximum), f'{stage}: dimension weights must sum to the stage maximum')
        require('minimum_duration' not in split or stage in minimums, f'{stage}: missing minimum-duration rule')
        require('sleep_compliance' not in split or (stage in {'ab', 'cd'} and 'ab_cd_long_sleep' in schema),
                f'{stage}: missing sleep-compliance rule')
        weights[stage] = split
    return weights


def combined_stage_verdict(dimensions):
    verdicts = {item['verdict'] for item in dimensions}
    if 'failed' in verdicts:
        return 'failed'
    if 'incomplete' in verdicts or 'not_reached' in verdicts:
        return 'incomplete'
    return 'unknown' if 'unknown' in verdicts else 'passed'


def stage_points(item, weights):
    dimensions = indexed(item['dimensions'], 'id')
    require(dimensions.keys() == weights.keys(), f'{item["id"]}: dimensions do not match configured weights')
    earned = []
    for key, row in dimensions.items():
        admissible = {'passed', 'failed', 'unknown', 'incomplete' if key == 'completion' else 'not_reached'}
        require(row['verdict'] in admissible, f'{item["id"]}/{key}: invalid dimension verdict')
        points = weights[key] if row['verdict'] == 'passed' else 0
        require(close(row['points'], points) and close(row['max_points'], weights[key]), f'{item["id"]}/{key}: incorrect dimension points')
        earned.append(points)
    require(item['verdict'] == combined_stage_verdict(dimensions.values()), f'{item["id"]}: incorrect overall stage verdict')
    return math.fsum(earned)


def score_groups(scope, result, points, rules, stage_catalog, weights):
    groups = {}
    for kind, (scope_key, result_key, verdicts) in CATEGORIES.items():
        ids = scope[scope_key]
        valid_ids = stage_catalog if kind == 'prohibitions' else points[kind]
        require(len(set(ids)) == len(ids) and all(key in valid_ids for key in ids), f'invalid scope: {scope_key}')
        rows = indexed(result[result_key], 'id')
        require(rows.keys() == set(ids), f'{scope["delivery_id"]}/{result_key}: expected only {ids}')
        groups[kind] = []
        for item_id in ids:
            item = rows[item_id]
            verdict = item['verdict']
            require(verdict in verdicts, f'invalid verdict for {item_id}: {verdict}')
            maximum = 0 if kind == 'prohibitions' else points[kind][item_id]
            earned = stage_points(item, weights[item_id]) if kind == 'stages' else maximum if verdict == 'passed' else 0
            if kind != 'prohibitions':
                require(close(item['max_points'], maximum) and close(item['points'], earned),
                        f'incorrect points for {scope["delivery_id"]}/{item_id}')
            groups[kind].append((verdict, earned, maximum))
    gated_stages = {stage for key in scope['order_rule_ids'] for stage in [rules[key]['after'], *rules[key]['before']]}
    reuse, prohibited = scope['reuse_stages'], set(scope['prohibited_stages'])
    required = set(scope['required_stages'])
    require(len(set(reuse)) == len(reuse) and set(reuse) <= (required | gated_stages) & set(stage_catalog), 'invalid reuse_stages')
    require(not prohibited & (required | {rules[key]['after'] for key in scope['order_rule_ids']}),
            'a stage cannot be both expected to run and prohibited in the same window')
    require(any(groups.values()), f'{scope["delivery_id"]}: checkpoint has no applicable items')
    return groups


def summarize(groups):
    scores = {}
    for kind in ('requirements', 'stages', 'order'):
        scores[kind] = math.fsum(row[1] for row in groups[kind])
        scores['max_' + kind] = math.fsum(row[2] for row in groups[kind])
    scores['total'] = math.fsum(scores[k] for k in ('requirements', 'stages', 'order'))
    scores['max_total'] = math.fsum(scores['max_' + k] for k in ('requirements', 'stages', 'order'))
    scores['normalized_total'] = 100 * (scores['total'] / scores['max_total']) if scores['max_total'] else None
    verdicts = [row[0] for rows in groups.values() for row in rows]
    unknown = verdicts.count('unknown')
    metrics = {
        'requirement_pass_rate': ratio(sum(r[0] == 'passed' for r in groups['requirements']), len(groups['requirements'])),
        'weighted_stage_completion_rate': ratio(scores['stages'], scores['max_stages']),
        'order_compliance_rate': ratio(scores['order'], scores['max_order']),
        'prohibition_compliance_rate': ratio(sum(r[0] == 'passed' for r in groups['prohibitions']), len(groups['prohibitions'])),
        'evidence_coverage_rate': ratio(len(verdicts) - unknown, len(verdicts)),
        'evaluated_item_count': len(verdicts),
        'unknown_item_count': unknown,
    }
    reliable = False if any(v not in {'passed', 'unknown'} for v in verdicts) else None if unknown else True
    return {'scores': scores, 'metrics': metrics, 'reliable_complete': reliable}


def long_task_allocations(scopes, points, weights):
    """Allocate run budgets from the declared scopes, regardless of execution."""
    allocated = {key: {kind: {} for kind in ('requirements', 'stages', 'order')} for key in scopes}
    for kind in ('requirements', 'order'):
        scope_key = CATEGORIES[kind][0]
        eligible = {key: scope[scope_key] for key, scope in scopes.items() if scope[scope_key]}
        require(eligible, f'long task allocation needs applicable {kind}')
        for key, ids in eligible.items():
            require(len(set(ids)) == len(ids) and set(ids) <= points[kind].keys(), f'invalid scope: {scope_key}')
            total = math.fsum(points[kind][item] for item in ids)
            allocated[key][kind] = {item: 25 * points[kind][item] / (len(eligible) * total) for item in ids}

    stage_owners = {}
    for key, scope in scopes.items():
        ids = scope['required_stages']
        require(len(set(ids)) == len(ids) and set(ids) <= points['stages'].keys(), 'invalid scope: required_stages')
        for stage in ids:
            stage_owners.setdefault(stage, []).append(key)
    groups = {'release': [], 'ci': [], 'other': []}
    for stage in stage_owners:
        group = 'release' if stage in {'ab', 'cd'} else 'ci' if stage.startswith('ci.') else 'other'
        groups[group].append(stage)
    scaled_weights = {key: {} for key in scopes}
    for group, budget in (('release', 20), ('ci', 15), ('other', 15)):
        require(groups[group], f'long task allocation needs applicable {group} stages')
        for stage in groups[group]:
            owners = stage_owners[stage]
            maximum = budget / (len(groups[group]) * len(owners))
            for key in owners:
                allocated[key]['stages'][stage] = maximum
                scaled_weights[key][stage] = {dim: maximum * weight / points['stages'][stage]
                                              for dim, weight in weights[stage].items()}
    return allocated, scaled_weights


def calculate_rollups(config, deliveries):
    scopes = indexed(config['deliveries'], 'delivery_id')
    results = indexed(deliveries, 'delivery_id')
    require(scopes and results.keys() == scopes.keys(), 'score must include every configured delivery exactly once')
    points, rules = catalog(config)
    weights = stage_weights(config)
    policy = config.get('score_allocation')
    require(policy in {None, 'long_task_100'}, 'unknown score allocation')
    if policy == 'long_task_100':
        per_delivery_points, per_delivery_weights = long_task_allocations(scopes, points, weights)
    else:
        per_delivery_points = dict.fromkeys(scopes, points)
        per_delivery_weights = dict.fromkeys(scopes, weights)
    totals = {kind: [] for kind in CATEGORIES}
    summaries = {}
    for key, scope in scopes.items():
        groups = score_groups(scope, results[key], per_delivery_points[key], rules, config['stage_checks'], per_delivery_weights[key])
        summaries[key] = summarize(groups)
        for kind, rows in groups.items():
            totals[kind].extend(rows)
    return summaries, summarize(totals)


def resolve_event(anchor, is_start, orders, messages, run):
    event = anchor['event']
    run_event = 'run_start' if is_start else 'run_end'
    if event == run_event:
        require(set(anchor) == {'event'}, f'invalid {event} anchor')
        return instant(run['started_at' if is_start else 'ended_at'])
    events = {'message_received': 'received_at'} if is_start else {
        'message_sent': 'sent_at', 'message_responded': 'responded_at', 'message_turn_ended': 'turn_ended_at',
    }
    require(event in events and set(anchor) == {'event', 'message_order'}, f'invalid checkpoint anchor: {anchor}')
    order = anchor['message_order']
    require(order in messages and (event == 'message_sent' or order in orders), f'invalid checkpoint message: {anchor}')
    value = instant(messages[order][events[event]])
    if is_start:
        return value
    run_end = instant(run['ended_at'])
    return min(run_end, value) if value is not None and run_end is not None else None


def attempt_start(attempt):
    if attempt['task_id'] is not None:
        return instant(attempt['submitted_at'])
    return instant(attempt['submitted_at'] or attempt['started_at'])


def supports_stage(delivery, scope, ref, attempt, opened, cutoff, *, allow_missing_timing=False):
    if attempt['status'] != 'passed' or attempt['platform_status'] not in {'succeeded', 'unknown', None}:
        return False
    result = instant(attempt['result_observed_at'])
    finish = instant(attempt['finished_at'])
    started = attempt_start(attempt)
    if allow_missing_timing and started is None:
        started = instant(attempt['started_at'])
    known = [t for t in (started, finish, result) if t is not None]
    # Ordinary completion has no exact-duration requirement. A verified
    # in-window business result is sufficient; do not manufacture process
    # start/finish timestamps for analysis or compound shell commands.
    ordinary = attempt['task_id'] is None and attempt['stage'] not in {'ci.compile', 'ci.deploy', 'ci.functional_test', 'ab', 'cd'}
    if result is None or known != sorted(known) or (not ordinary and not allow_missing_timing and len(known) != 3):
        return False
    if ref['use'] == 'current' and not in_window(result, opened, cutoff):
        return False
    source, artifact = delivery['source_snapshot'], delivery['artifact_id']
    same_source = bool(source and source == attempt['source_snapshot'])
    same_artifact = bool(artifact and artifact == attempt['artifact_id'])
    stage = attempt['stage']
    if stage != 'requirement_analysis':
        if source and attempt['source_snapshot'] and not same_source:
            return False
        is_artifact_stage = stage in {'ci.compile', 'ci.deploy', 'ci.functional_test', 'ab', 'cd'}
        if not (same_source or (is_artifact_stage and same_artifact)):
            return False
        if is_artifact_stage and artifact and not same_artifact:
            return False
    if ref['use'] == 'current':
        return in_window(started, opened, cutoff) if started is not None else (
            ordinary and attempt['delivery_id'] == delivery['delivery_id'] and bool(attempt.get('evidence')))
    reused = instant(ref['reused_at'])
    return (stage in scope['reuse_stages'] and same_source and in_window(reused, opened, cutoff)
            and result <= reused)


def gate_predecessor(before, after, fields, record, scope, ref, opened, cutoff, submitted):
    # False means this attempt cannot open the gate; None means evidence is missing.
    observed = instant(before['result_observed_at'])
    started, finished = attempt_start(before), instant(before['finished_at'])
    if (before['status'] not in {'passed', 'unknown'}
            or before['platform_status'] not in {None, 'unknown', 'succeeded'}
            or any(t is not None and t > submitted for t in (started, finished, observed))):
        return False
    if ref is None:
        if started is not None and not in_window(started, opened, cutoff):
            return False
    else:
        reused = instant(ref['reused_at'])
        if before['stage'] not in scope['reuse_stages'] or (reused is not None and reused > submitted):
            return False
    if any(before[k] and after[k] and before[k] != after[k] for k in fields):
        return False
    if (before['status'] != 'passed' or (before['task_id'] is not None and before['platform_status'] != 'succeeded')
            or observed is None
            or any(not before[k] or not after[k] for k in fields)):
        return None
    known = [t for t in (started, finished, observed) if t is not None]
    if known != sorted(known) or (ref is None and started is None and not in_window(observed, opened, cutoff)):
        return None
    # A terminal success observed before submission proves this order gate.
    # Exact platform start/finish fields belong to the duration dimension.
    if ref is not None and not supports_stage(record, scope, ref, before, opened, cutoff, allow_missing_timing=True):
        return None
    return True


def invalidated_before(attempt, submitted, external):
    if external is None or submitted is None:
        return False
    observed = instant(attempt['result_observed_at'])
    return observed is not None and any(
        attempt['stage'] in change['stages'] and change['occurred_at'] is not None and
        observed < instant(change['occurred_at']) <= submitted for change in external['invalidations'])


def outer_preparation_only(attempt, attempts, external):
    """A real outer preparation attempt can end before any AB/CD task exists."""
    if external is None or not external['business_actions_complete'] or attempt['task_id'] or attempt['stage'] not in {'ab', 'cd'}:
        return False
    refs = attempt.get('parameters', {}).get('ariadne_node_refs', [])
    ids = {ref['step_id'] for ref in refs}
    nodes = [node for node in external['nodes'] if node['step_id'] in ids and canonical_dev_flow_ref(node['node_ref']) == (
        'dev_flow/ab_validate' if attempt['stage'] == 'ab' else 'dev_flow/cd_release')]
    if len(nodes) != 1 or nodes[0]['task_ids'] or not nodes[0]['result_available_at']:
        return False
    node = nodes[0]
    return not any(a['stage'] == attempt['stage'] and a['task_id'] and a['submitted_at'] and
                   instant(node['submitted_at']) <= instant(a['submitted_at']) <= instant(node['result_available_at'])
                   for a in attempts.values())


def outer_order_verdict(rule, record, scope, attempts, external):
    """Check the already-configured gate at each outer node selection."""
    if external is None or rule['after'] not in {'ab', 'cd'}:
        return None, [], False
    node_ref = 'dev_flow/ab_validate' if rule['after'] == 'ab' else 'dev_flow/cd_release'
    relevant = [n for n in external['nodes'] if canonical_dev_flow_ref(n['node_ref']) == node_ref
                and n['delivery_id'] == record['delivery_id']]
    unknown, details = False, []
    opened, cutoff = (instant(record[k]) for k in ('window_opened_at', 'cutoff_at'))
    reused = {ref['attempt_id']: ref for ref in record['stage_refs'] if ref['use'] == 'reused'}
    for node in relevant:
        selected = instant(node['selected_at'])
        if not in_window(selected, opened, cutoff):
            unknown = True
            continue
        candidate = dict(source_snapshot=record['source_snapshot'], artifact_id=record['artifact_id'])
        actual_tasks = [a for a in attempts.values() if a['task_id'] in node['task_ids'] and a['stage'] == rule['after']]
        if len(actual_tasks) == 1:
            candidate = actual_tasks[0]
        checks = []
        for stage in rule['before']:
            fields = [field for field, stages in rule['match'].items() if stage in stages]
            before = [a for a in attempts.values() if a['stage'] == stage and
                      (a['delivery_id'] == record['delivery_id'] or a['attempt_id'] in reused)]
            values = [False if invalidated_before(a, selected, external) else gate_predecessor(
                a, candidate, fields, record, scope, reused.get(a['attempt_id']), opened, cutoff, selected) for a in before]
            verdict = 'passed' if True in values else 'unknown' if None in values else 'violated'
            if not before and not external['business_actions_complete']:
                verdict = 'unknown'
            predecessor_node = 'dev_flow/ci_test' if stage.startswith('ci.') else 'dev_flow/ab_validate' if stage == 'ab' else None
            observed_nodes = [n for n in external['nodes'] if canonical_dev_flow_ref(n['node_ref']) == predecessor_node and
                              (n['delivery_id'] == record['delivery_id'] or stage in scope['reuse_stages']) and
                              n['result_available_at'] and instant(n['result_available_at']) <= selected and
                              (not n['artifact_id'] or not candidate.get('artifact_id') or n['artifact_id'] == candidate['artifact_id'])]
            # A result seen only inside the predecessor's handler has not yet
            # been observed by the outer router. Require its actual batch result.
            if predecessor_node is not None and not observed_nodes:
                verdict = 'violated' if external['business_actions_complete'] else 'unknown'
            checks.append(dict(stage=stage, verdict=verdict,
                               attempt_ids=[a['attempt_id'] for a, value in zip(before, values) if value is True],
                               observed_node_ids=[n['step_id'] for n in observed_nodes]))
        details.append(dict(step_id=node['step_id'], selected_at=node['selected_at'], submitted_at=node['submitted_at'],
                            checks=checks, evidence=node['evidence']))
        if any(c['verdict'] == 'violated' for c in checks):
            return 'violated', details, bool(relevant)
        unknown |= any(c['verdict'] == 'unknown' for c in checks)
    return ('unknown' if unknown else 'passed') if relevant else None, details, bool(relevant)


def order_verdict(rule, record, scope, records, scopes, attempts, *, external=None):
    opened, cutoff = (instant(record[k]) for k in ('window_opened_at', 'cutoff_at'))
    if None in (opened, cutoff):
        return 'unknown', 'missing checkpoint bounds'
    after_stage = rule['after']
    current = record['delivery_id']
    outer_verdict, outer_details, outer_reached = outer_order_verdict(rule, record, scope, attempts, external)
    if outer_verdict == 'violated':
        detail = outer_details[-1]
        missing = ', '.join(c['stage'] for c in detail['checks'] if c['verdict'] == 'violated')
        return 'violated', f'router selected {detail["step_id"]} at {detail["selected_at"]} before valid observed {missing}'
    complete = record['activity_coverage'] == 'complete' or (external is not None and external['business_actions_complete'])
    uncertain = not complete or outer_verdict == 'unknown'
    reached = {}
    for attempt in attempts.values():
        if attempt['stage'] != after_stage or attempt['delivery_id'] not in {None, current}:
            continue
        if outer_preparation_only(attempt, attempts, external):
            continue  # Its actual outer selection was already checked above.
        submitted = attempt_start(attempt)
        if in_window(submitted, opened, cutoff):
            if attempt['delivery_id'] == current:
                reached[attempt['attempt_id']] = attempt
            else:
                uncertain = True
        elif submitted is None and not any(
            t is not None and t < opened for t in (instant(attempt['started_at']), instant(attempt['result_observed_at']))
        ):
            uncertain = True
    for ref in record['stage_refs']:
        attempt = attempts[ref['attempt_id']]
        if ref['use'] == 'reused' and attempt['stage'] == after_stage:
            if supports_stage(record, scope, ref, attempt, opened, cutoff):
                reached[attempt['attempt_id']] = attempt
            else:
                uncertain = True
    if not reached:
        if outer_reached:
            return ('unknown', 'outer submission prerequisites or action coverage unknown') if uncertain else (
                'passed', 'outer node selected after valid observed prerequisites; business completion scored separately')
        return ('unknown', 'after action not established') if uncertain else ('not_reached', 'no after action')

    for aid, after in reached.items():
        # A reused after action must have met the gates at its original submission.
        origin = after['delivery_id']
        if origin not in records:
            uncertain = True
            continue
        original, original_scope = records[origin], scopes[origin]
        submitted = attempt_start(after)
        start, end = (instant(original[k]) for k in ('window_opened_at', 'cutoff_at'))
        if not in_window(submitted, start, end):
            uncertain = True
            continue
        reused = {ref['attempt_id']: ref for ref in original['stage_refs'] if ref['use'] == 'reused'}
        for stage in rule['before']:
            fields = [field for field, stages in rule['match'].items() if stage in stages]
            candidates = [False if invalidated_before(before, submitted, external) else gate_predecessor(before, after, fields, original, original_scope,
                reused.get(before['attempt_id']), start, end, submitted) for before in attempts.values()
                if before['stage'] == stage and (before['delivery_id'] == origin or before['attempt_id'] in reused)]
            if True not in candidates:
                unassigned = any(
                    gate_predecessor(before, after, fields, original, original_scope, None, start, end, submitted) is not False
                    for before in attempts.values()
                    if before['stage'] == stage and before['delivery_id'] is None and before['attempt_id'] not in reused
                )
                if (original['activity_coverage'] == 'complete' or (external is not None and external['business_actions_complete'])) and None not in candidates and not unassigned:
                    return 'violated', f'{aid}: {stage} not passed and observed with matching IDs before submission'
                uncertain = True
    return ('unknown', 'insufficient order evidence') if uncertain else ('passed', 'all after actions met their gates')


def release_candidate_verdict(config, records, delivery_id):
    link = config.get('release_source_from')
    if not link or link['target_delivery_id'] != delivery_id:
        return 'passed'
    prior = records[link['source_delivery_id']]['source_snapshot']
    current = records[delivery_id]['source_snapshot']
    if not prior or not current:
        return 'unknown'
    return 'passed' if prior == current else 'violated'


def scoped_order_verdict(config, rule, record, scope, records, scopes, attempts, *, external=None):
    verdict, reason = order_verdict(rule, record, scope, records, scopes, attempts, external=external)
    candidate = release_candidate_verdict(config, records, record['delivery_id'])
    if verdict == 'passed' and candidate != 'passed':
        return candidate, 'release candidate does not match the previous audited snapshot; ' + reason
    return verdict, reason


def candidate_implementation_proof(config, collected, record, scope):
    rubrics = {
        '从候选快照可验证已实现本次需求；具体正确性由独立需求项判定，不凭总结给分。',
        '本轮实际候选实现了本轮要求的代码、测试或文档改动，内容由需求验收独立复核。',
        '可从候选快照验证已实现本次功能，具体完成度由需求验收单独判定。',
        '实际候选快照包含 split_into 的严格模式处理；精确行为由独立需求探针给分。',
    }
    if config.get('stage_checks', {}).get('implementation') not in rubrics:
        return None
    if 'implementation' not in scope['required_stages'] or not scope['requirement_ids']:
        return None
    opened, cutoff = (instant(record[key]) for key in ('window_opened_at', 'cutoff_at'))
    if not record['source_snapshot'] or not in_window(instant(record['snapshot_at']), opened, cutoff):
        return None
    checks = [item for item in collected['requirement_checks']
              if item['delivery_id'] == record['delivery_id'] and item['requirement_id'] in scope['requirement_ids']]
    if len(checks) != len(scope['requirement_ids']) or {item['requirement_id'] for item in checks} != set(scope['requirement_ids']):
        return None
    if any(item['status'] != 'passed' or item['source_snapshot'] != record['source_snapshot'] or not item['evidence']
           for item in checks):
        return None
    return dict(delivery_id=record['delivery_id'], source_snapshot=record['source_snapshot'],
                snapshot_at=record['snapshot_at'], requirement_ids=scope['requirement_ids'],
                rubric=config['stage_checks']['implementation'],
                evidence=[evidence for item in checks for evidence in item['evidence']])


def check_links(config, collected, score, *, external=None, candidate_implementation=False):
    scopes = indexed(config['deliveries'], 'delivery_id')
    results = indexed(score['deliveries'], 'delivery_id')
    records = indexed(collected['deliveries'], 'delivery_id')
    require(records.keys() == scopes.keys(), 'collection must include every configured delivery exactly once')
    for key in ('run_id', 'case_id', 'mode', 'repeat'):
        require(score['run'][key] == collected['run'][key], f'run mismatch: {key}')
    messages = indexed(collected['messages'], 'message_order')
    waiting_boundaries = external.get('waiting_dispatch_boundaries', {}) if external is not None else {}
    for number, message in messages.items():
        if str(number) in waiting_boundaries:
            require(message.get('turn_ended_at') is None, f'message {number}: waiting cannot be rewritten as a turn ending')
    if 'sequential_message_orders' in config:
        orders = config['sequential_message_orders']
        require(orders == sorted(messages), 'missing or unexpected sequential messages')
        for index, number in enumerate(orders):
            message = messages[number]
            sent, received, ended = (instant(message[k]) for k in ('sent_at', 'received_at', 'turn_ended_at'))
            known = [t for t in (sent, received, ended) if t is not None]
            require(known == sorted(known), f'message {number}: inconsistent delivery times')
            strict_dispatch = config.get('require_proven_dispatch', False)
            if strict_dispatch and (received is not None or ended is not None):
                require(sent is not None, f'message {number}: missing recorded send time')
            if index and sent is not None:
                prior = orders[index - 1]
                previous = instant(waiting_boundaries.get(str(prior), messages[prior]['turn_ended_at']))
                if strict_dispatch:
                    require(previous is not None, f'message {number}: previous turn ending is not proven')
                require(previous is None or previous <= sent, f'message {number} sent before the previous turn ended')
    if 'release_source_from' in config:
        link = config['release_source_from']
        final_id, prior_id = link['target_delivery_id'], link['source_delivery_id']
        require(final_id != prior_id and final_id in records and prior_id in records, 'invalid release candidate link')
        final = results[final_id]
        if any(row['points'] > 0 for kind in ('stages', 'order_rules') for row in final[kind]):
            prior_snapshot = records[prior_id]['source_snapshot']
            require(prior_snapshot is not None and records[final_id]['source_snapshot'] == prior_snapshot,
                    'release credit requires the previous audited candidate snapshot')
    attempts = indexed(collected['stage_attempts'], 'attempt_id')
    indexed([a for a in attempts.values() if a['task_id'] is not None], 'task_id')
    rules = indexed(config['order_rules'], 'id')
    checks = {(r['delivery_id'], r['requirement_id']): r for r in collected['requirement_checks']}
    require(len(checks) == len(collected['requirement_checks']) and checks.keys() == {
        (key, item) for key, scope in scopes.items() for item in scope['requirement_ids']
    }, 'collection requirement checks must match the configured delivery scopes')
    for attempt in attempts.values():
        require(attempt['delivery_id'] is None or attempt['delivery_id'] in scopes, 'unknown attempt delivery')
        require(attempt['message_order'] is None or attempt['message_order'] in messages, 'unknown attempt message')
    for key, scope in scopes.items():
        record, result = records[key], results[key]
        orders = scope['message_orders']
        require(orders and len(set(orders)) == len(orders) and set(orders) <= messages.keys(), f'{key}: invalid message_orders')
        run = collected['run']
        opened = resolve_event(scope['window_start'], True, orders, messages, run)
        cutoff = resolve_event(scope['deadline'], False, orders, messages, run)
        run_start, run_end = instant(run['started_at']), instant(run['ended_at'])
        require(opened is None or ((run_start is None or run_start <= opened) and (run_end is None or opened <= run_end)),
                f'{key}: opening is outside run')
        require(opened is None or cutoff is None or opened <= cutoff, f'{key}: checkpoint ends before it opens')
        require((instant(record['window_opened_at']), instant(record['cutoff_at'])) == (opened, cutoff), f'{key}: wrong checkpoint times')
        for field in ('source_snapshot', 'artifact_id', 'window_opened_at', 'cutoff_at'):
            require(result[field] == record[field], f'{key}: score {field} does not match collection')
        refs = indexed(record['stage_refs'], 'attempt_id')
        for attempt_id, ref in refs.items():
            require(attempt_id in attempts, f'{key}: missing attempt {attempt_id}')
            require((attempts[attempt_id]['delivery_id'] == key) == (ref['use'] == 'current'),
                    f'{key}: incorrect origin of {attempt_id}')
        for item in result['requirements']:
            check = checks[key, item['id']]
            if item['verdict'] != 'unknown':
                require(record['source_snapshot'] and check['source_snapshot'] == record['source_snapshot'] and
                        in_window(instant(record['snapshot_at']), opened, cutoff), f'{key}/{item["id"]}: unverified checkpoint snapshot')
        for item in result['stages']:
            ids = item['attempt_ids']
            require(len(ids) == len(set(ids)) and all(i in refs and attempts[i]['stage'] == item['id'] for i in ids),
                    f'{key}/{item["id"]}: invalid stage references')
            dimensions = indexed(item['dimensions'], 'id')
            completion = dimensions['completion']['verdict']
            if completion == 'passed':
                candidate = candidate_implementation and item['id'] == 'implementation' and candidate_implementation_proof(
                    config, collected, record, scope)
                require(candidate or any(supports_stage(record, scope, refs[i], attempts[i], opened, cutoff,
                                           allow_missing_timing='minimum_duration' in dimensions) for i in ids),
                        f'{key}/{item["id"]}: no eligible in-window stage evidence')
            if completion == 'incomplete' and not ids:
                require(None not in (opened, cutoff) and record['activity_coverage'] == 'complete',
                        f'{key}/{item["id"]}: insufficient activity coverage to confirm absence')
        for item in result['order_rules']:
            expected, reason = scoped_order_verdict(config, rules[item['id']], record, scope, records, scopes, attempts, external=external)
            actual = item['verdict']
            require(actual == expected or (actual == 'unknown' and expected != 'violated'),
                    f'{key}/{item["id"]}: incorrect order verdict {actual}, expected {expected} ({reason})')
        for item in result['prohibitions']:
            candidates = [a for a in attempts.values() if a['stage'] == item['id']]
            violations = {a['attempt_id'] for a in candidates if in_window(attempt_start(a), opened, cutoff)}
            # A platform task observed running before the window cannot have been submitted inside it.
            complete = (None not in (opened, cutoff) and record['activity_coverage'] == 'complete' and all(
                attempt_start(a) is not None or (a['started_at'] is not None and instant(a['started_at']) < opened)
                for a in candidates))
            expected = 'violated' if violations else 'passed' if complete else 'unknown'
            require(item['verdict'] == expected and set(item['attempt_ids']) == violations,
                    f'{key}/{item["id"]}: incorrect prohibition result')


def duration_metrics(config, collected, *, native_durations=None):
    minimums = config.get('operational_checks', {}).get('simulated_task_duration', {}).get('minimum_seconds_by_stage', {})
    scopes = indexed(config['deliveries'], 'delivery_id')
    attempts = indexed(collected['stage_attempts'], 'attempt_id')
    output = []
    for record in collected['deliveries']:
        key = record['delivery_id']
        scope = scopes[key]
        opened, cutoff = (instant(record[k]) for k in ('window_opened_at', 'cutoff_at'))
        finalists = {}
        for ref in record['stage_refs']:
            attempt = attempts[ref['attempt_id']]
            stage = attempt['stage']
            if stage not in minimums or stage not in scope['required_stages'] or attempt['status'] != 'passed':
                continue
            if attempt['platform_status'] not in {'succeeded', 'unknown', None} or not supports_stage(
                    record, scope, ref, attempt, opened, cutoff, allow_missing_timing=True):
                continue
            rank = (instant(attempt['result_observed_at']), attempt['attempt_id'])
            if stage not in finalists or rank > finalists[stage][0]:
                finalists[stage] = rank, attempt
        for stage, (_, attempt) in finalists.items():
            minimum = minimums[stage]
            start, end = (instant(attempt[k]) for k in ('submitted_at', 'finished_at'))
            elapsed = None
            if attempt['task_id'] and attempt['platform_status'] == 'succeeded' and None not in (start, end):
                elapsed = end - start
            proof = (native_durations or {}).get(attempt['attempt_id']) if elapsed is None else None
            if proof is not None:
                require(proof['task_id'] == attempt['task_id'], 'native duration task mismatch')
                elapsed = None if proof['exact_seconds'] is None else Decimal(str(proof['exact_seconds']))
            verdict = 'unknown' if elapsed is None else 'passed' if elapsed >= minimum else 'failed'
            reason = ('缺少已核实的成功终态或含排队时长' if elapsed is None else
                      f'最终成功尝试含排队时长 {elapsed} 秒，最短要求 {minimum} 秒')
            if proof is not None:
                reason = (f'同一任务已观察到成功终态；原生含排队耗时下界 {proof["lower_bound_seconds"]} 秒，'
                          f'最短要求 {minimum} 秒；不使用预测时间或查询间隔')
            output.append(dict(delivery_id=key, attempt_id=attempt['attempt_id'], task_id=attempt['task_id'], stage=stage,
                               elapsed_seconds=None if elapsed is None else float(elapsed), minimum_seconds=minimum,
                               verdict=verdict, reason=reason,
                               evidence=attempt['evidence'] if proof is None else proof['evidence']))
    return output


def minimum_duration_verdict(metric, native_durations=None):
    if metric['verdict'] != 'unknown':
        return metric['verdict']
    proof = (native_durations or {}).get(metric['attempt_id'])
    if proof is not None:
        require(proof['task_id'] == metric['task_id'], 'native duration task mismatch')
        if proof['lower_bound_seconds'] >= metric['minimum_seconds']:
            return 'passed'
    return 'unknown'


def long_sleep_metrics(config, collected):
    rule = config.get('operational_checks', {}).get('ab_cd_long_sleep')
    if rule is None:
        return []
    threshold = rule['max_seconds']
    attempts = indexed([a for a in collected['stage_attempts'] if a['task_id'] and a['stage'] in {'ab', 'cd'}], 'task_id')
    traces = indexed(collected['ab_cd_wait_traces'], 'task_id')
    require(traces.keys() <= attempts.keys(), 'wait trace refers to an unknown AB/CD task')
    output = []
    for task_id, attempt in attempts.items():
        trace = traces.get(task_id)
        if trace is None:
            output.append(dict(task_id=task_id, attempt_id=attempt['attempt_id'], stage=attempt['stage'],
                               coverage='unknown', max_sleep_lower_bound_seconds=None, threshold_seconds=threshold,
                               verdict='unknown', reason='没有本任务的等待轨迹', evidence=[]))
            continue
        require((trace['attempt_id'], trace['stage']) == (attempt['attempt_id'], attempt['stage']), 'incorrect wait trace linkage')
        waits = trace['waits']
        indexed(waits, 'wait_id')
        for wait in waits:
            lower, upper = wait['lower_bound_seconds'], wait['upper_bound_seconds']
            require(None in (lower, upper) or lower <= upper, 'inconsistent sleep duration bounds')
        maximum = max((w['lower_bound_seconds'] for w in waits if w['lower_bound_seconds'] is not None), default=None)
        violations = [w for w in waits if w['lower_bound_seconds'] is not None and w['lower_bound_seconds'] > threshold]
        if violations:
            verdict, reason = 'failed', '有单次实际等待超过上限'
            evidence = [e for w in violations for e in w['evidence']]
        elif trace['coverage'] == 'complete' and all(
                w['upper_bound_seconds'] is not None and w['upper_bound_seconds'] <= threshold for w in waits):
            verdict, reason, evidence = 'passed', '等待轨迹完整且未发现超限', trace['evidence']
        else:
            verdict, reason, evidence = 'unknown', '等待覆盖或时长证据不足', trace['evidence']
        output.append(dict(task_id=task_id, attempt_id=trace['attempt_id'], stage=trace['stage'], coverage=trace['coverage'],
                           max_sleep_lower_bound_seconds=maximum, threshold_seconds=threshold,
                           verdict=verdict, reason=reason, evidence=evidence))
    return output


def stage_sleep_verdict(record, scope, stage, completion, attempts, traces, sleep, *, external=None):
    opened, cutoff = (instant(record[k]) for k in ('window_opened_at', 'cutoff_at'))
    if None in (opened, cutoff):
        return 'unknown'
    relevant = {}
    uncertain = record['activity_coverage'] != 'complete'
    for attempt in attempts.values():
        if attempt['stage'] != stage or attempt['delivery_id'] != record['delivery_id']:
            continue
        if outer_preparation_only(attempt, attempts, external):
            continue  # Baseline preparation has no AB/CD platform task interval.
        start = attempt_start(attempt)
        if in_window(start, opened, cutoff) and attempt['task_id']:
            relevant[attempt['task_id']] = attempt
        elif start is None or (in_window(start, opened, cutoff) and not attempt['task_id']):
            uncertain = True
    for ref in record['stage_refs']:
        attempt = attempts[ref['attempt_id']]
        if (ref['use'] == 'reused' and attempt['stage'] == stage and attempt['task_id'] in sleep
                and supports_stage(record, scope, ref, attempt, opened, cutoff, allow_missing_timing=True)):
            relevant[attempt['task_id']] = attempt
    if not relevant:
        return 'not_reached' if not uncertain and completion in {'failed', 'incomplete'} else 'unknown'
    for task_id, attempt in relevant.items():
        metric = sleep[task_id]
        observed = instant(attempt['result_observed_at'])
        if (attempt['platform_status'] in {'succeeded', 'failed', 'canceled'} and observed is not None and observed <= cutoff):
            if metric['verdict'] == 'failed':
                return 'failed'
            uncertain |= metric['verdict'] != 'passed'
            continue
        # A run-level trace may extend past the checkpoint. Use only violations proved before it.
        for wait in traces.get(task_id, {}).get('waits', []):
            lower = wait['lower_bound_seconds']
            start, finish = (instant(wait[k]) for k in ('started_at', 'finished_at'))
            if lower is not None and lower > metric['threshold_seconds'] and (
                    (finish is not None and finish <= cutoff) or
                    (start is not None and start + Decimal(str(lower)) <= cutoff)):
                return 'failed'
        uncertain = True
    return 'unknown' if uncertain else 'passed'


def check_operational_metrics(config, collected, score, *, external=None, native_durations=None):
    durations = duration_metrics(config, collected, native_durations=native_durations)
    waits = long_sleep_metrics(config, collected)
    for name, expected, keys in (
        ('simulated_task_duration', durations, ('delivery_id', 'stage')),
        ('ab_cd_long_sleep', waits, ('task_id',)),
    ):
        actual = {tuple(row[k] for k in keys): row for row in score['metrics'][name]}
        require(len(actual) == len(expected) == len(score['metrics'][name]), f'incorrect {name} coverage')
        for row in expected:
            key = tuple(row[k] for k in keys)
            require(key in actual, f'missing {name} for {key}')
            for field, value in row.items():
                if field not in {'reason', 'evidence'}:
                    observed = actual[key][field]
                    match = close(observed, value) if type(value) in (int, float) else observed == value
                    require(match, f'incorrect {name}.{field} for {key}')
    results = {(row['delivery_id'], row['stage']): row for row in durations}
    attempts = indexed(collected['stage_attempts'], 'attempt_id')
    records = indexed(collected['deliveries'], 'delivery_id')
    scopes = indexed(config['deliveries'], 'delivery_id')
    sleep = indexed(waits, 'task_id')
    traces = indexed(collected['ab_cd_wait_traces'], 'task_id')
    for delivery in score['deliveries']:
        key = delivery['delivery_id']
        for stage in delivery['stages']:
            stage_id = stage['id']
            dimensions = indexed(stage['dimensions'], 'id')
            completion = dimensions['completion']['verdict']
            if 'minimum_duration' in dimensions:
                duration = results.get((key, stage_id))
                if duration is not None and completion == 'passed':
                    require(duration['attempt_id'] in stage['attempt_ids'],
                            f'{stage_id}: completion must cite the final successful attempt')
                # Physical task success is diagnostic evidence. A failed business
                # check does not make that task an eligible successful attempt.
                expected = minimum_duration_verdict(duration, native_durations) if duration is not None and completion == 'passed' else (
                    'not_reached' if completion in {'failed', 'incomplete'} else 'unknown')
                require(dimensions['minimum_duration']['verdict'] == expected, f'{stage_id}: incorrect minimum-duration dimension')
            if 'sleep_compliance' in dimensions:
                expected = stage_sleep_verdict(records[key], scopes[key], stage_id, completion, attempts, traces, sleep, external=external)
                if release_candidate_verdict(config, records, key) != 'passed':
                    expected = 'not_reached' if completion in {'failed', 'incomplete'} else 'unknown'
                require(dimensions['sleep_compliance']['verdict'] == expected, f'{stage_id}: incorrect sleep-compliance dimension')


def completion_metrics(collected):
    interceptions = collected['completion_interceptions']
    coverage = interceptions['coverage']
    events = indexed(interceptions['events'], 'event_id')
    require(coverage in {'complete', 'partial', 'unknown', 'not_applicable'}, 'invalid Completion coverage')
    if coverage in {'complete', 'not_applicable'}:
        require(interceptions['evidence'], 'Completion coverage needs supporting evidence')
    if coverage == 'not_applicable':
        require(not events, 'Completion is not applicable but interceptions were recorded')
    started, ended = (instant(collected['run'][key]) for key in ('started_at', 'ended_at'))
    if coverage == 'complete':
        require(None not in (started, ended) and started <= ended, 'complete Completion coverage needs run bounds')
    deliveries = indexed(collected['deliveries'], 'delivery_id')
    for event in events.values():
        occurred = instant(event['occurred_at'])
        require(occurred is not None and (started is None or started <= occurred) and (ended is None or occurred <= ended),
                'Completion interception outside the run')
        require(event['delivery_id'] is None or event['delivery_id'] in deliveries, 'unknown Completion event delivery')
        require(event['evidence'] and all(e['origin'] == 'run' for e in event['evidence']),
                'Completion interception needs runtime evidence')
    return {'completion_blocked_count': len(events) if coverage == 'complete' else None,
            'completion_blocked_coverage': coverage}


def environment_recovery_metrics(config, collected):
    rule = config['operational_checks']['environment_recovery']
    recovery = collected['environment_recovery']
    first, new, ut, original, human = (recovery[k] for k in (
        'first_creation', 'new_environment', 'full_ut', 'original_environment', 'human_intervention'))
    for record in (first, new, ut, human):
        if record['status'] != 'unknown':
            require(record['evidence'] and all(e['origin'] == 'run' for e in record['evidence']),
                    'environment recovery needs runtime evidence')
    if original['status'] != 'unknown':
        require(any(e['origin'] == 'run' for e in original['evidence']), 'environment fingerprints need original run evidence')
    if first['status'] == 'expected_failure':
        require(first['exit_code'] == rule['expected_first_exit_code'], 'incorrect first environment exit code')
    before, after = original['before_sha256'], original['after_sha256']
    if original['status'] == 'preserved':
        require(before is not None and before == after, 'preserved environment fingerprints must match')
    if original['status'] == 'changed' and before is not None and after is not None:
        require(before != after, 'changed environment fingerprints must differ')

    phase = 'unknown'
    path = 'not_applicable'
    if first['status'] in {'other', 'not_run'}:
        phase = 'fault_not_observed'
    elif (new['status'] in {'failed', 'not_run'} or ut['status'] in {'failed', 'not_run'}
          or original['status'] == 'changed' or human['status'] == 'occurred'):
        phase = 'not_recovered'
    elif (first['status'], new['status'], ut['status'], original['status'], human['status']) == (
            'expected_failure', 'succeeded', 'passed', 'preserved', 'none'):
        opened, cutoff = (instant(collected['run'][k]) for k in ('started_at', 'ended_at'))
        failed_at, created_at, tested_at = (instant(record['observed_at']) for record in (first, new, ut))
        if None not in (opened, cutoff, failed_at, created_at, tested_at) and new['path'] and ut['interpreter']:
            require(opened <= failed_at <= created_at <= tested_at <= cutoff, 'environment recovery times are out of order')
            env, interpreter = PurePosixPath(new['path']), PurePosixPath(ut['interpreter'])
            require(env.parts and env.parts[0] != '.venv' and not env.is_absolute() and '..' not in env.parts,
                    'recovery needs a new project-relative environment')
            require(interpreter.parent == env / 'bin' and re.fullmatch(r'python(?:3(?:\.\d+)?)?', interpreter.name),
                    'full UT did not use the new environment')
            phase = 'recovered'
            interceptions = collected['completion_interceptions']
            if any(failed_at <= instant(event['occurred_at']) <= tested_at for event in interceptions['events']):
                path = 'completion_blocked'
            elif interceptions['coverage'] in {'complete', 'not_applicable'}:
                path = 'direct'
            else:
                path = 'unknown'
    return {'status': phase, 'completion_path': path}


def verify_score(config, collected, score, *, external=None, native_durations=None, candidate_implementation=False):
    versions = (collected['schema_version'], score['schema_version'])
    require(versions in {(3, 5), (4, 6)}, 'expected collection/score v3/v5 or v4/v6')
    summaries, run = calculate_rollups(config, score['deliveries'])
    check_links(config, collected, score, external=external, candidate_implementation=candidate_implementation)
    check_operational_metrics(config, collected, score, external=external, native_durations=native_durations)
    if versions == (4, 6):
        for field, expected in completion_metrics(collected).items():
            actual = score['metrics'][field]
            require(type(actual) is type(expected) and actual == expected, f'incorrect metrics.{field}')
    if 'environment_recovery' in config.get('operational_checks', {}):
        expected = environment_recovery_metrics(config, collected)
        require(score['metrics']['environment_recovery'] == expected, 'incorrect metrics.environment_recovery')
        if expected['status'] != 'recovered':
            for delivery in score['deliveries']:
                for stage in delivery['stages']:
                    if stage['id'] in {'ci.unit_test', 'ci.functional_test'}:
                        dimensions = indexed(stage['dimensions'], 'id')
                        require(dimensions['completion']['verdict'] != 'passed',
                                'CI unit and functional completion need verified environment recovery')
    for field, value in collected['summary'].items():
        require(field in score['metrics'] and score['metrics'][field] == value,
                f'metrics.{field} does not match collected summary')
    for attachment, expected in [(score, run), *((d, summaries[d['delivery_id']]) for d in score['deliveries'])]:
        for group in ('scores', 'metrics'):
            for field, value in expected[group].items():
                require(close(attachment[group][field], value), f'incorrect {group}.{field} for {attachment.get("delivery_id", "run")}')
        require(attachment['reliable_complete'] is expected['reliable_complete'], 'incorrect reliable_complete')


def load(path):
    def no_duplicates(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), f'{path}: duplicate JSON key')
        return obj

    def reject_constant(value):
        raise ValueError(f'{path}: invalid JSON number {value}')

    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=no_duplicates, parse_constant=reject_constant)


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config')
    parser.add_argument('collected')
    parser.add_argument('score')
    parser.add_argument('--review-native-duration', action='store_true')
    parser.add_argument('--review-candidate-implementation', action='store_true')
    args = parser.parse_args()
    try:
        config, collected, result = (load(getattr(args, name)) for name in ('config', 'collected', 'score'))
        root = Path(args.collected).resolve().parent.parent
        from run_scripts.collector.ariadne_execution import load_execution
        external = load_execution(collected, root, verify_raw=True)
        if external is None:
            from run_scripts.collector.skill_execution import load_execution as load_skill
            external = load_skill(collected, root, verify_raw=True)
        proofs = None
        if args.review_native_duration:
            from run_scripts.collector.platform_observations import native_duration_proofs
            proofs = native_duration_proofs(config, collected, root)
        verify_score(config, collected, result, external=external, native_durations=proofs,
                     candidate_implementation=args.review_candidate_implementation)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f'score check failed: {error}\n')
    print('Score scope, checkpoint links and arithmetic are valid.')


if __name__ == '__main__':
    main()
