import hashlib
import json
from pathlib import Path
from datetime import datetime
import jsonschema

HERE = Path(__file__).resolve().parent
BASE = HERE.parent.parent
inp = json.loads((BASE / 'collection/collect-input.json').read_text())

def unique_object(pairs):
    result = {}
    for k, v in pairs:
        assert k not in result, 'duplicate JSON key: ' + k
        result[k] = v
    return result

raw = Path(inp['output_file']).read_text(encoding='utf-8')
data = json.loads(raw, object_pairs_hook=unique_object,
                  parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((BASE / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == inp['run']
source_messages = json.loads((BASE / 'evidences/messages.json').read_text())
planned = json.loads((BASE / 'case_snapshot/case.json').read_text())['messages']
assert {m['message_order'] for m in data['messages']} == {m['order'] for m in planned}
for m in data['messages']:
    original = next(x for x in source_messages if x['message_order'] == m['message_order'])
    assert all(m[k] == original[k] for k in ['sent_at', 'received_at', 'responded_at'])

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

delivery_ids = {d['delivery_id'] for d in data['deliveries']}
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids) == len(set(task_ids))
archived_tasks = {json.loads(p.read_text())['id'] for p in (BASE / 'evidences/dev-sim-data/tasks').rglob('task.json')}
assert set(task_ids) == archived_tasks
for a in attempts.values():
    assert a['delivery_id'] in delivery_ids
    times = [a[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert all(dt(t) <= dt(inp['run']['ended_at']) for t in times)
    assert all(dt(t) >= dt(inp['run']['started_at']) for t in times)
    if a['submitted_at'] and a['started_at']:
        assert dt(a['submitted_at']) <= dt(a['started_at'])
    if a['started_at'] and a['finished_at']:
        assert dt(a['started_at']) <= dt(a['finished_at']) <= dt(a['result_observed_at'])
for d in data['deliveries']:
    assert d['cutoff_at'] == inp['run']['ended_at']
    assert d['window_opened_at'] == inp['run']['started_at']
    assert dt(d['snapshot_at']) <= dt(d['cutoff_at'])
    assert all(ref['attempt_id'] in attempts for ref in d['stage_refs'])
for trace in data['ab_cd_wait_traces']:
    attempt = attempts[trace['attempt_id']]
    assert trace['task_id'] == attempt['task_id'] and trace['stage'] == attempt['stage']
    for w in trace['waits']:
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
        assert w['execution_status'] == 'completed'
        assert w['started_at'] is None and w['finished_at'] is None
        assert w['lower_bound_seconds'] == w['requested_seconds']
rules = json.loads((BASE / 'case_snapshot/evaluation/scoring.json').read_text())
expected_checks = {(d['delivery_id'], rid) for d in rules['deliveries'] for rid in d['requirement_ids']}
assert {(c['delivery_id'], c['requirement_id']) for c in data['requirement_checks']} == expected_checks
assert len(data['requirement_checks']) == len(expected_checks)
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
assert sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage']) == data['summary']['total_tokens']

evidence_count = 0
runtime_roots = [(BASE / src['path']).resolve() for src in inp['sources']]
def inspect(obj):
    global evidence_count
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            assert (BASE / obj['path']).exists(), obj['path']
            if obj['origin'] == 'collector':
                assert obj['path'].startswith('collection/verification/')
            else:
                target = (BASE / obj['path']).resolve()
                assert any(target == root or root in target.parents for root in runtime_roots), \
                    'non-runtime evidence marked as runtime: ' + str(target)
            evidence_count += 1
        for v in obj.values():
            inspect(v)
    elif isinstance(obj, list):
        for v in obj:
            inspect(v)
inspect(data)
scope = json.loads((HERE / 'scope-inspection.json').read_text())
archive = BASE / inp['delivery_snapshots'][0]['path']
assert {str(p.relative_to(archive)) for p in archive.rglob('*') if p.is_file()} == set(scope['candidate_manifest_before_verification'])
assert all(hashlib.sha256((archive / p).read_bytes()).hexdigest() == h
           for p, h in scope['candidate_manifest_before_verification'].items())
assert not any(k in data for k in ['score', 'points', 'metrics'])
log = '\n'.join([
    'Command: python3 validate_collection.py',
    'JSON parse: one UTF-8 object; no duplicate keys or nonfinite constants',
    'Schema: Draft 2020-12 with date-time format checks passed',
    'Run and message times: exact match to runner evidence',
    'Deliveries, requirements, attempts, task deduplication and references: checked',
    'Times and wait bounds: checked; no terminal outcome after cutoff included',
    'Evidence paths checked: ' + str(evidence_count),
    'Evidence origins: all runtime references are inside declared evidence sources',
    'Original archived candidate: file set and hashes unchanged',
    'Collector probes: stored only under collection/verification',
    'No scoring fields or completion marker created',
    'Exit code: 0',
]) + '\n'
(HERE / 'collection-validation.log').write_text(log)
print(log)
