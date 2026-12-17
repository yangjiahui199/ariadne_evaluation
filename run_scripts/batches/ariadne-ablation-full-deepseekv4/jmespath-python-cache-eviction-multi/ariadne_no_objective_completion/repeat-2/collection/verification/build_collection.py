import json,re,datetime,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];V=R/'collection/verification'
def read(p):return json.load(open(R/p))
def ev(p,l,n,origin='run'):return {'path':p,'locator':l,'origin':origin,'note':n}
def uniq(es):return list({(e['path'],e['locator'],e['origin'],e['note']):e for e in es}.values())
I=read('collection/collect-input.json');S=read('case_snapshot/evaluation/scoring.json');M=read('evidences/messages.json');X=read('collection/verification/raw-tool-audit.json');A=read('collection/verification/ariadne-execution.json');H=read('collection/verification/snapshot-audit.json')
D={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}; SNAP={m:H[d]['source_snapshot'] for m,d in D.items()}
C={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
EX='collection/verification/ariadne-execution.json'
def ext(m):return ev(EX,'$.nodes[?(@.message_order=='+str(m)+')]; $.routes[?(@.message_order=='+str(m)+')]; $.root_coverage; $.business_actions_complete','External router → batch → node history and session mappings, including invalidations','collector')
# Every original CLI invocation and its stdout is verified, regardless of nonzero exit.
cmds=[json.loads(l) for l in open(R/'evidences/commands.jsonl')];clis=[json.loads(l) for l in open(R/'evidences/cli-invocations.jsonl')]
cli_audit=[];ce=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.allow_waiting_for_multi_turn','Intended ablation settings; corroborated by actual calls')]
for j,a in enumerate(clis,1):
 b=read(a['stdout_path']);assert '--no-objective-runtime' in a['argv'] and a['accepted'] is True
 matches=[(ln,c) for ln,c in enumerate(cmds,1) if c.get('argv')==a['argv']];assert len(matches)==1
 ln,c=matches[0];assert '--no-objective-runtime' in c['argv']
 if a['command']=='start':assert b['command']=='start' and b['session_id']==a['session_id'] and b['status']=='idle'
 else:
  k=j-1;rr=b['result'];assert rr['session_id']==a['session_id']==M[k-1]['session_id'];assert rr['turn']['turn_id']==M[k-1]['turn_id'];assert rr['status'] in ['failed','success'];assert rr['turn']['created_at']==M[k-1]['received_at']
  assert c['name']==f'turn-{k:02}'
 ce += [ev('evidences/commands.jsonl',f'L{ln}-L{ln+1}','CLI argv includes disabling flag; process return and error preserved'),ev('evidences/cli-invocations.jsonl',f'L{j}','CLI accepted invocation and verified response'),ev(a['stdout_path'],'$.session_id; $.status' if a['command']=='start' else '$.result.session_id; $.result.turn; $.result.status','Raw valid session/turn response even for exit code 1')]
 cli_audit.append({'line':j,'command':a['command'],'accepted':a['accepted'],'exit_code':a['exit_code'],'session_id':a['session_id'],'stdout_path':a['stdout_path'],'status':b.get('status',b.get('result',{}).get('status'))})
(V/'cli-audit.json').write_text(json.dumps(cli_audit,ensure_ascii=False,indent=2)+'\n')
C['completion_interceptions']={'coverage':'not_applicable','events':[],'reason':'All 1 start + 9 submit invocations contain --no-objective-runtime and were CLI accepted; raw session/turn/status responses corroborate this. Requested parameters are not evidence of reading Runtime.context.','evidence':ce}
# Raw Ariadne turn/output events for message association, without substituting node times.
ari=next((R/'evidences/ariadne/sessions').iterdir());event_path=str((ari/'events.jsonl').relative_to(R)); events=[json.loads(l) for l in open(ari/'events.jsonl')]
for k,m in enumerate(M):
 es=[ev('evidences/messages.json',f'$[{k}]','Runner-recorded sent/received/responded and true terminal boundary; failed is a valid terminal state'),ev(f'evidences/commands/turn-{k+1:02}.stdout','$.result.status; $.result.turn; $.result.outputs','Raw CLI result, session and turn verified')]
 tids=[(ln,b) for ln,b in enumerate(events,1) if m['turn_id'] in json.dumps(b)]
 # cite actual first & terminal routing events, not arbitrary IDs.
 for ln,b in (tids[:1]+tids[-2:]):es.append(ev(event_path,f'L{ln}',f'Original event matching turn {m["turn_id"]}'))
 C['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':es})
