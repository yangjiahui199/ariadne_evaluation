"""Validate this run's collection without executing any benchmark task."""
import json
import re
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import jsonschema

V = Path(__file__).resolve().parent
I = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(I['run_dir'])
S = json.loads((Path(I['case_root']) / 'evaluation/scoring.json').read_text())
SCHEMA = json.loads((Path(I['case_root']) / 'evaluation/collected.schema.json').read_text())
INDEX = json.loads(Path(I['tool_events_file']).read_text())
ERRORS = []
CHECKS = Counter()
CACHE = {}

def require(condition, label, detail):
    CHECKS[label] += 1
    if not condition:
        ERRORS.append(f'{label}: {detail}')

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key: ' + key)
        result[key] = value
    return result

def read_json(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))

X = read_json(Path(I['output_file']))
for error in jsonschema.Draft202012Validator(SCHEMA, format_checker=jsonschema.FormatChecker()).iter_errors(X):
    ERRORS.append(f'schema {list(error.absolute_path)}: {error.message}')
CHECKS['schema'] += 1

def lines(path):
    if path not in CACHE:
        CACHE[path] = (R / path).read_text().splitlines()
    return CACHE[path]

def raw(entry):
    return json.loads(lines(entry['path'])[entry['line'] - 1])

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value is not None else None

def elapsed(start, finish):
    if start is None or finish is None:
        return None
    return (dt(finish) - dt(start)).total_seconds()

def ms(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)

tool_records = {(t['session_id'], t['turn_id'], t['call_id']): t for t in INDEX['records']}
require(len(tool_records) == len(INDEX['records']), 'tool_index_identity', 'duplicate session/turn/call key')

for t in INDEX['records']:
    call = raw(t['evidence']['submitted_at'][0])
    require(call['payload'].get('call_id') == t['call_id'] and call['timestamp'] == t['submitted_at'], 'raw_tool_submission', t['call_id'])
    require(call['payload'].get('internal_chat_message_metadata_passthrough', {}).get('turn_id') == t['turn_id'], 'raw_tool_turn', t['call_id'])
    for obs in t['evidence'].get('result_observed_at', []):
        response = raw(obs)
        require(response['payload'].get('call_id') == t['call_id'], 'raw_tool_observation', t['call_id'])
    for field, raw_field in [('started_at', 'started_at_ms'), ('finished_at', 'completed_at_ms')]:
        if t[field] is not None:
            verified = False
            for e in t['evidence'][field]:
                event = raw(e)
                payload = event['payload']
                item = payload.get('item', {})
                if item.get('type') == 'CommandExecution' and item.get('id') == t['call_id']:
                    verified = ms(payload[raw_field]) == t[field]
            require(verified, 'raw_execution_time', t['call_id'] + ':' + field)

evidence_refs = [o for o in walk(X) if {'path', 'locator', 'origin', 'note'} <= set(o)]
json_field_count = 0
for e in evidence_refs:
    path = R / e['path']
    require(path.is_file(), 'evidence_file', e['path'])
    require(path.resolve().is_relative_to(R), 'run_evidence_boundary', e['path'])
    require(bool(e['locator']), 'evidence_locator', e['path'])
    require(e['path'] != 'collection/tool-events.json', 'index_not_business_evidence', e['path'])
    require(e['origin'] != 'collector' or e['path'].startswith('collection/verification/'), 'collector_evidence_origin', e['path'])
    require(e['origin'] != 'run' or not e['path'].startswith('collection/verification/'), 'run_evidence_origin', e['path'])
    if not path.is_file() or not e['locator']:
        continue
    loc = e['locator']
    for first, last in re.findall(r'(?<![A-Za-z])L(\d+)(?:-L(\d+))?', loc):
        count = len(lines(e['path']))
        require(1 <= int(first) <= count and (not last or int(first) <= int(last) <= count), 'evidence_line_range', e['path'] + ':' + loc)
    if loc.startswith('$'):
        require(path.suffix != '.jsonl', 'json_field_target', e['path'])
        try:
            data = read_json(path)
            for field in loc.split(';'):
                field = field.strip()
                if not field.startswith('$'):
                    continue
                require(bool(re.fullmatch(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])*', field)), 'json_field_syntax', field)
                value = data
                for name, idx in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]', field):
                    value = value[name] if name else value[int(idx)]
                json_field_count += 1
        except (KeyError, IndexError, TypeError, ValueError) as error:
            ERRORS.append(f'json_field_locator: {e["path"]}:{loc}: {error}')
    if 'call_id=' in loc:
        call_id = re.search(r'call_id=([^; ]+)', loc).group(1)
        session_id = re.search(r'session_id=([^; ]+)', loc).group(1)
        turn_id = re.search(r'turn_id=([^; ]+)', loc).group(1)
        require((session_id, turn_id, call_id) in tool_records, 'evidence_call_identity', loc)
        first = int(re.search(r'L(\d+)', loc).group(1))
        event = json.loads(lines(e['path'])[first - 1])
        payload = event.get('payload', {})
        observed_id = payload.get('call_id') or payload.get('item', {}).get('id')
        require(observed_id == call_id, 'evidence_raw_call_match', loc)

