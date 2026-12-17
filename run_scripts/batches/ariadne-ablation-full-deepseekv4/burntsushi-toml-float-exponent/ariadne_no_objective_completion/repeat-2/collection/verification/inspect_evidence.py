import json,pathlib,re,sys
B=pathlib.Path('../..').resolve()
C=json.loads((B/'collection/tool-events.json').read_text())['records']
cache={}
def event(ref):
 p=ref['path']
 if p not in cache:cache[p]=(B/p).read_text().splitlines()
 return json.loads(cache[p][ref['line']-1])
def output(i):
 x=C[i]; refs=x['evidence'].get('result_observed_at',[])
 return '\n'.join(str(event(r)['payload'].get('output','')) for r in refs)
def call(i):return event(C[i]['evidence']['submitted_at'][0])['payload']
def objects(text):
 dec=json.JSONDecoder();pos=0;result=[]
 while pos<len(text):
  m=re.search(r'[\{\[]',text[pos:])
  if not m:break
  pos+=m.start()
  try:o,n=dec.raw_decode(text[pos:]); result.append(o);pos+=n
  except ValueError:pos+=1
 return result
if __name__=='__main__':
 for i in map(int,sys.argv[1:]):
  print('INDEX',i,'CMD',C[i]['command'].replace(str(B/'workspace'),'$W')[:850]);print('OUT',output(i)[:3000])
