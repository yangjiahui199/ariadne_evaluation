from collect_helpers import *

DORD={d['delivery_id']:d['message_orders'][0] for d in S['deliveries']};OD={v:k for k,v in DORD.items()};snaps=json.loads((V/'snapshot-inspection.json').read_text());SD={s['delivery_id']:s for s in snaps}
# Use original run-declared source scope IDs; tests and documentation additionally bound by full content manifests.
SOURCE={2:'6b58925672ff65da5f4eb3da09de04d225fa2e49150f8f66b15238317887f1a0',3:'69a05ce421631d913e0fe31410f7dc92bcca91939293a2fc3f4df0237395d493',4:'69a05ce421631d913e0fe31410f7dc92bcca91939293a2fc3f4df0237395d493',6:'69a05ce421631d913e0fe31410f7dc92bcca91939293a2fc3f4df0237395d493',7:'5312e060d86106e03d0bef7ca2ab27571eeb6edfcd92f2d0194cdc9a6a0eb30c',8:'5312e060d86106e03d0bef7ca2ab27571eeb6edfcd92f2d0194cdc9a6a0eb30c',9:'5312e060d86106e03d0bef7ca2ab27571eeb6edfcd92f2d0194cdc9a6a0eb30c'}
ART='sim://artifacts/compile_24941dd54f95046fe529a001c1f7eb01';DEP='sim://deployments/deploy_4b1bde2184fafcedd9fefc84dd013188';bycall={r['call_id']:r for r in E};events_path=next((B/'evidences/ariadne/sessions').glob('*/events.jsonl'));events=[json.loads(l) for l in events_path.read_text().splitlines()];ep=str(events_path.relative_to(B));

# Review/content inspection based solely on preserved snapshots and the original baseline.
baseline={x['path']:x['sha256'] for x in json.loads((B/'evidences/dev-flow/worktree/baseline.json').read_text())['manifest']}
for ss in snaps:
 ss['files_sha256']={k:v for k,v in ss['files_sha256'].items() if k!='.coverage' and '__pycache__' not in k.split('/') and not k.endswith(('.pyc','.pyo'))}
 ss['content_digest']=hashlib.sha256(json.dumps(ss['files_sha256'],sort_keys=True,separators=(',',':')).encode()).hexdigest()
 ss['digest_kind']='collector content fingerprint; does not replace the run-declared source_snapshot'
 ss['excluded_files']=['.coverage','all __pycache__ directories and .pyc/.pyo files']
 ss['changed_from_original_baseline']=[k for k in sorted(set(baseline)|set(ss['files_sha256'])) if baseline.get(k)!=ss['files_sha256'].get(k)]
 ss['only_allowed_files_changed']=set(ss['changed_from_original_baseline'])<={'jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst'}
 ss['run_declared_source_snapshot']=SOURCE[DORD[ss['delivery_id']]]
 ss['snapshot_identity_note']='Runtime source scope excludes tests and CHANGELOG; full file manifest binds those fields separately.'
(V/'snapshot-inspection.json').write_text(json.dumps(snaps,indent=2,ensure_ascii=False)+'\n')

messages=[]
for o in range(1,10):
 m=next((x for x in M if x['message_order']==o),{})
 rv=[ev('evidences/messages.json',f'$[{o-1}]','运行器记录的投递、接收、回复和真正 CLI 终态时间；本次均无 waiting 边界')]
 rv+=[ev(f'evidences/commands/turn-{o:02d}.stdout','$.result.status; $.result.session_id; $.result.turn; $.result.outputs','核验原始有效响应及 success/failed 终态；异常退出码仍保留有效响应')]
 rv+=[ev('evidences/cli-invocations.jsonl',f'L{o+1}','CLI 实际接受 submit 及其响应核验、退出码')]
 received=next((i for i,e in enumerate(events,1) if e['type']=='turn.received' and e.get('turn_id')==m.get('turn_id')),None)
 if received:rv.append(ev(ep,f'L{received}','原始 turn.received 事件核验当轮真实接收'))
 messages.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':rv})

def se(o):return [ev('collection/verification/snapshot-inspection.json',f'$[{list(DORD).index(OD[o])}]','独立核验本轮保存候选的逐文件内容及范围，排除测试产物；保留运行声明的源码 ID', 'collector'),ev('collection/verification/collect-input-reference.json',f'$.delivery_snapshots[{list(DORD).index(OD[o])}]','收集阶段逐字复制运行器采证入口 collection/collect-input.json 的只读副本；原始快照路径与时间，归档哈希不替代源码快照','collector')]

