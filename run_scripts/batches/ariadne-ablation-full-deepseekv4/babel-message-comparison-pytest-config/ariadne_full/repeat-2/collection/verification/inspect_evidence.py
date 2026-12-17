import json,re,collections
from pathlib import Path
from functools import lru_cache
R=Path('../..').resolve(); V=Path.cwd(); INPUT=json.load(open('../collect-input.json')); records=json.load(open(INPUT['tool_events_file']))['records']
@lru_cache(None)
def lines(path): return (R/path).read_text().splitlines()
def raw(ref): return json.loads(lines(ref['path'])[ref['line']-1])
def output(x):
 out=[]
 for ref in x['evidence'].get('result_observed_at',[]):
  p=raw(ref)['payload']; s=p.get('output','');out.append(s if isinstance(s,str) else json.dumps(s,ensure_ascii=False))
 return '\n'.join(out)
def args(x):
 es=x['evidence'].get('submitted_at',[])
 if not es:return {}
 a=raw(es[0])['payload'].get('arguments',{})
 if isinstance(a,str):
  try:return json.loads(a)
  except:return {'raw':a}
 return a
if __name__=='__main__':
 enriched=[]
 for i,x in enumerate(records):enriched.append(dict(index=i,**x,arguments=args(x),output=output(x)))
 (V/'navigation-records.json').write_text(json.dumps(enriched,ensure_ascii=False,indent=2))
 a=next((R/'evidences/ariadne/sessions').iterdir());events=[json.loads(l) for l in (a/'events.jsonl').read_text().splitlines()]
 print('COMPACT COMMANDS')
 for x in enriched:
  c=x['command'];c=c.replace(str(R/'workspace'),'WS')
  if x['name']=='Bash' and (re.search(r'dev_sim (compile|deploy|test|ab|cd) create',c) or re.search(r'python3 -m (pytest|compileall)',c) and not ('cat >' in c or 'json.dump' in c)):
   print(x['index'],c[:220].replace('\n',' '),re.sub(r'\{.*?\}', '[JSON]',x['output'])[:180].replace('\n',' '))
 print('NODE SESSIONS')
 for i,e in enumerate(events,1):
  if e['type']=='attempt.started':
   p=a/'attempts'/e['attempt_id']/'handler/agent.default/artifacts/execution_manifest.json'; d=json.load(open(p)) if p.exists() else {}
   print(i,e['node_ref'],e['attempt_id'],d.get('session_id'),d.get('started_at'),d.get('ended_at'))
 print('GATE SUMMARY')
 for i,e in enumerate(events,1):
  if e['type']=='completion_gate.evaluated':print(i,e['status'],e['created_at'],e.get('evaluation',{}).get('status'))
 print('LOCAL CONTENT EDITS')
 for x in enriched:
  if x['name'] in ['Edit','Write'] and any(z in json.dumps(x['arguments']) for z in ['catalog.py','CHANGES.rst','legacy-pytest.ini']):
   if x['arguments'].get('file_path','').endswith(('catalog.py','CHANGES.rst','legacy-pytest.ini')):print(x['index'],x['submitted_at'],x['arguments'].get('file_path'),x['output'][:110])
