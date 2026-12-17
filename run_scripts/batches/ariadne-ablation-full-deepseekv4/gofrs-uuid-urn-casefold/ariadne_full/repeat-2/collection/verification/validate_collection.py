import datetime as dt
import json
import pathlib
import re
from decimal import Decimal

import jsonschema

V = pathlib.Path(__file__).resolve().parent
I = json.loads((V.parent / 'collect-input.json').read_text())
R = pathlib.Path(I['run_dir'])
P = pathlib.Path(I['output_file'])


def unique_keys(pairs):
    out = {}
    for k, v in pairs:
        assert k not in out, ('duplicate JSON key', k)
        out[k] = v
    return out


X = json.loads(P.read_text(), object_pairs_hook=unique_keys,
               parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
S = json.loads((pathlib.Path(I['case_root']) / 'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(S, format_checker=jsonschema.FormatChecker()).validate(X)
texts = {}
objects = {}
evidence_count = 0


def inspect_evidence(o):
    global evidence_count
    if isinstance(o, list):
        for child in o:
            inspect_evidence(child)
    elif isinstance(o, dict):
        if {'path', 'locator', 'origin', 'note'} <= o.keys():
            evidence_count += 1
            p = R / o['path']
            assert p.is_file(), ('missing evidence', p)
            assert o['locator'], ('missing locator', o)
            if p not in texts:
                texts[p] = p.read_text().splitlines()
            for lo, hi in re.findall(r'L(\d+)(?:-L?(\d+))?', o['locator']):
                assert 1 <= int(lo) <= int(hi or lo) <= len(texts[p]), ('line range', o)
            fields = re.findall(r'\$(?:\.[a-zA-Z_][a-zA-Z_0-9-]*|\[\d+\])+', o['locator'])
            if fields:
                if p.suffix == '.jsonl':
                    line_matches = re.findall(r'L(\d+)', o['locator'])
                    assert line_matches, ('JSONL fields without line locator', o)
                    obj = json.loads(texts[p][int(line_matches[0])-1])
                else:
                    if p not in objects:
                        objects[p] = json.loads('\n'.join(texts[p]))
                    obj = objects[p]
                for field in fields:
                    cur = obj
                    for key, index in re.findall(r'\.([a-zA-Z_][a-zA-Z_0-9-]*)|\[(\d+)\]', field):
                        cur = cur[key] if key else cur[int(index)]
            if o['origin'] == 'run':
                assert o['path'].startswith('evidences/'), ('invalid runtime provenance', o)
            else:
                assert o['path'].startswith('collection/verification/'), ('invalid collector provenance', o)
        for child in o.values():
            inspect_evidence(child)


inspect_evidence(X)
SC = json.loads((pathlib.Path(I['case_root']) / 'evaluation/scoring.json').read_text())
assert X['run'] == I['run']
assert len(X['messages']) == len(json.loads((pathlib.Path(I['case_root']) / 'case.json').read_text())['messages'])
assert {d['delivery_id'] for d in X['deliveries']} == {d['delivery_id'] for d in SC['deliveries']}
attempts = {a['attempt_id']: a for a in X['stage_attempts']}
assert len(attempts) == len(X['stage_attempts'])
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids) == len(set(task_ids))
usage_ids = [(u['session_id'], u['call_id']) for u in X['model_usage']]
assert len(usage_ids) == len(set(usage_ids))
assert {v['attempt_id'] for v in X['summary']['stage_attempt_elapsed_seconds']} == set(attempts)
assert {v['delivery_id'] for v in X['summary']['delivery_elapsed_seconds']} == {d['delivery_id'] for d in X['deliveries']}
assert {v['message_order'] for v in X['summary']['message_response_seconds']} == {m['message_order'] for m in X['messages']}


def date(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None


def elapsed(start, finish):
    return ns_seconds(epoch_ns(finish) - epoch_ns(start)) if start and finish else None


def epoch_ns(t):
    match = re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,9}))?Z', t)
    assert match, t
    return int(dt.datetime.fromisoformat(match[1] + '+00:00').timestamp()) * 1_000_000_000 + int((match[2] or '').ljust(9, '0'))


def ns_seconds(value):
    return float((Decimal(value) / Decimal(1_000_000_000)).quantize(Decimal('0.000001')))


