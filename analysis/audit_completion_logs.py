"""Audit Completion diagnostics against continuous archived root-event logs."""

import argparse
from collections import Counter
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT = 'analysis/completion-review/audit.json'
CORRECTIONS = 'analysis/completion-review/corrections.json'
MODES = {'ariadne_traex', 'ariadne_full', 'ariadne_summary_only_context', 'ariadne_skill_only'}


def digest(content):
    return hashlib.sha256(content).hexdigest()


def inspect_events(events):
    if not events or [event['seq'] for event in events] != list(range(1, len(events) + 1)):
        raise ValueError('Root-event sequence is not continuous from 1')
    if events[0]['type'] != 'turn.received' or events[-1]['type'] != 'execution_state.finished':
        raise ValueError('Root-event log does not cover the received task through execution termination')
    routes, gates, interceptions = {}, [], []
    for offset, event in enumerate(events):
        if event['type'] == 'routing.decided' and event.get('completion_gate_id'):
            routes[event['completion_gate_id']] = event
        if event['type'] != 'completion_gate.evaluated':
            continue
        route = routes.get(event['completion_gate_id'])
        if route is None or route['execution_state_id'] != event['execution_state_id']:
            raise ValueError('Completion evaluation has no matching Router proposal')
        gate = {key: event[key] for key in ('seq', 'status', 'completion_gate_id', 'objective_trace_id', 'created_at')}
        gate.update(route_seq=route['seq'], route_action=route['decision']['action'])
        gates.append(gate)
        if gate['route_action'] != 'end' or gate['status'] not in {'incomplete_continue', 'waiting_user'}:
            continue
        following = next((item for item in events[offset + 1:]
                          if item['type'] in {'routing.decided', 'ask.created', 'execution_state.finished'}
                          and item.get('execution_state_id') == event['execution_state_id']), None)
        expected = 'ask.created' if gate['status'] == 'waiting_user' else 'routing.decided'
        if following is None or following['type'] != expected:
            raise ValueError('Intercepted end proposal has no recorded continuation or user-wait outcome')
        interceptions.append(dict(gate, outcome_seq=following['seq'], outcome_type=following['type']))
    return gates, interceptions


def audit(root=ROOT):
    root = Path(root)
    rows, totals, groups = [], Counter(), {}
    with (root / 'analysis/evaluation-records/runtime-observations.csv').open(newline='') as stream:
        indexed = list(csv.DictReader(stream))
    for source in indexed:
        if source['mode'] not in MODES:
            continue
        collection_path = root / source['collected_path']
        base = collection_path.parent.parent
        paths = sorted((base / 'evidences/ariadne/sessions').glob('*/events.jsonl'))
        if len(paths) != 1:
            raise ValueError('Expected exactly one archived root-event log: ' + source['collected_path'])
        content = paths[0].read_bytes()
        events = [json.loads(line) for line in content.splitlines()]
        gates, interceptions = inspect_events(events)
        collection = json.loads(collection_path.read_text())
        recorded = collection['completion_interceptions']['events']
        aliases = [{event['completion_gate_id'], event['objective_trace_id']} for event in interceptions]
        identifiers = [event['event_id'] for event in recorded]
        if len(identifiers) != len(set(identifiers)) or any(
                sum(identifier in pair for pair in aliases) != 1 for identifier in identifiers):
            raise ValueError('Indexed interception does not match a unique raw event: ' + source['collected_path'])
        row = dict(experiment=source['experiment'], case_id=source['case_id'], mode=source['mode'],
                   repeat=int(source['repeat']), run_id=collection['run']['run_id'],
                   collected_path=source['collected_path'], root_events_path=str(paths[0].relative_to(root)),
                   root_events_sha256=digest(content), event_count=len(events), sequence_continuous=True,
                   terminal_type=events[-1]['type'], terminal_status=events[-1]['status'],
                   terminal_time=events[-1]['created_at'], completion_evaluations=gates,
                   interceptions=interceptions)
        rows.append(row)
        totals.update(event['status'] for event in gates)
        group = groups.setdefault(source['experiment'] + '/' + source['mode'],
                                  dict(runs=0, interceptions=0, runs_with_interception=0))
        group['runs'] += 1
        group['interceptions'] += len(interceptions)
        group['runs_with_interception'] += bool(interceptions)
    if len(rows) != 200 or any(group['runs'] != 50 for group in groups.values()):
        raise ValueError('Completion audit population differs from the four enabled 50-run arms')
    return dict(schema_version=1, method='Read-only root-event sequence and Router/Completion/outcome audit',
                enabled_runs=len(rows), gate_status_counts=dict(totals), groups=groups, runs=rows)


