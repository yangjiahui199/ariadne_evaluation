import pathlib,json,re,collections,datetime
R=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve();rs=[json.loads(l) for l in (V/'tool-index.jsonl').read_text().splitlines()];outs={r['payload'].get('call_id'):r for r in rs if r['payload']['type'].endswith('_output')}
def clean(cmd):
 lines=cmd.splitlines(); out=[]; delim=None
 for line in lines:
  if delim:
   if line.strip()==delim:delim=None
   continue
  out.append(line)
  m=re.search(r"<<\s*['\"]?([A-Za-z_][A-Za-z_0-9]*)['\"]?",line)
  if m:delim=m.group(1)
 return '\n'.join(out)
sleeps=[]; suspicious=[];names=collections.Counter()
for i,r in enumerate(rs):
 a=r['payload']
 if a['type'] not in ['function_call','custom_tool_call']:continue
 names[a.get('name')]+=1
 if a.get('name')=='Bash':
  d=json.loads(a['arguments']);cmd=clean(d.get('command',''));o=outs.get(a['call_id']);matches=list(re.finditer(r'(?:^|[;&\n]\s*)\s*sleep\s+(\d+(?:\.\d+)?)',cmd))
  for j,m in enumerate(matches):
   task='cd' if ('dev_sim cd ' in cmd or 'cd_680a' in cmd) else 'ab' if ('dev_sim ab ' in cmd or '/experiments/attempts/0001/observations.jsonl' in cmd) else None
   # Standalone waits are assigned by the AB/CD submission-to-observation window and session.
   if task is None and '2026-11-27T17:50:06' < r['timestamp'] < '2026-11-27T21:15:37':task='ab'
   sleeps.append({'index':i,'task':task,'requested_seconds':float(m.group(1)),'call':r,'output':o})
  if re.search(r'\bsleep\b|setTimeout|setInterval|Atomics.wait',cmd) and not matches and not cmd.lstrip().startswith('echo '):suspicious.append({'index':i,'code':cmd[:1000]})
usage=[];turns=[];session_ids=set();token_counts=0
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
 for n,l in enumerate(p.read_text().splitlines(),1):
  o=json.loads(l);a=o.get('payload',{})
  if o['type']=='session_meta':session_ids.add(a['session_id'])
  if o['type']=='token_usage_record':usage.append({'path':str(p.relative_to(R)),'line':n,'record':o})
  if o['type']=='event_msg' and a.get('type')=='task_complete':turns.append({'session_id':p.name,'line':n,'turn_id':a.get('turn_id'),'timestamp':o['timestamp']})
  if o['type']=='event_msg' and a.get('type')=='token_count':token_counts+=1
keys=[(u['record']['payload']['session_id'],u['record']['payload']['turn_id'],u['record']['payload']['response_id']) for u in usage]
assert len(keys)==len(set(keys))
P=next((R/'evidences/ariadne/sessions').glob('*/events.jsonl'));es=[json.loads(l) for l in P.read_text().splitlines()]
wr=next((R/'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl'));wu=[json.loads(l) for l in wr.read_text().splitlines()]
info={'session_count':len(session_ids),'matches_input_sessions':session_ids==set(x['session_id'] for x in json.loads((R/'collection/collect-input.json').read_text())['sessions'] if x['path'].endswith('.jsonl')),'wrapper_agent_sessions_matched':set(u['agent_session_id'] for u in wu)==session_ids,'tool_call_count':sum(names.values()),'tool_output_count':len(outs),'all_tool_calls_paired':all(r['payload']['call_id'] in outs for r in rs if r['payload']['type'] in ['function_call','custom_tool_call']),'tool_names':dict(names),'sleeps_by_task':dict(collections.Counter(s['task'] or 'other' for s in sleeps)),'suspicious_wait_mentions':suspicious,'token_record_count':len(usage),'token_count_event_count':token_counts,'completed_turns':len(turns),'total_tokens_per_call':sum(u['record']['payload']['usage']['input_tokens']+u['record']['payload']['usage']['output_tokens'] for u in usage),'root_events_count':len(es),'root_events_seq_contiguous':[e.get('seq') for e in es]==list(range(1,len(es)+1)),'root_first_event':{k:es[0].get(k) for k in ['type','seq','created_at']},'root_last_event':{k:es[-1].get(k) for k in ['type','seq','created_at']},'completion_gate_events':[{'line':n,'seq':e['seq'],'type':e['type'],'status':e.get('status'),'created_at':e['created_at']} for n,e in enumerate(es,1) if e['type'].startswith('completion_gate.')],'usage_limitation':'最后修复 wrapper turn_total 是线程累计值：253492 input /4609 output 含首次 86600 /3284；采用两轮各自逐调用 usage，并用 turn_id/response_id 区分同一会话中重置的 resp_2。'}
(V/'audit.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n');(V/'wait-index.json').write_text(json.dumps(sleeps,ensure_ascii=False,indent=2)+'\n');(V/'usage-index.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(info,ensure_ascii=False,indent=2))