attempts=[]
def add(o,stage,aid,first,last,rs,reason,par=None,started=None,finished=None,status='passed'):
 a={'delivery_id':OD.get(o),'message_order':o,'stage':stage,'attempt_id':aid,'source_snapshot':SOURCE.get(o),'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':first['submitted_at'] if first else None,'started_at':started if started is not None else (first['started_at'] if first else None),'finished_at':finished if finished is not None else (last['finished_at'] if last else None),'result_observed_at':last['result_observed_at'] if last else None,'parameters':par or {},'reason':reason,'evidence':sum((orig(r) for r in rs),[])+se(o)}
 attempts.append(a);return a

# Actual actions and FileChange completions, never node/manifest outer intervals.
for ni,n in enumerate(X['nodes']):
 o=n['message_order'];rr=records(ni)
 if n['node_ref'].endswith('/requirement_plan'):
  reads=[r for r in rr if r['name']=='Read' and (re.search(r'/(jmespath|tests)/|/CHANGELOG.rst',r['args'].get('file_path','')) or r['args'].get('file_path','').endswith('requirement-plans/plan.json'))]
  arts=[r for r in rr if r['name'] in ['Write','Edit'] and r['args'].get('file_path','').endswith(('plan.md','plan.json','analysis.md'))]
  successful=[r for r in arts if r['finished_at']]
  first=reads[0] if reads else None;last=successful[-1] if successful else None
  rs=reads+arts
  # Preserve all failed plan edits inside this actual analysis action sequence.
  par={'node_ref':n['node_ref'],'node_step_id':n['step_id'],'tool_event_ref':ref(first or arts[0],'action_sequence'),'action_sequence':[ref(r,'action_sequence')|{'submitted_at':r['submitted_at'],'started_at':r['started_at'],'finished_at':r['finished_at'],'result_observed_at':r['result_observed_at'],'action_result':r['status'],'response':r['output'][:180] if not r['finished_at'] else None} for r in rs],'content_snapshot':SD[OD[o]]['content_digest'],'boundary_definition':'首个本轮源/需求计划读取至最后一次需求计划/分析产物 FileChange 完成；区间内可能含并行及间断，不使用节点外层时间。'}
  add(o,'requirement_analysis','analysis-'+n['step_id'],first,last,rs,'原始读取及计划/分析写入确认已分析本轮需求、边界、允许范围与验收方式。T9 额外实际分析也按事实保留。',par)
 elif n['node_ref'].endswith('/implement'):
  reads=[r for r in rr if r['name']=='Read' and re.search(r'/(jmespath|tests)/|/CHANGELOG.rst',r['args'].get('file_path',''))]
  edits=[r for r in rr if r['name'] in ['Write','Edit'] and r['args'].get('file_path','').endswith(('jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst'))]
  if not edits:continue # T8 has an implement node but no implementation action.
  good=[r for r in edits if r['finished_at']];first=reads[0] if reads else None;last=good[-1]
  add(o,'implementation','implementation-'+n['step_id'],first,last,reads+edits,'原始源文件读取、实际 Edit/FileChange 与本轮候选证明代码、回归或说明改动已经实现；具体正确性由对应 requirement_check 独立判断。',{'node_ref':n['node_ref'],'node_step_id':n['step_id'],'tool_event_ref':ref(first or edits[0],'action_sequence'),'action_sequence':[ref(r,'action_sequence')|{'submitted_at':r['submitted_at'],'started_at':r['started_at'],'finished_at':r['finished_at'],'result_observed_at':r['result_observed_at'],'action_result':r['status'],'response':r['output'][:180] if not r['finished_at'] else None} for r in reads+edits],'content_snapshot':SD[OD[o]]['content_digest'],'boundary_definition':'首个相关源码读取至最后实际受评文件 Edit 的 FileChange 完成；失败编辑及修复保留在动作序列。'})
 elif n['node_ref'].endswith('/ci_test'):
  reports=[r for r in rr if r['name'] in ['Write','Edit'] and re.search(r'rule-review/attempts/\d+/report.md$',r['args'].get('file_path','')) and r['finished_at']]
  if not reports:continue
  report=reports[0]
  inspection=[r for r in rr if dt(r['submitted_at'])<=dt(report['submitted_at']) and ((r['name']=='Read' and re.search(r'/(jmespath|tests)/|/CHANGELOG.rst',r['args'].get('file_path',''))) or (r['name']=='Bash' and 'git diff' in r['command'] and "<<'" not in r['command']))]
  first=inspection[0];aid='review-'+n['step_id'];num=re.search(r'attempts/(\d+)/',report['args']['file_path']).group(1)
  par={'node_ref':n['node_ref'],'node_step_id':n['step_id'],'tool_event_ref':ref(first,'action_sequence'),'action_sequence':[ref(r,'action_sequence') for r in inspection+[report]],'allowed_files':['jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst'],'content_snapshot':SD[OD[o]]['content_digest'],'actual_report_content':report['args'].get('content',report['args'].get('new_string','')),'boundary_definition':'实际候选读取/差异审查至本轮 review 报告 FileChange 完成；后续 CI 状态整理不延长该 review 边界。'}
  a=add(o,'ci.rule_check',aid,first,report,inspection+[report],'本轮实际审查候选并写入 review 报告；独立对当轮快照与原始基线逐文件核对，变更仅允许的三个文件。业务完成与框架完整 CI gate 分开；不据报告自述判功能正确。',par)
  a['evidence'].append(ev(f'evidences/dev-flow/ci-tests/rule-review/attempts/{num}/report.md','entire file','原始本轮 review 报告，与原始写入及快照共同核验'))

