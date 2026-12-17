"""Validate the collector output and its existing evidence, without running tasks."""
import calendar
import hashlib
import json
import math
import re
from datetime import datetime
from pathlib import Path

import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
cache = {}
checks = []

def unique_object(pairs):
    obj = {}
    for k, v in pairs:
        assert k not in obj, ('duplicate JSON key', k)
        obj[k] = v
    return obj

def read(path):
    path = Path(path)
    if path not in cache:
        cache[path] = path.read_text(encoding='utf-8')
    return cache[path]

def data(path):
    return json.loads(read(path), object_pairs_hook=unique_object,
                      parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))

def ns(value):
    whole, _, frac = value.removesuffix('Z').partition('.')
    assert len(frac) <= 9
    return calendar.timegm(datetime.strptime(whole, '%Y-%m-%dT%H:%M:%S').timetuple()) * 10**9 + int(frac.ljust(9, '0') or '0')

def elapsed(a, b):
    return (ns(b) - ns(a)) / 10**9 if a and b else None

def equal_time(actual, expected):
    assert actual is None if expected is None else actual is not None and abs(actual - expected) < 0.000002, (actual, expected)

def json_locator(obj, loc):
    assert loc.startswith('$'), loc
    values = [obj]
    pos = 1
    while pos < len(loc):
        match = re.match(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[([^]]+)\]', loc[pos:])
        assert match, loc
        out = []
        field, index = match.groups()
        for value in values:
            if field:
                assert isinstance(value, dict) and field in value, loc
                out.append(value[field])
            else:
                assert isinstance(value, list), loc
                if index == '*':
                    out.extend(value)
                elif ':' in index:
                    parts = index.split(':')
                    start, stop = [int(p) if p else None for p in parts]
                    assert stop is None or stop <= len(value), loc
                    out.extend(value[slice(start, stop)])
                else:
                    out.append(value[int(index)])
        values = out
        pos += len(match.group())
    assert values, ('locator resolves to no value', loc)

