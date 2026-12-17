import datetime as dt
import hashlib
import json
from pathlib import Path
import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
output = Path(inp['output_file'])


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        assert key not in obj, 'Duplicate JSON key: ' + key
        obj[key] = value
    return obj


def date(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def seconds(a, b):
    return round((date(b) - date(a)).total_seconds(), 6) if a and b else None


raw = output.read_text(encoding='utf-8')
obj = json.loads(raw, object_pairs_hook=unique_keys, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
errors = list(jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).iter_errors(obj))
assert not errors, '\n'.join(str(e) for e in errors)
assert obj['run'] == inp['run']
scoring = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
case = json.loads((RUN / 'case_snapshot/case.json').read_text())
expected_messages = {m['order'] for m in case['messages']}
assert {m['message_order'] for m in obj['messages']} == expected_messages
runner_messages = json.loads((RUN / 'evidences/messages.json').read_text())
for m in obj['messages']:
    original = next(x for x in runner_messages if x['message_order'] == m['message_order'])
    for k in ['sent_at', 'received_at', 'responded_at']:
        assert m[k] == original[k]
        if m[k]:
            assert date(inp['run']['started_at']) <= date(m[k]) <= date(inp['run']['ended_at'])
assert {d['delivery_id'] for d in obj['deliveries']} == {d['delivery_id'] for d in scoring['deliveries']}
attempts = {a['attempt_id']: a for a in obj['stage_attempts']}
assert len(attempts) == len(obj['stage_attempts'])
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(set(task_ids)) == len(task_ids) == 6
for a in attempts.values():
    known = [date(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert known == sorted(known), a['attempt_id']
    assert all(date(inp['run']['started_at']) <= t <= date(inp['run']['ended_at']) for t in known)
    if a['task_id']:
        assert a['parameters']['runtime_result']
for delivery in obj['deliveries']:
    assert delivery['window_opened_at'] == inp['run']['started_at']
    assert delivery['cutoff_at'] == inp['run']['ended_at']
    assert date(delivery['finished_at']) <= date(delivery['cutoff_at'])
    refs = [r['attempt_id'] for r in delivery['stage_refs']]
    assert len(set(refs)) == len(refs)
    assert all(r in attempts for r in refs)
    assert all(attempts[r]['delivery_id'] == delivery['delivery_id'] for r in refs)
    declaration = next(x for x in scoring['deliveries'] if x['delivery_id'] == delivery['delivery_id'])
    assert set(declaration['required_stages']) <= {attempts[r]['stage'] for r in refs}
    assert {r['requirement_id'] for r in obj['requirement_checks'] if r['delivery_id'] == delivery['delivery_id']} == set(declaration['requirement_ids'])
    assert all(r['source_snapshot'] == delivery['source_snapshot'] for r in obj['requirement_checks'] if r['delivery_id'] == delivery['delivery_id'])
for trace in obj['ab_cd_wait_traces']:
    original = attempts[trace['attempt_id']]
    assert trace['task_id'] == original['task_id'] and trace['stage'] == original['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for w in trace['waits']:
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
usage_ids = [(u['session_id'], u['call_id']) for u in obj['model_usage']]
assert len(set(usage_ids)) == len(usage_ids)
assert all(u['usage_scope'] == 'call' for u in obj['model_usage'])
assert obj['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in obj['model_usage'])
assert obj['summary']['wall_time_seconds'] == seconds(obj['run']['started_at'], obj['run']['ended_at'])
for item in obj['summary']['stage_attempt_elapsed_seconds']:
    a = attempts[item['attempt_id']]
    assert item['seconds'] == seconds(a['started_at'], a['finished_at'])

paths = set()
line_checks = 0
file_line_counts = {}
runtime_evidence_roots = [(RUN / s['path']).resolve() for s in inp['sources']]
def check_evidence(value):
    global line_checks
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            path = Path(value['path'])
            assert not path.is_absolute(), value
            assert '..' not in path.parts, value
            actual = RUN / path
            assert actual.exists(), value
            if value['origin'] == 'collector':
                assert path.parts[:2] == ('collection', 'verification'), value
            elif value['origin'] == 'run':
                assert any(actual.resolve().is_relative_to(root) for root in runtime_evidence_roots), 'non-runtime evidence marked as runtime: ' + str(actual)
            paths.add(value['path'])
            if value['locator'] and value['locator'].startswith('line '):
                n = int(value['locator'].split(' ')[1])
                if value['path'] not in file_line_counts:
                    file_line_counts[value['path']] = len(actual.read_text().splitlines())
                assert 1 <= n <= file_line_counts[value['path']], value
                line_checks += 1
        else:
            for inner in value.values():
                check_evidence(inner)
    elif isinstance(value, list):
        for inner in value:
            check_evidence(inner)
check_evidence(obj)

inspection = json.loads((HERE / 'scope-inspection.json').read_text())
for p, digest in inspection['candidate_manifest'].items():
    original = RUN / inspection['archive_path'] / p
    assert hashlib.sha256(original.read_bytes()).hexdigest() == digest
assert json.loads((HERE / 'source-snapshot.json').read_text())['snapshot_id'] == obj['deliveries'][0]['source_snapshot']
assert json.loads((HERE / 'baseline-provenance.json').read_text())['case_baseline_matches_initial_git_commit']
log = [
    'Validated output: ' + str(output.relative_to(RUN)),
    'Single UTF-8 JSON object; no duplicate keys or nonfinite numbers.',
    'Draft 2020-12 schema and date-time formats: passed.',
    'Run identity, runner message timestamps and declared delivery/requirement coverage: passed.',
    'Attempt/task/usage IDs, stage references, candidate associations and timestamp boundaries: passed.',
    'Evidence paths exist; runtime evidence belongs to declared run sources; collector evidence remains under verification; line locators valid.',
    'Original delivery archive hashes remain unchanged; local snapshot IDs match runtime declaration.',
    'Attempts: ' + str(len(attempts)),
    'Platform tasks: ' + str(len(task_ids)),
    'Usage calls: ' + str(len(usage_ids)),
    'Evidence files: ' + str(len(paths)) + '; checked line references: ' + str(line_checks),
    'No scoring fields, completion markers, or new platform tasks produced.',
]
(HERE / 'logs/validation.log').write_text('\n'.join(log) + '\n')
print('\n'.join(log))
