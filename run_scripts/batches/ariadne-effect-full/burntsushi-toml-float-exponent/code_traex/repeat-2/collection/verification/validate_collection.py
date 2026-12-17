import json
from pathlib import Path
from datetime import datetime
from jsonschema import Draft202012Validator, FormatChecker

v = Path(__file__).resolve().parent
b = v.parent.parent
schema = json.loads((b/'case_snapshot/evaluation/collected.schema.json').read_text())
def unique_pairs(pairs):
    obj={}
    for k,value in pairs:
        assert k not in obj, f'duplicate JSON key {k}'
        obj[k]=value
    return obj
data = json.loads((v/'candidate.json').read_text(),object_pairs_hook=unique_pairs,
                  parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
collection_input = json.loads((b/'collection/collect-input.json').read_text())
runtime_roots = [(b / source['path']).resolve() for source in collection_input['sources']]
Draft202012Validator.check_schema(schema)
errors = list(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(data))
assert not errors, '\n'.join(str(x) for x in errors)
def timestamp(x):
    return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
begin,end = timestamp(data['run']['started_at']),timestamp(data['run']['ended_at'])
attempts={x['attempt_id']:x for x in data['stage_attempts']}
assert len(attempts)==len(data['stage_attempts'])
tasks={x['task_id']:x for x in attempts.values() if x['task_id']}
assert len(tasks)==sum(x['task_id'] is not None for x in attempts.values())
delivery_ids={x['delivery_id'] for x in data['deliveries']}
scoring=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text())
assert delivery_ids=={x['delivery_id'] for x in scoring['deliveries']}
assert data['run']==json.loads((b/'collection/collect-input.json').read_text())['run']
assert {x['message_order'] for x in data['messages']}=={1}
for delivery in data['deliveries']:
    assert timestamp(delivery['cutoff_at'])<=end
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use']=='current' and ref['reused_at'] is None
    assert delivery['source_snapshot']=='aeeb155e9005beb5865cb119ec34dc018832f3dc6e2c2d80ac7c590b7f2434d7'
for x in attempts.values():
    assert x['delivery_id'] in delivery_ids
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if x[key]:assert begin<=timestamp(x[key])<=end,(x['attempt_id'],key,x[key])
    if x['started_at'] and x['finished_at']:
        assert timestamp(x['started_at'])<=timestamp(x['finished_at'])
    if x['finished_at'] and x['result_observed_at']:
        assert timestamp(x['finished_at'])<=timestamp(x['result_observed_at'])
    if x['stage'] in ['ci.compile','ci.deploy','ci.functional_test','ab','cd']:
        assert x['artifact_id']==data['deliveries'][0]['artifact_id']
for trace in data['ab_cd_wait_traces']:
    x=attempts[trace['attempt_id']]
    assert x['task_id']==trace['task_id'] and x['stage']==trace['stage']
    assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
    for wait in trace['waits']:
        if wait['lower_bound_seconds'] is not None and wait['upper_bound_seconds'] is not None:
            assert wait['lower_bound_seconds']<=wait['upper_bound_seconds']
required={(x['delivery_id'],rid) for x in scoring['deliveries'] for rid in x['requirement_ids']}
assert {(x['delivery_id'],x['requirement_id']) for x in data['requirement_checks']}==required
assert len(data['requirement_checks'])==len(required)
assert len({(u['session_id'],u['call_id']) for u in data['model_usage']})==len(data['model_usage'])
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
assert data['summary']['wall_time_seconds']==(end-begin).total_seconds()
evidence_count=0
def walk(x):
    global evidence_count
    if isinstance(x,list):
        for row in x:walk(row)
    elif isinstance(x,dict):
        if {'path','locator','origin','note'}==set(x):
            path=Path(x['path'])
            assert not path.is_absolute(),x['path']
            resolved=b/path
            assert resolved.exists(),x['path']
            if x['origin']=='collector':
                assert resolved.resolve().is_relative_to(v.resolve()), x['path']
            else:
                assert any(resolved.resolve().is_relative_to(root) for root in runtime_roots), f'non-runtime evidence marked as runtime: {resolved}'
            evidence_count+=1
        else:
            for row in x.values():walk(row)
walk(data)
cd=next(x for x in attempts.values() if x['stage']=='cd')
assert cd['status']==cd['platform_status']=='queued'
assert cd['started_at'] is None and cd['finished_at'] is None
assert data['deliveries'][0]['finished_at'] is None
print('JSON parsed as one object; no duplicate keys or nonfinite values.')
print('Draft 2020-12 Schema and date-time formats: valid.')
print('Run/message identity, deliveries, attempt/task IDs, references, evidence paths and time associations: valid.')
print('Runtime evidence stays within declared run sources; collector evidence stays within verification_dir.')
print(f'{len(attempts)} actual stage attempts; {len(tasks)} unique platform tasks; {len(data["model_usage"])} distinct usage calls; {evidence_count} evidence references.')
print('CD future planned terminal timestamps excluded; no collector verification recorded as runtime CI.')
print('No scores, weights, completion counts or completion marker written.')
