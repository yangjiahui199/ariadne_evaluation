import json,re
from pathlib import Path
R=Path('../..').resolve(); I=json.load(open('../collect-input.json')); INDEX=json.load(open('../tool-events.json'))['records']; CACHE={}
def raw(e):
 p=e['path']
 if p not in CACHE:CACHE[p]=[json.loads(x) for x in (R/p).read_text().splitlines()]
 return CACHE[p][e['line']-1]
def payload_output(x):
 ev=x['evidence'].get('result_observed_at',[])
 return str(raw(ev[-1])['payload'].get('output','')) if ev else ''
def args(x):
 ev=x['evidence'].get('submitted_at',[])
 if not ev:return {}
 try:return json.loads(raw(ev[0])['payload'].get('arguments','{}'))
 except:return {}
def evid(x):
 out=[]
 for k,ls in x['evidence'].items():
  for e in ls:
   if not any(v['path']==e['path'] and v['locator']==f"L{e['line']}" for v in out):out.append(dict(path=e['path'],locator=f"L{e['line']}",origin='run',note='原始工具调用/CommandExecution/返回；'+k))
 return out
def objs(s):
 dec=json.JSONDecoder();out=[];i=0
 while i<len(s):
  j=s.find('{',i)
  if j<0:break
  try:d,n=dec.raw_decode(s[j:]);out.append(d);i=j+n
  except:i=j+1
 return out
if __name__=='__main__':
 e=json.load(open('ariadne-execution.json'))
 for n in e['nodes']:
  if n['message_order']==1:continue
  sessions=[a['session_id'] for a in n['attempts']]
  xs=[(k,x) for k,x in enumerate(INDEX) if x['session_id'] in sessions]
  print('NODE',n['message_order'],n['node_ref'].split('/')[-1],len(xs))
  for k,x in xs:
   c=x.get('command','');a=args(x)
   if x['name'] in ['Write','Edit','MultiEdit']:print(k,x['name'],a.get('file_path','').split('/workspace/')[-1],x['submitted_at'],x['finished_at'])
   elif x['name']=='Bash' and ('go test' in c or 'make build' in c or 'make test' in c or ('dev_sim ' in c and any(z in c for z in [' create ',' get ','snapshot']))):
    if 'EOF' in c:continue
    o=payload_output(x);print(k,'Bash',c[-420:].replace('\n',' '),'OUT',o[-400:].replace('\n',' '))
