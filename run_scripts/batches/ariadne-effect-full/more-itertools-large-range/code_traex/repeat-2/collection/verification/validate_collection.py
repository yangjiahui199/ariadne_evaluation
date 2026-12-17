import json
import re
from pathlib import Path
from datetime import datetime
import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent

def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate key: ' + key)
        result[key] = value
    return result

def parse(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))

data = json.loads((HERE / 'candidate.json').read_text(), object_pairs_hook=unique,
                  parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
runner_input = json.loads((RUN / 'collection/collect-input.json').read_text())
runtime_roots = [(RUN / source['path']).resolve() for source in runner_input['sources']]
metadata = json.loads((HERE / 'runner-metadata.json').read_text())
for key in ['run', 'mode_description', 'sources', 'sessions', 'delivery_snapshots']:
    assert metadata[key] == runner_input[key], ('changed runner metadata', key)
assert data['run'] == runner_input['run']
ids = [a['attempt_id'] for a in data['stage_attempts']]
assert len(ids) == len(set(ids))
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
for a in attempts.values():
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert parse(data['run']['started_at']) <= parse(a[key]) <= parse(data['run']['ended_at']), (a['attempt_id'], key)
    for before, after in [('submitted_at', 'started_at'), ('started_at', 'finished_at'), ('finished_at', 'result_observed_at')]:
        if a[before] and a[after]:
            assert parse(a[before]) <= parse(a[after]), (a['attempt_id'], before, after)
for delivery in data['deliveries']:
    assert parse(delivery['cutoff_at']) <= parse(data['run']['ended_at'])
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    wait_ids = [wait['wait_id'] for wait in trace['waits']]
    assert len(wait_ids) == len(set(wait_ids))
    for wait in trace['waits']:
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
usage_ids = [(u['session_id'], u['call_id']) for u in data['model_usage']]
assert len(usage_ids) == len(set(usage_ids))
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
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

walk(data)
for e in refs:
    assert not Path(e['path']).is_absolute(), e
    p = RUN / e['path']
    assert p.exists(), e
    if e['origin'] == 'collector':
        assert e['path'].startswith('collection/verification/'), e
    if e['origin'] == 'run':
        assert any(p.resolve().is_relative_to(root) for root in runtime_roots), ('non-runtime evidence marked as runtime', e)
    for number in re.findall(r'\bL(\d+)', e['locator'] or ''):
        if p.is_file():
            assert int(number) <= len(p.read_text().splitlines()), e
report = {'schema_valid': True, 'unique_ids': True, 'all_references_exist': True,
          'evidence_origins_valid': True, 'runner_metadata_unchanged': True,
          'time_associations_valid': True, 'evidence_references': len(refs),
          'model_usage_records': len(usage_ids), 'stage_attempts': len(ids),
          'requirement_checks': len(data['requirement_checks']),
          'output_bytes': (HERE / 'candidate.json').stat().st_size}
(HERE / 'collection-validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
print(json.dumps({'wall_time_seconds': data['summary']['wall_time_seconds'],
                  'platform_wait_seconds': data['summary']['platform_wait_seconds'],
                  'total_tokens': data['summary']['total_tokens']}, ensure_ascii=False))
