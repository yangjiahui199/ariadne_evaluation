from pathlib import Path
import json,hashlib,os
B=Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full');O=Path('/data00/tmp/manual-effect-two-facts-20261208')
def snapshot(root,paths,exclude):
 entries=[];seen=set()
 def walk(rel):
  if rel in seen:return
  seen.add(rel);parts=Path(rel).parts
  if any(n in {'.git','.dev_sim','.dev_sim_data','__pycache__'} for n in parts) or any(rel==x or rel.startswith(x+'/') for x in exclude):return
  f=root/rel
  if f.is_symlink():entries.append({'path':rel,'type':'symlink','sha256':hashlib.sha256(os.readlink(f).encode()).hexdigest()})
  elif f.is_dir():
   for child in f.iterdir():walk(str(child.relative_to(root)))
  elif f.is_file():entries.append({'path':rel,'type':'file','sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
 for path in paths:walk('' if path=='.' else path)
 entries.sort(key=lambda v:v['path']);digest=hashlib.sha256(('dev_sim.snapshot/v1\n'+json.dumps(entries,ensure_ascii=False,separators=(',',':'))).encode()).hexdigest()
 return {'snapshot_id':digest,'entries':entries}
for case in ['fatih-color-writer-count-multi','pygments-kotlin-companion-multi']:
 r=B/case/'ariadne_traex/repeat-1';d=json.loads((O/(case+'.json')).read_text());scope=json.loads((r/'evidences/dev-flow/worktree/scope.json').read_text());results={}
 for delivery in d['snapshots']:
  root=r/delivery['path'];groups={}
  for group in ['source','test']:
   v=scope[group];groups[group]=snapshot(root,v['paths'],v['exclude'])
  results[delivery['delivery_id']]=groups
  print('SNAPSHOT',case,delivery['delivery_id'],[(k,v['snapshot_id'],len(v['entries'])) for k,v in groups.items()],flush=True)
 manifests=[]
 for tool in d['tools']:
  if tool['name']!='Bash':continue
  cmd=tool['args'].get('command','');out=tool.get('output')
  if 'snapshot' not in cmd or not isinstance(out,str):continue
  decoder=json.JSONDecoder();start=0
  while True:
   i=out.find('{',start)
   if i<0:break
   try:x,n=decoder.raw_decode(out[i:])
   except Exception:start=i+1;continue
   start=i+n
   if isinstance(x,dict) and 'snapshot_id' in x:manifests.append({'data':x,'path':tool['path'],'line':tool['end_line'],'message_order':tool['message_order'],'started_at':tool['started_at'],'finished_at':tool['finished_at']})
 (O/(case+'-snapshots.json')).write_text(json.dumps({'snapshots':results,'runtime_snapshots':manifests},ensure_ascii=False)+'\n')
 print('RUNTIME_MANIFESTS',case,len(manifests),'WITH_ENTRIES',sum('manifest' in v['data'] for v in manifests),flush=True)
