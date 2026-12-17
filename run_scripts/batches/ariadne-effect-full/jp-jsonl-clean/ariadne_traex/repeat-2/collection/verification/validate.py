import collections
import datetime
import json
import pathlib
import sys

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
sys.path.insert(0, str(V/'validation-deps'))
import jsonschema

def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('Duplicate JSON key: '+key)
        obj[key] = value
    return obj

obj = json.load(open(V/'candidate.json'), object_pairs_hook=unique_object)
schema = json.load(open(R/'case_snapshot/evaluation/collected.schema.json'))
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(obj)
references = []
missing = []
def walk(value):
    if isinstance(value, dict):
        if set(value) == {'path','locator','origin','note'}:
            path = pathlib.Path(value['path'])
            if not path.is_absolute():
                path = R/path
            path = path.resolve()
            if value['origin'] == 'run':
                assert not path.is_relative_to((R/'collection').resolve()), 'Non-runtime evidence marked as runtime: '+str(path)
                assert not path.is_relative_to((R/'case_snapshot').resolve()), 'Case configuration marked as runtime: '+str(path)
            else:
                assert path.is_relative_to(V), 'Collector evidence outside verification directory: '+str(path)
            references.append(value['path'])
            if not path.exists():
                missing.append(value['path'])
        for child in value.values():
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)
walk(obj)
attempts = {x['attempt_id']:x for x in obj['stage_attempts']}
assert len(attempts) == len(obj['stage_attempts'])
tasks = [x['task_id'] for x in obj['stage_attempts'] if x['task_id']]
assert len(tasks) == len(set(tasks))
assert len(obj['model_usage']) == len(set((x['session_id'],x['call_id']) for x in obj['model_usage']))
for delivery in obj['deliveries']:
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
for trace in obj['ab_cd_wait_traces']:
    attempt = attempts[trace['attempt_id']]
    assert (trace['task_id'],trace['stage']) == (attempt['task_id'],attempt['stage'])
    for wait in trace['waits']:
        low, high = wait['lower_bound_seconds'], wait['upper_bound_seconds']
        assert low is None or high is None or low <= high
parse = lambda s:datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
cutoff = parse(obj['run']['ended_at'])
for attempt in attempts.values():
    times = [parse(attempt[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if attempt[k]]
    assert all(t <= cutoff for t in times), attempt['attempt_id']
    assert times == sorted(times), attempt['attempt_id']
inp = json.load(open(R/'collection/collect-input.json'))
archived_input = json.load(open(R/'evidences/collect-input.json'))
for field in ['run','delivery_snapshots','sessions']:
    assert inp[field] == archived_input[field], 'Archived entry point mismatch: '+field
assert obj['run'] == inp['run']
actual_messages = json.load(open(inp['messages_file']))
for message, original in zip(obj['messages'], actual_messages):
    for key in ['message_order','sent_at','received_at','responded_at']:
        assert message[key] == original[key]
assert len(obj['messages']) == len(actual_messages)
requirements = json.load(open(R/'case_snapshot/evaluation/scoring.json'))['deliveries'][0]['requirement_ids']
assert set(requirements) == set(x['requirement_id'] for x in obj['requirement_checks'])
assert obj['summary']['total_tokens'] == sum(x['input_tokens']+x['output_tokens'] for x in obj['model_usage'])
assert not missing, missing
report = dict(schema_valid=True, duplicate_keys=False, evidence_references=len(references),
              unique_evidence_paths=len(set(references)), missing_paths=missing,
              attempt_ids_unique=True, task_ids_unique=True, usage_keys_unique=True,
              references_valid=True, time_order_valid=True, runner_times_preserved=True,
              declared_requirements_covered=True, evidence_origins_checked=True,
              archived_entry_fields_match=True)
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