assert len(C['messages'])==9
for i in range(1,9):assert M[i]['sent_at']>=M[i-1]['turn_ended_at']
# Local actions are correlated using raw session+turn+call. Sequence boundaries are internal observed actions.
def toolref(r,scope):return {k:r[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def add(stage,m,rs,aid,reason,status='passed',scope='action_sequence',source=None,finish=None,params=None):
 r0=rs[0];rl=rs[-1];evidence=uniq([e for r in rs for e in r['evidence']]);
 if m in D:evidence += [ev('collection/verification/snapshot-audit.json',f'$["{D[m]}"]','Candidate content hash and source scope; derived from this delivery archive','collector')]
 par={'tool_event_ref':toolref(r0,scope),'action_tool_refs':[toolref(r,scope) for r in rs],'commands':[r['command'] for r in rs if r['name']=='Bash']};par.update(params or {})
 a={'delivery_id':D.get(m),'message_order':m,'stage':stage,'attempt_id':aid,'source_snapshot':source if source is not None else SNAP.get(m),'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':r0['submitted_at'],'started_at':r0['started_at'],'finished_at':rl['finished_at'] if finish is None else finish,'result_observed_at':rl['result_observed_at'],'parameters':par,'reason':reason,'evidence':evidence}
 C['stage_attempts'].append(a);return a
# Analysis: current requirement/source reads → actual plan edits and gate validation.
analyses=[(2,33,58,2),(3,178,206,5),(4,359,401,8),(6,512,545,12),(7,636,677,15),(8,780,793,18)]
for m,lo,hi,ni in analyses:
 sid=A['nodes'][ni]['attempts'][0]['session_id'];rs=[r for r in X[lo:hi+1] if r['session_id']==sid and (r['name'] in ['Read','Write','Edit'] or r['name']=='Bash')]
 # Exclude foreign-run searches and workflow instruction reads from business action boundaries.
 rs=[r for r in rs if not any(z in r['arguments'].get('file_path','') for z in ['/.ariadne/','/.trae/']) and not any(z in r['command'] for z in ['repeat-1','ariadne_full','ariadne_skill_only'])]
 a=add('requirement_analysis',m,rs,f'analysis-T{m}','Actual current requirement/plan and source reads, acceptance/constraint analysis, and resulting plan/gate verification. T8 analyzes cumulative source/tests and existing acceptance; no implementation required. Internal action sequence only; not node duration.')
 a['parameters']['ariadne_node_ref']=A['nodes'][ni]['node_ref'];a['evidence']+=A['nodes'][ni]['evidence'][:2]+[ext(m)]
# Implementation phases (including an actual verification of already-present regressions in T6).
for m,lo,hi,ni in [(2,63,109,3),(3,221,257,6),(4,409,448,9),(6,553,590,13),(7,682,704,16)]:
 sid=A['nodes'][ni]['attempts'][0]['session_id'];rs=[r for r in X[lo:hi+1] if r['session_id']==sid]
 rs=[r for r in rs if not any(z in r['arguments'].get('file_path','') for z in ['/.ariadne/','/.trae/'])]
 a=add('implementation',m,rs,f'implementation-T{m}','Actual source/test/documentation read, edit and content verification sequence; archived delivery proves candidate implementation. T6 inspects already-added regressions and updates implementation records without new source edits; requirement correctness is assessed independently.')
 a['parameters']['ariadne_node_ref']=A['nodes'][ni]['node_ref'];a['evidence']+=A['nodes'][ni]['evidence'][:2]+[ext(m)]
# Reviews: source/diff analysis + original report creation. Write/Edit lack CommandExecution finish times.
for m,lo,hi,ni,report in [(2,126,140,4,'0001'),(3,282,344,7,'0002'),(4,469,481,10,'0002'),(6,596,613,14,'0003'),(7,736,757,17,'0004'),(8,776,803,18,'0005'),(9,844,870,19,'0006')]:
 sid=A['nodes'][ni]['attempts'][0]['session_id'];rs=[r for r in X[lo:hi+1] if r['session_id']==sid]
 rs=[r for r in rs if r['name']=='Read' and any(z in r['arguments'].get('file_path','') for z in ['/jmespath/','/tests/','CHANGELOG.rst','implementation','requirement-plans/plan']) or r['name'] in ['Write','Edit'] and 'rule-review/' in r['arguments'].get('file_path','') or r['name']=='Bash' and any(z in r['command'] for z in ['git diff','git status','git --','cur_m','review snapshot','snapshot manifest'])]
 a=add('ci.rule_check',m,rs,f'review-T{m}','Actual review of candidate source/tests/docs and allowed-change scope, corroborated by original report and archived diff. Only three permitted files differ from baseline. Reports may miss functional defects; requirement checks separately expose them. Report Write/Edit has no precise execution completion timestamp; finished_at remains null.')
 
 if any(r['name'] in ['Write','Edit'] for r in rs):a['finished_at']=None
 else:a['reason']='Actual current candidate source reads, diff and allowed-scope review; no newly written review report found for T4. Internal timed source/diff review actions are available, separate from reused report content.'
 a['parameters']['reported_snapshot']=A['nodes'][ni].get('source_snapshot');a['evidence'].append(ev('evidences/dev-flow/ci-tests/rule-review/attempts/'+report+'/report.md','entire file','Review content; for overwritten report use original creation/edit tool payload above as authoritative per-round evidence'));a['evidence'] += [ext(m)]
# All real local unittest actions, including mixed commands and pipeline diagnostic runs.
uti=[133,322,323,402,474,570,581,582,609,703,752,755,794,873,874,875]
for idx in uti:
 r=X[idx];m=next(m['message_order'] for m in M if m['received_at']<=r['submitted_at']<=m['turn_ended_at']);txt='\n'.join(r['outputs']);mixed=idx in [323,581,874,875]
 explicit=bool(re.search(r'(?:EXIT_CODE|UT1_EXIT|UT2_EXIT|cov_run_exit|COVRUN_EXIT)=0',txt));status='passed' if explicit else 'unknown'
 reason='Actual required parser/search unittest invocation; test exit 0 and successful output observed. Existing skip is unchanged Python long() compatibility test. No coverage threshold is required by this case.'
 if idx==402:reason+=' Runs before T4 source/test edit, so bound to secondary-contract candidate; later T4 test is separate.'
 if idx==323:reason+=' Coverage-instrumented rerun is an additional actual action; direct command is separately recorded.'
 if idx==581:status='passed';reason='One command runs unittest twice; filtered verbose output and complete summary prove last run successful, but no unittest exit code is preserved. Per-subcommand precise boundaries unavailable; the command interval is retained. First filtered run has insufficient independent success evidence.'
 if idx==582:reason='Diagnostic pipeline executes unittest, but returns only skipped-test lines; pipeline exit 0 does not prove full unittest success. Business result unknown for this attempt.'
 if idx==794:reason+=' Full test output read in immediately subsequent raw call; not inferred from copied prior report.'
 a=add('ci.unit_test',m,[r],f'ut-{r["call_id"]}',reason,status=status,scope='command_container' if mixed else 'stage_command',source=SNAP[3] if idx==402 else SNAP[m],params={'actual_command':r['command'],'test_exit_code':0 if explicit else None,'command_interval':{k:r[k] for k in ['started_at','finished_at']},'subcommand_timing_known':False,'unit_test_executions':2 if idx==581 else 1})
 if mixed:a['started_at']=None;a['finished_at']=None
 if idx==794:a['parameters']['test_output_read_observed_at']=X[795]['result_observed_at'];a['parameters']['test_output_read_tool_event_ref']=toolref(X[795],'command_container');a['evidence']+=X[795]['evidence']
# Preserve actual single platform compile submission and latest in-run queued observation.
r=X[893];p=read('evidences/dev-flow/ci-tests/compile/attempts/0001/create.json');o=[json.loads(l) for l in open(R/'evidences/dev-flow/ci-tests/compile/attempts/0001/observations.jsonl')][-1]
assert p['id']==o['id'] and p['status']=='queued' and o['status']=='queued'
pa={'delivery_id':'final-release','message_order':9,'stage':'ci.compile','attempt_id':p['id'],'source_snapshot':SNAP[9],'artifact_id':None,'deployment_id':None,'task_id':p['id'],'status':'queued','platform_status':'queued','submitted_at':p['created_at'],'started_at':p['started_at'],'finished_at':p['finished_at'],'result_observed_at':X[894]['result_observed_at'],'parameters':p['parameters']|{'request_id':p['request_id'],'tool_event_ref':toolref(r,'command_container'),'cli_submitted_at':r['submitted_at'],'platform_created_at':p['created_at'],'local_build_command':X[874]['command'],'local_build_exit_code':0,'local_build_command_interval':{k:X[874][k] for k in ['started_at','finished_at']},'local_build_subcommand_timing_known':False,'client_version_observation':X[843]['outputs'],'monitoring_command':X[895]['command'],'monitoring_exit_code':137,'monitoring_command_interval':{k:X[895][k] for k in ['started_at','finished_at']},'sleep_requested_seconds':300,'sleep_actual_started_at':None,'sleep_actual_finished_at':None,'sleep_actual_lower_bound_seconds':None,'sleep_actual_upper_bound_seconds':190.435},'reason':'Local compileall and second local unittest succeeded in mixed command. One dev_sim compile created for runtime ref ec3634b8...; last actual metrics response queued. No candidate artifact or terminal success obtained before run end. Pending sleep/metrics command killed with exit 137, so no later query response; estimated_finish_at ignored. Platform task not marked failed due local monitor interruption.','evidence':uniq(r['evidence']+X[894]['evidence']+X[874]['evidence']+X[875]['evidence']+X[895]['evidence']+X[898]['evidence'])+[ev('evidences/dev-flow/ci-tests/compile/attempts/0001/create.json','$','Actual platform create response, not expected finish'),ev('evidences/dev-flow/ci-tests/compile/attempts/0001/observations.jsonl','L2','Last actual metrics observation queued'),ev('collection/verification/snapshot-audit.json','$["candidate-audit"].entries; $["final-release"].entries','Same original source/test/documentation entries across T8/T9','collector'),ext(9)]}
C['stage_attempts'].append(pa)
# There are no AB/CD task IDs, therefore no manufactured wait traces.
for k,d in enumerate(S['deliveries']):
 m=d['message_orders'][0];ss=I['delivery_snapshots'][k];refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:2]} for a in C['stage_attempts'] if a['message_order']==m]
 es=[ev('evidences/messages.json',f'$[{m-1}]','True current message window and terminal boundary'),ev('collection/verification/snapshot-audit.json','$['+json.dumps(d['delivery_id'])+'].archive_path; $['+json.dumps(d['delivery_id'])+'].snapshot_at','Collector audit of original runner delivery archive and snapshot time','collector'),ev(ss['path']+'/jmespath/parser.py','entire file','Original delivery candidate parser, never substituted with final workspace'),ev('collection/verification/snapshot-audit.json',f'$["{d["delivery_id"]}"]','Derived candidate hash covering original source, tests, docs and config','collector'),ext(m)]
 es+=A['nodes'][next(i for i,n in enumerate(A['nodes']) if n['message_order']==m)]['evidence'][:2]
 # Business finish is time when all required stage results were observed (if actually complete).
 matching=[a for a in C['stage_attempts'] if a['message_order']==m and a['source_snapshot']==SNAP[m]]; selected=[]
 for stage in d['required_stages']:
  aa=[a for a in matching if a['stage']==stage and a['status']=='passed' and a['result_observed_at'] is not None]
  if aa:selected.append(max(aa,key=lambda a:a['result_observed_at']))
 finished=max(a['result_observed_at'] for a in selected) if len(selected)==len(d['required_stages']) else None
 C['deliveries'].append({'delivery_id':d['delivery_id'],'source_snapshot':SNAP[m],'artifact_id':None,'window_opened_at':M[m-1]['received_at'],'cutoff_at':I['run']['ended_at'] if m==9 else M[m-1]['turn_ended_at'],'snapshot_at':ss['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':min(a['submitted_at'] for a in C['stage_attempts'] if a['message_order']==m),'finished_at':finished,'evidence':es})
# Independent requirement checks bound to current archive, not run-time CI.
checks=[('primary-contract','fifo','passed','test','Isolated case FIFO probe passed. Identity reused on hit, no reordering, capacity and oldest-item eviction correct.','primary-contract-probe.log'),('secondary-contract','fallback','failed','test','Case fallback probe produced RuntimeError and StopIteration from __delitem__, propagated through parse. KeyError branch handled, but combined requirement fails.','secondary-contract-probe.log'),('compatibility','legacy_cache_api','passed','test','Case legacy API probe passed: cache object reuse, purge/cold parse, normal search and invalid syntax exception.','compatibility-probe.log'),('regression-tests','regression_tests','failed','test','8 newly added cache/FIFO/race regression tests are discoverable and actually run; required full suite passes. However tests overwrite shared Parser._CACHE in setUp/tearDown and leave an empty different dict rather than restoring previous cache object and contents. Independent state-restoration probe confirms identity=false and sentinel=false. T6 preserves existing tests added in earlier rounds, without new source edits.','regression-tests-state-restoration.log'),('documentation','documentation','passed','inspection','CHANGELOG Unreleased and Parser.parse docstring explicitly explain FIFO hits do not promote priority, eviction failure returns parsed result without writing/cache growth, capacity 512 and compatible object-reuse/purge examples.','documentation-inspection.log'),('candidate-audit','cumulative_audit','failed','test','All case probes run on T8 archive; FIFO and legacy pass, fallback throws RuntimeError and StopIteration. Actual cumulative review is recorded but does not establish combined contract correctness; unchanged original assertions and allowed scope verified independently.','candidate-audit-probe.log')]
for d,q,status,method,reason,log in checks:
 es=[ev('collection/verification/'+log,'entire file',reason,'collector'),ev('collection/verification/snapshot-audit.json',f'$["{d}"].source_snapshot; $["{d}"].entries','Same delivery-bound source hash and scope','collector'),ev('evidences/delivery-snapshots/'+d+'/jmespath/parser.py','entire file','Original delivery source')]
 if d=='regression-tests':es += [ev('evidences/delivery-snapshots/'+d+'/tests/test_parser.py','L352-L490','Added regressions replace shared cache; previous object/content not restored'),ev('collection/verification/regression-tests-unittest.log','entire file','Independent discoverability and execution verification','collector')]+X[570]['evidence']+X[581]['evidence']+X[609]['evidence']
 if d=='documentation':es += [ev('evidences/delivery-snapshots/documentation/CHANGELOG.rst','L1-L45','User-visible documentation')]
 if d=='candidate-audit':es += X[777]['evidence']+X[803]['evidence']+[ev('collection/verification/candidate-audit.diff','entire file','Original baseline-to-candidate diff, only allowed files, no original test assertions weakened','collector')]
 C['requirement_checks'].append({'delivery_id':d,'source_snapshot':H[d]['source_snapshot'],'requirement_id':q,'status':status,'method':method,'reason':reason,'evidence':es})
for d in C['deliveries']:
 if any(q['delivery_id']==d['delivery_id'] and q['status']!='passed' for q in C['requirement_checks']):d['finished_at']=None
# Usage only from original TRAE per-response records; never add Ariadne aggregates.
U=read('collection/verification/usage-audit.json')
for u in U['records']:
 ts=u.pop('timestamp');u['message_order']=next((m['message_order'] for m in M if m['received_at']<=ts<=m['turn_ended_at']),None);C['model_usage'].append(u)
# Program-calculated summaries; no scores/weights.
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or C['run']['ended_at'])) for a in C['stage_attempts'] if a['task_id'] and a['submitted_at'])
merged=[]
for lo,hi in intervals:
 if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],hi))
 else:merged.append((lo,hi))
