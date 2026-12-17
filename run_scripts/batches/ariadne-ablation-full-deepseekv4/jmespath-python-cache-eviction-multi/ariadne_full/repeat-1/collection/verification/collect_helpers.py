import json,pathlib,re,datetime,hashlib,collections
B=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve();I=json.loads((B/'collection/collect-input.json').read_text());X=json.loads((V/'ariadne-execution.json').read_text());E=json.loads((V/'enriched-events.json').read_text());S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text());M=json.loads((B/'evidences/messages.json').read_text());raw={};items={}
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def seconds(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path,loc,note,origin='run'):return {'path':str(path),'locator':loc,'origin':origin,'note':note}
def orig(r,keys=None):
 es=[]
 for k in (keys or ['submitted_at','started_at','finished_at','result_observed_at']):
  for e in r['evidence'].get(k,[]):
   x=ev(e['path'],f'L{e["line"]}',f'{k}: session={r["session_id"]}; turn={r["turn_id"]}; call={r["call_id"]}')
   if x not in es:es.append(x)
 return es
# Raw item_completed FileChange events are absent from navigation index time fields.
for p in (B/'evidences/trae/sessions').rglob('*.jsonl'):
 rel=str(p.relative_to(B)); ls=p.read_text().splitlines();raw[rel]=ls
 for ln,l in enumerate(ls,1):
  x=json.loads(l);q=x.get('payload',{});it=q.get('item',{})
  if q.get('type')=='item_completed' and it.get('type')=='FileChange':items[(q.get('thread_id'),q.get('turn_id'),it.get('id'))]=(x['timestamp'],rel,ln,it)
for r in E:
 z=items.get((r['session_id'],r['turn_id'],r['call_id']))
 if z:
  r['finished_at']=z[0];r['evidence']['finished_at']=[{'path':z[1],'line':z[2]}];r['status']='completed'
def ref(r,scope):return {k:r[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def records(ni):return [r for r in E if r['session_id'] in [a['session_id'] for a in X['nodes'][ni]['attempts']]]
def objs(text):
 dec=json.JSONDecoder()
 for m in re.finditer(r'\{',text):
  try:q,_=dec.raw_decode(text[m.start():])
  except (ValueError,RecursionError):continue
  if isinstance(q,dict):yield q
P=[]
for p in sorted((B/'evidences/dev-flow').rglob('create.json')):
 if 'attempts' not in str(p):continue
 c=json.loads(p.read_text());g=json.loads(p.with_name('get.json').read_text());tid=c['id']
 creates=[r for r in E if r['name']=='Bash' and re.search(r'dev_sim (compile|deploy|test|ab|cd) create\b',r['command']) and any(q.get('id')==tid and q.get('kind')==c['kind'] for q in objs(r['output']))]
 obs=[]
 for r in E:
  for q in objs(r['output']):
   if q.get('id')==tid and q.get('kind')==c['kind'] and q.get('status')=='succeeded' and q.get('finished_at'):obs.append((r,q));break
 obs.sort(key=lambda z:dt(z[0]['result_observed_at']))
 P.append({'create_path':str(p.relative_to(B)),'get_path':str(p.with_name('get.json').relative_to(B)),'c':c,'g':g,'create':creates[0] if creates else None,'terminal':obs[0][0] if obs else None,'terminal_response':obs[0][1] if obs else None})
if __name__=='__main__':
 for p in P:print(p['c']['id'],'create',p['create']['call_id'] if p['create'] else None,'observed',p['terminal']['call_id'] if p['terminal'] else None,p['terminal']['result_observed_at'] if p['terminal'] else None,'RESULT',p['g']['result'])
 print('FileChange matches',len(items),'E updated',sum(r['name'] in ['Write','Edit'] and r['finished_at'] is not None for r in E))
