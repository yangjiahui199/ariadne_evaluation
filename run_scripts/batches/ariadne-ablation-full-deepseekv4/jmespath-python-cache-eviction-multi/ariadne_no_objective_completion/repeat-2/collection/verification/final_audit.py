import json,datetime,re
from pathlib import Path
R=Path(__file__).resolve().parents[2];V=R/'collection/verification';c=json.load(open(V/'candidate.json'));x=json.load(open(V/'raw-tool-audit.json'));a=json.load(open(V/'ariadne-execution.json'));messages=json.load(open(R/'evidences/messages.json'))
sources=[]
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
 lines=p.read_text().splitlines();objects=[json.loads(s) for s in lines];timestamps=[b['timestamp'] for b in objects if b.get('timestamp')]
 if not timestamps:continue
 sources.append({'path':str(p.relative_to(R)),'locator':f'L1-L{len(lines)}','origin':'run','note':'Original complete archived session; root/child/business and runtime model actions are inspected for this message window','first':min(timestamps),'last':max(timestamps)})
coverage={}
for d in c['deliveries']:
 m=next(m for m in messages if any(v['delivery_id']==d['delivery_id'] and v['message_order']==m['message_order'] for v in c['stage_attempts']))
 files=[s for s in sources if s['first']<=d['cutoff_at'] and s['last']>=d['window_opened_at']]
 edits=[r for r in x if r['name'] in ['Edit','Write'] and any(r['arguments'].get('file_path','').endswith(n) for n in ['jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst','tests/test_search.py','tests/__init__.py']) and d['window_opened_at']<=r['submitted_at']<=d['cutoff_at']]
 coverage[d['delivery_id']]={'window_opened_at':d['window_opened_at'],'cutoff_at':d['cutoff_at'],'root_coverage':a['root_coverage'],'external_business_actions_complete':a['business_actions_complete'],'session_files':[{k:s[k] for k in ['path','locator','origin','note']} for s in files],'source_mutations':[{'call_id':r['call_id'],'session_id':r['session_id'],'turn_id':r['turn_id'],'file_path':r['arguments']['file_path'],'submitted_at':r['submitted_at'],'result_observed_at':r['result_observed_at'],'evidence':r['evidence']} for r in edits],'tool_call_count':sum(d['window_opened_at']<=r['submitted_at']<=d['cutoff_at'] for r in x)}
 d['evidence'].append({'path':'collection/verification/activity-coverage.json','locator':'$["'+d['delivery_id']+'"]','origin':'collector','note':'Window-by-window original session inventory, tool calls, actual source mutations and external coverage checks'})
 d['evidence'] += [{k:s[k] for k in ['path','locator','origin','note']} for s in files]
 d['evidence'].append({'path':'result.json','locator':'$.status; $.errors; $.model_call.exit_code','origin':'run','note':'Runner finished_with_errors, message failure list and last CLI exit error retained independently of successful business facts'})
(V/'activity-coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')
# Expand the two actual unittest executions in one container without duplicating command duration.
old=next(q for q in c['stage_attempts'] if q['parameters'].get('unit_test_executions')==2)
new=json.loads(json.dumps(old));new['attempt_id']=old['attempt_id']+'-verbose';new['status']='unknown';new['reason']='First of two actual required unittest executions in one command container. Verbose output truncated by grep/head; unittest exit code not retained, so success cannot be proved for this execution. Precise internal timing remains null.';new['parameters']['unit_test_subcommand_index']=1;new['parameters']['unit_test_executions']=1
old['attempt_id']+='-summary';old['parameters']['unit_test_subcommand_index']=2;old['parameters']['unit_test_executions']=1;old['reason']='Second actual required unittest execution in the same command container. Complete summary says Ran 55 tests, OK (skipped=1); success observed, but numeric unittest exit code was not retained. Precise internal start/finish are unknown; command interval is retained once as enclosing evidence.'
c['stage_attempts'].insert(c['stage_attempts'].index(old),new)
for d in c['deliveries']:
 for ref in list(d['stage_refs']):
  if ref['attempt_id']==old['attempt_id'].removesuffix('-summary'):
   ref['attempt_id']=old['attempt_id'];d['stage_refs'].append({'attempt_id':new['attempt_id'],'use':'current','reused_at':None,'evidence':new['evidence'][:2]})
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
c['summary']['stage_attempt_elapsed_seconds']=[{'attempt_id':q['attempt_id'],'seconds':round((dt(q['finished_at'])-dt(q['started_at'])).total_seconds(),6) if q['started_at'] and q['finished_at'] else None} for q in c['stage_attempts']]
reconcile=[]
for i in range(1,10):
 u=json.load(open(R/f'evidences/commands/turn-{i:02}.stdout'))['result']['usage'];raw=sum(q['input_tokens']+q['output_tokens'] for q in c['model_usage'] if q['message_order']==i);agg=u['input_tokens']+u['output_tokens'];reconcile.append({'message_order':i,'known_raw_per_call_tokens':raw,'cli_aggregate_input_plus_output':agg,'aggregate_minus_raw':agg-raw,'evidence':[{'path':f'evidences/commands/turn-{i:02}.stdout','locator':'$.result.usage','origin':'run','note':'Aggregate input/output compared with raw per-call usage; not independently added'}]})
