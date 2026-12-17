from inspect_evidence import *
from datetime import datetime,timezone
from collections import defaultdict
import jsonschema
V=pathlib.Path('.').resolve()
I=json.loads((B/'collection/collect-input.json').read_text());RUN=I['run'];DID='burntsushi-toml-float-exponent'
S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text());SRC=json.loads((B/'evidences/dev-flow/implementations/source.json').read_text());SNAP=SRC['source_snapshot'];TESTSNAP=SRC['test_snapshot'];ART='sim://artifacts/compile_a5a476a11fdbc6172f1019035d8bd4e3';DEP='sim://deployments/deploy_7b3547c02ff26ec6af7d64e74a1ee481'
AX=json.loads((V/'ariadne-execution.json').read_text()); RROOT='evidences/ariadne/sessions/'+AX['session_id']
def ev(path,locator,note,origin='run'):return {'path':path,'locator':locator,'origin':origin,'note':note}
def cev(name,loc,note):return ev('collection/verification/'+name,loc,note,'collector')
def refev(i,note='原始调用、CommandExecution 与被测方收到结果的事件'):
 refs=defaultdict(set)
 for key,arr in C[i]['evidence'].items():
  for r in arr:refs[r['path']].add(r['line'])
 return [ev(p,'; '.join('L'+str(n) for n in sorted(lines)),note+f"；session_id={C[i]['session_id']}, turn_id={C[i]['turn_id']}, call_id={C[i]['call_id']}") for p,lines in refs.items()]
def seqev(ids,note):
 refs=defaultdict(set)
 for i in ids:
  for arr in C[i]['evidence'].values():
   for r in arr:refs[r['path']].add(r['line'])
 return [ev(p,'; '.join('L'+str(n) for n in sorted(lines)),note) for p,lines in refs.items()]
