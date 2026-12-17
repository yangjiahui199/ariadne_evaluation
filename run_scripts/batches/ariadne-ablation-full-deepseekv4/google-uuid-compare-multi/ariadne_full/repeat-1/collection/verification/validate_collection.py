import json,re
from pathlib import Path
from datetime import datetime
import jsonschema
R=Path('../..').resolve();V=Path('.').resolve();d=json.load(open('candidate.json'));s=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'))
jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(d)
errors=[];count=0;file_cache={};json_cache={}

def resolve(obj,path):
 t=re.findall(r'\.([\w-]+)|\[(\d+)\]|\["([^"]+)"\]',path[1:])
 for a,b,c in t:
  obj=obj[int(b)] if b else obj[a or c]
 return obj

def walk(x):
 global count
 if isinstance(x,dict):
  if {'path','locator','origin','note'}<=set(x):
   count+=1;p=Path(x['path']);p=p if p.is_absolute() else R/p
   if not p.is_file():errors.append('missing file '+str(p));return
   loc=x['locator']
   if not loc:errors.append('missing locator '+str(p));return
   if p not in file_cache:file_cache[p]=p.read_text().splitlines()
   ls=file_cache[p]
   for a,b in re.findall(r'L(\d+)(?:-L?(\d+))?',loc):
    if not 1<=int(a)<=int(b or a)<=len(ls):errors.append('line locator '+str(p)+' '+loc)
   if loc.startswith('$'):
    try:
     if p not in json_cache:json_cache[p]=json.load(open(p))
     o=json_cache[p]
     for field in loc.split(';'):resolve(o,field.strip())
    except Exception as e:errors.append('JSON locator '+str(p)+' '+loc+' '+str(e))
   if 'tool-events.json' in str(p):errors.append('index cited as evidence '+str(p))
  for v in x.values():walk(v)
 elif isinstance(x,list):
  for v in x:walk(v)
walk(d)
ids=[a['attempt_id'] for a in d['stage_attempts']];assert len(ids)==len(set(ids));tasks=[a['task_id'] for a in d['stage_attempts'] if a['task_id']];assert len(tasks)==len(set(tasks));usage=[(a['session_id'],a['call_id']) for a in d['model_usage']];assert len(usage)==len(set(usage))
for delivery in d['deliveries']:
 for ref in delivery['stage_refs']:assert ref['attempt_id'] in ids
 assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in delivery['evidence'])
for a in d['stage_attempts']:
 if a['started_at'] and a['finished_at']:assert a['started_at']<=a['finished_at']
 if a['finished_at'] and a['result_observed_at']:assert datetime.fromisoformat(a['finished_at'].replace('Z','+00:00'))<=datetime.fromisoformat(a['result_observed_at'].replace('Z','+00:00'))
assert len(d['summary']['message_response_seconds'])==len(d['messages'])
assert len(d['summary']['delivery_elapsed_seconds'])==len(d['deliveries'])
assert len(d['summary']['stage_attempt_elapsed_seconds'])==len(ids)
report={'schema_valid':True,'evidence_reference_count':count,'locator_errors':errors,'messages':len(d['messages']),'deliveries':len(d['deliveries']),'attempts':len(ids),'requirements':len(d['requirement_checks']),'platform_tasks':len(tasks),'summary':d['summary']}
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='summary'},ensure_ascii=False))
print('stages',[(a['attempt_id'],a['stage'],a['message_order'],a['status']) for a in d['stage_attempts']]);print('deliveries',[(a['delivery_id'],a['started_at'],a['finished_at']) for a in d['deliveries']]);print('waits',[(a['stage'],len(a['waits']),a['coverage']) for a in d['ab_cd_wait_traces']]);print('summary',d['summary']['total_tokens'],d['summary']['platform_wait_seconds'])
if errors:raise SystemExit(1)
