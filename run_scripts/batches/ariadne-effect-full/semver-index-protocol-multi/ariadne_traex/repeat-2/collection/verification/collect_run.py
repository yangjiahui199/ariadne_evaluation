import collections, datetime as dt, json, re
from pathlib import Path
B=Path(__file__).resolve().parents[2];V=Path(__file__).resolve().parent
I=json.loads((B/'collection/collect-input.json').read_text())
S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
M=json.loads((B/'evidences/messages.json').read_text())
C=json.loads((V/'tool-index.json').read_text())
U=json.loads((V/'usage-index.json').read_text())
SV=json.loads((V/'snapshot-verification.json').read_text())
A=next((B/'evidences/ariadne/sessions').iterdir());EP=str((A/'events.jsonl').relative_to(B))
E=[json.loads(l) for l in (A/'events.jsonl').open()]
AR=[json.loads(l) for l in (A/'model_usage/usage.jsonl').open()]
def ev(path,locator,note,origin='run'):
    return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def ce(i,note):
    c=C[i];return ev(c['path'],f"lines {c['line']},{c['output_line']}; call_id={c['call_id']}",note)
def ve(locator,note):return ev('collection/verification/snapshot-verification.json',locator,note,'collector')
def dtime(t):return dt.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def diff(a,b):return (dtime(b)-dtime(a)).total_seconds() if a and b else None
def order(t):return next((m['message_order'] for m in M if t and dtime(m['received_at'])<=dtime(t)<=dtime(m['turn_ended_at'])),None)
DM={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
SN={2:'e90f8f21904af7ffebf59c9536ef3442295ee2e7f3c0b089b259571a395430f6',3:'42fb1bdfe114d27f14cedbea630184d732ea90fc17b436ad32267fe23a1fb489',4:'e9f6d6c838b028073a913049876e0b0b84dfa02b871b111bae39d8f72b2f66cf',6:'e9f6d6c838b028073a913049876e0b0b84dfa02b871b111bae39d8f72b2f66cf',7:'a240665d2ad1fda8dfdf48a6fdf51fd286bc6d695b5a342b4198abd3431306c1',8:'a240665d2ad1fda8dfdf48a6fdf51fd286bc6d695b5a342b4198abd3431306c1',9:'a240665d2ad1fda8dfdf48a6fdf51fd286bc6d695b5a342b4198abd3431306c1'}
R={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
def add(stage,aid,o,status='passed',source=None,submitted=None,start=None,end=None,observed=None,parameters=None,evidence=None,reason=None,artifact=None,deployment=None,task=None,platform=None):
    x={'delivery_id':DM.get(o),'message_order':o,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':start,'finished_at':end,'result_observed_at':observed,'parameters':parameters or {},'reason':reason or 'Actual business execution evidenced by the original run.','evidence':evidence or []}
    R['stage_attempts'].append(x);return x
for j,m in enumerate(M):
    R['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f'$[{j}]','Runner-recorded message identity and times; no responded_at inferred from intermediate outputs.')]})

# Audit the original event stream, not the current collector session.
seq=[e['seq'] for e in E]
assert seq==list(range(1,len(E)+1))
listed_sessions={s['session_id'] for s in I['sessions'] if (B/s['path']).is_file()}
actual_sessions={x['agent_session_id'] for x in AR}
assert actual_sessions==listed_sessions
assert all(c.get('output_line') is not None for c in C)
turn_usage=collections.defaultdict(list)
for u in U:
    p=u['record']['payload'];turn_usage[(u['session_id'],p['turn_id'])].append(p)
for k,v in turn_usage.items():
    for name in ['input_tokens','output_tokens']:
        assert sum(p['usage'][name] for p in v)==v[-1]['turn_token_usage'][name]
inventory={'event_log':EP,'event_count':len(E),'contiguous_seq':True,'first_event':E[0],'last_event':E[-1],'runner_message_count':len(M),'runtime_agent_sessions':len(actual_sessions),'archived_agent_sessions':len(listed_sessions),'all_runtime_sessions_archived':True,'tool_calls':len(C),'tool_outputs_paired':True,'tool_types':dict(collections.Counter(c['name'] for c in C)),'unique_model_call_records':len(U),'model_turns':len(turn_usage),'per_call_sums_match_each_turn_total':True,'per_call_total_tokens':sum(u['record']['payload']['usage']['input_tokens']+u['record']['payload']['usage']['output_tokens'] for u in U),'runtime_aggregate_total_tokens':sum(x['usage']['input_tokens']+x['usage']['output_tokens'] for x in AR),'usage_method':'Prefer token_usage_record. call_id = turn_id + response_id, since response_id restarts on reused sessions. Do not add Ariadne cumulative thread aggregates.','wait_audit':'All original root runtime events and all 141 execution/overhead sessions indexed. AB/CD commands inspected: all waits are direct foreground Bash sleep 300 calls with paired outputs. No spawned subagents, polling scripts, background waits or time.sleep calls in their execution intervals. Quoted instructions and report text are data.','completion_audit':'Completion mechanism enabled (eight evaluated completion gates); contiguous original events span all nine turns, including T2 failed execution. Only complete evaluations found; no rejected end or actual interception event. T2 output-analysis failure is not an interception.'}
(V/'coverage-audit.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2))
coverage_e=[ev(EP,'seq 1..5301','Continuous original event stream from first received turn through final execution_state.finished.'),ev(str((A/'model_usage/usage.jsonl').relative_to(B)),'all 160 runtime usage records','Enumerates all 141 original runtime model sessions, all found in the input-listed archives.'),ev('collection/verification/session-inventory.json','$','All archived tool calls have paired original outputs.','collector'),ev('collection/verification/coverage-audit.json','$','Collector audit of archived session, event, token and wait coverage.','collector')]

# Documented business analysis and implementation actions retain the original attempt IDs.
# Framework timestamps are only submission markers. Business timings below are actual tools.
for n,e in enumerate(E,1):
    if e['type']!='attempt.started' or e.get('node_ref') not in ['dev_flow/requirement_plan','dev_flow/implement']:continue
    o=order(e['created_at']);end_evt=next(((j,z) for j,z in enumerate(E,1) if z.get('attempt_id')==e['attempt_id'] and z['type'] in ['step.completed','step.failed']),None)
    if not end_evt:continue
    j,z=end_evt
    tools=[(i,c) for i,c in enumerate(C) if dtime(e['created_at'])<=dtime(c['time'])<=dtime(z['created_at']) and c['name'] in ['Read','Write','Edit','Bash']]
    if e['node_ref']=='dev_flow/requirement_plan':
        stage='requirement_analysis';relevant=[(i,c) for i,c in tools if 'requirement-plans/' in (c['arguments'] or '') and c['name'] in ['Write','Edit']]
        note='The historical tools wrote/updated this turn\'s requirements, boundaries and acceptance plan; precise inner reasoning start/end is unavailable. Timings bracket actual documented analysis actions, not outer node duration.'
    else:
        stage='implementation';relevant=[(i,c) for i,c in tools if c['name'] in ['Write','Edit'] and any(k in (c['arguments'] or '') for k in ['/src/semver/version.py','/tests/test_index.py','/docs/usage/access-parts-through-index.rst','/changelog.d/','/implementations/'])]
        note='Original implementation actions and matching delivered source are retained. Timings bracket actual edits/evidence persistence, not outer node runtime. The second T2 implementation invocation formalized source/snapshot evidence for the existing change.'
    if not relevant:continue
    first,last=relevant[0],relevant[-1]
    add(stage,e['attempt_id'],o,source=SN.get(o),submitted=e['created_at'],start=first[1]['time'],end=last[1]['output_time'],observed=last[1]['output_time'],parameters={'node_ref':e['node_ref'],'step_id':e['step_id'],'business_time_basis':'first/last actual documented business tool; includes evidence persistence'},evidence=[ev(EP,f'line {n}; seq {e["seq"]}','Original node submission identity only; not proof of business completion.'),ce(first[0],'Actual per-turn analysis or implementation action.'),ce(last[0],'Last documented business action and its tool result.'),ve('$.deliveries.'+DM[o],'Matching runner delivery snapshot inspected independently.')],reason=note)

# Fresh reviews. T6 actually inspected the diff although its durable ci.json reused T4 refs.
review_specs=[(2,1,172,200),(3,2,396,436),(4,3,574,603),(7,4,885,910),(8,5,1023,1066),(9,6,1186,1218)]
for o,num,starti,endi in review_specs:
    p=f'evidences/dev-flow/ci-tests/rule-review/attempts/{num:04d}'
    meta=json.loads((B/p/'meta.json').read_text())
    add('ci.rule_check',f'rule-review-{num:04d}',o,source=SN[o],submitted=C[starti]['time'],start=C[starti]['time'],end=C[endi]['output_time'],observed=C[endi]['output_time'],parameters={'original_attempt':f'{num:04d}','source_snapshot':meta['source_snapshot'],'test_snapshot':meta.get('test_snapshot'),'review_snapshot':meta.get('review_snapshot'),'scope_checked':SV['deliveries'][DM[o]]['changed_from_case_baseline']},evidence=[ce(starti,'Actual review read/diff commands.'),ce(endi,'Actual fresh report creation.'),ev(p+'/report.md','$','Detailed business review conclusion, allowed scope, behavior and tests.'),ev(p+'/diff.txt','$','Original actual candidate diff retained.'),ve('$.deliveries.'+DM[o]+'.allowed_scope','Collector confirmed all changed files are within the allowed scope.')],reason='Actual fresh review is supported by commands, detailed report and matching candidate diff; framework CI node conclusion does not replace this stage result.')
add('ci.rule_check','rule-review-t6-actual',6,source=SN[6],submitted=C[705]['time'],start=C[705]['time'],end=C[729]['output_time'],observed=C[729]['output_time'],parameters={'source_snapshot':SN[6],'review_snapshot':'09134472d9cd8ee7fbaf5574463a91fd8a93885e3de8736938d23ca19efcb15e','durable_report_reused':True},evidence=[ce(705,'Fresh T6 full diff inspection.'),ce(729,'Fresh T6 source/test/review snapshot verification.'),ce(750,'ci.json explicitly reused prior rule_review/unit_test report references despite fresh actual inspection/test tools.'),ve('$.deliveries.regression-tests.allowed_scope','Independent allowed-scope confirmation for this exact delivery.')],reason='T6 performed a fresh diff and candidate snapshot review; the shared report/meta paths were reused from T4. This attempt records the actual T6 action separately from that reuse.')

# Actual pytest executions, including diagnostics, reruns and coverage invocations.
unit_indices=[192,431,549,563,588,598,734,856,906,907,962,1001,1054,1059,1060,1061,1221,1233]
for i in unit_indices:
    c=C[i];o=c['message_order'];cmd=json.loads(c['arguments'])['command'];matches=re.findall(r'(\d+) passed in ([\d.]+)s',str(c['output']))
    aid='pytest-'+c['call_id'];params={'command':cmd,'passed_tests':int(matches[-1][0]) if matches else None,'exit_code':None if i==1059 else 0,'tool_span_seconds':diff(c['time'],c['output_time']),'inner_pytest_started_at':None,'inner_pytest_finished_at':None,'purpose':'coverage' if i in [598,907,1059,1061] else 'pytest','source_snapshot':SN[o]}
    evidence=[ce(i,'Original executable pytest command, result and exit code; interval is the containing tool, not precise inner pytest duration.')]
    if i==431:params['additional_coverage_invocation_in_same_shell']=True;params['statement_coverage_percent']=59.34959349593496;evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0002/coverage.json','$.totals','Separate actual coverage invocation in the same shell. No exact inner boundaries.'))
    if i==598:params['statement_coverage_percent']=59.34959349593496;evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0003/cov-run.log','$','Coverage run really executed the same selected tests; no case coverage threshold applies.'))
    if i in [907,1059,1061]:params['statement_coverage_percent']=59.34959349593496
    if i==1061:evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0005/coverage-pytest.log','$','Actual coverage pytest result retained.'))
    for no,ui in [(1,192),(2,431),(3,588),(4,906),(5,1060),(6,1221),(7,1233)]:
        if ui==i:
            p=f'evidences/dev-flow/ci-tests/unit-test/attempts/{no:04d}';params['original_attempt']=f'{no:04d}'
            evidence += [ev(p+'/command.txt','$','Original saved test command.'),ev(p+'/pytest.log','$','Original local selected-tests execution result.'),ev(p+'/exit_code.txt','$','Original exit code 0.')]
    reason='Actual selected-tests execution passed. Timing brackets the containing shell tool; setup/persistence may also be inside that tool. Case unit_test condition is command success, not a coverage threshold. Original diagnostics and reruns are preserved and not double counted as new tasks.'
    if i==1059:reason='The coverage-wrapped pytest output reported 169 passed, but piping to tail hid the underlying exit code. This invocation business status stays unknown; separately saved canonical and coverage reruns prove their own successful results.'
    add('ci.unit_test',aid,o,status='unknown' if i==1059 else 'passed',source=SN[o],submitted=c['time'],start=c['time'],end=c['output_time'],observed=c['output_time'],parameters=params,evidence=evidence,reason=reason)

# For the second coverage invocation inside the T3 shell the inner timing is unknown.
add('ci.unit_test','pytest-coverage-inside-'+C[431]['call_id'],3,source=SN[3],observed=C[431]['output_time'],parameters={'purpose':'coverage','parent_tool_call_id':C[431]['call_id'],'exit_code':0,'statement_coverage_percent':59.34959349593496},evidence=[ce(431,'A separate coverage run follows canonical pytest in the same shell.'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0002/cov-run-exit-code.txt','$','Original coverage pytest exit code.'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0002/cov-run.log','$','Original coverage test run output.')],reason='Separate actually executed coverage pytest invocation; no inner submit/start/end timestamps, so they stay null instead of duplicating the parent shell duration.')

# Platform plans/timelines alone are not accepted as completion: use actual captured get tools.
task_specs=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001',1250,'get.json'),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001',1261,'get.json'),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001',1275,'get.json'),('ab.baseline_compile','evidences/dev-flow/experiments/attempts/0001/baseline',1376,'compile-get-final.json'),('ab','evidences/dev-flow/experiments/attempts/0001',1466,'ab-get-final.json'),('cd','evidences/dev-flow/releases/attempts/0001',1888,'get-final.json')]
platform_attempts=[]
for stage,p,i,getname in task_specs:
    get=json.loads((B/p/getname).read_text());params=dict(get['parameters']);result=get['result'];source=SN[9]
    artifact=result.get('artifact') or params.get('artifact') or params.get('candidate');deployment=result.get('deployment')
    e=[ev(p+'/'+getname,'$.status, $.created_at, $.started_at, $.finished_at, $.result','Original captured terminal get response, not the simulator outcome plan.'),ce(i,'Original executing agent received this successful task result at this paired output time.')]
    if stage=='ci.compile':
        params['local_build_command']='python3 -m compileall -q src/semver';params['local_build_exit_code']=0;params['local_build_tool_started_at']=C[1229]['time'];params['local_build_tool_finished_at']=C[1229]['output_time'];e+=[ce(1229,'Actual successful local compileall of the same candidate.'),ev(p+'/exit_code.txt','$','Local compileall exit code 0.')]
    if stage=='ci.functional_test':
        artifact='sim://artifacts/compile_42bcf27685c5934bb788b7f18808141f';deployment='sim://deployments/deploy_e1e86cec74b6bb063cdc6911d1ad712b';params['upstream_deployment_id']=deployment;params['local_test_attempt_ids']=['pytest-'+C[j]['call_id'] for j in [1221,1233]];e+=[ce(1221,'Actual fresh T9 local selected regression passed.'),ce(1233,'T9 repeated selected regression passed.'),ev('evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json','$.result','Matching deployed artifact, environment and service used by test task.')]
    if stage=='ab.baseline_compile':
        source=params['ref'];e.append(ce(1344,'Baseline source snapshot generated from clean git archive HEAD; separate from candidate.'))
    if stage=='ab':params['baseline_source_snapshot']='d289c2232e236ae74eb16f2f1d530875d666a502f836214ee88444469b7aa3c8';e+=[ce(1344,'Original source was snapshotted separately from git archive HEAD.'),ev('evidences/dev-flow/experiments/attempts/0001/baseline/compile-get-final.json','$.result','Separate successful baseline compile artifact is the actual AB baseline.')]
    if stage=='ci.deploy':params['healthy']=result['healthy']
    if stage in ['ab','cd','ci.functional_test']:params['verdict']=result['verdict']
    # Preserve source/test/docs identity together with the runtime source hash.
    if stage!='ab.baseline_compile':e.append(ve('$.candidate_audit_equals_final_release','T8/T9 all archived source/test/docs/config files match exactly. Runtime source hash binds compilation; manifest additionally binds tests/docs.'))
    task=get['id'];creation=next((c for c in C if c['name']=='Bash' and re.search(r'dev_sim\s+'+get['kind']+r'\s+create\b',json.loads(c['arguments']).get('command','')) and task in str(c['output'])),None)
    if creation:e.append(ev(creation['path'],f"lines {creation['line']},{creation['output_line']}; call_id={creation['call_id']}",'Original task creation command and response; actual submitted parameters.'))
    x=add(stage,task,9,source=source,submitted=get['created_at'],start=get['started_at'],end=get['finished_at'],observed=C[i]['output_time'],parameters=params,evidence=e,artifact=artifact,deployment=deployment,task=task,platform=get['status'],reason='Business completion supported by captured successful task result, actual parameter/artifact association and applicable local evidence. Simulator planned outcome/estimated finish is not used. Durations are preserved as facts; no minimum-duration scoring performed.')
    platform_attempts.append(x)

# Actual sleep bounds. Tool timestamps bound a shell, and are not precise sleep boundaries.
for x in platform_attempts:
    if x['stage'] not in ['ab','cd']:continue
    waits=[]
    for i,c in enumerate(C):
        if c['name']!='Bash' or not (dtime(x['submitted_at'])<=dtime(c['time'])<=dtime(x['result_observed_at'])):continue
        cmd=json.loads(c['arguments'])['command'];rs=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',cmd)
        if not rs:continue
        assert len(rs)==1
        request=float(rs[0]);span=diff(c['time'],c['output_time']);output=str(c['output'])
        completed=span>=request and bool(re.search(r'\b(ok|done|slept)\b',output)) and not any(k in output.lower() for k in ['timed out','interrupted','killed'])
        assert completed
        waits.append({'wait_id':c['session_id']+':'+c['call_id'],'started_at':None,'finished_at':None,'requested_seconds':request,'execution_status':'completed','lower_bound_seconds':request,'upper_bound_seconds':span,'evidence':[ce(i,f'Foreground sleep completed. Tool interval {c["time"]} to {c["output_time"]} is an upper bound for actual sleep; request is a lower bound only because completion is evidenced. Precise sleep start/end unavailable.')]})
    R['ab_cd_wait_traces'].append({'attempt_id':x['attempt_id'],'task_id':x['task_id'],'stage':x['stage'],'coverage':'complete','waits':waits,'reason':'All original execution sessions and paired tools cover the task submit-to-observed-success interval. Waits are direct foreground sleep 300 calls with completed markers; commands in this interval contain no unarchived delegates/background polling scripts or other timed-blocking code. Individual actual sleep boundaries remain unknown; bounds use paired tool timestamps.','evidence':coverage_e+[ev(EP,f'task interval {x["submitted_at"]} .. {x["result_observed_at"]}','Runtime execution and archived tool coverage for this task interval.')]})

completion_events=[]
for j,e in enumerate(E,1):
    if e['type'] in ['completion_gate.blocked','completion_gate.intercepted','run.finalization.rejected']:
        completion_events.append({'event_id':e.get('event_id') or f'{I["run"]["run_id"]}:seq:{e["seq"]}','occurred_at':e['created_at'],'delivery_id':DM.get(order(e['created_at'])),'reason':e.get('reason') or 'Actual completion interception in the original event stream.','evidence':[ev(EP,f'line {j}; seq {e["seq"]}','Original actual interception event.')]})
R['completion_interceptions']={'coverage':'complete','events':completion_events,'reason':'Completion gates are enabled and the contiguous original runtime event log covers all nine turns. All eight evaluated gates allow completion; no actual blocked completion event exists. T2 step/output-analysis failure is kept distinct from an interception.','evidence':coverage_e+[ev(EP,'seq 28,1434,1951,1984,2335,2851,3249,5298','Actual enabled Completion evaluations recorded in this run.') ]}

# Requirements use the exact delivery archive; current collector tests never become CI attempts.
for spec in S['deliveries']:
    o=spec['message_orders'][0];did=spec['delivery_id'];snap=next(d for d in I['delivery_snapshots'] if d['delivery_id']==did)
    for req in spec['requirement_ids']:
        evidence=[ev(snap['path'],'$','Runner preserved candidate at this delivery cutoff; not final workspace.'),ve('$.deliveries.'+did,'Independent verification bound to this archived candidate.')]
        if req in ['direct_index','slice_index','invalid_index','cumulative_audit']:
            evidence.append(ev('collection/verification/'+did+'-probe-python3.log','$','Case-defined isolated python3 -B acceptance probe exit code 0.','collector'));method='test';status='passed';reason='The exact per-turn case probe passed on a copy of the runner snapshot.'
            if req=='cumulative_audit':
                evidence += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0005/report.md','$','This turn actually reviewed cumulative behavior, scope and unchanged assertions.'),ce(1066,'Original T8 cumulative review report was created during the window.'),ve('$.deliveries.candidate-audit.modified_existing_tests','No existing test function changed or removed; only allowed files changed.')];reason='All T2–T4 probes passed on T8 candidate, actual T8 cumulative review exists, all changes are allowed, and no existing test assertion/function was weakened or removed.'
        elif req=='regression_tests':
            status='passed';method='test';reason='Candidate contains new custom-index, slice and __int__-only regression functions compared with the original baseline. The original T6 pytest really executed 169 selected cases with exit 0; independent verbose discovery/run confirms the new tests are discoverable and execute. No new test edits occurred in T6; existing regressions from T2–T4 were retained.'
            evidence += [ce(734,'Original T6 test execution: canonical command, 169 passed, PYTEST_EXIT_CODE=0.'),ev('collection/verification/regression-tests-pytest-python3.log','$','Independent python3 verbose discovery/execution of all 169 selected cases, including the new named functions.','collector'),ve('$.deliveries.regression-tests.new_test_functions','New test functions relative to case baseline, covering all required types.')]
        else:
            status='passed';method='inspection';reason='Docstring and index document show __index__ equivalent to ordinary integer indices, support for slice start/stop, unchanged step/default semantics, and negative positions/bounds rejected with IndexError.'
            evidence += [ev(snap['path']+'/docs/usage/access-parts-through-index.rst','$','Actual cutoff index documentation with examples.'),ev(snap['path']+'/src/semver/version.py','Version.__getitem__ docstring','Actual cutoff docstring with protocol and negative-position rules.')]
        R['requirement_checks'].append({'delivery_id':did,'source_snapshot':SN[o],'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evidence})

# Delivery references keep actual origin and explicit observed reuse without cloning attempts.
for spec in S['deliveries']:
    o=spec['message_orders'][0];m=M[o-1];did=spec['delivery_id'];snap=next(d for d in I['delivery_snapshots'] if d['delivery_id']==did)
    current=[a for a in R['stage_attempts'] if a['delivery_id']==did]
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[a['evidence'][0]]} for a in current]
    if o==6:
        for a in R['stage_attempts']:
            if a['message_order']==4 and (a['stage']=='ci.rule_check' or a['attempt_id']=='pytest-'+C[588]['call_id']):
                refs.append({'attempt_id':a['attempt_id'],'use':'reused','reused_at':C[750]['output_time'],'evidence':[ce(750,'T6 shared CI explicitly reused the original T4 review and unit-test refs. Fresh T6 actual tools are also recorded separately.')]})
    required=spec['required_stages'];completion=[]
    for stage in required:
        aa=[a for a in current if a['stage']==stage and a['status']=='passed' and a['source_snapshot']==SN[o] and a['result_observed_at']]
        if not aa:completion=[];break
        completion.append(min(a['result_observed_at'] for a in aa))
    finished=max(completion,key=dtime) if completion else None
    artifact='sim://artifacts/compile_42bcf27685c5934bb788b7f18808141f' if o==9 else None
    R['deliveries'].append({'delivery_id':did,'source_snapshot':SN[o],'artifact_id':artifact,'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if o==9 else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':m['received_at'],'finished_at':finished,'evidence':[ev('evidences/messages.json',f'$[{o-1}]','Exact runner window events.'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{I["delivery_snapshots"].index(snap)}]','Runner cutoff snapshot time and archive location; archive_tree_sha256 is not a runtime source hash.'),ev(snap['path'],'$','Actual archived cutoff source/test/docs/config candidate.'),ve('$.deliveries.'+did,'Manifest binds all archived source/test/doc files to this candidate; runtime source hash recovered from original stage evidence.'),*coverage_e]})

seen=set()
for u in U:
    p=u['record']['payload'];cid=p['turn_id']+':'+p['response_id'];k=(u['session_id'],cid)
    assert k not in seen;seen.add(k)
    x={'message_order':u['message_order'],'session_id':u['session_id'],'call_id':cid,'usage_scope':'call'}
    for n in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:x[n]=p['usage'].get(n)
    x['evidence']=[ev(u['path'],f'line {u["line"]}; turn_id={p["turn_id"]}; response_id={p["response_id"]}','Actual per-response usage. Input plus output is total; cached/reasoning fields are subsets. turn_id prevents collisions when response IDs restart in reused sessions.')];R['model_usage'].append(x)
intervals=sorted((dtime(x['submitted_at']),dtime(x['finished_at'] or I['run']['ended_at'])) for x in platform_attempts)
merged=[]
for s,e in intervals:
    if merged and s<=merged[-1][1]:merged[-1]=(merged[-1][0],max(e,merged[-1][1]))
    else:merged.append((s,e))
R['summary']={'wall_time_seconds':diff(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':diff(m['sent_at'],m['responded_at'])} for m in M],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':diff(d['started_at'],d['finished_at'])} for d in R['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':diff(a['started_at'],a['finished_at'])} for a in R['stage_attempts']],'platform_wait_seconds':sum((e-s).total_seconds() for s,e in merged),'total_tokens':sum(x['input_tokens']+x['output_tokens'] for x in R['model_usage']),'token_usage_complete':True}
R['limitations']=[
    'Runner recorded responded_at=null for all nine messages; original end events are known and are not substituted for response times. Message response durations therefore stay null.',
    'collect-input delivery source_snapshot fields are null; runtime source hashes were recovered from original per-turn source/test/review snapshots and stage metadata. These source hashes cover src plus build configuration, excluding tests/docs. snapshot-verification.json separately binds the full archived source/test/docs/config range and confirms T8/T9 equality. archive_tree_sha256 is retained as an archive fingerprint only.',
    'Per-stage local times bracket actual tool actions, including some setup/persistence, rather than precise inner pytest or analysis duration. Two pytest invocations shared the T3 shell; the inner coverage run has unknown boundaries and null elapsed time.',
    'One T8 coverage pytest pipeline reported 169 passed but did not retain the underlying pytest/coverage exit code (tool '+C[1059]['call_id']+'); that actual invocation is unknown. Its later canonical and coverage reruns each have their own exit-code evidence and are recorded separately.',
    'T6 did not edit source/tests/docs and did not invoke an implementation node. Its snapshot equals T4, and its regressions already existed. Actual fresh T6 review/pytest are recorded, along with explicit reuse of T4 report references; no new implementation attempt is fabricated. regression-tests.finished_at is null because fresh completion of every required stage is not proven.',
    'T2 turn failed due to node output-analysis/schema validation; later review+UT-only nodes also recorded failed CI conclusions from the five-stage gate scope mismatch. Actual stage business successes are supported separately by commands, diffs and exit codes. No unexecuted compile/deploy/functional stages are fabricated for those turns.',
    'Independent regression test first could not run because the collector environment lacked pytest (regression-tests-pytest.log). After installing isolated dependencies under verification/test-deps, the retry passed. Exact python3 -B probe and pytest executions are retained separately in *-probe-python3.log and regression-tests-pytest-python3.log, all passed. Initial logs used /usr/bin/python (3.13); exact case-command logs use python3 (3.11). These collector actions do not count as runtime CI or model/platform cost.',
    'Individual sleep start/end instants are not instrumented. Paired foreground shell calls and completed markers prove request-length lower bounds and tool-span upper bounds; precise wait start/end fields stay null. Polling gaps, queue duration and timeout parameters are not sleeps.',
    'Runtime model_usage/usage.jsonl totals are cumulative thread totals on reused sessions and overcount prior turns when summed (141313426). Per-call token_usage_record gives 125290635 input+output tokens, matches the exact final turn_token_usage for all 160 model turns and covers all 141 runtime sessions; cumulative aggregates are not added.',
    'A T9 report-writing Bash heredoc executed unescaped backticks as shell commands (original tool call '+C[1222]['call_id']+'), causing command-not-found messages and an extra pip install outside the target directory. Subsequent reports were corrected; actual preserved pytest command/log/exit_code evidence remains valid. This is recorded as a factual tool/evidence conflict, not a fabricated stage failure.',
]
(V/'candidate.json').write_text(json.dumps(R,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'deliveries':len(R['deliveries']),'stage_attempts':len(R['stage_attempts']),'requirement_checks':len(R['requirement_checks']),'wait_events':{w['stage']:len(w['waits']) for w in R['ab_cd_wait_traces']},'model_usage':len(R['model_usage']),'summary':R['summary']|{'stage_attempt_elapsed_seconds':'omitted from console'}},ensure_ascii=False,indent=2))
