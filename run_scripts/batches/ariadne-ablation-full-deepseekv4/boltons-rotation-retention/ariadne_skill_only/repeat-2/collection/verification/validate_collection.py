import json
import re
from pathlib import Path
from datetime import datetime
from decimal import Decimal
import jsonschema
from inspect_evidence import RECORDS, raw

ROOT=Path(__file__).resolve().parent
RUN=ROOT.parents[1]
entry=json.loads((RUN/'collection/collect-input.json').read_text())
path=Path(entry['output_file'])

def unique_keys(pairs):
    out={}
    for k,v in pairs:
        assert k not in out, 'Duplicate JSON key '+k
        out[k]=v
    return out

c=json.loads(path.read_text(),object_pairs_hook=unique_keys,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
s=json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(c)
refs=[]

def walk(x):
    if isinstance(x,list):
        for v in x:walk(v)
    elif isinstance(x,dict):
        if {'path','locator','origin','note'}<=set(x):refs.append(x)
        else:
            for v in x.values():walk(v)

walk(c)
cache={}

def get_lines(path):
    if path not in cache:cache[path]=(RUN/path).read_text().splitlines()
    return cache[path]

def select(doc,expr):
    vals=[doc]
    for field,index in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\*|\d+)\]',expr[1:]):
        if field:
            assert all(isinstance(v,dict) and field in v for v in vals),(expr,field)
            vals=[v[field] for v in vals]
        elif index=='*':
            vals=[x for v in vals for x in v]
        else:
            vals=[v[int(index)] for v in vals]
    assert vals,expr
    return vals

for e in refs:
    assert e['locator']
    assert e['path']!='collection/tool-events.json'
    lines=get_lines(e['path'])
    for a,b in re.findall(r'L(\d+)(?:-L(\d+))?',e['locator']):
        assert 1<=int(a)<=int(b or a)<=len(lines),(e,len(lines))
    exprs=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[(?:\*|\d+)\])*',e['locator'])
    if exprs:
        line_match=re.match(r'L(\d+)\s*;',e['locator'])
        doc=json.loads(lines[int(line_match.group(1))-1]) if line_match else json.loads('\n'.join(lines))
        for expr in exprs:select(doc,expr)

score=json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
case=json.loads((RUN/'case_snapshot/case.json').read_text())
assert c['run']==entry['run']
assert [m['message_order'] for m in c['messages']]==[m['order'] for m in case['messages']]
assert [d['delivery_id'] for d in c['deliveries']]==[d['delivery_id'] for d in score['deliveries']]
stages={a['attempt_id']:a for a in c['stage_attempts']}
assert len(stages)==len(c['stage_attempts'])
indexed_calls={(r['session_id'],r['turn_id'],r['call_id']):r for r in RECORDS}
local_timing_checks=[]
for a in stages.values():
    if a['task_id'] is not None:
        continue
    ref=a['parameters'].get('tool_event_ref')
    assert ref is not None,a['attempt_id']
    record=indexed_calls[(ref['session_id'],ref['turn_id'],ref['call_id'])]
    submit_refs=record['evidence']['submitted_at']
    assert len(submit_refs)==1
    original=raw(submit_refs[0]['path'],submit_refs[0]['line'])
    assert original['payload']['type']=='function_call'
    assert original['payload']['call_id']==ref['call_id']
    assert a['submitted_at']==original['timestamp']
    if ref['scope']=='command_container':
        assert a['started_at'] is None and a['finished_at'] is None,(a['attempt_id'],'mixed command exact stage timing')
        ci=a['parameters'].get('command_interval')
        assert ci is not None,a['attempt_id']
        assert all(ci.get(k)==record.get(k) for k in ['submitted_at','started_at','finished_at','result_observed_at','command'])
        for field,millis_field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
            sources=record['evidence'].get(field,[])
            assert sources,(a['attempt_id'],field)
            command_events=[raw(q['path'],q['line']) for q in sources]
            assert any(e['payload']['type']=='item_completed' and e['payload']['item']['type']=='CommandExecution'
                       and e['payload']['item']['id']==ref['call_id']
                       and datetime.fromtimestamp(e['payload'][millis_field]/1000).astimezone().timestamp()
                           ==datetime.fromisoformat(ci[field].replace('Z','+00:00')).timestamp()
                       for e in command_events),(a['attempt_id'],field)
        assert a['result_observed_at']==record['result_observed_at']
        for q in record['evidence']['result_observed_at']:
            observed=raw(q['path'],q['line'])
            assert observed['payload']['type']=='function_call_output'
            assert observed['timestamp']==a['result_observed_at']
    elif ref['scope']=='action_sequence':
        sequence=a['parameters'].get('action_sequence')
        assert sequence and all((r['session_id'],r['turn_id'],r['call_id']) in indexed_calls for r in sequence)
    elif ref['scope']=='stage_command':
        args=json.loads(original['payload']['arguments'])
        command=args.get('command','')
        assert not re.search(r'&&|\|\||[;|\n]|\$\(|`',command),(a['attempt_id'],'mixed/complex command classified as stage_command')
    else:
        raise AssertionError((a['attempt_id'],ref['scope']))
    local_timing_checks.append({'attempt_id':a['attempt_id'],'scope':ref['scope'],'started_at':a['started_at'],
                                'finished_at':a['finished_at'],'command_interval_preserved':ref['scope']=='command_container'})
