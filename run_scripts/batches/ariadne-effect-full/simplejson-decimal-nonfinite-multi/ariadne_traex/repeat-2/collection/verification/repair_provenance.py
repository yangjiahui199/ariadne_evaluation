"""Repair only the diagnosed evidence paths and recheck the existing collection."""
import collections
import copy
import datetime
import json
from pathlib import Path
import jsonschema

ROOT = Path(__file__).resolve().parents[2]
V = Path(__file__).resolve().parent

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key: ' + key)
        result[key] = value
    return result

def reject_constant(value):
    raise ValueError('Nonfinite JSON constant: ' + value)

def read_json(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)

entry = read_json(ROOT / 'collection/collect-input.json')
archived = read_json(ROOT / 'evidences/collect-input.json')
diagnosis = read_json(ROOT / 'collection/validation-error.json')
assert entry['run'] == archived['run']
assert entry['delivery_snapshots'] == archived['delivery_snapshots']
output = Path(entry['output_file'])
before = read_json(output)
candidate = copy.deepcopy(before)
changes = []

def repair(obj, location='$'):
    if isinstance(obj, dict):
        if all(key in obj for key in ['path', 'locator', 'origin', 'note']):
            if obj['origin'] == 'run' and (ROOT / obj['path']).resolve() == (ROOT / 'collection/collect-input.json').resolve():
                obj['path'] = 'evidences/collect-input.json'
                changes.append(location + '.path')
        for key, value in obj.items():
            repair(value, location + '.' + key)
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            repair(value, f'{location}[{index}]')

repair(candidate)
assert len(changes) == 7
expected = copy.deepcopy(before)
for delivery in expected['deliveries']:
    matches = [e for e in delivery['evidence'] if e['path'] == 'collection/collect-input.json' and e['origin'] == 'run']
    assert len(matches) == 1
    matches[0]['path'] = 'evidences/collect-input.json'
assert candidate == expected, 'Unexpected change outside the seven diagnosed evidence paths'

schema = read_json(ROOT / 'case_snapshot/evaluation/collected.schema.json')
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.validate(candidate)
runtime_roots = [(ROOT / source['path']).resolve() for source in entry['sources']]
verification_root = Path(entry['verification_dir']).resolve()
evidence_count = collections.Counter()

def validate_evidence(obj):
    if isinstance(obj, dict):
        if all(key in obj for key in ['path', 'locator', 'origin', 'note']):
            path = (ROOT / obj['path']).resolve()
            assert path.exists(), obj['path']
            if obj['origin'] == 'run':
                assert any(path.is_relative_to(root) for root in runtime_roots), 'non-runtime evidence marked as runtime: ' + str(path)
            else:
                assert path.is_relative_to(verification_root), 'collector evidence outside verification_dir: ' + str(path)
            evidence_count[obj['origin']] += 1
        for value in obj.values():
            validate_evidence(value)
    elif isinstance(obj, list):
        for value in obj:
            validate_evidence(value)

validate_evidence(candidate)
attempts = {a['attempt_id']: a for a in candidate['stage_attempts']}
assert len(attempts) == len(candidate['stage_attempts'])
deliveries = {d['delivery_id']: d for d in candidate['deliveries']}
assert len(deliveries) == len(candidate['deliveries'])
for delivery in deliveries.values():
    for reference in delivery['stage_refs']:
        assert reference['attempt_id'] in attempts
        if reference['use'] == 'current':
            assert attempts[reference['attempt_id']]['delivery_id'] == delivery['delivery_id']
for trace in candidate['ab_cd_wait_traces']:
    attempt = attempts[trace['attempt_id']]
    assert attempt['task_id'] == trace['task_id'] and attempt['stage'] == trace['stage']
for check in candidate['requirement_checks']:
    assert check['delivery_id'] in deliveries
    assert check['source_snapshot'] == deliveries[check['delivery_id']]['source_snapshot']
usage_keys = [(u['session_id'], u['call_id']) for u in candidate['model_usage']]
assert len(usage_keys) == len(set(usage_keys))

def dt(value):
    return datetime.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

for delivery in deliveries.values():
    opened, snapshot, cutoff = [dt(delivery[key]) for key in ['window_opened_at', 'snapshot_at', 'cutoff_at']]
    if opened and snapshot and cutoff:
        assert opened <= snapshot <= cutoff
    if delivery['finished_at']:
        assert opened <= dt(delivery['finished_at']) <= cutoff
for attempt in attempts.values():
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if attempt[key]:
            assert dt(entry['run']['started_at']) <= dt(attempt[key]) <= dt(entry['run']['ended_at'])
    if attempt['started_at'] and attempt['finished_at']:
        assert dt(attempt['started_at']) <= dt(attempt['finished_at'])
    if attempt['finished_at'] and attempt['result_observed_at']:
        assert dt(attempt['finished_at']) <= dt(attempt['result_observed_at'])

output.write_text(json.dumps(candidate, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
reloaded = read_json(output)
assert reloaded == expected
validator.validate(reloaded)
validate_evidence(reloaded)
report = {
    'output_file': str(output),
    'diagnostic_reason': diagnosis['reason'],
    'corrected_evidence_paths': changes,
    'changed_path_count': len(changes),
    'archived_runner_identity_and_snapshots_match_entry': True,
    'only_diagnosed_evidence_paths_changed': True,
    'schema_valid': True,
    'evidence_paths_exist': True,
    'evidence_origins_match_allowed_roots': True,
    'attempt_ids_unique': True,
    'references_valid': True,
    'time_relations_valid': True,
    'messages': len(candidate['messages']),
    'deliveries': len(candidate['deliveries']),
    'stage_attempts': len(candidate['stage_attempts']),
    'requirement_checks': len(candidate['requirement_checks']),
    'model_usage_records': len(candidate['model_usage']),
}
(V / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
(V / 'provenance-repair.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