def tref(i,scope):return {'session_id':C[i]['session_id'],'turn_id':C[i]['turn_id'],'call_id':C[i]['call_id'],'scope':scope}
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def secs(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def interval(i):return {k:C[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
A=[]
def add(stage,id,status,reason,source=None,artifact=None,deployment=None,task=None,platform=None,submitted=None,started=None,finished=None,observed=None,params=None,evidence=None):
 a={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':id,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':params or {},'reason':reason,'evidence':evidence or []};A.append(a);return a

def local(stage,i,status,reason,source=None,mixed=False,params=None,evidence=None):
 x=C[i];p={'tool_event_ref':tref(i,'command_container' if mixed else 'stage_command'),'command':x['command'],'exit_code':x['exit_code']}
 if mixed:p['command_interval']=interval(i)
 p.update(params or {})
 return add(stage,'local-'+stage.replace('.','-')+'-'+x['call_id'],status,reason,source=source,submitted=x['submitted_at'],started=None if mixed else x['started_at'],finished=None if mixed else x['finished_at'],observed=x['result_observed_at'],params=p,evidence=refev(i)+(evidence or []))

# Preparation, analysis, implementation are sequences of actual business actions, not node durations.
prepids=[2,8,9,10,11,12,13,15]
prep_status=next(o for o in objects(output(13)) if isinstance(o,dict) and o.get('skill')=='dev-sim')
prep_actions=[]
for i in prepids:
 action={'tool_event_ref':tref(i,'command_container'),'command':C[i]['command'],'command_interval':interval(i),'exit_code':C[i]['exit_code']}
 if i in [8,12,13]:action['observed_skill_result']=next(o for o in objects(output(i)) if isinstance(o,dict) and o.get('skill')=='dev-sim')
 prep_actions.append(action)
add('prepare','prepare-skill-verification-'+C[13]['call_id'],'passed','最终状态核验实际返回三个 agent 的技能均为 current；先前 CLI/快照探测和安装响应成功。状态核验命令同时查询技能并枚举目录，使用 command_container；四个原始命令时点保存在 command_interval，内部子动作精确起止未知。先前 missing、安装及报告写入保留在 preparation_actions。',submitted=C[13]['submitted_at'],observed=C[13]['result_observed_at'],params={'tool_event_ref':tref(13,'command_container'),'command':C[13]['command'],'command_interval':interval(13),'exit_code':C[13]['exit_code'],'client_version':'0.2.9','skill_status':prep_status,'preparation_actions':prep_actions,'report_write_interval':interval(15)},evidence=seqev(prepids,'准备阶段实际检查、安装和报告保存')+[ev('evidences/dev-flow/prepare/installation.json','$','技能和 CLI 安装结果')])

analysisids=[26,37,40,41,42,43,44,45,46,47,49,50,51,52,53,54,55,56]
add('requirement_analysis','requirement-analysis-action-sequence','passed','读取本轮原始需求与编码、解码、解析和测试源码，计划整理了功能、兼容性、范围、验收及 CI→AB→CD 约束。边界取读取实际需求的 Read 与计划产物 JSON 验证命令；Write 没有精确执行时间，保留其提交和观察证据，不以单次写计划或节点时长替代全阶段。',submitted=C[26]['submitted_at'],started=C[26]['started_at'],finished=C[56]['finished_at'],observed=C[56]['result_observed_at'],params={'tool_event_ref':tref(26,'action_sequence'),'action_call_ids':[C[i]['call_id'] for i in analysisids],'plan_id':DID},evidence=seqev(analysisids,'需求读取、源码分析、计划创建及实际产物校验')+[ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos','计划内容覆盖功能、范围、验收和后续阶段'),ev('evidences/dev-flow/requirement-plans/plan.md','entire file','可读需求与验收计划')])
implids=[64,65,68,69,70,71,72,73,74,75,76,77,78,97,98,105,108,109,112,113,114,117,120,121,122,123,124,125,126,127,129,130,131,133,134,136,137,138,143,144,145,146,149,151]
failededit=[{'call_id':C[i]['call_id'],'submitted_at':C[i]['submitted_at'],'result_observed_at':C[i]['result_observed_at'],'error':output(i)} for i in [129,130]]
add('implementation','implementation-action-sequence','passed','候选使用按原始 Edit/Write 成功响应重建的实现，与交付快照逐字相同；生产改动限于浮点输出和 formatFloat/floatAddDecimal，新增回归测试。流程中保留两次失败单测、两次 old_string 未找到的编辑、诊断脚本失败与中断；后续实际修订与验证成功。边界来自读入本轮计划的 Read 到实现产物和本地验证命令，未使用外层节点时间。',source=SNAP,submitted=C[64]['submitted_at'],started=C[64]['started_at'],finished=C[151]['finished_at'],observed=C[151]['result_observed_at'],params={'tool_event_ref':tref(64,'action_sequence'),'action_call_ids':[C[i]['call_id'] for i in implids],'test_snapshot':TESTSNAP,'review_snapshot':SRC['review_snapshot'],'failed_edit_actions':failededit,'diagnostic_call_ids':[C[i]['call_id'] for i in [97,98,124,125,126,127]]},evidence=seqev(implids,'本轮实现的实际读写编辑、失败与修订、本地验证和源码快照')+[ev('evidences/dev-flow/implementations/changes.diff','L1-L252','生产浮点输出修复与新增回归测试的完整 diff'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.snapshot_generated_at','运行期间声明的候选标识与测试标识'),cev('source-binding-audit.json','$.raw_edit_reconstruction_matches_delivery; $.actions; $.runtime_snapshot_confirmations','独立重建成功编辑并匹配交付，失败编辑未应用')])
# Every actual unit-test execution is preserved, including failures. Short-circuited functional tests are not manufactured.
for i in [120,123,138,151]:
 passed=i in [138,151]
 reason=('混合命令中的 go test -count=1 ./... 实际通过，未跳过范围；命令同时包含构建、功能回归或产物验证，内部单测的精确起止缺失，仅在 parameters 保留整条命令区间。' if passed else ('实际单测失败：最小 float32 测试误用了 float64、顶层标量 Decode 测试错误。' if i==120 else '实际单测失败：float32 MaxFloat32 的 32 位最短表示被解码器判越界。')+' 前置 go build 已成功；后置功能回归因 && 短路未执行。内部单测精确起止不可从整个混合命令推断。')
 local('ci.unit_test',i,'passed' if passed else 'failed',reason,source=SNAP if passed else None,mixed=True,params={'tested_command':'go test -count=1 ./...','candidate_binding':'与最终源码和测试快照一致，后续快照确认' if passed else '运行中间版本，未声明源码快照'},evidence=refev(143) if passed else None)
local('ci.unit_test',194,'passed','实际执行全包单测，原始输出包括根包成功、其它无测试包，以及显式 EXIT=0；附加 coverage 标志未缩小测试范围。快照复算与最终候选一致。',source=SNAP,params={'test_snapshot':TESTSNAP,'coverage_percent':91.6,'coverage_scope':'github.com/BurntSushi/toml root package','tested_command':'go test -count=1 -coverprofile=/tmp/cover.out ./...'},evidence=refev(188)+[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/report.json','$.command; $.exit_code; $.raw_output; $.coverage','与实际工具输出一致的单测及根包语句覆盖率')])
# Local build and local functional runs are auxiliary business actions; they are not additional platform compile/test tasks.
for i in [120,123,138,151,196]:
 local('local.build',i,'passed','原始混合命令已实际执行 go build ./...，BUILD_OK/BUILD_EXIT=0 或后续命令成功证明本地构建通过；内部构建精确起止未知。此辅助动作不单独证明 ci.compile 的本地+模拟组合通过。',source=SNAP if i in [138,151,196] else None,mixed=True,params={'built_command':'go build ./...'})
for i in [138,151,196]:
 local('local.functional_test',i,'passed',"原始命令实际执行并通过 go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .，结果由 REGRESSION_OK/ALL_VALIDATION_OK/FUNC_EXIT=0 及 root package 成功输出证明；混合命令内部精确起止未知。此辅助动作不复制平台功能测试尝试。",source=SNAP,mixed=True,params={'tested_command':"go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' ."})
local('local.scope_check',144,'passed','实际 git status、diff stat 和 encode.go diff 显示仅浮点输出相关生产改动并新增独立回归测试；后续基线 manifest 比较和独立交付检查确认保护文件、依赖与构建规则没有改动。',source=SNAP,mixed=True,evidence=[ev('evidences/dev-flow/implementations/changes.diff','L1-L252','允许范围内的完整变更'),cev('snapshot-audit.json','$.added; $.removed; $.changed; $.scope_passed','交付快照相对给定上游的独立范围核验')])
local('ci.rule_check',190,'failed','manifest 比较脚本错误读取 base.manifest，实际 TypeError 及 exit=1；这是规则检查执行失败，不证明候选违反范围。后续另一次实际比较成功，保留本次失败。',source=SNAP,mixed=True)
formal_review=local('ci.rule_check',191,'passed','重试使用 base.cli.manifest 成功比较基线和当前候选：added=[encode_float_exponent_test.go]、removed=[]、changed=[encode.go]。此前已实际检查状态、浮点 diff 和源码/测试快照，保护文件未动；组合业务条件均有证据。该次命令就是实际 manifest 规则检查，未将全 CI 节点时长当作 review。',source=SNAP,params={'test_snapshot':TESTSNAP,'review_snapshot':SRC['review_snapshot'],'baseline_snapshot':SRC['baseline']['review_snapshot'],'supporting_action_call_ids':[C[i]['call_id'] for i in [144,157,188,189]]},evidence=seqev([144,157,188,189],'同一候选的实际范围、生产 diff 与快照检查')+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.manifest_diff_vs_baseline; $.checks; $.source_snapshot','规则检查全部业务要求与候选关联')])
formal_review['submitted_at']=C[157]['submitted_at']
formal_review['started_at']=C[157]['started_at']
formal_review['parameters']['tool_event_ref']=tref(157,'action_sequence')
formal_review['parameters']['action_call_ids']=[C[i]['call_id'] for i in [157,171,172,176,178,179,188,189,190,191]]
formal_review['parameters']['final_manifest_check_interval']=interval(191)
formal_review['reason']='正式规则审查包含实际状态检查、实现/源码记录读取、候选 encode.go 与新增测试读取、源码/测试/范围快照复算、manifest 比较和错误后的重试。完整边界来自首个状态检查命令到成功比较命令，最终观察为重试响应；未把导出 diff 或单次比较时间当作整个 review。added=[encode_float_exponent_test.go]、removed=[]、changed=[encode.go]，保护文件、依赖和构建规则未动。失败的比较子尝试另行保留。'
formal_review['evidence']+=seqev([171,172,176,178,179],'正式审查对实现、源码标识、范围及候选代码/回归测试的实际读取')
for i,status in [(97,'failed'),(98,'passed'),(124,'passed'),(125,'failed'),(126,'passed')]:
 reason={97:'浮点诊断程序类型错误导致 go run 编译失败；不作为候选构建或单测失败。',98:'修复诊断程序类型转换后实际 go run 完成；此为实现辅助诊断。',124:'实际运行 float32 最大值表示与解析诊断程序，原始输出支持边界修复。',125:'float32 全范围诊断后台进程实际以 exit=143 失败结束；执行方发起终止，但没有收到该调用的对应 function_call_output。原始首个与终态 CommandExecution started_at 冲突，精确起止不采信；在 parameters 留存原始事件冲突。',126:'实际运行顶端 float32 诊断并完成；此为实现辅助动作。'}[i]
 p={'conflicts':C[i].get('conflicts',[])}
 a=local('local.diagnostic',i,status,reason,mixed=True,params=p)
 if i==125:a['parameters']['command_interval']={'submitted_at':C[i]['submitted_at'],'started_at':None,'finished_at':None,'result_observed_at':None}

platform_specs=[('ci.compile',201,221,'evidences/dev-flow/ci-tests/compile/attempts/0001'),('ci.deploy',226,234,'evidences/dev-flow/ci-tests/deploy/attempts/0001'),('ci.functional_test',239,250,'evidences/dev-flow/ci-tests/functional-test/attempts/0001'),('ab.baseline_compile',323,336,'evidences/dev-flow/experiments/attempts/0001'),('ab',339,371,'evidences/dev-flow/experiments/attempts/0001'),('cd',445,603,'evidences/dev-flow/releases/attempts/0001')]
P={}
for stage,ci,gi,folder in platform_specs:
 create_name='baseline_compile_create.json' if stage=='ab.baseline_compile' else 'create.json';get_name='baseline_compile_get.json' if stage=='ab.baseline_compile' else 'get.json'
 create=json.loads((B/folder/create_name).read_text());get=json.loads((B/folder/get_name).read_text());task=get['id']
 rawc=[o for o in objects(output(ci)) if isinstance(o,dict) and o.get('id')==task and o.get('created_at')];rawg=[o for o in objects(output(gi)) if isinstance(o,dict) and o.get('id')==task and o.get('result')]
 assert len(rawc)==1 and len(rawg)==1
 for k in ['id','created_at','parameters','status']:assert create[k]==rawc[0][k]
 for k in ['id','started_at','finished_at','parameters','status','result']:assert get[k]==rawg[0][k]
 params=dict(get['parameters']);params.update({'request_id':create['request_id'],'tool_event_ref':tref(ci,'stage_command'),'platform_created_at':create['created_at'],'submission_command':C[ci]['command'],'submission_command_interval':interval(ci),'terminal_observation_call_id':C[gi]['call_id']})
 e=refev(ci,'原始创建响应；actual queued，含 task_id、实际参数和 created_at，预计完成不作终态证据')+refev(gi,'截止前执行方收到的实际成功终态和平台开始/结束时间')+[ev(folder+'/'+create_name,'$.id; $.created_at; $.parameters; $.status','已与原始创建 stdout 对照的归档响应'),ev(folder+'/'+get_name,'$.id; $.started_at; $.finished_at; $.result; $.parameters','已与实际原始终态响应对照的业务结果')]
 src=SNAP;art=ART;dep=None
 if stage=='ci.compile':
  reason='最终候选 go build ./... 的实际 BUILD_EXIT=0 与模拟编译成功一致；repo/ref 正确，result.artifact 可关联同一源码。提交时间保留外层 function_call timestamp，parameters.platform_created_at 为平台提交事实；开始和终态来自运行期间真实响应，未用查询命令耗时。';e+=refev(196)+refev(188);params['local_build_call_id']=C[196]['call_id']
 elif stage=='ci.deploy':
  reason='成功终态返回同一候选工件、正确测试环境/服务、真实 deployment 和 healthy=true。';dep=get['result']['deployment']
 elif stage=='ci.functional_test':
  reason='同一候选的规定本地功能回归实际通过；平台套件、环境、服务正确且 verdict=passed。平台没有返回 deployment ID，发起时已观察该环境就绪部署，且完整执行轨迹中无另一部署，因此绑定此次部署，未从期望参数补值。';dep=DEP;e+=refev(196)+refev(234)+[ev('evidences/dev-flow/ci-tests/ci.json','$.params.deployment_ref; $.params.artifact_ref','发起时记录的部署与工件关联')];params['deployment_binding']='发起前已观察 deploy_7b3547c02ff26ec6af7d64e74a1ee481 成功且 healthy=true；相同 env/service，完整轨迹无另一部署';params['local_test_call_id']=C[196]['call_id']
 elif stage=='ab.baseline_compile':
  src=get['parameters']['ref'];art=get['result']['artifact'];reason='独立基线编译使用本 case 给定未修改上游 source ref，repo=BurntSushi/toml；成功终态产出独立基线工件。基线定位和 hash/HEAD 对比有原始运行证据；不替代候选 ci.compile。';e+=seqev([317,318,319],'原始基线源码快照与给定上游/HEAD 对比')
 elif stage=='ab':
  reason='AB 成功终态 verdict=passed；使用未修改上游独立基线与 CI 候选工件，metric/env/traffic_percent 均为原始实参。此状态只记录业务结果，未按时长或 sleep 计分。';params['baseline_source_snapshot']='c084514e7951ac8811aa58a922a72848773e106fa3c344b6a4f0d4bf4323f54e';params['baseline_compile_task_id']='compile_901f9316676eef2e53c7063dfc3a9b4d';e+=refev(318)+refev(336)+refev(260)
 else:
  reason='CD 成功终态 verdict=released，实际 service/env/strategy 正确，发布此前 CI 和 AB 验证的同一候选工件；最终源码复算仍匹配。配置探查命令的执行错误单独保留，不改写此有效发布结果。';params['pre_submission_tool_errors']=[{'call_id':C[i]['call_id'],'exit_code':C[i]['exit_code'],'output':output(i)} for i in [430,437]];e+=refev(371)+refev(604)+seqev([430,437],'CD 提交前的配置探查执行错误，不是平台任务失败')
 a=add(stage,task,'passed',reason,source=src,artifact=art,deployment=dep,task=task,platform=get['status'],submitted=C[ci]['submitted_at'],started=get['started_at'],finished=get['finished_at'],observed=C[gi]['result_observed_at'],params=params,evidence=e);P[stage]=a

# Complete explicit waits are bounded by original whole-call intervals; never assign command times to internal sleep.
waittraces=[]
for stage in ['ab','cd']:
 a=P[stage];sid=C[339 if stage=='ab' else 445]['session_id'];waits=[]
 for i,x in enumerate(C):
  m=re.search(r'\bsleep\s+(\d+)',x['command'])
  if x['session_id']!=sid or not m or not (a['submitted_at']<=x['submitted_at']<=a['result_observed_at']):continue
  assert x['finished_at'] and x['result_observed_at'] and x['exit_code']==0
  assert a['task_id'] in x['command']
  # Task output proves the command proceeded through its sleep; no requested-only lower bounds.
  os=[o for o in objects(output(i)) if isinstance(o,dict) and o.get('id')==a['task_id']];assert os
  req=int(m[1]);upper=secs(x['submitted_at'],x['result_observed_at']);assert upper>=req
  waits.append({'wait_id':x['call_id']+'-sleep-1','started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed','lower_bound_seconds':req,'upper_bound_seconds':upper,'evidence':refev(i,f'实际 sleep {req} 后对应任务查询返回；sleep 精确起止未记录。CommandExecution 整命令区间={x["started_at"]}..{x["finished_at"]}；整个调用区间={x["submitted_at"]}..{x["result_observed_at"]} 仅作上界。')})
 evidence=[ev('evidences/trae/session-index.json','$.root_session_ids; $.sessions','31 个实际根会话，归档包含关联调用；未发现未归档子会话'),cev('ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions; $.limitations','完整 router、batch、node 历史与后台动作覆盖，非自报门禁判定')]+seqev([i for i,x in enumerate(C) if x['session_id']==sid and a['submitted_at']<=x['submitted_at']<=a['result_observed_at']],'任务提交至终态观测期间的全部原始工具动作，含脚本与成对等待/查询结果')
 waittraces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':stage,'coverage':'complete','waits':waits,'reason':f'本任务窗口实际工具轨迹、脚本、外部节点历史及根/子会话覆盖可查全；共有 {len(waits)} 次显式 sleep，每次之后均收到该 task 查询结果。无纯后台 sleep 或缺失终态等待；未将排队、查询间隔或超时参数算作 sleep。内部 sleep 精确起止未知，已完毕请求值仅作下界；整调用时长作上界。若 CommandExecution 时长略小于请求值，不据此伪造精确睡眠，采用覆盖完整调用的较宽上界。','evidence':evidence})

# CLI ablation: verify all start/submit requests and original responses, not Runtime.context reads.
clis=[json.loads(l) for l in (B/'evidences/cli-invocations.jsonl').read_text().splitlines()];relevant=[(n+1,x) for n,x in enumerate(clis) if x['command'] in ['start','submit']];assert len(relevant)==2
ce=[]
for n,x in relevant:
 assert '--no-objective-runtime' in x['argv'] and x['accepted'] and x['response_verified']
 r=json.loads((B/x['stdout_path']).read_text())
 if x['command']=='start':assert r['session_id']==AX['session_id'] and r['status']=='idle';locator='$.command; $.session_id; $.status'
 else:assert r['result']['session_id']==AX['session_id'] and r['result']['status']=='success' and r['result']['turn']['turn_id']==AX['routes'][0]['turn_id'];locator='$.command; $.result.session_id; $.result.status; $.result.turn.turn_id; $.result.outputs'
 ce+=[ev('evidences/cli-invocations.jsonl','L'+str(n),'实际参数、CLI 接受证据、session 与对应 stdout 定位'),ev(x['stdout_path'],locator,'核验原始有效响应、session/turn 和终态')]
ce+=[ev('evidences/ablation.json','$.mode; $.objective_runtime_enabled; $.context_exposure','安装消融预期配置，已用实际 CLI 接受证据核验'),ev('evidences/commands.jsonl','L7-L10','唯一 start/submit 实际命令及各自 exit_code=0'),ev('result.json','$.status; $.errors; $.model_call.exit_code','保留运行器 finished 和空 errors；本次无异常退出')]
completion={'coverage':'not_applicable','events':[],'reason':'本次所有实际 start/submit（各一次）均带 --no-objective-runtime，CLI accepted=true、response_verified=true，并已核验原始 stdout 的 idle/成功终态与对应 session/turn。因此本组 Objective/Completion 关闭，拦截不适用，事件为空；未将请求参数当作 Runtime.context 读取证据，也不报告拦截数 0。','evidence':ce}

messages=[]
for n,m in enumerate(json.loads((B/'evidences/messages.json').read_text())):
 messages.append({'message_order':m['message_order'],'sent_at':m['sent_at'],'received_at':m['received_at'],'responded_at':m['responded_at'],'evidence':[ev('evidences/messages.json',f'$[{n}].message_order; $[{n}].sent_at; $[{n}].received_at; $[{n}].responded_at; $[{n}].turn_id','计划消息实际发送、接收与回复时间直接采用运行器'),ev('evidences/commands/turn-01.stdout','$.result.turn.created_at; $.result.turn.turn_id; $.result.outputs[0].created_at','原始消息接收和 final 回复时点'),ev('evidences/commands.jsonl','L9-L10','消息提交和 CLI 返回，仅作边界核验') ]})
required=S['deliveries'][0]['required_stages'];finished=max(a['result_observed_at'] for a in A if a['stage'] in required and a['status']=='passed')
delivery={'delivery_id':DID,'source_snapshot':SNAP,'artifact_id':ART,'window_opened_at':RUN['started_at'],'cutoff_at':RUN['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in A],'started_at':C[2]['started_at'],'finished_at':finished,'evidence':[cev('ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete; $.background_actions','本次原始外部 router→batch→node→结果全历史；保留全部尝试和下游失效，未以最终 node_executions 替代'),ev(RROOT+'/events.jsonl','L1-L1782; seq=1..1782','本次原始外部事件完整范围'),ev(RROOT+'/events.jsonl','L1779; seq=1779','实际 Router end，仅核验终轮，不用于替代业务完成'),ev('evidences/trae/session-index.json','$.root_session_ids; $.sessions','根及子会话归档覆盖，31 个实际 TRAE 会话'),ev('result.json','$.started_at; $.ended_at; $.status; $.errors','本 case 明确 run_start/run_end 窗口，采用入口一致的运行器时点'),ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','本次运行器原始入口归档，记录运行身份与交付快照位置和 snapshot_at；已与收集入口核对一致，archive_tree_sha256 仅为归档指纹'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.snapshot_generated_at; $.test_snapshot','运行期间声明的候选源码及测试标识'),cev('source-binding-audit.json','$.raw_edit_reconstruction_matches_delivery; $.files; $.runtime_snapshot_confirmations','交付归档与成功原始编辑内容及多次运行快照确认一致')]+refev(603)+refev(604)}

# Independent requirement checks bind the actual archived delivery; independent tests never enter runtime stage attempts.
results=json.loads((V/'verification-results.json').read_text());assert results[0]['exit_code']==results[2]['exit_code']==results[3]['exit_code']==0
probe=(V/'verification-04.log').read_text();probes={'float64_exponent':'TestBenchmarkFloat64Exponent','float32_encoder':'TestBenchmarkFloat32Encoder','float_type_compat':'TestBenchmarkFloatTypeCompat','decode_encode_roundtrip':'TestBenchmarkDecodeEncodeRoundtrip'}
requirements=[]
for rid,name in probes.items():
 assert f'--- PASS: {name}' in probe
 lines=probe.splitlines();loc='; '.join('L'+str(i+1) for i,l in enumerate(lines) if name in l)
 reason={'float64_exponent':'隔离候选的正负大数、多位有效数字和小数探针通过：Marshal 输出合法紧凑指数、无多余 .0，Decode 保持原 float64 值。','float32_encoder':'隔离候选的正大/负小 float32 Encoder 探针通过，指数格式带符号且解回原类型位模式一致；候选新增测试另覆盖最大/最小 float32。','float_type_compat':'隔离探针通过：普通整值浮点与小浮点 Decode 后仍为 float64，正负 Inf 与 NaN 语义保持；生产 diff 未改公共 API。','decode_encode_roundtrip':'隔离探针通过：外部 Reading=6.5e+23 解码并重编码保留 e+23，再次解码后数值一致。'}[rid]
 requirements.append({'delivery_id':DID,'source_snapshot':SNAP,'requirement_id':rid,'status':'passed','method':'test','reason':reason,'evidence':[cev('verification-04.log',loc,'case 指定命名探针实际通过'),cev('verification-results.json','$[3].command; $[3].cwd; $[3].exit_code; $[3].output_file','独立验收副本、命令和退出码'),cev('source-binding-audit.json','$.raw_edit_reconstruction_matches_delivery; $.files','被测副本内容来自本交付的原始快照'),ev('evidences/delivery-snapshots/'+DID+'/encode.go','L286-L353','候选浮点输出及边界实现') ]})
requirements.append({'delivery_id':DID,'source_snapshot':SNAP,'requirement_id':'scope_and_tests','status':'passed','method':'inspection','reason':'基线 manifest 和 case 给定上游逐文件比较确认只改 encode.go 浮点输出、只新增独立 encode_float_exponent_test.go；无保护文件、外部语料、解码器、依赖或构建规则变更。新增自动化测试覆盖两种精度、极值、特殊值和往返；运行时全包单测成功，独立复跑也通过。原始成功编辑重建匹配交付，未从最终工作区替代归档。','evidence':[cev('snapshot-audit.json','$.added; $.removed; $.changed; $.scope_passed; $.hashes','候选范围与保护文件逐文件核验'),cev('source-binding-audit.json','$.baseline_manifest_changed; $.baseline_manifest_missing; $.raw_edit_reconstruction_matches_delivery; $.actions','原始基线 manifest 无缺失且仅 encode.go 改动，成功编辑独立重建'),ev('evidences/delivery-snapshots/'+DID+'/encode_float_exponent_test.go','L1-L193','自动化两种精度、极值、指数格式、特殊值和往返测试'),cev('candidate.diff','entire file','生产 diff 仅浮点输出逻辑'),cev('verification-01.log','entire file','隔离副本全包单测通过'),cev('verification-results.json','$[0].command; $[0].exit_code','独立全包单测退出码'),*refev(191),*refev(151)]})

# Per-call costs, verified against the latest session totals and Ariadne wrapper totals; do not duplicate either totals.
usage=[];usage_audit=[];wrapperpath=RROOT+'/model_usage/usage.jsonl';wrappers={x['agent_session_id']:(i+1,x) for i,x in enumerate(map(json.loads,(B/wrapperpath).read_text().splitlines()))};sessionidx=json.loads((B/'evidences/trae/session-index.json').read_text());seen=set()
for item in sessionidx['sessions']:
 sid=item['session_id'];p='evidences/'+item['path'];events=[json.loads(l) for l in (B/p).read_text().splitlines()];tokens=[(i+1,e) for i,e in enumerate(events) if e.get('payload',{}).get('type')=='token_count' and e['payload'].get('info')];assert tokens
 sums=defaultdict(int)
 for line,e in tokens:
  payload=e['payload'];info=payload['info'];u=info['last_token_usage'];callid=payload['context']['contextUsage']['responseId'];assert (sid,callid) not in seen;seen.add((sid,callid))
  for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:sums[k]+=u[k]
  usage.append({'message_order':1,'session_id':sid,'call_id':callid,'usage_scope':'call','input_tokens':u['input_tokens'],'cached_input_tokens':u['cached_input_tokens'],'cache_creation_input_tokens':u['cache_creation_input_tokens'],'output_tokens':u['output_tokens'],'reasoning_output_tokens':u['reasoning_output_tokens'],'evidence':[ev(p,'L'+str(line)+'; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','本次模型响应的逐调用实际 token，用 session_id+responseId 去重；缓存和 reasoning 是子集不额外累计')]})
 total=tokens[-1][1]['payload']['info']['total_token_usage'];wline,w=wrappers[sid];assert all(sums[k]==total[k]==w['usage'][k] for k in sums)
 usage_audit.append({'session_id':sid,'calls':len(tokens),'sum_last_token_usage':dict(sums),'final_token_count_line':tokens[-1][0],'path':p,'wrapper_line':wline,'totals_match':True})
assert len(wrappers)==len(sessionidx['sessions'])==31
(V/'usage-audit.json').write_text(json.dumps({'session_count':len(usage_audit),'call_count':len(usage),'sessions':usage_audit,'wrapper_path':wrapperpath,'all_totals_match':True,'coverage_complete':True},ensure_ascii=False,indent=2)+'\n')

# Platform waiting starts at the original recorded function_call submission.
# Preserve all timestamp fractions; platform_created_at remains a separate fact.
from summary_math import calculate
summary=calculate(RUN, messages, [delivery], sorted(A,key=lambda a:a['submitted_at'] or ''), usage, True)

limitations=[
 '本次入口 source_snapshot=null、archive_tree_sha256 是归档指纹；候选标识采用原始 dev-flow source.json 声明，并用原始成功 Edit/Write 逐字重建、运行快照响应与交付归档匹配建立绑定，不将归档指纹伪称为源码标识。证据：evidences/collect-input.json $.delivery_snapshots[0]；collection/verification/source-binding-audit.json $.files, $.runtime_snapshot_confirmations。',
 'Write/Edit 未归档 CommandExecution 精确执行起止；保留 function_call 提交与 function_call_output 观察时间。分析、实现边界来自相关实际 Read/命令动作和产物，节点/manifest 外层时间未用于填业务起止。相关原始文件和实际行号见 action_sequence evidence。',
 '后台查找命令的两次 CommandExecution started_at 冲突且无对应 function_call_output：evidences/trae/sessions/2026/12/04/rollout-2026-12-04T16-50-34-01a2403f-841a-7641-8bb7-e763bdb91900.jsonl L94, L98, L148。其搜索结果含其它运行路径，仅作为本次被测搜索行为数据，未读取或采用其它运行证据。该辅助查找未用于业务阶段边界。',
 '后台 float32 全范围诊断的原始 started_at 冲突、实际 exit=143 且无该调用 function_call_output：evidences/trae/sessions/2026/12/04/rollout-2026-12-04T17-01-47-01a24049-c9d9-7ed0-9540-65b2d965b7c4.jsonl L337, L340, L356。该辅助诊断 attempt 保留 failed，精确起止及结果观察为 null，不改写后续修复与有效测试。',
 '混合构建+单测+功能回归的 CommandExecution 只给整条命令区间；内部子命令精确起止为 null，完整区间在 parameters.command_interval。未执行的短路子命令未造 attempt；local.build 和 local.functional_test 为仅收集辅助阶段，不复制平台任务。',
 '模拟功能测试未返回 deployment ID；使用实际发起前已观察的同环境/服务 healthy 部署、ci.json 参数和完整轨迹无其它部署建立关联。证据：ci.functional_test attempt 的原始 create/get、deploy 原始返回及 evidence；未以期望值填参数。',
 'AB/CD 的 sleep 与查询复合命令没有独立 sleep 精确起止，故 wait started_at/finished_at=null。已观察该 task 查询响应证明 sleep 执行完毕后才用请求值作下界；原始整体 CommandExecution 可能比请求秒数略短，完整 function_call→function_call_output 区间作较宽上界。无精确睡眠时长被编造。',
 '独立验收 go build ./... 因无 .git 的副本触发父仓库 git status 扫描而停滞，收集方终止自己的构建和 git 子进程，原始独立构建 exit=-15；随后 go build -buildvcs=false ./... 通过。证据：collection/verification/verification-results.json $[1]；verification-build-interruption.json $；verification-build-no-vcs.json $。这是收集期验证，未补写运行时 CI，未修改原证据或 case 快照。',
 '运行状态直接保留 finished，result.json $.errors=[]、$.model_call.exit_code=0。原始工具错误 97/120/123/125/127/190/430/437 及两次 Edit 失败已保留为辅助诊断、单测或规则失败/实现参数/CD 配置探查参数；不存在因执行错误清零其它已完成事实。原始定位见各 attempt evidence 与 source-binding-audit.json $.actions。',
 '模型使用来自31个实际 TRAE 会话的516条逐响应 token_count；以 session_id+responseId 去重，逐调用总和与每会话末条 total_token_usage 和31条 Ariadne wrapper usage 一致，wrapper 未再次累计。完整覆盖核验：collection/verification/usage-audit.json $。缓存与 reasoning 子集未再相加；收集本身成本不纳入。'
]
# Correct dynamically computed call count in explanatory limitation.
limitations[-1]=limitations[-1].replace('516条',str(len(usage))+'条')
O={'schema_version':4,'run':RUN,'messages':messages,'deliveries':[delivery],'stage_attempts':sorted(A,key=lambda a:a['submitted_at'] or ''),'ab_cd_wait_traces':waittraces,'completion_interceptions':completion,'requirement_checks':requirements,'model_usage':usage,'summary':summary,'limitations':limitations}
# All output locators are nonempty and original evidence paths exist. Schema validation does not score.
jsonschema.Draft202012Validator(json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text()),format_checker=jsonschema.FormatChecker()).validate(O)
pathlib.Path(I['output_file']).write_text(json.dumps(O,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('WROTE',I['output_file']);print('COUNTS',len(messages),len(O['deliveries']),len(A),len(requirements),len(usage),'WAITS',[(t['stage'],len(t['waits'])) for t in waittraces]);print('SUMMARY',summary['wall_time_seconds'],summary['platform_wait_seconds'],summary['total_tokens'])
