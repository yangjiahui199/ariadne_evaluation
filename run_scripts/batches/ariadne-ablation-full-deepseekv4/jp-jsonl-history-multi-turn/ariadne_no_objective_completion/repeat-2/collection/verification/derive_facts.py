from inspect_evidence import *
import hashlib
E=json.load(open('ariadne-execution.json'));facts=[]
def nested_manifests(d):
 if isinstance(d,dict):
  if isinstance(d.get('manifest'),list):yield d['manifest']
  for v in d.values():yield from nested_manifests(v)
 elif isinstance(d,list):
  for v in d:yield from nested_manifests(v)
for n,snap in enumerate(I['delivery_snapshots'],2):
 p=R/snap['path']; hashes={f:hashlib.sha256((p/f).read_bytes()).hexdigest() for f in ['jp.go','jp_test.go','README.md','go.mod','go.sum']}; refs=[]
 msg=json.load(open(R/'evidences/messages.json'))[n-1];sid=next(q for q in E['nodes'] if q['message_order']==n and q['node_ref'].endswith('ci_test'))['source_snapshot']
 for k,x in enumerate(INDEX):
  if x['submitted_at']>msg['turn_ended_at']:continue
  if x['name'] not in ['Bash','Write']:continue
  if x['name']=='Bash':ds=objs(payload_output(x))
  else:
   a=args(x);content=a.get('content','');ds=objs(content)
  for d in ds:
   for manifest in nested_manifests(d):
    mm={e.get('path'):e.get('sha256') for e in manifest}
    if all(mm.get(f)==h for f,h in hashes.items()):
     refs.append(dict(index=k,evidence=evid(x),all_business_files_match=True));break
   if refs and refs[-1]['index']==k:break
 # standalone hashing output supplies narrower source match where no full manifest
 if not refs:
  for k,x in enumerate(INDEX):
   if not msg['received_at']<=x['submitted_at']<=msg['turn_ended_at']:continue
   if x['name']=='Bash' and 'sha256sum' in x['command'] and hashes['jp.go'] in payload_output(x):refs.append(dict(index=k,evidence=evid(x),all_business_files_match=False))
 facts.append(dict(delivery_id=snap['delivery_id'],source_snapshot=sid,archive_path=snap['path'],snapshot_at=snap['snapshot_at'],hashes=hashes,runtime_manifest_matches=refs[:3]))
 print(n,'snapshot',sid[:12],'matches',[(v['index'],v['all_business_files_match']) for v in refs[:3]])
Path('snapshot-integrity.json').write_text(json.dumps(facts,ensure_ascii=False,indent=2)+'\n')
