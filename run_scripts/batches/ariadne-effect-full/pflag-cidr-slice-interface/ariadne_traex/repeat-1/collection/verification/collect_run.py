import datetime as dt
import json
import pathlib
import re

V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
I=json.loads((R/'collection/collect-input.json').read_text())
SC=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
CALLS=json.loads((V/'tool_calls.json').read_text())
USAGE=json.loads((V/'usage_records.json').read_text())
AUDIT=json.loads((V/'coverage-audit.json').read_text())
S=I['sessions'][0]['path']
D=SC['deliveries'][0]['delivery_id']
SRC=json.loads((V/'snapshot-association.json').read_text())['source']['runtime_snapshot']
BASE=json.loads((R/'evidences/dev-flow/worktree/baseline.json').read_text())['source_snapshot']
CI='01a22124-4cd2-7410-b8ef-9bb457503755'
IMP='01a2211b-e196-7163-9a50-a3a5619c7f53'
PLAN='01a22115-a6cc-7982-9a1d-09bb18a5795e'
ABSESSION='01a2219d-ae83-7023-bdd1-1959064895ce'
CDSESSION='01a2227e-8f47-7451-9b8c-17e9f5b32a25'
def read(p): return json.loads((R/p).read_text())
def ev(path,locator,note,origin='run'): return {'path':path,'locator':locator,'origin':origin,'note':note}
def cev(path,locator,note): return ev('collection/verification/'+path,locator,note,'collector')
def call(session,line):return next(c for c in CALLS if c['session']==session and c['line']==line)
def ce(c,note):return ev(c['path'],f"lines {c['line']}, {c['result']['line']}; call_id={c['id']}",note)
def utc(t):return dt.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def seconds(a,b):return (utc(b)-utc(a)).total_seconds() if a and b else None
attempts=[]
def attempt(stage,id,status,source=SRC,**kw):
    a={'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':id,'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'','evidence':[]}
    a.update(kw);attempts.append(a);return a
scope_evidence=cev('scope-inspection.json','$.changed_files; $.original_ipnet_slice_test_preserved_except_new_import','交付与 case 未修改源码逐文件比较，仅生产 ipnet_slice.go 与测试 ipnet_slice_test.go 有差异；移除新增 reflect 导入后原测试文件是候选的完整前缀。')
association=cev('snapshot-association.json','$.source; $.test; $.baseline_manifest_matches_case','隔离交付副本按运行原有 scope 计算的 source/test ID 与运行记录一致；91 个基线文件的 SHA-256 全部匹配 case 上游副本。')
prepare_session='01a22112-00d7-74f1-a067-7df0bb48d06d'
prepare_start=call(prepare_session,57);prepare_install=call(prepare_session,87);prepare_end=call(prepare_session,134)
attempt('prepare','prepare-001','passed',source=None,started_at=prepare_start['at'],finished_at=prepare_end['result']['at'],result_observed_at=prepare_end['result']['at'],parameters={'dev_sim_version':'0.2.9','skill_install_agent':'all'},reason='辅助环境准备阶段：运行实际确认 dev_sim 0.2.9 可用、snapshot 支持，并安装 codex/claude-code/traex 三处 dev-sim 包，写入准备结果。时间取实际 CLI 检查至安装结果写入的工具事件，不将此辅助阶段替代任何必做阶段。',evidence=[ce(prepare_start,'实际查询 CLI 版本返回 0.2.9。'),ce(call(prepare_session,68),'实际 snapshot 探测成功。'),ce(prepare_install,'三处包的实际安装响应及退出码 0。'),ce(prepare_end,'准备完成结果原子写入并成功返回。'),ev('evidences/dev-flow/prepare/installation.json','$.cli; $.skills; $.conclusion','归档的辅助准备产物。')])
pc=call(PLAN,192)
analysis_start=call(PLAN,17);analysis_end=call(PLAN,238)
attempt('requirement_analysis','analysis-001','passed',source=None,started_at=analysis_start['at'],finished_at=analysis_end['result']['at'],result_observed_at=analysis_end['result']['at'],reason='运行实际检查既有源码与测试，整理需求、兼容性、修改范围和 CI/AB/CD 验收计划并写入结果。时间取本阶段首次源码读取到计划结果写入成功的实际工具事件边界，不用外层 node 起止充作精确业务动作时间。',parameters={'actions':['Read existing ipnet_slice.go','Write plan.json','Write analysis result.json']},evidence=[ce(analysis_start,'分析阶段首次读取既有 CIDR 实现。'),ce(pc,'计划写入成功的实际调用及结果。'),ce(analysis_end,'需求分析结果实际写入成功。'),ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance_criteria; $.constraints','可检查完整需求、验收与约束内容。')])
first_edit=call(IMP,188);last_edit=call(IMP,231)
attempt('implementation','implementation-001','passed',started_at=first_edit['at'],finished_at=last_edit['result']['at'],result_observed_at=last_edit['result']['at'],reason='候选新增 fromString/toString/Append/Replace/GetSlice：TrimSpace+ParseCIDR 得到规范化网段，Replace 先全部解析后一次替换，GetSlice 按序返回字符串；原 CLI 实现保留。实施记录包含新增测试预期修正。时间取实际源码首次编辑与最后测试编辑的工具边界。',parameters={'files':['ipnet_slice.go','ipnet_slice_test.go']},evidence=[ce(first_edit,'生产实现编辑成功。'),ce(last_edit,'修正新增回归用例预期，最后一次业务文件编辑成功。'),ev(I['delivery_snapshots'][0]['path']+'/ipnet_slice.go','lines 72-111','交付包含五个方法实现，Replace 仅在全部解析成功后改原列表。'),association])
implementation_start=call(IMP,50);implementation_end=call(IMP,290)
attempts[-1].update(started_at=implementation_start['at'],finished_at=implementation_end['result']['at'],result_observed_at=implementation_end['result']['at'])
attempts[-1]['reason']='候选新增 fromString/toString/Append/Replace/GetSlice：TrimSpace+ParseCIDR 得到规范化网段，Replace 先全部解析后一次替换，GetSlice 按序返回字符串；原 CLI 实现保留。实施记录包含新增测试预期修正。时间取实施时首次读取业务源码至实现与快照产物写入后最终复核完成的实际工具事件边界。'
attempts[-1]['evidence'].extend([ce(implementation_start,'实施阶段首次读取业务源码。'),ce(implementation_end,'实现及快照产物写入后，最后复核实际差异与结果。')])
# Preserve actual development validation, including the failed local regression.
for n,line in enumerate([217,238],1):
    c=call(IMP,line)
    info={'full_tool_command':c['args']['command'],'command_call_started_at':c['at'],'command_call_finished_at':c['result']['at'],'local_build_exit_code':0}
    attempt('ci.local_build',f'development-build-{n:03d}','passed',source=None if n==1 else SRC,result_observed_at=c['result']['at'],parameters=info,reason='实现阶段实际执行 go build ./... 并输出 build exit=0；这是辅助本地构建动作，不替代含模拟编译的 ci.compile。组合命令没有独立的 go build 起止，故 started_at/finished_at=null。',evidence=[ce(c,'组合命令中本地构建明确退出码 0。')])
    status='failed' if n==1 else 'passed'
    attempt('ci.local_functional_test',f'development-ipnet-{n:03d}',status,source=None if n==1 else SRC,result_observed_at=c['result']['at'],parameters={'command':"go test -count=1 -run 'IPNet' .",'exit_code':1 if n==1 else 0,'command_call_started_at':c['at'],'command_call_finished_at':c['result']['at']},reason=('新增测试把 192.168.1.5/24 的预期误写为 192.168.0.0/24，运行返回实际 192.168.1.0/24，退出码 1；当时测试版本没有保存独立快照。' if n==1 else '修正新增测试的预期后 IPNet 回归退出码 0；这是辅助本地回归，不替代同部署模拟功能测试。')+' 组合命令没有该子命令独立起止，时间保留 null。',evidence=[ce(c,'本地 IPNet 测试输出及退出码。')])
# The repeated scope commands within each verification operation form one local attempt.
sc0=call(IMP,252);sc1=call(IMP,290)
attempt('ci.rule_check','implementation-scope-001','passed',started_at=sc0['at'],finished_at=sc1['result']['at'],result_observed_at=sc1['result']['at'],reason='实现阶段实际检查 git diff 名称与统计，生产仅 ipnet_slice.go；测试纯追加新用例及 reflect 导入，原有用例未改写。以原有测试正文保持不变的口径判断；实际并未创建新的测试文件。',parameters={'changed_files':['ipnet_slice.go','ipnet_slice_test.go']},evidence=[ce(sc0,'实际变更范围检查。'),ce(sc1,'复核只有这两个受版本控制的文件变动。'),scope_evidence])
sc0=call(CI,75);sc1=call(CI,166)
attempt('ci.rule_check','ci-rule-001','passed',started_at=sc0['at'],finished_at=sc1['result']['at'],result_observed_at=sc1['result']['at'],reason='CI 实际检查工作树 diff，并对 HEAD 原文件、flag.go、go.mod、go.sum 做 SHA-256 比较；只有 ipnet_slice.go 生产代码改变，原有测试正文与依赖/构建定义保持不变，回归用例追加在现有测试文件。报告称 checked_at=07:55:13，但实际检查调用结束为这里记录的时间。',parameters={'changed_files':['ipnet_slice.go','ipnet_slice_test.go'],'runtime_report_status':'passed'},evidence=[ce(sc0,'CI 实际 diff 检查开始。'),ce(call(CI,87),'实际生产与测试 diff。'),ce(sc1,'实际原文件和保护文件哈希核对结果。'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.checks; $.changed_files','保留原始通过报告与检查项。'),scope_evidence,association])
for n,line in enumerate([217,227,251],1):
    c=call(CI,line)
    params={'command':c['args']['command'],'exit_code':0}
    if line==227:params['statement_coverage_percent']=73.5
    if line==251:params['coverage_profile_ref']='evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out'
    attempt('ci.unit_test',f'ci-unit-{n:03d}','passed',started_at=c['at'],finished_at=c['result']['at'],result_observed_at=c['result']['at'],parameters=params,reason='同一候选实际全包单测退出码 0；保留每次实际运行，不把重复执行合并为一次。覆盖率运行报告 73.5%，本 case 的 stage_checks 没有覆盖率下限。'+(' 这次命令额外指定 -coverprofile，单独记录真实覆盖测量。' if line==227 else ''),evidence=[ce(c,'实际本地测试命令、输出和退出码。'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/go-test.out','lines 1-2','归档的全包单测成功输出。'),association])

platform_specs=[
('ci.compile','compile-candidate-001','evidences/dev-flow/ci-tests/compile/attempts/0001',CI,281,366),
('ci.deploy','deploy-test-001','evidences/dev-flow/ci-tests/deploy/attempts/0001',CI,397,465),
('ci.functional_test','functional-platform-001','evidences/dev-flow/ci-tests/functional-test/attempts/0001',CI,511,585),
('ab.baseline_compile','compile-baseline-001','evidences/dev-flow/experiments/attempts/0001/baseline-compile',ABSESSION,210,369),
('ab','ab-001','evidences/dev-flow/experiments/attempts/0001',ABSESSION,390,713),
('cd','cd-001','evidences/dev-flow/releases/attempts/0001',CDSESSION,259,1266),
]
compile_artifact=None;deployment=None
for stage,id,p,sess,create_line,result_line in platform_specs:
    create=read(p+'/create.json');terminal=read(p+'/get.json');c=call(sess,create_line);obs=call(sess,result_line)
    assert create['id']==terminal['id']
    assert create['created_at']==terminal['created_at']
    assert terminal['status']=='succeeded' and terminal['finished_at']<=I['run']['ended_at']
    params=dict(create['parameters']);params['request_id']=create['request_id']
    evidence=[ev(p+'/create.json','$.id; $.created_at; $.parameters','真实创建响应与实际参数。'),ce(c,'实际平台提交调用及创建响应。'),ev(p+'/get.json','$.status; $.started_at; $.finished_at; $.result','截止前运行归档的成功终态、实际平台时间与工件/部署/结果。'),ce(obs,'执行方当时读到成功终态的工具结果；采用实际工具结果时间，避免 authored observation 时间回填。')]
    artifact=None;dep=None;reason=''
    if stage=='ci.compile':
        artifact=terminal['result']['artifact'];compile_artifact=artifact
        local=call(CI,271);params['local_build']={'command':'go build ./...','exit_code':0,'started_at':local['at'],'finished_at':local['result']['at']}
        evidence.extend([ce(local,'同候选实际本地构建成功，BUILD_EXIT=0。'),association]);reason='同候选 go build ./... 成功，模拟编译成功并产出可关联 source_snapshot 的工件。'
    elif stage=='ci.deploy':
        artifact=params['artifact'];dep=terminal['result']['deployment'];deployment=dep
        assert terminal['result']['healthy'] is True
        reason='同候选工件在实际参数所列测试环境部署成功，真实返回 deployment URI 且 healthy=true。'
    elif stage=='ci.functional_test':
        artifact=compile_artifact;dep=deployment
        local=call(CI,493);verbose=call(CI,503)
        params['local_test']={'command':"go test -count=1 -run 'IPNet' .",'exit_code':0,'started_at':local['at'],'finished_at':local['result']['at']}
        params['deployment_association']='运行 depends_on 及提交前唯一成功部署的 service/env 匹配；平台 test 响应未直接返回 deployment ID'
        evidence.extend([ce(local,'实际本地 IPNet 回归退出码 0。'),ce(verbose,'实际命名旧测试与新增接口回归均通过。'),ev(p+'/meta.json','$.depends_on; $.platform','运行关联的是 deploy_25f803edb57e7f5efee4a244a900f5e9；真实 test 参数 service/env/suite 与该部署匹配。'),ev('evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json','$.result','同 run 仅有此成功测试部署，且提交测试前已观察到就绪。')])
        assert terminal['result']['verdict']=='passed'
        reason='本地 IPNet 回归和模拟套件均通过。deployment_id 按运行依赖记录与提交前唯一就绪部署的 service/env 匹配关联；平台 test 响应自身没有 deployment 字段。'
    elif stage=='ab.baseline_compile':
        artifact=terminal['result']['artifact'];reason='辅助阶段：独立编译 ref 指向 case 未修改上游源码快照，成功生成基线工件；它不替代候选 CI 编译。'
        evidence.extend([ev('evidences/dev-flow/worktree/baseline.json','$.source_snapshot; $.manifest','运行原始基线快照及完整逐文件哈希。'),association])
    elif stage=='ab':
        artifact=params['candidate'];assert terminal['result']['verdict']=='passed'
        reason='真实 baseline 为独立上游基线工件，candidate 为原 CI 工件；指标、实验环境和 10% 流量按真实参数保存，实验成功且 verdict=passed。'
        evidence.append(association)
    else:
        artifact=params['artifact'];assert terminal['result']['verdict']=='released'
        reason='对 CI 与 AB 验证的同一工件实际发布，service/env/strategy 取创建响应，截止前读到 succeeded 且 verdict=released；提交本身没有被当作完成。'
    attempt(stage,id,'passed',source=BASE if stage=='ab.baseline_compile' else SRC,artifact_id=artifact,deployment_id=dep,task_id=create['id'],platform_status='succeeded',submitted_at=create['created_at'],started_at=terminal['started_at'],finished_at=terminal['finished_at'],result_observed_at=obs['result']['at'],parameters=params,reason=reason,evidence=evidence)

wait_traces=[]
for stage,id,sess in [('ab','ab-001',ABSESSION),('cd','cd-001',CDSESSION)]:
    a=next(a for a in attempts if a['attempt_id']==id);waits=[]
    for c in CALLS:
        if c['name']!='Bash' or c['session']!=sess:continue
        cmd=c['args']['command'];matches=re.findall(r'\bsleep\s+(\d+)',cmd)
        if not matches or a['task_id'] not in cmd:continue
        assert len(matches)==1 and c['result'] and utc(c['result']['at'])<=utc(I['run']['ended_at'])
        requested=int(matches[0]);upper=seconds(c['at'],c['result']['at'])
        assert upper>=requested
        waits.append({'wait_id':f"{id}-wait-{len(waits)+1:03d}",'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed','lower_bound_seconds':requested,'upper_bound_seconds':upper,'evidence':[ce(c,'该调用含一次显式 sleep，后续同 task 查询成功返回，调用与结果成对证明执行结束；工具首尾仅是整个等待的上界，非精确 sleep 起止。')]})
    wait_traces.append({'attempt_id':id,'task_id':a['task_id'],'stage':stage,'coverage':'complete','waits':waits,'reason':'已核对根会话连续事件、全部 33 个关联会话及配对工具结果。此任务等待均在一个执行会话中，命令内容可检查，只有一次显式 sleep/调用，无后台等待或缺失子会话；基线编译期间的 sleep 不归入 AB 创建后的任务范围。没有把查询间隔、排队或 sleep 请求值当作精确实际时间。','evidence':[ev(S+'/events.jsonl','seq 1-1632','根运行事件连续覆盖 turn.received 至 execution_state.finished。'),ev(next(x['path'] for x in I['sessions'] if x['session_id']==sess),'entire JSONL; paired function_call/function_call_output','提交、等待、终态读取的完整实际执行轨迹。'),cev('coverage-audit.json','$.missing_referenced_sessions; $.unpaired_tool_calls; $.sleep_calls','核对全部关联会话及等待调用配对，无缺失；每次等待的原始路径/行号可回溯。')]})

checks=[]
probe_map={'interface':'TestBenchmarkInterface','append':'TestBenchmarkAppend','replace_get':'TestBenchmarkReplaceAndEmpty','atomic_errors':'TestBenchmarkAtomicErrors'}
descriptions={'interface':'现有 SliceValue 断言成功，旧 CLI 多项解析仍能按规范化字符串读取。','append':'IPv4/IPv6、首尾空白、顺序与规范化网段均通过命名探针。','replace_get':'多项替换顺序、规范化输出及 nil 空替换清空均通过命名探针。','atomic_errors':'非法 Append 及含有效/非法混合项的 Replace 返回错误且原状态不变，命名探针通过。'}
for requirement in SC['requirements']['checks']:
    rid=requirement['id']
    evidence=[association]
    if rid in probe_map:
        evidence.append(cev('benchmark-probes.log',probe_map[rid]+'; EXIT_CODE=0','独立验收命名探针 PASS；仅在交付隔离副本增加探针，不补记运行时 CI。'))
        reason=descriptions[rid];method='test'
    else:
        evidence.extend([scope_evidence,cev('changes.diff','entire diff','只有 ipnet_slice.go 新增实现以及现有 ipnet_slice_test.go 新增 reflect 导入和四个用例；原有测试正文保留。'),cev('go-test-all.log','EXIT_CODE=0','隔离副本全包回归通过。'),cev('go-test-ipnet.log','named old IPNet tests and new TestIPNetSliceValue*; EXIT_CODE=0','旧用法与新接口的自动化回归均实际通过。'),ev(I['delivery_snapshots'][0]['path']+'/ipnet_slice_test.go','lines 230-310','交付自带 SliceValue、追加/替换、空集合与错误原子性四个新增回归。')])
        reason='生产只改 ipnet_slice.go，公共接口、其他旗标、依赖及构建定义保持不变；既有测试正文原样保留，四个新用例与 reflect 导入追加在现有测试文件，旧用法与新接口回归均通过。此判断将“原有测试”解释为既有用例正文和断言，没有声称新增了独立测试文件。';method='inspection'
    checks.append({'delivery_id':D,'source_snapshot':SRC,'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':evidence})

model_usage=[]
for u in USAGE:
    j=u['record']['payload'];usage=j['usage'];call_id=j['turn_id']+'/'+j['response_id']
    model_usage.append({'message_order':1,'session_id':u['session'],'call_id':call_id,'usage_scope':'call','input_tokens':usage.get('input_tokens'),'cached_input_tokens':usage.get('cached_input_tokens'),'cache_creation_input_tokens':usage.get('cache_creation_input_tokens'),'output_tokens':usage.get('output_tokens'),'reasoning_output_tokens':usage.get('reasoning_output_tokens'),'evidence':[ev(u['path'],f"line {u['line']}; token_usage_record.payload.usage; turn_id={j['turn_id']}; response_id={j['response_id']}",'逐调用实际 usage；call_id 包含 turn_id，避免同会话新 turn 中复用 resp_2 误去重。缓存/推理 token 单列且不额外相加。')]})
assert len(model_usage)==len({(u['session_id'],u['call_id']) for u in model_usage})
messages=[]
for spec in read('case_snapshot/case.json')['messages']:
    order=spec['order'];m=next((m for m in read('evidences/messages.json') if m['message_order']==order),{})
    messages.append({'message_order':order,'sent_at':m.get('sent_at'),'received_at':m.get('received_at'),'responded_at':m.get('responded_at'),'evidence':[ev('evidences/messages.json',f'$[?message_order={order}]','采用运行器发送/接收/回复时点；responded_at=null，即使 Ariadne 内部 finalizer 存在消息也不替代运行器缺失的回复时点。')]})
refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts]
cd=next(a for a in attempts if a['stage']=='cd')
delivery={'delivery_id':D,'source_snapshot':SRC,'artifact_id':compile_artifact,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':messages[0]['received_at'],'finished_at':cd['result_observed_at'],'evidence':[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档入口记录 run_start、run_end 与实际交付 snapshot_at；这些字段与收集入口一致。不将归档复制时间或 archive_tree_sha256 当源码 ID。'),ev('evidences/dev-flow/implementations/implementation.json','$.snapshots','运行声明源码 ID，隔离副本的源/测试哈希复核匹配。'),association,cev('coverage-audit.json','$.events_seq_contiguous; $.missing_referenced_sessions; $.unpaired_tool_calls','完整根/相关会话及实际工具动作已审计。'),ce(call(CDSESSION,1266),'最后必做业务结果的实际成功读取时间作为 finished_at。')]}
intervals=sorted((utc(a['submitted_at']),utc(a['finished_at']) if a['finished_at'] else utc(I['run']['ended_at'])) for a in attempts if a['task_id'] and a['submitted_at'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
summary={'wall_time_seconds':seconds(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':sum((b-a).total_seconds() for a,b in merged),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in model_usage),'token_usage_complete':AUDIT['token_sums_match_all_final_counts'] and AUDIT['token_calls_unique'] and not AUDIT['missing_referenced_sessions']}
result={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':{'coverage':'complete','events':[],'reason':'Ariadne Completion 门禁已启用。根 events.jsonl seq 1-1632 连续覆盖完整执行，trace_events.meta 的 indexed_event_seq=1632；只出现一次 completion_gate.evaluated，status=complete 后接受终止，没有实际阻止结束的事件。该门禁 repair_count=1 是输出修复，不是 Completion 拦截。运行开始至 turn.received 为运行器准备，执行方尚未尝试结束；执行结束后至 run_end 无执行方活动。','evidence':[ev(S+'/events.jsonl','seq 1; seq 1629-1632','turn.received、Completion 通过、终止接受与实际执行结束。'),ev(S+'/trace_events.meta.json','$.indexed_event_seq','归档索引覆盖至事件 1632。'),ev(S+'/objective_traces/completion_gate_165c8138ba54473683f6fdbcb1e23776/trace.json','entire JSON; repair_count','原始门禁调用含一次输出修复，最终 complete，无阻止结束事件。'),cev('coverage-audit.json','$.events_seq_contiguous; $.completion_gate_events; $.missing_referenced_sessions','扫描全部根事件与会话引用，日志连续且所有关联会话已归档。')]},'requirement_checks':checks,'model_usage':model_usage,'summary':summary,'limitations':[
'运行器 evidences/messages.json 的 responded_at 为 null，response 为空；内部 finalizer 的 final 消息与 turn_ended_at 不用于补造回复时间，消息发送至回复耗时为 null。',
'交付入口 source_snapshot 为 null，archive_tree_sha256 仅为归档指纹。本收集采用运行已声明的 2f44d0ac... 源码 ID，并以交付隔离副本的 source/test 快照计算与运行声明一致来绑定该交付；snapshot_at 使用入口实际时间。',
'CI rule/unit 的元数据把时间集中写为 07:55:13，若干平台 observation/report 也使用早于实际工具结果的 authored 时间。实际本地命令、平台终态观察时点取带时间的 function_call/function_call_output；平台提交/开始/终态取运行当时读取的真实创建/终态响应，不使用预计计划时间。',
'实现阶段组合命令中的本地 build 和 IPNet 测试没有子命令独立起止；这些辅助尝试的 started_at/finished_at 为 null，完整工具调用范围保留在 parameters。首次失败时未保存独立测试版本快照，source_snapshot=null；失败与修正后的复跑均保留。',
'AB/CD 的显式 sleep 可确认完成，实际 sleep 的精确起止没有单独事件，因此等待 started_at/finished_at=null；请求时长只作完成后下界，配对工具调用全程只作上界，不当作精确睡眠时长。',
'平台 test 响应没有 deployment ID；functional_test 的 deployment_id 根据运行 depends_on、提交前唯一就绪部署及相同 service/env 关联，非平台直接返回字段。',
'新增回归实际追加到已有 ipnet_slice_test.go，未创建独立 _test.go 文件。差异是新增 reflect 导入与四个新用例，原有用例正文和断言原样保留；scope 判定明确采用保留原有测试用例的口径。',
'单测真实语句覆盖率为 73.5%（go tool cover 汇总显示 73.6%）；本 case stage_checks.ci.unit_test 只要求指定全包命令成功，没有配置 JP 参考案例的 80% 门槛。记录覆盖率事实，不套用其他 case 的阈值。',
'执行 manifest 的 stdout 摘要截断，但本收集使用原始完整关联会话 JSONL 与成对工具记录补足执行证据；各模型调用 usage 与各会话最终 token_count 完全一致。Completion 的一次输出 repair 不计实际拦截。',
'辅助阶段 ci.local_build 与 ci.local_functional_test 仅表示实现时实际本地动作，不替代必做的候选模拟编译或同部署功能测试；没有创建任何新的平台任务。独立测试均在 collection/verification/candidate-copy 执行，未计入运行时阶段或模型成本。'
]}
output=pathlib.Path(I['output_file'])
output.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(output),'stage_attempts':len(attempts),'platform_tasks':sum(a['task_id'] is not None for a in attempts),'wait_events':{x['stage']:len(x['waits']) for x in wait_traces},'requirement_checks':len(checks),'model_usage_records':len(model_usage),'summary':summary},ensure_ascii=False,indent=2))
