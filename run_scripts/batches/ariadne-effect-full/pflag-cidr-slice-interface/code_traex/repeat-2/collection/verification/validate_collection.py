import json
from pathlib import Path
from datetime import datetime
import jsonschema

V = Path(__file__).resolve().parent
ROOT = V.parent.parent

def unique_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result

def reject_constant(value):
    raise ValueError('non-finite JSON value: ' + value)

def time(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

j = json.loads((V/'candidate.json').read_text(), object_pairs_hook=unique_pairs, parse_constant=reject_constant)
schema = json.loads((ROOT/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(j)
attempts = {a['attempt_id']: a for a in j['stage_attempts']}
deliveries = {d['delivery_id']: d for d in j['deliveries']}
assert len(attempts) == len(j['stage_attempts'])
assert len(deliveries) == len(j['deliveries'])
rules = json.loads((ROOT/'case_snapshot/evaluation/scoring.json').read_text())
assert set(deliveries) == {x['delivery_id'] for x in rules['deliveries']}
expected = {(x['delivery_id'], r) for x in rules['deliveries'] for r in x['requirement_ids']}
assert expected == {(x['delivery_id'], x['requirement_id']) for x in j['requirement_checks']}
assert len(expected) == len(j['requirement_checks'])
cutoff = time(j['run']['ended_at'])
for delivery in j['deliveries']:
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert attempts[ref['attempt_id']]['delivery_id'] == delivery['delivery_id']
        assert ref['use'] == 'current' and ref['reused_at'] is None
    assert time(delivery['cutoff_at']) == cutoff
    assert time(delivery['snapshot_at']) <= cutoff
for a in attempts.values():
    assert a['delivery_id'] in deliveries
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert time(a[key]) <= cutoff, (a['attempt_id'], key)
    if a['submitted_at'] and a['started_at']:
        assert time(a['submitted_at']) <= time(a['started_at'])
    if a['started_at'] and a['finished_at']:
        assert time(a['started_at']) <= time(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert time(a['finished_at']) <= time(a['result_observed_at'])
for check in j['requirement_checks']:
    assert check['source_snapshot'] == deliveries[check['delivery_id']]['source_snapshot']
for trace in j['ab_cd_wait_traces']:
    assert trace['attempt_id'] in attempts
    assert attempts[trace['attempt_id']]['task_id'] == trace['task_id']
assert len({(u['session_id'], u['call_id']) for u in j['model_usage']}) == len(j['model_usage'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
assert j['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in j['model_usage'])
origins = {'run': 0, 'collector': 0}

def check_evidence(value):
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            path = Path(value['path'])
            path = path if path.is_absolute() else ROOT/path
            assert path.is_file(), str(path)
            if value['origin'] == 'collector':
                assert path.is_relative_to(V), str(path)
            else:
                assert path.resolve().is_relative_to(ROOT/'evidences'), 'non-runtime evidence marked as runtime: ' + str(path)
            origins[value['origin']] += 1
        for child in value.values():
            check_evidence(child)
    elif isinstance(value, list):
        for child in value:
            check_evidence(child)

check_evidence(j)
report = {
    'schema_valid': True,
    'unique_ids_and_references_valid': True,
    'delivery_requirement_coverage_valid': True,
    'timestamps_checked_before_run_cutoff': True,
    'evidence_paths_exist': True,
    'runtime_evidence_within_archive': True,
    'evidence_reference_count': sum(origins.values()),
    'evidence_origins': origins,
    'output_file': 'collection/verification/candidate.json',
    'note': '仅格式、引用与时点关联校验；不评分，不生成完成标志。',
}
(V/'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print(json.dumps(report, ensure_ascii=False))
