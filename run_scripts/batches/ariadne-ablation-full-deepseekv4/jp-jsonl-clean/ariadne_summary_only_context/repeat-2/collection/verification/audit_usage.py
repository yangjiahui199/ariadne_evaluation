from inspect_evidence import *
fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
grand=collections.Counter();report=[];details=[]
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
 sid=None;last=None;seen={};tc=[];turn=None
 for ln,l in enumerate(p.read_text().splitlines(),1):
  d=json.loads(l);q=d.get('payload',{})
  if d['type']=='session_meta':sid=q.get('session_id',q.get('id'))
  if q.get('type')=='task_started':turn=q.get('turn_id')
  if d['type']=='turn_context':turn=q.get('turn_id',turn)
  if q.get('type')=='token_count' and isinstance(q.get('info'),dict):
   inf=q['info'];resp=q.get('context',{}).get('contextUsage',{}).get('responseId');u=inf.get('last_token_usage');total=inf.get('total_token_usage');last=total
   if resp and u and resp not in seen:
    seen[resp]=u;details.append({'session_id':sid,'call_id':resp,'usage_scope':'call','usage':u,'path':str(p.relative_to(R)),'line':ln,'turn_id':turn,'timestamp':d.get('timestamp')})
 sums={k:sum(x.get(k,0) or 0 for x in seen.values()) for k in fields};grand.update(sums)
 report.append({'session_id':sid,'call_count':len(seen),'sum':sums,'last_total':last,'matches_final':last is not None and all(sums[k]==last.get(k,0) for k in ['input_tokens','output_tokens'])})
pathlib.Path('usage-audit.json').write_text(json.dumps({'sessions':report,'call_records':details,'sum':dict(grand)},indent=2)+'\n')
print('calls',len(details),'sum',dict(grand),'matches',collections.Counter(x['matches_final'] for x in report));print('mismatch',[(x['session_id'],x['call_count'],x['sum'],x['last_total']) for x in report if not x['matches_final']][:4])
