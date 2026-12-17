from pathlib import Path
import json,collections,datetime,re
B=Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full')
OUT=Path('/data00/tmp/manual-effect-two-facts-20261208');OUT.mkdir(exist_ok=True)
for case in ['fatih-color-writer-count-multi','pygments-kotlin-companion-multi']:
 r=B/case/'ariadne_traex/repeat-1';inp=json.loads((r/'evidences/collect-input.json').read_text());msgs=json.loads((r/'evidences/messages.json').read_text());s=r/inp['sessions'][0]['path']
 def mo(t):
  return next((m['message_order'] for m in msgs if m.get('received_at') and m['received_at']<=t<=(m.get('turn_ended_at') or inp['run']['ended_at'])),None)
 usage=[];tools=[];sessions=[];seen={}
 for spec in inp['sessions']:
  f=r/spec['path']
  if not f.is_file():continue
  calls={};tokens=[];types=collections.Counter();last=None;sid=spec['session_id']
  for n,line in enumerate(f.open(),1):
   x=json.loads(line);p=x.get('payload',{});typ=x.get('type');t=x.get('timestamp');types[(typ,p.get('type',''))]+=1
   if typ=='token_usage_record':
    u=p['usage'];key=(p.get('session_id',sid),p.get('turn_id'),p.get('response_id'))
    row={'session_id':key[0],'call_id':str(key[1])+':'+str(key[2]),'message_order':mo(t),'usage_scope':'call','usage':u,'path':spec['path'],'line':n,'timestamp':t}
    if key in seen and seen[key]['usage']!=u:raise ValueError(('conflicting usage',key))
    seen[key]=row;tokens.append(u)
   if typ=='event_msg' and p.get('type')=='token_count':last=p.get('info',{}).get('total_token_usage')
   if typ=='response_item' and p.get('type') in ['function_call','custom_tool_call']:
    args=p.get('arguments') or p.get('input') or ''
    if isinstance(args,str):
     try:args=json.loads(args)
     except Exception:args={'raw':args}
    call={'session_id':sid,'call_id':p.get('call_id',p.get('id')),'name':p.get('name'),'args':args,'started_at':t,'start_line':n,'path':spec['path'],'message_order':mo(t)}
    calls[call['call_id']]=call
   if typ=='response_item' and p.get('type') in ['function_call_output','custom_tool_call_output']:
    k=p.get('call_id');call=calls.get(k)
    if call:
     call['finished_at']=t;call['end_line']=n;call['output']=p.get('output');tools.append(call)
  summed={k:sum((v.get(k) or 0) for v in tokens) for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']}
  sessions.append({'session_id':sid,'path':spec['path'],'usage_records':len(tokens),'final_usage':last,'summed':summed,'task_started':types[('event_msg','task_started')],'task_complete':types[('event_msg','task_complete')]})
 usage=list(seen.values())
 central=[json.loads(line) for line in (s/'model_usage/usage.jsonl').open()]
 steps=[]
 for f in (s/'steps').glob('*.json'):
  d=json.loads(f.read_text());ats=[]
  for aid in d.get('attempt_ids',[]):
   p=s/'attempts'/aid/'attempt.json';a=json.loads(p.read_text());hr=a.get('handler_result',{});manifests=[v.get('value') for v in hr.get('artifacts',[]) if v.get('name')=='execution_manifest'];man=manifests[0] if manifests else {}
   ats.append({'attempt_id':aid,'path':str(p.relative_to(r)),'started_at':a.get('started_at'),'completed_at':a.get('completed_at'),'manifest_started_at':man.get('started_at'),'manifest_ended_at':man.get('ended_at'),'agent_session_id':man.get('session_id') or man.get('agent_session_id'),'handler_status':hr.get('status'),'manifest':man})
  steps.append({'step_id':d['step_id'],'node_ref':d.get('node_ref'),'execution_state_id':d.get('execution_state_id'),'created_at':d.get('created_at'),'completed_at':d.get('completed_at'),'message_order':mo(d.get('created_at','')),'status':d.get('status'),'output':d.get('output'),'attempts':ats,'path':str(f.relative_to(r))})
 events=[dict(json.loads(line),_line=n) for n,line in enumerate((s/'events.jsonl').open(),1)]
 tasks=[]
 for f in (r/'evidences/dev-sim-data/tasks').glob('*/*/task.json'):
  tasks.append({'path':str(f.relative_to(r)),'data':json.loads(f.read_text())})
 report={'run':inp['run'],'messages':msgs,'snapshots':inp['delivery_snapshots'],'usage':usage,'sessions':sessions,'central_usage':central,'tools':tools,'steps':steps,'events':events,'tasks':tasks,'session_path':str(s.relative_to(r))}
 (OUT/(case+'.json')).write_text(json.dumps(report,ensure_ascii=False)+'\n')
 mismatches=[v['session_id'] for v in sessions if v['final_usage'] and any(v['summed'][k]!=v['final_usage'].get(k,0) for k in v['summed'])]
 sleeps=[v for v in tools if re.search(r'\bsleep\b',json.dumps(v['args'],ensure_ascii=False))]
 print(case,'sessions',len(sessions),'usage_calls',len(usage),'usage_sum',sum(v['usage']['input_tokens']+v['usage']['output_tokens'] for v in usage),'mismatches',mismatches,'tools',len(tools),'sleep_tools',len(sleeps),'steps',len(steps),'tasks',len(tasks),flush=True)
 print('STEPS',[(v['message_order'],v['node_ref'],v['status'],v['created_at'],v['completed_at']) for v in sorted(steps,key=lambda v:v['created_at'])],flush=True)
 print('SLEEP_SAMPLE',json.dumps([{k:v for k,v in v.items() if k!='output'}|{'output':str(v.get('output'))[:500]} for v in sleeps[:3]],ensure_ascii=False),flush=True)
