import json,pathlib,hashlib
R=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve();I=json.loads((R/'collection/collect-input.json').read_text());P=pathlib.Path(I['output_file']);old=json.loads(P.read_text());new=json.loads(P.read_text());changes=[]
for d in new['deliveries']:
 for e in d['evidence']:
  if e['path']=='collection/collect-input.json' and e['origin']=='run':
   before=dict(e);e.update(path='evidences/messages.json',locator='$[0].turn_ended_at',note='运行器记录的交付轮结束与归档快照时点一致；run_start/run_end 检查窗边界直接采用入口 run 元数据。')
   changes.append({'action':'replace_reference','before':before,'after':dict(e)})
for a in new['stage_attempts']:
 kept=[]
 for e in a['evidence']:
  if e['path']=='case_snapshot/setups/go-homedir/homedir.go' and e['origin']=='run':
   changes.append({'action':'remove_reference','attempt_id':a['attempt_id'],'before':dict(e),'reason':'case 初始源码属于验收参考；此尝试已有原始运行中的基线快照、SHA-256 与编译结果证据。'})
  else:kept.append(e)
 a['evidence']=kept
assert len(changes)==2,changes
# All run facts and independent acceptance results stay identical.
for k in old:
 if k not in ['deliveries','stage_attempts']:assert old[k]==new[k],k
for x,y in zip(old['deliveries'],new['deliveries']):assert {k:v for k,v in x.items() if k!='evidence'}=={k:v for k,v in y.items() if k!='evidence'}
for x,y in zip(old['stage_attempts'],new['stage_attempts']):assert {k:v for k,v in x.items() if k!='evidence'}=={k:v for k,v in y.items() if k!='evidence'}
P.write_text(json.dumps(new,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
# Keep the collector's generator consistent with this repair.
p=V/'build_collection.py';s=p.read_text();s=s.replace("ev('collection/collect-input.json','$.run; $.delivery_snapshots[0]','run_start/run_end 检查窗口及运行器交付快照时点；archive_tree_sha256 不代替源码快照')", "ev('evidences/messages.json','$[0].turn_ended_at','运行器记录的交付轮结束与归档快照时点一致；run_start/run_end 检查窗边界直接采用入口 run 元数据。')")
s=s.replace(",ev('case_snapshot/setups/go-homedir/homedir.go','L1','本 case 给定未修改上游文件')",'');p.write_text(s)
(V/'origin-correction.json').write_text(json.dumps({'changes':changes,'run_facts_and_results_unchanged':True,'output_sha256':hashlib.sha256(P.read_bytes()).hexdigest()},ensure_ascii=False,indent=2)+'\n')
print(json.dumps(changes,ensure_ascii=False,indent=2))
# Add explicit provenance checks to the collector's validator.
p=V/'validate_collection.py';s=p.read_text();needle="   if p not in file_cache:file_cache[p]=p.read_text()";replacement="""   resolved=p.resolve()
   if o['origin']=='run':
    runtime_roots=[(R/src['path']).resolve() for src in I['sources']]+[pathlib.Path(I['workspace']).resolve()]
    assert any(resolved.is_relative_to(root) for root in runtime_roots),('non-runtime evidence marked as runtime',str(p))
   elif o['origin']=='collector':
    assert resolved.is_relative_to(V),('collector evidence outside verification_dir',str(p))
   if p not in file_cache:file_cache[p]=p.read_text()"""
assert needle in s;s=s.replace(needle,replacement);s=s.replace("'all_evidence_paths_and_line_locators_exist':True", "'all_evidence_paths_and_line_locators_exist':True,'all_evidence_origins_match_allowed_source_roots':True");p.write_text(s)
