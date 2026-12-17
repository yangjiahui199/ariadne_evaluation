from inspect_evidence import *
from datetime import datetime,timezone

def iso(ms):return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def objects(s):
 dec=json.JSONDecoder();pos=0
 while True:
  j=s.find('{',pos)
  if j<0:return
  try:o,end=dec.raw_decode(s[j:]);pos=j+end;yield o
  except ValueError:pos=j+1
# Recover FileChange timings omitted by public navigation parser; original index stays read-only.
itemevents=collections.defaultdict(list)
for p in (R/'evidences/trae/sessions').rglob('*.jsonl'):
 ls=p.read_text().splitlines();cache[str(p.relative_to(R))]=ls
 for ln,l in enumerate(ls,1):
  d=json.loads(l);q=d.get('payload',{});it=q.get('item',{})
  if q.get('type')=='item_completed' and it.get('type') in ['FileChange','CommandExecution']:
   itemevents[(q.get('thread_id'),q.get('turn_id'),it.get('id'))].append((str(p.relative_to(R)),ln,d))
for x in T:
 es=itemevents[(x['session_id'],x['turn_id'],x['call_id'])]
 if x['name'] in ['Write','Edit'] and es:
  valid=[v for v in es if v[2]['payload']['item'].get('type')=='FileChange']
  if valid:
   p,l,d=valid[-1];q=d['payload'];x['started_at']=iso(q['started_at_ms']) if q.get('started_at_ms') is not None else None;x['finished_at']=iso(q['completed_at_ms']) if q.get('completed_at_ms') is not None else None;x['status']=q['item'].get('status');
   for k in ['started_at','finished_at','status']:x['evidence'].setdefault(k,[]).append({'path':p,'line':l})
# Platform objects: only actual CLI create/get/metrics/status outputs, not source/report inspection or estimates in persisted task simulation.
tasks=collections.defaultdict(list)
for i,x in enumerate(T):
 c=x['command']
 if x['name']!='Bash' or not re.search(r'\bdev_sim (?:compile|deploy|test|ab|cd) (?:create|get|metrics|status|details|progress)\b',c) or 'cat >' in c:continue
 for o,s in output(x):
  for d in objects(s):
   if isinstance(d,dict) and d.get('kind') in ['compile','deploy','test','ab','cd'] and d.get('id') and d.get('status'):
    tasks[d['id']].append({'record':i,'observation':o,'response':d})
pathlib.Path('platform-facts.json').write_text(json.dumps(dict(tasks),indent=2)+'\n')
pathlib.Path('enriched-navigation.json').write_text(json.dumps(T,indent=2)+'\n')
print('PLATFORM SUMMARY')
for tid,ls in tasks.items():
 full=[z for z in ls if 'created_at' in z['response']];f=full[0]['response'] if full else {};last=ls[-1];succ=[z for z in full if z['response']['status']=='succeeded'];print(tid,len(ls),'create record',ls[0]['record'],'last record',last['record'],last['response']['status'],'first success',succ[0]['record'] if succ else None,'latest get',full[-1]['record'] if full else None, 'time',f.get('created_at'))