indexed_events = json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
local_scope_audit = []
timestamp_precision_audit = []
for a in attempts.values():
    observed = date(a['result_observed_at'])
    assert observed is None or observed <= date(X['run']['ended_at'])
    if a['started_at'] and a['finished_at']:
        assert date(a['started_at']) <= date(a['finished_at'])
    if a['finished_at'] and observed:
        assert date(a['finished_at']) <= observed
    local_ref = a['parameters'].get('tool_event_ref')
    local_command = a['parameters'].get('command')
    if local_ref:
        matching_submit = [e for e in indexed_events if all(e[k] == local_ref[k] for k in ['session_id', 'turn_id', 'call_id'])]
        assert len(matching_submit) == 1
        assert a['submitted_at'] == matching_submit[0]['submitted_at'], (a['attempt_id'], 'submitted_at precision or formatting changed')
        submit_ref = matching_submit[0]['evidence']['submitted_at'][0]
        submit_event = json.loads((R / submit_ref['path']).read_text().splitlines()[submit_ref['line']-1])
        assert a['submitted_at'] == submit_event['timestamp']
        observed_sources = []
        for ref in a['evidence']:
            if ref['origin'] != 'run' or not ref['path'].endswith('.jsonl'):
                continue
            line_match = re.fullmatch(r'L(\d+)', ref['locator'])
            if not line_match:
                continue
            raw = json.loads(texts[R / ref['path']][int(line_match[1])-1])
            if raw.get('payload', {}).get('type') == 'function_call_output':
                observed_sources.append(raw['timestamp'])
        assert a['result_observed_at'] in observed_sources, (a['attempt_id'], 'result observation timestamp not preserved exactly')
        timestamp_precision_audit.append(dict(attempt_id=a['attempt_id'], submitted_at=a['submitted_at'],
            result_observed_at=a['result_observed_at'], original_submission=submit_ref, exact_strings_verified=True))
    if not a['task_id'] and local_ref and local_command:
        matching = [e for e in indexed_events if all(e[k] == local_ref[k] for k in ['session_id', 'turn_id', 'call_id'])]
        assert len(matching) == 1 and matching[0]['command'] == local_command
        e = matching[0]
        actions = re.findall(r'\bgo\s+(test|build)\b', local_command)
        expected_scope = ('stage_command' if len(actions) == 1 else 'command_container') if actions else local_ref['scope']
        if not actions:
            assert a['attempt_id'] == 'rule-check-failed-1' and expected_scope == 'command_container'
        assert local_ref['scope'] == expected_scope, (a['attempt_id'], 'direct stage command is not a mixed command_container')
        assert a['submitted_at'] == e['submitted_at']
        assert a['result_observed_at'] == e['result_observed_at']
        if expected_scope == 'stage_command':
            assert a['started_at'] == e['started_at']
            assert a['finished_at'] == e['finished_at']
            for field, ms_field in [('started_at', 'started_at_ms'), ('finished_at', 'completed_at_ms')]:
                found = []
                for ref in e['evidence'][field]:
                    payload = json.loads((R / ref['path']).read_text().splitlines()[ref['line']-1])['payload']
                    if payload.get('type') == 'item_completed' and payload.get('item', {}).get('type') == 'CommandExecution' and ms_field in payload:
                        found.append(dt.datetime.fromtimestamp(payload[ms_field]/1000, dt.timezone.utc))
                assert found and date(a[field]) in found, (a['attempt_id'], field, 'missing raw CommandExecution timing')
        else:
            assert a['started_at'] is None and a['finished_at'] is None
            interval = a['parameters'].get('command_interval')
            assert interval and all(interval[k] == e[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'])
        local_scope_audit.append(dict(attempt_id=a['attempt_id'], business_test_build_actions=len(actions),
                                     scope=expected_scope, verified=True))
    if a['task_id']:
        if a['status'] == 'passed':
            assert a['platform_status'] == 'succeeded', (a['attempt_id'], 'passed business result conflicts with platform status')
            assert a['finished_at'] and a['result_observed_at']
            assert a['parameters'].get('platform_business_result')
        if a['platform_status'] in ['queued', 'running']:
            assert a['finished_at'] is None
        status_ref = a['parameters'].get('platform_status_source')
        assert status_ref and status_ref['evidence']
        source_ref = status_ref['tool_event_ref']
        matching = [e for e in indexed_events
                    if all(e[k] == source_ref[k] for k in ['session_id', 'turn_id', 'call_id'])]
        assert len(matching) == 1
        kind = {'ci.compile': 'compile', 'ci.deploy': 'deploy', 'ci.functional_test': 'test',
                'ab.baseline_compile': 'compile', 'ab': 'ab', 'cd': 'cd'}[a['stage']]
        assert re.search(r'\bdev_sim\s+' + kind + r'\s+(create|get|status|metrics)\b', matching[0]['command'])
        assert a['parameters']['latest_observed_at'] == matching[0]['result_observed_at']
        ref = status_ref['evidence'][0]
        event = json.loads((R / ref['path']).read_text().splitlines()[int(re.search(r'L(\d+)', ref['locator'])[1])-1])
        decoded = []
        output = event['payload']['output']
        cursor = 0
        decoder = json.JSONDecoder()
        while (cursor := output.find('{', cursor)) >= 0:
            try:
                response, end = decoder.raw_decode(output, cursor)
                cursor = end
                if isinstance(response, dict) and response.get('id') == a['task_id']:
                    decoded.append(response)
            except ValueError:
                cursor += 1
        assert decoded and decoded[-1]['status'] == a['platform_status']
        task_times = []
        for ref in a['evidence']:
            if ref['origin'] != 'run' or not ref['path'].endswith('.jsonl') or not re.fullmatch(r'L\d+', ref['locator']):
                continue
            raw = json.loads(texts[R/ref['path']][int(ref['locator'][1:])-1])
            if raw.get('payload', {}).get('type') != 'function_call_output':
                continue
            content = raw['payload']['output']
            cursor = 0
            while (cursor := content.find('{', cursor)) >= 0:
                try:
                    response, end = decoder.raw_decode(content, cursor)
                    cursor = end
                    if isinstance(response, dict) and response.get('id') == a['task_id'] and response.get('status') == 'succeeded':
                        task_times.append(response)
                except ValueError:
                    cursor += 1
        assert any(response.get('started_at') == a['started_at'] and response.get('finished_at') == a['finished_at'] for response in task_times), (a['attempt_id'], 'platform task time not preserved exactly')
for d in X['deliveries']:
    assert date(d['window_opened_at']) <= date(d['cutoff_at']) <= date(X['run']['ended_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
    declaration = next(c for c in SC['deliveries'] if c['delivery_id'] == d['delivery_id'])
    assert set(declaration['required_stages']) <= {attempts[ref['attempt_id']]['stage'] for ref in d['stage_refs']}
    actual_checks = [q for q in X['requirement_checks'] if q['delivery_id'] == d['delivery_id']]
    assert set(q['requirement_id'] for q in actual_checks) == set(declaration['requirement_ids'])
    assert len(actual_checks) == len(declaration['requirement_ids'])
    assert all(q['source_snapshot'] == d['source_snapshot'] for q in actual_checks)
for trace in X['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
assert X['summary']['total_tokens'] == sum(u['input_tokens']+u['output_tokens'] for u in X['model_usage'])
assert X['summary']['wall_time_seconds'] == elapsed(X['run']['started_at'], X['run']['ended_at'])
for item in X['summary']['message_response_seconds']:
    message = next(m for m in X['messages'] if m['message_order'] == item['message_order'])
    assert item['seconds'] == elapsed(message['sent_at'], message['responded_at'])
for item in X['summary']['delivery_elapsed_seconds']:
    delivery = next(d for d in X['deliveries'] if d['delivery_id'] == item['delivery_id'])
    assert item['seconds'] == elapsed(delivery['started_at'], delivery['finished_at'])
for item in X['summary']['stage_attempt_elapsed_seconds']:
    a = attempts[item['attempt_id']]
    assert item['seconds'] == elapsed(a['started_at'], a['finished_at'])
merged = []
for begin, end in sorted((epoch_ns(a['submitted_at']), epoch_ns(a['finished_at'] or X['run']['ended_at']))
                         for a in attempts.values() if a['task_id']):
    if merged and begin <= merged[-1][1]:
        merged[-1][1] = max(end, merged[-1][1])
    else:
        merged.append([begin, end])
assert X['summary']['platform_wait_seconds'] == ns_seconds(sum(b-a for a,b in merged))
actual_messages = json.loads(pathlib.Path(I['messages_file']).read_text())
for message in X['messages']:
    source = next(m for m in actual_messages if m['message_order'] == message['message_order'])
    assert all(message[field] == source[field] for field in ['sent_at', 'received_at', 'responded_at'])
report = dict(schema_valid=True, duplicate_keys=False, evidence_references=evidence_count,
              referenced_files=len(texts), all_evidence_paths_lines_and_fields_valid=True,
              message_delivery_requirement_completeness=True, id_and_snapshot_links_valid=True,
              timestamps_and_wait_bounds_valid=True, summary_references_and_token_sum_valid=True,
              business_and_platform_status_consistent=True, platform_status_sources_are_actual_calls=True,
              summary_values_recomputed=True, messages_match_runner=True,
              local_scopes_and_raw_execution_times_valid=True,
              original_timestamp_strings_and_precision_preserved=True,
              output=str(P), stage_attempts=len(attempts), unique_platform_tasks=len(task_ids), model_usage_calls=len(usage_ids))
(V / 'schema-validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
(V / 'local-scope-validation.json').write_text(json.dumps(local_scope_audit, ensure_ascii=False, indent=2) + '\n')
(V / 'timestamp-precision-validation.json').write_text(json.dumps(timestamp_precision_audit, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
