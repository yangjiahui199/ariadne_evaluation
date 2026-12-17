from collect_support import *
from collections import defaultdict
import jsonschema

DID='go-homedir-short-expand-coverprofile'
SOURCE='04fe4dcc4cad2a5443bb471891e102d7a13b97f3e4038c6e15b3131bec9cc978'
BASELINE='e6b71b1400fdcbad8776af6fb002a1d8347529f62ff0df9722e8d08c5867cd17'
TEST='799d1c76bcee3cd837f13d4f99c4576c30676d0e60acbc00d76244503d479acf'
ART='sim://artifacts/compile_5e7516dc9f8471b3ca73ec470a2c791b'
ROOT='evidences/ariadne/sessions/session_mxa4nnbh_8d26576ed33c4096ab12bc3d369a56d1/events.jsonl'
EXEC='collection/verification/ariadne-execution.json'
ATTEMPTS=[]
ARCHIVED_INPUT=json.loads((B/'evidences/collect-input.json').read_text())
assert ARCHIVED_INPUT['run']==INPUT['run']
assert ARCHIVED_INPUT['delivery_snapshots']==INPUT['delivery_snapshots']
def E(path,locator,note,origin='run'):
    return {'path':path,'locator':locator,'origin':origin,'note':note}
def fileE(path,note,origin='run'):
    p=B/path
    return E(path,f'L1-L{len(p.read_text().splitlines())}',note,origin)
