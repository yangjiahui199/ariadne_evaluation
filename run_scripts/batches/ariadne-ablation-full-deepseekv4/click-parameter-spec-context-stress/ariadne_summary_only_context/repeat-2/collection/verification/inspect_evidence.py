import json,pathlib,sys
R=pathlib.Path('../..').resolve();IDX=json.loads((R/'collection/tool-events.json').read_text())['records'];CACHE={}
def raw(p,n):
 if p not in CACHE:CACHE[p]=(R/p).read_text().splitlines()
 return json.loads(CACHE[p][n-1])
def records(i):
 t=IDX[i];ans=[];seen=set()
 for k,refs in t['evidence'].items():
  for ref in refs:
   key=(ref['path'],ref['line'])
   if key not in seen:seen.add(key);ans.append((k,ref,raw(*key)))
 return ans
if __name__=='__main__':
 for arg in sys.argv[1:]:
  i=int(arg);print('\nINDEX',i,IDX[i]['name'],IDX[i]['command'])
  for k,ref,x in records(i):print(k,ref,json.dumps(x,ensure_ascii=False)[:14000])
