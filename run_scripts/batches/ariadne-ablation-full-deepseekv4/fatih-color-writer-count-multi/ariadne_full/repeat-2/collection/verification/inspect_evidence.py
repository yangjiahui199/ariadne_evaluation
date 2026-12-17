import json,re
from pathlib import Path
ROOT=Path('../..').resolve()
records=json.load(open('../tool-events.json'))['records']
cache={}
def raw(ref):
 p=ROOT/ref['path']
 if str(p) not in cache:cache[str(p)]=p.read_text().splitlines()
 return json.loads(cache[str(p)][ref['line']-1])
def output(e):
 return '\n'.join(str(raw(x).get('payload',{}).get('output','')) for x in e['evidence'].get('result_observed_at',[]))
if __name__=='__main__':
 allout={str(i):output(e) for i,e in enumerate(records)}
 Path('raw-tool-outputs.json').write_text(json.dumps(allout,ensure_ascii=False))
 for i,e in enumerate(records):
  c=e['command'];o=allout[str(i)]
  if e['name']=='Bash' and re.search(r'\bgo (test|build) ',c) and len(c)<4000:
   print(i,e['submitted_at'],e['session_id'][-8:],'CMD',re.sub(r'/data00/\S*/workspace','WORKSPACE',c).replace('\n',' ')[:230],'RESULT',o[-350:].replace('\n',' '))
 print('PLATFORM')
 for i,e in enumerate(records):
  if re.search(r'\bdev_sim (compile|deploy|test|ab|cd) create',e['command']) and len(e['command'])<6000:print(i,e['command'][:300],allout[str(i)][:1200])
