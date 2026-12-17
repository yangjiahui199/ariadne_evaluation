import json,re
from pathlib import Path
cs=json.load(open('calls-index.json'));bindings=json.load(open('snapshot-bindings.json'));vr=json.load(open('snapshot-verification.json'));ids={x['collected_source_snapshot'] for x in bindings};found={};decoder=json.JSONDecoder()
def visit(d,evidence):
 if isinstance(d,dict):
  if d.get('snapshot_id') in ids and d.get('manifest'):found.setdefault(d['snapshot_id'],[]).append((d['manifest'],evidence))
  for v in d.values():visit(v,evidence)
 elif isinstance(d,list):
  for v in d:visit(v,evidence)
for idx,c in enumerate(cs):
 ss=[]
 if c['name']=='Bash' and 'dev_sim snapshot' in c['args'].get('command',''):ss.append(c['result']['output'])
 if c['name']=='Write' and c['args'].get('file_path','').endswith('source.json'):ss.append(c['args'].get('content',''))
 for s in ss:
  if not isinstance(s,str):continue
  for m in re.finditer(r'\{',s):
   try:d,_=decoder.raw_decode(s[m.start():])
   except ValueError:continue
   visit(d,{'path':c['path'],'locator':f"lines {c['line']}, {c['result']['line']}; call_id={c['call_id']}",'origin':'run','note':'运行时实际生成完整 review 快照 manifest 或保存原始 snapshot 响应'})
report=[]
for b,v in zip(bindings,vr):
 target=v['files'];matches=[]
 for manifest,evidence in found.get(b['collected_source_snapshot'],[]):
  mp={x['path']:x['sha256'] for x in manifest if x['type']=='file'}
  if mp==target:matches.append(evidence)
 report.append({'delivery_id':b['delivery_id'],'source_snapshot':b['collected_source_snapshot'],'manifest_matches_archive':bool(matches),'runtime_manifest_evidence':matches[:2],'runtime_manifest_count':len(found.get(b['collected_source_snapshot'],[]))})
 print(b['delivery_id'],'runtime manifests',report[-1]['runtime_manifest_count'],'match',bool(matches))
Path('manifest-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
