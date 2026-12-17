import json,pathlib,sys
from functools import lru_cache
B=pathlib.Path('../..').resolve(); R=json.loads((B/'collection/tool-events.json').read_text())['records']
@lru_cache(maxsize=None)
def lines(path):
 return (B/path).read_text().splitlines()
def raw(r,kind):
 refs=r.get('evidence',{}).get(kind,[])
 return [(v,json.loads(lines(v['path'])[v['line']-1])) for v in refs]
def show(i):
 r=R[i];print('RECORD',i,json.dumps({k:v for k,v in r.items() if k not in ['evidence','observations']},ensure_ascii=False))
 for kind in ['submitted_at','started_at','result_observed_at']:
  for ref,x in raw(r,kind):print(kind,ref,json.dumps(x,ensure_ascii=False)[:15000])
if __name__=='__main__':
 for i in map(int,sys.argv[1:]):show(i)