def corrected_records(collection, score, row, config=None):
    collection, score = deepcopy(collection), deepcopy(score)
    diagnostics = collection['completion_interceptions']
    diagnostics['coverage'] = 'complete'
    relative = str(Path(row['root_events_path']).relative_to(Path(row['collected_path']).parent.parent))
    evidence = dict(path=relative, locator=f'L1-L{row["event_count"]}', origin='run',
                    note='Continuous original root-event sequence from task receipt to execution termination')
    diagnostics['evidence'] = [evidence]
    diagnostics['reason'] = (f'Original root events are continuous from seq=1 to {row["event_count"]} and end '
                             f'with execution_state.finished ({row["terminal_status"]}). '
                             f'All {len(row["completion_evaluations"])} Completion evaluations were checked; '
                             f'{len(row["interceptions"])} end proposals were intercepted. '
                             'Node errors and terminal blocked/irrecoverable outcomes are not interceptions.')
    existing = diagnostics['events']
    for gate in row['interceptions']:
        aliases = {gate['completion_gate_id'], gate['objective_trace_id']}
        if any(event['event_id'] in aliases for event in existing):
            continue
        existing.append(dict(event_id=gate['completion_gate_id'], occurred_at=gate['created_at'], delivery_id=None,
                             reason='Router requested end(kind=output); Completion returned waiting_user and '
                                    'redirected the end proposal to an ask output, rather than accepting finalization.',
                             evidence=[dict(path=relative, locator=f'L{gate["route_seq"]}-L{gate["outcome_seq"] + 1}',
                                            origin='run', note='Original end proposal, Completion evaluation and ask output')]))
    collection['limitations'] = [('Original root events cover task receipt through the Node-schema-error '
                                 'termination; no Completion evaluation or interception occurs in this run.'
                                 if text.startswith('Completion 独立启用/覆盖日志不足') else
                                 text.replace('中间候选、等待或 Completion 证据', '中间候选或等待证据'))
                                 for text in collection['limitations']
                                 if not text.startswith('Completion 仅有选择性 trace_events')]
    score['metrics']['completion_blocked_count'] = len(row['interceptions'])
    score['metrics']['completion_blocked_coverage'] = 'complete'
    if 'environment_recovery' in score['metrics']:
        if config is None:
            raise ValueError('Environment-recovery diagnostics require the frozen scoring configuration')
        from run_scripts.evaluator.check_score import environment_recovery_metrics
        expected = environment_recovery_metrics(config, collection)
        if expected['status'] != score['metrics']['environment_recovery']['status']:
            raise ValueError('Completion correction must not change environment-recovery outcomes')
        score['metrics']['environment_recovery'] = expected
    return collection, score


def verify_current_records(root, canonical_row):
    root = Path(root)
    corrections = json.loads((root / CORRECTIONS).read_text())
    matches = [item for item in corrections['runs'] if item['run_id'] == canonical_row['run_id']]
    if len(matches) != 1:
        raise ValueError('Live evaluation differs without a unique Completion correction: ' + canonical_row['run_id'])
    correction = matches[0]
    report = json.loads((root / REPORT).read_text())
    audited = next(item for item in report['runs'] if item['run_id'] == canonical_row['run_id'])
    old_collection, old_score = (json.loads((root / correction[key]).read_text())
                                 for key in ('previous_collection_path', 'previous_score_path'))
    for key, previous in [('collected', 'previous_collection_path'), ('score', 'previous_score_path')]:
        if digest((root / correction[previous]).read_bytes()) != canonical_row[key + '_sha256']:
            raise ValueError('Completion correction predecessor differs from the frozen scoring revision')
    config = json.loads((root / canonical_row['scoring_path']).read_text())
    expected = corrected_records(old_collection, old_score, audited, config)
    base = (root / canonical_row['original_score_path']).parent.parent
    observed = (json.loads((base / 'collection/collected.json').read_text()),
                json.loads((base / 'evaluation/score.json').read_text()))
    if observed != expected:
        raise ValueError('Live correction differs beyond verified Completion diagnostic fields')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    arguments = parser.parse_args()
    report = audit()
    if arguments.check:
        if report != json.loads((ROOT / REPORT).read_text()):
            raise ValueError('Saved Completion audit differs from the raw logs')
        for row in report['runs']:
            record = json.loads((ROOT / row['collected_path']).read_text())['completion_interceptions']
            if record['coverage'] != 'complete' or len(record['events']) != len(row['interceptions']):
                raise ValueError('Current Completion diagnostics differ from verified raw events: ' + row['run_id'])
        print(json.dumps({key: value for key, value in report.items() if key != 'runs'}, indent=2))
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
