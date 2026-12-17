import hashlib,json,re
from copy import deepcopy
from pathlib import Path
V=Path.cwd();R=V.parent.parent
inp=json.load(open(V.parent/'collect-input.json'));runtime=json.load(open(R/'evidences/collect-input.json'))
assert inp['run']==runtime['run']
assert inp['delivery_snapshots']==runtime['delivery_snapshots']
path=Path(inp['output_file']);before_bytes=path.read_bytes();before=json.loads(before_bytes);after=deepcopy(before);changed=[]
def walk(o,loc='$'):
 if isinstance(o,dict):
  if set(o)=={'path','locator','origin','note'} and o['path']=='collection/collect-input.json':
   assert o['origin']=='run'
   m=re.fullmatch(r'\$\.delivery_snapshots\[(\d+)\]',o['locator']);assert m
   i=int(m.group(1));assert inp['delivery_snapshots'][i]==runtime['delivery_snapshots'][i]
   changed.append({'object':loc,'old_path':o['path'],'new_path':'evidences/collect-input.json','locator':o['locator']})
   o['path']='evidences/collect-input.json'
  for k,v in o.items():walk(v,loc+'.'+k)
 elif isinstance(o,list):
  for i,v in enumerate(o):walk(v,f'{loc}[{i}]')
walk(after)
assert len(changed)==18,len(changed)
# Verify the only changes are the diagnosed paths.
normalized=deepcopy(after)
def revert(o):
 if isinstance(o,dict):
  if set(o)=={'path','locator','origin','note'} and o['path']=='evidences/collect-input.json':o['path']='collection/collect-input.json'
  for v in o.values():revert(v)
 elif isinstance(o,list):
  for v in o:revert(v)
revert(normalized);assert normalized==before
path.write_text(json.dumps(after,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
report={'diagnostic_path':'collection/validation-error.json','changes':changed,'runtime_metadata_verified_equal':True,'business_fields_unchanged':True,'before_sha256':hashlib.sha256(before_bytes).hexdigest(),'after_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
(V/'evidence-path-repair.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('Corrected',len(changed),'metadata references to the existing original runtime evidence.')
print('Run identity, snapshot metadata and all business fields remain identical.')
