from inspect_evidence import *
import re,hashlib,datetime,collections

def output(i):
 t=IDX[i];out=[]
 for ref in t['evidence'].get('result_observed_at',[]):
  x=raw(ref['path'],ref['line']);out.append(x['payload'].get('output',''))
 return '\n'.join(out)
def args(i):
 t=IDX[i];ref=t['evidence']['submitted_at'][0];return json.loads(raw(ref['path'],ref['line'])['payload']['arguments'])
def objects(s):
 ans=[];dec=json.JSONDecoder();i=0
 while i<len(s):
  if s[i]=='{':
   try:x,j=dec.raw_decode(s,i);ans.append(x);i=j;continue
   except ValueError:pass
  i+=1
 return ans
if __name__=='__main__':
 manifest=json.loads((R/'case_snapshot/setups/context-replay/manifest.json').read_text());first=197
 matched=[];missing=[];readstats=[]
 for c in manifest['chunks']:
  lines=(R/'case_snapshot/setups/context-replay'/c['path']).read_text().splitlines(); hits=[]
  for i,t in enumerate(IDX):
   if t['name']!='Read' or not t['submitted_at']<IDX[first]['submitted_at']:continue
   a=args(i)
   if a.get('file_path','').endswith('/context-replay/'+c['path']):
    o=output(i);got={int(m.group(1)):m.group(2) for l in o.splitlines() if (m:=re.match(r'^(\d+)\t(.*)$',l))}
    hits.append((i,got))
  combined={};allrefs=[]
  for i,got in hits:
   combined.update(got);allrefs.append(i)
   if all(combined.get(j)==l for j,l in enumerate(lines,1)):break
  good=all(combined.get(j)==l for j,l in enumerate(lines,1))
  if good:matched.append({'chunk_id':c['chunk_id'],'indices':allrefs,'observed_at':max(IDX[i]['result_observed_at'] for i in allrefs),'verified_lines':len(lines),'source_bytes':c['source_bytes']})
  else:missing.append({'chunk_id':c['chunk_id'],'indices':allrefs,'missing_or_different_lines':[j for j,l in enumerate(lines,1) if combined.get(j)!=l]})
 pathlib.Path('context-audit.json').write_text(json.dumps({'first_source_edit_index':first,'first_source_edit_submitted_at':IDX[first]['submitted_at'],'matched':matched,'missing':missing},indent=2))
 print('CONTEXT',len(matched),'missing',missing)
 tasks=collections.defaultdict(list)
 for i,t in enumerate(IDX):
  cmd=t['command']
  if t['name']!='Bash' or not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|status|metrics|progress|logs) ',cmd):continue
  if 'ariadne_no_objective_completion' in cmd:continue
  for x in objects(output(i)):
   if x.get('kind') in ['compile','deploy','test','ab','cd'] and x.get('id'):tasks[x['id']].append({'index':i,'observed_at':t['result_observed_at'],'response':x})
 pathlib.Path('platform-audit.json').write_text(json.dumps(dict(tasks),indent=2))
 for tid,obs in tasks.items():
  x=obs[-1]['response']; print('TASK',tid,'observations',len(obs),'first',obs[0]['index'],'last',obs[-1]['index']);print({k:x.get(k) for k in ['kind','status','created_at','started_at','finished_at','parameters','result','error']})
 print('REVIEWS')
 for i,t in enumerate(IDX):
  if t['name']=='Bash' and '07:12:' in str(t['submitted_at']):print(i,t['command'][:220])
