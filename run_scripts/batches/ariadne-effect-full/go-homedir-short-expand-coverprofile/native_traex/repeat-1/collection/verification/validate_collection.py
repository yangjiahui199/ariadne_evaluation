import hashlib
import json
from pathlib import Path
import re
from datetime import datetime
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
def pairs(items):
    obj = {}
    for key, value in items:
        assert key not in obj, 'duplicate JSON key: ' + key
        obj[key] = value
    return obj
def bad_constant(s):
    raise ValueError('Invalid JSON constant: ' + s)
data = json.loads((V / 'candidate.json').read_text(), object_pairs_hook=pairs, parse_constant=bad_constant)
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
errors = list(validator.iter_errors(data))
assert not errors, [(list(e.absolute_path), e.message) for e in errors]
rules = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
inp = json.loads((B / 'collection/collect-input.json').read_text())
assert data['run'] == inp['run']
def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None
def elapsed(a, z):
    return round((dt(z) - dt(a)).total_seconds(), 9) if a and z else None
start, end = dt(data['run']['started_at']), dt(data['run']['ended_at'])
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(set(tasks)) == len(tasks)
actual_checks = {(c['delivery_id'], c['requirement_id']) for c in data['requirement_checks']}
expected_checks = {(d['delivery_id'], rid) for d in rules['deliveries'] for rid in d['requirement_ids']}
assert actual_checks == expected_checks
assert len(actual_checks) == len(data['requirement_checks'])
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in rules['deliveries']}
for d in data['deliveries']:
    assert d['window_opened_at'] == data['run']['started_at']
    assert d['cutoff_at'] == data['run']['ended_at']
    assert dt(d['snapshot_at']) <= end
    assert d['finished_at'] is None
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id']
        assert ref['use'] == 'current' and ref['reused_at'] is None
for a in attempts.values():
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[field]:
            assert start <= dt(a[field]) <= end, (a['attempt_id'], field)
    if a['finished_at'] and a['started_at']:
        assert dt(a['finished_at']) >= dt(a['started_at'])
    if a['result_observed_at'] and a['finished_at']:
        assert dt(a['result_observed_at']) >= dt(a['finished_at'])
    if a['task_id']:
        assert a['platform_status'] == 'queued'
        assert all(a[field] is None for field in ['artifact_id', 'deployment_id', 'started_at', 'finished_at', 'result_observed_at'])
assert not data['ab_cd_wait_traces']
assert not any(a['stage'] in ['ci.deploy', 'ab', 'cd'] for a in attempts.values())
assert data['completion_interceptions']['coverage'] == 'unknown'
assert data['completion_interceptions']['events'] == []
for m in data['messages']:
    raw = next(x for x in json.loads((B / 'evidences/messages.json').read_text()) if x['message_order'] == m['message_order'])
    assert all(m[k] == raw[k] for k in ['sent_at', 'received_at', 'responded_at'])
summary = data['summary']
assert summary['wall_time_seconds'] == elapsed(data['run']['started_at'], data['run']['ended_at'])
for s in summary['stage_attempt_elapsed_seconds']:
    a = attempts[s['attempt_id']]
    assert s['seconds'] == elapsed(a['started_at'], a['finished_at'])
assert summary['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
keys = [(u['session_id'], u['call_id']) for u in data['model_usage']]
assert len(keys) == len(set(keys)) == 29
assert all(u['usage_scope'] == 'call' for u in data['model_usage'])
evidence_count = 0
def walk(obj):
    global evidence_count
    if isinstance(obj, dict):
        if all(k in obj for k in ['path', 'locator', 'origin', 'note']):
            evidence_count += 1
            p = B / obj['path']
            assert not Path(obj['path']).is_absolute()
            assert p.exists(), obj['path']
            assert p.resolve().is_relative_to(B.resolve()), obj['path']
            if obj['origin'] == 'run':
                assert obj['path'].startswith(('evidences/', 'workspace/')), 'Non-runtime evidence marked as runtime: ' + obj['path']
            if obj['origin'] == 'collector':
                assert obj['path'].startswith('collection/verification/')
            if obj['locator'] and obj['locator'].startswith('line '):
                m = re.fullmatch(r'line (\d+)', obj['locator'])
                if m:
                    assert 1 <= int(m.group(1)) <= len(p.read_text().splitlines()), obj
        for value in obj.values():
            walk(value)
    elif isinstance(obj, list):
        for value in obj:
            walk(value)
walk(data)
originals = json.loads((V / 'originals-before.json').read_text())
assert all(hashlib.sha256((B / p).read_bytes()).hexdigest() == h for p, h in originals.items())
result = {'schema_version': data['schema_version'], 'schema_errors': [], 'duplicate_keys': False,
          'id_references_valid': True, 'requirement_check_set_exact': True, 'message_times_match_runner': True,
          'stage_times_within_run': True, 'evidence_paths_exist': True, 'evidence_origins_within_declared_sources': True, 'evidence_reference_count': evidence_count,
          'token_records_deduplicated': True, 'summary_recomputed': True,
          'original_files_compared': len(originals), 'original_files_unchanged': True,
          'output_sha256': hashlib.sha256((V / 'candidate.json').read_bytes()).hexdigest(),
          'purpose': 'Schema and factual consistency validation only; no scoring or completion marker.'}
(V / 'validation.log').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(result, ensure_ascii=False, indent=2))
