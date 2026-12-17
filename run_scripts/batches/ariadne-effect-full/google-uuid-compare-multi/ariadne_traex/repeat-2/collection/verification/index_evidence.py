import json, pathlib, collections
R=pathlib.Path(__file__).resolve().parents[2]
V=pathlib.Path(__file__).resolve().parent
inp=json.loads((R/'collection/collect-input.json').read_text())
calls=[]; usages=[]; inventory=[]
for item in inp['sessions']:
 p=R/item['path']
 if p.is_dir():continue
 rows=[json.loads(l) for l in p.read_text().splitlines()]
 inventory.append({'path':item['path'],'lines':len(rows),'first':rows[0]['timestamp'],'last':rows[-1]['timestamp'],'session_id':item['session_id']})
 outputs={d['payload']['call_id']:(n,d) for n,d in enumerate(rows,1) if d['type']=='response_item' and d['payload']['type'] in ['function_call_output','custom_tool_call_output']}
 for n,d in enumerate(rows,1):
  q=d.get('payload',{})
  if d['type']=='response_item' and q.get('type') in ['function_call','custom_tool_call']:
   out=outputs.get(q['call_id'])
   try:args=json.loads(q.get('arguments','{}'))
   except:args=q.get('arguments',q.get('input'))
   calls.append({'path':item['path'],'line':n,'session_id':item['session_id'],'id':q['call_id'],'name':q.get('name'),'args':args,'at':d['timestamp'],'output_line':out[0] if out else None,'output_at':out[1]['timestamp'] if out else None,'output':out[1]['payload'].get('output') if out else None})
  if d['type']=='token_usage_record':
   usages.append({'path':item['path'],'line':n,'timestamp':d['timestamp'],'payload':q})
calls.sort(key=lambda d:d['at'])
for name,data in [('tool-index.json',calls),('usage-index.json',usages),('session-inventory.json',inventory)]:
 (V/name).write_text(json.dumps(data,ensure_ascii=False,indent=2))
ar=R/inp['sessions'][0]['path']
events=[dict(json.loads(l),_line=n) for n,l in enumerate((ar/'events.jsonl').read_text().splitlines(),1)]
(V/'framework-index.json').write_text(json.dumps(events,ensure_ascii=False,indent=2))
print('calls',len(calls),'usage',len(usages),'sessions',len(inventory))
print('tool names',collections.Counter(c['name'] for c in calls))
print('framework types',collections.Counter(e['type'] for e in events))
for c in calls:
 a=c['args'];cmd=a.get('cmd',a.get('command','')) if isinstance(a,dict) else str(a)
 if any(x in cmd for x in ['go test','go build','dev_sim ','sleep','git diff','git status']) and not any(x in cmd for x in ['cat >','python','python3','printf']):
  print(c['at'],c['path'].split('/')[-1],c['line'],str(cmd)[:220],str(c['output'])[-130:])
