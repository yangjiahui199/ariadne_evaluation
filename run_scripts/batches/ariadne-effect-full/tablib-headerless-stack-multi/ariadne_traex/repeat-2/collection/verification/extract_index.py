import pathlib,json,collections
R=pathlib.Path('../..').resolve(); calls=[]; usages=[]; sessions=[]
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
 rows=[]
 for i,l in enumerate(p.read_text().splitlines(),1):
  try: rows.append((i,json.loads(l)))
  except ValueError: pass
 sid=next((d['payload'].get('session_id',d['payload'].get('id')) for i,d in rows if d['type']=='session_meta'),p.stem)
 outputs=collections.defaultdict(list)
 for i,d in rows:
  q=d.get('payload',{})
  if q.get('type') in ['function_call_output','custom_tool_call_output']:outputs[q.get('call_id')].append({'line':i,'time':d['timestamp'],'output':q.get('output')})
  if d['type']=='token_usage_record':usages.append(dict(path=str(p.relative_to(R)),line=i,time=d['timestamp'],session_id=sid,payload=q))
 for i,d in rows:
  q=d.get('payload',{})
  if q.get('type') in ['function_call','custom_tool_call']:
   try:a=json.loads(q.get('arguments','{}'))
   except ValueError:a=q.get('input',q.get('arguments'))
   calls.append(dict(path=str(p.relative_to(R)),line=i,time=d['timestamp'],session_id=sid,name=q.get('name'),call_id=q.get('call_id'),args=a,outputs=outputs[q.get('call_id')]))
 sessions.append({'path':str(p.relative_to(R)),'session_id':sid,'rows':len(rows),'first':rows[0][1]['timestamp'],'last':rows[-1][1]['timestamp'],'calls':sum(d.get('payload',{}).get('type')=='function_call' for i,d in rows),'usage_records':sum(d['type']=='token_usage_record' for i,d in rows)})
calls.sort(key=lambda x:x['time']);pathlib.Path('calls-index.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2));pathlib.Path('usage-index.json').write_text(json.dumps(usages,ensure_ascii=False,indent=2));pathlib.Path('sessions-index.json').write_text(json.dumps(sessions,indent=2))
for c in calls:
 if c['name']=='Bash' and c['time']<'2026-11-28T13:13' and ' -m pytest ' in c['args'].get('command',''):
  print(c['line'],c['time'],c['call_id'],[(o['line'],o['time'],str(o['output'])[-1300:]) for o in c['outputs']])
print('sessions',len(sessions),'usage',len(usages),'calls',len(calls),'unpaired',sum(not c['outputs'] for c in calls))
