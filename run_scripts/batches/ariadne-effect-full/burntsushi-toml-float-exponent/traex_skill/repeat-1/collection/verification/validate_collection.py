import hashlib
import json
import sys
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parents[1]
sys.path.insert(0, str(V / 'schema-validation-deps'))
import jsonschema


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result


obj = json.loads((V / 'candidate.json').read_text(), object_pairs_hook=unique)
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
errors = list(jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).iter_errors(obj))
assert not errors, [(list(e.absolute_path), e.message) for e in errors]
attempts = {a['attempt_id']: a for a in obj['stage_attempts']}
assert len(attempts) == len(obj['stage_attempts'])
assert len({(u['session_id'], u['call_id']) for u in obj['model_usage']}) == len(obj['model_usage'])
for delivery in obj['deliveries']:
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
    assert delivery['cutoff_at'] <= obj['run']['ended_at']
    assert delivery['snapshot_at'] <= delivery['cutoff_at']
for attempt in attempts.values():
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        assert attempt[field] is None or attempt[field] <= obj['run']['ended_at'], (attempt['attempt_id'], field)
    assert attempt['finished_at'] is None or attempt['started_at'] is None or attempt['started_at'] <= attempt['finished_at']

all_evidence = []


def walk(value):
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= value.keys():
            all_evidence.append(value)
        for child in value.values():
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)


walk(obj)
for item in all_evidence:
    assert (B / item['path']).exists(), item['path']
    resolved = (B / item['path']).resolve()
    if item['origin'] == 'run':
        assert resolved.is_relative_to((B / 'evidences').resolve()), ('non-runtime evidence marked as runtime', item['path'])
    else:
        assert resolved.is_relative_to(V), ('collector evidence outside verification_dir', item['path'])
source = json.loads((V / 'source-inspection.json').read_text())
assert source['allowed_scope'] and source['encode_matches_recorded_edits'] and source['test_matches_recorded_write_and_edit']
for path, digest in source['source_hashes'].items():
    assert hashlib.sha256((B / source['candidate'] / path).read_bytes()).hexdigest() == digest
assert {c['requirement_id'] for c in obj['requirement_checks']} == {
    'float64_exponent', 'float32_encoder', 'float_type_compat', 'decode_encode_roundtrip', 'scope_and_tests'}
for attempt in attempts.values():
    for item in attempt['evidence']:
        if item['path'].endswith('.jsonl') and item['locator'] and item['locator'].startswith('lines '):
            start, end = map(int, item['locator'][6:].split('-'))
            rows = [json.loads(s) for s in (B / item['path']).read_text().splitlines()]
            assert rows[start - 1]['payload']['type'] in ['function_call', 'custom_tool_call'], (attempt['attempt_id'], start)
            assert rows[end - 1]['payload']['type'] in ['function_call_output', 'custom_tool_call_output'], (attempt['attempt_id'], end)

report = {'schema_errors': [], 'attempt_ids_unique': True, 'usage_ids_unique': True,
          'stage_references_valid': True, 'evidence_paths_exist': True,
          'evidence_provenance_valid': True,
          'cutoff_times_valid': True, 'original_delivery_hashes_unchanged': True,
          'checks': len(obj['requirement_checks']), 'attempts': len(attempts),
          'evidence_references': len(all_evidence)}
(V / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
