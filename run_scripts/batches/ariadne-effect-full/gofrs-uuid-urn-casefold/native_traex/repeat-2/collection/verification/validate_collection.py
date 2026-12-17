import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
RUNTIME_ROOTS = [(RUN / source['path']).resolve() for source in INPUT['sources']]
RUNTIME_ROOTS.append(Path(INPUT['workspace']).resolve())

def no_duplicates(pairs):
    result = {}
    for k, v in pairs:
        assert k not in result, f'Duplicate JSON key: {k}'
        result[k] = v
    return result

def reject_constant(s):
    raise ValueError(s)

DATA = json.loads(Path(INPUT['output_file']).read_text(), object_pairs_hook=no_duplicates,
                  parse_constant=reject_constant)
SCHEMA = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(SCHEMA, format_checker=jsonschema.FormatChecker()).validate(DATA)
assert DATA['run'] == INPUT['run']

def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))

start, end = map(time, (DATA['run']['started_at'], DATA['run']['ended_at']))
attempts = {a['attempt_id']: a for a in DATA['stage_attempts']}
deliveries = {d['delivery_id']: d for d in DATA['deliveries']}
assert len(attempts) == len(DATA['stage_attempts'])
assert len(deliveries) == len(DATA['deliveries'])
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids) == len(set(task_ids)) == 6
assert set(task_ids) == {json.loads(p.read_text())['id']
                         for p in (RUN / 'evidences/dev-sim-data/tasks').rglob('task.json')}

for a in attempts.values():
    assert a['delivery_id'] in deliveries
    known = [time(a[k]) for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at') if a[k]]
    assert all(start <= x <= end for x in known)
    assert known == sorted(known), a['attempt_id']
    if a['status'] == 'passed':
        assert a['evidence']
    if a['task_id']:
        assert a['platform_status'] == 'succeeded'
        assert a['result_observed_at'] and a['finished_at']

for d in deliveries.values():
    assert d['window_opened_at'] == DATA['run']['started_at']
    assert d['cutoff_at'] == DATA['run']['ended_at']
    assert time(d['started_at']) <= time(d['finished_at']) <= time(d['cutoff_at'])
    assert d['snapshot_at'] == INPUT['delivery_snapshots'][0]['snapshot_at']
    assert time(d['snapshot_at']) <= end
    assert {r['attempt_id'] for r in d['stage_refs']} == set(attempts)
    assert all(r['use'] == 'current' and r['reused_at'] is None for r in d['stage_refs'])

requirements = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids']
assert sorted(c['requirement_id'] for c in DATA['requirement_checks']) == sorted(requirements)
assert all(c['source_snapshot'] == deliveries[c['delivery_id']]['source_snapshot'] for c in DATA['requirement_checks'])

wait_ids = set()
for trace in DATA['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    for w in trace['waits']:
        assert w['wait_id'] not in wait_ids
        wait_ids.add(w['wait_id'])
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
        assert w['execution_status'] == 'completed'

usage_keys = [(u['session_id'], u['call_id']) for u in DATA['model_usage']]
assert len(usage_keys) == len(set(usage_keys)) == 280
assert DATA['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in DATA['model_usage'])
assert DATA['completion_interceptions']['coverage'] == 'unknown'

evidence_count = 0
def evidence_scan(x):
    global evidence_count
    if isinstance(x, dict):
        if {'path', 'locator', 'origin', 'note'} <= x.keys():
            p = Path(x['path'])
            resolved = p if p.is_absolute() else RUN / p
            assert resolved.is_file(), x['path']
            if x['origin'] == 'collector':
                assert resolved.is_relative_to(HERE)
            else:
                assert any(resolved.resolve().is_relative_to(root) for root in RUNTIME_ROOTS), (
                    'Non-runtime evidence marked as runtime: ' + str(resolved))
            if x['origin'] == 'run' and resolved == RUN / INPUT['sessions'][0]['path']:
                match = re.match(r'line (\d+); ordinal (\d+)', x['locator'])
                assert match
                line, ordinal = map(int, match.groups())
                rows = session_rows
                assert 1 <= line <= len(rows) and rows[line-1]['ordinal'] == ordinal
                assert time(rows[line-1]['timestamp']) <= end
            evidence_count += 1
        for v in x.values():
            evidence_scan(v)
    elif isinstance(x, list):
        for v in x:
            evidence_scan(v)

session_rows = [json.loads(line) for line in (RUN / INPUT['sessions'][0]['path']).read_text().splitlines()]
evidence_scan(DATA)

scope = json.loads((HERE / 'logs/scope-inspection.json').read_text())
for name, digest in scope['candidate_sha256'].items():
    p = RUN / INPUT['delivery_snapshots'][0]['path'] / name
    assert hashlib.sha256(p.read_bytes()).hexdigest() == digest
for name, digest in scope['baseline_sha256'].items():
    p = RUN / 'case_snapshot/setups/uuid' / name
    assert hashlib.sha256(p.read_bytes()).hexdigest() == digest

print('Schema Draft 2020-12, date-time formats, duplicate keys, finite values: passed')
print('Run identity, delivery/check/attempt IDs, unique task IDs and references: passed')
print('All run times and run session evidence precede cutoff: passed')
print('All evidence paths and collector origins resolve correctly: passed')
print('Original case baseline and archived delivery remain byte-for-byte unchanged: passed')
print(f'Validated {len(attempts)} stage attempts, {len(wait_ids)} AB/CD waits, 280 usage records, {evidence_count} evidence references')
