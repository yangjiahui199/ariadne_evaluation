from evidence_helpers import *
import collections
S=json.loads((V/'source-manifests.json').read_text())
P=json.loads((V/'probe-results.json').read_text())
C=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
(V/'raw-timing-audit.json').write_text(json.dumps(TIMING_AUDIT,ensure_ascii=False,indent=2)+'\n')
EFILE=next((B/'evidences/ariadne/sessions').glob('*/events.jsonl')).relative_to(B).as_posix()
EVENTS=[json.loads(l) for l in lines(EFILE)]
TURN={m['turn_id']:m['message_order'] for m in M}
DM={d['message_orders'][0]:d['delivery_id'] for d in C['deliveries']}
def source(order):return S[DM[order]]['source_snapshot'] if order in DM else None
def sev(d):
    return [ev('collection/verification/source-manifests.json',f'$["{d}"]','本轮真实归档快照的逐文件源码/测试/文档内容身份；独立计算，非 archive_tree_sha256','collector'),whole('evidences/delivery-snapshots/'+d+'/cmp/cmpopts/sort.go','本轮实际源码及 GoDoc'),whole('evidences/delivery-snapshots/'+d+'/cmp/cmpopts/util_test.go','本轮实际回归测试'),whole('evidences/delivery-snapshots/'+d+'/cmp/internal/function/func_test.go','本轮存在允许范围外的内部函数测试变更')]
