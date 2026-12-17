import datetime
import json
from pathlib import Path
import re
import jsonschema

v = Path(__file__).resolve().parent
entry = json.loads((v.parent / 'collect-input.json').read_text())
b = Path(entry['run_dir'])

def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, ('duplicate key', key)
        result[key] = value
    return result

def reject_constant(value):
    raise ValueError(value)

obj = json.loads(Path(entry['output_file']).read_text(), object_pairs_hook=no_duplicate_keys, parse_constant=reject_constant)
schema = json.loads((Path(entry['case_root']) / 'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(obj)
assert obj['run'] == entry['run']
attempts = obj['stage_attempts']
ids = [a['attempt_id'] for a in attempts]
assert len(ids) == len(set(ids))
by_id = {a['attempt_id']: a for a in attempts}
for d in obj['deliveries']:
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in by_id
for w in obj['ab_cd_wait_traces']:
    a = by_id[w['attempt_id']]
    assert a['task_id'] == w['task_id'] and a['stage'] == w['stage']
    assert len({x['wait_id'] for x in w['waits']}) == len(w['waits'])
    for wait in w['waits']:
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
assert len({(u['session_id'], u['call_id']) for u in obj['model_usage']}) == len(obj['model_usage'])
assert obj['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in obj['model_usage'])

def timestamp(t):
    return datetime.datetime.fromisoformat(t.replace('Z', '+00:00'))

start = timestamp(obj['run']['started_at'])
end = timestamp(obj['run']['ended_at'])
for a in attempts:
    for field in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at'):
        if a[field]:
            assert start <= timestamp(a[field]) <= end, (a['attempt_id'], field)
    times = [timestamp(a[f]) for f in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at') if a[f]]
    assert times == sorted(times), a['attempt_id']
assert obj['deliveries'][0]['cutoff_at'] == obj['run']['ended_at']
assert obj['deliveries'][0]['finished_at'] is None

refs = []
def walk(x):
    if isinstance(x, dict):
        if {'path', 'locator', 'origin', 'note'} <= set(x):
            refs.append(x)
        for value in x.values():
            walk(value)
    elif isinstance(x, list):
        for value in x:
            walk(value)
walk(obj)
line_counts = {}
runtime_roots = [(b / source['path']).resolve() for source in entry['sources']]
for e in refs:
    path = b / e['path']
    assert path.is_file(), e
    if e['locator'] and re.fullmatch(r'L[0-9]+', e['locator']):
        if path not in line_counts:
            line_counts[path] = len(path.read_text().splitlines())
        assert line_counts[path] >= int(e['locator'][1:]), e
    if e['origin'] == 'collector':
        assert e['path'].startswith('collection/verification/'), e
    else:
        assert any(path.resolve().is_relative_to(root) for root in runtime_roots), ('non-runtime evidence marked as runtime', e)
runtime_entry = json.loads((b / 'evidences/collect-input.json').read_text())
assert runtime_entry['run'] == entry['run']
assert runtime_entry['delivery_snapshots'] == entry['delivery_snapshots']
rules = json.loads((Path(entry['case_root']) / 'evaluation/scoring.json').read_text())
assert [d['delivery_id'] for d in obj['deliveries']] == [d['delivery_id'] for d in rules['deliveries']]
assert {c['requirement_id'] for c in obj['requirement_checks']} == set(rules['deliveries'][0]['requirement_ids'])
report = {'schema_validation': 'passed', 'validator': 'jsonschema.Draft202012Validator with FormatChecker',
          'single_json_object_no_duplicates_or_nonfinite_numbers': 'passed', 'run_identity_and_times': 'passed',
          'stage_ids_and_refs': 'passed', 'timing_bounds': 'passed', 'evidence_files_and_line_locators': 'passed',
          'collector_evidence_under_verification_dir': 'passed', 'runtime_evidence_under_declared_sources': 'passed',
          'archived_entry_metadata_matches_collector_input': 'passed', 'requirement_check_coverage': 'passed',
          'token_dedup_and_summary': 'passed', 'stage_attempts': len(ids), 'evidence_references': len(refs),
          'output': str(Path(entry['output_file']).relative_to(b))}
(v / 'validation.log').write_text('COMMAND: python3 collection/verification/validate_collection.py\n' + json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