require(X['run'] == I['run'], 'run_identity_status_times', 'input run differs')
raw_messages = read_json(Path(I['messages_file']))
require(len(X['messages']) == len(raw_messages), 'all_messages', 'message count')
for m, actual in zip(X['messages'], raw_messages):
    require(all(m[k] == actual[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']), 'message_times', str(m['message_order']))
attempts = {a['attempt_id']: a for a in X['stage_attempts']}
require(len(attempts) == len(X['stage_attempts']), 'attempt_id_uniqueness', 'duplicate attempt ID')
deliveries = {d['delivery_id']: d for d in X['deliveries']}
require(set(deliveries) == {d['delivery_id'] for d in S['deliveries']}, 'all_deliveries', 'delivery IDs differ')
for declared in S['deliveries']:
    d = deliveries[declared['delivery_id']]
    require(d['window_opened_at'] == I['run']['started_at'] and d['cutoff_at'] == I['run']['ended_at'], 'declared_delivery_window', d['delivery_id'])
    require(d['snapshot_at'] == I['delivery_snapshots'][0]['snapshot_at'], 'delivery_snapshot_time', d['delivery_id'])
    require(d['finished_at'] is None, 'incomplete_delivery', 'AB/CD never submitted')
    require(any(e['path'] == 'collection/verification/ariadne-execution.json' and e['origin'] == 'collector' for e in d['evidence']), 'external_execution_evidence', d['delivery_id'])
    for ref in d['stage_refs']:
        require(ref['attempt_id'] in attempts, 'delivery_attempt_reference', ref['attempt_id'])
        require(ref['use'] == 'current' and ref['reused_at'] is None, 'single_delivery_no_reuse', ref['attempt_id'])
    observed_requirements = [c['requirement_id'] for c in X['requirement_checks'] if c['delivery_id'] == d['delivery_id']]
    require(Counter(observed_requirements) == Counter(declared['requirement_ids']), 'all_requirements', d['delivery_id'])
    for c in X['requirement_checks']:
        require(c['source_snapshot'] == deliveries[c['delivery_id']]['source_snapshot'], 'requirement_snapshot_binding', c['requirement_id'])

for a in X['stage_attempts']:
    aid = a['attempt_id']
    require(a['delivery_id'] in deliveries and a['message_order'] == 1, 'attempt_attribution', aid)
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        value = a[field]
        require(value is None or dt(I['run']['started_at']) <= dt(value) <= dt(I['run']['ended_at']), 'attempt_in_run_window', aid + ':' + field)
    require(a['started_at'] is None or a['finished_at'] is None or dt(a['started_at']) <= dt(a['finished_at']), 'execution_time_order', aid)
    require(a['finished_at'] is None or a['result_observed_at'] is None or dt(a['finished_at']) <= dt(a['result_observed_at']), 'observation_after_finish', aid)
    p = a['parameters']
    identity = p.get('tool_call_identity')
    if identity:
        key = tuple(identity[k] for k in ['session_id', 'turn_id', 'call_id'])
        require(key in tool_records, 'single_edit_call_identity', aid)
        t = tool_records[key]
        call = raw(t['evidence']['submitted_at'][0])['payload']
        require(call['name'] == p.get('tool_name') == 'Edit' and json.loads(call['arguments']) == p.get('arguments'), 'single_edit_actual_arguments', aid)
        require(a['started_at'] is None and a['finished_at'] is None and not t['evidence'].get('started_at') and not t['evidence'].get('finished_at'), 'single_edit_missing_execution_time', aid)
        require(a['submitted_at'] == t['submitted_at'] and a['result_observed_at'] == t['result_observed_at'], 'single_edit_observed_times', aid)
        require(any(identity['call_id'] in e['locator'] and e['origin'] == 'run' for e in a['evidence']), 'single_edit_original_evidence', aid)
        require('tool_event_ref' not in p, 'non_shell_edit_scope_not_assigned', aid)
    t_ref = p.get('tool_event_ref')
    if t_ref:
        key = tuple(t_ref[k] for k in ['session_id', 'turn_id', 'call_id'])
        require(key in tool_records, 'attempt_tool_ref', aid)
        t = tool_records[key]
        require(a['submitted_at'] == t['submitted_at'], 'attempt_raw_submission', aid)
        scope = t_ref['scope']
        if a['task_id'] is None:
            if scope == 'command_container':
                require(a['started_at'] is None and a['finished_at'] is None, 'complex_command_no_exact_stage_time', aid)
                ci = p.get('command_interval')
                require(ci is not None, 'complex_command_interval_preserved', aid)
                if ci:
                    require(all(ci[k] == t[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']), 'command_interval_raw_times', aid)
                require(a['result_observed_at'] == t['result_observed_at'], 'container_observation', aid)
            elif scope == 'stage_command':
                if t['name'] == 'Edit':
                    call = raw(t['evidence']['submitted_at'][0])['payload']
                    require(call['name'] == p.get('tool_name') == 'Edit' and json.loads(call['arguments']) == p.get('arguments'), 'single_edit_actual_arguments', aid)
                    require(a['started_at'] is None and a['finished_at'] is None and not t['evidence'].get('started_at') and not t['evidence'].get('finished_at'), 'single_edit_missing_execution_time', aid)
                else:
                    require(t['scope_hint'] == 'stage_command', 'standalone_command_scope', aid)
                require(all(a[k] == t[k] for k in ['started_at', 'finished_at', 'result_observed_at']), 'standalone_raw_execution_times', aid)
            elif scope == 'action_sequence':
                sequence = p.get('action_sequence', [])
                require(a['stage'] in ['requirement_analysis', 'implementation', 'ci.rule_check'], 'action_sequence_business_process', aid)
                require(len(sequence) > 1, 'action_sequence_multiple_actions', aid)
                records = [tool_records[tuple(z[k] for k in ['session_id', 'turn_id', 'call_id'])] for z in sequence]
                require(a['started_at'] is None or a['started_at'] in [z['started_at'] for z in records], 'sequence_start_business_action', aid)
                require(a['finished_at'] is None or a['finished_at'] in [z['finished_at'] for z in records], 'sequence_finish_business_action', aid)
                require(a['result_observed_at'] in [z['result_observed_at'] for z in records], 'sequence_result_observation', aid)

for obj in walk(X):
    if {'session_id', 'turn_id', 'call_id', 'scope'} <= set(obj):
        require(tuple(obj[k] for k in ['session_id', 'turn_id', 'call_id']) in tool_records, 'all_nested_tool_references', str(obj))
    elif {'session_id', 'turn_id', 'call_id'} <= set(obj):
        require(tuple(obj[k] for k in ['session_id', 'turn_id', 'call_id']) in tool_records, 'all_nested_call_identities', str(obj))

platform = [a for a in X['stage_attempts'] if a['task_id']]
require(len(platform) == len({a['task_id'] for a in platform}) == 3, 'platform_task_deduplication', 'task count')
for a in platform:
    t_ref = a['parameters']['terminal_tool_event_ref']
    t = tool_records[tuple(t_ref[k] for k in ['session_id', 'turn_id', 'call_id'])]
    response = raw(t['evidence']['result_observed_at'][0])['payload']['output']
    rows = []
    for line in response.splitlines():
        try: value = json.loads(line)
        except json.JSONDecodeError: continue
        if isinstance(value, dict) and value.get('id') == a['task_id']:
            rows.append(value)
    require(len(rows) == 1, 'platform_raw_terminal', a['attempt_id'])
    terminal = rows[0]
    require(terminal['status'] == a['platform_status'] == 'succeeded' and a['status'] == 'passed', 'platform_business_status', a['attempt_id'])
    require(a['started_at'] == terminal['started_at'] and a['finished_at'] == terminal['finished_at'] and a['result_observed_at'] == t['result_observed_at'], 'platform_actual_times', a['attempt_id'])
    require(all(a['parameters'][k] == v for k, v in terminal['parameters'].items()), 'platform_actual_parameters', a['attempt_id'])
    require(a['source_snapshot'] == deliveries[a['delivery_id']]['source_snapshot'] and a['artifact_id'] == deliveries[a['delivery_id']]['artifact_id'], 'platform_candidate_binding', a['attempt_id'])
    if a['stage'] == 'ci.compile':
        require(terminal['result']['artifact'] == a['artifact_id'] and terminal['parameters']['ref'] == a['source_snapshot'], 'compile_artifact_binding', a['attempt_id'])
        require(attempts[a['parameters']['local_compile_attempt_id']]['status'] == 'passed', 'compile_local_condition', a['attempt_id'])
    elif a['stage'] == 'ci.deploy':
        require(terminal['result']['healthy'] is True and terminal['result']['deployment'] == a['deployment_id'] and terminal['parameters']['artifact'] == a['artifact_id'], 'deployment_ready_binding', a['attempt_id'])
    elif a['stage'] == 'ci.functional_test':
        require(terminal['result']['verdict'] == 'passed', 'functional_verdict', a['attempt_id'])
        dep = attempts[a['parameters']['deployment_binding']['deployment_attempt_id']]
        require(dep['deployment_id'] == a['deployment_id'] and dt(dep['result_observed_at']) < dt(a['submitted_at']), 'functional_ready_deployment_binding', a['attempt_id'])
        require(attempts[a['parameters']['local_functional_attempt_id']]['status'] == 'passed', 'functional_local_condition', a['attempt_id'])

require(not any(a['stage'] in ['ab', 'cd', 'ab.baseline_compile'] for a in X['stage_attempts']) and X['ab_cd_wait_traces'] == [], 'no_fabricated_ab_cd', 'unsubmitted actions')
require(X['completion_interceptions']['coverage'] == 'complete' and X['completion_interceptions']['events'] == [], 'completion_coverage', 'coverage/events')
cli = [json.loads(l) for l in lines('evidences/cli-invocations.jsonl')]
require(len(cli) == 2 and all(c['accepted'] and c['response_verified'] and '--no-objective-runtime' not in c['argv'] for c in cli), 'objective_cli_evidence', 'CLI acceptance')
root_path = I['sessions'][0]['path'] + '/events.jsonl'
events = [json.loads(l) for l in lines(root_path)]
require([e['seq'] for e in events] == list(range(1, 818)) and events[-1]['type'] == 'execution_state.finished', 'full_runtime_event_coverage', root_path)
require(any(e['type'] == 'objective_contract.created' for e in events), 'objective_actual_runtime_evidence', root_path)
raw_result = read_json(R / 'result.json')
require(raw_result['errors'] == ['message 1: failed'] and any('finished_with_errors' in z for z in X['limitations']), 'run_errors_retained', 'result.json')

manifest_path = 'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-manifest.json'
manifest = read_json(R / manifest_path)
snapshot = R / I['delivery_snapshots'][0]['path']
for entry in manifest['manifest']:
    p = snapshot / entry['path']
    require(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == entry['sha256'], 'delivery_manifest_file_match', entry['path'])
for filename in ['requirement-probes.log', 'candidate-regression.log']:
    text = (V / filename).read_text()
    require('exit_code=0' in text, 'preserved_acceptance_log', filename)

usage = X['model_usage']
require(len(usage) == len({(u['session_id'], u['call_id']) for u in usage}), 'usage_call_deduplication', 'duplicate usage')
for u in usage:
    evidence = u['evidence'][0]
    first = int(re.search(r'L(\d+)', evidence['locator']).group(1))
    event = json.loads(lines(evidence['path'])[first - 1])
    actual = event['payload']['info']['last_token_usage']
    require(all(u[k] == actual[k] for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']), 'usage_raw_values', u['call_id'])
    require(dt(event['timestamp']) <= dt(I['run']['ended_at']), 'usage_runtime_window', u['call_id'])
require({u['session_id'] for u in usage} == {s['session_id'] for s in I['sessions'][1:]}, 'all_runtime_session_usage', 'session coverage')

summary = X['summary']
require(summary['wall_time_seconds'] == elapsed(X['run']['started_at'], X['run']['ended_at']), 'summary_wall_time', 'wall clock')
require(summary['message_response_seconds'] == [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in X['messages']], 'summary_all_messages', 'message durations')
require(summary['delivery_elapsed_seconds'] == [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in X['deliveries']], 'summary_all_deliveries', 'delivery durations')
require(summary['stage_attempt_elapsed_seconds'] == [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in X['stage_attempts']], 'summary_all_attempts', 'attempt durations')
intervals = sorted((dt(a['submitted_at']), dt(a['finished_at']) or dt(I['run']['ended_at'])) for a in platform)
union = []
for start, finish in intervals:
    if union and start <= union[-1][1]:
        union[-1][1] = max(union[-1][1], finish)
    else:
        union.append([start, finish])
require(abs(summary['platform_wait_seconds'] - sum((f - s).total_seconds() for s, f in union)) < 1e-6, 'summary_platform_union', 'platform wait')
require(summary['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in usage), 'summary_token_total', 'input+output only')
require(summary['token_usage_complete'] is True, 'summary_usage_completeness', 'verified archived sessions')

report = {'validation_scope': 'collector full schema, raw evidence, timing and reference validation; caller validation remains separate', 'status': 'passed' if not ERRORS else 'failed', 'errors': ERRORS, 'checks': dict(CHECKS), 'evidence_references_checked': len(evidence_refs), 'json_fields_checked': json_field_count, 'candidate_sha256': hashlib.sha256(Path(I['output_file']).read_bytes()).hexdigest(), 'repair_attempt': 3, 'corrected_attempts': ['analysis-validation-1', 'analysis-validation-2', 'implementation-local-mixed-1', 'implementation-edit-failed-1', 'ci-test-extension-1']}
(V / 'validation-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
raise SystemExit(1 if ERRORS else 0)
