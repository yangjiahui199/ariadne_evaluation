import datetime as dt
import hashlib
import json
import pathlib
import re
import sys

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
sys.path.insert(0, str(V / 'python-deps'))
import jsonschema

def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, f'duplicate JSON key: {key}'
        result[key] = value
    return result

entry = json.loads((R / 'collection/collect-input.json').read_text())
data = json.loads(pathlib.Path(entry['output_file']).read_text(), object_pairs_hook=unique_pairs,
                  parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((R / 'case_snapshot/evaluation/collected.schema.json').read_text())
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.check_schema(schema)
errors = list(validator.iter_errors(data))
assert not errors, '\n'.join(str(error) for error in errors)
assert data['run'] == entry['run']
cutoff = dt.datetime.fromisoformat(data['run']['ended_at'].replace('Z', '+00:00'))
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
deliveries = {d['delivery_id']: d for d in data['deliveries']}
scoring = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
assert set(deliveries) == {d['delivery_id'] for d in scoring['deliveries']}
checks = {(c['delivery_id'], c['requirement_id']) for c in data['requirement_checks']}
assert len(checks) == len(data['requirement_checks'])
assert checks == {(d['delivery_id'], r) for d in scoring['deliveries'] for r in d['requirement_ids']}
for d in data['deliveries']:
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
for a in data['stage_attempts']:
    assert a['delivery_id'] in deliveries
    times = [a[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    parsed = [dt.datetime.fromisoformat(t.replace('Z', '+00:00')) for t in times]
    assert all(t <= cutoff for t in parsed), a['attempt_id']
    assert parsed == sorted(parsed), a['attempt_id']
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])

references = []
def walk(obj):
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            p = pathlib.Path(obj['path'])
            assert not p.is_absolute(), obj['path']
            p = R / p
            assert p.exists(), obj['path']
            assert p.resolve().is_relative_to(R.resolve()), obj['path']
            if obj['origin'] == 'collector':
                assert p.resolve().is_relative_to(V.resolve())
            if obj['origin'] == 'run':
                assert p.resolve().is_relative_to((R / 'evidences').resolve()), 'non-runtime evidence marked as runtime: ' + str(p)
            match = re.fullmatch(r'line (\d+)', obj['locator'] or '')
            if match:
                assert 1 <= int(match[1]) <= len(p.read_text().splitlines()), obj
            references.append(obj)
        for value in obj.values():
            walk(value)
    elif isinstance(obj, list):
        for value in obj:
            walk(value)
walk(data)
audit = json.loads((V / 'extraction-audit.json').read_text())
for relative, digest in audit['source_evidence_sha256'].items():
    assert hashlib.sha256((R / relative).read_bytes()).hexdigest() == digest, f'evidence changed: {relative}'
snapshot = json.loads((V / 'snapshot-audit.json').read_text())
assert snapshot['candidate_source_snapshot'] == deliveries['go-homedir-short-expand-coverprofile']['source_snapshot']
for label in ['full-coverage', 'local-build', 'expand-regression', 'benchmark-probes']:
    assert json.loads((V / (label + '.json')).read_text())['exit_code'] == 0
assert (V / 'collector-coverage.out').read_text().startswith('mode: ')
assert snapshot['fixture_after_verification'] == snapshot['fixture_case_reference']
report = {'json_schema': 'passed', 'duplicate_keys': 'absent', 'ids_and_references': 'passed', 'evidence_origins': 'passed',
          'time_associations': 'passed', 'run_identity': 'passed', 'evidence_paths_checked': len(references),
          'original_evidence_integrity': 'unchanged', 'independent_verification': 'passed',
          'required_requirement_records': len(checks), 'attempt_records': len(attempts),
          'notes': 'Only collection validation; no benchmark score or completion marker is generated.'}
(V / 'validation-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
