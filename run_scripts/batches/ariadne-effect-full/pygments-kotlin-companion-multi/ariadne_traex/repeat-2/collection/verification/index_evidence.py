import json,re,hashlib,shutil,subprocess,collections
from pathlib import Path
B=Path('../..').resolve();V=Path.cwd();I=json.load(open(B/'collection/collect-input.json'));M=json.load(open(B/'evidences/messages.json'))
A=next((B/'evidences/ariadne/sessions').iterdir())
def rel(p):return str(p.relative_to(B))
rows=[];stats=collections.Counter()
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
 calls={}; sid=None
 for n,l in enumerate(p.open(),1):
  d=json.loads(l);q=d.get('payload',{});t=q.get('type');stats[t]+=1
  if d['type']=='session_meta':sid=q.get('session_id',q.get('id'))
  if t in ['function_call','custom_tool_call']:
   args=q.get('arguments',q.get('input',''))
   try:args=json.loads(args)
   except:pass
   c={'path':rel(p),'session_id':sid,'line':n,'time':d['timestamp'],'name':q.get('name'),'call_id':q.get('call_id'),'args':args}
   calls[c['call_id']]=c; rows.append(c)
  if t in ['function_call_output','custom_tool_call_output'] and q.get('call_id') in calls:
   calls[q['call_id']].update(output=q.get('output'),end=d['timestamp'],end_line=n)
json.dump(rows,open(V/'tool_index.json','w'),ensure_ascii=False,indent=2)
print('SESSIONS',len(list((B/'evidences/trae/sessions').rglob('*.jsonl'))),'TOOLS',len(rows),'TYPES',stats.most_common(15))
for r in rows:
 if r['name'] in ['Bash','exec_command','Shell','functions.exec']:
  args=r['args'];cmd=args.get('command',args.get('cmd','')) if isinstance(args,dict) else str(args)
  if any(x in cmd for x in ['pytest -q tests/test_regexlexer.py','sleep ','dev_sim compile get','dev_sim ab get','dev_sim cd get']):
   print(r['time'],r['name'],r['line'],cmd[:190].replace('\n',' '),str(r.get('output',''))[:180].replace('\n',' '))
print('STEPS')
for p in sorted((A/'steps').glob('*.json')):
 d=json.load(open(p));print(d['created_at'],d['node_ref'],d['status'],d['updated_at'],d['attempt_ids'])
