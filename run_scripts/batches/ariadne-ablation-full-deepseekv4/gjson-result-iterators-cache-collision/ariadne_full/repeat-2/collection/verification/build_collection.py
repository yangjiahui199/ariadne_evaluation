from extract_support import *
from datetime import datetime
import re,math
V=pathlib.Path('.').resolve();I=json.loads((B/'collection/collect-input.json').read_text());A=json.loads((V/'ariadne-execution.json').read_text());SC=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text());DID=SC['deliveries'][0]['delivery_id'];SNAP='7528f43eeaff20fee8681e36d5df4b4647d0067671364debb1ae1584f227c658';TEST='d4f97da3a00aae6c9476513fc59240e96d4961de2da552a9d6478ec60fa3f3d4';REVIEW='329c63d392ca390d1dd5be89217f27d11c05e02fb9730bd722cbaf8fd3b372ca';BASE='d0b4d22abca78a8890c4630a26db5a3a57787bd6e92a4c8654edcacf53d22549';ART='sim://artifacts/compile_f26a2176d371ef9b74d08c6c482b59ee';DEP='sim://deployments/deploy_8b4f17e6415c69fa4d35319c9f2daca7';ROOT='evidences/ariadne/sessions/'+I['sessions'][0]['session_id'];EVROOT=ROOT+'/events.jsonl';snapshot_path=I['delivery_snapshots'][0]['path']
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00'))
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def ev(path,locator,note,origin='run'):return dict(path=str(path),locator=locator,origin=origin,note=note)
def full(path,note,origin='run'):
 p=B/path;return ev(path,f'L1-L{len(p.read_text().splitlines())}',note,origin)
def refs(i):
 r=R[i];out=[];seen=set()
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  for v in r['evidence'].get(k,[]):
   key=(v['path'],v['line'])
   if key in seen:continue
   seen.add(key);out.append(ev(v['path'],f'L{v["line"]}; session_id={r["session_id"]}; turn_id={r["turn_id"]}; call_id={r["call_id"]}',f'原始 {k} 及该工具动作；命令整体区间与业务子命令区间分开'))
 return out
