import datetime as dt
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
RUN=HERE.parents[1]
sys.path.insert(0,str(HERE/'validation-lib'))
import jsonschema

def strict_pairs(items):
    result={}
    for key,value in items:
        if key in result:raise ValueError('duplicate key '+key)
        result[key]=value
    return result

def time(s):
    return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

inp=json.loads((RUN/'collection/collect-input.json').read_text())
runtime_roots=[(RUN/Path(s['path'])).resolve() for s in inp['sources']]
runtime_roots.append(Path(inp['workspace']).resolve())
text=Path(inp['output_file']).read_text()
o=json.loads(text,object_pairs_hook=strict_pairs,parse_constant=lambda c:(_ for _ in ()).throw(ValueError(c)))
schema=json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(o)
assert o['run']==inp['run']
expected_messages=json.loads((RUN/'evidences/messages.json').read_text())
assert len(o['messages'])==9
for actual,expected in zip(o['messages'],expected_messages):
    for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:assert actual[k]==expected[k]
for prev,nxt in zip(o['messages'],o['messages'][1:]):
    assert time(prev['turn_ended_at'])<=time(nxt['sent_at'])
rules=json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in o['deliveries']}=={d['delivery_id'] for d in rules['deliveries']}
assert len({d['delivery_id'] for d in o['deliveries']})==len(o['deliveries'])
assert len({a['attempt_id'] for a in o['stage_attempts']})==len(o['stage_attempts'])
attempts={a['attempt_id']:a for a in o['stage_attempts']}
deliveries={d['delivery_id']:d for d in o['deliveries']}
platform=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(platform)==len(set(platform))==6
for d,rule in zip(o['deliveries'],rules['deliveries']):
    turn=rule['message_orders'][0]
    assert d['window_opened_at']==o['messages'][turn-1]['received_at']
    assert d['cutoff_at']==(o['run']['ended_at'] if turn==9 else o['messages'][turn-1]['turn_ended_at'])
    assert time(d['snapshot_at'])<=time(d['cutoff_at'])
    assert d['finished_at'] is None or time(d['finished_at'])<=time(d['cutoff_at'])
    for ref in d['stage_refs']:
        a=attempts[ref['attempt_id']]
        if ref['use']=='current':assert a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
    if d['finished_at']:
        for required in rule['required_stages']:
            assert any(a['stage']==required and a['status']=='passed' and a['source_snapshot']==d['source_snapshot']
                       for a in attempts.values() if a['delivery_id']==d['delivery_id'])
expected={(d['delivery_id'],r) for d in rules['deliveries'] for r in d['requirement_ids']}
checks={(c['delivery_id'],c['requirement_id']) for c in o['requirement_checks']}
assert checks==expected and len(checks)==len(o['requirement_checks'])
for c in o['requirement_checks']:assert c['source_snapshot']==deliveries[c['delivery_id']]['source_snapshot']
for a in attempts.values():
    assert a['delivery_id'] in deliveries
    opened=time(deliveries[a['delivery_id']]['window_opened_at'])
    cutoff=time(deliveries[a['delivery_id']]['cutoff_at'])
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:assert opened<=time(a[key])<=cutoff,(a['attempt_id'],key)
    if a['submitted_at'] and a['started_at']:assert time(a['submitted_at'])<=time(a['started_at'])
    if a['started_at'] and a['finished_at']:assert time(a['started_at'])<=time(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert time(a['finished_at'])<=time(a['result_observed_at'])
for trace in o['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert trace['task_id']==a['task_id'] and trace['stage']==a['stage']
    assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
    for w in trace['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['execution_status']=='completed'
        assert w['started_at'] is None and w['finished_at'] is None
keys=[(u['session_id'],u['call_id']) for u in o['model_usage']]
assert len(keys)==len(set(keys))
assert o['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in o['model_usage'])
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']

evidence_count=0
line_counts={}
def walk(v):
    global evidence_count
    if isinstance(v,list):
        for x in v:walk(x)
    elif isinstance(v,dict):
        if set(['path','locator','origin','note']).issubset(v):
            evidence_count+=1
            path=Path(v['path'])
            absolute=path if path.is_absolute() else RUN/path
            assert absolute.exists(),v
            if v['origin']=='collector':assert absolute.resolve().is_relative_to(HERE.resolve()),v
            if v['origin']=='run':assert any(absolute.resolve().is_relative_to(root) for root in runtime_roots),('non-runtime evidence marked as runtime',v)
            if v['locator'] and re.match(r'^line \d+',v['locator']):
                n=int(re.match(r'^line (\d+)',v['locator']).group(1))
                assert absolute.is_file(),v
                if absolute not in line_counts:line_counts[absolute]=len(absolute.read_text().splitlines())
                assert n<=line_counts[absolute],v
        for x in v.values():walk(x)
walk(o)
print(json.dumps({'schema_validation':'passed','strict_single_object':'passed','id_reference_time_validation':'passed',
                  'evidence_path_validation':'passed','evidence_references':evidence_count,
                  'messages':len(o['messages']),'deliveries':len(o['deliveries']),
                  'stage_attempts':len(attempts),'platform_tasks':len(platform),
                  'requirement_checks':len(checks),'model_usage_records':len(keys)},ensure_ascii=False,indent=2))
