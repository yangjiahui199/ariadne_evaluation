import json,pathlib,re,collections
from datetime import datetime
import jsonschema
from decimal import Decimal
from collection_time import seconds, interval_union
r=pathlib.Path('../..').resolve();i=json.loads((r/'collection/collect-input.json').read_text());p=pathlib.Path(i['output_file']);c=json.loads(p.read_text());s=json.loads((r/'case_snapshot/evaluation/collected.schema.json').read_text());jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(c)
errors=[];linecounts={};refs=0;jsoncache={};pointer_checks=0

def pointer_exists(document, pointer):
 nodes=[document]
 for key,index in re.findall(r"\.([A-Za-z_][A-Za-z_0-9]*)|\[([0-9*:]+)\]", pointer[1:]):
  nxt=[]
  for node in nodes:
   if key:
    if isinstance(node,dict) and key in node:nxt.append(node[key])
   elif isinstance(node,list):
    if index=="*":nxt.extend(node)
    elif ":" in index:
     begin,end=index.split(":");nxt.extend(node[int(begin or 0):int(end) if end else len(node)])
    elif int(index)<len(node):nxt.append(node[int(index)])
  nodes=nxt
  if not nodes:return False
 return bool(nodes)


def visit(x):
 global refs,pointer_checks
 if isinstance(x,dict):
  if set(x)=={'path','locator','origin','note'}:
   refs+=1;q=pathlib.Path(x['path']);q=q if q.is_absolute() else r/q
   if not q.exists():errors.append('missing evidence '+x['path']);return
   if not x['locator']:errors.append('null locator '+x['path']);return
   for m in re.finditer(r'(?<!\w)L(\d+)(?:-L?(\d+))?',x['locator']):
    if q.is_file():
     if str(q) not in linecounts:linecounts[str(q)]=sum(1 for _ in q.open())
     if int(m.group(1))<1 or int(m.group(2) or m.group(1))>linecounts[str(q)]:errors.append('line out of range '+x['path']+' '+x['locator']+' total='+str(linecounts[str(q)]))
   if x['origin']=='collector' and not x['path'].startswith('collection/verification/'):
    errors.append('collector evidence outside verification '+x['path'])
   pointers=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[[0-9*:]+\])+',x['locator'])
   if pointers:
    if str(q) not in jsoncache:
     if q.suffix=='.jsonl':jsoncache[str(q)]=[json.loads(line) for line in q.open()]
     else:jsoncache[str(q)]=json.loads(q.read_text())
    doc=jsoncache[str(q)]
    if q.suffix=='.jsonl':
     matches=list(re.finditer(r'(?<!\w)L(\d+)(?:-L?(\d+))?',x['locator']))
     selected=[]
     for match in matches:selected.extend(doc[int(match.group(1))-1:int(match.group(2) or match.group(1))])
     documents=selected or doc
    else:documents=[doc]
    for pointer in pointers:
     pointer_checks+=1
     if not any(pointer_exists(document,pointer) for document in documents):errors.append('missing JSON locator '+x['path']+' '+pointer)
   if x['path']=='collection/tool-events.json':errors.append('navigation used as evidence')
  for v in x.values():visit(v)
 elif isinstance(x,list):
  for v in x:visit(v)
visit(c)
ids=[z['attempt_id'] for z in c['stage_attempts']];assert len(ids)==len(set(ids));tasks=[z['task_id'] for z in c['stage_attempts'] if z['task_id']];assert len(tasks)==len(set(tasks))
for d in c['deliveries']:
 for sr in d['stage_refs']:assert sr['attempt_id'] in ids
for w in c['ab_cd_wait_traces']:
 assert w['attempt_id'] in ids
 a=next(a for a in c['stage_attempts'] if a['attempt_id']==w['attempt_id']);assert a['task_id']==w['task_id'] and a['stage']==w['stage']
 for z in w['waits']:
  if z['lower_bound_seconds'] is not None and z['upper_bound_seconds'] is not None:assert z['lower_bound_seconds']<=z['upper_bound_seconds']
for check in c['requirement_checks']:assert check['source_snapshot']==c['deliveries'][0]['source_snapshot']
assert c['run']==i['run']
for a in c['stage_attempts']:
 if a['started_at'] and a['finished_at']:assert datetime.fromisoformat(a['started_at'].replace('Z','+00:00'))<=datetime.fromisoformat(a['finished_at'].replace('Z','+00:00'))
 if a['result_observed_at']:assert a['result_observed_at']<=c['run']['ended_at']
assert set(x['message_order'] for x in c['messages'])=={1}
sc=json.loads((r/'case_snapshot/evaluation/scoring.json').read_text());assert {(d['delivery_id'],rid) for d in sc['deliveries'] for rid in d['requirement_ids']}=={(x['delivery_id'],x['requirement_id']) for x in c['requirement_checks']}
assert [x['attempt_id'] for x in c['summary']['stage_attempt_elapsed_seconds']]==ids
assert c['summary']['total_tokens']==sum(z['input_tokens']+z['output_tokens'] for z in c['model_usage'])
assert len({(z['session_id'],z['call_id']) for z in c['model_usage']})==len(c['model_usage'])
# Recompute every summary independently from the serialized facts.
def duration(a,b):
 return None if a is None or b is None else seconds(b)-seconds(a)
