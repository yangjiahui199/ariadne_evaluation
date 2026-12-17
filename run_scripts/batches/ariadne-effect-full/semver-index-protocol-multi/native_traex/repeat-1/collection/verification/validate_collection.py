import json
from pathlib import Path
from datetime import datetime
import re
import jsonschema

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
inp = json.loads((ROOT/'collection/collect-input.json').read_text())

def unique_pairs(pairs):
    result={}
    for k,v in pairs:
        if k in result: raise ValueError('Duplicate JSON key: '+k)
        result[k]=v
    return result

obj = json.loads(Path(inp['output_file']).read_text(), object_pairs_hook=unique_pairs,
                 parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Non-finite JSON number: '+x)))
schema=json.loads((ROOT/'case_snapshot/evaluation/collected.schema.json').read_text())
validator=jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker())
errors=[str(e) for e in validator.iter_errors(obj)]
assert not errors, '\n'.join(errors)
assert obj['run']==inp['run']
assert len(obj['messages'])==9
raw_messages=json.loads((ROOT/'evidences/messages.json').read_text())
for m,raw in zip(obj['messages'],raw_messages):
    for key in ['message_order','sent_at','received_at','responded_at','turn_ended_at']: assert m[key]==raw[key]
for a,b in zip(obj['messages'],obj['messages'][1:]): assert a['turn_ended_at']<=b['sent_at']
defs=json.loads((ROOT/'case_snapshot/evaluation/scoring.json').read_text())
assert [d['delivery_id'] for d in obj['deliveries']]==[d['delivery_id'] for d in defs['deliveries']]
attempts={a['attempt_id']:a for a in obj['stage_attempts']}
assert len(attempts)==len(obj['stage_attempts'])
tasks=[a['task_id'] for a in obj['stage_attempts'] if a['task_id']]
assert len(tasks)==len(set(tasks))
deliveries={d['delivery_id']:d for d in obj['deliveries']}
for d in obj['deliveries']:
    for ref in d['stage_refs']:
        a=attempts[ref['attempt_id']]
        if ref['use']=='current':assert a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
for check in obj['requirement_checks']:
    assert check['source_snapshot']==deliveries[check['delivery_id']]['source_snapshot']
    assert check['requirement_id'] in next(d for d in defs['deliveries'] if d['delivery_id']==check['delivery_id'])['requirement_ids']
assert len(obj['requirement_checks'])==sum(len(d['requirement_ids']) for d in defs['deliveries'])
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
for trace in obj['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert a['task_id']==trace['task_id'] and a['stage']==trace['stage']

def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
end=dt(obj['run']['ended_at'])
for a in obj['stage_attempts']:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]: assert dt(a[key])<=end,(a['attempt_id'],key,a[key])
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
    if a['submitted_at'] and a['started_at']:assert dt(a['submitted_at'])<=dt(a['started_at'])
    if a['delivery_id']:
        d=deliveries[a['delivery_id']]
        for key in ['submitted_at','started_at','finished_at','result_observed_at']:
            if a[key]:assert dt(d['window_opened_at'])<=dt(a[key])<=dt(d['cutoff_at']), (a['attempt_id'],key)
for d in obj['deliveries']:
    for key in ['finished_at','snapshot_at']:
        if d[key]:assert dt(d['window_opened_at'])<=dt(d[key])<=dt(d['cutoff_at'])

evidence_count=0
def inspect(value):
    global evidence_count
    if isinstance(value,dict):
        if all(k in value for k in ['path','locator','origin','note']):
            p=Path(value['path'])
            assert not p.is_absolute(),p
            assert (ROOT/p).exists(),p
            if value['origin']=='collector':assert str(p).startswith('collection/verification/')
            if value['origin']=='run':assert str(p).startswith('evidences/'), ('non-runtime evidence marked as runtime', str(p))
            match=re.fullmatch('line (\\d+)',value['locator'] or '')
            if match:assert int(match.group(1))<=sum(1 for _ in (ROOT/p).open())
            evidence_count+=1
        for v in value.values():inspect(v)
    elif isinstance(value,list):
        for v in value:inspect(v)
inspect(obj)
keys=[(u['session_id'],u['call_id']) for u in obj['model_usage']]
assert len(keys)==len(set(keys))
assert obj['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in obj['model_usage'])
assert not any(a['stage']=='cd' for a in obj['stage_attempts'])
assert attempts['t9-ab']['status']=='queued' and attempts['t9-ab']['started_at'] is None and attempts['t9-ab']['finished_at'] is None
log={'schema_valid':True,'run_identity_exact':True,'message_times_exact':True,'delivery_ids_and_requirement_coverage_valid':True,
     'attempt_and_task_ids_unique':True,'stage_and_wait_references_valid':True,'time_relationships_valid':True,
     'evidence_paths_exist':True,'evidence_origins_match_paths':True,'evidence_reference_count':evidence_count,'usage_deduplicated':True,
     'no_scoring_fields':True,'output_file':inp['output_file']}
(HERE/'validation.log').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(log,ensure_ascii=False))
