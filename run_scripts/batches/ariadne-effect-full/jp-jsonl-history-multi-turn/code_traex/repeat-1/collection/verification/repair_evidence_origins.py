import json,copy,hashlib
from pathlib import Path
root=Path.cwd();b=root.parent.parent;i=json.load(open(b/'collection/collect-input.json'));archive=json.load(open(b/'evidences/collect-input.json'));assert i['delivery_snapshots']==archive['delivery_snapshots'];p=Path(i['output_file']);before=json.load(open(p));after=copy.deepcopy(before);edits=[]
t1_path='evidences/trae/sessions/2026/11/28/rollout-2026-11-28T02-52-20-01a21e59-edce-7e20-bd5e-b23dd19174cd.jsonl';event=json.loads((b/t1_path).read_text().splitlines()[7]);t1=(b/'case_snapshot/messages/001-task.md').read_text().strip();assert event['payload']['role']=='user' and any(t1 in c.get('text','') for c in event['payload']['content'])
def walk(v,loc='$'):
 if isinstance(v,dict):
  if all(k in v for k in ['path','locator','origin','note']):
   old=copy.deepcopy(v)
   if v['path']=='collection/collect-input.json':v['path']='evidences/collect-input.json'
   elif v['path']=='case_snapshot/messages/001-task.md':
    v.update(path=t1_path,locator='line 8',note='本次运行 T1 实际传入的用户消息，完整包含本 case 的 T1 原文；与独立探针从 case T1 生成的验收期望一致。')
   if v!=old:edits.append({'location':loc,'before':old,'after':copy.deepcopy(v)})
  for k,z in v.items():walk(z,loc+'.'+k)
 elif isinstance(v,list):
  for k,z in enumerate(v):walk(z,loc+f'[{k}]')
walk(after);assert len(edits)==13
# Only evidence references change. All identities, timestamps, outcomes, costs, and bounds persist.
check=copy.deepcopy(after)
def reset(v,loc='$'):
 if isinstance(v,dict):
  changed=next((e for e in edits if e['location']==loc),None)
  if changed:v.clear();v.update(changed['before']);return
  for k,z in v.items():reset(z,loc+'.'+k)
 elif isinstance(v,list):
  for k,z in enumerate(v):reset(z,loc+f'[{k}]')
reset(check);assert check==before
p.write_text(json.dumps(after,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
(root/'origin-correction-report.json').write_text(json.dumps({'diagnostic_file':'collection/validation-error.json','changes':edits,'only_evidence_references_changed':True,'archived_delivery_snapshots_equal_collection_input':True,'runtime_T1_contains_exact_case_text':True,'candidate_sha256':hashlib.sha256(p.read_bytes()).hexdigest()},ensure_ascii=False,indent=2)+'\n')
# Keep the collector generator from reintroducing these same provenance errors.
g=root/'collect_run.py';s=g.read_text();s=s.replace("ev('collection/collect-input.json',f'$.delivery_snapshots", "ev('evidences/collect-input.json',f'$.delivery_snapshots")
s=s.replace("ev('case_snapshot/messages/001-task.md',None,'验收期望只从本 case T1 原表生成。')",f"ev({t1_path!r},'line 8','本次运行 T1 实际用户消息完整包含本 case 原文，与独立验收期望一致。')");g.write_text(s)
# Runtime references must resolve inside the runtime evidence archive. Collector evidence must
# resolve inside the verification directory; existence alone never establishes provenance.
v=root/'validate_collection.py';s=v.read_text();old="check(e['origin']=='collector' if e['path'].startswith('collection/verification/') else e['origin']=='run','evidence origin mismatch: '+e['path'])";new="check(p.resolve().is_relative_to((b/'evidences').resolve()) if e['origin']=='run' else p.resolve().is_relative_to(root.resolve()),'evidence origin mismatch: '+e['path'])";assert old in s;s=s.replace(old,new);v.write_text(s)
print('repaired references:',len(edits),'(8 delivery records, 5 T1 references)')
