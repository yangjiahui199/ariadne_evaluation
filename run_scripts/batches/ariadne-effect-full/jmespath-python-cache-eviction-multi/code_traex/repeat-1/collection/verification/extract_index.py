import json,pathlib,collections
B=pathlib.Path(__file__).resolve().parents[2]
V=pathlib.Path(__file__).resolve().parent
I=json.load(open(B/'collection/collect-input.json'))
node={}
for p in (B/'evidences/dev-flow/code-flow').glob('*/*/events.jsonl'):
 for n,l in enumerate(p.open(),1):
  e=json.loads(l)
  if e['type']=='thread.started':node[e['thread_id']]={'node':p.parent.name,'path':str(p.relative_to(B)),'trace':p.parent.parent.name};break
messages=json.load(open(B/'evidences/messages.json'))
trace_m={pathlib.Path(m['trace']).name:m['message_order'] for m in messages}
tools=[];usage=[];sessions=[]
for ss in I['sessions']:
 p=B/ss['path'];sid=ss['session_id'];rows=[json.loads(x) for x in p.read_text().splitlines()]
 nd=node.get(sid,{});mo=trace_m.get(nd.get('trace'));byid={}
 for n,e in enumerate(rows,1):
  q=e.get('payload',{});typ=q.get('type')
  if e['type']=='response_item' and typ=='function_call':
   try:a=json.loads(q['arguments'])
   except Exception:a=q['arguments']
   d={'session_id':sid,'message_order':mo,'node':nd.get('node'),'path':ss['path'],'line':n,'timestamp':e['timestamp'],'name':q['name'],'call_id':q['call_id'],'args':a};byid[q['call_id']]=d;tools.append(d)
  if e['type']=='response_item' and typ=='function_call_output' and q['call_id'] in byid:
   byid[q['call_id']].update(output=q.get('output'),output_line=n,observed_at=e['timestamp'],metadata=e.get('metadata'))
  if e['type']=='token_usage_record':usage.append({'message_order':mo,'session_id':sid,'call_id':q['response_id'],'usage_scope':'call','usage':q['usage'],'path':ss['path'],'line':n})
 sessions.append({'session_id':sid,'message_order':mo,**nd,'first_at':rows[0]['timestamp'],'last_at':rows[-1]['timestamp'],'usage_records':sum(x['session_id']==sid for x in usage),'task_complete':any(e.get('payload',{}).get('type')=='task_complete' for e in rows),'tool_calls':len(byid),'unpaired_calls':sum('output' not in d for d in byid.values())})
tools.sort(key=lambda x:x['timestamp'])
json.dump({'sessions':sessions,'tools':tools,'usage':usage},open(V/'event-index.json','w'),ensure_ascii=False,indent=2)
print('sessions',len(sessions),'tools',len(tools),'usage',len(usage),'unpaired',sum(s['unpaired_calls'] for s in sessions))
for s in sessions:print(s['message_order'],s.get('node'),s['first_at'],s['last_at'],s['session_id'],s['unpaired_calls'])
print('RELEVANT TOOLS')
for n,d in enumerate(tools):
 a=d['args'];cmd=a.get('command',a.get('cmd','')) if isinstance(a,dict) else str(a)
 if 'unittest' in cmd or 'compile_3c306' in cmd or 'compileall' in cmd or 'sleep' in cmd:
  print(n,d['message_order'],d['node'],d['timestamp'],d['name'],cmd[:350].replace('\n',' '),'OUTPUT',str(d.get('output',''))[:260].replace('\n',' '))
