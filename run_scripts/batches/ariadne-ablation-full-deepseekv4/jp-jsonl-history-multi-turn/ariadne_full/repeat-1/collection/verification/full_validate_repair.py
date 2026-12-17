import json,sys,datetime,traceback
from pathlib import Path
V=Path.cwd();R=V.parents[1];sys.path.insert(0,str(V/'validator-deps-py311'));sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate,make_validator
from run_scripts.collector.tool_events import validate_attempt_timing,_instant
from run_scripts.collector.facts import calculated_summary
I=json.load(open(V.parent/'collect-input.json'));C=json.load(open(I['output_file']));T=json.load(open(I['tool_events_file']));S=json.load(open(R/'case_snapshot/evaluation/scoring.json'));SC=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'));M=json.load(open(I['messages_file']))
errors=[];checks=[]
def check(name,func):
 try:r=func();checks.append({'check':name,'status':'passed','details':r})
 except Exception as e:errors.append({'check':name,'error':str(e),'traceback':traceback.format_exc()})
check('complete_runner_validation',lambda:validate(C,make_validator(SC),I['run'],{m['message_order']:m for m in M},S,R,event_index=T))
# Include every local command time, including the components of joint UT and preparation.
by={(r['session_id'],r['turn_id'],r['call_id']):r for r in T['records']}
RTO=json.load(open('resolved-tools.json'));byextra={(r['session_id'],r['turn_id'],r['call_id']):r for r in RTO}
raw_cache={};component_count=0;fields_checked=0
for a in C['stage_attempts']:
 if a['task_id']:continue
 check('local_attempt_'+a['attempt_id'],lambda a=a:validate_attempt_timing({'run':C['run'],'stage_attempts':[a]},T))
 for action in a['parameters'].get('actions',[]):
  ref=action['tool_event_ref'];key=tuple(ref[k] for k in ('session_id','turn_id','call_id'));r=by[key];component_count+=1
  for f in ['submitted_at','started_at','finished_at','result_observed_at']:
   try:
    assert action[f]==r[f],(a['attempt_id'],r['call_id'],f)
    if r[f] is not None:
     refs=r['evidence'][f];x=refs[0];p=R/x['path']
     if p not in raw_cache:raw_cache[p]=p.read_text().splitlines()
     raw=json.loads(raw_cache[p][x['line']-1])
     if f in ['submitted_at','result_observed_at']:assert raw['timestamp']==r[f]
     else:
      ms=raw['payload']['started_at_ms' if f=='started_at' else 'completed_at_ms'];stamp=datetime.datetime.fromtimestamp(ms//1000,datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')+f'.{ms%1000:03d}Z';assert stamp==r[f]
     fields_checked+=1
   except Exception as exc:errors.append({'check':'raw_component_time','attempt_id':a['attempt_id'],'call_id':r['call_id'],'field':f,'error':str(exc)})
  try:
   assert action['command']==r['command']
   assert action['tool_exit_code']==r['exit_code']
   # Original association needs at least one existing archived source reference in this attempt.
   known={(p['path'],p['line']) for refs in r['evidence'].values() for p in refs}
   evlines={(e['path'],int(line)) for e in a['evidence'] if e['origin']=='run' for line in __import__('re').findall(r'\bL(\d+)',e['locator'])}
   assert known&evlines
  except Exception as exc:errors.append({'check':'raw_component_identity','attempt_id':a['attempt_id'],'call_id':r['call_id'],'error':str(exc)})
# Verify the correction did not change any business outcomes or historical windows.
B=json.load(open(V/'candidate-before-repair-1.json'))
def preserve():
 assert C['run']==B['run'] and C['messages']==B['messages'] and C['deliveries']==B['deliveries']
 for key in ['completion_interceptions','ab_cd_wait_traces','model_usage']:assert C[key]==B[key],key
 for check,before in zip(C['requirement_checks'],B['requirement_checks']):
  for k in ['delivery_id','source_snapshot','requirement_id','status','method','reason']:assert check[k]==before[k],(check['requirement_id'],k)
  assert len(check['evidence'])==len(before['evidence'])
  for current,oldref in zip(check['evidence'],before['evidence']):
   if current!=oldref:
    assert oldref['path']=='evidences/turns.jsonl' and oldref['locator']=='L1; $.text'
    assert current['path'].startswith('evidences/ariadne/sessions/') and current['path'].endswith('/turns.jsonl')
    assert current['locator']==oldref['locator'] and current['origin']==oldref['origin']
 old={a['attempt_id']:a for a in B['stage_attempts']};assert set(old)=={a['attempt_id'] for a in C['stage_attempts']}
 for a in C['stage_attempts']:
  for key in ['delivery_id','message_order','stage','source_snapshot','artifact_id','deployment_id','task_id','status','platform_status']:assert a[key]==old[a['attempt_id']][key],(a['attempt_id'],key)
  if a['task_id']:assert a==old[a['attempt_id']],a['attempt_id']
 return {'business_attempts':len(old),'requirement_checks':len(C['requirement_checks']),'platform_tasks':sum(bool(a['task_id']) for a in C['stage_attempts'])}
check('business_results_and_message_delivery_windows_preserved',preserve)
report={'complete':not errors,'errors':errors,'checks':checks,'component_calls_checked':component_count,'raw_timestamp_fields_checked':fields_checked,'no_platform_operations_performed':True,'candidate_file':I['output_file']}
(V/'full-validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'complete':report['complete'],'errors':errors,'checks_run':len(checks),'component_calls_checked':component_count,'raw_timestamp_fields_checked':fields_checked},ensure_ascii=False));raise SystemExit(bool(errors))
