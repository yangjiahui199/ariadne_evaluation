import json
from pathlib import Path
from datetime import datetime,timezone
R=Path('../..').resolve();V=Path('.').resolve();E=json.load(open('../tool-events.json'))['records'];cache={};audit=[];errors=[]
def read(r):
 p=r['path']
 if p not in cache:cache[p]=(R/p).read_text().splitlines()
 return json.loads(cache[p][r['line']-1])
def iso(ms):return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
for e in E:
 refs=e['evidence'].get('submitted_at',[])
 if not refs:continue
 d=read(refs[0]);p=d.get('payload',{})
 if p.get('call_id')!=e['call_id'] or d['timestamp']!=e['submitted_at']:errors.append(e['call_id']+': submit mismatch')
 om=p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')
 if om and om!=e['turn_id']:errors.append(e['call_id']+': turn mismatch')
 outrefs=e['evidence'].get('result_observed_at',[])
 if outrefs:
  o=read(outrefs[0]);op=o.get('payload',{})
  if op.get('call_id')!=e['call_id'] or o['timestamp']!=e['result_observed_at']:errors.append(e['call_id']+': observation mismatch')
 refs2=e['evidence'].get('started_at',[])
 if refs2:
  t=read(refs2[0]);pl=t.get('payload',{});it=pl.get('item',{})
  if it.get('type')=='CommandExecution':
   if it.get('id')!=e['call_id'] or pl.get('turn_id')!=e['turn_id'] or pl.get('thread_id')!=e['session_id']:errors.append(e['call_id']+': execution identity mismatch')
   for k,field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
    kr=e['evidence'].get(k,[])
    kp=read(kr[0])['payload'] if kr else pl
    if kp.get(field) is not None and iso(kp[field])!=e[k]:errors.append(e['call_id']+': '+k+' mismatch')
   audit.append({'session_id':e['session_id'],'turn_id':e['turn_id'],'call_id':e['call_id'],'submitted_at':e['submitted_at'],'started_at_ms':pl.get('started_at_ms'),'completed_at_ms':pl.get('completed_at_ms'),'result_observed_at':e['result_observed_at'],'raw_evidence':{'call':refs[0],'execution':refs2[0],'output':outrefs[0] if outrefs else None}})
(V/'raw-time-audit.json').write_text(json.dumps({'verified_calls':len(E),'command_executions':audit,'errors':errors,'raw_event_conflicts':[{'call_id':e['call_id'],'conflicts':e['conflicts'],'evidence':e['evidence']} for e in E if e['conflicts']]},ensure_ascii=False,indent=2)+'\n');print('raw time audit',len(audit),'command executions;',len(errors),'errors');print(errors[:5])
if errors:raise SystemExit(1)
