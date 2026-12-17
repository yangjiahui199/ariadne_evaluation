import hashlib
import json
from pathlib import Path
from datetime import datetime
import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
spec = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())

def no_duplicates(pairs):
    result = {}
    for k, v in pairs:
        assert k not in result, f'duplicate JSON key: {k}'
        result[k] = v
    return result

def date(x):
    return datetime.fromisoformat(x.replace('Z', '+00:00')) if x else None

out = json.loads(Path(inp['output_file']).read_text(), object_pairs_hook=no_duplicates, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(out)
assert out['run'] == inp['run']
assert [m['message_order'] for m in out['messages']] == list(range(1, 10))
for i, m in enumerate(out['messages']):
    raw = json.loads((RUN / 'evidences/messages.json').read_text())[i]
    assert all(m[k] == raw[k] for k in ['sent_at', 'received_at', 'responded_at', 'turn_ended_at'])
    assert date(m['sent_at']) <= date(m['received_at']) <= date(m['responded_at']) <= date(m['turn_ended_at']) <= date(out['run']['ended_at'])
    if i:
        assert date(out['messages'][i-1]['turn_ended_at']) <= date(m['sent_at'])
attempts = {a['attempt_id']: a for a in out['stage_attempts']}
assert len(attempts) == len(out['stage_attempts'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']}) == sum(a['task_id'] is not None for a in attempts.values())
deliveries = {d['delivery_id']: d for d in out['deliveries']}
assert set(deliveries) == {d['delivery_id'] for d in spec['deliveries']}
for d in spec['deliveries']:
    row = deliveries[d['delivery_id']]
    message = out['messages'][d['message_orders'][0]-1]
    assert row['window_opened_at'] == message['received_at']
    assert row['cutoff_at'] == (out['run']['ended_at'] if d['delivery_id'] == 'final-release' else message['turn_ended_at'])
    if row['finished_at']:
        assert date(row['window_opened_at']) <= date(row['finished_at']) <= date(row['cutoff_at'])
    for ref in row['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert attempts[ref['attempt_id']]['delivery_id'] == row['delivery_id']
        assert ref['use'] == 'current' and ref['reused_at'] is None
for a in attempts.values():
    d = deliveries[a['delivery_id']]
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert date(d['window_opened_at']) <= date(a[key]) <= date(d['cutoff_at']), (a['attempt_id'], key)
    known = [date(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert known == sorted(known), a['attempt_id']
    if a['task_id']:
        assert a['platform_status'] == 'succeeded'
        assert a['source_snapshot'] and a['artifact_id']
checks = {(x['delivery_id'], x['requirement_id']) for x in out['requirement_checks']}
expected = {(d['delivery_id'], r) for d in spec['deliveries'] for r in d['requirement_ids']}
assert checks == expected and len(checks) == len(out['requirement_checks'])
for c in out['requirement_checks']:
    assert c['source_snapshot'] == deliveries[c['delivery_id']]['source_snapshot']
for trace in out['ab_cd_wait_traces']:
    assert trace['attempt_id'] == trace['task_id']
    assert trace['stage'] == attempts[trace['attempt_id']]['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for w in trace['waits']:
        assert 0 <= w['lower_bound_seconds'] <= w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None
assert deliveries['candidate-audit']['source_snapshot'] == deliveries['final-release']['source_snapshot']
usage_ids = {(u['session_id'], u['call_id']) for u in out['model_usage']}
assert len(usage_ids) == len(out['model_usage'])
assert sum(u['input_tokens'] + u['output_tokens'] for u in out['model_usage']) == out['summary']['total_tokens']
evidence_count = 0
line_counts = {}
def inspect(x):
    global evidence_count
    if isinstance(x, dict):
        if set(x) == {'path', 'locator', 'origin', 'note'}:
            evidence_count += 1
            p = Path(x['path'])
            assert (p if p.is_absolute() else RUN / p).is_file(), x['path']
            if x['origin'] == 'collector':
                assert x['path'].startswith('collection/verification/')
            if x['origin'] == 'run':
                resolved = (p if p.is_absolute() else RUN / p).resolve()
                assert resolved.is_relative_to((RUN / 'evidences').resolve()), f'non-runtime evidence marked as runtime: {resolved}'
            if x['path'].endswith('.jsonl') and x['locator'] and x['locator'].startswith('line '):
                n = int(x['locator'].split()[1].rstrip(';'))
                if x['path'] not in line_counts:
                    line_counts[x['path']] = len((RUN / x['path']).read_text().splitlines())
                assert n <= line_counts[x['path']]
        for v in x.values():
            inspect(v)
    elif isinstance(x, list):
        for v in x:
            inspect(v)
inspect(out)
# Recheck raw archive bytes against the independently recorded source manifest.
verification = json.loads((HERE / 'source-verification.json').read_text())
for did in deliveries:
    v = verification[did]
    root = RUN / v['source_path']
    for e in v['manifest']:
        p = root / e['path']
        if e['kind'] == 'file':
            assert hashlib.sha256(p.read_bytes()).hexdigest() == e['sha256']
        else:
            assert p.readlink().as_posix() == e['target']
result = {'output_file': str(Path(inp['output_file']).relative_to(RUN)), 'schema_valid': True, 'duplicate_keys_absent': True, 'id_reference_checks_passed': True, 'runner_message_times_match': True, 'time_window_checks_passed': True, 'evidence_paths_exist': True, 'evidence_reference_count': evidence_count, 'original_source_manifest_still_matches': True}
(HERE / 'validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(result, ensure_ascii=False))