tasks=[a['task_id'] for a in stages.values() if a['task_id']]
assert len(tasks)==len(set(tasks))
usages=[(u['session_id'],u['call_id']) for u in c['model_usage']]
assert len(usages)==len(set(usages))
for d in c['deliveries']:
    assert all(r['attempt_id'] in stages for r in d['stage_refs'])
    req=next(x for x in score['deliveries'] if x['delivery_id']==d['delivery_id'])
    checks=[x for x in c['requirement_checks'] if x['delivery_id']==d['delivery_id']]
    assert sorted(x['requirement_id'] for x in checks)==sorted(req['requirement_ids'])
    assert all(x['source_snapshot']==d['source_snapshot'] for x in checks)
    assert d['cutoff_at']==entry['run']['ended_at'] # this case explicitly declares run_end
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
for t in c['ab_cd_wait_traces']:
    a=stages[t['attempt_id']]
    assert a['task_id']==t['task_id'] and a['stage']==t['stage']
    assert len({w['wait_id'] for w in t['waits']})==len(t['waits'])
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds']

def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00'))
def elapsed(a,b):return None if a is None or b is None else round((dt(b)-dt(a)).total_seconds(),9)
for a in stages.values():
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert dt(c['run']['started_at'])<=dt(a[k])<=dt(c['run']['ended_at'])
    seq=[a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(dt(x)<=dt(y) for x,y in zip(seq,seq[1:])),a['attempt_id']
summ=c['summary']
assert summ['wall_time_seconds']==elapsed(c['run']['started_at'],c['run']['ended_at'])
assert summ['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in c['messages']]
assert summ['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in c['deliveries']]
assert summ['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in c['stage_attempts']]
assert summ['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in c['model_usage'])
def precise_epoch_seconds(value):
    # Parse fractions separately; datetime itself only preserves microseconds.
    base,fraction = (value[:-1].split('.',1)+[''])[:2] if '.' in value else (value[:-1],'')
    stamp=datetime.fromisoformat(base+'+00:00')
    epoch=datetime.fromisoformat('1970-01-01T00:00:00+00:00')
    delta=stamp-epoch
    return Decimal(delta.days*86400+delta.seconds)+Decimal('0.'+(fraction or '0'))

segments=sorted((precise_epoch_seconds(a['submitted_at']),precise_epoch_seconds(a['finished_at'] or c['run']['ended_at'])) for a in stages.values() if a['task_id'])
merged=[]
for start,end in segments:
    if not merged or start>merged[-1][1]:merged.append([start,end])
    else:merged[-1][1]=max(merged[-1][1],end)
expected_wait=sum((b-a for a,b in merged),Decimal(0))
assert Decimal(str(summ['platform_wait_seconds']))==expected_wait

report={
 'output_file':str(path),'schema_version':c['schema_version'],'schema_valid':True,
 'evidence_references_checked':len(refs),'evidence_files_checked':len(cache),
 'line_and_json_locators_valid':True,'run_identity_matches_input':True,
 'all_planned_messages_deliveries_requirements_present':True,
 'attempt_and_task_ids_unique':True,'usage_ids_unique':True,
 'snapshot_and_stage_refs_match':True,'times_within_run_and_ordered':True,
 'summary_independently_recalculated':True,
 'platform_wait_seconds':summ['platform_wait_seconds'],
 'platform_wait_basis':'submitted_at to actual finished_at, interval union, nanosecond precision',
 'local_stage_timing_checked_against_raw_events':local_timing_checks,
 'counts':{'messages':len(c['messages']),'deliveries':len(c['deliveries']),
           'stage_attempts':len(stages),'requirements':len(c['requirement_checks']),
           'platform_tasks':len(tasks),'model_usage_calls':len(usages)},
 'note':'仅校验收集文件及事实关联，不评分、不继续被测任务、不创建完成标志。'
}
(ROOT/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
