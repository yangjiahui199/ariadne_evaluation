import json, pathlib, collections, re
B = pathlib.Path(__file__).resolve().parents[2]
V = pathlib.Path(__file__).resolve().parent
calls=[]; usages=[]; events=[]; counts={}; problems=[]
inp=json.loads((B/'collection/collect-input.json').read_text())
for sess in inp['sessions']:
 p=B/sess['path']
 if p.is_dir():
  ep=p/'events.jsonl'
  for i,l in enumerate(ep.open(),1):
   e=json.loads(l); events.append(dict(path=str(ep.relative_to(B)),line=i,event=e))
  continue
 pending={}; ty=collections.Counter()
 for i,l in enumerate(p.open(),1):
  try:e=json.loads(l)
  except Exception as ex:problems.append([str(p),i,str(ex)]);continue
  ty[e['type']]+=1; q=e.get('payload',{})
  if e['type']=='response_item' and q.get('type') in ['function_call','custom_tool_call']:
   row=dict(path=str(p.relative_to(B)),session_id=sess['session_id'],line=i,time=e['timestamp'],payload=q,output=None,output_time=None,output_line=None)
   calls.append(row);pending[q.get('call_id')]=row
  if e['type']=='response_item' and q.get('type') in ['function_call_output','custom_tool_call_output']:
   if q.get('call_id') in pending:
    row=pending[q['call_id']];row['output']=q;row['output_time']=e['timestamp'];row['output_line']=i
  if e['type']=='event_msg' and q.get('type')=='token_count':
   usages.append(dict(path=str(p.relative_to(B)),line=i,time=e['timestamp'],session_id=sess['session_id'],payload=q))
 counts[sess['session_id']]=dict(ty)
for name,val in [('calls',calls),('usage-events',usages),('events',events),('session-counts',counts),('parse-problems',problems)]:
 (V/(name+'.json')).write_text(json.dumps(val,ensure_ascii=False,indent=2))
with (V/'call-index.txt').open('w') as f:
 for n,c in enumerate(sorted(calls,key=lambda x:x['time'])):
  q=c['payload'];args=q.get('arguments',q.get('input',''))
  f.write(f"{n} {c['time']} {c['path']}:{c['line']} {q.get('name')} {args}\nOUTPUT {c['output_time']} line={c['output_line']} {json.dumps(c['output'],ensure_ascii=False)}\n")
print('sessions',len(inp['sessions']),'calls',len(calls),'usage events',len(usages),'events',len(events),'problems',problems)
print('call types',collections.Counter(c['payload'].get('name') for c in calls))
print('event types',collections.Counter(e['event']['type'] for e in events))
print('usage sample',usages[:1])
