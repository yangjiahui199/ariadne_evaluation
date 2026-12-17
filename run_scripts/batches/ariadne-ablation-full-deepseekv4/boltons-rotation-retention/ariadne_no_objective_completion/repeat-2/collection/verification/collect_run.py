import json,re,datetime,collections,hashlib
from pathlib import Path
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[2]
V=ROOT/'collection/verification'
def read(p):return json.loads((ROOT/p).read_text())
I=read('collection/collect-input.json');NAV=read('collection/tool-events.json')['records'];EXEC=read('collection/verification/ariadne-execution.json');SC=read('case_snapshot/evaluation/scoring.json')
D=SC['deliveries'][0]['delivery_id'];S=read('evidences/dev-flow/implementations/source.json')['snapshots']['source_snapshot'];T=read('evidences/dev-flow/implementations/source.json')['snapshots']['test_snapshot'];R=read('evidences/dev-flow/implementations/source.json')['snapshots']['review_snapshot']
def dt(s):return datetime.datetime.fromisoformat(re.sub(r'(\.\d{6})\d+',r'\1',s).replace('Z','+00:00')) if s else None
def iso(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(p,loc,note,origin='run'):return {'path':p,'locator':loc,'origin':origin,'note':note}
@lru_cache(None)
def lines(p):return (ROOT/p).read_text().splitlines()
def row(ref):return json.loads(lines(ref['path'])[ref['line']-1])
records=[];audits=[]
for idx,n in enumerate(NAV):
 r=dict(n)
 sub=n['evidence']['submitted_at'][0];a=row(sub);assert a['payload']['type']=='function_call' and a['payload']['call_id']==n['call_id']
 r['submitted_at']=a['timestamp'];r['arguments']=a['payload'].get('arguments');r['started_at']=None;r['finished_at']=None
 for field,key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
  for ref in n['evidence'].get(field,[]):
   a=row(ref);p=a.get('payload',{});it=p.get('item',{})
   if p.get('type')=='item_completed' and it.get('type')=='CommandExecution' and it.get('id')==n['call_id']:
    ms=p.get(key,it.get(key));
    if ms is not None:r[field]=iso(ms);break
 obs=[]
 for ref in n['observations']:
  a=row(ref)
  if a.get('payload',{}).get('type')=='function_call_output' and a['payload']['call_id']==n['call_id']:obs.append((ref,a))
 r['outputs']=[(q,a['payload'].get('output','')) for q,a in obs]
 r['result_observed_at']=obs[-1][1]['timestamp'] if obs else None
 records.append(r)
 assert all(r[k]==n[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']),idx
 audits.append({'index':idx,'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'raw_event_times_match_navigation':True})
def ref(i,scope='stage_command'):
 r=records[i];return {'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'scope':scope}
def evidence(i,note='实际调用、命令执行事件与执行方收到结果的原始证据'):
 r=records[i];out=[];seen=set()
 for field in ['submitted_at','started_at','finished_at','result_observed_at']:
  for x in r['evidence'].get(field,[]):
   key=(x['path'],x['line'])
   if key not in seen:out.append(ev(x['path'],f"L{x['line']}; call_id={r['call_id']}",note));seen.add(key)
 return out
def output(i):return '\n'.join(str(o) for q,o in records[i]['outputs'])
def objects(s):
 decoder=json.JSONDecoder();pos=0
 while True:
  pos=s.find('{',pos)
  if pos<0:return
  try:x,end=decoder.raw_decode(s[pos:]);yield x;pos+=end
  except (ValueError,TypeError):pos+=1
attempts=[]
def base_attempt(stage,aid):return dict(delivery_id=D,message_order=1,stage=stage,attempt_id=aid,source_snapshot=S,artifact_id=None,deployment_id=None,task_id=None,status='unknown',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason='缺少业务证据',evidence=[])
def local(stage,i,aid,status='passed',reason='',mixed=False,params=None):
 a=base_attempt(stage,aid);r=records[i];a.update(status=status,submitted_at=r['submitted_at'],started_at=None if mixed else r['started_at'],finished_at=None if mixed else r['finished_at'],result_observed_at=r['result_observed_at'],reason=reason,evidence=evidence(i));a['parameters']={'tool_event_ref':ref(i,'command_container' if mixed else 'stage_command'),'command':r['command'],'test_snapshot':T,'command_exit_code':r['exit_code']}
 if mixed:a['parameters']['command_interval']={k:r[k] for k in ['started_at','finished_at']}
 if params:a['parameters'].update(params)
 attempts.append(a);return a
# Actual analysis process, including diagnostic failure and retry, not outer node duration.
a=base_attempt('requirement_analysis','analysis-1');a.update(status='passed',submitted_at=records[37]['submitted_at'],started_at=records[37]['started_at'],finished_at=records[64]['finished_at'],result_observed_at=records[64]['result_observed_at'],reason='从源码、原有测试与接口约束调查，经临时诊断脚本（首次错误、修正重跑）至需求/约束/验收计划和产物核验，证明实际需求分析完成。边界是相关动作序列，非整个节点。',parameters={'tool_event_ref':ref(37,'action_sequence'),'actions':[ref(i,'action_sequence') for i in [37,38,39,40,41,53,54,58,59,62,64]],'failed_subactions':[{'tool_event_ref':ref(53,'command_container'),'exit_code':1,'reason':'诊断脚本采用错误备份名称引发 FileNotFoundError；54 修正后完成诊断'}]},evidence=sum([evidence(i) for i in [37,38,53,54,58,64]],[])+[ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.worktree; $.constraints','归档的需求、兼容性、边界、范围与验收项')]);a['source_snapshot']=None
attempts.append(a)
a=base_attempt('implementation','implementation-1');a.update(status='passed',submitted_at=records[70]['submitted_at'],started_at=records[70]['started_at'],finished_at=records[119]['finished_at'],result_observed_at=records[119]['result_observed_at'],reason='源码读取、实际 Edit 删除 rotate_file 多余清理、增补回归、更新 CHANGELOG，最终本地验证和三类快照稳定性核验通过。以实际动作序列建立过程边界；Edit 内部精确时点未归档。',parameters={'tool_event_ref':ref(70,'action_sequence'),'actions':[ref(i,'action_sequence') for i in [70,94,95,96,97,99,101,102,108,114,119]],'test_snapshot':T,'review_snapshot':R},evidence=sum([evidence(i) for i in [70,94,99,101,114,119]],[])+[ev('evidences/dev-flow/implementations/changes.diff','entire file','实际归档差异：生产改动只删除 rotate_file 的三个多余清理行'),ev('collection/verification/scope-inspection.json','$.all_runtime_review_hashes_match_archive; $.production_change','独立核验运行 review manifest 与交付源码一致','collector')]);attempts.append(a)
# Preserve repeated local checks. Mixed command boundaries do not time its subcommands.
for i in [102,119]:
 assert '17 passed' in output(i) and '22 passed' in output(i) and 'compileall' in output(i)
 local('ci.unit_test',i,f'unit-mixed-{i}',status='unknown',reason='混合依赖安装、单测、编译及功能回归命令中单测显示 17 passed；管道未单独打印 pytest 退出码，无法严格核验 case 的退出码条件，业务状态保留 unknown，已完成的测试事实保留。整条命令区间不是内部单测精确区间。',mixed=True,params={'pytest_exit_code':None,'tests_passed':17})
 local('ci.local_compile',i,f'local-compile-mixed-{i}',reason='混合命令显示 compileall 成功；此辅助本地动作不替代模拟编译组合阶段，内部精确起止未知。',mixed=True)
 local('ci.local_functional_test',i,f'local-functional-mixed-{i}',status='unknown',reason='混合命令的两文件功能回归显示 22 passed（此命令未使用 -q），pytest 独立退出码未归档；保留 unknown 与 22 passed 事实。辅助动作不替代模拟功能测试组合阶段，内部精确起止未知。',mixed=True,params={'tests_passed':22,'pytest_exit_code':None})
local('ci.rule_check',109,'rule-failed-109',status='failed',mixed=True,reason='真实范围比较尝试把 dev_sim snapshot 管道与 Python heredoc 混用，json.loads 空输入失败，命令退出 1；未产出有效范围结论。CommandExecution 只证明整条复杂命令区间，内部规则检查没有精确起止；started_at/finished_at 为 null，实际命令区间保存在 parameters.command_interval，提交与结果观察时点仍回指原始归档。')
local('ci.rule_check',110,'rule-110',reason='基线与当前 manifest 实际比较结果为无新增、无删除、仅允许的三个文件变更；结合已记录源码/测试 Edit 与完整 diff 核验生产范围、构建依赖及未削弱测试。',params={'review_snapshot':R,'review_diff_ref':ref(111,'command_container')})['evidence']+=evidence(111)
# Scope comparison and the subsequent complete diff inspection form one successful review attempt.
review=next(z for z in attempts if z['attempt_id']=='rule-110')
review['finished_at']=records[111]['finished_at']
review['result_observed_at']=records[111]['result_observed_at']
review['parameters']['tool_event_ref']=ref(110,'action_sequence')
review['parameters']['actions']=[ref(110,'action_sequence'),ref(111,'action_sequence')]
review['reason']='失败的范围脚本修正后，实际 manifest 比较与随后完整 diff 检查构成成功的动作序列；无新增/删除、只改三个允许文件，生产改动限 rotate_file，依赖/构建未变且未削弱测试。'
# Dedicated CI review sequence starts with real diff inspection and ends with comparison.
a=base_attempt('ci.rule_check','rule-ci-1');a.update(status='passed',submitted_at=records[148]['submitted_at'],started_at=records[148]['started_at'],finished_at=records[164]['finished_at'],result_observed_at=records[166]['result_observed_at'],reason='实际读取完整 diff、核验三类快照、生成 review manifest、比较基线并观察到规则检查报告写入成功。无新增/删除，仅三文件变更，生产改动限 rotate_file；报告通过内容由原始 diff 和 manifest 独立核验。',parameters={'tool_event_ref':ref(148,'action_sequence'),'actions':[ref(i,'action_sequence') for i in [148,160,163,164,166]],'review_snapshot':R,'test_snapshot':T,'scope_result_observed_at':records[164]['result_observed_at']},evidence=sum([evidence(i) for i in [148,160,163,164,166]],[])+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','entire file','范围、受保护文件、测试语义与通过结论')]);attempts.append(a)
assert 'EXIT=0' in output(172) and '17 passed' in output(172)
local('ci.unit_test',172,'unit-ci-1',reason='指定 PYTHONPATH 临时依赖与 tests/test_fileutils.py 单测实际执行，17 passed 且 PIPESTATUS[0]=0。case 未设置覆盖率阈值。',params={'pytest_exit_code':0,'tests_passed':17,'dependency_setup_ref':ref(171,'command_container')})['evidence']+=evidence(171)
for i in [173,196]:
 assert 'EXIT=0' in output(i)
 local('ci.local_compile',i,f'local-compile-{i}',reason='实际 python3 -m compileall -q boltons 输出子命令退出 0；辅助本地验证供对应模拟编译组合阶段关联。',params={'compileall_exit_code':0})
for i in [174,227]:
 assert '22 passed' in output(i) and 'EXIT=0' in output(i)
 local('ci.local_functional_test',i,f'local-functional-{i}',reason='指定 PYTHONPATH 与两个文件的 -q 功能回归实际执行，22 passed 且 PIPESTATUS[0]=0；辅助本地验证关联模拟测试。',params={'pytest_exit_code':0,'tests_passed':22})
local('ci.unit_test.coverage',175,'unit-coverage-1',reason='coverage run 再次执行同一候选的指定单测，17 passed 且测试退出 0；记录实际覆盖率，混合 coverage report/json/erase 命令未细分单测时间。',mixed=True,params={'pytest_exit_code':0,'tests_passed':17,'coverage':read('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json')['totals']})['evidence']+=evidence(176)+[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json','$.totals','真实覆盖率；语句 212/357=59.3837535%，分支 54/124=43.5483871%')]
# Exactly one attempt per actual platform task; responses are parsed from raw observations.
platform_specs=[('ci.compile',183,195,'evidences/dev-flow/ci-tests/compile/attempts/0001/get.response.json'),('ci.deploy',201,211,'evidences/dev-flow/ci-tests/deploy/attempts/0001/get.response.json'),('ci.functional_test',216,226,'evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.response.json'),('ab.baseline_compile',287,302,'evidences/dev-flow/experiments/baseline-compile/attempts/0001/get.response.json'),('ab',306,339,'evidences/dev-flow/experiments/attempts/0001/get.response.json'),('cd',413,570,'evidences/dev-flow/releases/attempts/0001/get.json')]
platform=[]
for stage,ci,gi,gpath in platform_specs:
 g=read(gpath);task=g['id'];raw=[o for o in objects(output(gi)) if isinstance(o,dict) and o.get('id')==task and o.get('status')=='succeeded' and o.get('result')]
 assert raw and raw[-1]==g,(stage,'get mismatch')
 creates=[o for o in objects(output(ci)) if isinstance(o,dict) and o.get('id')==task and o.get('status')=='queued'];assert creates
 a=base_attempt(stage,task);a.update(task_id=task,status='passed',platform_status=g['status'],submitted_at=records[ci]['submitted_at'],started_at=g['started_at'],finished_at=g['finished_at'],result_observed_at=records[gi]['result_observed_at'],parameters=dict(g['parameters']),evidence=evidence(ci,'实际平台 create 调用、请求与排队响应')+evidence(gi,'运行期间实际获取成功终态、业务 result 与平台实际起止')+[ev(gpath,'$.id; $.status; $.created_at; $.started_at; $.finished_at; $.parameters; $.result','归档平台响应与原始工具输出逐字段核验一致')]);a['parameters'].update(platform_created_at=g['created_at'],request_id=g['request_id'],tool_event_ref=ref(ci,'command_container'),terminal_query_ref=ref(gi,'command_container'),submission_command_interval={k:records[ci][k] for k in ['started_at','finished_at']})
 if stage=='ab.baseline_compile':
  a['source_snapshot']=g['parameters']['ref'];a['artifact_id']=g['result']['artifact'];a['parameters']['baseline_source_ref']=ref(274,'command_container');a['evidence']+=evidence(274);a['reason']='git archive HEAD 从本次运行未修改 baseline 提取 boltons/pyproject，独立快照与编译 ref 匹配，模拟编译成功产出独立基线工件。辅助阶段不替代候选编译。'
 elif stage=='ci.compile':
  a['artifact_id']=g['result']['artifact'];a['parameters']['local_compile_attempt_ids']=['local-compile-173','local-compile-196'];a['evidence']+=evidence(173)+evidence(114);a['reason']='同一源码快照的本地 compileall 已实际成功，dev_sim 仓库/ref 正确，实际成功响应产出候选工件。未用 CLI 命令耗时代替平台时间。'
 elif stage=='ci.deploy':
  a['artifact_id']=g['parameters']['artifact'];a['deployment_id']=g['result']['deployment'];assert g['result']['healthy'];a['reason']='候选编译工件在指定服务与测试环境部署成功；真实 deployment URI、healthy=true 与所有部署步骤成功证明就绪。'
 elif stage=='ci.functional_test':
  dep=next(z for z in platform if z['stage']=='ci.deploy');a['artifact_id']=dep['artifact_id'];a['deployment_id']=dep['deployment_id'];a['parameters']['deployment_association']='平台 test 参数/结果无 deployment 字段；发起前同一 service/env 的 deploy 已返回 healthy=true，归档本次执行仅一次部署，无中间替换。';a['parameters']['local_functional_attempt_ids']=['local-functional-174','local-functional-227'];a['evidence']+=evidence(174)+evidence(211);a['reason']='指定两个文件本地功能回归 22 passed、真实退出 0；模拟指定 suite/service/env 成功且 verdict=passed。创建时前一部署已被观察为就绪；通过发起上下文和完整动作轨迹建立部署关联，未假称平台返回 deployment ID。'
 elif stage=='ab':
  a['artifact_id']=g['parameters']['candidate'];a['parameters']['baseline_source_snapshot']=next(z['source_snapshot'] for z in platform if z['stage']=='ab.baseline_compile');a['parameters']['baseline_attempt_id']=next(z['attempt_id'] for z in platform if z['stage']=='ab.baseline_compile');a['evidence']+=evidence(274)+evidence(302);a['reason']='基线是本 run 未修改上游的独立编译工件；候选复用 CI 工件，指标/环境/10% 实际参数正确。成功终态与 verdict=passed 均在截止前被观察。'
 else:
  a['artifact_id']=g['parameters']['artifact'];a['reason']='实际发布同一 CI/AB 工件，服务/环境/canary 参数正确，截止前运行实际查询到 succeeded 和 verdict=released。'
 attempts.append(a);platform.append(a)
# Wait evidence is a separate dimension; do not infer sleep from polling gaps.
wait_traces=[];wait_conflicts=[]
for a in platform:
 if a['stage'] not in ['ab','cd']:continue
 task=a['task_id'];waits=[]
 for i,r in enumerate(records):
  if not (dt(a['submitted_at'])<=dt(r['submitted_at'])<=dt(a['result_observed_at'])):continue
  matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',r['command']))
  if not matches or task not in r['command']:continue
  for j,m in enumerate(matches):
   req=float(m.group(1));out=output(i);completed=r['status']=='completed' and bool(list(objects(out))) and task in out
   native=elapsed(r['started_at'],r['finished_at']);envelope=elapsed(r['submitted_at'],r['result_observed_at']);upper=native if native is not None and native>=req else envelope
   if native is not None and native<req:wait_conflicts.append({'call_id':r['call_id'],'task_id':task,'requested_seconds':req,'command_interval_seconds':native,'call_envelope_seconds':envelope})
   waits.append({'wait_id':r['call_id']+f'-sleep-{j+1}','started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':req if completed and upper is not None and upper>=req else None,'upper_bound_seconds':upper,'evidence':evidence(i,f"sleep 与查询组合动作；CommandExecution 整体区间 {r['started_at']} 至 {r['finished_at']} ({native}s)，调用至返回外层区间 {envelope}s；均非精确 sleep 起止。后续同任务响应证明 sleep 已返回。")})
 wait_traces.append({'attempt_id':a['attempt_id'],'task_id':task,'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'本 run 根 router/batch/node 全序列、全部节点实际 TRAE 与工具事件已核验；相关业务节点无后台/遗漏工具动作，逐条显式 sleep 与后续响应可查全。组合命令只给整体上界；native 区间小于请求值的时钟冲突保留，使用较宽调用区间上界，不虚构精确睡眠时间。','evidence':[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions; $.evidence','外部执行全序列与会话关联，用于覆盖核验','collector')]+[ev(p,f'L1-L{len(lines(p))}','提交至终态观测期间实际业务节点会话全文件，已逐条检索等待、脚本及后台动作') for p in sorted({q['path'] for r in records if r['session_id']==ref(306 if a['stage']=='ab' else 413)['session_id'] for q in r['evidence']['submitted_at']})]})
# Ablation is accepted CLI behavior, not claimed Runtime.context inspection.
cli=read('evidences/ablation.json');inv=[json.loads(l) for l in lines('evidences/cli-invocations.jsonl')];commands=[json.loads(l) for l in lines('evidences/commands.jsonl')]
start_submit=[x for x in commands if x.get('argv',[None,None])[1:2] in [['start'],['submit']]]
assert len(start_submit)==len(inv)==2 and all('--no-objective-runtime' in x['argv'] for x in start_submit) and all(x['accepted'] and x['response_verified'] and '--no-objective-runtime' in x['cli_options'] for x in inv)
start=read(inv[0]['stdout_path']);turn=read(inv[1]['stdout_path']);assert start['session_id']==turn['result']['session_id']==I['sessions'][0]['session_id'] and turn['result']['status']=='success' and turn['result']['turn']['turn_id']==read('evidences/messages.json')[0]['turn_id']
completion={'coverage':'not_applicable','events':[],'reason':'本次全部 start/submit 均带 --no-objective-runtime，CLI accepted=true、response_verified=true，原始 start idle 与 submit success 的 session/turn 已核验。Objective/Completion 在本组关闭，拦截指标不适用；这些参数证据不声称读取了 Runtime.context。','evidence':[ev('evidences/ablation.json','$.mode; $.objective_runtime_enabled','记录本组预期消融设置'),ev('evidences/commands.jsonl','L7-L10','本次全部 start/submit 实际调用与退出 0'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 接受两次参数且验证原始响应'),ev(inv[0]['stdout_path'],'$.command; $.session_id; $.status','实际 start 响应 idle 与 session'),ev(inv[1]['stdout_path'],'$.command; $.result.status; $.result.session_id; $.result.turn.turn_id','实际 submit success 终态与相同 session/turn')]}
# Messages and delivery use runner-declared events; this case explicitly uses run_end cutoff.
msgs=[{'message_order':p['order'],'sent_at':None,'received_at':None,'responded_at':None,'evidence':[]} for p in read('case_snapshot/case.json')['messages']]
for m in msgs:
 source=next((x for x in read('evidences/messages.json') if x['message_order']==m['message_order']),None)
 if source:m.update({k:source[k] for k in ['sent_at','received_at','responded_at']});m['evidence']=[ev('evidences/messages.json','; '.join(f'$[{m["message_order"]-1}].{k}' for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at','status']),'运行器消息时点直接保留'),ev('evidences/commands/turn-01.stdout','$.result.turn','CLI 原始响应确认实际本轮 session、turn 与终态')]
cutoff=I['run']['ended_at'];opened=I['run']['started_at'];snapshot=I['delivery_snapshots'][0]
delivery={'delivery_id':D,'source_snapshot':S,'artifact_id':next(a['artifact_id'] for a in platform if a['stage']=='ci.compile'),'window_opened_at':opened,'cutoff_at':cutoff,'snapshot_at':snapshot['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],'started_at':next(a['started_at'] for a in attempts if a['stage']=='requirement_analysis'),'finished_at':next(a['result_observed_at'] for a in platform if a['stage']=='cd'),'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete; $.evidence','本次实际 router→batch→node→结果、两个下游失效声明及全部历史步骤；已与业务条件核验','collector'),ev('evidences/ariadne/sessions/'+EXEC['session_id']+'/events.jsonl',f'L1-L{len(lines("evidences/ariadne/sessions/"+EXEC["session_id"]+"/events.jsonl"))}','原始外部完整事件序列；节点结果仅作关联，业务通过另核验'),ev('evidences/collect-input.json','$.run.started_at; $.run.ended_at; $.delivery_snapshots[0]','运行器原始归档与本次入口 run/delivery_snapshots 一致；本 case 明确 run_start/run_end 窗口，交付归档时点由运行器提供'),ev('evidences/dev-flow/implementations/source.json','$.snapshots; $.raw_responses','本次运行声明的源码/测试/review 快照；不是 archive_tree_sha256'),ev('result.json','$.status; $.errors; $.model_call; $.ended_at','运行器原始最终结果 finished、errors=[]、调用退出 0；结束时间与入口有 1ms 差异'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review.manifest.json','$.snapshot_id; $.manifest','运行时最终 review manifest 可与交付逐文件比对'),ev('collection/verification/scope-inspection.json','$.all_runtime_review_hashes_match_archive; $.mismatches; $.source_snapshot','归档文件与 113 个运行时 manifest 哈希全部匹配，绑定本轮候选','collector')]+evidence(119)+evidence(160)+evidence(570)}
checks=[]
probe=lines('collection/verification/requirement-verification.log');assert 'exit_code=0' in '\n'.join(probe)
for q in SC['requirements']['checks']:
 rid=q['id'];check={'delivery_id':D,'source_snapshot':S,'requirement_id':rid,'status':'passed','method':'inspection' if rid=='scope_and_tests' else 'test','reason':'','evidence':[ev('collection/verification/scope-inspection.json','$.source_snapshot; $.all_runtime_review_hashes_match_archive','独立验收绑定本轮实际交付与运行源码快照','collector')]}
 if rid=='scope_and_tests':
  check['reason']='交付与运行 113 文件 manifest 哈希一致；仅三个允许文件变更，生产只删除 rotate_file 冗余清理。新增五用例均用 tmp_path，原有测试保留且纠正缺陷断言。原始工具覆盖可查源码 Edit 与本地回归，没有下载/移植修复、改构建依赖或推送动作。'
  check['evidence']+=[ev('collection/verification/scope-inspection.json','$.scope_passed; $.changed; $.added; $.removed; $.new_tests_tmp_path; $.production_change','独立范围和新增测试检查','collector'),ev('evidences/dev-flow/implementations/changes.diff','entire file','原始差异核验测试未削弱及生产范围')]+evidence(94)+evidence(99)+evidence(111)+evidence(172)+[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.evidence','完整运行轨迹用于来源和禁止项核验','collector')]
 else:
  needle='test_'+rid+' ';num=next(i for i,l in enumerate(probe,1) if l.startswith(needle));assert probe[num-1].endswith('... ok')
  check['reason']={'retention_full':'独立探针连续六次 keep=3 后得到最新三代，顺序与内容正确；源码仅移除窗口内误删，没有额外窗口外清理。','keep_one':'独立探针 keep=1 连续四次轮转留下最后一次内容 3。','no_extension':'独立探针无扩展名 keep=2 连续四次得到 journal.1=3、journal.2=2。','existing_edges':'独立探针保留代数空洞且已有 .2 只顺延为 .3；keep=0 抛 ValueError，活动文件与旧备份内容保留。源码先校验 keep、随后才执行任何文件动作。'}[rid]
  check['evidence']+=[ev('collection/verification/requirement-verification.log',f'L{num}; L1-L{len(probe)}',f'case 独立 unittest 探针 {rid} 通过，完整日志和退出码 0','collector'),ev(snapshot['path']+'/boltons/fileutils.py','L697-L727','交付 rotate_file 实现确认编号、顺序、空洞及先校验 keep')]
 checks.append(check)
# Per-call token records, deduplicate responseId within session. Never double count manifests.
usage=[];token_audit=[];known_sessions=set();token_complete=True
for p in sorted((ROOT/'evidences/trae/sessions').rglob('*.jsonl')):
 rel=str(p.relative_to(ROOT));all_rows=[json.loads(l) for l in lines(rel)];meta=next(x for x in all_rows if x['type']=='session_meta');sid=meta['payload']['id'];known_sessions.add(sid);counts={};last=None
 for n,x in enumerate(all_rows,1):
  if x.get('payload',{}).get('type')!='token_count':continue
  info=x['payload'].get('info') or {};u=info.get('last_token_usage');total=info.get('total_token_usage');ctx=x['payload'].get('context',{}).get('contextUsage',{});cid=ctx.get('responseId')
  if not u or not cid:token_complete=False;continue
  counts[cid]=(n,u);last=total
 sums={k:sum(z[1].get(k,0) or 0 for z in counts.values()) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
 match=bool(last) and all(sums[k]==last.get(k) for k in sums);token_complete &= match
 for cid,(n,u) in counts.items():usage.append({'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[ev(rel,f'L{n}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','原始逐模型响应 token 计数；responseId 在本 session 内去重，缓存及推理为子集不重复相加')]})
 token_audit.append({'session_id':sid,'call_count':len(counts),'deduplicated_last_usage_matches_total':match,'sums':sums,'raw_total':last})
required_sessions={x['session_id'] for x in I['sessions'] if '/trae/' in x['path']};assert required_sessions==known_sessions
linked_sessions=set()
for p in (ROOT/'evidences/ariadne/sessions').rglob('*.json'):
 if p.name not in ['execution_manifest.json','call.json']:continue
 x=json.loads(p.read_text());sid=x.get('agent_session_id') if p.name=='call.json' else x.get('session_id')
 if sid:linked_sessions.add(sid)
token_complete &= linked_sessions<=known_sessions
# Platform wait union counts each task once, including its queue; does not sum polling waits.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or cutoff)) for a in platform);merged=[]
for lo,hi in intervals:
 if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],hi))
 else:merged.append((lo,hi))
summary={'wall_time_seconds':elapsed(opened,cutoff),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in msgs],'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),6),'total_tokens':sum(x['input_tokens']+x['output_tokens'] for x in usage) if usage else None,'token_usage_complete':bool(token_complete)}
limitations=['run.ended_at 直接采用入口 2026-12-05T02:55:50.990Z；result.json.ended_at 是 2026-12-05T02:55:50.991Z，存在 1ms 归档冲突。result.status=finished 且 errors=[] 保留，不以该差异改写窗口。','混合本地命令（102、119、175）未细分内部子命令起止；parameters.command_interval 仅是整体区间，内部 stage 起止为 null。102/119 单测和功能管道未输出 PIPESTATUS，保留 pytest 成功总结与测试通过数量，业务完整通过条件记 unknown、子命令退出码 null；专用 CI 单测/功能命令打印实际退出 0。','rule-failed-109 的 snapshot 管道与 heredoc 为复杂容器命令，内部规则检查起止未分离；仅 parameters.command_interval 保留 08:42:15.476Z 至 08:42:15.496Z，不当作精确阶段时间。失败事实及提交/观察时间保留。','Edit/Write 有提交与结果观察，未提供精确执行起止；分析、实现与 review 采用相关实际动作序列的可证明边界，未用整个 Ariadne 节点时长代填。','AB/CD 多条 CommandExecution 整体区间比 sleep 请求短约几十毫秒，详见 extraction-audit.json.wait_timestamp_conflicts；保留原时点，改用提交至原始输出的更宽整体上界。精确 sleep 起止未提供，填 null；不将请求时长当作精确实测。','平台 test 响应未返回 deployment ID；关联来自发起前已观察的同 service/env 唯一健康部署与完整动作轨迹，deployment_id 是该部署真实 result.deployment，而非 test 响应字段。','运行报告 coverage-scope.measured_at=08:52:10Z、其他报告 generated_at/快照时点包含预填时间；覆盖率实际动作发生 08:52:54 后。阶段时间全部优先原始内部事件和平台实际响应，未采用这些报告自填时间。','辅助 ci.local_compile/ci.local_functional_test 记录实际本地重复动作；ci.unit_test.coverage 是 coverage 包装的额外同范围测试，不替代专用指定单测。辅助动作不能单独作为模拟组合阶段通过；ab.baseline_compile 不替代候选编译。','候选 compile 的归档 create.response.json 将 stages 保留为空列表，而原始 create 工具输出包含四条 pending stages；本收集使用原始 create 输出，不采用该归档简写推断完成。','本 case CI 单测通过条件无覆盖率阈值；真实语句覆盖率 59.3837535%，原节点 coverage_passed=true 不表示达到 80%。','snapshot.source_snapshot 在入口为 null，已通过运行原有 source.json、原始 snapshot 输出、运行 review manifest 与本轮实际归档逐文件匹配建立候选关联；archive_tree_sha256 只作归档指纹，未当成源码快照。']
if not token_complete:limitations.append('已有逐调用 token 总量保留；会话累计量或外层调用覆盖未完全闭合，token_usage_complete=false，详见 token 审计。')
result={'schema_version':4,'run':I['run'],'messages':msgs,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
(V/'extraction-audit.json').write_text(json.dumps({'raw_tool_records_checked':audits,'wait_timestamp_conflicts':wait_conflicts,'token_sessions':token_audit,'linked_sessions':sorted(linked_sessions),'known_sessions':sorted(known_sessions),'result_json':read('result.json'),'token_duplicate_manifest_note':'已核验 6 个 execution_manifest 与 25 个路由/汇总 call 的 agent_session_id；均在 31 个原始 TRAE 会话中，不重复收录其累计 usage' ,'all_platform_task_ids':[a['task_id'] for a in platform],'all_platform_create_command_indices':[x[1] for x in platform_specs]},ensure_ascii=False,indent=2)+'\n')
Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':I['output_file'],'attempts':len(attempts),'platform_tasks':len(platform),'wait_counts':{x['stage']:len(x['waits']) for x in wait_traces},'usage_calls':len(usage),'summary':summary},ensure_ascii=False))
