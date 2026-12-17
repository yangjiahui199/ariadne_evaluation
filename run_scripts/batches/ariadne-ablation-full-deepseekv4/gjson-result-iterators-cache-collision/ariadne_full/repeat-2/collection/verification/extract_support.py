from inspect_evidence import *
from collections import defaultdict
D=json.JSONDecoder()
def objects(s):
 if not isinstance(s,str):return
 i=0
 while i<len(s):
  j=s.find('{',i)
  if j<0:break
  try:o,n=D.raw_decode(s[j:]);i=j+n
  except ValueError:i=j+1;continue
  yield o
def outputs(r):
 for ref,x in raw(r,'result_observed_at'):
  yield ref,x['timestamp'],x['payload'].get('output','')
def tasks():
 out=defaultdict(list)
 for i,r in enumerate(R):
  if r['name'] not in ['Bash','Read']:continue
  for ref,t,s in outputs(r):
   for o in objects(s):
    if isinstance(o,dict) and o.get('kind') in ['compile','deploy','test','ab','cd'] and o.get('id'):
     out[o['id']].append({'record':i,'ref':ref,'observed':t,'task':o})
 return out
if __name__=='__main__':
 for id,ls in tasks().items():
  print('TASK',id,'observations',len(ls))
  seen=set()
  for v in ls:
   o=v['task']
   if o.get('status') in seen:continue
   seen.add(o.get('status'));print(v['record'],v['observed'],json.dumps(o,ensure_ascii=False)[:2600])
  full=[v for v in ls if v['task'].get('finished_at')]
  if full:print('FIRST FINISHED',full[0]['record'],full[0]['observed'],json.dumps(full[0]['task'],ensure_ascii=False))
