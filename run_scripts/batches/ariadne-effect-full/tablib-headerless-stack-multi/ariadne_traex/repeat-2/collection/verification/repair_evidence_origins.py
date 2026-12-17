import copy,json,pathlib
V=pathlib.Path.cwd();inp=json.load(open(V.parent/'collect-input.json'));R=pathlib.Path(inp['run_dir']);p=pathlib.Path(inp['output_file']);before=json.loads(p.read_text());after=copy.deepcopy(before)
archived=json.load(open(R/'evidences/collect-input.json'))
assert archived['run']==inp['run']
assert archived['sessions']==inp['sessions']
assert archived['delivery_snapshots']==inp['delivery_snapshots']
changes=[]
def visit(x,loc='$'):
 if isinstance(x,dict):
  if set(['path','locator','origin','note'])<=set(x) and x['path']=='collection/collect-input.json':
   assert x['origin']=='run'
   changes.append({'location':loc+'.path','before':x['path'],'after':'evidences/collect-input.json','locator':x['locator']})
   x['path']='evidences/collect-input.json'
  for k,v in x.items():visit(v,loc+'.'+k)
 elif isinstance(x,list):
  for i,v in enumerate(x):visit(v,loc+'['+str(i)+']')
visit(after)
assert len(changes)==9
# Verify the patch changes only the nine evidence paths.
restored=copy.deepcopy(after)
def restore(x):
 if isinstance(x,dict):
  if set(['path','locator','origin','note'])<=set(x) and x['path']=='evidences/collect-input.json':x['path']='collection/collect-input.json'
  for v in x.values():restore(v)
 elif isinstance(x,list):
  for v in x:restore(v)
restore(restored)
assert restored==before
p.write_text(json.dumps(after,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
generator=V/'collect_run.py';s=generator.read_text();assert s.count("'collection/collect-input.json'")==2;generator.write_text(s.replace("'collection/collect-input.json'","'evidences/collect-input.json'"))
report={'diagnostic_path':'collection/validation-error.json','reason':'non-runtime evidence marked as runtime: collection/collect-input.json','verified_archived_input':'evidences/collect-input.json','archived_run_sessions_and_delivery_snapshots_equal_to_input':True,'changes':changes,'other_candidate_values_unchanged':True}
(V/'evidence-origin-repair.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'repaired_evidence_references':len(changes),'runtime_source':'evidences/collect-input.json','other_candidate_values_unchanged':True},ensure_ascii=False))
