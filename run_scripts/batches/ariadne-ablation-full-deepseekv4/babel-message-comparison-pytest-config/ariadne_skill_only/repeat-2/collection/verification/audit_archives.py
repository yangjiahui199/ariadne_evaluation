from inspect_evidence import *
from datetime import datetime
A=json.loads(pathlib.Path(I['ariadne_execution_file']).read_text());run=I['run'];usage=[];counts={};raw_calls=[];missing=[];sum_conflicts=[]
seen=set()
for s in I['sessions']:
 p=R/s['path']
 if p.is_dir():continue
 if not p.exists():missing.append(s['path']);continue
 nuse=0;totin=totout=0;last_thread=None;allturns={}
 for n,l in enumerate(p.open(),1):
  try:a=json.loads(l)
  except Exception:missing.append(s['path']+':L'+str(n));continue
  q=a.get('payload',{})
  if a['type']=='response_item' and q.get('type')=='function_call':raw_calls.append({'session_id':s['session_id'],'turn_id':q.get('internal_chat_message_metadata_passthrough',{}).get('turn_id'),'call_id':q['call_id'],'name':q['name'],'timestamp':a['timestamp'],'path':s['path'],'line':n,'arguments':q.get('arguments')})
  if a['type']=='token_usage_record' and a['timestamp']<=run['ended_at']:
   sid=q.get('session_id',s['session_id']);cid=q.get('turn_id','unknown-turn')+':'+q.get('response_id','L'+str(n));key=(sid,cid)
   if key in seen:sum_conflicts.append('duplicate '+str(key));continue
   seen.add(key);u=q.get('usage',{});nuse+=1;totin+=u.get('input_tokens',0);totout+=u.get('output_tokens',0);last_thread=q.get('thread_token_usage');allturns[q.get('turn_id')]=True
   usage.append({'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[{'path':s['path'],'locator':'L'+str(n)+'; $.payload.usage; turn_id='+str(q.get('turn_id'))+'; response_id='+str(q.get('response_id')),'origin':'run','note':'逐次模型响应的 usage；只累加输入与输出，不重复累加缓存或推理子集。'}]})
 counts[s['session_id']]={'records':nuse,'sum_input':totin,'sum_output':totout,'last_thread_token_usage':last_thread,'turn_count':len(allturns)}
 if last_thread and (totin!=last_thread['input_tokens'] or totout!=last_thread['output_tokens']):sum_conflicts.append(s['session_id']+' usage sum differs from final thread total')
manifest_sessions=set()
for node in A['nodes']:
 for at in node['attempts']:manifest_sessions.add(at['session_id'])
# Router/objective/input/output summaries have independent agent sessions in root events.
s=next((R/'evidences/ariadne/sessions').iterdir());ev=[json.loads(l) for l in (s/'events.jsonl').open()];event_sessions=set(x.get('agent_session_id') for x in ev if x.get('agent_session_id'))
unknown_sessions=manifest_sessions|event_sessions-set(counts)
indexkeys={(x['session_id'],x['turn_id'],x['call_id']) for x in T};unindexed=[x for x in raw_calls if (x['session_id'],x['turn_id'],x['call_id']) not in indexkeys]
report={'sessions_scanned':len(counts),'usage_records':len(usage),'sum_input_tokens':sum(x['input_tokens'] or 0 for x in usage),'sum_output_tokens':sum(x['output_tokens'] or 0 for x in usage),'sessions_without_usage':[k for k,v in counts.items() if not v['records']],'missing_or_malformed':missing,'usage_conflicts':sum_conflicts,'manifest_session_ids':sorted(manifest_sessions),'event_agent_sessions':len(event_sessions),'mapped_session_gaps':sorted((manifest_sessions|event_sessions)-set(counts)),'raw_function_calls':len(raw_calls),'index_records':len(T),'unindexed_calls':unindexed,'root_events_count':len(ev),'root_events_contiguous':all(x['seq']==i for i,x in enumerate(ev,1)),'session_usage_details':counts}
pathlib.Path('archive-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');pathlib.Path('usage-extracted.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['session_usage_details','unindexed_calls','manifest_session_ids']},ensure_ascii=False)[:3000]);print('UNINDEXED',[(x['name'],x['session_id'],x['line']) for x in unindexed[:15]])
