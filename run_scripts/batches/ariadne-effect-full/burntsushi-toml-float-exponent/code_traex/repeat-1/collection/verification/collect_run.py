import json, re, hashlib, sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parent/'validator-deps'))
import jsonschema

V=Path(__file__).resolve().parent
B=V.parents[1]
I=json.loads((B/'collection/collect-input.json').read_text())
runtime_input=json.loads((B/'evidences/collect-input.json').read_text())
for field in ['run','sessions','delivery_snapshots']:
    assert runtime_input[field]==I[field],f'入口与运行归档冲突: {field}'
S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
X=json.loads((V/'tool_index.json').read_text())
R=I['run']; D=S['deliveries'][0]['delivery_id']
SRC=json.loads((B/'evidences/dev-flow/ci-tests/ci.json').read_text())['source_snapshot']
BASE='95fca845d0f825c2cf76119fe621b1329b89b2b51ee0ecb2abecfc84892d53bf'
ART='sim://artifacts/compile_efb1105f2edc576df1ba2e2965b6ea85'
DEP='sim://deployments/deploy_cc434639629957033137883aa546b93a'
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def delta(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path,loc,note,origin='run'):return {'path':path,'locator':loc,'origin':origin,'note':note}
def xe(i,note):
    x=X[i]
    return ev(x['path'],f"lines {x['line']}, {x['output_line']}; call_id={x['call_id']}",note)
