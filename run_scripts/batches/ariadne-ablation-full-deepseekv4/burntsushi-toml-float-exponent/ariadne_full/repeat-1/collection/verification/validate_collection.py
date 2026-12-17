import collections
import datetime as dt
import hashlib
import json
import pathlib
import re
import sys

import jsonschema

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
inp = json.loads((V.parent / 'collect-input.json').read_text())
scoring = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
schema = json.loads((R / 'case_snapshot/evaluation/collected.schema.json').read_text())

def unique_object(pairs):
    d = {}
    for k, v in pairs:
        assert k not in d, 'duplicate JSON key: ' + k
        d[k] = v
    return d

data = json.loads(pathlib.Path(inp['output_file']).read_text(), object_pairs_hook=unique_object,
                  parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
# Run exactly the caller's read-only validation pipeline as well as the
# additional field/locator checks below.  This does not create a success marker.
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as caller_validate
event_index = json.loads((V.parent / 'tool-events.json').read_text())
planned_messages = {x['message_order']: x for x in json.loads((R / 'evidences/messages.json').read_text())}
caller_validate(data, jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()),
                inp['run'], planned_messages, scoring, R, event_index=event_index)
assert data['run'] == inp['run']
runner_excerpt = json.loads((V / 'runner-input-evidence.json').read_text())
assert runner_excerpt['source_path'] == 'collection/collect-input.json'
assert runner_excerpt['source_sha256'] == hashlib.sha256((V.parent / 'collect-input.json').read_bytes()).hexdigest()
assert runner_excerpt['run'] == inp['run']
assert runner_excerpt['delivery_snapshots'] == inp['delivery_snapshots']
runner_messages = json.loads((R / 'evidences/messages.json').read_text())
for message in data['messages']:
    original = next(x for x in runner_messages if x['message_order'] == message['message_order'])
    for key in ['sent_at', 'received_at', 'responded_at']:
        assert message[key] == original.get(key)
assert [x['delivery_id'] for x in data['deliveries']] == [x['delivery_id'] for x in scoring['deliveries']]
assert {x['message_order'] for x in data['messages']} == {m for d in scoring['deliveries'] for m in d['message_orders']}
assert {(x['delivery_id'], x['requirement_id']) for x in data['requirement_checks']} == {
    (d['delivery_id'], req) for d in scoring['deliveries'] for req in d['requirement_ids']}
