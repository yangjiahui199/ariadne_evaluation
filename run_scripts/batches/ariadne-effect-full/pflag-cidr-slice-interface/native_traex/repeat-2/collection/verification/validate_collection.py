import datetime
import json
import pathlib
import re
import sys

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
sys.path.insert(0, str(V / 'validator-deps'))
from jsonschema import Draft202012Validator, FormatChecker

def unique_object(pairs):
    d = {}
    for k, value in pairs:
        if k in d:
            raise ValueError('Duplicate JSON key: ' + k)
        d[k] = value
    return d

def reject_constant(value):
    raise ValueError('Nonfinite JSON number: ' + value)

def parse(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_object, parse_constant=reject_constant)

inp = parse(B / 'collection/collect-input.json')
schema = parse(B / 'case_snapshot/evaluation/collected.schema.json')
out = parse(pathlib.Path(inp['output_file']))
Draft202012Validator.check_schema(schema)
Draft202012Validator(schema, format_checker=FormatChecker()).validate(out)
assert out['run'] == inp['run']
raw_messages = parse(B / 'evidences/messages.json')
assert len(out['messages']) == len(raw_messages)
for m, raw in zip(out['messages'], raw_messages):
    for field in ['message_order', 'sent_at', 'received_at', 'responded_at']:
        assert m[field] == raw[field]

def dt(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

begin, cutoff = dt(inp['run']['started_at']), dt(inp['run']['ended_at'])
attempts = {a['attempt_id']: a for a in out['stage_attempts']}
assert len(attempts) == len(out['stage_attempts'])
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids) == len(set(task_ids))
for a in attempts.values():
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[field]:
            assert begin <= dt(a[field]) <= cutoff, (a['attempt_id'], field)
    ordered = [dt(a[field]) for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[field]]
    assert ordered == sorted(ordered)
    assert a['delivery_id'] in {d['delivery_id'] for d in out['deliveries']}
    assert a['message_order'] in {m['message_order'] for m in out['messages']}
    if a['task_id']:
        assert a['platform_status'] == 'succeeded'

scoring = parse(B / 'case_snapshot/evaluation/scoring.json')
declared = {d['delivery_id']: d for d in scoring['deliveries']}
assert {d['delivery_id'] for d in out['deliveries']} == set(declared)
for d in out['deliveries']:
    assert d['window_opened_at'] == inp['run']['started_at']
    assert d['cutoff_at'] == inp['run']['ended_at']
    assert d['snapshot_at'] == inp['delivery_snapshots'][0]['snapshot_at']
    assert begin <= dt(d['started_at']) <= dt(d['finished_at']) <= dt(d['snapshot_at']) <= cutoff
    for r in d['stage_refs']:
        assert r['attempt_id'] in attempts
        assert r['use'] == 'current' and r['reused_at'] is None
        assert attempts[r['attempt_id']]['delivery_id'] == d['delivery_id']
    requirements = [c['requirement_id'] for c in out['requirement_checks'] if c['delivery_id'] == d['delivery_id']]
    assert sorted(requirements) == sorted(declared[d['delivery_id']]['requirement_ids'])
    assert all(c['source_snapshot'] == d['source_snapshot'] for c in out['requirement_checks'] if c['delivery_id'] == d['delivery_id'])

wait_ids = set()
for trace in out['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    for w in trace['waits']:
        assert w['wait_id'] not in wait_ids
        wait_ids.add(w['wait_id'])
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None

evidence_count = 0
line_counts = {}
runtime_roots = [(B / source['path']).resolve() for source in inp['sources']]
def walk(x):
    global evidence_count
    if isinstance(x, dict):
        if set(x) == {'path', 'locator', 'origin', 'note'}:
            p = pathlib.Path(x['path'])
            assert not p.is_absolute(), x
            resolved = B / p
            assert resolved.is_file(), x
            if x['origin'] == 'run':
                assert any(resolved.resolve().is_relative_to(root) for root in runtime_roots), ('non-runtime evidence marked as runtime', x)
            if x['origin'] == 'collector':
                assert x['path'].startswith('collection/verification/'), x
            locator = x['locator'] or ''
            line_count = None
            for m in re.finditer(r'\blines? (\d+)(?:-(\d+))?', locator):
                if line_count is None:
                    if resolved not in line_counts:
                        line_counts[resolved] = len(resolved.read_text().splitlines())
                    line_count = line_counts[resolved]
                assert 1 <= int(m.group(1)) <= line_count, x
                if m.group(2):
                    assert int(m.group(1)) <= int(m.group(2)) <= line_count, x
            evidence_count += 1
        for value in x.values():
            walk(value)
    elif isinstance(x, list):
        for value in x:
            walk(value)
walk(out)

sid_call = [(u['session_id'], u['call_id']) for u in out['model_usage']]
assert len(sid_call) == len(set(sid_call))
assert out['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in out['model_usage'])
assert out['summary']['wall_time_seconds'] == (cutoff - begin).total_seconds()
for e in out['summary']['stage_attempt_elapsed_seconds']:
    a = attempts[e['attempt_id']]
    assert e['seconds'] == round((dt(a['finished_at']) - dt(a['started_at'])).total_seconds(), 6)
assert out['completion_interceptions']['coverage'] == 'unknown'
assert not out['completion_interceptions']['events']
assert all(c['method'] != 'unverified' for c in out['requirement_checks'])
print('Parsed one UTF-8 JSON object; duplicate keys and nonfinite numbers rejected.')
print('Draft 2020-12 schema and date-time format validation passed.')
print('Run identity, recorded message times, delivery boundaries, IDs, references, temporal associations, and usage deduplication checked.')
print('All ' + str(evidence_count) + ' evidence references resolve to actual files; numeric line locators checked.')
print('Every runtime evidence reference is within the input-declared runtime source roots; collector evidence remains under verification.')
print('No scores or completion marker written; collector tests remain separate from runtime stages.')
