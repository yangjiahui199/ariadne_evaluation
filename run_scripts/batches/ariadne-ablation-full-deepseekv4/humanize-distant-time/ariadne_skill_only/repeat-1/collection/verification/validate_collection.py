import datetime as dt
import json
import re
from pathlib import Path

import jsonschema

from inspect_evidence import BASE, INDEX

HERE=Path(__file__).resolve().parent
inp=json.loads((BASE/'collection/collect-input.json').read_text())
out=Path(inp['output_file'])

def unique_object(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('Duplicate JSON key: '+k)
        d[k]=v
    return d

data=json.loads(out.read_text(),object_pairs_hook=unique_object,
                parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema=json.loads((BASE/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run']==inp['run']
scoring=json.loads((BASE/'case_snapshot/evaluation/scoring.json').read_text())
expected={x['delivery_id']:x for x in scoring['deliveries']}
assert {x['delivery_id'] for x in data['deliveries']}==set(expected)
assert len(data['deliveries'])==len(expected)
assert len({(x['delivery_id'],x['requirement_id']) for x in data['requirement_checks']})==len(data['requirement_checks'])
assert all(x['delivery_id'] in expected for x in data['requirement_checks'])
planned=json.loads((BASE/'case_snapshot/case.json').read_text())['messages']
assert [m['message_order'] for m in data['messages']]==list(range(1,len(planned)+1))
stages={x['attempt_id']:x for x in data['stage_attempts']}
assert len(stages)==len(data['stage_attempts'])
task_ids=[x['task_id'] for x in stages.values() if x['task_id']]
assert len(task_ids)==len(set(task_ids))
for d in data['deliveries']:
    assert {x['requirement_id'] for x in data['requirement_checks'] if x['delivery_id']==d['delivery_id']}==set(expected[d['delivery_id']]['requirement_ids'])
    assert len({r['attempt_id'] for r in d['stage_refs']})==len(d['stage_refs'])
    for r in d['stage_refs']:assert r['attempt_id'] in stages
    for c in data['requirement_checks']:
        if c['delivery_id']==d['delivery_id']:assert c['source_snapshot']==d['source_snapshot']
for t in data['ab_cd_wait_traces']:
    a=stages[t['attempt_id']]
    assert t['task_id']==a['task_id'] and t['stage']==a['stage']
    assert len({w['wait_id'] for w in t['waits']})==len(t['waits'])
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds']
assert len({(x['session_id'],x['call_id']) for x in data['model_usage']})==len(data['model_usage'])

def ts(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((ts(b)-ts(a)).total_seconds(),9) if a and b else None
def direct_test_command(cmd):
    # A single pytest action may have cwd/import setup and a tail output wrapper.
    # Shell separators alone do not prove multiple business stages.
    return len(re.findall(r'\bpython3?\s+-m\s+pytest\b',cmd))==1 and not re.search(
        r'\b(?:dev_sim|sleep)\b|\bcompileall\b|\bgit\s+(?:status|diff|worktree)\b|\bpython3?\s+-c\b',cmd)
lo,hi=ts(data['run']['started_at']),ts(data['run']['ended_at'])
for a in stages.values():
    ordered=[ts(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert ordered==sorted(ordered),(a['attempt_id'],ordered)
    assert all(lo<=x<=hi for x in ordered)
    ref=a['parameters'].get('tool_event_ref')
    if a['task_id'] is None and ref:
        record=next(r for r in INDEX if all(r[k]==ref[k] for k in ['session_id','turn_id','call_id']))
        cmd=a['parameters'].get('command','')
        complex_command=bool(re.search(r'&&|\|\||[;|\n]|\$\(',cmd))
        direct_test=direct_test_command(cmd)
        if ref['scope']=='stage_command':
            assert not complex_command or direct_test,(a['attempt_id'],'multiple business actions labeled stage_command')
            for k in ['submitted_at','started_at','finished_at','result_observed_at']:
                assert a[k]==record[k],(a['attempt_id'],'stage command timing differs from raw event',k)
        if ref['scope']=='command_container':
            assert not direct_test,(a['attempt_id'],'single test action labeled mixed command_container')
            assert a['started_at'] is None and a['finished_at'] is None,(a['attempt_id'],'container timing is not exact stage timing')
            assert a['submitted_at']==record['submitted_at'] and a['result_observed_at']==record['result_observed_at']
            interval=a['parameters']['command_interval']
            for k in ['submitted_at','started_at','finished_at','result_observed_at']:
                assert interval[k]==record[k],(a['attempt_id'],'original command timing not preserved',k)
            assert interval['seconds']==elapsed(record['started_at'],record['finished_at'])
assert data['summary']['wall_time_seconds']==elapsed(data['run']['started_at'],data['run']['ended_at'])
assert data['summary']['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in data['messages']]
assert data['summary']['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in data['deliveries']]
assert data['summary']['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in data['stage_attempts']]
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])

ref_count=0
cache={}
def jsonpath(d,path):
    for key,index in re.findall(r'\.([A-Za-z0-9_]+)|\[(\d+)\]',path[1:]):
        d=d[key] if key else d[int(index)]
    return d

def check_ref(e):
    global ref_count
    assert e['locator'] and e['note']
    p=Path(e['path']);p=p if p.is_absolute() else BASE/p
    p=p.resolve()
    assert p.is_file(),e
    assert 'collection/tool-events.json'!=e['path'],'Navigation index cannot be runtime evidence'
    if e['origin']=='collector':assert p.is_relative_to(HERE.resolve()),('independent evidence outside verification',e)
    if e['origin']=='run':assert p.is_relative_to((BASE/'evidences').resolve()) or p==(BASE/'result.json').resolve(),('runtime evidence outside original archive',e)
    if p not in cache:cache[p]=p.read_text().splitlines()
    lines=cache[p]
    locations=re.findall(r'\bL(\d+)(?:-L?(\d+))?',e['locator'])
    for first,last in locations:assert 1<=int(first)<=int(last or first)<=len(lines),e
    paths=re.findall(r'\$(?:\.[A-Za-z0-9_]+|\[\d+\])*',e['locator'])
    if paths:
        if p.suffix=='.jsonl':
            # Field locators on JSONL are evaluated within the explicitly cited event.
            assert locations,e
            obj=json.loads(lines[int(locations[0][0])-1])
        else:obj=json.loads(p.read_text())
        for path in paths:jsonpath(obj,path)
    ref_count+=1

def walk(v):
    if isinstance(v,dict):
        if {'path','locator','origin','note'}<=set(v):check_ref(v)
        else:
            for x in v.values():walk(x)
    elif isinstance(v,list):
        for x in v:walk(x)
walk(data)

# Confirm independent verification has not changed read-only snapshots or the case baseline.
import hashlib
inspection=json.loads((HERE/'scope-inspection.json').read_text())
for name,key in [('case_snapshot/setups/humanize','baseline_hashes'),('evidences/delivery-snapshots/humanize-distant-time','delivery_hashes')]:
    root=BASE/name
    current={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
    assert current==inspection[key]
log={'output_file':str(out),'schema_version':data['schema_version'],'schema_validation':'passed',
     'reference_validation':'passed','time_and_id_validation':'passed','summary_validation':'passed',
     'readonly_snapshot_validation':'passed','evidence_references_checked':ref_count,
     'messages':len(data['messages']),'deliveries':len(data['deliveries']),
     'stage_attempts':len(stages),'platform_tasks':len(task_ids),'requirement_checks':len(data['requirement_checks']),
     'wait_events':sum(len(t['waits']) for t in data['ab_cd_wait_traces']),
     'model_usage_records':len(data['model_usage']),'note':'Collector validation only; no score and no completion marker created.'}
(HERE/'collection-validation.log').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(log,ensure_ascii=False))
