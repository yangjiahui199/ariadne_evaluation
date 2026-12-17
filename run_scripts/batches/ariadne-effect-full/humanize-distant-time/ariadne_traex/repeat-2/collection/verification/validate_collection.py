import datetime as dt
import hashlib
import json
from pathlib import Path
import re

import jsonschema

V=Path(__file__).resolve().parent
B=V.parent.parent
input_data=json.loads((B/'collection/collect-input.json').read_text())
P=Path(input_data['output_file'])
def reject_duplicates(pairs):
    obj={}
    for k,v in pairs:
        if k in obj:raise ValueError('duplicate key: '+k)
        obj[k]=v
    return obj
data=json.loads(P.read_text(),object_pairs_hook=reject_duplicates,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run']==input_data['run']
def timestamp(t):return dt.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
cutoff=timestamp(data['run']['ended_at'])
attempts={a['attempt_id']:a for a in data['stage_attempts']}
assert len(attempts)==len(data['stage_attempts'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']})==sum(a['task_id'] is not None for a in attempts.values())
for a in attempts.values():
    times=[timestamp(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(t<=cutoff for t in times)
    assert times==sorted(times),(a['attempt_id'],times)
for d in data['deliveries']:
    assert timestamp(d['cutoff_at'])<=cutoff
    for ref in d['stage_refs']:assert ref['attempt_id'] in attempts
    for a in attempts.values():
        if a['stage'] in ['ci.rule_check','ci.unit_test','ci.compile','ci.deploy','ci.functional_test','ab','cd']:
            assert a['source_snapshot']==d['source_snapshot']
for trace in data['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert (trace['task_id'],trace['stage'])==(a['task_id'],a['stage'])
    assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
    for w in trace['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        if w['execution_status']=='completed':assert w['lower_bound_seconds']==w['requested_seconds']
assert len({(u['session_id'],u['call_id']) for u in data['model_usage']})==len(data['model_usage'])
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
ev_count=0;ev_paths=set()
def check_evidence(value):
    global ev_count
    if isinstance(value,dict):
        if set(value)=={'path','locator','origin','note'}:
            p=Path(value['path']);p=p if p.is_absolute() else B/p
            assert p.is_file(),value
            if value['origin']=='run':assert p.resolve().is_relative_to((B/'evidences').resolve()),value
            if value['origin']=='collector':assert p.is_relative_to(V),value
            ev_count+=1;ev_paths.add(value['path'])
            if value['locator'] and value['locator'].startswith('lines '):
                m=re.match(r'lines (\d+),(\d+); call_id=(\S+)',value['locator'])
                if m:
                    lines=p.read_text().splitlines();call=json.loads(lines[int(m[1])-1]);out=json.loads(lines[int(m[2])-1])
                    assert call['payload']['call_id']==m[3]==out['payload']['call_id']
        else:
            for child in value.values():check_evidence(child)
    elif isinstance(value,list):
        for child in value:check_evidence(child)
check_evidence(data)
print('JSON syntax: valid single object; no duplicate keys or non-finite numbers')
print('JSON Schema draft 2020-12 with format checker: passed')
print('Run identity, cutoff, unique attempt/task/call IDs, stage references and timing: passed')
print('Evidence paths, run/collector origins and paired tool locators: passed',ev_count,'references;',len(ev_paths),'files')
print('Requirements:',[(c['requirement_id'],c['status']) for c in data['requirement_checks']])
print('Raw platform attempts:',sum(a['task_id'] is not None for a in attempts.values()))
print('Model call records:',len(data['model_usage']))
print('Candidate SHA256:',hashlib.sha256(P.read_bytes()).hexdigest())
