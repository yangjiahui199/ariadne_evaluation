import json,collections
from pathlib import Path
B=Path('../..').resolve();A=next((B/'evidences/ariadne/sessions').iterdir());u=[json.loads(l) for l in (A/'model_usage/usage.jsonl').open()]
rs=collections.defaultdict(lambda:collections.Counter())
for x in u:
 rs[x['agent_session_id']].update(x['usage'])
summary=[];calls=[];mismatch=[];duplicates=0
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
 prev=None;seen=set();sid=None;tot=collections.Counter()
 for n,l in enumerate(p.open(),1):
  d=json.loads(l);q=d.get('payload',{})
  if d['type']=='session_meta':sid=q.get('session_id',q.get('id'))
  if q.get('type')!='token_count':continue
  inf=q.get('info') or {};last=inf.get('last_token_usage');total=inf.get('total_token_usage')
  if not last or not total:continue
  key=json.dumps(total,sort_keys=True)
  if key in seen:duplicates+=1;continue
  seen.add(key)
  delta={k:total.get(k,0)-(prev or {}).get(k,0) for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']}
  if any(v<0 for v in delta.values()):delta={k:total.get(k) for k in delta}
  if delta.get('input_tokens')!=last.get('input_tokens') or delta.get('output_tokens')!=last.get('output_tokens'):mismatch.append([sid,n,delta,last])
  tot.update(delta);prev=total
  calls.append({'session_id':sid,'call_id':(q.get('context',{}).get('contextUsage',{}).get('responseId') or 'token')+':line-'+str(n),'line':n,'path':str(p.relative_to(B)),'time':d['timestamp'],'usage':delta})
 summary.append({'session_id':sid,'parsed':dict(tot),'runtime':dict(rs[sid]),'matches':dict(tot)==dict(rs[sid])})
json.dump({'calls':calls,'session_comparison':summary,'delta_last_mismatches':mismatch,'duplicates':duplicates},open('usage_audit.json','w'),indent=2)
print('calls',len(calls),'duplicates',duplicates,'delta_last_mismatches',len(mismatch),'sessions',len(summary),'runtime sessions',len(rs),'matching',sum(x['matches'] for x in summary))
for x in summary:
 if not x['matches']:print(x)
