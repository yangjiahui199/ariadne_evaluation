import json,datetime,re
from pathlib import Path
R=Path(__file__).resolve().parents[2]; V=R/'collection/verification'; x=json.load(open(R/'collection/tool-events.json'))['records']; cache={}
def lines(path):
 if path not in cache:cache[path]=[json.loads(l) for l in (R/path).read_text().splitlines()]
 return cache[path]
def ev(ref,key):return {'path':ref['path'],'locator':'L'+str(ref['line']),'origin':'run','note':key+'; raw tool event'}
def utc(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
out=[];conflicts=[]
for i,r in enumerate(x):
 a={k:r.get(k) for k in ['session_id','turn_id','call_id','name','command','submitted_at','started_at','finished_at','result_observed_at','status','exit_code']};a['navigation_index']=i;a['evidence']=[];a['outputs']=[];a['arguments']={}
 for k,refs in r['evidence'].items():
  for ref in refs:
   b=lines(ref['path'])[ref['line']-1];a['evidence'].append(ev(ref,k))
   p=b.get('payload',{})
   if k=='submitted_at':
    assert p.get('call_id')==r['call_id']; assert b['timestamp']==r['submitted_at'];a['arguments']=json.loads(p.get('arguments','{}'))
   if k=='result_observed_at':
    assert p.get('call_id')==r['call_id'];assert b['timestamp']==r['result_observed_at'];a['outputs'].append(p.get('output',''))
 if r.get('conflicts'):conflicts.append({'index':i,'conflicts':r['conflicts'],'evidence':a['evidence']})
 a['evidence']=list({(e['path'],e['locator'],e['note']):e for e in a['evidence']}.values())
 out.append(a)
(V/'raw-tool-audit.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
(V/'raw-tool-conflicts.json').write_text(json.dumps(conflicts,ensure_ascii=False,indent=2)+'\n')
print('audited_tools',len(out),'conflicts',len(conflicts))
print('ACTUAL UT')
for a in out:
 c=a['arguments'].get('command',''); actual='python3 -m unittest tests.test_parser tests.test_search' in c or 'coverage run' in c and '-m unittest tests.test_parser tests.test_search' in c
 if actual and (len(c)<1800 or 'coverage run' in c and len(c)<2400):
  print(a['navigation_index'],a['started_at'],a['finished_at'],c.split('&&')[-1][:140].replace('\n',' '),'OUTPUT',str(a['outputs'])[:230])
usage=[];dups=0;seen={};sessions=set();without=[]
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
 meta=None;count=0
 for ln,b in enumerate(lines(str(p.relative_to(R))),1):
  if b['type']=='session_meta':meta=b.get('payload',{}).get('id')
  if b['type']!='token_usage_record':continue
  a=b['payload'];u=a.get('usage',{});sid=a.get('session_id') or meta;turn=a.get('turn_id');response=a.get('response_id');
  if not sid or not response or not turn or u.get('input_tokens') is None or u.get('output_tokens') is None:continue
  key=(sid,turn+':'+response);count+=1;sessions.add(sid)
  if key in seen:
   dups+=1
   if seen[key]!=u:print('USAGE_CONFLICT',key)
   continue
  seen[key]=u
  usage.append({'session_id':sid,'call_id':turn+':'+response,'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'timestamp':b['timestamp'],'evidence':[{'path':str(p.relative_to(R)),'locator':f'L{ln}; $.payload.usage','origin':'run','note':'Per-response usage; input+output; cache and reasoning are subsets'}]})
 if count==0:without.append(str(p.relative_to(R)))
(V/'usage-audit.json').write_text(json.dumps({'records':usage,'sessions_with_usage':len(sessions),'files_without_usage':without,'duplicate_records':dups},ensure_ascii=False,indent=2)+'\n')
print('usage',len(usage),'sessions',len(sessions),'without',len(without),'dups',dups,'total',sum(u['input_tokens']+u['output_tokens'] for u in usage))