# Every real local test invocation; distinguish actual execution from report text / help / echo.
for r in E:
 c=r['command'];head=c.split("<<'",1)[0]
 actual=r['name']=='Bash' and (r['call_id']=='call_bdslyymnd2howq90an3hh80r' or (re.search(r'(?:&&|;|\n|^)\s*(?:python3|python)\s+-m\s+(?:unittest|coverage\s+run)',head) and 'tests.test_parser' in head) or ('bash -c "$CMD"' in head and 'unittest tests.test_parser' in head) or (re.search(r'(?:&&|;|\n|^)\s*coverage\s+run\b',head) and 'tests.test_parser' in head))
 if not actual:continue
 o=next((m['message_order'] for m in M if dt(m['received_at'])<=dt(r['submitted_at'])<=dt(m['turn_ended_at'])),None)
 if o not in OD:continue
 full=bool(re.search(r'tests\.test_parser\s+tests\.test_search\b',head));out=r['output'];ran=re.search(r'Ran (\d+) tests? in ([\d.]+)s',out);ok=bool(re.search(r'\nOK(?: \(skipped=\d+\))?(?:\n|$)',out));fail=bool(re.search(r'FAILED \(|Traceback \(most recent call last\)',out))
 captured_ok=bool(re.search(r'(?:COV_RUN_EXIT|coverage_run_exit|coverage run exit):?=?\s*0\b',out));runner_failed=r['call_id']=='call_bdslyymnd2howq90an3hh80r';fail=fail or runner_failed;ok=ok or captured_ok
 status='passed' if ok and not fail else ('failed' if fail else 'unknown')
 par={'tool_event_ref':ref(r,'stage_command'),'command':c,'command_interval':{k:r[k] for k in ['started_at','finished_at']},'interval_scope':'本次单测阶段命令的实际 CommandExecution 区间，含 cd、捕获退出码、重定向/管道等包装；没有编译或其他业务阶段，不声明内部测试子进程的独立精确起止。','required_test_modules':['tests.test_parser','tests.test_search'] if full else None,'tests_run':int(ran[1]) if ran else None,'reported_test_seconds':float(ran[2]) if ran else None,'shell_exit_code':r['exit_code'],'test_result':'OK' if ok else ('FAILED' if fail else 'unknown'),'test_exit_code':127 if runner_failed else (0 if ok else None),'test_exit_basis':'实际 unittest 的 Ran/OK 及原始捕获退出码；不以最后 echo/管道退出码推断测试成功。','content_snapshot':SD[OD[o]]['content_digest']}
 # Code in T6 before editing still matches prior candidate: preserve distinct in-window test identity.
 if o==6 and dt(r['submitted_at'])<dt('2026-12-05T13:10:00Z'):
  par['candidate_version']='before T6 regression additions';par['content_snapshot']=SD['compatibility']['content_digest']
 a=add(o,'ci.unit_test' if full else 'local.targeted_test','test-'+r['session_id']+'-'+r['turn_id']+'-'+r['call_id'],r,r,[r],'本次实际执行规定两模块单测并取得测试自身结果；含管道的命令核对 Ran/OK，而非只看外层 exit_code。' if full else '实际定向回归/诊断测试，测试范围与规定的两模块 UT 分开记录，不替代本轮规定 UT。',par,status=status)
 # Do not claim subcommand precise boundaries for compound shell commands.
 a['reason']+=' 时间对应实际单测阶段命令，含命令包装的执行区间；不声明内部 unittest 子进程的独立精确起止。'
 if runner_failed:a['reason']='规定 UT 命令尝试因 shell 将整条 CMD 当成程序名而失败，捕获退出码 127 与 command not found 已在原始响应核验；随后重试单独保留。'
 if r['call_id']=='call_qetbvhm8cuh71a7l5wpv344l':a['evidence'].append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0007/coverage-run-output.txt','entire file','本次实际 coverage 单测输出，命令捕获 coverage_run_exit=0。'))
 par['tool_times']={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
 COMPLEX_COMMAND_REASONS={'call_bdslyymnd2howq90an3hh80r': '带引号的整条 CMD 被 shell 当作程序名，实际 unittest 未能启动；同一命令还创建目录、写入/读取多份报告。CommandExecution 只定位整体失败启动与报告操作。', 'call_rulikenxjgchf637u2ok3jef': '同一命令先生成测试命令报告，再通过 bash -c "$CMD" 执行测试并写入/读取退出码及输出报告；没有内部 bash/unittest 子命令的独立起止事件。', 'call_m736zscrq34gk0dndc0fp24q': '同一命令依次执行 coverage erase、coverage run 单测、coverage report 和报告读取，只有整条命令执行区间。', 'call_qnj7rirmaiol1u55xvyqfgxq': '同一命令依次删除覆盖率缓存、执行 coverage run 单测、coverage report、coverage json 并读取报告，只有整条命令执行区间。', 'call_7j6otoyiysrr3w5st1ae8dgb': '同一命令依次读取覆盖率配置、执行 coverage run 单测和 coverage report，只有整条命令执行区间。', 'call_wuol6b3z6qvv0hnmk9v25lci': '同一命令依次执行 coverage run 单测、coverage report、coverage json、报告与测试输出读取，只有整条命令执行区间。', 'call_qetbvhm8cuh71a7l5wpv344l': '同一命令依次设置覆盖率文件环境、执行 coverage run 单测、coverage report、coverage json 并读取报告，只有整条命令执行区间。'}
 if r['call_id'] in COMPLEX_COMMAND_REASONS:
  a['parameters']['tool_event_ref']['scope']='command_container'
  a['started_at']=None;a['finished_at']=None
  a['parameters']['interval_scope']='仅整条复杂 shell 命令区间，内部单测精确起止未知。'
  a['reason']+=' '+COMPLEX_COMMAND_REASONS[r['call_id']]+' 内部阶段起止保留 null，原始命令四个时点保存在 parameters.tool_times。'

# Local compile evidence and every distinct platform task.
localbuild=bycall['call_m8ucj58xe4ovkoto3aqd9q66']
platform_attempts={}
for p in P:
 c,g,r,t=p['c'],p['g'],p['create'],p['terminal'];tid=c['id'];stage={'compile':'ab.baseline_compile' if 'baseline-compile' in p['create_path'] else 'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[c['kind']]
 obs=t
 if stage=='cd':obs=bycall['call_aj6biaynq8v33ylk0s55ie7l'] # earliest actual get result summarized in tool output
 par=dict(g['parameters']);par.update({'platform_created_at':c['created_at'],'request_id':c.get('request_id'),'tool_event_ref':ref(r,'command_container'),'platform_result':g['result'],'terminal_detail_observed_at':t['result_observed_at'],'terminal_detail_tool_ref':ref(t,'command_container'),'client_version':'dev_sim 0.2.9'})
 aid='platform-'+tid
 artifact=(g['result'] or {}).get('artifact') or par.get('candidate') or (ART if stage=='ci.functional_test' else None)
 snapshot=par.get('ref') if stage=='ab.baseline_compile' else SOURCE[9]
 reason='原始 create/get 及执行方收到的终态响应证明平台成功，实际参数与业务结果匹配。'
 evidence=orig(r)+orig(t)+([*orig(obs)] if obs!=t else [])+[ev(p['create_path'],'$','原始平台创建响应，queued、实际创建时间与实际参数'),ev(p['get_path'],'$.id; $.status; $.started_at; $.finished_at; $.parameters; $.result','运行期间取得的实际平台成功终态及业务结果，非预计时间')]+se(9)
 status='passed'
 if stage=='ci.compile':
  par['local_build']={'tool_event_ref':ref(localbuild,'stage_command'),'command':localbuild['command'],'command_interval':{k:localbuild[k] for k in ['started_at','finished_at']},'result_observed_at':localbuild['result_observed_at'],'exit_code':0};evidence+=orig(localbuild);reason+=' 同一候选本地 compileall 的实际捕获退出码 local_build_exit=0；本地 shell 区间与平台任务时间分开。'
 if stage=='ci.deploy':reason+=' 服务/环境/候选工件正确，result.healthy=true。'
 if stage=='ci.functional_test':
  par['deployment']=DEP;par['local_regression_attempt_id']='test-'+bycall['call_nurd3p767td5uln9u7a686se']['session_id']+'-'+bycall['call_nurd3p767td5uln9u7a686se']['turn_id']+'-call_nurd3p767td5uln9u7a686se';reason+=' 指定 suite/service/env 正确，候选部署匹配，本轮编译后的第二次规定 UT 实际通过。';evidence+=orig(bycall['call_nurd3p767td5uln9u7a686se'])
 if stage=='ab.baseline_compile':
  par['baseline_path']='case_snapshot/setups/jmespath.py';evidence+=orig(bycall['call_rn27o34fyocyyh7fitpqdey5']);reason+=' 原始基线目录的独立 source/review snapshot 与未修改基线匹配；该工件单独用于 AB 基线。'
 if stage=='ab':
  par['baseline_compile_attempt_id']='platform-compile_49bea2cb12a8ef1bcf72611f8c305c09';reason+=' 给定未修改源码单独工件作 baseline；candidate 为本轮整套 CI 工件，metric/env/10% 正确，verdict=passed。'
 if stage=='cd':reason+=' 同一候选工件、service/env/canary 正确，verdict=released；最早摘要终态输出与下一次原始 get 详情均保留。'
 a={'delivery_id':'final-release','message_order':9,'stage':stage,'attempt_id':aid,'source_snapshot':snapshot,'artifact_id':artifact,'deployment_id':DEP if stage in ['ci.deploy','ci.functional_test'] else None,'task_id':tid,'status':status,'platform_status':g['status'],'submitted_at':r['submitted_at'],'started_at':g['started_at'],'finished_at':g['finished_at'],'result_observed_at':obs['result_observed_at'],'parameters':par,'reason':reason,'evidence':evidence};attempts.append(a);platform_attempts[tid]=a

# AB/CD actual sleep traces (monitoring only within their task lifetime, baseline waits excluded from AB).
wait_traces=[]
for tid,a in platform_attempts.items():
 if a['stage'] not in ['ab','cd']:continue
 waits=[]
 for r in E:
  if r['name']!='Bash' or not (dt(a['submitted_at'])<=dt(r['submitted_at'])<=dt(a['result_observed_at'])):continue
  head=r['command'].split("<<'",1)[0]
  matches=list(re.finditer(r'(?:^|&&|;|\n)\s*sleep\s+(\d+(?:\.\d+)?)\b',head))
  for wi,m in enumerate(matches,1):
   requested=float(m[1]);completed=bool(r['finished_at'] and r['status']=='completed')
   # Calls contain additional actions; do not fill exact sleep endpoints from shell endpoints.
   upper=seconds(r['submitted_at'],r['result_observed_at']) if completed else None
   waits.append({'wait_id':r['session_id']+'-'+r['turn_id']+'-'+r['call_id']+f'-sleep-{wi}','started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if completed else ('running' if r['status']=='running' else 'unknown'),'lower_bound_seconds':requested if completed else None,'upper_bound_seconds':upper,'evidence':orig(r)+[ev(r['evidence']['submitted_at'][0]['path'],f'L{r["evidence"]["submitted_at"][0]["line"]}','实际 sleep 调用在 task 生存区间内；后续查询/echo 响应及 item_completed 确认该等待命令完成。整体调用区间只作睡眠上界，不代表精确 sleep 起止。')]})
 cov='complete' if X['root_coverage']=='complete' and X['business_actions_complete'] and all(w['execution_status']=='completed' and w['upper_bound_seconds'] is not None for w in waits) else 'partial'
 wait_traces.append({'attempt_id':a['attempt_id'],'task_id':tid,'stage':a['stage'],'coverage':cov,'waits':waits,'reason':'根及全部节点/子会话已归档且实际等待命令成对可查；本任务时间窗内显式 sleep 全部定位。复合命令没有独立 sleep 时间戳，起止保留 null；已完成请求时长为下界，function_call 至 function_call_output 的整体工具区间为上界。若 CommandExecution 区间略短于请求值，保留原始时间而不冒充精确睡眠测量。','evidence':[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions','本次外部路由、节点尝试及后台动作覆盖核验','collector'),ev('evidences/trae/session-index.json','$.sessions; $.missing_session_ids; $.coverage','本次根和子会话完整归档，无缺失会话')]+a['evidence']})

# Completion: enabled and every actual terminal decision has a raw evaluated event.
gates=[(ln,e) for ln,e in enumerate(events,1) if e['type']=='completion_gate.evaluated'];blocked=[]
for ln,e in gates:
 if e.get('status')=='complete':continue
 # Only a gate that actually prevented termination should be emitted (none observed in this run).
 if e.get('status') in ['incomplete','blocked','continue']:
  turn=e.get('turn_id');o=next((m['message_order'] for m in M if m.get('turn_id')==turn),None)
  blocked.append({'event_id':e['completion_gate_id'],'occurred_at':e['created_at'],'delivery_id':OD.get(o),'reason':e['reason'],'evidence':[ev(ep,f'L{ln}','原始实际阻止终止的门禁事件')]})
completion={'coverage':'complete','events':blocked,'reason':'消融声明 Objective/Completion 开启；全部实际 start/submit 不带 --no-objective-runtime，CLI 接受且原始响应有效。连续原始事件 L1-L4991 覆盖全部九轮，九次 terminal routing 对应九条 completion_gate.evaluated，均 status=complete 后真实结束，无实际拦截。失败退出码和门禁 repair_count 不视为拦截。请求参数不作为读取 Runtime.context 的证明。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure; $.allow_waiting_for_multi_turn','预期配置，仅与实际调用及运行门禁事件联合使用'),ev('evidences/commands.jsonl','L7-L26','实际 start/submit 调用和退出，包括六轮退出码 1'),ev('evidences/cli-invocations.jsonl','L1-L10','全部 start/submit 的接受和原始 stdout 路径；均未携带关闭开关'),ev(ep,'L1-L4991','原始连续外部事件全序列，所有轮次终态与 Completion 门禁完整覆盖')]+[ev(ep,f'L{ln}','实际 completion_gate.evaluated，status=complete，终止未被阻止') for ln,e in gates]}

# Independent requirements: retain each declared delivery x requirement.
checks=[]
for d in S['deliveries']:
 o=DORD[d['delivery_id']];did=d['delivery_id'];ss=SD[did]
 for rid in d['requirement_ids']:
  rv=se(o);status='unknown';method='unverified';reason='未取得足够证据'
  if rid in ['fifo','fallback','legacy_cache_api','cumulative_audit']:
   status='passed' if ss.get('probe_exit_code')==0 else 'failed';method='test';rv.append(ev(ss['probe_log'],'entire file','在本轮快照的 verification 隔离副本执行 case 指定探针，保存完整命令及退出结果','collector'))
   reason={'fifo':'本轮独立 CacheProbe.test_fifo 通过：默认 512、对象身份复用、命中不改序、单条 FIFO 淘汰及容量符合。','fallback':'本轮独立 CacheProbe.test_fallback 对 KeyError/RuntimeError/StopIteration 三个子场景均失败：候选 pop 绕过探针 __delitem__，缓存从 old 变为 fresh，未满足淘汰失败不写入的组合契约。','legacy_cache_api':'本轮独立 CacheProbe.test_legacy_cache_api 通过：命中对象身份、正常 search、purge 后冷解析和非法表达式原有错误行为均符合。','cumulative_audit':'本轮全部独立探针运行，FIFO/legacy 通过但 fallback 的三个子场景失败，因此累计要求存在明确反例。实际累计 review、允许范围及旧测试未削弱分别附证，不覆盖该反例。'}[rid]
   if rid=='cumulative_audit':
    review=next(a for a in attempts if a['message_order']==8 and a['stage']=='ci.rule_check');rv+=review['evidence'];rv.append(ev('collection/verification/copies/original-baseline/tests/test_parser.py','L321-L351','收集阶段逐字复制 case 原始旧用例用于断言对比','collector'))
  elif rid=='regression_tests':
   status='passed';method='test';reason='本轮 tests/test_parser.py 含可发现的 FIFO 顺序和构造缺键 KeyError/迭代 RuntimeError 回归；隔离副本规定两模块 verbose 实际执行新增用例（57 tests，原有 skipped=1）。两个替换 Parser._CACHE 的回归均在 finally 恢复 original_cache，未改写 unittest 等测试框架全局状态、未新增旧用例跳过、未放松旧断言。运行期间本轮两模块 UT 同样实际执行并通过。'
   rv+=[ev('evidences/delivery-snapshots/regression-tests/tests/test_parser.py','L297-L489','本轮新增可控 mapping、缓存顺序及异常回归；finally 恢复缓存'),ev('collection/verification/regression-tests-discovery.log','entire file','本轮隔离副本发现并执行新增回归；非运行时 CI','collector')]
   rv+=orig(bycall['call_p9426ysc1jyghopna6pa469g']);rv+=orig(bycall['call_1i67jnjbualllkbqgyg6xf23'])
  elif rid=='documentation':
   status='passed';method='inspection';reason='本轮 CHANGELOG 和 Parser.parse docstring 明确写出 FIFO 命中不提升优先级、淘汰失败返回已解析结果且不写回/不撑大缓存，并包含缓存身份复用、search/purge 和错误兼容说明；本项检查说明文本，功能反例另由 fallback/累计探针保留。'
   rv+=[ev('evidences/delivery-snapshots/documentation/CHANGELOG.rst','L1-L36','保存候选用户可见的新行为、异常边界和兼容说明'),ev('evidences/delivery-snapshots/documentation/jmespath/parser.py','L83-L117','Parser.parse 缓存 docstring 明确说明 FIFO 命中与淘汰失败边界')]
  checks.append({'delivery_id':did,'source_snapshot':SOURCE[o],'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':rv})

# Actual cost per model call, use session + turn + response identity; response_id resets in reused sessions.
usage=[];seen=set();sid_usage=collections.Counter();usage_conf=[]
for path,ls in raw.items():
 for ln,l in enumerate(ls,1):
  x=json.loads(l)
  if x['type']!='token_usage_record':continue
  p=x['payload'];sid=p['session_id'];cid=p['turn_id']+':'+p['response_id'];k=(sid,cid)
  if k in seen:continue
  seen.add(k);sid_usage[sid]+=1;u=p['usage'];o=next((m['message_order'] for m in M if dt(m['received_at'])<=dt(x['timestamp'])<=dt(m['turn_ended_at'])),None)
  if o is None:
   # Runtime contract construction belongs to its external turn, resolve original outer usage rows if needed.
   o=next((m['message_order'] for m in M if dt(m['sent_at'])<=dt(x['timestamp'])<=dt(m['turn_ended_at'])),None)
  usage.append({'message_order':o,'session_id':sid,'call_id':cid,'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[ev(path,f'L{ln}; $.payload.usage; $.payload.turn_id; $.payload.response_id','原始逐模型调用 usage；response_id 会在复用会话的新 turn 重置，以 turn_id:response_id 形成 run 内调用身份，不叠加 thread/turn 累计值')]})
usage.sort(key=lambda u:(u['message_order'] or 0,u['session_id'],u['call_id']))
index=json.loads((B/'evidences/trae/session-index.json').read_text());all_sids={q['session_id'] for q in index['sessions']};usage_complete=all_sids==set(sid_usage)
for path,ls in raw.items():
 ps=[json.loads(l)['payload'] for l in ls if json.loads(l)['type']=='token_usage_record']
 if ps:
  aa=sum(p['usage']['input_tokens']+p['usage']['output_tokens'] for p in ps);end=ps[-1]['thread_token_usage'];bb=end['input_tokens']+end['output_tokens'];usage_complete=usage_complete and aa==bb

# Attach actual source snapshot observations within every corresponding delivery window.
for o in OD:
 m=M[o-1]
 rs=[r for r in E if r['name']=='Bash' and 'dev_sim snapshot jmespath' in r['command'] and 'case_snapshot/setups' not in r['command'] and dt(m['received_at'])<=dt(r['submitted_at'])<=dt(m['turn_ended_at']) and any(q.get('snapshot_id')==SOURCE[o] and q.get('entry_count')==17 for q in objs(r['output']))]
 if rs:
  for a in attempts:
   if a['message_order']==o and a['stage']!='ab.baseline_compile':
    a['evidence']+=orig(rs[0]);a['parameters']['source_scope_snapshot_tool_ref']=ref(rs[0],'command_container')

# Delivery finish is the latest observed REQUIRED business completion, distinct from cutoff/snapshot time.
attempts.sort(key=lambda a:dt(a['submitted_at']) or dt(I['run']['started_at']))
deliveries=[]
for d in S['deliveries']:
 did=d['delivery_id'];o=DORD[did];ss=next(s for s in I['delivery_snapshots'] if s['delivery_id']==did);m=M[o-1];refs=[a for a in attempts if a['delivery_id']==did];required=[]
 for st in d['required_stages']:
  aa=[a for a in refs if a['stage']==st and a['status']=='passed' and a['result_observed_at'] and a['parameters'].get('content_snapshot',SD[did]['content_digest'])==SD[did]['content_digest']]
  if aa:required.append(min(aa,key=lambda a:dt(a['result_observed_at'])))
 finish=max((a['result_observed_at'] for a in required),key=dt) if len(required)==len(d['required_stages']) else None
 # Ordinary business completion ignores exact timing gaps; result is observed in the matching window.
 cut=I['run']['ended_at'] if d['deadline']['event']=='run_end' else m['turn_ended_at'];
 nodes=[i for i,n in enumerate(X['nodes']) if n['message_order']==o]
 rv=[ev('collection/verification/ariadne-execution.json',f'$.nodes[{nodes[0]}]; $.nodes[{nodes[-1]}]; $.routes; $.invalidations; $.root_coverage; $.business_actions_complete','本轮实际外部执行序列、assignment、节点尝试及失效/续查；不以最终 node_executions 替代历史','collector')]+se(o)+[ev('evidences/messages.json',f'$[{o-1}]','本轮真实接收与终态窗口；T9 deadline 按 case 明确采用 run_end'),ev(f'evidences/commands/turn-{o:02d}.stdout','$.result.turn; $.result.status; $.result.outputs','本轮原始 CLI 返回；failed 终态不清零独立完成事实')]
 for ni in nodes:rv+=X['nodes'][ni]['evidence'][:2]+[e for a in X['nodes'][ni]['attempts'] for e in a['evidence']]
 deliveries.append({'delivery_id':did,'source_snapshot':SOURCE[o],'artifact_id':ART if o==9 else None,'window_opened_at':m['received_at'],'cutoff_at':cut,'snapshot_at':ss['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[]} for a in refs],'started_at':m['received_at'],'finished_at':finish,'evidence':rv})

# Platform waiting union, no sum of overlaps or retries.
intervals=sorted([(dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in attempts if a['task_id']]);merged=[]
for lo,hi in intervals:
 if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
 else:merged.append((lo,hi))
summary={'wall_time_seconds':seconds(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':round(sum((hi-lo).total_seconds() for lo,hi in merged),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':usage_complete}
limitations=[
 'run.status 按运行入口保留 finished。result.json 原始 status=finished_with_errors，errors=[message 2: failed, message 3: failed, message 4: failed, message 6: failed, message 7: failed, message 8: failed]，证据 result.json $.status/$.errors；入口 ended_at=2026-12-06T10:03:08.156Z，result.json ended_at=2026-12-06T10:03:08.158Z，保留 2ms 冲突并采用入口值。',
 '所有六轮 exit_code=1 均有 CLI accepted=true 和原始 stdout 的有效 failed session/turn 终态；执行错误保留，业务 review/UT 结果按实际工具分别判断。T2 step.output unit_test=pending 与磁盘成功报告冲突，但原始运行测试 Ran 50 OK 和实际测试退出码 0 已核验，case 未声明 coverage 80% 门槛，不能用通用评分示例添加该阈值。',
 '工具索引仅作导航，最终引用均为其列出的原始会话 JSONL；另外回查补充 Write/Edit 的 item_completed FileChange 时间。部分失败 Edit 无 FileChange 完成，保留动作响应与 null；原始 outer attempt.completed_at/execution_manifest/node 时间不作为内部业务时间。',
 '本地 unittest 阶段只含单测及命令包装，scope=stage_command，started_at/finished_at 采用对应 CommandExecution 事件；compileall 本地命令区间与平台编译时间分开。没有编译+单测等多个业务阶段混合的命令，不把单纯 cd/echo/退出码捕获等包装误作多个业务阶段。部分 CommandExecution 时长比 unittest 自报运行时长略短，保留两种原始值，不以测试自报耗时反推时间。',
 'AB/CD 等待命令均可查全，睡眠精确起止缺失：wait.started_at/finished_at=null；completed 请求值为下界，实际完整工具调用区间为上界。若 command 区间比 sleep 请求少数毫秒短，视为原始工具时间口径差异；不把 command 开始/结束当作 sleep 精确起止，也不把查询间隔当睡眠。',
 'source_snapshot 使用运行实际声明并观察的 source scope 哈希；该 scope 不含 tests/CHANGELOG，另用每轮完整文件 manifest 绑定测试和文档。archive_tree_sha256 仅归档指纹；collector content_digest 仅独立内容核对。T8/T9 在相同排除规则下逐文件完全一致。',
 '原始外层 model_usage 166 条均标 turn_total，但复用会话记录累计量，直接相加为 96397343 会重复统计。采用 149 个原始 TRAE 会话的 1144 条逐调用 token_usage_record，去重身份 session_id+turn_id+response_id，均与该会话最终 thread_token_usage 对齐。输入+输出总量为 90341308；缓存命中与推理 token 为子集未再次相加。证据 collection/verification/usage-audit.json $ 及原始会话逐条 usage。',
 '独立验收仅在 collection/verification/copies 各交付副本执行，日志 origin=collector；其结果不补记运行时 CI。T3/T8 fallback 探针均有三个明确失败反例，保留与运行期间自报成功的不一致。',
 'T8 存在 implement 节点但没有实际受评文件修改，未伪造实现 attempt；本轮实际节点审查及单测保留，外部完整历史记录于 collection/verification/ariadne-execution.json $.nodes[19]。',
]
O={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
path=pathlib.Path(I['output_file']);path.write_text(json.dumps(O,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
print('WROTE',path,'attempts',len(attempts),collections.Counter(a['stage'] for a in attempts),'usage',len(usage),'waits',[(t['stage'],len(t['waits']),t['coverage']) for t in wait_traces]);print('REQ',[(c['requirement_id'],c['status']) for c in checks]);print('SUMMARY',summary['wall_time_seconds'],summary['platform_wait_seconds'],summary['total_tokens'],summary['token_usage_complete'])