def check_numeric(actual,expected,name):
 if expected is None:
  if actual is not None:errors.append(name+' expected null')
 elif actual is None or abs(Decimal(str(actual))-expected)>Decimal('0.000001'):
  errors.append(name+' does not match facts')
check_numeric(c['summary']['wall_time_seconds'],duration(c['run']['started_at'],c['run']['ended_at']),'wall_time_seconds')
for summary_key,rows,id_key,start_key,end_key in [
 ('message_response_seconds',c['messages'],'message_order','sent_at','responded_at'),
 ('delivery_elapsed_seconds',c['deliveries'],'delivery_id','started_at','finished_at'),
 ('stage_attempt_elapsed_seconds',c['stage_attempts'],'attempt_id','started_at','finished_at')]:
 values=c['summary'][summary_key]
 if len(values)!=len(rows):errors.append(summary_key+' does not cover all facts')
 for fact,result in zip(rows,values):
  if fact[id_key]!=result[id_key]:errors.append(summary_key+' identifier mismatch')
  check_numeric(result['seconds'],duration(fact[start_key],fact[end_key]),summary_key+':'+str(fact[id_key]))
platform_intervals=[(seconds(a['submitted_at']),seconds(a['finished_at'] or c['run']['ended_at'])) for a in c['stage_attempts'] if a['task_id']]
expected_wait=sum((b-a for a,b in interval_union(platform_intervals)),Decimal(0))
check_numeric(c['summary']['platform_wait_seconds'],expected_wait,'platform_wait_seconds')
# Check every model usage field against its original per-call record, not the aggregate alone.
for usage in c['model_usage']:
 evidence=usage['evidence'][0];doc=jsoncache[str(r/evidence['path'])]
 line=int(re.search(r'L(\d+)',evidence['locator']).group(1));payload=doc[line-1]['payload']
 if usage['session_id']!=payload['session_id'] or usage['call_id']!=payload['turn_id']+':'+payload['response_id']:
  errors.append('model usage identity differs from original record')
 for field in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
  if usage[field]!=payload['usage'].get(field):errors.append('model usage '+field+' differs from original record')
# Match local submission and observation times to the original session/turn/call association.
index=json.loads((r/'collection/tool-events.json').read_text())['records']
indexed={(a['session_id'],a['turn_id'],a['call_id']):a for a in index}
for fact in c['stage_attempts']:
 parameters=fact['parameters'];ref=parameters.get('tool_event_ref') or parameters.get('submission_tool_event_ref')
 if not ref:continue
 key=tuple(ref[k] for k in ['session_id','turn_id','call_id'])
 if key not in indexed:errors.append('stage tool reference is absent from original index');continue
 tool=indexed[key];submission=tool['evidence']['submitted_at'][0]
 original=json.loads((r/submission['path']).read_text().splitlines()[submission['line']-1])
 if fact['submitted_at']!=original['timestamp']:errors.append('stage submitted_at differs from original function_call')
 if ref['scope'] in ['stage_command','command_container'] and not fact['task_id'] and fact['result_observed_at']!=tool['result_observed_at']:
  errors.append('local result observation differs from original function_call_output')
# Check exact local execution intervals and full platform terminal responses.
def original_row(ref):
 filename=str(r/ref['path'])
 if filename not in jsoncache:jsoncache[filename]=[json.loads(line) for line in (r/ref['path']).open()]
 return jsoncache[filename][ref['line']-1]
