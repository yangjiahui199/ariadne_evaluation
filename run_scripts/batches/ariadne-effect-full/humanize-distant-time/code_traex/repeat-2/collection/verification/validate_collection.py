import datetime as dt
import json
from pathlib import Path
import re
import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
config = json.loads((RUN / 'collection/collect-input.json').read_text())
def no_duplicates(items):
    result = {}
    for key, value in items:
        assert key not in result, 'duplicate JSON key: ' + key
        result[key] = value
    return result
candidate = json.loads(Path(config['output_file']).read_text(), object_pairs_hook=no_duplicates,
                       parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(candidate)
assert candidate['run'] == config['run']
def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None
run_start, run_end = time(candidate['run']['started_at']), time(candidate['run']['ended_at'])
attempts = {a['attempt_id']: a for a in candidate['stage_attempts']}
assert len(attempts) == len(candidate['stage_attempts'])
deliveries = {d['delivery_id']: d for d in candidate['deliveries']}
assert len(deliveries) == len(candidate['deliveries'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']}) == sum(bool(a['task_id']) for a in attempts.values())
for a in attempts.values():
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[field]:
            assert run_start <= time(a[field]) <= run_end, (a['attempt_id'], field)
    present = [time(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert present == sorted(present), a['attempt_id']
    assert all(e['origin'] == 'run' or e['path'].startswith('collection/verification/') for e in a['evidence'])
for d in deliveries.values():
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id']
    assert run_start <= time(d['window_opened_at']) <= time(d['finished_at']) <= time(d['snapshot_at']) <= time(d['cutoff_at']) <= run_end
for trace in candidate['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for w in trace['waits']:
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
        assert w['execution_status'] == 'completed'
        assert w['started_at'] is None and w['finished_at'] is None
usage_keys = {(u['session_id'], u['call_id']) for u in candidate['model_usage']}
assert len(usage_keys) == len(candidate['model_usage'])
assert candidate['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in candidate['model_usage'])
scoring = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in scoring['deliveries']} == set(deliveries)
expected = {(d['delivery_id'], rid) for d in scoring['deliveries'] for rid in d['requirement_ids']}
actual = {(r['delivery_id'], r['requirement_id']) for r in candidate['requirement_checks']}
assert expected == actual and len(actual) == len(candidate['requirement_checks'])
assert len(candidate['messages']) == len(json.loads((RUN / 'case_snapshot/case.json').read_text())['messages'])
evidence_files = set()
line_counts = {}
def walk(value):
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= value.keys():
            path = Path(value['path'])
            path = path if path.is_absolute() else RUN / path
            assert path.is_file(), value
            resolved = path.resolve()
            if value['origin'] == 'run':
                assert not resolved.is_relative_to((RUN / 'collection').resolve()), ('non-runtime evidence marked as runtime', value)
            else:
                assert resolved.is_relative_to(HERE.resolve()), ('collector evidence outside verification_dir', value)
            evidence_files.add(str(path.relative_to(RUN)))
            line = re.fullmatch(r'line (\d+)', value['locator'] or '')
            if line:
                if path not in line_counts:
                    line_counts[path] = len(path.read_text().splitlines())
                assert 1 <= int(line[1]) <= line_counts[path], value
        for child in value.values():
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)
walk(candidate)
print('JSON parsed: one object; no duplicate keys or non-finite numbers')
print('Draft 2020-12 schema and UTC date-time format: passed')
print('Run identity, planned messages, deliveries and requirement coverage: passed')
print('Unique IDs, stage references, platform task deduplication, chronology and evidence paths/lines: passed')
print('Token total and wait bounds: passed')
print('Runtime/collector evidence origin boundaries: passed')
print('Referenced evidence files:', len(evidence_files))
print('Attempts:', len(attempts), 'Model usage calls:', len(usage_keys))
print('AB/CD waits:', {w['stage']: len(w['waits']) for w in candidate['ab_cd_wait_traces']})
print('Completion coverage:', candidate['completion_interceptions']['coverage'])