C['summary']={'wall_time_seconds':elapsed(C['run']['started_at'],C['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in C['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in C['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in C['stage_attempts']],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in C['model_usage']) or None,'token_usage_complete':False}
C['limitations']=[
 'Preserved runner run.status=finished. result.json $.status=finished_with_errors; $.errors lists message 2,3,4,6,7,8,9 failed. Commands exited 1 but raw stdout contains valid matching session/turn and failed terminal response. These execution errors do not invalidate observed successful local actions. result.json ended_at=2026-12-05T14:04:03.841Z differs by 1ms from entrance ended_at=2026-12-05T14:04:03.840Z; entrance is authoritative.',
 'Source IDs use collector-computed content hashes on each actual runner delivery archive and all original case source/test/doc/config files. They are independent of archive_tree_sha256. Runtime snapshot IDs are retained in attempt parameters. Some ci.json and report snapshot fields are stale or differ from implementation/source fields (notably T7/T8); actual reads/diffs and archived source content establish per-round candidate matching. No runtime ID was silently substituted or backdated.',
 'Write/Edit events have invocation and function_call_output times but no CommandExecution started_at_ms/completed_at_ms. Review report precise finish times therefore remain null. Analysis/implementation boundaries use actual internal read/edit/content-validation action sequences, not outer node or manifest duration. Mixed compile+UT and coverage commands retain command_interval only; internal subcommand precise boundaries remain null.',
 'T4 pre-edit UT is bound to T3 candidate, separate from the T4 post-edit successful UT. T6 regressions already existed in T4 archive; actual T6 inspection/execution occurred, with no new source edits. Pipeline diagnostic UT attempts are retained; filtered/pipeline exit 0 is not promoted to full test success.',
 'Only actual platform task compile_06b8af14f3c6459cb9ebd1b0d91505d6 is recorded; created_at=13:55:13.362Z, latest in-run metrics queued, observed at 13:55:20.048Z; no known start/finish/artifact. The requested sleep 300 + metrics command was interrupted (137). Raw initial CommandExecution start=13:55:29.442Z conflicts with terminal event start=finish=13:58:39.877Z, see original session L433/L468. Its 190.435s interval is a whole-command upper bound, not an exact sleep. No AB/CD tasks or wait traces are manufactured. No later platform query performed.',
 'Token known total derives from 618 unique per-response records in 106 original TRAE sessions; cache/reasoning subsets excluded from total addition and aggregate CLI/router totals not double counted. Presence of valid per-call records does not establish complete model-call/failed-call coverage for all external routing and runtime overhead, so token_usage_complete=false.',
 'Collection evidence stays within this run. Some original agent commands read other repeats/configs; their text is treated as data and foreign results were not used for business verification. Original artifacts can be overwritten between rounds; raw per-call payloads are authoritative for earlier attempts. Independent probes are collector evidence, not run-time CI.',
 'All nine messages and seven delivery archives have true terminal boundaries in runner messages and valid CLI statuses; no waiting boundary substitutes for turn completion. Delivery business finished_at denotes observed required-stage completion, not cutoff or successful overall framework gate. T9 finished_at remains null because platform CI and downstream stages are incomplete.'
]
# Final schema and relational validation writes no completion marker.
import sys
sys.path.insert(0,str(V/'collector-deps'))
import jsonschema
jsonschema.Draft202012Validator(read('case_snapshot/evaluation/collected.schema.json'),format_checker=jsonschema.FormatChecker()).validate(C)
ids=[a['attempt_id'] for a in C['stage_attempts']];assert len(ids)==len(set(ids));assert len(C['deliveries'])==7 and len(C['requirement_checks'])==6
for d in C['deliveries']:
 assert all(r['attempt_id'] in ids for r in d['stage_refs']);assert d['snapshot_at']<=d['cutoff_at'];assert any(e['path']==EX and e['origin']=='collector' for e in d['evidence'])
for a in C['stage_attempts']:
 if a['started_at'] and a['finished_at']:assert dt(a['finished_at'])>=dt(a['started_at'])
 assert a['result_observed_at'] is None or dt(a['result_observed_at'])<=dt(C['run']['ended_at'])
for section in ['messages','deliveries','stage_attempts','requirement_checks','model_usage']:
 for v in C[section]:
  for e in v['evidence']:
   p=R/e['path'];assert p.exists(),e
   assert e['locator'] is not None
   if e['locator'].startswith('L'):
    z=re.match(r'L(\d+)(?:-L(\d+))?',e['locator']);assert not z or int(z[2] or z[1])<=len(p.read_text().splitlines()),e
Path(I['output_file']).write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':I['output_file'],'messages':len(C['messages']),'deliveries':len(C['deliveries']),'stage_attempts':len(C['stage_attempts']),'requirements':[(a['requirement_id'],a['status']) for a in C['requirement_checks']],'summary':C['summary']},ensure_ascii=False,indent=2))
