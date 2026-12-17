import json
from pathlib import Path
R=Path.cwd().parents[1];t=json.load(open('../tool-events.json'))['records'];cache={}
def raw(e):
 p=R/e['path'];key=str(p)
 if key not in cache:cache[key]=p.read_text().splitlines()
 return json.loads(cache[key][e['line']-1])
out=[]
for j,r in enumerate(t):
 se=r['evidence'].get('submitted_at',[]);oe=r['evidence'].get('result_observed_at',[])
 s=raw(se[0]) if se else {};o=raw(oe[0]) if oe else {}
 out.append({'index':j,**r,'raw_arguments':s.get('payload',{}).get('arguments'),'raw_output':o.get('payload',{}).get('output')})
Path('resolved-tools.json').write_text(json.dumps(out,ensure_ascii=False))
print('resolved',len(out))
for j,r in enumerate(out):
 c=r['command']
 if r['session_id']=='01a24733-6842-7b43-aab5-cb50e9595420' and any(k in c for k in ['go test','make build','make test','create ']) and len(c)<2000:print(j,c.split('workspace')[-1][:450].replace('\n',' '),str(r['raw_output'])[:250])
print('TIMING',json.dumps(raw(t[384]['evidence']['started_at'][0]))[:2200])
