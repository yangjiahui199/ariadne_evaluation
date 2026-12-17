import json
from pathlib import Path
import jsonschema
from collect_helpers import ROOT, VERIFY, INPUT, read, stamp

def no_duplicates(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError('Duplicate JSON key: ' + k)
        result[k] = v
    return result

raw = Path(INPUT['output_file']).read_text()
data = json.loads(raw, object_pairs_hook=no_duplicates,
                  parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema = read('case_snapshot/evaluation/collected.schema.json')
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
errors = [f'{list(e.path)}: {e.message}' for e in validator.iter_errors(data)]
assert not errors, errors
assert data['run'] == INPUT['run']
assert len(data['messages']) == 9
original_messages = read('evidences/messages.json')
for msg, original in zip(data['messages'], original_messages):
    assert all(msg[k] == original[k] for k in ('message_order','sent_at','received_at','responded_at','turn_ended_at'))
    assert stamp(msg['turn_ended_at']) <= stamp(data['run']['ended_at'])
for before, after in zip(data['messages'],data['messages'][1:]):
    assert stamp(before['turn_ended_at']) <= stamp(after['received_at'])
scoring = read('case_snapshot/evaluation/scoring.json')
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in scoring['deliveries']}
expected_checks = {(d['delivery_id'],rid) for d in scoring['deliveries'] for rid in d['requirement_ids']}
assert {(c['delivery_id'],c['requirement_id']) for c in data['requirement_checks']} == expected_checks
ids = [a['attempt_id'] for a in data['stage_attempts']]
assert len(ids) == len(set(ids))
attempt_by_id = {a['attempt_id']:a for a in data['stage_attempts']}
task_ids = [a['task_id'] for a in data['stage_attempts'] if a['task_id']]
assert len(task_ids) == len(set(task_ids)) == 6
for d in data['deliveries']:
    assert stamp(d['window_opened_at']) <= stamp(d['cutoff_at']) <= stamp(data['run']['ended_at'])
    assert stamp(d['snapshot_at']) <= stamp(d['cutoff_at'])
    if d['finished_at']:
        assert stamp(d['window_opened_at']) <= stamp(d['finished_at']) <= stamp(d['cutoff_at'])
    for r in d['stage_refs']:
        a = attempt_by_id[r['attempt_id']]
        if r['use'] == 'current':
            assert a['delivery_id'] == d['delivery_id']
            assert r['reused_at'] is None
        elif r['reused_at']:
            assert stamp(d['window_opened_at']) <= stamp(r['reused_at']) <= stamp(d['cutoff_at'])
for a in data['stage_attempts']:
    for field in ('submitted_at','started_at','finished_at','result_observed_at'):
        if a[field]:
            assert stamp(data['run']['started_at']) <= stamp(a[field]) <= stamp(data['run']['ended_at'])
    if a['task_id']:
        assert stamp(a['submitted_at']) <= stamp(a['started_at']) <= stamp(a['finished_at']) <= stamp(a['result_observed_at'])
for trace in data['ab_cd_wait_traces']:
    a = attempt_by_id[trace['attempt_id']]
    assert (trace['task_id'],trace['stage']) == (a['task_id'],a['stage'])
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for w in trace['waits']:
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
usage_ids = [(u['session_id'],u['call_id']) for u in data['model_usage']]
assert len(usage_ids) == len(set(usage_ids))
assert sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage']) == data['summary']['total_tokens']
assert data['deliveries'][-2]['source_snapshot'] == data['deliveries'][-1]['source_snapshot']
evidence_count = 0
missing = []
def check_paths(value):
    global evidence_count
    if isinstance(value,dict):
        if set(value) == {'path','locator','origin','note'}:
            evidence_count += 1
            p = Path(value['path'])
            if not p.is_absolute():
                p = ROOT / p
            if not p.exists():
                missing.append(str(p))
            if value['origin'] == 'collector':
                assert p.resolve().is_relative_to(VERIFY)
            elif value['origin'] == 'run':
                assert p.resolve().is_relative_to(ROOT / 'evidences'), 'Non-runtime evidence marked as runtime: ' + str(p)
        for v in value.values():
            check_paths(v)
    elif isinstance(value,list):
        for v in value:
            check_paths(v)
check_paths(data)
assert not missing, missing
output = dict(command='python3 -B collection/verification/validate_collection.py', output_file=str(Path(INPUT['output_file']).relative_to(ROOT)),
              schema='case_snapshot/evaluation/collected.schema.json', schema_errors=[],
              checks=['single UTF-8 JSON object; duplicate keys and non-finite values rejected',
                      'run and message timestamps equal runner evidence', 'all deliveries and applicable requirement pairs present',
                      'attempt/task/usage IDs unique; stage references resolve', 'windows, terminal observations and wait bounds consistent',
                      'all evidence files exist; runtime evidence confined to evidences; collector artifacts confined to verification',
                      'T8/T9 source identities match; usage total recomputed'],
              evidence_references=evidence_count, messages=len(data['messages']), deliveries=len(data['deliveries']),
              stage_attempts=len(data['stage_attempts']), model_usage_calls=len(data['model_usage']),
              note='Schema and relational validation only; no scores or completion marker generated.')
(VERIFY/'validation.log').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(output,ensure_ascii=False,indent=2))