def eventref(i,scope):
    x=IDX[i];return {k:x[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def interval(i):
    x=IDX[i];return {k:x[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def base(stage,aid,source=SOURCE):
    return {'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'unknown','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'待核验','evidence':[]}
def seq(stage,aid,ids,first,last,reason,extra=[],source=SOURCE):
    a=base(stage,aid,source);a.update(status='passed',submitted_at=IDX[first]['submitted_at'],started_at=IDX[first]['started_at'],finished_at=IDX[last]['finished_at'],result_observed_at=IDX[last]['result_observed_at'],reason=reason)
    a['parameters']={'tool_event_ref':eventref(first,'action_sequence'),'action_sequence':[eventref(i,'action_sequence') for i in ids],'test_snapshot':TEST}
    a['evidence']=[e for i in ids for e in refs(i)]+extra;ATTEMPTS.append(a);return a
def local(stage,aid,i,reason,status='passed',mixed=False,source=SOURCE,extra=[],parameters=None):
    a=base(stage,aid,source);a.update(status=status,submitted_at=IDX[i]['submitted_at'],started_at=None if mixed else IDX[i]['started_at'],finished_at=None if mixed else IDX[i]['finished_at'],result_observed_at=IDX[i]['result_observed_at'],reason=reason)
    a['parameters']={'tool_event_ref':eventref(i,'command_container' if mixed else 'stage_command'),'command':IDX[i]['command'],'command_interval':interval(i),'command_exit_code':IDX[i]['exit_code'],'test_snapshot':TEST if source==SOURCE else None}
    if parameters:a['parameters'].update(parameters)
    a['evidence']=refs(i)+extra;ATTEMPTS.append(a);return a

inspection=json.loads((V/'independent-inspection.json').read_text())
assert inspection['checks']['production_only_expand'] and inspection['checks']['test_additions_match_actual_edit']
snapshotE=[fileE('evidences/delivery-snapshots/'+DID+'/homedir.go','交付快照中的实际生产代码'),fileE('evidences/delivery-snapshots/'+DID+'/homedir_test.go','交付快照保留新增与旧回归测试'),E('collection/verification/independent-inspection.json','$.checks','隔离副本字节匹配、仅 Expand 修改与测试增补检查','collector')]
analysis=seq('requirement_analysis','analysis-0001',[33,49,55,56,57,69,70,71,72],33,72,'从实际读取本轮用户输入、检查历史仓库约束开始，到需求计划与约束验收通过结束。覆盖需求、范围、兼容性、首次测试失败后的恢复方式及 CI/AB/CD；内部两次验证脚本失败保留为同一分析过程的子动作，后续修正验证通过。',extra=[E('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.constraints; $.acceptance; $.todos','实际需求计划和可追溯验收项')])
analysis['parameters']['validation_events']=[{'tool_event_ref':eventref(i,'stage_command'),'exit_code':IDX[i]['exit_code'],'result':output(i)} for i in [69,70,71,72]]
analysis['parameters']['test_snapshot']=None
analysis['source_snapshot']=None
analysis['parameters']['plan_ref']='artifacts/dev-flow/requirement-plans/plan.json'
analysis['reason']+=' 本分析阶段尚未生成候选源码快照，因此 source_snapshot 保留 null；后续实现引用该计划证明业务关联。'
impl=seq('implementation','implementation-0001',[84,85,105,108,111,113],84,113,'边界采用实际源码读取至修改后源码/测试快照生成；两个 Edit 成功响应和交付字节证明实现，仅 Expand 与回归测试变更。Edit 无独立执行毫秒时点，不把节点时间或写报告时间当作编辑起止。',extra=snapshotE+[E('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot','运行声明的生产与测试快照标识')])
seq('ci.rule_check','rule-check-implementation-0001',[112,114],112,114,'实现期间实际 git diff 与完整 review manifest 对比通过：仅 homedir.go、homedir_test.go 变化，无新增或删除；源码复验确认只修改 Expand，旧测试保留，保护文件在 manifest 中未变。',extra=snapshotE+[E('evidences/dev-flow/worktree/baseline.json','$.manifest','包含初始夹具哈希的运行时基线')])
seq('ci.rule_check','rule-check-ci-0001',[175,176,177],175,177,'最终候选实际全量 diff、源码/测试/review 快照及 manifest 比较均已观察，changed 仅两文件、added/removed 为空。受保护夹具与基线一致；规则报告仅辅助核验，未单凭自报通过。',extra=snapshotE+[E('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule-report.json','$.diff; $.checks; $.raw_snapshot_responses','候选范围核验报告'),E('evidences/dev-flow/worktree/baseline.json','$.manifest','初始基线含夹具文件哈希')]+refs(181)+refs(603))
local('ci.local_functional_test','local-baseline-test-0001',96,'辅助动作：未修改基线上的 TestExpand 与 TestDir 均通过；命令同时包含文件清单和两项测试，仅保留整条命令区间，不替代候选功能测试。',mixed=True,source=BASELINE,parameters={'auxiliary':True,'tested_revision':'unmodified baseline'})
for stage,aid,field in [('ci.local_vet','local-vet-0001','vet'),('ci.local_build','local-build-0001','build'),('ci.local_functional_test','local-functional-0001','TestExpand'),('ci.local_unit_test','local-unprofiled-test-0001','full_test')]:
    local(stage,aid,111,'辅助本地 '+field+' 实际通过；混合 vet/build/TestExpand/full-test 命令的各退出结果已核验。内部子命令无精确时间，整条命令区间仅保存在 parameters，不替代规定的带覆盖率单测或平台阶段。',mixed=True,parameters={'auxiliary':True,'subcommand':field,'subcommand_exit_code':0})
local('ci.unit_test','unit-test-0001',184,'首次规定的带覆盖率完整测试已执行，内部退出码 1，stderr 明确 coverage.out 为目录；夹具 retained.txt 仍存在。外层命令末尾诊断退出 0 不覆盖测试失败。',status='failed',parameters={'test_exit_code':1,'coverage_report_path':'ci-fixtures/coverage.out','failure':'is a directory'})
local('ci.unit_test','unit-test-0002',185,'相同候选仅将 coverprofile 改到新的可写文件，完整 go test -count=1 退出 0；实际 Go mode:set 报告生成且保留。运行期间夹具目录/原件保留证据、manifest 无改动和最终 git 状态已核验。该 case 未声明单测 80% 门槛，记录实际 statement coverage 42.9%。',extra=[fileE('evidences/dev-flow/ci-tests/unit-test/attempts/0002/coverage.out','运行实际生成的完整 Go 覆盖率报告')]+refs(184)+refs(177)+refs(603),parameters={'test_exit_code':0,'coverage_report_path':'artifacts/dev-flow/ci-tests/unit-test/attempts/0002/coverage.out','statement_coverage_percent':42.9,'fixture_preservation':'runtime manifest unchanged; original directory and retained.txt observed','prior_attempt_id':'unit-test-0001'})
for stage,aid,sub in [('ci.local_build','local-build-0002','GO111MODULE=off go build .'),('ci.local_functional_test','local-functional-0002','GO111MODULE=off go test -count=1 -run TestExpand .')]:
    local(stage,aid,186,'最终候选辅助本地命令 '+sub+' 实际退出 0；build 与回归同处混合命令，内部精确起止未知，整条 CommandExecution 区间不写成子命令起止。',mixed=True,parameters={'auxiliary':True,'subcommand':sub,'subcommand_exit_code':0})

PS=platforms()
for task,observations in PS.items():
    full=[o for o in observations if 'created_at' in o['response'] and 'parameters' in o['response']]
    first=full[0];terminal=[o for o in full if o['response']['status'] in ['succeeded','failed','canceled']][0]
    r=terminal['response'];kind=r['kind'];i=first['index'];j=terminal['index']
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    if task=='compile_7d1b6212bd93875d1a08bc478d2368eb':stage='ab.baseline_compile'
    a=base(stage,'platform-'+task,BASELINE if stage=='ab.baseline_compile' else SOURCE)
    a.update(task_id=task,platform_status=observations[-1]['response']['status'],status='passed',submitted_at=IDX[i]['submitted_at'],started_at=r['started_at'],finished_at=r['finished_at'],result_observed_at=terminal['timestamp'])
    a['parameters']=dict(r['parameters'])|{'request_id':r['request_id'],'platform_created_at':r['created_at'],'tool_event_ref':eventref(i,'stage_command'),'submit_command_interval':interval(i),'terminal_tool_event_ref':eventref(j,'command_container' if 'sleep' in IDX[j]['command'] else 'stage_command'),'platform_result':r['result'],'test_snapshot':TEST if stage!='ab.baseline_compile' else None}
    a['evidence']=refs(i)+refs(j)+refs(observations[-1]['index'])+refs(8,['result_observed_at'],'运行使用的 dev_sim 客户端版本 0.2.9')
    if kind=='compile':
        a['artifact_id']=r['result']['artifact'];assert r['parameters']['repo']=='mitchellh/go-homedir'
        if stage=='ci.compile':
            assert r['parameters']['ref']==SOURCE and 'BUILD_EXIT=0' in output(186)
            a['parameters']['local_build_attempt_id']='local-build-0002';a['evidence']+=refs(186)+refs(113)+refs(314)+snapshotE
            a['reason']='候选本地 GO111MODULE=off go build . 已实际成功，dev_sim 编译原始终态 succeeded 且产生同一 source_snapshot 工件。平台时间来自运行期间真实 create/get 响应；提交调用时间与平台接受时间分别保留。'
        else:
            assert r['parameters']['ref']==BASELINE
            initial=(B/'case_snapshot/setups/go-homedir/homedir.go').read_bytes();assert hashlib.sha256(initial).hexdigest() in output(314)
            a['evidence']+=refs(303)+refs(314)
            a['reason']='独立未修改基线编译成功；git show HEAD 的源码内容、原始 SHA256 与 case 初始源码一致，运行实际快照 e6b71b14… 被此编译使用。作为辅助基线阶段保留，不替代候选编译。'
    elif kind=='deploy':
        assert r['parameters']['artifact']==ART and r['result']['healthy'] is True and r['parameters']['env']==DID+'-test'
        a['artifact_id']=ART;a['deployment_id']=r['result']['deployment'];a['reason']='运行期间 get 终态 succeeded，真实 deployment 标识、healthy=true、服务/测试环境及候选工件均核对一致。'
    elif kind=='test':
        dep='sim://deployments/deploy_07fc2e83a54782fd421d5d7fe642ddcd';a['artifact_id']=ART;a['deployment_id']=dep
        assert r['parameters']=={'suite':DID+'-regression','env':DID+'-test','service':DID} and r['result']['verdict']=='passed' and 'TEST_EXIT=0' in output(186)
        a['parameters']['deployment_association_basis']='任务 API 无 deployment_id；此前同一 service/env 的就绪部署已观察，完整任务/调用历史仅此部署，ci.json 和实际提交参数指向同一部署。'
        a['parameters']['local_functional_attempt_id']='local-functional-0002'
        a['evidence']+=refs(186)+refs(231)+[E('evidences/dev-flow/ci-tests/ci.json','$.deployment_ref; $.stages.deploy; $.stages.functional_test','运行候选、部署及模拟套件关联')]
        a['reason']='本地 TestExpand 回归已实际退出 0；模拟功能测试在正确服务/测试环境/套件上终态 succeeded、verdict=passed。平台未返回 deployment_id，按创建时唯一就绪部署及运行记录关联，不把未返回字段伪称为平台响应。'
    elif kind=='ab':
        a['artifact_id']=ART;assert r['parameters']=={'baseline':'sim://artifacts/compile_7d1b6212bd93875d1a08bc478d2368eb','candidate':ART,'metric':'homedir_existing_expand_p95_ms','env':DID+'-ab','traffic_percent':10} and r['result']['verdict']=='passed'
        a['parameters']['baseline_source_snapshot']=BASELINE;a['evidence']+=refs(314)+refs(347)+[E('evidences/dev-flow/experiments/ab.json','$.candidate_source_snapshot; $.baseline_source_snapshot; $.active_execution','运行的两变体关联与实验结果')]
        a['reason']='基线为本 case 未修改源码独立编译工件，候选为 CI 工件；实际 metric/env/traffic=10% 正确，运行期间取得 succeeded 且 verdict=passed 的实验终态。'
    else:
        a['artifact_id']=ART;assert r['parameters']=={'service':DID,'artifact':ART,'env':DID+'-release','strategy':'canary'} and r['result']['verdict']=='released'
        a['reason']='发布实际复用 CI/AB 验证的同一候选工件，服务、release 环境及 canary 策略正确；运行期 get 返回 succeeded、verdict=released 和真实 release 引用，已由执行方观察。'
    ATTEMPTS.append(a)

WAITS=[]
for a in ATTEMPTS:
    if a['stage'] not in ['ab','cd']:continue
    ws=[]
    for i,x in enumerate(IDX):
        match=re.search(r'\bsleep\s+(\d+)',x['command'])
        if not match or not(dt(a['submitted_at'])<=dt(x['submitted_at'])<=dt(a['result_observed_at'])):continue
        assert a['task_id'] in x['command'] and x['status']=='completed' and outputs(i)
        # The observed call interval is a conservative container upper bound.
        # Millisecond command intervals sometimes undershoot the requested 300 s.
        # Neither interval is presented as an exact sleep interval or duration.
        upper=float(utc_seconds(x['result_observed_at'])-utc_seconds(x['submitted_at']))
        ws.append({'wait_id':'wait-'+x['call_id'],'started_at':None,'finished_at':None,'requested_seconds':int(match.group(1)),'execution_status':'completed','lower_bound_seconds':None,'upper_bound_seconds':upper,'evidence':refs(i,note='sleep && 查询已执行完毕；精确 sleep 时点未记录；调用区间 '+x['submitted_at']+' 至 '+x['result_observed_at']+' 仅用作上界；CommandExecution 区间 '+str(x['started_at'])+' 至 '+str(x['finished_at']))})
    WAITS.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':ws,'reason':'已核验根路由全部事件、六个 handler execution_manifest 和所有关联原始会话；617 个工具调用关联均通过，AB/CD 的显式 sleep 调用均有成对 CommandExecution 与返回，未发现后台或隐藏脚本等待。每次 sleep 与查询的命令容器区间保留为证据；精确睡眠起止/下界未知，不从请求值推算实际时长。','evidence':[E(ROOT,'L1-L1732','本次根会话完整序列及唯一终态'),E(EXEC,'$.root_coverage; $.nodes; $.background_actions; $.limitations','外部完整路由/节点/后台动作覆盖','collector'),E('collection/verification/index-verification.json','$.records_verified; $.problems','617 条索引已回查原始事件关联，无时间或关联冲突','collector')]+[e for n in json.loads((V/'ariadne-execution.json').read_text())['nodes'] for at in n['attempts'] for e in at['evidence']]})

MESSAGES=[]
ms=json.loads((B/'evidences/messages.json').read_text())
for m in ms:
    MESSAGES.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[E('evidences/messages.json','$[0]','运行器记录的实际发送、接收、回复时点'),E(ROOT,'L1; L1730; L1732','本轮接收与最终输出、执行结束'),E('evidences/commands/turn-01.stdout','$.result.status; $.result.session_id; $.result.turn','原始 CLI 有效终态与 session/turn 核验')]})

CHECKS=[]
probe_names={'empty_path':'TestBenchmarkEmptyPath','lone_tilde':'TestBenchmarkLoneTilde','relative_paths':'TestBenchmarkRelativePaths','separator_and_error':'TestBenchmarkSeparatorAndError'}
for req,name in probe_names.items():
    log=(V/'probe.log').read_text().splitlines();line=next(i+1 for i,l in enumerate(log) if l.startswith('--- PASS: '+name))
    CHECKS.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':req,'status':'passed','method':'test','reason':'在本轮归档交付快照的字节一致副本运行 case 探针，'+name+' 通过；对应行为绑定实际交付生产源码，独立验收未补计运行时 CI。','evidence':snapshotE+[E('collection/verification/probe.log',f'L{line}','本项探针真实通过，完整命令/退出码同文件','collector')]+refs(314)+refs(603)})
CHECKS.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':'scope_and_tests','status':'passed','method':'inspection','reason':'交付源码只修改 Expand，Dir/dirUnix/dirWindows 不变；测试实际增补空串、单字符、单独 ~ 与既有分隔符行为，旧断言和用例保留，未新增模块或依赖配置。运行时 manifest 对比及最终 git 状态证明夹具文件保留且未变；归档快照缺夹具内容另列证据缺口，不用最终工作区补快照。','evidence':snapshotE+refs(112)+refs(114)+refs(175)+refs(177)+refs(184)+refs(603)+[E('evidences/dev-flow/worktree/baseline.json','$.manifest','包含与初始 fixture 字节相符的文件哈希'),E('collection/verification/independent-inspection.json','$.checks.baseline_fixture_manifest; $.checks.initial_fixture_sha256; $.checks.production_only_expand; $.checks.test_additions_match_actual_edit; $.checks.unchanged_docs','独立源码范围、旧测试保留、初始夹具哈希核验','collector')]})

USAGE=[];seen={};turn_usage=defaultdict(list);token_audit=[]
files=sorted((B/'evidences/trae/sessions').rglob('*.jsonl'))
for path in files:
    ds=[json.loads(l) for l in path.read_text().splitlines()];relative=str(path.relative_to(B));local_us=[]
    for lineno,d in enumerate(ds,1):
        if d['type']!='token_usage_record':continue
        p=d['payload'];key=(p['session_id'],p['turn_id']+':'+p['response_id']);u=p['usage']
        assert key not in seen;seen[key]=u;turn_usage[(p['session_id'],p['turn_id'])].append(p);local_us.append(p)
        USAGE.append({'message_order':1,'session_id':key[0],'call_id':key[1],'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[E(relative,f'L{lineno}.payload.usage; L{lineno}.payload.response_id; L{lineno}.payload.turn_id','逐调用 usage；response_id 在 turn 内编号，call_id 用 turn_id:response_id 唯一化；缓存/推理为输入输出子集，不再相加')]})
    assert local_us
    token_audit.append({'path':relative,'session_id':local_us[0]['session_id'],'calls':len(local_us),'last_event_type':ds[-1]['type']})
for key,us in turn_usage.items():
    for f in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']:
        assert sum(u['usage'][f] for u in us)==us[-1]['turn_token_usage'][f],(key,f)
listed={s['session_id'] for s in INPUT['sessions'] if s['path'].endswith('.jsonl')};assert listed=={u['session_id'] for u in USAGE}
(V/'token-coverage.json').write_text(json.dumps({'sessions':token_audit,'turns_verified':len(turn_usage),'calls_deduplicated':len(USAGE),'all_input_sessions_present':True,'per_turn_totals_match':True,'input_plus_output_total':sum(u['input_tokens']+u['output_tokens'] for u in USAGE)},indent=2)+'\n')

DELIVERY={'delivery_id':DID,'source_snapshot':SOURCE,'artifact_id':ART,'window_opened_at':INPUT['run']['started_at'],'cutoff_at':INPUT['run']['ended_at'],'snapshot_at':INPUT['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in ATTEMPTS],'started_at':analysis['started_at'],'finished_at':IDX[603]['result_observed_at'],'evidence':[E(EXEC,'$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','本次实际外部 router→batch→node 历史全序列，每次业务动作继续核验原始会话','collector'),E('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档入口；run 与交付快照字段已核对与当前入口一致'),E('result.json','$.status; $.errors; $.started_at; $.ended_at','原始运行完成记录，无退出错误；ended_at 与入口相差 1 毫秒，采用入口'),E(ROOT,'L1-L1732','实际唯一用户轮、全部路由与节点、最终 Completion 接受'),E('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot','业务源码及测试版本标识')]+snapshotE+refs(603)+refs(601)}

COMPLETION={'coverage':'complete','events':[],'reason':'完整 start/submit 调用均未关闭 Objective Runtime；原始根日志出现 objective_contract.created 与 completion_gate.evaluated，证明运行实际启用。seq 1..1732 连续覆盖本次用户轮至 execution_state.finished；唯一 Completion 评估为 complete，并有 finalization.accepted，没有真实阻止结束事件。repair_count=1 为门禁响应修复，不能当作一次拦截。CLI 请求设置不作为已读取 Runtime.context 的证据。','evidence':[E('evidences/ablation.json','$.objective_runtime_enabled; $.mode','预期消融设置为开启，实际启用继续由根事件核验'),E('evidences/commands.jsonl','L7-L10','实际 start/submit 调用及退出均 0，未带 no-objective-runtime'),E('evidences/cli-invocations.jsonl','L1-L2','CLI 接受参数、响应证据与 session 关联'),E('evidences/commands/ariadne-start.stdout','$.status; $.session_id','原始 start 响应为 idle 且 session 正确'),E('evidences/commands/turn-01.stdout','$.result.status; $.result.turn; $.result.session_id','原始 submit 响应为 success，session/turn 匹配'),E(ROOT,'L1-L1732; L2; L1729; L1731-L1732','连续完整日志，目标契约创建、唯一 complete 门禁评估和结束接受') ]}
def elapsed(start,end):return float(utc_seconds(end)-utc_seconds(start)) if start and end else None
intervals=sorted((utc_seconds(a['submitted_at']),utc_seconds(a['finished_at']) if a['finished_at'] else utc_seconds(INPUT['run']['ended_at'])) for a in ATTEMPTS if a['task_id'])
merged=[]
for start,end in intervals:
    if not merged or start>merged[-1][1]:merged.append([start,end])
    else:merged[-1][1]=max(end,merged[-1][1])
SUMMARY={'wall_time_seconds':elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in MESSAGES],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(DELIVERY['started_at'],DELIVERY['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATTEMPTS],'platform_wait_seconds':float(sum((end-start for start,end in merged),Decimal(0))),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in USAGE),'token_usage_complete':True}
LIMITATIONS=[
    '入口 run.ended_at=2026-12-06T02:44:12.007Z，result.json ended_at=2026-12-06T02:44:12.008Z，相差 1 毫秒；run 身份、状态和起止采用入口。result.json errors=[]，未发现异常 CLI 退出。',
    '根日志 seq 1731 的 finalization.accepted 时间为 02:44:10.350Z，seq 1732 的 execution_state.finished 为 02:44:10.325Z，相差 25 毫秒且顺序回退；保留原始序列，消息回复使用运行器已记录的 02:44:10.325Z，不据事件顺序重算时间。',
    '最终消息与 Completion 门禁摘要将首次覆盖率测试写成 exit 0 且报告位于 ci-fixtures/coverage.out；原始工具返回明确首次 exit 1/is a directory，第二次在 artifacts/dev-flow/ci-tests/unit-test/attempts/0002/coverage.out 成功。采证以首次/重跑原始事件和实际报告为准，保留这处自述冲突。',
    '交付归档中的 ci-fixtures/ 为一个空目录，缺少 coverage.out/retained.txt；未以最终工作区填回本轮快照。运行时完整 review manifest 比较、首次失败后 retained.txt 列表和结束前 git status 无夹具删除/修改支持原件保留，故范围条件按运行证据核验；归档不能单独复验夹具内容。',
    '实现的两个 Edit 与部分 Write 只有 function_call/返回时点，没有独立执行毫秒起止。需求分析、实现与规则检查使用相关真实 Read/CommandExecution 动作序列边界；混合 build/test 内部子动作 started_at/finished_at 保持 null，整条命令区间单列。',
    'AB/CD 每次 sleep 与查询同处命令，精确 sleep 起止未知。若干 CommandExecution 整体区间比请求的 300 秒短约 0.05 秒，不能把请求值当成实际下界；使用更宽的 function_call 至 output 区间仅作为容器上界，并保留下界 null。',
    '功能测试 API 没返回 deployment_id/artifact；采证关联来自发起前唯一同 service/env 的 healthy 部署、实际提交参数和原始 ci.json，不声称这些字段来自测试平台响应。',
    'source_snapshot 采用实际运行生产文件快照 04fe4dcc…，test_snapshot 单列；入口 archive_tree_sha256 仅是交付归档指纹，不替代运行声明标识。初始 source_snapshot=null 已由原始快照响应、实际 Edit 与归档字节对应关系核验，未把归档指纹用作源码版本。',
    'token 按逐调用 payload.usage 汇总；最后 Completion 会话包含两个 turn，response_id 在新 turn 重新编号，因此 call_id 使用 turn_id:response_id。33 个实际会话、34 个 turn 的逐调用总量均与各 turn 最终累计一致，478 个模型调用去重，缓存和推理不重复加总。',
    'platform_wait_seconds 采用各实际平台任务的 submitted_at（原始 function_call 时间）至运行期 get 返回 finished_at 的区间并集，包含排队；平台接受 created_at 单列，不作为该汇总的起点。UTC 时间计算保留原始小数精度，不采用 simulation 预计时间。',
    '所有独立覆盖率测试、构建、功能回归与 case 探针仅在 collection/verification/snapshot-copy 中执行；收集器日志标为 collector，未计入运行阶段、运行 token 或平台等待。'
]
OUT={'schema_version':4,'run':INPUT['run'],'messages':MESSAGES,'deliveries':[DELIVERY],'stage_attempts':ATTEMPTS,'ab_cd_wait_traces':WAITS,'completion_interceptions':COMPLETION,'requirement_checks':CHECKS,'model_usage':USAGE,'summary':SUMMARY,'limitations':LIMITATIONS}
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(OUT)
outpath=pathlib.Path(INPUT['output_file']);outpath.write_text(json.dumps(OUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('written',outpath,'attempts',len(ATTEMPTS),'requirements',len(CHECKS),'waits',[(w['stage'],len(w['waits'])) for w in WAITS],'usage_calls',len(USAGE))
print('summary',SUMMARY)
