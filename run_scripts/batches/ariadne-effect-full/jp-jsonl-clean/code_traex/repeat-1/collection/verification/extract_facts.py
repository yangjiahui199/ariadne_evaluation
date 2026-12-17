import json,re,pathlib,collections,datetime
R=pathlib.Path('../..'); xs=json.load(open('tool-index.json'))
cs={x['payload']['call_id']:x for x in xs if x['payload']['type']=='function_call'}
os={x['payload']['call_id']:x for x in xs if x['payload']['type']=='function_call_output'}
obs=[]
for x in xs:
 if x['payload']['type']!='function_call_output':continue
 c=cs[x['payload']['call_id']];a=json.loads(c['payload']['arguments']);command=a.get('command','')
 for m in re.finditer(r'\{\s*"id"\s*:',x['payload'].get('output','')):
  try:d,_=json.JSONDecoder().raw_decode(x['payload']['output'][m.start():])
  except:continue
  if d.get('kind') not in ['compile','deploy','test','ab','cd']:continue
  if 'status' not in d:continue
  obs.append({'task_id':d['id'],'data':d,'path':x['path'],'line':x['line'],'observed_at':x['timestamp'],'call_line':c['line'],'call_at':c['timestamp'],'command':command,'tool_name':c['payload']['name']})
pathlib.Path('platform-observations.json').write_text(json.dumps(obs,indent=2,ensure_ascii=False))
for tid in dict.fromkeys(o['task_id'] for o in obs):
 rows=[o for o in obs if o['task_id']==tid];create=[o for o in rows if re.search(r'dev_sim \w+ create',o['command'])];get=[o for o in rows if 'created_at' in o['data'] and o['data']['status']=='succeeded'];term=[o for o in rows if o['data']['status'] in ['succeeded','failed','canceled']]
 print(tid,'observations',len(rows),'create',[(o['line'],o['observed_at']) for o in create],'first terminal',[(o['line'],o['observed_at']) for o in term[:1]],'detail', {k:get[0]['data'].get(k) for k in ['created_at','started_at','finished_at','parameters','result']} if get else None)
# Keep effective verification commands only, while retaining full originals in tool-index.
checks=[]
for c in cs.values():
 cmd=json.loads(c['payload']['arguments']).get('command','')
 if re.search(r'(?:&&|;|\n|^)\s*(?:go test|make build|make test|go vet)',cmd):
  o=os[c['payload']['call_id']]; checks.append({'path':c['path'],'line':c['line'],'submitted_at':c['timestamp'],'result_line':o['line'],'finished_at':o['timestamp'],'command':cmd,'output':o['payload']['output']})
pathlib.Path('local-checks.json').write_text(json.dumps(checks,indent=2,ensure_ascii=False))
print('local checks',[(c['line'],c['submitted_at'],c['finished_at'],c['output'][-250:]) for c in checks])
# Inspect root/child event call coverage and raw completion markers.
coverage=[]
for p in sorted((R/'evidences/dev-flow/code-flow/run-_2avb_xe').glob('*/events.jsonl')):
 ds=[json.loads(s) for s in p.open()]; sid=ds[0]['thread_id'];sess=[q for q in (R/'evidences/trae/sessions').rglob('*.jsonl') if sid in q.name][0]
 rows=[json.loads(s) for s in sess.open()];usage=[d for d in rows if d['type']=='token_usage_record'];total=sum(d['payload']['usage']['total_tokens'] for d in usage)
 final=[d['usage'] for d in ds if d['type']=='turn.completed'][0]
 node={'stage':p.parent.name,'session_id':sid,'session_path':str(sess.relative_to(R)),'events_path':str(p.relative_to(R)),'session_first_at':rows[0]['timestamp'],'session_last_at':rows[-1]['timestamp'],'call_count':sum(x['path']==str(sess.relative_to(R)) for x in cs.values()),'usage_records':len(usage),'call_usage_total':total,'turn_usage_total':final['input_tokens']+final['output_tokens'],'session_types':dict(collections.Counter(x['type'] for x in rows))}
 coverage.append(node)
pathlib.Path('coverage-audit.json').write_text(json.dumps({'nodes':coverage,'paired_tool_calls':len(cs),'unpaired_tool_call_ids':sorted(set(cs)-set(os))},indent=2))
print('coverage audit',coverage)
