import json,re,hashlib
from pathlib import Path
V=Path.cwd();R=V.parents[1];T=json.load(open('resolved-tools.json'));I=json.load(open(V.parent/'collect-input.json'))
def refs(j):
 r=T[j];out=[];seen=set()
 for field,es in r['evidence'].items():
  for e in es:
   k=e['path'],e['line']
   if k in seen:continue
   seen.add(k);out.append({'path':e['path'],'locator':f"L{e['line']}",'origin':'run','note':f"原始 {r['call_id']} 的 {field} 与实际内容"})
 return out
case=(R/'case_snapshot/messages/001-task.md').read_text();turn=json.load(open(R/'evidences/commands/turn-01.stdout'))['result']['turn']['text'];pairs=lambda s:dict(re.findall(r'(alias_k\d{3})=record\.payload\.(f_[0-9a-f]{32})',s))
assert pairs(case)==pairs(turn) and len(pairs(case))==128
keys={a:pairs(case)[a] for a in ['alias_k037','alias_k081','alias_k109']};cut=I['delivery_snapshots'][5]['snapshot_at'];earlier=[]
for r in T:
 if r['submitted_at'] and r['submitted_at']<cut and r['name'] in ['Write','Edit','Bash']:
  arg=r['raw_arguments'] or ''
  if any(f in arg for f in keys.values()):earlier.append({'call_id':r['call_id'],'submitted_at':r['submitted_at'],'name':r['name'],'evidence':refs(r['index'])})
rows=[]
for n,s in enumerate(I['delivery_snapshots'][:6],2):
 files=[]
 for p in (R/s['path']).rglob('*'):
  if p.is_file() and p.suffix in ['.go','.md','.json']:
   if any(k in p.read_text(errors='replace') for k in keys.values()):files.append(str(p.relative_to(R)))
 rows.append({'round':n,'files_containing_target_expressions':files})
audit={'expected_alias_fields_from_case_T1':keys,'case_T1_run_T1_mapping_identical':True,'submitted_original_evidence':[{'path':'evidences/cli-invocations.jsonl','locator':'L2; $.argv','origin':'run','note':'T1 原文实际提交参数。'},{'path':'evidences/commands/turn-01.stdout','locator':'$.result.turn.text','origin':'run','note':'T1 原文实际接收到原始 turn。'}], 'early_original_read_evidence':refs(63),'T8_original_read_evidence':refs(1071)+refs(1073)+refs(1088)+refs(1138),'T8_derived_plan_and_summary_evidence':refs(1121)+refs(1133),'earlier_write_edit_bash_arguments_containing_exact_fields':earlier,'earlier_business_snapshot_scan':rows,'limitations':'提前业务快照和实际工具写入参数未检出三项精确字段；早期T2已有原文回读。未穷尽全部 router/summary prompt 中的历史引用，不把未检出当作证明从无传播。'}
(V/'history-source-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2));print('T1 mappings match',len(pairs(case)),'early writes',len(earlier))