attempts = {x['attempt_id']: x for x in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
tasks = [x['task_id'] for x in attempts.values() if x['task_id']]
assert len(set(tasks)) == len(tasks)
for d in data['deliveries']:
    for s in d['stage_refs']:
        assert s['attempt_id'] in attempts
    assert any(e['path'] == 'collection/verification/ariadne-execution.json' and e['origin'] == 'collector' for e in d['evidence'])
for t in data['ab_cd_wait_traces']:
    a = attempts[t['attempt_id']]
    assert (a['task_id'], a['stage']) == (t['task_id'], t['stage'])
    assert len({w['wait_id'] for w in t['waits']}) == len(t['waits'])
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds'] <= w['upper_bound_seconds']

def walk(x):
    if isinstance(x, dict):
        if {'path', 'locator', 'origin', 'note'} <= x.keys():
            yield x
        for val in x.values():
            yield from walk(val)
    elif isinstance(x, list):
        for val in x:
            yield from walk(val)

cache = {}
evs = list(walk(data))
for e in evs:
    assert e['locator']
    assert e['path'] != 'collection/tool-events.json'
    p = R / e['path']
    assert p.is_file(), e
    if e['origin'] == 'collector':
        assert p.resolve().is_relative_to(V.resolve()), ('collector evidence outside verification', e)
    if p.resolve().is_relative_to(V.resolve()):
        assert e['origin'] == 'collector', ('independent evidence marked run', e)
    lines = cache.setdefault(str(p), p.read_text().splitlines())
    ranges = list(re.finditer(r'\bL(\d+)(?:-L?(\d+))?', e['locator']))
    for match in ranges:
        lo, hi = int(match[1]), int(match[2] or match[1])
        assert 1 <= lo <= hi <= len(lines), e
    fields = re.findall(r'\$(?:\.[A-Za-z_0-9-]+|\[\d+\])+', e['locator'])
    if fields:
        if p.suffix == '.jsonl':
            assert ranges and len(ranges) == 1 and not ranges[0][2], e
            obj = json.loads(lines[int(ranges[0][1]) - 1])
        else:
            obj = json.loads(p.read_text())
        for field in fields:
            at = obj
            for key, num in re.findall(r'\.([A-Za-z_0-9-]+)|\[(\d+)\]', field):
                at = at[key] if key else at[int(num)]

def elapsed(a, b):
    if a is None or b is None:
        return None
    return round((dt.datetime.fromisoformat(b.replace('Z', '+00:00')) -
                  dt.datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds(), 6)

run = data['run']
assert data['summary']['wall_time_seconds'] == elapsed(run['started_at'], run['ended_at'])
assert data['summary']['total_tokens'] == sum(x['input_tokens'] + x['output_tokens'] for x in data['model_usage'])
assert len({(x['session_id'], x['call_id']) for x in data['model_usage']}) == len(data['model_usage'])
assert {x['message_order'] for x in data['summary']['message_response_seconds']} == {x['message_order'] for x in data['messages']}
assert {x['delivery_id'] for x in data['summary']['delivery_elapsed_seconds']} == {x['delivery_id'] for x in data['deliveries']}
assert {x['attempt_id'] for x in data['summary']['stage_attempt_elapsed_seconds']} == set(attempts)
for item in data['summary']['message_response_seconds']:
    m = next(x for x in data['messages'] if x['message_order'] == item['message_order'])
    assert item['seconds'] == elapsed(m['sent_at'], m['responded_at'])
for item in data['summary']['delivery_elapsed_seconds']:
    d = next(x for x in data['deliveries'] if x['delivery_id'] == item['delivery_id'])
    assert item['seconds'] == elapsed(d['started_at'], d['finished_at'])
    snapshot = next(x for x in inp['delivery_snapshots'] if x['delivery_id'] == d['delivery_id'])
    assert d['snapshot_at'] == snapshot['snapshot_at']
    declaration = next(x for x in scoring['deliveries'] if x['delivery_id'] == d['delivery_id'])
    assert declaration['window_start']['event'] == 'run_start'
    assert declaration['deadline']['event'] == 'run_end'
    assert d['window_opened_at'] == inp['run']['started_at']
    assert d['cutoff_at'] == inp['run']['ended_at']
def instant(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
platform_intervals = sorted((instant(a['submitted_at']), instant(a['finished_at'] or run['ended_at']))
                            for a in attempts.values() if a['task_id'])
merged = []
for lo, hi in platform_intervals:
    if merged and lo <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
    else:
        merged.append((lo, hi))
assert data['summary']['platform_wait_seconds'] == round(sum((hi-lo).total_seconds() for lo, hi in merged), 6)
for item in data['summary']['stage_attempt_elapsed_seconds']:
    a = attempts[item['attempt_id']]
    assert item['seconds'] == elapsed(a['started_at'], a['finished_at'])
for a in attempts.values():
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert dt.datetime.fromisoformat(a[key].replace('Z', '+00:00')) <= dt.datetime.fromisoformat(run['ended_at'].replace('Z', '+00:00'))
    if a['started_at'] and a['finished_at']:
        assert elapsed(a['started_at'], a['finished_at']) >= 0
    if a['finished_at'] and a['result_observed_at']:
        assert elapsed(a['finished_at'], a['result_observed_at']) >= 0

report = [
    'JSON: exactly one object, no duplicate keys or nonfinite numbers.',
    'Schema: draft 2020-12 and date-time formats validated.',
    'Caller validation pipeline passed: operational facts, Completion mode, source evidence, raw Ariadne execution and every local command association/timestamp.',
    'Run identity/status/times: identical to collect-input.json.',
    'All declared message/delivery/requirement records present.',
    f'Attempts: {len(attempts)}; unique platform task IDs: {len(tasks)}.',
    f'Evidence entries: {len(evs)}; every path and locator exists; JSON fields verified.',
    'Every collector evidence file is produced under verification; runner excerpt matches the source hash and values.',
    'All delivery stage references and AB/CD task references valid.',
    'Summary covers every message, delivery and attempt; elapsed values recomputed.',
    f'Model usage: {len(data["model_usage"])} unique session/turn records.',
    'All stage timestamps precede the run cutoff; all finite elapsed intervals nonnegative.',
    'No scoring fields or completion marker created.',
]
(V / 'validation.log').write_text('\n'.join(report) + '\n')
print('\n'.join(report))
