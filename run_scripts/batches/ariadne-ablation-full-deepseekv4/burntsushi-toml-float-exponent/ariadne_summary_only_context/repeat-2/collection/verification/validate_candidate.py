import json,pathlib,sys,hashlib
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import read_candidate,make_validator
root=pathlib.Path('../..').resolve();ver=pathlib.Path('.').resolve()
input_path=root/'collection/collect-input.json';inp=json.load(input_path.open())
schema=json.load(open(root/'case_snapshot/evaluation/collected.schema.json'))
criteria=json.load(open(root/'case_snapshot/evaluation/scoring.json'))
messages={m['message_order']:m for m in json.load(open(inp['messages_file']))}
idx=json.load(open(inp['tool_events_file']))
# Call only the caller's read-only candidate validation, not its runner or scoring entry points.
c=read_candidate(pathlib.Path(inp['output_file']),ver,make_validator(schema),inp['run'],messages,criteria,root,event_index=idx)
print('Full caller validation passed: schema, run/messages, deliveries/requirements, facts/summary, operational records, Completion, evidence origins/locators, raw Ariadne history, local timing.')
# Verify every JSON-path locator as well as caller-validated line references.
def rows(v):
 if isinstance(v,dict):
  if {'origin','locator','path','note'}<=v.keys():yield v
  else:
   for x in v.values():yield from rows(x)
 elif isinstance(v,list):
  for x in v:yield from rows(x)
import re
checked=set()
for e in rows(c):
 key=e['path'],e['locator']
 if key in checked:continue
 checked.add(key)
 if not e['path'].endswith('.json') or not e['locator'].startswith('$'):continue
 j=json.load(open(root/e['path']))
 for frag in e['locator'].split(';'):
  frag=frag.strip()
  if not frag.startswith('$'):continue
  vals=[j]
  for field,index in re.findall(r'\.([A-Za-z0-9_]+)|\[([0-9*]+)\]',frag[1:]):
   nxt=[]
   for v in vals:
    if field and isinstance(v,dict) and field in v:nxt.append(v[field])
    elif index and isinstance(v,list):
     if index=='*':nxt.extend(v)
     elif int(index)<len(v):nxt.append(v[int(index)])
   vals=nxt
  assert vals,(e['path'],frag)
assert (ver/'runner-input-evidence.json').read_bytes()==input_path.read_bytes()
assert c['run']==inp['run']
print('All JSON field locators exist; runner input copy is byte-identical; no scores produced.')
result={'validation_method':'Caller read_candidate + JSON field locator validation','candidate_file':str(pathlib.Path(inp['output_file']).relative_to(root)),'candidate_sha256':hashlib.sha256(pathlib.Path(inp['output_file']).read_bytes()).hexdigest(),'candidate_valid':True,'unique_evidence_references_checked':len(checked),'run_matches_original_input':True,'runner_input_copy_identical':True,'messages':len(c['messages']),'deliveries':len(c['deliveries']),'stage_attempts':len(c['stage_attempts']),'requirement_checks':len(c['requirement_checks'])}
(ver/'full-validation-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
