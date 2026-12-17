import json
import sys
from pathlib import Path
from datetime import datetime

V = Path(__file__).resolve().parent
B = V.parent.parent
sys.path.insert(0, str(V / 'test-deps'))
from jsonschema import Draft202012Validator, FormatChecker

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def unique_pairs(pairs):
    obj = {}
    for key, val in pairs:
        if key in obj:
            raise ValueError('duplicate JSON key: ' + key)
        obj[key] = val
    return obj

inp = json.loads((B / 'collection/collect-input.json').read_text())
outfile = Path(inp['output_file'])
j = json.loads(outfile.read_text(), object_pairs_hook=unique_pairs,
               parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
Draft202012Validator(schema, format_checker=FormatChecker()).validate(j)
assert j['run'] == inp['run']
assert len(j['deliveries']) == 1
assert len({a['attempt_id'] for a in j['stage_attempts']}) == len(j['stage_attempts'])
assert len({a['task_id'] for a in j['stage_attempts'] if a['task_id']}) == 6
assert len({(u['session_id'], u['call_id']) for u in j['model_usage']}) == len(j['model_usage'])
attempts = {a['attempt_id']: a for a in j['stage_attempts']}
deliveries = {d['delivery_id']: d for d in j['deliveries']}
assert len(j['requirement_checks']) == 5
assert len({(c['delivery_id'], c['requirement_id']) for c in j['requirement_checks']}) == 5
for d in j['deliveries']:
    assert d['window_opened_at'] == j['run']['started_at']
    assert d['cutoff_at'] == j['run']['ended_at']
    assert dt(d['snapshot_at']) <= dt(d['cutoff_at'])
    assert {r['attempt_id'] for r in d['stage_refs']} == set(attempts)
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
for a in j['stage_attempts']:
    assert a['delivery_id'] in deliveries
    values = [a[t] for t in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[t]]
    assert all(dt(t) <= dt(j['run']['ended_at']) for t in values)
    assert all(dt(x) <= dt(y) for x, y in zip(values, values[1:]))
for trace in j['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert a['task_id'] == trace['task_id'] and a['stage'] == trace['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for w in trace['waits']:
        assert w['started_at'] is None and w['finished_at'] is None
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
for c in j['requirement_checks']:
    assert c['source_snapshot'] == deliveries[c['delivery_id']]['source_snapshot']

evidence_count = 0
def check_evidence(obj):
    global evidence_count
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            path = Path(obj['path'])
            assert not path.is_absolute(), obj
            assert (B / path).exists(), obj
            if obj['origin'] == 'collector':
                assert str(path).startswith('collection/verification/'), obj
            if obj['origin'] == 'run':
                assert (B / path).resolve().is_relative_to((B / 'evidences').resolve()), obj
            evidence_count += 1
        for val in obj.values():
            check_evidence(val)
    elif isinstance(obj, list):
        for val in obj:
            check_evidence(val)
check_evidence(j)
assert j['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in j['model_usage'])
report = '\n'.join([
    'COMMAND: python3 collection/verification/validate_collection.py',
    'OUTPUT_FILE: ' + str(outfile.relative_to(B)),
    'JSON: one UTF-8 object, no duplicate keys or non-finite constants',
    'SCHEMA: collected.schema.json v4, Draft 2020-12, format checking passed',
    'RUN ID/TIMES: exact match to collect-input.json',
    'IDS/REFERENCES: unique attempts, task IDs, per-call usage IDs; all stage refs resolve',
    'TIMES: candidate snapshot and observed results within run; stage temporal order passed',
    'EVIDENCE: all ' + str(evidence_count) + ' referenced paths exist; runtime paths under evidences; collector paths under verification',
    'REQUIREMENTS: exactly five applicable checks tied to the same candidate snapshot',
    'TOKENS: programmatic input + output total matches; no mirror statistics added',
    'No scoring fields or completion marker generated.',
    'EXIT_CODE: 0',
]) + '\n'
(V / 'validation.log').write_text(report)
print(report)