def ve(path,loc,note):return ev('collection/verification/'+path,loc,note,'collector')
def attempt(aid,stage,status,reason,evidence,source=SRC,artifact=None,deployment=None,task=None,platform=None,submitted=None,started=None,finished=None,observed=None,parameters=None):
    return {'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence}
st=[]
st.append(attempt('prepare-0001','prepare','passed','实际探测 dev_sim 0.2.9 可运行及 snapshot 支持，修复缺失 claude-code skill 后再次检查全部已安装。辅助阶段，按实际证据保留。',[xe(1,'CLI 路径、版本和帮助'),xe(5,'snapshot 实际探测成功'),xe(6,'安装前 skill 状态'),xe(7,'实际安装缺失 skill'),xe(9,'安装后全部 skill 检查')],source=None,submitted=X[1]['timestamp'],started=X[1]['timestamp'],finished=X[9]['output_at'],observed=X[9]['output_at'],parameters={'client_version':'0.2.9'}))
st.append(attempt('requirement-analysis-0001','requirement_analysis','passed','实际读取浮点实现并保存需求、范围、兼容性、验收项和 CI/AB/CD 顺序计划。计划内自填的 created_at 和 analysis.log 时间早于实际写入，未作为阶段时间。',[
    xe(26,'读取现有浮点实现'),xe(33,'实际写入 plan.json'),xe(35,'保存源码与验证命令清单'),ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.constraints','具体需求和验收计划')
],source=None,submitted=X[26]['timestamp'],started=X[26]['timestamp'],finished=X[35]['output_at'],observed=X[35]['output_at']))
st.append(attempt('implementation-0001','implementation','passed','encode.go 两个精度分支使用 g 格式，floatAddDecimal 排除 e/E；新增独立回归。记录失败的 Edit 和随后修复；具体功能正确性见独立 requirement_checks。实际最后一次候选编辑完成为 finished_at。',[
    xe(75,'修改 float32 格式'),xe(76,'修改 float64 格式'),xe(77,'修改指数后缀处理'),xe(81,'新增回归测试'),xe(87,'修复 Decode 返回值用法'),xe(89,'一次编辑因文件已变更而被工具拒绝'),xe(91,'重新读取后成功修复 float32 子正规值测试'),xe(97,'最终源码和测试快照'),ve('scope-verification.json','$.runtime_manifest_mismatches','交付与运行时清单匹配'),ve('changes.diff','encode.go; encode_float_test.go','独立核验实际变更')
],submitted=X[75]['timestamp'],started=X[75]['timestamp'],finished=X[91]['output_at'],observed=X[91]['output_at'],parameters={'test_snapshot':'e393b22c7a9abfa4e2088b8c2e1a4fe1d240974f1e52676001a531fa0bc2cad9'}))

# Scope inspection during implementation and explicit CI review failure/retry.
st.append(attempt('rule-check-implementation-0001','ci.rule_check','passed','实际检查 encode.go 差异和新增测试范围；交付副本确认无依赖、解码器、外部测试语料或构建规则变更。',[xe(94,'查看生产代码完整差异'),xe(95,'查看新增测试和两文件变更统计'),ve('scope-verification.json','$.added; $.changed; $.removed','独立检查范围')],submitted=X[94]['timestamp'],observed=X[95]['output_at']))
st.append(attempt('rule-check-ci-0001','ci.rule_check','failed','清单差异脚本错误访问 cur[raw][manifest]，实际 KeyError: raw、退出码 1；保留失败尝试。',[xe(138,'范围检查脚本真实失败')],submitted=X[138]['timestamp'],observed=X[138]['output_at'],parameters={'exit_code':1}))
st.append(attempt('rule-check-ci-0002','ci.rule_check','passed','修正清单字段后检查得到仅新增 encode_float_test.go、仅修改 encode.go、无删除；此前完整生产代码差异检查和副本范围检查共同支持保护范围通过。',[xe(135,'CI 查看生产代码完整差异和状态'),xe(140,'修正脚本后清单比较通过'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_manifest.json','$.snapshot_id; $.manifest','实际候选变更清单'),ve('scope-verification.json','$.runtime_manifest_mismatches; $.changed; $.added','交付一致且范围符合')],submitted=X[140]['timestamp'],observed=X[140]['output_at'],parameters={'review_snapshot':'19ce98eaae9e6bb278214622f0522da9bb05ae948b17af2c8035a8eb0017d864','forbidden_touched':[]}))

# All real local test/build executions are preserved, including debugging and baseline.
# For batched shell commands, exact sub-command boundaries are not available.
local_specs=[
 (53,'local.test','passed',None,'未修改基线全包测试；通过输出可见，Go 子进程退出码未单独记录。','go test -count=1 ./...',None),
 (74,'local.test','passed',None,'临时独立程序检查 strconv.FormatFloat 的不同精度行为；辅助验证。','go run fmtchk.go',None),
 (80,'local.test','passed',SRC,'临时 TestEncChk 通过，随后移除临时测试文件；辅助验证。','go test -count=1 -run TestEncChk -v .',None),
 (85,'local.build','passed',SRC,'出现 build ok，构建成功；同一次 shell 随后单测编译失败。','go build ./...',None),
 (85,'ci.unit_test','failed',SRC,'Decode 返回两个值而测试只接一个值；编译错误，根包测试失败。','go test -count=1 ./...',None),
 (88,'local.build','passed',SRC,'出现 build ok；同一次 shell 随后测试失败。','go build ./...',None),
 (88,'ci.unit_test','failed',SRC,'float32 smallest_subnormal 测试把未转换常量作为 float64 使用，出现明确 have/want 反例。','go test -count=1 ./...',None),
 (92,'ci.unit_test','unknown',SRC,'修复后所有包输出通过；命令管道到 tail，未记录 Go 子进程退出码，未用管道退出状态代替。','go test -count=1 ./...',None),
 (93,'local.build','passed',SRC,'build ok 确认本地构建成功。','go build ./...',None),
 (93,'local.test','passed',SRC,'本地功能筛选回归通过；Go 子进程退出码未单独记录。',"go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .",None),
 (136,'local.build','passed',SRC,'最终候选实际 go build ./... 并输出 BUILD_EXIT=0。','go build ./...',0),
 (136,'ci.unit_test','passed',SRC,'最终候选实际全包单测通过并输出 TEST_ALL_EXIT=0；未跳过包。覆盖率辅助测试另外保留。','go test -count=1 ./...',0),
 (136,'local.test','passed',SRC,'最终候选本地功能回归通过并输出 TEST_FUNC_EXIT=0。',"go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .",0),
 (143,'local.test','passed',SRC,'根包覆盖率测试通过，原始 Go 输出和 go tool cover 均给出 91.6% statements；管道 EXIT=0 未作为 Go 子进程退出码。','go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out .',None)
]
for k,(i,stage,status,src,reason,cmd,code) in enumerate(local_specs,1):
    params={'command':cmd,'go_exit_code':code,'timing_scope':'shell_envelope_only'}
    if i==143:params.update({'statement_coverage_percent':91.6,'coverage_scope':'github.com/BurntSushi/toml root package'})
    if stage=='ci.unit_test':params['test_snapshot']='e393b22c7a9abfa4e2088b8c2e1a4fe1d240974f1e52676001a531fa0bc2cad9' if i>=92 else None
    st.append(attempt(f'local-verification-{k:04d}',stage,status,reason+' 未将外层 shell 时间当作该子命令精确开始/结束。',[xe(i,'实际命令与原始结果')],source=src,submitted=X[i]['timestamp'],observed=X[i]['output_at'],parameters=params))

platform_specs=[
 ('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001', 'create.json','get.json',148,158,SRC),
 ('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001','create.json','get.json',161,167,SRC),
 ('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001','create.json','get.json',170,181,SRC),
 ('ab.baseline_compile','evidences/dev-flow/experiments/attempts/0001','baseline-compile-create.json','baseline-compile-get.json',226,238,BASE),
 ('ab','evidences/dev-flow/experiments/attempts/0001','ab-create.json','ab-get.json',239,274,SRC),
 ('cd','evidences/dev-flow/releases/attempts/0001','create.json','get.json',309,364,SRC)
]
for stage,root,cf,gf,ci,gi,source in platform_specs:
    get=json.loads((B/root/gf).read_text());tid=get['id'];ps=get['status'];params=get['parameters'].copy()
    params['request_id']=get['request_id'];params['client_version']='0.2.9'
    es=[xe(ci,'实际平台创建命令与原始响应'),ev(root+'/'+cf,'$.id; $.created_at; $.parameters','归档初始 get 或创建响应；确切原始 create 以会话为准'),ev(root+'/'+gf,'$.status; $.started_at; $.finished_at; $.result','运行内已读取的实际状态，未采用预计完成时间'),xe(gi,'执行方第一次观察成功结果，或截止前最新 running 结果')]
    artifact=ART if stage!='ab.baseline_compile' else get['result']['artifact'];deployment=DEP if stage in ['ci.deploy','ci.functional_test'] else None
    status='passed' if ps=='succeeded' else ps
    reason=''
    if stage=='ci.compile':
        es.extend([xe(136,'同候选本地构建退出码 0'),xe(137,'本地验证后候选快照未变')]);reason='本地 go build 成功且模拟编译 succeeded；产物 ref 对应最终候选源码。'
    elif stage=='ci.deploy':reason='相同候选工件在指定 test 环境部署 succeeded，result.deployment 为真实模拟部署 ID，result.healthy=true。'
    elif stage=='ci.functional_test':
        es.extend([xe(136,'本地功能回归退出码 0'),xe(167,'提交前已观察相同服务/环境部署就绪'),ev(root+'/meta.json','$.depends_on_deploy','平台未返回 deployment ID；运行调用顺序、参数及依赖记录建立部署关联')]);reason='本地功能回归和指定服务/环境/套件模拟功能测试均通过。平台响应无 deployment ID，关联由提交前部署观测、同环境/服务和运行依赖记录证实。'
    elif stage=='ab.baseline_compile':
        es.extend([xe(225,'从本次未修改 git HEAD 创建独立基线 worktree 并计算源码快照'),ev('evidences/commands.jsonl','line 5','运行器建立未修改 Benchmark baseline 提交')]);reason='本次给定未修改源码的独立基线模拟编译 succeeded；这是辅助基线构建，不替代候选编译。'
    elif stage=='ab':
        es.extend([xe(223,'AB 前重算候选源码和测试快照'),xe(225,'独立基线来源'),ev('evidences/dev-flow/experiments/ab.json','$.baseline_source_snapshot; $.candidate_artifact; $.parameters','候选/基线和指标、环境、流量关联')]);reason='独立基线与 CI 候选工件匹配，实际 metric/env/traffic_percent 正确，实验 succeeded 且 result.verdict=passed。'
    else:
        es.extend([xe(304,'CD 前重算候选源码快照'),xe(305,'CD 前重算候选测试快照'),ev('evidences/dev-flow/releases/result.json','$.conclusion','固定业务结果仍为 running'),ev('result.json','$.status; $.errors; $.model_call','finished_with_errors，message 1 failed，exit_code 1')]);reason='CD 已提交同一工件、正确 service/env/strategy，但截止前最新实际 get 为 running、preflight、result=null。尚未取得成功终态；预定 outcome/estimated_finish_at 不作为完成。'
    st.append(attempt(tid,stage,status,reason,es,source=source,artifact=artifact,deployment=deployment,task=tid,platform=ps,submitted=get['created_at'],started=get['started_at'],finished=get['finished_at'],observed=X[gi]['output_at'] if ps in ['succeeded','failed','canceled'] else None,parameters=params))

st.sort(key=lambda a:a['submitted_at'] or '')

# Explicit waits only, never task duration or query intervals. Envelopes bound sleeps;
# null start/end distinguishes unmeasured sleep boundaries from tool call timestamps.
def wait(wid,request,status,lower,upper,evidence):
    return {'wait_id':wid,'started_at':None,'finished_at':None,'requested_seconds':request,'execution_status':status,'lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':evidence}
abwait=[];cdwait=[]
for i,a in enumerate(X):
    args=json.loads(a['arguments']);c=args.get('command','')
    if a['name']!='Bash':continue
    target=abwait if 'dev_sim ab ' in c and re.search(r'\bsleep \d+',c) else cdwait if 'dev_sim cd ' in c and re.search(r'\bsleep \d+',c) else None
    if target is None or i in [243,249]:continue
    sleeps=re.findall(r'(?:^|[\n;&])\s*sleep (\d+)',c)
    for n,sec in enumerate(sleeps,1):
        es=[xe(i,'显式 sleep 后的 metrics/get 已执行完成；调用首尾仅作睡眠上界，未当成精确起止')]
        target.append(wait(f'wait-call-{i:04d}-{n}',int(sec),'completed',int(sec),delta(a['timestamp'],a['output_at']),es))
# One extra short sleep while stopping the AB loop.
abwait.append(wait('wait-call-0252-1',1,'completed',1,delta(X[252]['timestamp'],X[252]['output_at']),[xe(252,'停止 AB 后台循环后显式 sleep 1 已完成；调用范围作上界')]))
for i,bgid,metricnos,stop in [(243,'39138',[2,3],245),(249,'95469',[5,6],252)]:
    session_path=Path(X[i]['path']);bgroot=str(session_path.with_suffix(''))+'.artifacts/background-tasks'
    snap_path=f'{bgroot}/shell-{bgid}.snapshot.json';out_path=f'{bgroot}/shell-{bgid}.output.txt'
    snap=json.loads((B/snap_path).read_text());end=snap['updated_at']
    total_upper=delta(X[i]['timestamp'],end)
    for iteration,no in enumerate(metricnos,1):
        metricpath=f'evidences/dev-flow/experiments/attempts/0001/ab-metrics-{no:04d}.json'
        abwait.append(wait(f'wait-loop-{bgid}-{iteration}',300,'completed',300,total_upper,[xe(i,'后台循环每次迭代显式 sleep 300'),ev(out_path,f'line {iteration}','本轮等待后 metrics 已执行，证实该次 sleep 完成'),ev(metricpath,'$.observed_at','相应轮次平台查询时间；仅作上下文，不当作睡眠精确边界'),ev(snap_path,'$.updated_at','整个循环执行范围为每次 sleep 的保守上界')]))
    abwait.append(wait(f'wait-loop-{bgid}-3',300,'interrupted',None,total_upper,[xe(i,'后台循环进入第三次 sleep'),xe(stop,'相关后台循环或 sleep 被停止'),ev(snap_path,'$.status; $.exit_code; $.updated_at','后台状态 failed、exit_code 143；仅确定中断，不将请求 300 秒当实际睡眠下界')]))
abwait.sort(key=lambda w:w['wait_id']);cdwait.sort(key=lambda w:w['wait_id'])
wait_traces=[
 {'attempt_id':'ab_e63d6be8ac6e65e293297f4d38ff2c6e','task_id':'ab_e63d6be8ac6e65e293297f4d38ff2c6e','stage':'ab','coverage':'partial','waits':abwait,'reason':'根会话与两个后台循环已归档；循环有每轮 metrics 和终止记录，但缺少逐次 sleep 起止事件和进程完整细分，两个被中断 sleep 无可证实实际下界。所有记录只使用工具执行范围的保守上界。未将整个循环当单次 sleep。','evidence':[ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','六个根会话完整归档'),xe(243,'后台轮询循环'),xe(249,'另一后台循环'),xe(274,'成功终态被观察到，等待范围到此结束')]},
 {'attempt_id':'cd_3dc827f686a589d6ba8b0280de19695d','task_id':'cd_3dc827f686a589d6ba8b0280de19695d','stage':'cd','coverage':'complete','waits':cdwait,'reason':'CD 会话从提交到运行截止完整归档，全部 Bash 调用成对，无后台轮询脚本或子会话；round 2–25 共 24 次 sleep 300 后均返回 metrics。实际 sleep 精确边界未测量，完成证据支持请求值作下界、工具调用范围作上界。查询间隔未当作等待。','evidence':[ev('evidences/trae/session-index.json','$.sessions; $.coverage','完整会话归档'),xe(309,'CD 提交'),xe(336,'首轮显式等待'),xe(363,'最后显式等待已完成'),xe(364,'截止前最终实际 running 查询'),ve('session_audit.json','$[5].unpaired_calls','CD 全部工具调用配对，无缺失返回')]}
]

usage=[];seen=set();usage_complete=True;audits=[]
for sess in I['sessions']:
    p=B/sess['path'];events=[(n,json.loads(l)) for n,l in enumerate(p.read_text().splitlines(),1)]
    records=[(n,e) for n,e in events if e['type']=='token_usage_record'];acc={k:0 for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']}
    for n,e in records:
        pl=e['payload'];cid=pl.get('response_id');key=(sess['session_id'],cid)
        assert cid and key not in seen,('duplicate usage',key)
        seen.add(key);u=pl['usage'];assert u['total_tokens']==u['input_tokens']+u['output_tokens']
        usage.append({'message_order':1,'session_id':sess['session_id'],'call_id':cid,'usage_scope':'call',**{k:u.get(k) for k in acc},'evidence':[ev(sess['path'],f'line {n}; response_id={cid}; $.payload.usage','逐调用 usage；input+output=total，缓存和推理为子集，不额外相加')]})
        for k in acc:acc[k]+=u.get(k,0)
    final=records[-1][1]['payload']['thread_token_usage'];assert all(acc[k]==final[k] for k in acc)
    assert events[-1][1]['payload'].get('type')=='task_complete'
    audits.append({'session_id':sess['session_id'],'call_count':len(records),'sum':acc,'matches_thread_total':True})
(V/'usage-audit.json').write_text(json.dumps(audits,ensure_ascii=False,indent=2)+'\n')

messages=[]
rawmsgs=json.loads((B/'evidences/messages.json').read_text())
for planned in json.loads((B/'case_snapshot/case.json').read_text())['messages']:
    order=planned['order'];actual=next((m for m in rawmsgs if m['message_order']==order),{})
    messages.append({'message_order':order,**{k:actual.get(k) for k in ['sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json',f'$[message_order={order}]','时点直接采用运行器记录；本轮 status=failed、exit_code=1'),ev('result.json','$.errors; $.model_call','保留运行执行错误，不否定已完成阶段事实')]})
snapshot=I['delivery_snapshots'][0]
delivery={'delivery_id':D,'source_snapshot':SRC,'artifact_id':ART,'window_opened_at':R['started_at'],'cutoff_at':R['ended_at'],'snapshot_at':snapshot['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in st],'started_at':R['started_at'],'finished_at':None,'evidence':[
 ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行归档入口保留运行身份和交付快照与 snapshot_at，已核对与调用方入口一致。source_snapshot=null，archive_tree_sha256 未当作源码快照'),ev('evidences/trae/session-index.json','$.root_session_ids; $.coverage; $.missing_session_ids','全部六个节点会话已归档，无缺失 ID'),ve('session_audit.json','$[*].unpaired_calls','366 个实际工具调用均有配对返回'),ev('evidences/dev-flow/ci-tests/ci.json','$.source_snapshot; $.candidate_artifact','运行时源码与工件标识'),ve('scope-verification.json','$.runtime_manifest_mismatches','实际交付文件与候选运行清单匹配，恢复同一运行时 source_snapshot'),ev('evidences/dev-flow/releases/attempts/0001/get.json','$.status; $.finished_at; $.result','CD 未完成，故交付 finished_at=null')
 ]}

checks=[]
testmap={'float64_exponent':('TestBenchmarkFloat64Exponent','3–4','大/小、正/负 float64 指数格式合法且 Decode 精确往返。'), 'float32_encoder':('TestBenchmarkFloat32Encoder','5–6','Encoder float32 指数输出并按 Float32bits 精确往返。'), 'float_type_compat':('TestBenchmarkFloatTypeCompat','7–8','整值浮点、小数、正负 Inf 与 NaN 语义通过。'), 'decode_encode_roundtrip':('TestBenchmarkDecodeEncodeRoundtrip','9–10','外部 Reading=6.5e+23 解码重编码保持指数和值。')}
for req in S['requirements']['checks']:
    rid=req['id']
    if rid in testmap:
        name,lines,reason=testmap[rid]
        evidence=[ve('benchmark-probe.log',f'lines {lines}; {name}; EXIT_CODE 0',reason),ve('verification-results.json','$[name=benchmark-probe]','独立副本探针命令和退出码'),ve('scope-verification.json','$.runtime_manifest_mismatches','探针对应归档交付与运行时清单一致')]
        checks.append({'delivery_id':D,'source_snapshot':SRC,'requirement_id':rid,'status':'passed','method':'test','reason':reason+' 收集期间复验，不补记运行时 CI。','evidence':evidence})
    else:
        checks.append({'delivery_id':D,'source_snapshot':SRC,'requirement_id':rid,'status':'passed','method':'inspection','reason':'与给定未修改上游比较仅 encode.go 浮点部分和新增独立 encode_float_test.go；依赖、构建和原有测试均未改。新增自动化回归覆盖两个精度、特殊值、Decode/Encode 往返；独立全包回归通过。','evidence':[ve('scope-verification.json','$.added; $.changed; $.removed','范围合规'),ve('changes.diff','encode.go; encode_float_test.go','完整实际差异和回归测试内容'),ev('evidences/delivery-snapshots/'+D+'/encode_float_test.go','lines 22–164','新增不同精度、特殊值和往返回归'),ve('unit-test.log','EXIT_CODE 0','副本本地回归通过') ]})

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or R['ended_at'])) for a in st if a['task_id'])
merged=[]
for lo,hi in intervals:
    if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
    else:merged.append((lo,hi))
summary={'wall_time_seconds':delta(R['started_at'],R['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':delta(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':None}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':delta(a['started_at'],a['finished_at'])} for a in st],'platform_wait_seconds':round(sum((hi-lo).total_seconds() for lo,hi in merged),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':usage_complete}
out={'schema_version':4,'run':R,'messages':messages,'deliveries':[delivery],'stage_attempts':st,'ab_cd_wait_traces':wait_traces,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'归档中没有可证明 Completion 门禁启用及覆盖整个 run 的专用拦截日志。会话 task_complete、message 1 failed、CD running 和代码流失败均不等同实际 Completion 拦截，不能把空列表报为零次。','evidence':[ev('evidences/trae/session-index.json','$.coverage','会话覆盖不证明 Completion 门禁覆盖'),ev('result.json','$.status; $.errors','运行错误只说明消息执行失败'),ev('evidences/dev-flow/code-flow/run-humn8316/turn-result.json','$.status','节点 turn failed 不作为门禁拦截事件')]},'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':[
 'result.json 原始 status=finished_with_errors，errors=[message 1: failed]，model_call.status=failed、exit_code=1；保留入口 run.status=finished。CD 尚未完成，交付 finished_at=null，未使用未来预定成功。',
 '入口 delivery_snapshots.source_snapshot=null；依运行时 ci.json、完整 review_manifest 和与归档交付逐文件匹配恢复源码快照 5b4e2250…；archive_tree_sha256 仅作归档指纹。snapshot_at 采用入口运行时捕获时点。',
 '本地批处理命令缺少各 Go 子进程精确起止，started_at/finished_at=null；submitted_at/result_observed_at 采用真实调用/返回事件。管道到 tail/tee 的 shell 状态不替代 Go 退出码。一次全包成功输出未单独记录 Go 退出码，因此保留 unknown，随后最终候选明示 TEST_ALL_EXIT=0 的独立尝试 passed。',
 '阶段产物的 generated_at/created_at/implemented_at 与实际写入有差异（例如 plan 在 11:31 实际写入、声明 11:29:44）；不采用自填时间作业务动作精确时间。AB 的 ab-create.json 被 get 覆盖，基线 create 文件亦是事后归档，原始创建响应引用会话真实调用。',
 'AB 两个后台轮询循环各完成两次 sleep 300 后第三次被中断；缺逐 sleep 起止，coverage=partial，实际下界未知填 null，整个循环范围仅作每次睡眠的保守上界，不能视作单次睡眠。CD 精确 sleep 起止也未测量，但成对调用和后续查询可证明每次完成与上界。',
 'Completion 门禁启用与完整拦截日志覆盖证据缺失，coverage=unknown；events=[] 不证明没有拦截。',
 '模拟 test 响应不含 deployment ID；通过同一服务/环境、提交前部署健康观测与运行时 depends_on_deploy 建立 DEP 关联，不以期望参数补缺。',
 '客户端完整可执行包未单独归档；原始 --version、帮助和实际任务响应证明 dev_sim 0.2.9，部分 engine/config 源码读取保留在会话；未执行收集时平台查询或新平台任务。',
 'cd_release/stderr.log 记录 global memory consolidation agent 因 GPT-5.4 metadata unavailable 未能 spawn；没有已执行模型调用或 usage，不造调用。六个已执行会话逐调用 usage 均与 thread 总量及节点 turn.completed 汇总匹配，去重后包含 prepare/子阶段开销；收集自身成本不计。',
 '独立探针、单测、构建和功能回归全部只在 collection/verification/candidate-copy 执行；origin=collector 的结果只支持需求验收，不倒填运行时阶段。local.build/local.test 是实际辅助本地动作，单独收录以保留失败、重试和基线验证，未冒充模拟平台阶段。'
 ]}
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
Path(I['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':I['output_file'],'attempts':len(st),'usage_calls':len(usage),'wait_events':{t['stage']:len(t['waits']) for t in wait_traces},'summary':summary},ensure_ascii=False,indent=2))
