import json
import sys
from pathlib import Path
from datetime import datetime
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
target = V / 'candidate.json'


def unique_keys(pairs):
    d = {}
    for k, v in pairs:
        assert k not in d, 'duplicate JSON key: ' + k
        d[k] = v
    return d


def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00'))


j = json.loads(target.read_text(), object_pairs_hook=unique_keys,
               parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
s = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(s, format_checker=jsonschema.FormatChecker()).validate(j)
inp = json.loads((B / 'collection/collect-input.json').read_text())
assert j['run'] == inp['run']
rules = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in j['deliveries']} == {d['delivery_id'] for d in rules['deliveries']}
a = {x['attempt_id']: x for x in j['stage_attempts']}
assert len(a) == len(j['stage_attempts'])
tids = [x['task_id'] for x in a.values() if x['task_id']]
assert len(tids) == len(set(tids))
assert len({(u['session_id'], u['call_id']) for u in j['model_usage']}) == len(j['model_usage'])
for d in j['deliveries']:
    assert dt(d['cutoff_at']) <= dt(j['run']['ended_at'])
    assert d['finished_at'] is None or dt(d['finished_at']) <= dt(d['cutoff_at'])
    for r in d['stage_refs']:
        assert r['attempt_id'] in a
        assert r['use'] == 'current' and r['reused_at'] is None
for rule in rules['deliveries']:
    assert {x['requirement_id'] for x in j['requirement_checks'] if x['delivery_id'] == rule['delivery_id']} == set(rule['requirement_ids'])
for x in a.values():
    for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at'):
        assert x[k] is None or dt(x[k]) <= dt(j['run']['ended_at']), (x['attempt_id'], k)
    known = [dt(x[k]) for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at') if x[k]]
    assert known == sorted(known), x['attempt_id']
for trace in j['ab_cd_wait_traces']:
    x = a[trace['attempt_id']]
    assert trace['task_id'] == x['task_id'] and trace['stage'] == x['stage']
    for w in trace['waits']:
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])

evidence_count = 0


def check_paths(obj):
    global evidence_count
    if isinstance(obj, dict):
        if {'path', 'locator', 'origin', 'note'} <= obj.keys():
            p = Path(obj['path'])
            assert not p.is_absolute(), obj
            assert (B / p).is_file(), obj
            if obj['origin'] == 'collector':
                assert p.parts[:2] == ('collection', 'verification'), obj
            evidence_count += 1
        for v in obj.values():
            check_paths(v)
    elif isinstance(obj, list):
        for v in obj:
            check_paths(v)


check_paths(j)
assert j['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in j['model_usage'])
fp = json.loads((V / 'environment-fingerprint-check.json').read_text())
assert fp['matches_recorded_before'] and fp['matches_recorded_after']
assert fp['fingerprint_sha256'] == j['environment_recovery']['original_environment']['after_sha256']
# Invoke the caller's read-only validator functions, not its collection main.
# This validates the candidate without generating a completion marker.
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate, make_validator
recorded_messages = json.loads(Path(inp['messages_file']).read_text())
validate(j, make_validator(s), inp['run'],
         {m['message_order']: m for m in recorded_messages}, rules, B)
print('JSON syntax, duplicate-key detection and collected.schema.json: passed')
print('Caller collection semantic validator (including runtime recovery evidence): passed')
print('Runner identity, delivery requirements, IDs, task deduplication and references: passed')
print('UTC times, cutoff boundaries, wait bounds and token totals: passed')
print(f'All {evidence_count} evidence references point to existing files; collector files are under verification')
print('Isolated environment fingerprint matches recorded before and after values')
print(f'Collected {len(a)} attempts, {len(j["model_usage"])} model calls and {sum(len(t["waits"]) for t in j["ab_cd_wait_traces"])} AB/CD waits')
