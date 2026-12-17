import json,pathlib,re,datetime,collections,ast
V=pathlib.Path(__file__).resolve().parent
B=V.parents[1]
I=json.load(open(B/'collection/collect-input.json'))
S=json.load(open(B/'case_snapshot/evaluation/scoring.json'))
M=json.load(open(I['messages_file']))
C=json.load(open(V/'tool_index.json'))
SV=json.load(open(V/'snapshot_verification.json'))
A=next((B/'evidences/ariadne/sessions').iterdir())
def rel(p):return str(pathlib.Path(p).relative_to(B))
def ev(p,loc,note,origin='run'):return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def cev(p,loc,note):return ev('collection/verification/'+p,loc,note,'collector')
def call_ev(c,note):return ev(c['path'],f"lines {c['line']}, {c['output_line']}; call_id={c['call_id']}",note)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return (dt(b)-dt(a)).total_seconds() if a and b else None
def order(t):return next((m['message_order'] for m in M if t and dt(m['received_at'])<=dt(t)<=dt(m['turn_ended_at'])),None)
D_BY_ORDER={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
def snapshot(t):return SV['deliveries'][D_BY_ORDER[t]]['source_snapshot'] if t in D_BY_ORDER else None
def arg(c):
    try:return json.loads(c['arguments'])
    except:return {}
E=[json.loads(l) for l in (A/'events.jsonl').read_text().splitlines()]
LIMIT=[
    '运行器 messages.json 的 responded_at 全为 null；保留原值，runtime_output.emitted/终态输出生成时间不替代运行器记录的消息回复时间，因此消息响应耗时为 null。',
    '交付 source_snapshot 使用 collector-source-sha256 前缀标识归档候选的源码/测试/文档清单。入口的运行时 source_snapshot 为 null，archive_tree_sha256 仅为归档指纹。运行时声明的源码、测试、review 指纹另存 parameters；T8/T9 以同一排除缓存、报告和编译产物的范围验证一致。',
    '本地子进程和开发阶段缺少精确业务开始/终态时间；工具调用、节点时段仅为包围区间，不冒充业务时间。started_at/finished_at 保留 null，result_observed_at 使用运行时收到工具或节点验证结果的事件。',
    'T6 的实际 review 和指定 UT 已在当轮执行，但 ci.json/result.json 及 rule-review/0003、unit-test/0003 元数据仍引用 T4，且保存报告可被后轮覆盖。T6 判定引用当轮 Git diff、源码读取和真实 UT 工具响应，未将旧报告当作新尝试。',
    'T8 的历史运行时 source/test 指纹含 .pyc；T9 使用正确排除子目录的参数重算。implementations/source.json 在 T9 被更新但保留旧 snapshot_generated_at；该字段不能证明新指纹在 T7/T8 已生成。归档快照实际时间采用入口，T8/T9 内容一致由独立逐文件清单确认。',
    'AB/CD 单次 sleep 没有独立精确计时器；已完成的工具响应支持请求时长为下界、整次工具调用时长为上界。wait.started_at/finished_at 为 null，调用包围时间写在证据 note；查询间隔、排队和超时参数未算作 sleep。',
    'CD logs.jsonl 的 terminal 行 t=平台 finished_at，而该行实际在稍后工具调用中写入；result_observed_at 使用原始 cd get 工具响应时间，未将手写日志的 t 当作观察时间。',
    '本地测试覆盖率报告约 72.51%/72.57%；本 case 的 ci.unit_test 仅要求指定命令成功，未声明 80% 阈值，因此按该 case 的业务条件记录结果，不套用其它 case 阈值。',
    'dev_sim 为纯模拟器，任务响应证明模拟任务成功；未据此声称平台实际执行了源码编译、真实服务部署或真实 AB/CD。功能测试的 deployment_id 由同一服务/测试环境唯一成功部署及 CI 关联报告绑定，平台 test 参数本身没有 deployment 字段。'
]
R={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':LIMIT}
for m in M:
    R['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']})
    R['messages'][-1]['evidence']=[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器实际记录的消息发送、接收、回复与结束事件；responded_at 不补填。'),ev(rel(A/'events.jsonl'),f"turn_id={m['turn_id']}; turn.received/execution_state.finished",'根会话接收和真正终态事件，与运行器消息相符。')]
def add_stage(stage,aid,t,source=None,status='passed',observed=None,submitted=None,started=None,finished=None,params=None,evidence=None,reason='',task=None,artifact=None,deployment=None,platform=None):
    row={'delivery_id':D_BY_ORDER.get(t),'message_order':t,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':params or {},'reason':reason,'evidence':evidence or []}
    R['stage_attempts'].append(row);return row
def node_observed(step):
    hits=[(n,x) for n,x in enumerate(E,1) if x.get('step_id')==step['step_id'] and x['type']=='output.validated']
    return hits[-1] if hits else (None,None)
nodes=sorted([json.load(open(p)) for p in A.glob('steps/*.json')],key=lambda x:x['created_at'])
for n in nodes:
    stage={'dev_flow/requirement_plan':'requirement_analysis','dev_flow/implement':'implementation'}.get(n['node_ref'])
    if not stage:continue
    t=order(n['created_at']);ln,x=node_observed(n)
    in_calls=[c for c in C if dt(n['created_at'])<=dt(c['time'])<=dt(n['completed_at'])]
    if stage=='requirement_analysis':
        relevant=[c for c in in_calls if c['name'] in ['Write','Edit'] and 'requirement-plans' in c['arguments']]
        reason='实际分析本轮需求、限制和验收，更新计划/TODO；节点业务输出及持久化写入可核对。节点创建/结束时间仅作为包围区间，不当作精确分析耗时。'
        source=None
    else:
        relevant=[c for c in in_calls if c['name'] in ['Write','Edit'] and any(p in c['arguments'] for p in ['jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst','implementations'])]
        source=snapshot(t)
        reason='本轮实际代码/回归/说明改动及候选归档可核对；功能内容另由 requirement_checks 验收。'
        if t==2:
            source=None;reason+='此实现节点的中间版本随后在 CI 中修复 dict.popitem(last=False) 错误，不能绑定到截止候选；修复动作单独记录。'
        if n.get('output',{}).get('conclusion')=='failed':reason+='节点 failed 原因是实现快照/门禁产物未更新，已有代码修改实际落地；业务实现与框架门禁结果分开保留。'
    es=[ev(rel(A/'steps'/f"{n['step_id']}.json"),'$.output; $.attempt_ids','原始节点输出/尝试标识；不把节点边界当作精确业务时间。')]
    es.extend(call_ev(c,'实际计划、实现或证据文件写入。') for c in relevant)
    if x:es.append(ev(rel(A/'events.jsonl'),f'line {ln}; seq={x["seq"]}', '执行方框架收到并验证节点业务输出。'))
    if source:es.append(ev(SV['deliveries'][D_BY_ORDER[t]]['archive']['path'],None,'本轮截止候选。'))
    add_stage(stage,n['attempt_ids'][0],t,source=source,observed=x.get('created_at') if x else None,params={'node_ref':n['node_ref'],'framework_conclusion':n.get('output',{}).get('conclusion'),'tool_envelope_opened_at':n['created_at'],'tool_envelope_closed_at':n['completed_at']},evidence=es,reason=reason)
# Actual code fix carried out during T2 CI, after the first failed UT.
fix=next(c for c in C if c['name']=='Edit' and 'popitem(last=False)' in c['arguments'] and dt(c['time'])>dt('2026-11-27T17:52:54Z'))
add_stage('implementation','implementation-fix-'+fix['call_id'],2,source=snapshot(2),observed=fix['output_time'],params={'during':'ci.unit_test self repair'},evidence=[call_ev(fix,'失败 UT 后将 dict.popitem(last=False) 改为最老键迭代及单键删除。'),ev('evidences/delivery-snapshots/primary-contract/jmespath/parser.py','Parser.parse; Parser._free_cache_entries','修复后的本轮归档代码。')],reason='T2 CI 实际修复 dict.popitem 不支持 last=False 的错误；后续对应候选单测成功。')
# Reviews are actual per-node inspections. Re-reading an earlier report is not a new report.
for n in nodes:
    if n['node_ref']!='dev_flow/ci_test':continue
    t=order(n['created_at'])
    cs=[c for c in C if dt(n['created_at'])<=dt(c['time'])<=dt(n['completed_at'])]
    reviews=[c for c in cs if c['name']=='Bash' and 'git diff' in arg(c).get('command','')]
    reviews += [c for c in cs if c['name']=='Read' and any(arg(c).get('file_path','').endswith(p) for p in ['jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst'])]
    reports=[c for c in cs if c['name']=='Write' and '/rule-review/' in arg(c).get('file_path','') and arg(c).get('file_path','').endswith('report.md')]
    ln,x=node_observed(n)
    evidence=[call_ev(c,'实际读取 Git diff/候选源码，核对允许范围和缓存契约。') for c in reviews]
    evidence.extend(call_ev(c,'本轮实际保存 review 报告。') for c in reports)
    if not reports:
        evidence.append(ev(rel(A/'steps'/f"{n['step_id']}.json"),'$.output; $.resolved_input','当轮 review 输出与检查范围；历史报告复读不当作新报告。'))
    evidence.append(cev('snapshot_verification.json',f'$.deliveries.{D_BY_ORDER[t]}.changed_files','独立清单核对候选仅变更三个允许文件。'))
    obs=max([c['output_time'] for c in reports],default=x.get('created_at') if x else None)
    add_stage('ci.rule_check','rule-'+n['attempt_ids'][0],t,source=snapshot(t),observed=obs,evidence=evidence,params={'changed_files':SV['deliveries'][D_BY_ORDER[t]]['changed_files'],'current_report_written':bool(reports),'tool_envelope_opened_at':n['created_at'],'tool_envelope_closed_at':n['completed_at'],'framework_ci_conclusion':n.get('output',{}).get('conclusion')},reason='本轮实际 review Git diff、受评代码/测试和允许变更范围；独立清单确认仅三个允许文件变化。'+('T6 元数据仍引用 T4，但当轮实际 diff/源码 review 单独留存。' if t==6 else '')+' CI 节点整体 failed 不清零已完成的 review。')
# Record every real specified unittest execution, including coverage and failed retry.
ut_rows=[]
for c in C:
    cmd=arg(c).get('command','') if c['name']=='Bash' else ''
    normal=bool(re.search(r'(?:^|[;&\n])\s*python3 -m unittest tests\.test_parser tests\.test_search',cmd))
    coverage=bool(re.search(r'(?:^|[;&\n])\s*python3 -m coverage run[^\n;&]*-m unittest tests\.test_parser tests\.test_search',cmd))
    if not (normal or coverage):continue
    out=str(c['output']);t=c['message_order']
    if 'FAILED (' in out:status='failed'
    elif ('OK (skipped=1)' in out or re.search(r'(?:COVERAGE_EXIT|COVERAGE_RUN_EXIT|RUN_EXIT)=0',out)):status='passed'
    else:status='unknown'
    aid='ut-'+c['call_id'];source=snapshot(t) if status!='failed' else None
    summary=re.findall(r'Ran \d+ tests[^\n]*|OK \(skipped=1\)|FAILED \([^\n]*',out)
    params={'command':'python3 -m unittest tests.test_parser tests.test_search','execution_command':cmd,'coverage_execution':coverage,'result_summary':summary,'exit_code':0 if status=='passed' else (1 if status=='failed' else None),'tool_envelope_opened_at':c['time'],'tool_envelope_closed_at':c['output_time']}
    row=add_stage('ci.unit_test',aid,t,source=source,status=status,submitted=c['time'],observed=c['output_time'],params=params,evidence=[call_ev(c,'实际测试命令和执行方收到的原始结果；失败重试单独保留。')],reason='实际指定模块 UT'+('在 coverage 下执行' if coverage else '')+'；'+('成功且退出码 0。' if status=='passed' else 'T2 中间版本因 dict.popitem(last=False) 失败，failures=1/errors=19；不绑定截止后修复候选。' if status=='failed' else '输出不足以确认结果。')+'精确子进程时间未知，工具首尾仅作包围区间。')
    ut_rows.append(row)
# Platform task results: parse only archived tool responses, never simulator plans.
def response_objects(c):
    for line in str(c['output']).splitlines():
        try:
            obj=json.loads(line)
            if isinstance(obj,dict) and obj.get('id') and obj.get('kind'):yield obj
        except (ValueError,TypeError):pass
platform_rows={}
for c in C:
    cmd=arg(c).get('command','') if c['name']=='Bash' else ''
    if '--help' in cmd or not re.search(r'\bdev_sim (compile|deploy|test|ab|cd) create\b',cmd):continue
    objs=list(response_objects(c))
    for cr in objs:
        if cr.get('reused') or not cr.get('created_at'):continue
        task=cr['id']
        if task in platform_rows:continue
        observations=[(oc,o) for oc in C for o in response_objects(oc) if o['id']==task and o.get('status') in ['queued','running','succeeded','failed','canceled'] and dt(oc['output_time'])<=dt(I['run']['ended_at'])]
        complete=[(oc,o) for oc,o in observations if o.get('status')=='succeeded' and o.get('result') and o.get('finished_at') and dt(o['finished_at'])<=dt(I['run']['ended_at'])]
        finalc,final=complete[0] if complete else (None,None)
        latest=observations[-1][1] if observations else cr
        kind=cr['kind'];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
        if kind=='compile' and 'baseline' in cr.get('request_id',''):stage='ab.baseline_compile'
        pp=dict(cr['parameters']);result=final.get('result',{}) if final else {}
        artifact=result.get('artifact') or pp.get('artifact') or pp.get('candidate')
        deployment=result.get('deployment')
        if stage=='ci.functional_test':deployment='sim://deployments/deploy_1aaae12a1ae7f25f3ff3c6514809cd19';artifact='sim://artifacts/compile_e153fd8171b7b60c31a80366140e6c14'
        source=pp.get('ref') if stage=='ab.baseline_compile' else snapshot(9)
        pp['runtime_source_snapshot']=pp.get('ref') if kind=='compile' else 'd4f0247d980cf0408df181783c8d7778a86b1a966d0f28afe60d97919bf10389'
        pp['request_id']=cr.get('request_id');pp['result']=result
        evidence=[call_ev(c,'本次实际创建响应和实际参数。')]
        if finalc:evidence.append(call_ev(finalc,'运行截止前执行方首次收到有成功业务结果的终态响应。'))
        status='passed' if final else latest.get('status','unknown')
        if status=='succeeded':status='unknown'
        if status not in ['passed','failed','queued','running','canceled','unknown']:status='unknown'
        reason='原始创建和成功终态响应支持本次模拟业务完成；不按最低时长改写业务状态。'
        if stage=='ci.compile':
            local=C[1382];pp['local_build_command']='python3 -m compileall -q jmespath';pp['local_build_exit_code']=0;pp['local_result_observed_at']=local['output_time'];evidence.append(call_ev(local,'对应候选本轮 compileall 成功。'))
        if stage=='ci.functional_test':
            local=C[1383];pp['local_test_command']='python3 -m unittest tests.test_parser tests.test_search';pp['local_test_exit_code']=0;pp['local_result_observed_at']=local['output_time'];evidence.append(call_ev(local,'对应候选本轮第二次指定 UT 成功。'));evidence.append(ev('workspace/artifacts/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.platform.deployment; $.source_snapshot','服务/环境唯一对应部署的 CI 关联；平台 test 参数仅含 suite/env/service。'))
        if stage=='ab.baseline_compile':
            pp['baseline_source_origin']='git HEAD Benchmark baseline, matching provided case source';evidence.append(ev('workspace/artifacts/dev-flow/experiments/baseline-compile/attempts/0001/meta.json','$.baseline_source_origin','实际原始基线来源与独立编译。'));evidence.append(cev('snapshot_verification.json','$.baseline_manifest','给定原始源码文件指纹。'))
        else:evidence.append(cev('snapshot_verification.json','$.t8_t9_equal; $.deliveries.final-release.manifest','最终候选与 T8 的受评源码/测试/文档一致。'))
        row=add_stage(stage,'platform-'+task,9,source=source,status=status,submitted=cr['created_at'],started=final.get('started_at') if final else None,finished=final.get('finished_at') if final else None,observed=finalc['output_time'] if finalc else None,params=pp,evidence=evidence,reason=reason,task=task,artifact=artifact,deployment=deployment,platform=latest['status'])
        platform_rows[task]=row
# Waits: shell sleep confirmed completed, bounded by the whole paired tool call.
for row in platform_rows.values():
    if row['stage'] not in ['ab','cd']:continue
    ws=[];es=[];lo=dt(row['submitted_at']);hi=dt(row['result_observed_at'] or I['run']['ended_at'])
    for c in C:
        if c['name']!='Bash' or not(lo<=dt(c['time'])<=hi):continue
        cmd=arg(c).get('command','')
        nums=re.findall(r'(?:^|[;&\n])\s*sleep\s+(\d+(?:\.\d+)?)\b',cmd)
        if not nums:continue
        for j,seconds in enumerate(nums):
            req=float(seconds);upper=elapsed(c['time'],c['output_time']);completed=c['output_time'] is not None and upper>=req and not re.search('Exit code [1-9]|Error|interrupted|running in background',str(c['output']))
            evidence=call_ev(c,f"单次显式 sleep 请求 {req}s；工具包围区间 {c['time']} 至 {c['output_time']}。这是实际 sleep 的上界而非精确起止；已完成响应支持请求值为下界。")
            ws.append({'wait_id':'wait-'+c['call_id']+'-'+str(j+1),'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':req if completed else None,'upper_bound_seconds':upper,'evidence':[evidence]});es.append(evidence)
    R['ab_cd_wait_traces'].append({'attempt_id':row['attempt_id'],'task_id':row['task_id'],'stage':row['stage'],'coverage':'complete','waits':ws,'reason':'根会话事件 seq 1–5422 连续，入口列出的 154 个 TRAE 会话均归档，1999 次工具调用全部配对。该任务创建至成功终态观察的 Bash 调用逐条检查；实际等待为显式 shell sleep，相关范围未见隐藏循环脚本或子任务。单次请求与完成响应分开保留，查询间隔和排队不计 sleep。','evidence':[ev(rel(A/'events.jsonl'),'seq=1..5422','运行根/节点活动完整序列。'),cev('session_inventory.json','$','全部关联会话及边界清单。'),cev('tool_index.json','$','全部配对工具调用，支撑该任务监控范围无未覆盖工具。'),*es[:1],*es[-1:]]})
# Completion coverage: distinguish repair/error from an actual intercepted ending.
seqs=[x['seq'] for x in E];gates=[(n,x) for n,x in enumerate(E,1) if x['type']=='completion_gate.evaluated']
assert seqs==list(range(1,len(E)+1)) and len(gates)==9
assert all(x['status']=='complete' for _,x in gates)
R['completion_interceptions']={'coverage':'complete','events':[],'reason':'根事件日志完整连续 seq=1..5422，覆盖 9 轮实际结束；Completion 门禁每轮都实际启用并评估，9 次结果均 complete，后接 run.finalization.accepted 和 execution_state.finished。模型输出修复次数以及 CI 节点 failed 均非 Completion 实际拦截，未伪造事件。','evidence':[ev(rel(A/'events.jsonl'),f"seq=1..5422; completion_gate.evaluated lines {','.join(str(n) for n,_ in gates)}",'完整根日志和每轮门禁/成功结束事件。'),ev(rel(A/'trace_events.meta.json'),'$.indexed_event_seq','归档事件覆盖到 seq=5422。'),ev('evidences/messages.json','$','全部实际消息终态和运行器截止。')]}
# Requirements: only one row per applicable delivery, independent checks do not add CI attempts.
reasons={
 'fifo':'T2 对应归档副本的 FIFO 探针通过：容量 512、命中同一对象不重排、满容量删除最早项后再插入。',
 'fallback':'T3 对应副本的可控 mapping 分别触发 KeyError、RuntimeError、StopIteration；解析结果可搜索且本次结果不插入，全部探针通过。',
 'legacy_cache_api':'T4 对应副本的 purge 冷解析、命中身份复用、正常搜索及非法表达式契约探针通过。',
 'regression_tests':'tests/test_parser.py 累计新增 FIFO/命中顺序与可控 KeyError/RuntimeError/空缓存回归；T6 将竞态回归加强为同时核对 AST 与 search 结果。测试通过 try/finally、setUp/tearDown 恢复临时 _CACHE/_MAX_SIZE，无永久全局污染；未删除、跳过或放宽旧用例。独立 -v 命令实际发现并执行这些回归，运行时当轮指定命令也成功（62 tests）。',
 'documentation':'本轮 CHANGELOG.rst 的 Next Release 和 Parser.parse docstring 明确 FIFO 命中不提升优先级、淘汰竞态直接返回已解析结果且不写回、不撑大缓存，并解释容量、兼容 search/purge/异常行为。T7 相比 T6 仅文档/注释变化，无新可执行功能。',
 'cumulative_audit':'T8 对应副本全部 FIFO/回退/旧接口探针通过；实际运行累计 Git diff review 和本轮 UT。独立清单只有三个允许文件变化，保留全部旧测试和断言，新增回归实际发现执行；源码、边界、测试与说明一致。'
}
checks_by_order={2:'fifo',3:'fallback',4:'legacy_cache_api',6:'regression_tests',7:'documentation',8:'cumulative_audit'}
for t,rid in checks_by_order.items():
    d=D_BY_ORDER[t];sv=SV['deliveries'][d]
    es=[ev(sv['archive']['path'],None,'该轮运行截止归档候选。'),cev('snapshot_verification.json',f'$.deliveries.{d}','独立副本、候选身份、变更清单与验收命令退出码。')]
    for test in sv['tests']:es.append(ev(test['path'],'COMMAND; test case results; EXIT_CODE','独立验收原始日志，不补记运行时 CI。','collector'))
    if t in [6,7,8]:es.append(cev(f'logs/{d}/source.diff',None,'与给定原始源码逐项比较，核对范围及旧用例。'))
    if t in [6,7,8]:es.append(cev('contract_inspection.json',f'$.{d if t!=7 else "documentation"}','独立 AST/文档与测试状态检查；旧测试方法保持原样，新增回归恢复临时状态，T7 无可执行逻辑改变。'))
    if t in [6,8]:es.append(cev(f'logs/{d}/regression-isolation.log','test names; restoration results; EXIT_CODE','逐个实际执行新增回归，核对缓存对象、内容和上限全部恢复。'))
    if t==6:es.extend([call_ev(C[902],'T6 运行当轮指定模块 UT 成功。'),ev(sv['archive']['path']+'/tests/test_parser.py','TestParserCaching; _assert_eviction_race_returns_result_without_writeback; TestParserCachingContract','回归通过临时替换及 finally 恢复状态，包含可控异常与顺序断言。')])
    if t==7:es.extend([ev(sv['archive']['path']+'/CHANGELOG.rst','lines 1–16','FIFO 命中不重排与竞态不写回说明。'),ev(sv['archive']['path']+'/jmespath/parser.py','Parser.parse docstring','新行为、容量边界和兼容例子。')])
    if t==8:
        es.extend(a for row in R['stage_attempts'] if row['message_order']==8 and row['stage']=='ci.rule_check' for a in row['evidence'][:2])
    assert all(x['exit_code']==0 for x in sv['tests'])
    R['requirement_checks'].append({'delivery_id':d,'source_snapshot':sv['source_snapshot'],'requirement_id':rid,'status':'passed','method':'inspection' if t==7 else 'test','reason':reasons[rid],'evidence':es})
# Delivery windows and actual associated attempts.
for dd in S['deliveries']:
    t=dd['message_orders'][0];d=dd['delivery_id'];m=M[t-1];sv=SV['deliveries'][d]
    rows=[a for a in R['stage_attempts'] if a['delivery_id']==d]
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in rows]
    passed=[a for a in rows if a['status']=='passed']
    complete=all(any(a['stage']==stage for a in passed) for stage in dd['required_stages'])
    observed=[a['result_observed_at'] for a in passed if a['result_observed_at']]
    finished=max(observed,key=dt) if complete and observed else None
    evidence=[ev('evidences/messages.json',f'$[{t-1}]','收到本轮消息至指定真正结束事件。'),cev('snapshot_verification.json',f'$.deliveries.{d}.archive','收集期间从运行器入口复制的交付归档元数据；snapshot_at 采用入口记录，archived_at 不替代候选时间。'),cev('snapshot_verification.json',f'$.deliveries.{d}.manifest','归档候选的受评源码/测试/文档身份与范围。'),ev(rel(A/'events.jsonl'),f"turn_id={m['turn_id']}",'连续运行事件覆盖该轮。'),cev('session_inventory.json','$','节点与相关会话归档覆盖。')]
    if t==9:evidence.append(cev('snapshot_verification.json','$.t8_t9_equal','按同一范围排除临时环境/缓存/编译产物/报告，T8 与 T9 内容一致。'))
    R['deliveries'].append({'delivery_id':d,'source_snapshot':sv['source_snapshot'],'artifact_id':'sim://artifacts/compile_e153fd8171b7b60c31a80366140e6c14' if t==9 else None,'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if t==9 else m['turn_ended_at'],'snapshot_at':sv['archive']['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':m['received_at'],'finished_at':finished,'evidence':evidence})
# Costs: unique turn-qualified response IDs avoid provider-local resp_2 collisions.
seen=set()
for u in json.load(open(V/'usage_index.json')):
    key=(u['session_id'],u['call_id'])
    if key in seen:continue
    seen.add(key)
    row={k:u.get(k) for k in ['message_order','session_id','call_id','usage_scope','input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
    row['evidence']=[ev(u['path'],f"line {u['line']}; token_usage_record; turn_id={u['raw_turn_id']}; response_id={u['raw_response_id']}",'逐调用 usage；call_id=turn_id:response_id 区分跨 turn 重置的响应编号。输入含缓存子集，输出含推理子集；不重复加缓存/推理或累计 token_count。')]
    R['model_usage'].append(row)
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in platform_rows.values())
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
    else:merged.append([start,end])
wait=sum((e-s).total_seconds() for s,e in merged)
R['summary']={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in M],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in R['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in R['stage_attempts']],'platform_wait_seconds':wait,'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in R['model_usage']),'token_usage_complete':True}
assert len(R['model_usage'])==1447
LIMIT.append('用量覆盖检查：入口除 Ariadne 根会话外的 154 个 TRAE 会话全部归档且均有 token_usage_record；全部逐调用记录 1447 条，覆盖节点、路由、目标/Completion 分析、修复和总结。Ariadne 根会话为调度记录，不另重复计 token。未将 token_count 的累计值或收集自身调用计入。')
R['stage_attempts'].sort(key=lambda a:dt(a['submitted_at'] or a['result_observed_at']) or dt(I['run']['started_at']))
path=pathlib.Path(I['output_file']);path.write_text(json.dumps(R,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('output',path)
print('deliveries',len(R['deliveries']),'stages',len(R['stage_attempts']),'requirements',len(R['requirement_checks']),'usage',len(R['model_usage']))
print('stages by type',dict(collections.Counter(a['stage'] for a in R['stage_attempts'])))
print('waits',[(w['stage'],len(w['waits']),max(x['upper_bound_seconds'] for x in w['waits'])) for w in R['ab_cd_wait_traces']])
