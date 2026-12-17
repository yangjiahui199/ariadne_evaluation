import pathlib,json,shutil,hashlib
v=pathlib.Path('.').resolve();b=v.parents[1];inp=b/'collection/collect-input.json';config=json.loads(inp.read_text());out=pathlib.Path(config['output_file']);data=json.loads(out.read_text())
entry=v/'collect-input-reference.json';baseline=v/'copies/original-baseline/tests/test_parser.py';baseline.parent.mkdir(parents=True,exist_ok=True)
shutil.copyfile(inp,entry);shutil.copyfile(b/'case_snapshot/setups/jmespath.py/tests/test_parser.py',baseline)
changes=[]
def walk(x,loc='$'):
 if isinstance(x,dict):
  if {'path','locator','origin','note'}<=set(x):
   p=pathlib.Path(x['path']);absolute=p if p.is_absolute() else b/p
   if absolute.resolve()==inp.resolve():
    old=dict(x);x['path']=str(entry.relative_to(b));x['origin']='collector';x['note']='收集阶段逐字复制运行器采证入口 collection/collect-input.json 的只读副本；用于回指原始记录的本轮快照路径与时间，归档哈希不替代源码快照。';changes.append({'location':loc,'before':old,'after':dict(x)})
   elif absolute.resolve()==(b/'case_snapshot/setups/jmespath.py/tests/test_parser.py').resolve():
    old=dict(x);x['path']=str(baseline.relative_to(b));x['origin']='collector';x['note']='收集阶段逐字复制 case_snapshot/setups/jmespath.py/tests/test_parser.py 的只读副本；与候选比较旧用例断言，不视作运行时业务记录。';changes.append({'location':loc,'before':old,'after':dict(x)})
  for k,z in x.items():walk(z,loc+'.'+k)
 elif isinstance(x,list):
  for n,z in enumerate(x):walk(z,loc+f'[{n}]')
walk(data)
# Only origin/path/note fields of evidence references change.
old=json.loads(out.read_text())
for key in ['run','summary','limitations']:
 assert data[key]==old[key]
for key in ['messages','deliveries','stage_attempts','ab_cd_wait_traces','completion_interceptions','requirement_checks','model_usage']:
 def erase_refs(x):
  if isinstance(x,dict):return {k:erase_refs(z) for k,z in x.items() if k!='evidence'}
  if isinstance(x,list):return [erase_refs(z) for z in x]
  return x
 assert erase_refs(data[key])==erase_refs(old[key]),key
out.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
report={'changes':changes,'copy_checks':[{'source':str(src.relative_to(b)),'copy':str(dst.relative_to(b)),'sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'identical':src.read_bytes()==dst.read_bytes()} for src,dst in [(inp,entry),(b/'case_snapshot/setups/jmespath.py/tests/test_parser.py',baseline)]],'preserved_business_fields':True}
(v/'origin-repair-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
# Repair the collector generator as well so it cannot reintroduce these references.
p=v/'build_collection.py';s=p.read_text();s=s.replace("ev('collection/collect-input.json',f'$.delivery_snapshots[{list(DORD).index(OD[o])}]','运行器保留的本轮快照路径与快照时间；归档哈希不替代源码快照')", "ev('collection/verification/collect-input-reference.json',f'$.delivery_snapshots[{list(DORD).index(OD[o])}]','收集阶段逐字复制运行器采证入口 collection/collect-input.json 的只读副本；原始快照路径与时间，归档哈希不替代源码快照','collector')")
s=s.replace("ev('case_snapshot/setups/jmespath.py/tests/test_parser.py','L321-L351','原始旧用例的断言与候选对比；没有增加跳过、削弱旧断言')", "ev('collection/verification/copies/original-baseline/tests/test_parser.py','L321-L351','收集阶段逐字复制 case 原始旧用例用于断言对比','collector')")
p.write_text(s)
print(json.dumps({'evidence_references_corrected':len(changes),'copies_identical':all(c['identical'] for c in report['copy_checks']),'business_fields_preserved':True},ensure_ascii=False))