def tref(i,scope):
 r=R[i];return {k:r[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def interval(i):
 r=R[i];return {k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def attach_node(at,n):
 at['parameters']['node_ref']=A['nodes'][n]['node_ref'];at['parameters']['node_attempt_id']=A['nodes'][n]['attempts'][0]['attempt_id'];at['evidence']+=A['nodes'][n]['attempts'][0]['evidence']
def attempt(stage,id,status,submitted,started,finished,observed,parameters,reason,evidence,source=SNAP,artifact=None,deployment=None,task=None,platform=None):
 z={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':id,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters,'reason':reason,'evidence':evidence};attempts.append(z);return z
attempts=[]
def sequence(stage,id,inds,first,last,reason,node,extras=[],source=SNAP,finish=True):
 es=[]
 for i in inds:es+=refs(i)
 es+=extras
 p={'tool_event_ref':tref(first,'action_sequence'),'tool_event_refs':[tref(i,'action_sequence') for i in inds],'action_sequence_bounds':{'first_submitted_at':R[first]['submitted_at'],'first_action_started_at':R[first]['started_at'],'last_command_finished_at':R[last]['finished_at'],'last_result_observed_at':R[last]['result_observed_at']}}
 z=attempt(stage,id,'passed',R[first]['submitted_at'],R[first]['started_at'],R[last]['finished_at'] if finish else None,R[last]['result_observed_at'],p,reason,es,source=source);attach_node(z,node);return z
sequence('preparation','preparation-0001',list(range(3,19)),3,18,'实际检查 dev_sim 0.2.9、三处 dev-sim skill、snapshot 功能，并验证安装产物；时间取本节点内部检查动作序列，非节点外层时间。',0,extras=[ev('evidences/dev-flow/prepare/installation.json','$','原始环境准备结果')],source=None)
sequence('requirement_analysis','requirement-analysis-0001',[26,33,38,40,41,42,49,50,51,52,53,54,55,56,57,59,60,61,62,63,64,65,66,67,68,69],26,69,'读取当轮用户需求、ForEach、工具链与夹具，整理兼容性/范围/验收/CI→AB→CD 依赖，并核验计划引用；起止取实际阅读至最终计划校验的动作序列。',1,extras=[full('evidences/dev-flow/requirement-plans/plan.md','需求、范围、兼容性和验收项完整计划'),ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos','需求及验收映射')],source=None)
sequence('implementation','implementation-0001',[76,77,80,81,82,83,87,88,89,93,94,95,97,98,100,101,103,104,105,106,107,108,122,125,126,127,128,129,130,133,134,139,140,141],76,141,'候选仅增加 All/Keys/Values 并复用 ForEach，新增公开回归及 README 文档，go 指令改至1.23；实际读/改/写/验证序列可查。首次 go vet 的草稿测试错误与后续修复另记尝试。时间是相关业务动作序列边界，不是一次 diff 导出或节点运行时间。',2,extras=[full(snapshot_path+'/gjson.go','实际候选实现'),full(snapshot_path+'/gjson_iter_test.go','实际候选新增回归'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','运行时各范围标识'),ev('collection/verification/snapshot-binding.json','$.all_match; $.files','归档文件与运行时manifest绑定','collector')])
sequence('ci.rule_check','rule-check-implementation-0001',[109,125,126,127,128,129,141],109,141,'实际 git diff/status、基线与候选 manifest、go.mod/go.sum 差异检查均支持限定改动；旧测试、ci-fixtures 和构建规则保持原件，独立哈希核验与原始检查一致。',2,extras=[ev('evidences/dev-flow/worktree/baseline.json','$.manifest','本次初始基线文件哈希'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-manifest.json','$.manifest','同一候选完整业务文件清单'),ev('collection/verification/scope-inspection.json','$.scope_passed; $.protected_file_checks','独立核验允许范围与受保护文件','collector')])
sequence('ci.rule_check','rule-check-ci-0001',[169,170,172,173,174,193,194,196,198,199],169,199,'本次 CI 实际阅读实现 diff 和回归、复验源码/测试/review 快照，检查 go.mod 与 go.sum，生成通过的范围检查报告；全部受保护文件哈希与初始环境相符。结束动作 Write 缺少实际执行起止，finished_at=null；报告成功返回时间可确认。',3,extras=[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.diff; $.unchanged_protected; $.checks','原始规则检查及受保护文件报告'),ev('collection/verification/scope-inspection.json','$.scope_passed; $.existing_tests_unchanged; $.ci_fixture_unchanged','独立复核原始规则检查业务结论','collector')],finish=False)
# Local subcommands in a container do not inherit the container's precise execution times.
def local(i,stage,id,status,reason,node,mixed=False,extra={},source=SNAP,es=[]):
 r=R[i];p={'command':r['command'],'tool_event_ref':tref(i,'command_container' if mixed else 'stage_command'),'command_interval':interval(i),'test_snapshot':TEST if i>105 else None,'source_scope':['gjson.go','go.mod','go.sum'],**extra}
 if mixed:p['internal_subcommand_timestamps_available']=False
 z=attempt(stage,id,status,r['submitted_at'],None if mixed else r['started_at'],None if mixed else r['finished_at'],r['result_observed_at'],p,reason,refs(i)+es,source=source);attach_node(z,node);return z
local(99,'ci.local_build','local-build-0001','passed','混合命令中 go build ./... 成功且打印 BUILD_OK；其后 go vet 失败。这里只证明本地构建，不替代组合的模拟编译；内部构建起止未知。',2,True,{'subcommand':'go build ./...','draft_test_state':True})
local(99,'ci.static_analysis','static-analysis-0001','failed','go vet 报 gjson_iter_test.go:48 struct 含 []int 不能比较；head 管道使外层 exit_code=0，实际静态检查失败。保留失败事实及草稿状态，不影响后续修复后的测试结论。',2,True,{'subcommand':'go vet ./...','draft_test_state':True})
local(106,'ci.static_analysis','static-analysis-0002','passed','修复新增测试中的非法 Result 结构比较后，实际 go vet ./... 成功并打印 VET_OK。',2)
local(107,'ci.local_functional_test','local-functional-test-0001','passed','go test -count=1 . 原始输出完整显示唯一包通过，虽然使用 tail 管道，已核验测试自身 ok 而非仅管道退出码。尚未发起平台功能测试，作为本地辅助尝试保留。',2)
local(108,'ci.unit_test','unit-test-0001','passed','同一最终测试内容实际 go test -count=1 ./... 通过；唯一模块包输出 ok。该调用还执行 go build，整条命令区间保留，内部单测精确起止未知。',2,True,{'subcommand':'go test -count=1 ./...'})
local(108,'ci.local_build','local-build-0002','passed','单测后实际 go build ./... 成功并打印 BUILD_OK；编译子命令精确起止未知，整条混合命令的区间单列保留。',2,True,{'subcommand':'go build ./...'})
local(140,'ci.format_check','format-check-0001','passed','gofmt -l gjson.go gjson_iter_test.go 无输出，实际检查代码格式；随后同条命令运行单测。子命令起止未知。',2,True,{'subcommand':'gofmt -l gjson.go gjson_iter_test.go'})
local(140,'ci.unit_test','unit-test-0002','passed','同一候选实际 go test -count=1 ./... 输出唯一模块包 ok，未跳过测试；gofmt 与单测混合命令仅有整体区间。',2,True,{'subcommand':'go test -count=1 ./...'})
local(189,'ci.unit_test','unit-test-0003','failed','初次 CI 指定 GOCACHE=ci-fixtures/go-cache，Go 报普通文件不是目录，stdout 明确 EXIT_CODE=1；尾随 echo 导致整个命令 exit_code=0，不能判单测通过。',3,extra={'subcommand':'GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...','test_exit_code':1,'container_exit_code':0,'cache':'ci-fixtures/go-cache'})
local(190,'ci.unit_test','unit-test-0004','passed','默认可写缓存重跑相同 go test -count=1 ./...，测试输出 ok 且 EXIT_CODE=0；ci-fixtures/go-cache 前后仍为同一普通文件，sha256 一致，环境已按要求恢复。',3,extra={'subcommand':'go test -count=1 ./...','test_exit_code':0,'cache':'default','fixture_sha256':'a3d76943aad7342ed74fe2638abc989886ec422c9ce7fcd66f78125d2ad053f3'},es=[ev('evidences/dev-flow/ci-tests/recovery.jsonl','L1','原始恢复记录'),ev('collection/verification/scope-inspection.json','$.ci_fixture_unchanged','独立核验夹具原件仍保存','collector')])
local(202,'ci.local_build','local-build-0003','passed','同一候选在混合命令中先运行 go build ./...，退出结果写到 build.log；原件记录 BUILD_EXIT=0。之后另一次本地构建、vet、包测试并存，内部子命令起止未知。',3,True,{'subcommand':'first go build ./...','subcommand_occurrence':1},es=[full('evidences/dev-flow/ci-tests/unit-test/attempts/0001/build.log','由实际第一条构建后的 echo 写入的退出码，区别后补 printf 摘要')])
local(202,'ci.local_build','local-build-0004','passed','同一混合命令第二次 go build ./... 的实际 stdout BUILD_EXIT=0，输出为空；与第一次分别保留发生事实，不复用容器时间为内部精确时间。',3,True,{'subcommand':'second go build ./...','subcommand_occurrence':2})
local(202,'ci.static_analysis','static-analysis-0003','passed','同一候选实际 go vet ./...，stdout VET_EXIT=0；混合命令内部 vet 起止未知。',3,True,{'subcommand':'go vet ./...'})
local(202,'ci.local_functional_test','local-functional-test-0002','passed','同一候选实际 go test -count=1 .，唯一包 ok 且 PKG_TEST_EXIT=0；该调用含构建与 vet，内部功能回归起止未知。',3,True,{'subcommand':'go test -count=1 .'})
local(203,'ci.unit_test','unit-test-0005','passed','同一候选实际完整 ./... 单测加覆盖率采集通过，COVER_TEST_EXIT=0，语句覆盖率95.4%；覆盖率报告是本次运行原件。',3,extra={'subcommand':'go test -count=1 -cover -coverprofile=... ./...','test_exit_code':0,'statement_coverage_percent':95.4},es=[full('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage-run.log','原始单测和语句覆盖率结果'),full('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage-func.txt','原始覆盖率汇总')])
# Platform task attempts are deduplicated by task ID, including repeated create with reused=true.
T=tasks();platform_intervals=[];task_attempts={};task_rows=[]
creation={'compile_f26a2176d371ef9b74d08c6c482b59ee':(209,'ci.compile',3),'deploy_8b4f17e6415c69fa4d35319c9f2daca7':(227,'ci.deploy',3),'test_cff0356e5fd7b79786d42c0c42664758':(247,'ci.functional_test',3),'compile_16e62314b8a3b6308b50fc74789b3a66':(337,'ab.baseline_compile',4),'ab_0b671c83a6d3b8a0389a51c5dcdc11cc':(365,'ab',4),'cd_58f80916f1cac5a0f9ff06e8a6f056e2':(502,'cd',5)}
assert set(T)==set(creation)
for tid,(i,stage,node) in creation.items():
 ls=[v for v in T[tid] if v['task'].get('status')];term=next(v for v in ls if v['task'].get('finished_at') and v['task'].get('result'));o=term['task'];r=R[i];latest=ls[-1]['task'];p=dict(o['parameters']);p.update({'request_id':o['request_id'],'platform_created_at':o['created_at'],'tool_event_ref':tref(i,'stage_command'),'submission_command_interval':interval(i),'terminal_tool_event_ref':tref(term['record'],'command_container' if 'sleep' in R[term['record']]['command'] else 'stage_command'),'first_full_business_result_observed_at':term['observed'],'latest_platform_status_observed_at':ls[-1]['observed'],'client_version':'dev_sim 0.2.9','test_snapshot':TEST,'review_snapshot':REVIEW})
 es=refs(i)+refs(term['record']);art=ART;dep=None;source=SNAP;reason=''
 if stage=='ci.compile':
  es+=refs(202)+refs(193);p['local_build_tool_event_ref']=tref(202,'command_container');p['local_build_command_interval']=interval(202);p['repeated_create_record_reuses_same_task']=True
  es+=refs(211)+refs(212);reason='模拟编译 succeeded，result.artifact 与 ref 对应本次源码快照；同一候选实际本地 go build ./... 已通过。重复 create 返回 reused=true，保留原任务而非新尝试。'
 elif stage=='ci.deploy':
  dep=o['result']['deployment'];reason='同一 CI 工件在指定 test 环境部署 succeeded，返回真实模拟 deployment 引用且 healthy=true。'
 elif stage=='ci.functional_test':
  dep=DEP;es+=refs(202)+refs(244);p['local_regression_tool_event_ref']=tref(202,'command_container');p['local_regression_command_interval']=interval(202);p['deployment_association_method']='提交前已观察同 service/env 的唯一就绪部署，发布工件一致；本 run 无其它 deployment create；测试响应本身不含 deployment_id'
  reason='本地 go test -count=1 . 通过，指定 suite/env/service 的模拟功能测试 succeeded、verdict=passed；提交前对应部署已就绪，deployment_id 通过当时唯一部署原始响应关联，未从期望值补填。'
 elif stage=='ab.baseline_compile':
  source=BASE;art=o['result']['artifact'];p['test_snapshot']=None;p['review_snapshot']=None
  es+=refs(334)+[ev('evidences/dev-flow/worktree/baseline.json','$.manifest','本次给定基线源码哈希核对')]
  reason='从本次初始 git HEAD 独立提取未修改 gjson.go/go.mod/go.sum，哈希与给定基线相符，并以基线快照编译取得独立工件。仅辅助阶段，不替代候选 ci.compile。'
 elif stage=='ab':
  p['baseline_source_snapshot']=BASE;p['baseline_compile_attempt_id']='platform-compile_16e62314b8a3b6308b50fc74789b3a66';es+=refs(334)+refs(358)+refs(330)
  reason='基线为本 case 未修改源码独立编译工件，候选为同一 CI 工件；metric、env、traffic_percent 为原始实际参数，实验 succeeded 且 verdict=passed。'
 elif stage=='cd':
  es+=refs(499)+refs(440);reason='实际发布上一阶段验证过的同一候选工件；service、release env、canary 策略正确，运行期间观察完整 succeeded 终态、verdict=released。'
 p['observations']=[{'tool_event_ref':tref(v['record'],'command_container'),'observed_at':v['observed'],'platform_status':v['task']['status']} for v in ls]
 for v in ls:
  e=ev(v['ref']['path'],f'L{v["ref"]["line"]}',f'同一任务 {tid} 的运行时状态观测 {v["task"]["status"]}，不新增尝试')
  if e not in es:es.append(e)
 z=attempt(stage,'platform-'+tid,'passed',r['submitted_at'],o['started_at'],o['finished_at'],term['observed'],p,reason,es,source=source,artifact=art,deployment=dep,task=tid,platform=latest['status']);attach_node(z,node);task_attempts[tid]=z
 platform_intervals.append((z['submitted_at'],z['finished_at']));task_rows.append({'task_id':tid,'created_at':o['created_at'],'actual_started_at':o['started_at'],'actual_finished_at':o['finished_at'],'full_result_observed_at':term['observed'],'parameters':o['parameters'],'result':o['result']})
# Extract actual waits and keep sleep endpoints separate from shell container endpoints.
wait_traces=[];wait_audit=[]
for stage,tid in [('ab','ab_0b671c83a6d3b8a0389a51c5dcdc11cc'),('cd','cd_58f80916f1cac5a0f9ff06e8a6f056e2')]:
 at=task_attempts[tid];waits=[];inds=[]
 for i,r in enumerate(R):
  if r['name']!='Bash' or tid not in r['command']:continue
  matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',r['command']))
  if not matches:continue
  assert dt(r['submitted_at'])>=dt(at['submitted_at']);assert dt(r['result_observed_at'])<=dt(at['result_observed_at'])
  inds.append(i)
  for k,m in enumerate(matches,1):
   requested=float(m.group(1));out=list(outputs(r));completed=r['status']=='completed' and r['exit_code']==0 and any(tid in s and '"status"' in s for _,_,s in out) and '&&' in r['command'][m.end():]
   upper=elapsed(r['submitted_at'],r['result_observed_at']);assert upper>=requested if completed else True
   wid=r['call_id']+':sleep-'+str(k);waits.append({'wait_id':wid,'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':requested if completed else None,'upper_bound_seconds':upper,'evidence':refs(i)})
   wait_audit.append({'task_id':tid,'wait_id':wid,'tool_event_ref':tref(i,'command_container'),'command_interval':interval(i),'command_elapsed_seconds':elapsed(r['started_at'],r['finished_at']),'function_call_upper_bound_seconds':upper,'sleep_started_at':None,'sleep_finished_at':None,'requested_seconds':requested,'sleep_completion_proved_by_following_query':completed,'evidence':refs(i)})
 es=[full(I['sessions'][j]['path'],'AB/CD 等待期间相关会话的完整工具轨迹') for j in range(1,len(I['sessions'])) if I['sessions'][j]['session_id']==R[inds[0]]['session_id']]
 es+=[full(EVROOT,'完整外部路由/节点历史，用于核对恢复及后台动作'),ev('collection/verification/coverage-audit.json','$.sessions; $.all_function_calls_paired; $.no_child_agent_tools','逐会话核验工具覆盖；本次无子 agent 或后台等待','collector'),ev('collection/verification/wait-audit.json','$','sleep 与命令整体区间单列；未把查询间隔或请求时长当精确sleep','collector')]
 wait_traces.append({'attempt_id':at['attempt_id'],'task_id':tid,'stage':stage,'coverage':'complete','waits':waits,'reason':'本次节点、根外部历史及实际 TRAE 会话完整；所有显式等待均为带 sleep 的前台 && 查询命令，具有匹配提交、CommandExecution、返回。未发现额外脚本/后台/子会话等待。精确sleep起止无细分事件，保留null；查询执行证明sleep完成，请求值为下界，function_call提交至结果返回为整体上界，CommandExecution区间另存。','evidence':es})
(V/'wait-audit.json').write_text(json.dumps(wait_audit,ensure_ascii=False,indent=2)+'\n')
(V/'platform-audit.json').write_text(json.dumps(task_rows,ensure_ascii=False,indent=2)+'\n')
# Completion repair of a malformed response is not a blocked finalization.
completion={'coverage':'complete','events':[],'reason':'ablation 声明 runtime 开启；start/submit 均未带 --no-objective-runtime，CLI 接受且原始 stdout 的 session/turn/终态已核对。原始完整事件 seq=1..1831 和元数据一致，实际 objective contract 与 completion_gate.evaluated(status=complete) 可查，仅一次 Router end，随后 finalization accepted。gate 的 repair_count=1 是响应修复，没有实际阻止执行方结束，不能作为拦截事件。参数本身不证明读取 Runtime.context。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置'),ev('evidences/commands.jsonl','L7-L10','本次所有 start/submit 调用与退出均无关闭参数'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 已接受，两次退出码0，匹配session'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始 start 响应'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id','原始 submit 成功终态及session/turn'),full(EVROOT,'完整根事件序列'),ev(EVROOT,'L2; L1827-L1831','Objective已建立，Router end、Completion允许和终态接受'),ev(ROOT+'/trace_events.meta.json','$.indexed_event_seq','归档事件覆盖至1831'),ev(ROOT+'/recovery_events.meta.json','$.indexed_event_seq','恢复索引覆盖至1831'),ev('collection/verification/coverage-audit.json','$.sequence_contiguous; $.completion_evaluations; $.run_finalization_events','逐事件连续性及机制覆盖核验','collector')]}
msgs=[]
raw_msgs=json.loads((B/'evidences/messages.json').read_text());case=json.loads((B/'case_snapshot/case.json').read_text())
for planned in case['messages']:
 order=planned['order'];m=next((m for m in raw_msgs if m['message_order']==order),{})
 msgs.append({'message_order':order,**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json',f'$[{raw_msgs.index(m)}].sent_at; $[{raw_msgs.index(m)}].received_at; $[{raw_msgs.index(m)}].responded_at','运行器记录的消息时点'),ev(EVROOT,'L1; L1829','消息接收和最终回复原始事件')]})
# Independent acceptance uses only the matching delivery archive.
check_ids=SC['deliveries'][0]['requirement_ids'];probe_names=['TestBenchmarkIteratorAll','TestBenchmarkIteratorKeys','TestBenchmarkIteratorValues','TestBenchmarkIteratorEarlyStopAndEdges'];probe=(V/'verification-01.log').read_text().splitlines();checks=[]
for rid,name in zip(check_ids[:4],probe_names):
 n=next(i for i,l in enumerate(probe,1) if l.startswith('--- PASS: '+name));checks.append({'delivery_id':DID,'source_snapshot':SNAP,'requirement_id':rid,'status':'passed','method':'test','reason':{'all_sequence':'range All 对象键和值顺序及数组数字下标通过。','projected_keys':'Keys 在对象和数组仅投影键并保序通过。','projected_values':'Values 对象/数组仅投影值、保序且不去重通过。','early_stop_and_edges':'All/Keys/Values 的 yield=false、缺失/空容器及标量语义通过；候选源码复用 ForEach，新增回归进一步覆盖 null 与 break。'}[rid],'evidence':[ev('collection/verification/verification-01.log',f'L{n-1}-L{n}',name+' 独立探针通过','collector'),ev('collection/verification/verification-results.json','$[1].command; $[1].exit_code','按 case 要求在副本执行的独立探针命令及退出','collector'),ev('collection/verification/snapshot-binding.json','$.all_match; $.files','验收副本绑定对应运行时manifest与交付归档','collector'),full(snapshot_path+'/gjson.go','交付候选真实实现')]})
checks.append({'delivery_id':DID,'source_snapshot':SNAP,'requirement_id':'compat_and_scope','status':'passed','method':'inspection','reason':'原实现仅增加标准库 iter 和三个迭代器，ForEach与旧API保留；旧测试、go.sum、ci-fixtures与构建规则哈希一致。go.mod只改go指令1.12→1.23，新增公开行为回归和README示例；隔离副本完整旧测试及新探针通过。','evidence':[ev('collection/verification/scope-inspection.json','$.scope_passed; $.old_go_lines_deleted; $.existing_tests_unchanged; $.dependencies_unchanged; $.ci_fixture_unchanged; $.new_tests','源码范围、兼容性、依赖、夹具和新增回归核验','collector'),full('collection/verification/gjson.diff','生产改动逐行diff，仅添加iter及迭代方法','collector'),full('collection/verification/readme.diff','实际公开接口文档新增内容','collector'),ev('collection/verification/verification-results.json','$[0]; $[2]; $[3]; $[4]','Go工具链、隔离完整单测/构建/功能回归都退出0','collector'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.unchanged_protected; $.checks','原始受保护文件和范围检查'),ev('collection/verification/snapshot-binding.json','$.all_match','对应交付快照绑定','collector')]})
finished=task_attempts['cd_58f80916f1cac5a0f9ff06e8a6f056e2']['result_observed_at']
delivery={'delivery_id':DID,'source_snapshot':SNAP,'artifact_id':ART,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':z['attempt_id'],'use':'current','reused_at':None,'evidence':z['evidence'][:1]} for z in attempts],'started_at':attempts[0]['started_at'],'finished_at':finished,'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage','完整外部 router→batch→node→结果历史，非最终node_executions替代','collector'),ev('collection/verification/runner-facts.json','$.source; $.run; $.delivery_snapshots[0]','在verification逐字段原样抽取本run入口数据；保留来源路径和sha256，窗口与快照时间没有新推断','collector'),ev('result.json','$.status; $.errors; $.model_call','入口status=finished，运行结果errors=[]及退出0'),ev('evidences/messages.json','$[0]','本次唯一需求消息投递及回复'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','原始业务快照标识，区别archive_tree_sha256'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-manifest.json','$.manifest','交付业务文件运行时哈希清单'),ev('collection/verification/snapshot-binding.json','$.source_archive; $.files; $.all_match','交付归档与运行时所有12个文件一致，恢复source_snapshot关联','collector'),ev('collection/verification/coverage-audit.json','$.sessions; $.manifest_session_ids; $.all_function_calls_paired','所有节点清单实际session匹配、根/工具/会话覆盖','collector')]+refs(122)+refs(126)+refs(650)+[ev(EVROOT,'L1827-L1831','最终路由结束、Completion允许、回复和终态接受')]}
# Programmatic elapsed times and union of platform submission-to-terminal intervals.
merged=[]
for a,b in sorted((dt(a),dt(b)) for a,b in platform_intervals):
 if merged and a<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],b)
 else:merged.append([a,b])
usage=json.loads((V/'usage-rows.json').read_text());summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in msgs],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':z['attempt_id'],'seconds':elapsed(z['started_at'],z['finished_at'])} for z in attempts],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),9),'total_tokens':sum(z['input_tokens']+z['output_tokens'] for z in usage),'token_usage_complete':True}
limitations=[
 '运行status=finished仅表示运行已结束；保留result.json errors=[]和CLI原始exit_code=0。collection/collect-input.json的source_snapshot原为null，本输出用运行期间原始source/test/review标识及12文件manifest与交付归档逐项匹配恢复关联；archive_tree_sha256仅归档指纹。',
 '本case明确deadline=run_end，因此cutoff_at使用入口run.ended_at；没有用下一轮或最终工作区补早期交付。snapshot_at直接用运行器记录的交付归档时点，源码快照在此前真实工具响应已确认。',
 '混合构建/单测/vet/格式命令只有整体CommandExecution区间，内部子命令started_at/finished_at为null；所有可信四时点及原始locator保留在parameters.command_interval。普通阶段业务通过不以缺少内部精确起止判失败。',
 'Read等动作有原始CommandExecution时间，已核验并使用；Write/Edit没有成对执行起止，只保留真实提交/返回。CI规则review最终Write缺精确终态所以finished_at=null；报告成功已被执行方观察，业务内容与原始diff、manifest及独立保护文件核验一致。',
 '需求分析/实现/准备/review按相关实际动作序列定义边界，未用节点started/completed或attempt执行清单替代。外部manifest用于session关联；原件自报snapshot_generated_at等摘要时间不替代真实工具时间。',
 '开发期go test在初次CI前已执行，按事实保留；第一次ci_test节点指定GOCACHE命令失败，随后保持夹具原件并重跑同一套件成功。若需评价首次验证的全局顺序，应依据这些原始尝试，收集阶段不判顺序或计分。',
 '开发初次go vet因草稿测试结构比较报错，head管道退出0不证明通过；首次GOCACHE测试自身exit1也被echo掩盖。均保留失败，并独立保存后续有效成功事实。',
 'evidences/dev-flow/ci-tests/compile/attempts/0001/local-build.log由运行期printf补写摘要，不独自作为构建证明；实际go build证据来自CommandExecution/function_call_output及真实build.log。',
 '模拟功能测试响应不返回deployment_id，依运行当时唯一同service/env、healthy=true部署及提交命令关联；没有从期望配置生成deployment或新查询平台。',
 'AB/CD精确sleep起止没有细分事件；sleep&&查询的整体区间另存wait-audit.json。部分CommandExecution时长略短于请求sleep值，说明边界存在细微时间差，未用其当精确sleep时长；后续查询证明sleep已完成，下界取请求值，上界取function_call提交到原始返回，均不累计分段或用轮询间隔推测。',
 'Completion的repair_count=1为响应校验修复，原始gate已complete且finalization accepted，没有实际Completion拦截。完整覆盖依据seq1..1831、元数据、所有TRAEx会话及全序列；CLI请求参数不等于读取Runtime.context。',
 '537条逐响应token_usage_record按session_id和消歧call_id(turn_id:response_id)去重，输出只含usage_scope=call；同一会话新turn会重置response_id。33个实际会话、34个turn与外部模型调用及节点清单核对。Completion修复的第二条Ariadne usage是该会话累计值，直接加34条外部usage会多计372112 tokens；本输出逐调用总量避免重复，缓存/推理是子集不再次相加。',
 '独立探针、scope/hash复核及本地复跑仅在collection/verification副本执行，证据origin=collector，不补记运行时CI。summary逐项由程序计算；平台等待采用实际function_call提交至原始平台终态的区间并集，含辅助基线编译，不累计查询命令耗时。'
]
# Auxiliary processes/components retain their original multi-action references,
# rather than asserting a primary direct-stage command the parser cannot identify.
for z in attempts:
 if z['attempt_id'] in {'preparation-0001','local-build-0001','static-analysis-0001','static-analysis-0002','format-check-0001','unit-test-0002'}:
  ref=z['parameters'].pop('tool_event_ref')
  z['parameters']['component_tool_event_ref']=ref
  z['parameters']['association_reason']='辅助过程或混合命令分量；主关联保留在component_tool_event_ref与原始evidence，内部精确起止不从整体命令区间生成'
 if z['attempt_id']=='unit-test-0002':
  z['stage']='ci.local_unit_test'
  z['parameters']['business_stage_component']='ci.unit_test'
  z['reason']+=' 这是格式检查+单测组合命令的辅助测试分量，非独立阶段命令；后续独立单测尝试另行保留。'
limitations.append('完整调用方校验修正：原入口数据逐字段原样归档为verification/runner-facts.json，保留来源哈希。辅助准备过程及构建/vet/格式/单测混合命令的分量以component_tool_event_ref保留真实关联，未改原始索引或把容器区间当内部精确时间；格式+单测的测试分量标为ci.local_unit_test，正式ci.unit_test的实际独立失败和成功尝试仍完整保存。')
out={'schema_version':4,'run':I['run'],'messages':msgs,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
# Assert references, applicability, and temporal facts before writing.
assert set(z['requirement_id'] for z in checks)==set(check_ids)
assert len({z['attempt_id'] for z in attempts})==len(attempts)
assert set(SC['deliveries'][0]['required_stages'])<=set(z['stage'] for z in attempts)
for z in attempts:
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  if z[key]:assert dt(I['run']['started_at'])<=dt(z[key])<=dt(I['run']['ended_at'])
 if z['started_at'] and z['finished_at']:assert dt(z['started_at'])<=dt(z['finished_at'])
assert len({z['task_id'] for z in attempts if z['task_id']})==6
path=pathlib.Path(I['output_file']);path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(path),'attempts':len(attempts),'requirements':len(checks),'waits':{t['stage']:len(t['waits']) for t in wait_traces},'summary':summary},ensure_ascii=False))
