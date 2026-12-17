import json,pathlib,re,collections
R=pathlib.Path('../..').resolve(); I=json.loads((R/'collection/collect-input.json').read_text()); T=json.loads(pathlib.Path(I['tool_events_file']).read_text())['records'];cache={}
def raw(ref):
 p=ref['path']
 if p not in cache:cache[p]=[json.loads(z) for z in (R/p).read_text().splitlines()]
 return cache[p][ref['line']-1]
def output(x):
 out=[]
 for ref in x['evidence'].get('result_observed_at',[]):
  a=raw(ref);p=a['payload'];o=p.get('output','');out.append((a['timestamp'],o,ref))
 return out
if __name__=='__main__':
 for i in [31,32,33,34,40,43,48,61,62,98,123,156,373,1237,1238,1241,1257,1258]:
  x=T[i];print('INDEX',i)
  for at,o,ref in output(x):print(at,'L'+str(ref['line']),o[:6500])
 print('TASK RESPONSES')
 for kind in ['compile','deploy','test','ab','cd']:
  matching=[]
  for i,x in enumerate(T):
   if re.search(r'dev_sim '+kind+r' (create|get|status|metrics)',x['command']):
    for at,o,ref in output(x):
     for line in o.splitlines():
      try:d=json.loads(line)
      except:continue
      if isinstance(d,dict) and (d.get('kind')==kind or 'status' in d):matching.append((i,at,ref,d))
  print(kind,'COUNT',len(matching))
  for z in matching[:1]:print('FIRST',json.dumps(z,ensure_ascii=False))
  for z in matching:
   if z[-1].get('status')=='succeeded' or z[-1].get('verdict') in ['passed','released']:
    print('FIRST SUCCESS',json.dumps(z,ensure_ascii=False));break
  for z in matching[-1:]:print('LAST',json.dumps(z,ensure_ascii=False))
