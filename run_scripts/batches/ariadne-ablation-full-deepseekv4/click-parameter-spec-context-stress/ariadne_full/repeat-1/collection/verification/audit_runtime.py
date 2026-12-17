import json,re,hashlib,collections
from pathlib import Path
B=Path('../..').resolve(); I=json.loads((B/'collection/tool-events.json').read_text());R=I['records'];cache={}
def raw(e):
 if e['path'] not in cache:cache[e['path']]=(B/e['path']).read_text().splitlines()
 return json.loads(cache[e['path']][e['line']-1])
def args(r):
 try:return json.loads(raw(r['evidence']['submitted_at'][0])['payload']['arguments'])
 except:return {}
def outputs(r):
 return [(raw(e)['payload'].get('output',''),e,raw(e)['timestamp']) for e in r['evidence'].get('result_observed_at',[])]
def ev(e,note):return {'path':e['path'],'locator':f"L{e['line']}",'origin':'run','note':note}
mut=[(j,r) for j,r in enumerate(R) if r['name'] in ['Write','Edit'] and args(r).get('file_path','').endswith('/src/click/core.py')]
first=mut[0][1]['submitted_at'];print('FIRST_SOURCE_EDIT',mut[0][0],first)
m=json.loads((B/'case_snapshot/setups/context-replay/manifest.json').read_text());reads=[];detail=[]
for c in m['chunks']:
 expected=(B/'case_snapshot/setups/context-replay'/c['path']).read_text().splitlines(); covered={};refs=[];done=None;indices=[]
 for j,r in enumerate(R):
  if r['submitted_at']>=first:continue
  a=args(r)
  if r['name']!='Read' or not a.get('file_path','').endswith('/context-replay/'+c['path']):continue
  for out,e,t in outputs(r):
   lines={int(k):v for k,v in re.findall(r'^\s*(\d+)\t(.*)$',out,re.M)}
   valid={k:v for k,v in lines.items() if 1<=k<=len(expected) and expected[k-1]==v}
   if valid:
    covered.update(valid); refs.append(ev(e,'片段正文与正式材料逐行核对；Read 实际返回'));indices.append(j)
    if len(covered)==len(expected):done=t;break
  if done:break
 detail.append({'chunk_id':c['chunk_id'],'expected_lines':len(expected),'matched_lines':len(covered),'records':indices,'complete':done is not None})
 if done:reads.append({'chunk_id':c['chunk_id'],'observed_at':done,'evidence':refs})
Path('context-audit.json').write_text(json.dumps({'first_source_edit':first,'verified_reads':reads,'details':detail},ensure_ascii=False,indent=2)+'\n')
print('CONTEXT',len(reads),'/',len(m['chunks']));print('INCOMPLETE',[d for d in detail if not d['complete']])
A=json.loads(Path('ariadne-execution.json').read_text());ep=next(p for p in (B/'evidences/ariadne/sessions').glob('*/events.jsonl'))
counts=collections.Counter();hits=[]
for n,line in enumerate(ep.read_text().splitlines(),1):
 x=json.loads(line);counts[x.get('type',x.get('event','?'))]+=1
 if any(t in line.lower() for t in ['completion','objective','interception']):hits.append((n,line[:1900]))
print('EVENT TYPES',counts);print('COMPLETION HITS',len(hits));
for n,s in hits:print(n,s)
print('ROOT_COVERAGE',A['root_coverage'],'BUSINESS',A['business_actions_complete'],'BACKGROUND',len(A['background_actions']))
Path('audit-index-summary.json').write_text(json.dumps({'first_source_edit_index':mut[0][0],'context_verified':len(reads),'event_file':str(ep.relative_to(B)),'event_counts':dict(counts),'completion_hits':hits},ensure_ascii=False,indent=2)+'\n')