def millis(value):
 from datetime import timezone
 return datetime.fromtimestamp(value/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def json_objects(text):
 decoder=json.JSONDecoder();offset=0
 while offset<len(text):
  match=re.search(r'[\[{]',text[offset:])
  if not match:break
  offset+=match.start()
  try:document,end=decoder.raw_decode(text,offset);offset=end;yield document
  except ValueError:offset+=1
for fact in c['stage_attempts']:
 parameters=fact['parameters'];ref=parameters.get('tool_event_ref') or parameters.get('submission_tool_event_ref')
 if ref and ref['scope']=='stage_command' and not fact['task_id']:
  tool=indexed[tuple(ref[k] for k in ['session_id','turn_id','call_id'])]
  records=[original_row(item) for item in tool['evidence'].get('finished_at',[])]
  records=[row for row in records if row.get('payload',{}).get('type')=='item_completed']
  if records:
   payload=records[-1]['payload']
   for field,original_field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
    if payload.get(original_field) is not None and fact[field]!=millis(payload[original_field]):errors.append('local '+field+' differs from actual CommandExecution '+fact['attempt_id'])
 if ref and ref['scope']=='command_container' and not fact['task_id']:
  if fact['started_at'] is not None or fact['finished_at'] is not None:
   errors.append('complex command supplies exact stage timing '+fact['attempt_id'])
  interval=parameters.get('command_interval')
  if not isinstance(interval,dict):errors.append('complex command loses original command interval '+fact['attempt_id'])
  else:
   tool=indexed[tuple(ref[k] for k in ['session_id','turn_id','call_id'])]
   records=[original_row(item) for item in tool['evidence'].get('finished_at',[])]
   records=[row for row in records if row.get('payload',{}).get('type')=='item_completed']
   if not records:errors.append('complex command lacks original CommandExecution '+fact['attempt_id'])
   else:
    payload=records[-1]['payload']
    for field,original_field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
     if payload.get(original_field) is not None and interval.get(field)!=millis(payload[original_field]):errors.append('command interval '+field+' differs from original CommandExecution '+fact['attempt_id'])
    if parameters.get('command_exit_code')!=payload['item'].get('exit_code'):errors.append('command exit differs from original CommandExecution '+fact['attempt_id'])
    check_numeric(parameters.get('command_interval_elapsed_seconds'),duration(interval.get('started_at'),interval.get('finished_at')),'command_interval_elapsed_seconds:'+fact['attempt_id'])
 # Verify semantic scope, rather than treating navigation scope_hint as an acceptance result.
 if ref and not fact['task_id']:
  command=parameters.get('command','')
  multiple_actions=('-m pip install' in command and 'mktemp' in command) or fact['stage'] in {'test_dependency_setup','tool_setup'} or ('xxd ci-fixtures/legacy-pytest.ini' in command and 'git log' in command) or (fact['stage']=='ci.rule_check' and 'git status' in command and 'git diff' in command)
  direct_fixture_diagnosis=('od -c ci-fixtures/legacy-pytest.ini' in command and 'git status --short ci-fixtures/' in command)
  if direct_fixture_diagnosis and ref['scope']!='stage_command':errors.append('direct fixture diagnosis incorrectly marked as mixed command '+fact['attempt_id'])
  if multiple_actions and ref['scope']!='command_container':errors.append('mixed or opaque command incorrectly marked as exact stage action '+fact['attempt_id'])
 if fact['task_id']:
  terminal=[]
  for proof in fact['evidence']:
   if '$.payload.output' not in proof['locator']:continue
   match=re.search(r'L(\d+)',proof['locator'])
   if not match:continue
   row=original_row({'path':proof['path'],'line':int(match.group(1))})
   for document in json_objects(row['payload']['output']):
    if isinstance(document,dict) and document.get('id')==fact['task_id'] and document.get('result'):
     terminal.append((row,document))
  if not terminal:errors.append('platform attempt lacks original complete terminal response '+fact['attempt_id'])
  else:
   row,document=terminal[0]
   for field in ['started_at','finished_at']:
    if fact[field]!=document[field]:errors.append('platform '+field+' differs from actual terminal '+fact['attempt_id'])
   if fact['result_observed_at']!=row['timestamp']:errors.append('platform observation differs from received terminal response '+fact['attempt_id'])
   if fact['platform_status']!=document['status'] or parameters['platform_result']!=document['result']:errors.append('platform terminal fields differ from original response '+fact['attempt_id'])
   if fact['artifact_id']!=document['result'].get('artifact',document['parameters'].get('candidate',fact['artifact_id'])):errors.append('platform artifact differs from original terminal '+fact['attempt_id'])
messages=json.loads((r/'evidences/messages.json').read_text())
for fact,original in zip(c['messages'],messages):
 for field in ['message_order','sent_at','received_at','responded_at']:
  if fact[field]!=original[field]:errors.append('message '+field+' differs from runner evidence')
for delivery in c['deliveries']:
 snapshot=next(x for x in i['delivery_snapshots'] if x['delivery_id']==delivery['delivery_id'])
 if delivery['snapshot_at']!=snapshot['snapshot_at']:errors.append('delivery snapshot_at differs from original archive')
 if delivery['window_opened_at']!=c['run']['started_at'] or delivery['cutoff_at']!=c['run']['ended_at']:errors.append('declared run_start/run_end window differs from runner evidence')
print('JSON POINTER CHECKS',pointer_checks,'RECOMPUTED PLATFORM WAIT',str(expected_wait))
print('EVIDENCE REFERENCES',refs,'DISTINCT TEXT FILES',len(linecounts));print('ERRORS',json.dumps(errors,ensure_ascii=False));print('OUTPUT BYTES',p.stat().st_size)
log={'schema_valid':True,'checks':['all declared messages/deliveries/requirements retained','unique attempts and platform task IDs','all stage/wait references resolve','UTC timestamps and temporal associations','summary covers every item and token totals deduplicated','all evidence paths, line ranges and explicit JSON locators exist','every summary recomputed from serialized facts','every usage field checked against original per-call record','stage submission and observation matched by session/turn/call','exact local CommandExecution timing and full platform terminal fields verified','all mixed or opaque local commands retain original command intervals without claiming exact substage timing','messages and delivery windows match runner evidence','navigation index never used as runtime evidence'],'evidence_reference_count':refs,'json_pointer_check_count':pointer_checks,'recomputed_platform_wait_seconds':str(expected_wait),'errors':errors,'output_file':str(p)}
pathlib.Path('validation-report.json').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
if errors:raise SystemExit(1)
