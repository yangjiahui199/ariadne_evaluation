import json, collections
from pathlib import Path
R=Path('../..').resolve(); E=R/'evidences'; V=Path('.').resolve()
calls=[]; tokens=[]; count=collections.Counter()
for p in sorted((E/'trae/sessions').rglob('*.jsonl')):
 if '.artifacts' in str(p):continue
 rows=[json.loads(l) for l in p.read_text().splitlines()]
 sid=rows[0]['payload']['session_id']; outs={}
 for n,d in enumerate(rows,1):
  q=d.get('payload',{});count[(d['type'],q.get('type'))]+=1
  if q.get('type') in ('function_call_output','custom_tool_call_output'):outs[q['call_id']]={'time':d['timestamp'],'line':n,'output':q.get('output')}
  if d['type']=='token_usage_record':tokens.append({'path':str(p.relative_to(R)),'line':n,'time':d['timestamp'],**q})
 for n,d in enumerate(rows,1):
  q=d.get('payload',{})
  if q.get('type') in ('function_call','custom_tool_call'):
   try:args=json.loads(q.get('arguments','{}'))
   except:args=q.get('arguments',q.get('input'))
   calls.append({'session_id':sid,'path':str(p.relative_to(R)),'line':n,'time':d['timestamp'],'call_id':q['call_id'],'name':q.get('name'),'args':args,'result':outs.get(q['call_id'])})
calls.sort(key=lambda c:c['time']);tokens.sort(key=lambda c:c['time'])
(V/'calls-index.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2))
(V/'usage-index.json').write_text(json.dumps(tokens,ensure_ascii=False,indent=2))
with open(V/'interesting-calls.txt','w') as f:
 for i,c in enumerate(calls):
  args=c['args']; cmd=args.get('command',args.get('cmd','')) if isinstance(args,dict) else str(args)
  if c['name'] in ['Bash','exec_command','functions.exec_command'] and any(x in cmd for x in ['go test','go build','sleep','dev_sim','git diff','git status']):
   out=str((c['result'] or {}).get('output','')); f.write(f"INDEX {i} {c['time']} {c['path']}:{c['line']}\nCOMMAND {cmd}\nRESULT {out[:1100]}\n\n")
print('calls',len(calls),'usage',len(tokens),'missing_outputs',sum(c['result'] is None for c in calls));print('names',collections.Counter(c['name'] for c in calls));print('count',count)