(V/'usage-reconciliation.json').write_text(json.dumps(reconcile,ensure_ascii=False,indent=2)+'\n')
c['limitations'].append('Token coverage conflict: original CLI input+output aggregates total 39159183 vs 37348750 deduplicated per-call tokens. Excess is T1=31543, T2=1599814, T5=74520, T6=104556; T3/T4/T7/T8/T9 agree. Aggregate total_tokens fields are 0 despite nonzero input/output. See collection/verification/usage-reconciliation.json $ and original commands/turn-01/02/05/06.stdout $.result.usage. Missing/overlapping aggregate scope cannot be uniquely assigned, so known per-call total is retained and completeness stays false; no residual usage was fabricated.')
c['limitations'].append('Local timer inconsistency: e.g. original T2 unittest output reports 0.129s while CommandExecution ms interval is 0.109s; reported test elapsed is not substituted for command boundaries. External manifest/attempt ends match each other but node completion/result availability occurs later; internal command/action boundaries remain authoritative and external times are only navigation evidence.')
# Exhaustively validate all formal evidence refs, every original file locator and unique IDs.
import sys
sys.path.insert(0,str(V/'collector-deps'));import jsonschema
schema=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'));jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(c)
count=0;cache={}
def walk(obj):
 global count
 if isinstance(obj,dict):
  if {'path','locator','origin','note'}<=set(obj):
   p=R/obj['path'];assert p.exists(),obj;assert obj['locator'],obj
   count+=1
   match=re.match(r'L(\d+)(?:-L?(\d+))?',obj['locator'])
   if match:
    if str(p) not in cache:cache[str(p)]=len(p.read_text().splitlines())
    assert 1<=int(match[1])<=int(match[2] or match[1])<=cache[str(p)],obj
  for v in obj.values():walk(v)
 elif isinstance(obj,list):
  for v in obj:walk(v)
walk(c)
ids={q['attempt_id'] for q in c['stage_attempts']};assert len(ids)==len(c['stage_attempts'])
for d in c['deliveries']:assert all(q['attempt_id'] in ids for q in d['stage_refs'])
assert c['summary']['total_tokens']==sum(q['input_tokens']+q['output_tokens'] for q in c['model_usage'])
assert len(c['messages'])==len(c['summary']['message_response_seconds'])==9
assert len(c['deliveries'])==len(c['summary']['delivery_elapsed_seconds'])==7
assert len(c['stage_attempts'])==len(c['summary']['stage_attempt_elapsed_seconds'])
(V/'candidate.json').write_text(json.dumps(c,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
validation={'schema':'case_snapshot/evaluation/collected.schema.json','schema_valid':True,'evidence_references_checked':count,'message_count':len(c['messages']),'delivery_count':len(c['deliveries']),'stage_attempt_count':len(c['stage_attempts']),'requirement_check_count':len(c['requirement_checks']),'summary_coverage_valid':True,'ids_and_refs_valid':True,'output_file':'collection/verification/candidate.json'}
(V/'validation.log').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n');print(json.dumps(validation,ensure_ascii=False))
