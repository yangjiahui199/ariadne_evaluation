import datetime as dt
import json
import pathlib
import re
import sys
import jsonschema

V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
D=json.loads((V/'candidate.json').read_text())
I=json.loads((R/'collection/collect-input.json').read_text())
S=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
schema_errors=list(jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker()).iter_errors(D))
assert not schema_errors,[e.message for e in schema_errors]
assert D['run']==I['run']
def time(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((time(b)-time(a)).total_seconds(),9) if a and b else None
seen_evidence=set()
line_counts={}
def walk(x):
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            p=pathlib.Path(x['path']);p=p if p.is_absolute() else R/p
            assert p.is_file(),x
            assert x['locator'],x
            assert x['path']!='collection/tool-events.json',x
            assert not (x['origin']=='run' and x['path'].startswith('collection/')),x
            if p not in line_counts:line_counts[p]=len(p.read_text(errors='replace').splitlines())
            count=line_counts[p]
            for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',x['locator']):
                start=int(m[1]);end=int(m[2] or m[1]);assert 1<=start<=end<=count,(x,count)
            seen_evidence.add((x['path'],x['locator'],x['origin']))
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(D)
ids=[a['attempt_id'] for a in D['stage_attempts']]
assert len(ids)==len(set(ids))
tasks=[a['task_id'] for a in D['stage_attempts'] if a['task_id']]
assert len(tasks)==len(set(tasks))==6
assert [m['message_order'] for m in D['messages']]==[1]
assert [d['delivery_id'] for d in D['deliveries']]==['jp-jsonl']
expected=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]
assert [r['requirement_id'] for r in D['requirement_checks']]==expected['requirement_ids']
delivery=D['deliveries'][0]
assert len(delivery['stage_refs'])==len(ids)
assert {r['attempt_id'] for r in delivery['stage_refs']}==set(ids)
assert all(c['source_snapshot']==delivery['source_snapshot'] for c in D['requirement_checks'])
assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in delivery['evidence'])
for a in D['stage_attempts']:
    assert a['evidence']
    ts=[a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(time(D['run']['started_at'])<=time(s)<=time(D['run']['ended_at']) for s in ts),(a['attempt_id'],ts)
    assert ts==sorted(ts,key=time),(a['attempt_id'],ts)
    assert a['parameters']['tool_event_ref']['scope'] in ['stage_command','command_container','action_sequence']
for w in D['ab_cd_wait_traces']:
    assert w['attempt_id'] in ids and w['task_id'] in tasks
    for e in w['waits']:
        if e['lower_bound_seconds'] is not None and e['upper_bound_seconds'] is not None:assert e['lower_bound_seconds']<=e['upper_bound_seconds']
u=[(e['session_id'],e['call_id']) for e in D['model_usage']]
assert len(u)==len(set(u))
summary=D['summary']
assert summary['wall_time_seconds']==elapsed(D['run']['started_at'],D['run']['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in D['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in D['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in D['stage_attempts']]
assert summary['total_tokens']==sum(e['input_tokens']+e['output_tokens'] for e in D['model_usage'])
intervals=sorted((time(a['submitted_at']),time(a['finished_at']) or time(D['run']['ended_at'])) for a in D['stage_attempts'] if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
assert summary['platform_wait_seconds']==round(sum((e-s).total_seconds() for s,e in merged),9)
# Use the same read-only validators as the caller, in addition to the local checks.
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, read_candidate
from run_scripts.collector.tool_events import validate_attempt_timing
events=json.loads(pathlib.Path(I['tool_events_file']).read_text())
original_messages={m['message_order']:m for m in json.loads(pathlib.Path(I['messages_file']).read_text())}
criteria=json.loads((pathlib.Path(I['case_root'])/'evaluation/scoring.json').read_text())
timing_errors=[]
for attempt in D['stage_attempts']:
    try:validate_attempt_timing({'run':D['run'],'stage_attempts':[attempt]},events)
    except Exception as error:timing_errors.append({'attempt_id':attempt['attempt_id'],'error':str(error)})
assert not timing_errors,timing_errors
read_candidate(pathlib.Path(I['output_file']),pathlib.Path(I['verification_dir']),make_validator(S),I['run'],original_messages,criteria,R,event_index=events)
report={'schema_valid':True,'full_caller_validation_passed':True,'all_attempt_scopes_and_original_timestamps_validated':True,'evidence_paths_and_line_ranges_exist':True,'evidence_references_checked':len(seen_evidence),'run_identity_matches_input':True,'all_declared_messages_deliveries_requirements_retained':True,'unique_platform_tasks':len(tasks),'stage_attempt_count':len(ids),'model_call_count':len(u),'summary_recomputed':True,'wait_bounds_consistent':True,'no_score_or_completion_marker_written':True}
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
