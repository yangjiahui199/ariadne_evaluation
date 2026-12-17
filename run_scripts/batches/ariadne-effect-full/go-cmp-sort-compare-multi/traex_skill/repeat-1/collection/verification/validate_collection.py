import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

V = Path(__file__).resolve().parent
R = V.parent.parent
sys.path.insert(0, str(V / '.validation-deps'))
import jsonschema

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate key: ' + key)
        result[key] = value
    return result

x = json.loads((V / 'candidate.json').read_text(), object_pairs_hook=unique_object)
schema = json.loads((R / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(x)
attempts = {a['attempt_id']: a for a in x['stage_attempts']}
deliveries = {d['delivery_id']: d for d in x['deliveries']}
assert len(attempts) == len(x['stage_attempts'])
assert len(deliveries) == 7 and len(x['messages']) == 9
assert len({(u['session_id'], u['call_id']) for u in x['model_usage']}) == len(x['model_usage'])
assert all(u['message_order'] is not None for u in x['model_usage'])

def time(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

for d in deliveries.values():
    for ref in d['stage_refs']:
        a = attempts[ref['attempt_id']]
        assert ref['use'] == 'current' and a['delivery_id'] == d['delivery_id']
    for key in ('snapshot_at', 'finished_at'):
        assert not d[key] or time(d[key]) <= time(d['cutoff_at'])
for a in attempts.values():
    for key in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at'):
        assert not a[key] or time(a[key]) <= time(x['run']['ended_at'])
    assert not a['started_at'] or not a['finished_at'] or time(a['started_at']) <= time(a['finished_at'])
for check in x['requirement_checks']:
    assert check['source_snapshot'] == deliveries[check['delivery_id']]['source_snapshot']
assert deliveries['candidate-audit']['source_snapshot'] == deliveries['final-release']['source_snapshot']
for previous, following in zip(x['messages'], x['messages'][1:]):
    assert time(previous['turn_ended_at']) <= time(following['sent_at'])

refs = []
def walk(value):
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= value.keys():
            refs.append(value)
        for v in value.values():
            walk(v)
    elif isinstance(value, list):
        for v in value:
            walk(v)
walk(x)
for e in refs:
    p = Path(e['path'])
    p = p if p.is_absolute() else R / p
    assert p.exists(), e
    if e['origin'] == 'collector':
        assert e['path'].startswith('collection/verification/'), e
    if e['origin'] == 'run':
        assert p.resolve().is_relative_to((R / 'evidences').resolve()), e
    if e['path'].endswith('.jsonl') and e['locator'] and re.fullmatch(r'line \d+', e['locator']):
        assert 0 < int(e['locator'].split()[1]) <= len(p.read_text().splitlines()), e

inspection = json.loads((V / 'source_inspection.json').read_text())
for d in inspection['deliveries'].values():
    root = R / d['path']
    for relative, original_hash in d['scoped_manifest'].items():
        assert hashlib.sha256((root / relative).read_bytes()).hexdigest() == original_hash
assert inspection['comparisons']['t8_t9_scoped_identical']
assert not x['ab_cd_wait_traces']
assert deliveries['final-release']['finished_at'] is None
assert x['completion_interceptions']['coverage'] == 'unknown'
assert sum(u['input_tokens'] + u['output_tokens'] for u in x['model_usage']) == x['summary']['total_tokens']

report = {'schema_validation': 'passed', 'duplicate_keys': 'none', 'id_reference_checks': 'passed',
          'evidence_references_checked': len(refs), 'chronology_checks': 'passed',
          'archived_source_manifests_unchanged': True, 'requirements': len(x['requirement_checks']),
          'stage_attempts': len(attempts), 'model_usage_records': len(x['model_usage'])}
(V / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
