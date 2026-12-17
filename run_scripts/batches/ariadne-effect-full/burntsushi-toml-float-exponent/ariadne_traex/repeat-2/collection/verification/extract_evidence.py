from pathlib import Path
import json,collections,re
run=Path('../..').resolve();ev=run/'evidences';out=Path.cwd()
records=[];usage=[];session_info=[]
for p in sorted((ev/'trae/sessions').glob('**/*.jsonl')):
 ls=[json.loads(l) for l in p.read_text().splitlines()];sid=ls[0]['payload']['session_id'];calls={};outputs={}
 session_info.append({'session_id':sid,'path':str(p.relative_to(run)),'lines':len(ls),'first':ls[0]['timestamp'],'last':ls[-1]['timestamp']})
 for i,d in enumerate(ls,1):
  q=d.get('payload',{});typ=q.get('type');loc={'path':str(p.relative_to(run)),'line':i,'timestamp':d.get('timestamp'),'ordinal':d.get('ordinal')}
  if d['type']=='response_item' and typ in ['function_call','custom_tool_call']:
   cid=q['call_id'];calls[cid]={'session_id':sid,'call_id':cid,'name':q.get('name'),'arguments':q.get('arguments',q.get('input')),'call':loc}
  if d['type']=='response_item' and typ in ['function_call_output','custom_tool_call_output']:outputs[q['call_id']]={'output':q.get('output'),'result':loc}
  if d['type']=='token_usage_record':usage.append({'session_id':sid,'location':loc,'record':d})
 for cid,d in calls.items():records.append({**d,**outputs.get(cid,{})})
(out/'tool-pairs.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
(out/'usage-records.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2)+'\n')
(out/'session-inventory.json').write_text(json.dumps(session_info,indent=2)+'\n')
with (out/'tool-digest.txt').open('w') as f:
 for i,r in enumerate(records):
  arg=r.get('arguments') or '';o=r.get('output') or ''
  if any(s in arg for s in ['go test','go build','snapshot','compile create','deploy create','test create','ab create','cd create','sleep','TaskOutput','rule-review','git archive']):
   f.write(f"INDEX {i} {r['call']['timestamp']} -> {r.get('result',{}).get('timestamp')} {r['name']} {r['call']['path']}:{r['call']['line']}\n{arg}\nOUTPUT {o[:1200]}\n\n")
r=next((ev/'ariadne/sessions').iterdir());events=[json.loads(l) for l in (r/'events.jsonl').read_text().splitlines()]
with (out/'framework-digest.txt').open('w') as f:
 f.write(str(collections.Counter(d['type'] for d in events))+'\n')
 for d in events:
  if 'completion' in d['type'] or 'finaliz' in d['type'] or d['type'] in ['step.started','step.finished','node.started','node.finished']:
   f.write(json.dumps(d,ensure_ascii=False)+'\n')
print('tool_pairs',len(records),'missing_outputs',sum('result' not in r for r in records),'usage_records',len(usage),'sessions',len(session_info))
print('first_usage',json.dumps(usage[0],ensure_ascii=False)[:4500])