entry = data(V.parent / 'collect-input.json')
candidate = data(entry['output_file'])
schema = data(B / 'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(candidate)
checks.append('All schema fields, formats, nonfinite values and duplicate JSON keys: passed')
assert candidate['run'] == entry['run']
messages = data(entry['messages_file'])
assert len(candidate['messages']) == len(messages)
for actual, original in zip(candidate['messages'], messages):
    for k in ['message_order', 'sent_at', 'received_at', 'responded_at']:
        assert actual[k] == original[k], k

scoring = data(B / 'case_snapshot/evaluation/scoring.json')
deliveries = {d['delivery_id']: d for d in candidate['deliveries']}
assert len(deliveries) == len(candidate['deliveries']) == len(scoring['deliveries'])
expected_checks = set()
for spec in scoring['deliveries']:
    d = deliveries[spec['delivery_id']]
    assert d['window_opened_at'] == entry['run']['started_at']
    assert d['cutoff_at'] == entry['run']['ended_at']
    original = next(s for s in entry['delivery_snapshots'] if s['delivery_id'] == d['delivery_id'])
    assert d['snapshot_at'] == original['snapshot_at']
    expected_checks.update((d['delivery_id'], rid) for rid in spec['requirement_ids'])
assert expected_checks == {(r['delivery_id'], r['requirement_id']) for r in candidate['requirement_checks']}
assert len(expected_checks) == len(candidate['requirement_checks'])
for requirement in candidate['requirement_checks']:
    assert requirement['source_snapshot'] == deliveries[requirement['delivery_id']]['source_snapshot']
checks.append('Run metadata, every planned message, delivery window and requirement snapshot binding: passed')

attempts = {a['attempt_id']: a for a in candidate['stage_attempts']}
assert len(attempts) == len(candidate['stage_attempts'])
tasks = [a for a in attempts.values() if a['task_id']]
assert len(tasks) == len({a['task_id'] for a in tasks})
for d in deliveries.values():
    for r in d['stage_refs']:
        assert r['attempt_id'] in attempts
        if r['use'] == 'current':
            assert r['reused_at'] is None
            assert attempts[r['attempt_id']]['delivery_id'] == d['delivery_id']
for a in attempts.values():
    assert a['delivery_id'] is None or a['delivery_id'] in deliveries
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert ns(entry['run']['started_at']) <= ns(a[key]) <= ns(entry['run']['ended_at'])
    if a['started_at'] and a['finished_at']:
        assert ns(a['started_at']) <= ns(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert ns(a['finished_at']) <= ns(a['result_observed_at'])
checks.append('Unique attempts/task IDs, all stage references and temporal bounds: passed')

records = data(entry['tool_events_file'])['records']
lookup = {(r['session_id'], r['turn_id'], r['call_id']): r for r in records}
assert len(lookup) == len(records)
for a in tasks:
    ref = a['parameters']['tool_event_ref']
    record = lookup[tuple(ref[k] for k in ['session_id', 'turn_id', 'call_id'])]
    q = record['evidence']['submitted_at'][0]
    event = json.loads(read(B / q['path']).splitlines()[q['line'] - 1])
    assert event['payload']['call_id'] == ref['call_id']
    assert event['timestamp'] == a['submitted_at']
    terminal_found = False
    for evidence in a['evidence']:
        if evidence['origin'] != 'run' or not evidence['path'].endswith('.jsonl'):
            continue
        line = re.fullmatch(r'L(\d+)', evidence['locator'])
        if not line:
            continue
        event = json.loads(read(B / evidence['path']).splitlines()[int(line[1]) - 1])
        if event.get('payload', {}).get('type') == 'function_call_output' and event['timestamp'] == a['result_observed_at']:
            out = event['payload']['output']
            assert a['task_id'] in out
            assert a['finished_at'] in out
            assert a['platform_status'] in out
            terminal_found = True
    assert terminal_found, a['attempt_id']
checks.append('Every platform submission and observed terminal time traced to original JSONL: passed')

for a in attempts.values():
    if a['task_id']:
        continue
    ref = a['parameters'].get('tool_event_ref')
    if not ref or ref['scope'] == 'action_sequence':
        continue
    record = lookup[tuple(ref[k] for k in ['session_id', 'turn_id', 'call_id'])]
    q = record['evidence']['submitted_at'][0]
    event = json.loads(read(B/q['path']).splitlines()[q['line'] - 1])
    arguments = event['payload']['arguments']
    if isinstance(arguments, str):
        arguments = json.loads(arguments)
    command = arguments['command']
    has_pytest = bool(re.search(r'python3\s+-m\s+pytest\b', command))
    has_compile = bool(re.search(r'python3\s+-m\s+compileall\b', command))
    mixed = has_pytest and has_compile
    assert ref['scope'] == ('command_container' if mixed else 'stage_command'), a['attempt_id']
    if ref['scope'] == 'stage_command':
        for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
            assert a[key] == record[key], (a['attempt_id'], key)
    else:
        assert a['started_at'] is None and a['finished_at'] is None, a['attempt_id']
        assert a['parameters']['command_interval'] == {k: record[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}
checks.append('Every local command scope checked against raw business actions; direct command times and mixed intervals: passed')

evidence_count = 0
ref_count = 0
def walk(value):
    global evidence_count, ref_count
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= set(value):
            evidence_count += 1
            path = B / value['path']
            assert path.is_file(), path
            assert value['path'] != 'collection/tool-events.json'
            loc = value['locator']
            assert loc and value['note']
            if value['origin'] == 'run':
                assert value['path'].startswith('evidences/') or value['path'] == 'result.json'
            else:
                assert path.resolve().is_relative_to(V), ('collector evidence outside verification', path)
            for component in [s.strip() for s in loc.split(';')]:
                if component.startswith('L'):
                    match = re.fullmatch(r'L(\d+)(?:-L(\d+))?', component)
                    assert match, component
                    first = int(match[1]); last = int(match[2] or match[1])
                    assert 1 <= first <= last <= len(read(path).splitlines()), (path, component)
                elif component.startswith('$'):
                    json_locator(data(path), component)
                elif component.startswith('seq='):
                    first, last = map(int, component[4:].split('..'))
                    seqs = {json.loads(l)['seq'] for l in read(path).splitlines()}
                    assert set(range(first, last + 1)) <= seqs
                else:
                    raise AssertionError(('unsupported evidence locator', component))
        if {'session_id', 'turn_id', 'call_id', 'scope'} <= set(value):
            ref_count += 1
            assert tuple(value[k] for k in ['session_id', 'turn_id', 'call_id']) in lookup
            assert value['scope'] in ['stage_command', 'command_container', 'action_sequence']
        for v in value.values():
            walk(v)
    elif isinstance(value, list):
        for v in value:
            walk(v)
walk(candidate)
checks.append(f'All {evidence_count} evidence paths/line and JSON locators/origins, {ref_count} tool references: passed')

for trace in candidate['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert a['task_id'] == trace['task_id'] and a['stage'] == trace['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for wait in trace['waits']:
        low, high = wait['lower_bound_seconds'], wait['upper_bound_seconds']
        assert low is None or high is None or low <= high
        assert wait['evidence']
checks.append('All AB/CD wait associations, IDs and bounds: passed')

summary = candidate['summary']
equal_time(summary['wall_time_seconds'], elapsed(candidate['run']['started_at'], candidate['run']['ended_at']))
assert len(summary['message_response_seconds']) == len(candidate['messages'])
for value, m in zip(summary['message_response_seconds'], candidate['messages']):
    assert value['message_order'] == m['message_order']
    equal_time(value['seconds'], elapsed(m['sent_at'], m['responded_at']))
assert len(summary['delivery_elapsed_seconds']) == len(deliveries)
for value in summary['delivery_elapsed_seconds']:
    d = deliveries[value['delivery_id']]
    equal_time(value['seconds'], elapsed(d['started_at'], d['finished_at']))
assert len(summary['stage_attempt_elapsed_seconds']) == len(attempts)
for value in summary['stage_attempt_elapsed_seconds']:
    a = attempts[value['attempt_id']]
    equal_time(value['seconds'], elapsed(a['started_at'], a['finished_at']))
intervals = sorted((ns(a['submitted_at']), ns(a['finished_at'] or candidate['run']['ended_at'])) for a in tasks)
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
expected_wait = sum(end - start for start, end in merged) / 10**9
assert summary['platform_wait_seconds'] == expected_wait
usage = candidate['model_usage']
assert len({(u['session_id'], u['call_id']) for u in usage}) == len(usage)
assert summary['total_tokens'] == sum((u['input_tokens'] or 0) + (u['output_tokens'] or 0) for u in usage)
assert summary['token_usage_complete'] == all(u['covered'] and u['matches'] for u in data(V / 'usage-audit.json'))
checks.append(f'Every summary entry, token deduplication and platform interval union ({expected_wait}s): passed')

audit = data(V / 'snapshot-audit.json')
d = next(iter(deliveries.values()))
snapshot = next(s for s in entry['delivery_snapshots'] if s['delivery_id'] == d['delivery_id'])
for key in ['candidate_source', 'candidate_tests']:
    manifest = audit[key]['manifest']
    root = B / snapshot['path']
    for item in manifest:
        assert hashlib.sha256((root / item['path']).read_bytes()).hexdigest() == item['sha256']
    expected = hashlib.sha256(('dev_sim.snapshot/v1\n' + json.dumps(manifest, ensure_ascii=False, separators=(',', ':'))).encode()).hexdigest()
    assert expected == audit[key]['snapshot_id']
assert audit['candidate_source']['snapshot_id'] == d['source_snapshot']
assert 'OK' in read(V / 'verify.log') and 'EXIT_CODE: 0' in read(V / 'verify.log')
assert any(e['origin'] == 'collector' and (B/e['path']).resolve() == Path(entry['ariadne_execution_file']).resolve() for e in d['evidence'])
checks.append('Archived delivery source/test manifest hashes, saved probe and external Ariadne evidence: passed')

metadata_audit = data(V/'run-metadata-audit.json')
assert metadata_audit['source_file'] == 'collection/collect-input.json'
assert metadata_audit['source_sha256'] == hashlib.sha256((V.parent/'collect-input.json').read_bytes()).hexdigest()
assert metadata_audit['run'] == entry['run']
assert metadata_audit['delivery_snapshots'] == entry['delivery_snapshots']
checks.append('All collector evidence confined to verification; metadata audit equals read-only runner input: passed')

log = '\n'.join(checks) + '\n'
(V / 'repair-validation.log').write_text(log)
print(log)