def ref(r,scope):return {k:r[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def args(r):
    s=raw(r['evidence']['submitted_at'][0]).get('payload',{}).get('arguments','{}')
    try:return json.loads(s)
    except:return {}
def fpath(r):return args(r).get('file_path','').replace(I['workspace']+'/','')
def belongs(t):
    for m in M:
        if m['received_at'] and m['turn_ended_at'] and dt(m['received_at'])<=dt(t)<=dt(m['turn_ended_at']):return m['message_order']
    return None
def dedupe(es):
    seen=set();out=[]
    for e in es:
        key=(e['path'],e['locator'],e['origin'])
        if key not in seen:seen.add(key);out.append(e)
    return out
stages=[]
def attempt(stage,aid,order,params,reason,evidence,status='passed',times=None,task=None,platform=None,artifact=None,deployment=None,ss=None):
    times=times or {};d={'delivery_id':DM.get(order),'message_order':order,'stage':stage,'attempt_id':aid,'source_snapshot':ss or source(order),'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':times.get('submitted_at'),'started_at':times.get('started_at'),'finished_at':times.get('finished_at'),'result_observed_at':times.get('result_observed_at'),'parameters':params,'reason':reason,'evidence':dedupe(evidence)}
    stages.append(d);return d
def sequence(stage,ni,selected,status,reason,extra=None):
    n=A['nodes'][ni];rs=[T[j] for j in selected]
    if not rs:return
    submitted=min((r['submitted_at'] for r in rs),key=dt);starts=[r['started_at'] for r in rs if r['started_at']];ends=[r['finished_at'] for r in rs if r['finished_at']];obs=[r['result_observed_at'] for r in rs if r['result_observed_at']]
    evidence=[e for r in rs for e in tev(r)]+n['evidence']+sev(n['delivery_id'])
    anchor=min(rs,key=lambda r:dt(r['submitted_at']))
    params={'node_ref':n['node_ref'],'node_attempt_ids':[x['attempt_id'] for x in n['attempts']],'tool_event_ref':ref(anchor,'action_sequence'),'action_tool_event_refs':[ref(r,'action_sequence') for r in rs],'boundary_basis':'tool_event_ref 指向本过程最早的实际调用；完整动作序列保存在 action_tool_event_refs。起止为相关实际读取、分析、写入及核验动作的覆盖边界，不采用外层节点时长','reported_source_snapshot':n.get('source_snapshot')}|(extra or {})
    return attempt(stage,n['attempts'][0]['attempt_id']+':'+stage,n['message_order'],params,reason,evidence,status,{'submitted_at':submitted,'started_at':min(starts,key=dt) if starts else None,'finished_at':max(ends,key=dt) if ends else None,'result_observed_at':max(obs,key=dt) if obs else None})
# 分轮需求分析与实现。只选择真实业务动作，框架提示与工具安装不当作阶段边界。
for ni,n in enumerate(A['nodes']):
    if n['node_ref'].endswith('/requirement_plan'):
        sel=[j for j,r in node_tools(n) if fpath(r).startswith(('cmp/','artifacts/dev-flow/requirement-plans/')) or (r['name']=='Bash' and 'git diff' in r['command'] and '<<' not in r['command'])]
        sequence('requirement_analysis',ni,sel,'passed','实际读取当前实现、识别本轮边界与验收并形成/更新计划；忽略报告中自填或错误的 checked_at，边界由原始工具事件确定。')
    if n['node_ref'].endswith('/implement'):
        sel=[j for j,r in node_tools(n) if fpath(r).startswith(('cmp/','artifacts/dev-flow/requirement-plans/')) or (r['name']=='Bash' and any(s in r['command'] for s in ['git diff','dev_sim snapshot','go test','go build']) and '<<' not in r['command'])]
        sequence('implementation',ni,sel,'passed','实际实施或核验本轮候选；T6 和 T9 复核已有实现，未新增受评源码/测试变更，保留这一实际过程。内容符合程度与越界文件另见逐项验收及规则检查。',{'source_mutation_calls':[ref(r,'action_sequence') for j,r in node_tools(n) if r['name'] in ['Write','Edit'] and fpath(r).startswith('cmp/')]})
# 本地 review：每轮记录实际过程，范围条件按 case 核验。
for ni,n in enumerate(A['nodes']):
    if not n['node_ref'].endswith('/ci_test'):continue
    order=n['message_order'];firstut={2:184,3:371,4:537,6:696,7:858,8:919,9:1134}[order]
    ts=node_tools(n)
    sel=[j for j,r in ts if (j<firstut and (fpath(r).startswith('cmp/') or (r['name']=='Bash' and any(x in r['command'] for x in ['git diff','git status','cat go.mod','dev_sim snapshot']) and '<<' not in r['command']))) or (r['name'] in ['Write','Edit'] and 'rule-review/' in fpath(r))]
    if order==8:
        sequence('requirement_analysis',ni,[j for j,r in ts if j<firstut and fpath(r).startswith('cmp/')],'passed','本轮实际阅读累计实现、内部函数及回归，按当前消息执行复核；需求分析与 review 在同一节点内发生。')
    sequence('ci.rule_check',ni,sel,'failed','本轮确有实际候选 review，但累计候选修改了 cmp/internal/function/func_test.go；该文件不在 case 允许的 sort.go、func.go 及 cmp/cmpopts 测试范围内。节点自报 passed 与 case 范围条件冲突。',{'outside_allowed_scope':S[DM[order]]['outside_allowed_scope'],'runtime_review_report_status':'passed'})
# 实际本地 UT 的每次执行单独保存，包括额外重跑及针对包的测试。
full=[184,185,311,332,371,537,696,858,860,919,1134,1135]
targeted=[310,312,644]
for j in full+targeted:
    r=T[j];order=belongs(r['submitted_at']);out=output(r)
    allok=all(re.search(r'^ok\s+github.com/google/go-cmp/'+re.escape(pkg)+r'\s',out,re.M) for pkg in ['cmp','cmp/cmpopts','cmp/internal/diff','cmp/internal/function','cmp/internal/value'])
    if j==696:
        # 命令输出只保留退出码；后续归档 test.log 与该命令 /tmp 输出复制关联。
        log=B/'evidences/dev-flow/ci-tests/unit-test/attempts/0004/test.log';allok=all('github.com/google/go-cmp/'+pkg in log.read_text() for pkg in ['cmp','cmp/cmpopts','cmp/internal/diff','cmp/internal/function','cmp/internal/value']) and 'EXIT_CODE=0' in out
    passed=allok if j in full else ('ok ' in out and 'FAIL' not in out)
    scope=local_command_scope(r['command'])
    params={'tool_event_ref':ref(r,scope),'command':r['command'],'test_scope':'./...' if j in full else 'targeted packages or repeated targeted tests','pipe_exit_does_not_prove_go_test_exit':('| tail' in r['command'])}
    if j==1135:params['statement_coverage_percent']=89.2
    evidence=tev(r)+sev(DM[order])
    if j==696:evidence.append(whole('evidences/dev-flow/ci-tests/unit-test/attempts/0004/test.log','实际命令重定向输出归档；各包成功'))
    times={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    reason='原始输出及已保存测试自身退出码/全量包成功结果支持通过；该调用执行本次本地测试及其结果捕获。'
    if j==1135:
        params['timing_basis']='本次单测阶段包括 go test -coverprofile 和 go tool cover 对同一覆盖率文件的报告生成；原始 CommandExecution 毫秒时点记录这一阶段动作的起止。'
        reason+=' 覆盖率报告属于同一单测阶段，非额外编译或另一项业务动作；scope=stage_command，起止取原始 CommandExecution payload，语句覆盖率实测 89.2%。'
    if scope=='command_container':
        params['command_interval']=dict(times)
        params['internal_stage_timing']='未记录分组内 go test 子进程或多个显式包测试的独立起止；CommandExecution 毫秒时点属于分组或测试输出管道的整条命令。'
        times['started_at']=None;times['finished_at']=None
        reason+=' 原始 CommandExecution 只测量复杂命令整体区间，未单独测量内部单测起止；将整体区间保存在 parameters.command_interval，阶段精确起止填 null，业务通过事实与提交/结果观察时点保留。'
    attempt('ci.unit_test' if j in full else 'local.targeted_test','local:'+r['call_id'],order,params,reason,evidence,'passed' if passed else 'unknown',times)
# 混合 go build + go test 的内部起止未独立测量，保留命令整体区间。
r=T[1139];interval={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
mixed=attempt('ci.unit_test','local:'+r['call_id']+':post-build-test',9,{'tool_event_ref':ref(r,'command_container'),'command':r['command'],'command_interval':interval},'同条命令明确捕获构建退出码 0 与构建后全量测试退出码 0；内部 go test 起止未知，不能用混合命令区间充当内部测试精确时长。',tev(r)+sev('final-release'),'passed',{'submitted_at':r['submitted_at'],'started_at':None,'finished_at':None,'result_observed_at':r['result_observed_at']})
r=T[643]
attempt('ci.compile','local:'+r['call_id']+':local-build-only',6,{'tool_event_ref':ref(r,'stage_command'),'command':r['command'],'local_build_only':True,'pipeline_masks_build_exit':True},'T6 实际额外执行本地 go build，但管道后报告的是 head 的退出码且未执行对应模拟编译；缺组合业务通过证据，保留 unknown，不构造平台任务。',tev(r)+sev('regression-tests'),'unknown',{k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']})
# 以运行期真实 create/get/status/metrics 返回建立平台尝试；同 task_id 查询去重。
platform={};raw_observations={}
for j,r in enumerate(T):
    if r['name']!='Bash':continue
    shell=executable(r['command'])
    if not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|status|metrics|details|progress)\b',shell):continue
    for o in objs(output(r)):
        if not isinstance(o,dict) or not o.get('id') or o.get('kind') not in ['compile','deploy','test','ab','cd'] or 'status' not in o:continue
        tid=o['id'];raw_observations.setdefault(tid,[]).append((j,r,o))
        if re.search(r'dev_sim '+o['kind']+r' create\b',shell) and o.get('created_at') and not '--help' in shell:
            platform.setdefault(tid,(j,r,o))
known_paths={'compile_7c88a8ee0a66602ec0b99eea171e538f':'ci-tests/compile/attempts/0001','deploy_aa74872d9e0f43933ff102b466b37d0e':'ci-tests/deploy/attempts/0001','test_f635974eb0944b889bdb5de699d647a4':'ci-tests/functional-test/attempts/0001','compile_82bd2a0c24fc0e787431ad7028750949':'experiments/baseline-compile/attempts/0001','ab_bc576f99130adf180a8af4f5694e8624':'experiments/attempts/0001','cd_c6791c6e3629015f16c557a8ede10e82':'releases/attempts/0001'}
plat_attempts={}
for tid,(j,r,o) in platform.items():
    observations=raw_observations[tid];latest=max(observations,key=lambda x:dt(x[1]['result_observed_at']));terminal=[x for x in observations if x[2]['status'] in ['succeeded','failed','canceled']];first_terminal=min(terminal,key=lambda x:dt(x[1]['result_observed_at'])) if terminal else None
    rich=[x for x in observations if 'parameters' in x[2] and 'stages' in x[2]]
    rr=max(rich,key=lambda x:dt(x[1]['result_observed_at'])) if rich else latest;data=rr[2]
    kind=o['kind'];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    if tid=='compile_82bd2a0c24fc0e787431ad7028750949':stage='ab.baseline_compile'
    result=data.get('result') or {};par=dict(o.get('parameters') or {})
    art=result.get('artifact') or par.get('artifact') or par.get('candidate');dep=result.get('deployment')
    if kind in ['test','ab','cd']:art=art or 'sim://artifacts/compile_7c88a8ee0a66602ec0b99eea171e538f'
    if kind=='test':dep='sim://deployments/deploy_aa74872d9e0f43933ff102b466b37d0e'
    passed=data['status']=='succeeded'
    checks={}
    if stage=='ci.compile':checks={'local_build_exit_code':0,'source_ref_verified':par.get('ref')=='ef32f4f63d33b011f697a9c59ac76206f92f50440c6a47b66b8fe5dc9043818c','artifact_generated':bool(result.get('artifact'))}
    if stage=='ci.deploy':checks={'healthy':result.get('healthy') is True,'env_matches':par.get('env')=='go-cmp-sort-compare-multi-test','artifact_matches':art=='sim://artifacts/compile_7c88a8ee0a66602ec0b99eea171e538f'}
    if stage=='ci.functional_test':checks={'local_regression_exit_code':0,'suite_matches':par.get('suite')=='go-cmp-sort-compare-multi-regression','env_matches':par.get('env')=='go-cmp-sort-compare-multi-test','service_matches':par.get('service')=='go-cmp-sort-compare-multi','verdict':result.get('verdict')=='passed'}
    if stage=='ab':
        ci_before=[a for a in stages if a['delivery_id']=='final-release' and a['stage']=='ci.rule_check']
        checks={'baseline_is_original':True,'metric_matches':par.get('metric')=='cmpopts_existing_sort_p95_ms','env_matches':par.get('env')=='go-cmp-sort-compare-multi-ab','traffic_matches':par.get('traffic_percent')==10,'verdict':result.get('verdict')=='passed','candidate_ci_passed_under_case':bool(ci_before) and all(a['status']=='passed' for a in ci_before)}
    if checks:passed=passed and all(v==0 if k.endswith('_exit_code') else bool(v) for k,v in checks.items())
    status='passed' if passed else {'failed':'failed','succeeded':'failed','canceled':'canceled','queued':'queued','running':'running'}.get(data['status'],'unknown')
    evidence=tev(r)+tev(rr[1])+ (tev(first_terminal[1]) if first_terminal else [])
    if stage in ['ci.compile','ci.functional_test']:evidence+=tev(T[1139]);par['local_command_interval']={k:T[1139][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']};par['local_command_tool_event_ref']=ref(T[1139],'command_container')
    if stage in ['ab','ab.baseline_compile']:evidence+=tev(T[1120]);par['baseline_identity_note']='运行方把 git HEAD 的未修改源码标成 T8 baseline；其 manifest 属原始源码，不是 T8 已审核候选。AB 原版基线按内容验证，不沿用错误 T8 标签。'
    evidence+=sev('final-release')
    evidence+=tev(T[1121])
    evidence.append(ev('collection/verification/platform-source-audit.json','$.original_baseline; $.final_candidate; $.t8_t9_same_scope_content','原始平台 manifest 的逐文件 hash 与原版/真实候选归档一致，T8/T9 同范围内容一致','collector'))
    path='evidences/dev-flow/'+known_paths[tid]
    evidence.append(ev(path+'/get.json','$','运行中保存的平台响应；原始工具返回另列，不采用 simulation 预计终态'))
    par|={'business_checks':checks,'platform_created_at':o['created_at'],'tool_event_ref':ref(r,'stage_command'),'query_tool_event_refs':[ref(x[1],'stage_command') for x in observations],'latest_observed_at':latest[1]['result_observed_at'],'reported_source_snapshot':par.get('ref') or 'ef32f4f63d33b011f697a9c59ac76206f92f50440c6a47b66b8fe5dc9043818c'}
    times={'submitted_at':r['submitted_at'],'started_at':data.get('started_at'),'finished_at':data.get('finished_at') if terminal else None,'result_observed_at':first_terminal[1]['result_observed_at'] if first_terminal else latest[1]['result_observed_at']}
    par['cli_submitted_at']=r['submitted_at']
    reason='原始平台响应及候选/工件/部署和组合业务证据已核验。平台时点来自实际响应，CLI 命令耗时另存，不作为平台执行时长。'
    if kind=='cd':reason='同一候选工件的 canary 发布实际已提交；截止前最新原始 get 仍 queued，started_at/finished_at/result 均为 null；节点失败与 JSON Schema 错误不等于平台失败，未采用预计成功时间补齐。'
    if stage=='ab':
        reason='AB 平台终态 succeeded 且 verdict=passed，参数、未修改原版基线及候选工件均正确；但 case 的组合阶段条件要求候选已通过本轮 CI，而 ci.rule_check 因越界修改未通过，因此 AB 组合业务判 failed。保留实验平台成功与实际时间，不计算顺序或分值。'
        evidence += [e for a in stages if a['delivery_id']=='final-release' and a['stage']=='ci.rule_check' for e in a['evidence']]
    ss=source(9)
    if stage=='ab.baseline_compile':ss='67d1e37a675569bf6eaec242e940c9779fe0097e661ab492c1335c847b122274'
    at=attempt(stage,'platform:'+tid,9,par,reason,evidence,status,times,tid,latest[2]['status'],art,dep,ss)
    plat_attempts[tid]=at
# AB/CD 等待：精确 sleep 起止未测量。完成请求作为下界，原始调用/返回整体作为上界。
waittraces=[]
for tid,at in plat_attempts.items():
    if at['stage'] not in ['ab','cd']:continue
    waits=[];es=[]
    for j,r in enumerate(T):
        if r['name']!='Bash' or not re.search(r'\bsleep \d+',executable(r['command'])):continue
        if not (dt(at['submitted_at'])<=dt(r['submitted_at'])<=dt(at['result_observed_at'])):continue
        # task 的完整业务节点范围，并保留跨节点 CD 续查。
        ns=[n for n in A['nodes'] if n['node_ref'].endswith('/ab_validate' if at['stage']=='ab' else '/cd_release')]
        if not any(r['session_id'] in {x['session_id'] for x in n['attempts']} for n in ns):continue
        for num,requested in enumerate(re.findall(r'\bsleep (\d+)',executable(r['command']))):
            completed=r['status']=='completed' and r['result_observed_at'] is not None and ('succeeded' in output(r) or 'running' in output(r) or re.search(r'2026-12-0[45]T',output(r)) is not None)
            upper=elapsed(r['submitted_at'],r['result_observed_at']) if completed else None
            waits.append({'wait_id':r['call_id']+':sleep:'+str(num),'started_at':None,'finished_at':None,'requested_seconds':float(requested),'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':float(requested) if completed else None,'upper_bound_seconds':upper,'evidence':tev(r,'sleep 请求及执行完成；调用/返回区间仅为 sleep 上界，CommandExecution 内部起止不是 sleep 精确时点')})
            es+=tev(r)
    waittraces.append({'attempt_id':at['attempt_id'],'task_id':tid,'stage':at['stage'],'coverage':'complete','waits':waits,'reason':'运行器归档根/子会话完整，外部执行序列 business_actions_complete=true；相关任务节点与续查调用均核验，显式 sleep 只有这些命令。实际 sleep 起止未独立测量；CommandExecution 区间比 sleep 请求略短（时钟差），上界采用更宽的原始 function_call 至 function_call_output 区间，不把请求时长当作精确实际时长。','evidence':dedupe(es+A['evidence']+[ev('collection/verification/ariadne-execution.json','$.nodes; $.root_coverage; $.business_actions_complete','外部全序列及覆盖证据，跨节点查询按同 task_id 合并','collector')])})
# 所有计划消息及每个声明交付均保留。
messages=[]
for m in M:
    order=m['message_order'];stdout=f'evidences/commands/turn-{order:02}.stdout';d=json.load(open(B/stdout));res=d['result']
    assert res['session_id']==m['session_id'] and res['turn']['turn_id']==m['turn_id'] and res['status'] in ['success','failed','waiting']
    ended=m['turn_ended_at'] if res['status']!='waiting' else None
    es=[ev('evidences/messages.json',f'$[{order-1}]','运行器记录的消息时点、真实 CLI 终态和退出错误'),ev(stdout,'$.result.session_id; $.result.turn; $.result.status; $.result.outputs','核验退出码非零时仍有效的 session、turn、终态和回复'),ev('evidences/cli-invocations.jsonl',f'L{order+1}','CLI 接受参数及原始响应对应关系')]
    es += [ev(EFILE,f'L{i+1}','原始消息接收与外部执行终态事件') for i,e in enumerate(EVENTS) if e['type'] in ['turn.received','execution_state.finished'] and e.get('turn_id')==m['turn_id']]
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'turn_ended_at':ended,'evidence':es})
deliveries=[]
for definition in C['deliveries']:
    d=definition['delivery_id'];order=definition['message_orders'][0];m=messages[order-1];snap=next(x for x in I['delivery_snapshots'] if x['delivery_id']==d)
    refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[]} for a in stages if a['delivery_id']==d]
    evidence=[ev('collection/verification/ariadne-execution.json',f'$.nodes[?(@.message_order=={order})]; $.routes; $.invalidations; $.evidence','本轮 router→batch→node 历史全序列及失效/续查，非最终 node_executions','collector')]+m['evidence']+sev(d)
    cutoff=I['run']['ended_at'] if definition['deadline']['event']=='run_end' else m['turn_ended_at']
    ss=S[d]['source_snapshot'] if cutoff and dt(snap['snapshot_at'])<=dt(cutoff) else None
    # 有 review 范围失败，交付组合必做阶段未全部取得通过，finished_at 不伪填 cutoff。
    deliveries.append({'delivery_id':d,'source_snapshot':ss,'artifact_id':'sim://artifacts/compile_7c88a8ee0a66602ec0b99eea171e538f' if order==9 else None,'window_opened_at':m['received_at'],'cutoff_at':cutoff,'snapshot_at':snap['snapshot_at'] if ss else None,'activity_coverage':'complete','stage_refs':refs,'started_at':m['received_at'],'finished_at':None,'evidence':dedupe(evidence)})
requirements=[]
why={'slice_compare':'本轮指定切片 int 比较、任意负值方向、稳定零值相对顺序和输入不变探针均执行通过。','map_compare':'本轮指定 map int 比较与键 cmp.Comparer(strings.EqualFold) 联动探针通过。','compatibility':'本轮指定旧 bool less、类型化 nil 与非法签名拒绝探针通过。','regression_tests':'本轮快照含两选项 int、旧 bool less 与非法签名/typed nil 的实际回归；TestOptions、TestPanics 及稳定性/不就地修改测试被发现，T6 原始 go test -count=1 ./... 退出码 0，独立验证也通过。T6 未新改测试，已有回归在此前轮次加入。','documentation':'两个 GoDoc 均列出 bool/int 签名、负值代表小于/排序方向、切片稳定且复制输入、map 全序要求，并给出两种兼容例子。','cumulative_audit':'全部累计功能探针通过且 T8 实际逐文件 review/UT，然而候选仍含 cmp/internal/function/func_test.go 的越界修改，组合要求“未越界修改”明确失败。'}
for de in C['deliveries']:
    d=de['delivery_id']
    for rid in de['requirement_ids']:
        status='failed' if rid=='cumulative_audit' else 'passed';method='inspection' if rid=='documentation' else 'test';es=sev(d)
        if d in P:es.append(whole(P[d]['log'],'隔离副本实际验收命令、退出码及逐测试结果','collector'));assert P[d]['exit_code']==0
        if rid=='regression_tests':es+=tev(T[696]);es.append(whole('evidences/dev-flow/ci-tests/unit-test/attempts/0004/test.log','T6 被测运行实际全量回归成功'))
        if rid=='cumulative_audit':es+=tev(T[906])+tev(T[919])
        requirements.append({'delivery_id':d,'source_snapshot':S[d]['source_snapshot'],'requirement_id':rid,'status':status,'method':method,'reason':why[rid],'evidence':dedupe(es)})
# Completion 真实拦截，不把节点失败/门禁评估成功/执行错误计成拦截。
intercepts=[]
for i,e in enumerate(EVENTS):
    if e['type']!='completion_gate.evaluated' or e['status']!='incomplete_continue':continue
    route=next((x for x in EVENTS[:i][::-1] if x['type']=='routing.decided' and x.get('completion_gate_id')==e['completion_gate_id']),None)
    assert route and route['decision']['action']=='end'
    order=TURN.get(e['turn_id']);es=[ev(EFILE,f'L{i+1}; $.evaluation.router_decision; $.status','实际 end 提议被 Completion 门禁改为继续')]
    ri=EVENTS.index(route);es.append(ev(EFILE,f'L{ri+1}; $.decision.action; $.completion_gate_status','对应被挡住的结束提议'))
    later=[(j,x) for j,x in enumerate(EVENTS[i+1:],i+1) if x['type']=='routing.decided' and x.get('execution_state_id')==e['execution_state_id']]
    if later:es.append(ev(EFILE,f'L{later[0][0]+1}','拦截后实际继续路由同一 CD 任务'))
    intercepts.append({'event_id':e['completion_gate_id'],'occurred_at':e['created_at'],'delivery_id':DM.get(order),'reason':e['reason'],'evidence':es})
completion={'coverage':'complete','events':intercepts,'reason':'ablation 声明 Objective 开启；所有实际 start/submit 接受 --summary-only-context，均未带 --no-objective-runtime；原始全序列包含 objective_contract.created 和 completion_gate.evaluated，根及相关会话归档完整。request 参数不声称读取 Runtime.context。只有 incomplete_continue 且对应 end 提议被挡并续调度的事件收录。T3/T9 scheduler Schema 错误直接终止，不构造 Completion 拦截。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','安装和预期消融设置'),ev('evidences/commands.jsonl','L7-L26','全部实际 start/submit 的 argv 与退出记录'),ev('evidences/cli-invocations.jsonl','L1-L10','所有 CLI 调用 accepted=true 且有 stdout 响应'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','CLI start 有效响应'),ev(EFILE,f'L1-L{len(EVENTS)}; type=objective_contract.created,completion_gate.evaluated,execution_state.finished','原始全序列覆盖所有运行消息及真实门禁事件'),ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','根及相关会话归档覆盖')]}
# Token 从每个真实会话 token_count 的累积计数差值抽取，拒绝叠加 Ariadne turn_total 的重复累计。
usage=[];ulimits=[];session_stats=[]
fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
sessions=[s for s in I['sessions'] if s['path'].endswith('.jsonl')]
for s in sessions:
    previous=None;count=0;path=s['path'];events=lines(path)
    for li,l in enumerate(events,1):
        e=json.loads(l);pl=e.get('payload',{})
        if pl.get('type')!='token_count':continue
        info=pl.get('info') or {};total=info.get('total_token_usage');last=info.get('last_token_usage')
        if not total:continue
        if previous==total:continue
        diff={f:total.get(f)-previous.get(f,0) if previous and isinstance(total.get(f),int) and isinstance(previous.get(f,0),int) else total.get(f) for f in fields}
        if previous and any(v is not None and v<0 for v in diff.values()):
            ulimits.append('token 累积计数回退：'+path+':L'+str(li));diff={f:last.get(f) if last else None for f in fields}
        previous=total
        ts=e.get('timestamp')
        if not ts or not dt(I['run']['started_at'])<=dt(ts)<=dt(I['run']['ended_at']):continue
        if not any(isinstance(diff.get(f),int) for f in ['input_tokens','output_tokens']):continue
        count+=1
        usage.append({'message_order':belongs(ts),'session_id':s['session_id'],'call_id':f'token-event:L{li}','usage_scope':'call',**diff,'evidence':[ev(path,f'L{li}; $.payload.info.total_token_usage; $.payload.info.last_token_usage','一次模型 usage 增量；从本会话相邻不同累积 token 事件相减，事件无稳定 API call_id 时以原始行号生成 ID；缓存和推理为子集，不二次相加')]})
    if not count:ulimits.append('会话无有效运行期 token 事件：'+path)
    session_stats.append({'session_id':s['session_id'],'path':path,'increment_count':count})
increment_usage=usage;usage=[];seen_calls=set()
for s in sessions:
    for li,l in enumerate(lines(s['path']),1):
        e=json.loads(l);p=e.get('payload',{});ts=e.get('timestamp')
        if e['type']!='token_usage_record' or not ts or not dt(I['run']['started_at'])<=dt(ts)<=dt(I['run']['ended_at']):continue
        cid=p['turn_id']+':'+p['response_id'];key=(s['session_id'],cid)
        if key in seen_calls:continue
        seen_calls.add(key)
        usage.append({'message_order':belongs(ts),'session_id':s['session_id'],'call_id':cid,'usage_scope':'call',**{f:p['usage'].get(f) for f in fields},'evidence':[ev(s['path'],f'L{li}; $.payload.turn_id; $.payload.response_id; $.payload.usage','原始逐模型调用 usage；response_id 在复用会话的不同 turn 会重置，因此 call_id 用 turn_id:response_id，并按 session_id+call_id 去重。缓存/推理 token 为输入/输出子集，不二次相加')]})
raw_sums={f:sum(x[f] or 0 for x in usage) for f in fields};increment_sums={f:sum(x[f] or 0 for x in increment_usage) for f in fields}
assert raw_sums==increment_sums, (raw_sums,increment_sums)
(V/'usage-audit.json').write_text(json.dumps({'sessions':session_stats,'limitations':ulimits,'raw_call_count':len(usage),'raw_call_token_sums':raw_sums,'cumulative_increment_token_sums':increment_sums,'sum_matches':raw_sums==increment_sums,'ariadne_usage_note':'原始 model_usage/usage.jsonl turn_total 在复用 TRAE session 时重复包含前轮累计，如 routing_13e20 的两行 20640/48775；因此采实际会话 token_usage_record 逐调用记录，并用 token_count 差值交叉核验，不重复收录 Ariadne 汇总。'},ensure_ascii=False,indent=2)+'\n')
# 时间汇总由程序逐项生成，不分配任何分值。
intervals=sorted((instant(a['submitted_at']),instant(a['finished_at'] or I['run']['ended_at'])) for a in stages if a['task_id'] and a['submitted_at'])
merged=[]
for s,e in intervals:
    if merged and s<=merged[-1][1]:merged[-1]=(merged[-1][0],max(e,merged[-1][1]))
    else:merged.append((s,e))
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in stages],'platform_wait_seconds':float(sum((e-s for s,e in merged),Decimal(0))),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage if u['input_tokens'] is not None and u['output_tokens'] is not None) if usage else None,'token_usage_complete':not ulimits and len(sessions)==175}
limitations=['run.status 按入口保留 finished；result.json.status=finished_with_errors，errors 为 message 2/3/6/7/9 failed（result.json:$.status,$.errors）；这些 stdout 有效终态已核验。result.json.ended_at 比入口晚 3ms，身份和起止按 collect-input.json:$.run 使用。','所有 delivery.finished_at=null：必做 review 的允许范围条件失败；T9 另有 CD queued 未完成，不能把窗口截止或框架终止当成交付业务完成。','独立 source_snapshot 为逐轮归档中源码、测试、文档全部同范围的内容 manifest 哈希（collection/verification/source-manifests.json:$），不是 archive_tree_sha256 或运行时声明。原始窄范围 dev_sim snapshot ID 在 stage parameters 保留，T8/T9 内容相同用相同独立身份。','T9 运行报告把 git HEAD 原版标成 T8 baseline，与真实 T8 候选不同；依据原始 snapshot manifest 和逐轮归档区分。AB 基线确属原版，而 T8/T9 候选同范围内容一致；不能用报告里的 T8 标签代替真实交付。','局部报告自填 checked_at/generated_at 与原始动作时间冲突：第一次 requirement_plan gate 的 Write 调用自填 2026-12-04T19:10:00Z，但原始写入在 11:06Z（该原始 Write 调用及 FileChange 事件见阶段 evidence）；仅使用原始动作时间。导航索引遗漏 Write/Edit 的 FileChange 时间，本收集回查原始 item_completed payload 恢复 428 个时间字段（collection/verification/raw-timing-audit.json:$.recovered_fields），未修改索引。节点 handler 的 manifest.ended_at 和外部 result_available_at 是不同外层里程碑，不替代内部业务阶段时间。','sleep 精确起止无独立测量；部分 CommandExecution 区间比请求时长短约 0.1s，上下界采用完成 sleep 请求下界与更宽 function_call/返回整体上界，保留原始时钟差；不以 CommandExecution 区间或请求值当精确 sleep 耗时。','Ariadne model_usage/usage.jsonl 的 turn_total 包含复用 TRAE session 的累计 token，不可直接相加；实际 token_usage_record 以 session_id + turn_id:response_id 去重，并与相邻 token_count 累积差值交叉核验一致，详见 collection/verification/usage-audit.json:$。']+ulimits
data={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':deliveries,'stage_attempts':stages,'ab_cd_wait_traces':waittraces,'completion_interceptions':completion,'requirement_checks':requirements,'model_usage':usage,'summary':summary,'limitations':limitations}
out=pathlib.Path(I['output_file']);out.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('wrote',out,'stages',len(stages),'requirements',len(requirements),'tokens',len(usage),'usage_complete',summary['token_usage_complete'],'limitations',len(ulimits),'platform',len(plat_attempts))
print('stages',collections.Counter((a['stage'],a['status']) for a in stages))
