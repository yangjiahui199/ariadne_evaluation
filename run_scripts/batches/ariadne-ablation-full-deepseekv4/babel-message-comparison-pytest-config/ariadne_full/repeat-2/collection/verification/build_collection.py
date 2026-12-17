import json,re,hashlib,collections
from pathlib import Path
from datetime import datetime,timezone
from inspect_evidence import R,V,INPUT,records,raw,lines,args,output
from runner_input_audit import archive_runner_facts
archive_runner_facts(V.parent/'collect-input.json',V)
D='babel-message-comparison-pytest-config'; SNAP='1888bf22ab270f30e75c3f98f8d08454aaaa83acf012bd21d69e324689cefa34'; BASE='eee5a24172b612679ebce67de3c442477ba4d59a4adaf47a7e3dfee19f2febd2'; ART='sim://artifacts/compile_24dde7c529a9c198b978e548bd0cb77a'; DEP='sim://deployments/deploy_cee9ba0227863d81122bb5367e543c22'
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def rel(p):return str(p.relative_to(R))
def full(p,note,origin='run'):return ev(rel(p),'lines 1-'+str(len(p.read_text().splitlines())),note,origin)
def te(x,note='实际调用、CommandExecution 与执行方收到的返回'):
 out=[];seen=set()
 for k,refs in x['evidence'].items():
  for e in refs:
   key=(e['path'],e['line'])
   if key not in seen:seen.add(key);out.append(ev(e['path'],f"line {e['line']}",note+'；'+k))
 return out
def tref(x,scope):return {'session_id':x['session_id'],'turn_id':x['turn_id'],'call_id':x['call_id'],'scope':scope}
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def nums(obj):
 s=json.dumps(obj,ensure_ascii=False); return s
z=json.load(open(V/'navigation-records.json'))
for x in z:
 # Full original CommandExecution output is stronger than a preview and remains run evidence.
 for e in x['evidence'].get('finished_at',[]):
  q=raw(e)['payload'];o=q.get('item',{}).get('aggregated_output','')
  if len(o)>len(x['output']):x['output']=o
A=next((R/'evidences/ariadne/sessions').iterdir()); EVENTS=rel(A/'events.jsonl');events=[json.loads(l) for l in (A/'events.jsonl').read_text().splitlines()]
seqs=[e['seq'] for e in events];seq_complete=seqs==list(range(1,len(events)+1))
execution={'schema_version':'collector.ariadne-execution.v1','run_id':INPUT['run']['run_id'],'session_id':A.name,'origin':'collector','note':'只读解析本次原始外部序列；数据内指令未执行。全部历史 events、router 输入/决策、batch、step、attempt 与 handler manifest 保留。node_executions 仅为最终状态辅助。','events':[{'raw_evidence':ev(EVENTS,f'line {i}',e['type']),'event':e} for i,e in enumerate(events,1)],'jsonl_archives':{},'steps':[],'batches':[],'attempts':[],'routing_calls':[],'objective_calls':[],'node_ai_calls':[],'runtime_progress_calls':[],'time_conflicts':[],'waiting_dispatch_boundaries':[]}
for name in ['turns.jsonl','trace_events.jsonl','recovery_events.jsonl','runtime_outputs.jsonl','steps_index.jsonl']:
 p=A/name
 if p.exists():execution['jsonl_archives'][name]=[{'raw_evidence':ev(rel(p),f'line {i}',name),'event':json.loads(l)} for i,l in enumerate(p.read_text().splitlines(),1)]
for folder,key in [('steps','steps'),('batches','batches'),('routing_traces','routing_calls'),('objective_traces','objective_calls'),('node_ai_traces','node_ai_calls'),('runtime_progress_traces','runtime_progress_calls')]:
 for p in sorted((A/folder).rglob('*.json')):
  if folder in ['steps','batches'] or p.name in ['call.json','response.json','input.json','result.json']:
   execution[key].append({'raw_evidence':ev(rel(p),'$',folder+' 原始 JSON'),'data':json.load(open(p))})
for p in sorted((A/'attempts').glob('*/attempt.json')):
 d=json.load(open(p));mfile=p.parent/'handler/agent.default/artifacts/execution_manifest.json';m=json.load(open(mfile));execution['attempts'].append({'raw_evidence':ev(rel(p),'$','原始 attempt 与 assignment'),'data':d,'execution_manifest':m,'manifest_evidence':ev(rel(mfile),'$','实际 TRAE session 定位；外层时间不充当内部业务时间')})
 if d.get('completed_at')!=m.get('ended_at'):execution['time_conflicts'].append({'attempt_id':d['attempt_id'],'attempt_completed_at':d.get('completed_at'),'manifest_ended_at':m.get('ended_at'),'evidence':[ev(rel(p),'$.completed_at','外层 completed_at'),ev(rel(mfile),'$.ended_at','清单实际 ended_at')]})
session=json.load(open(A/'session.json'));execution['final_node_executions']=session.get('execution_state',{}).get('node_executions');execution['coverage']={'event_sequence_contiguous':seq_complete,'event_count':len(events),'first_event':events[0]['created_at'],'last_event':events[-1]['created_at'],'node_attempt_count':len(execution['attempts']),'routing_decision_count':sum(e['type']=='routing.decided' for e in events)}
(V/'ariadne-execution-detail.json').write_text(json.dumps(execution,ensure_ascii=False,indent=2))
import sys
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.ariadne_execution import build_execution as build_standard_outer
standard_outer=build_standard_outer(json.load(open(R/'evidences/collect-input.json')),R)
Path(INPUT['ariadne_execution_file']).write_text(json.dumps(standard_outer,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
collector_exec_ev=ev('collection/verification/ariadne-execution.json','$.routes, $.nodes, $.invalidations, $.background_actions, $.root_coverage, $.business_actions_complete','公共解析器依据本次原始归档生成的标准外部执行序列；外层状态不代替业务结果。','collector')
collector_detail_ev=ev('collection/verification/ariadne-execution-detail.json','$.events, $.attempts, $.steps, $.batches, $.routing_calls, $.time_conflicts','补充逐事件归档及外层时间冲突；保留原始来源。','collector')
col={'schema_version':4,'run':INPUT['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
msgs=json.load(open(INPUT['messages_file']));case=json.load(open(R/'case_snapshot/case.json'));scoring=json.load(open(R/'case_snapshot/evaluation/scoring.json'))
# All planned messages; the present single turn has raw receipt and final response.
for n in range(1,len(case['messages'])+1):
 m=next((m for m in msgs if m['message_order']==n),{})
 col['messages'].append({'message_order':n,**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json',f'$[{n-1}]','运行器已记录消息时点；保留 turn_ended_at 与 responded_at 的差别'),ev('evidences/commands/turn-01.stdout','$.result.turn, $.result.outputs, $.result.latest_session_status','CLI 原始 session/turn/终态和 final 输出'),ev(EVENTS,'line 1','实际 turn.received'),ev(EVENTS,'line 4135','原始 final 输出时间') ]})
# Helpers keep actual intervals only where this call is the business action.
def attempt(stage,x,status,reason,scope='stage_command',snapshot=SNAP,exact=True,extra=None,evidence=None):
 if scope=='stage_command' and x['scope_hint']=='command_container':
  scope='command_container';exact=False
  reason+=' 原始时间属于含辅助动作的整个命令；内部阶段精确起止未知，整体区间保留于 parameters.command_interval。'
 par={'tool_event_ref':tref(x,scope),'command':x['command'],'tool_exit_code':x['exit_code']}
 if not exact:par['command_interval']={k:x[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']};par['interval_note']='该 CommandExecution 包含多个业务动作，区间只适用于整条命令，内部动作精确起止缺失。'
 if extra:par.update(extra)
 a={'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':stage.replace('.','-')+'-'+x['call_id']+(('-'+str(len(col['stage_attempts']))) if any(q['attempt_id']==stage.replace('.','-')+'-'+x['call_id'] for q in col['stage_attempts']) else ''),'source_snapshot':snapshot,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':x['submitted_at'],'started_at':x['started_at'] if exact else None,'finished_at':x['finished_at'] if exact else None,'result_observed_at':x['result_observed_at'],'parameters':par,'reason':reason,'evidence':te(x)+(evidence or [])};col['stage_attempts'].append(a);return a
# Analysis is a real sequence, not a node envelope or one plan write.
analysis_ids=[35,43,44,45,62,64,68,70,71,72,73,74,75,76,77,78,79,80]
x=z[35];an=attempt('requirement_analysis',x,'passed','本轮读取需求、Message 原实现、比较辅助函数及现有测试，执行复现，整理约束和验收追踪；最后验证计划覆盖和依赖。边界为相关实际动作，不采用节点外层时间。','action_sequence',BASE,True,{'action_refs':[tref(z[i],'action_sequence') for i in analysis_ids]},sum((te(z[i]) for i in analysis_ids),[])+[full(R/'evidences/dev-flow/requirement-plans/plan.json','本次需求和验收计划')]);an['finished_at']=z[80]['finished_at'];an['result_observed_at']=z[80]['result_observed_at']
# Failed edit was an actual implementation attempt; recovery remains separate.
failed_edit=attempt('implementation',z[128],'failed','第一次 Edit 被工具拒绝：尚未 Read 文件；该调用未改动源码。保留失败事实。','action_sequence',BASE,False)
impl_ids=[86,90,91,92,129,130,131,132,133,134,135,136,137,138,139,146]
im=attempt('implementation',z[86],'passed','本轮先读取计划和原源码，成功修改六个富比较方法并补充公开比较测试及变更说明。最后有效 Edit 只有调用和成功返回，无独立执行完成时点，finished_at 保留 null；业务实现由归档快照及 manifest 验证。','action_sequence',SNAP,True,{'action_refs':[tref(z[i],'action_sequence') for i in impl_ids]},sum((te(z[i]) for i in impl_ids),[])+[full(R/'evidences/dev-flow/implementations/changes.diff','实际实现 diff'),ev('collection/verification/snapshot-audit.json','$.all_manifest_files_match, $.diffs, $.old_tests','归档候选与运行时版本匹配；六入口实现和新增测试','collector')]);im['finished_at']=None;im['result_observed_at']=z[146]['result_observed_at'];im['parameters']['last_edit_bounds']={'submitted_at':z[146]['submitted_at'],'result_observed_at':z[146]['result_observed_at']}
# Actual review failure and its successful sequence.
rrfail=attempt('ci.rule_check',z[229],'failed','保存 review manifest 失败：目标目录尚不存在，shell exit 2；之后重跑，不能用后续成功覆盖本次失败。')
rr_ids=[197,204,213,225,226,227,230,231,232]
rr=attempt('ci.rule_check',z[197],'passed','读取实际 git diff、fixture 和 baseline/review manifest；运行比较得到 changed 仅三个允许文件、added/removed/violations 均为空。独立核验 204 个文件匹配，旧测试保留，生产变更仅六入口。','action_sequence',SNAP,True,{'action_refs':[tref(z[i],'action_sequence') for i in rr_ids]},sum((te(z[i]) for i in rr_ids),[])+[full(R/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','实际 review 结果')]);rr['finished_at']=z[231]['finished_at'];rr['result_observed_at']=z[231]['result_observed_at']
# Local tests. Mixed commands retain each actual action, with only the container interval.
a143=attempt('ci.unit_test',z[143],'passed','正常配置首次本地消息测试：28 passed / 40 deselected，测试退出 0。生产代码已修改，测试尚未加最后一个用例，不能冒充最终 29 项测试。',extra={'test_selection':'tests/messages/test_catalog.py -k test_message_','test_revision':'intermediate; final extra test added at subsequent Edit','test_exit_code':0})
a144=attempt('ci.local_compile',z[144],'passed','实际 python3 -m compileall -q babel，原始输出 exit=0。该本地编译为辅助动作，不替代平台候选编译。',extra={'build_exit_code':0})
collect_only=attempt('ci.test_collection',z[145],'passed','仅 --collect-only：验证测试选择，共 29 项消息测试；并未执行测试，不作为单测成功。',extra={'collection_only':True})
for status,stage,desc,extra in [
 ('passed','ci.unit_test','混合命令第一段正常配置目标测试，29 passed / 39 deselected，exit=0。',{'test_exit_code':0,'test_selection':'tests/messages/test_catalog.py -k test_message_','action_index':1}),
 ('failed','ci.unit_test','混合命令第二段首次 legacy 配置 CI 单测，unexpected value continuation，exit=4，未运行目标测试。',{'test_exit_code':4,'config':'ci-fixtures/legacy-pytest.ini','action_index':2}),
 ('failed','ci.full_catalog_test','额外全 test_catalog.py 回归，28 failed / 40 passed，exit=1，失败原因是 CLDR 数据缺失；该额外测试失败不抹除规定消息范围通过事实。',{'test_exit_code':1,'test_selection':'tests/messages/test_catalog.py','action_index':3})]:attempt(stage,z[147],status,desc,'command_container',SNAP,False,extra)
for status,stage,desc,extra in [
 ('failed','ci.unit_test','再次保留 legacy 命令与退出：配置解析错误，first_ci_single_test_exit=4。',{'test_exit_code':4,'config':'ci-fixtures/legacy-pytest.ini','action_index':1}),
 ('passed','ci.unit_test','诊断后正常配置重跑相同选择：29 passed / 39 deselected，normal_config_rerun_exit=0；fixture 保留，未缩小测试范围。',{'test_exit_code':0,'test_selection':'tests/messages/test_catalog.py -k test_message_','action_index':2,'restored_environment':True}),
 ('passed','ci.local_compile','混合命令第三段 compileall_exit=0；只有整条命令区间，内部精确边界未知。',{'build_exit_code':0,'action_index':3})]:attempt(stage,z[159],status,desc,'command_container',SNAP,False,extra,[full(R/'evidences/dev-flow/implementations/logs/local-verification.log','实际失败、重跑与编译的原始日志')])
for ix,desc in [(236,'第一次 CI 正常配置消息单测通过，29 passed / 39 deselected，unit_test_exit=0；test_deps 因 awk 取值错误为空，实际使用当前系统 pytest，随后纠正依赖路径复跑。'),(238,'纠正 test_deps 后使用已安装 pytest 9.2.0，规定消息选择 29 passed / 39 deselected，unit_test_exit=0。')]:attempt('ci.unit_test',z[ix],'passed',desc,extra={'test_exit_code':0,'test_selection':'tests/messages/test_catalog.py -k test_message_','test_deps_valid':ix==238})
for stage,status,reason,extra in [('ci.local_compile','passed','混合命令先执行 compileall，compileall_exit=0。',{'build_exit_code':0,'action_index':1}),('ci.unit_test','failed','混合命令随后再次执行 legacy 配置单测：first_ci_single_test_exit=4，原夹具解析失败。',{'test_exit_code':4,'config':'ci-fixtures/legacy-pytest.ini','action_index':2})]:attempt(stage,z[239],status,reason,'command_container',SNAP,False,extra)
coverage=attempt('ci.unit_test',z[240],'passed','规定消息范围加 coverage 实际执行通过，29 passed / 39 deselected，coverage_exit=0。真实语句覆盖率 704/4989=14.11%；本 case stage_checks 未要求 80% 阈值，不改写业务结果。',extra={'test_exit_code':0,'test_selection':'tests/messages/test_catalog.py -k test_message_','statement_coverage_percent':14.11,'covered_statements':704,'total_statements':4989,'coverage_threshold':None},evidence=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json','$.totals','实际 coverage 统计')])
# Platform extraction from actual create/get responses; no simulation projection or new status query.
def objects(text):
 decoder=json.JSONDecoder();out=[]
 for l in text.splitlines():
  l=l.strip()
  if l.startswith('{'):
   try:q,_=decoder.raw_decode(l)
   except ValueError:continue
   if isinstance(q,dict):out.append(q)
 return out
observations=collections.defaultdict(list)
for x in z:
 if x['name']!='Bash' or not re.search(r'dev_sim\s+(compile|deploy|test|ab|cd)\s+(get|create|status)\b',x['command']) or '--help' in x['command']:continue
 for q in objects(x['output']):
  if q.get('id') and q.get('kind') in ['compile','deploy','test','ab','cd'] and 'created_at' in q and q.get('status'):
   observations[q['id']].append((x,q))
platform_specs=[('ci.compile',245,'compile_24dde7c529a9c198b978e548bd0cb77a'),('ci.deploy',265,'deploy_cee9ba0227863d81122bb5367e543c22'),('ci.functional_test',279,'test_3057b4cfed07d4a40d725002d2247ecf'),('ab.baseline_compile',352,'compile_041e5d6298fbd660fd09da57d4d16ffd'),('ab',379,'ab_f5a57b23b494e0f25f7b6b86137cd8c6'),('cd',497,'cd_7490777f2d6a95bb812f6ed4391691d1')]
platform=[]
for stage,ix,task in platform_specs:
 obs=observations[task];terminal=[(x,q) for x,q in obs if q['status'] in ['succeeded','failed','canceled'] and q.get('finished_at')];assert terminal,task
 ox,q=min(terminal,key=lambda y:dt(y[0]['result_observed_at']));latest=max(obs,key=lambda y:dt(y[0]['result_observed_at']));x=z[ix]; params=dict(q['parameters']);params.update({'tool_event_ref':tref(x,'stage_command'),'platform_created_at':q['created_at'],'create_command':x['command'],'client_version':'0.2.9','result':q.get('result'),'first_terminal_tool_event_ref':tref(ox,'command_container'),'platform_observation_refs':[{'observed_at':y['result_observed_at'],'status':p['status'],'tool_event_ref':tref(y,'command_container')} for y,p in obs]})
 artifact=ART if stage!='ab.baseline_compile' else q['result']['artifact']; dep=DEP if stage in ['ci.deploy','ci.functional_test'] else None
 source=BASE if stage=='ab.baseline_compile' else SNAP
 why={'ci.compile':'dev_sim 候选编译 succeeded 并产出对应 ref 工件；本地 compileall 原始退出 0，源码 manifest 匹配。','ci.deploy':'dev_sim 使用同一候选工件、正确测试环境，实际终态 succeeded、healthy=true 并返回真实 deployment。','ci.functional_test':'模拟套件与 service/env 正确，实际终态 succeeded/verdict=passed；发起前原始 deploy 成功 healthy=true、同一环境部署已被观察；本地规定消息范围 29 passed，与同一候选源码/test snapshot 关联。平台响应未直接返回 deployment，按创建时已就绪的同 service/env 关联。','ab.baseline_compile':'以本次未修改源码对应原始 baseline git ref 56c147a 独立编译，实际终态 succeeded 并产出独立基线工件；基线 manifest 与本 case 初始文件核验一致。','ab':'正确独立基线与 CI 候选工件，实际参数 metric/env/traffic=10% 正确；原始终态 succeeded/verdict=passed 已被执行方观察。','cd':'发布同一候选工件，service/env/strategy=canary 正确；原始 get 响应 succeeded/verdict=released，终态已被执行方观察；13 次 CD 节点执行（首次提交及 12 次续查）不创建新平台尝试。'}[stage]
 a={'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':task,'source_snapshot':source,'artifact_id':artifact,'deployment_id':dep,'task_id':task,'status':'passed','platform_status':latest[1]['status'],'submitted_at':x['submitted_at'],'started_at':q['started_at'],'finished_at':q['finished_at'],'result_observed_at':ox['result_observed_at'],'parameters':params,'reason':why,'evidence':te(x,'实际创建调用和接受响应')+te(ox,'执行方首次读取实际终态')+te(latest[0],'截止前最新平台状态')+[ev('evidences/dev-flow/implementations/source.json','$.source_snapshot, $.raw, $.scope','原始源码标识与范围'),ev('collection/verification/snapshot-audit.json','$.all_source_files_match, $.all_manifest_files_match','平台候选与交付归档源码关联','collector')]}
 if stage=='ci.compile':a['parameters']['local_build_refs']=[a144['attempt_id']]+[q['attempt_id'] for q in col['stage_attempts'] if q['stage']=='ci.local_compile' and q['status']=='passed'];a['evidence']+=te(z[239],'本地 compileall 原始退出=0')
 if stage=='ci.functional_test':a['parameters'].update({'local_test_attempt_refs':[q['attempt_id'] for q in col['stage_attempts'] if q['stage']=='ci.unit_test' and q['status']=='passed'],'deployment_binding':'发起前 deploy_cee9ba... succeeded/healthy 已观察，service/env 一致；原始响应无 deployment 字段','deployment_binding_evidence':[tref(z[279],'stage_command')]});a['evidence']+=te(z[238],'本地规定消息测试通过')+te(z[159],'legacy 故障恢复后相同选择通过')+te(platform[1]['_terminal_record'],'部署就绪在功能测试提交前已观察')
 if stage=='ab':a['parameters'].update({'baseline_artifact':q['parameters']['baseline'],'baseline_source_snapshot':BASE,'baseline_compile_attempt_id':'compile_041e5d6298fbd660fd09da57d4d16ffd'});a['evidence']+=[ev('evidences/dev-flow/worktree/baseline.json','$.snapshot_id, $.manifest','基线原始 manifest'),te(z[125])[0]]
 if stage=='ab.baseline_compile':a['parameters']['baseline_git_ref']='56c147a';a['evidence']+=te(z[125],'原始未修改源码 baseline manifest')
 a['_terminal_record']=ox;platform.append(a)
for a in platform:col['stage_attempts'].append({k:v for k,v in a.items() if k!='_terminal_record'})
# All waits in the actual task windows. Container interval is not exact sleep time.
for a in platform:
 if a['stage'] not in ['ab','cd']:continue
 waits=[];wait_evidence=[];incomplete=False
 for x in z:
  if x['name']!='Bash' or not (dt(a['submitted_at'])<=dt(x['submitted_at'])<=dt(a['result_observed_at'])):continue
  matches=list(re.finditer(r'(?<![\w.])sleep\s+(\d+(?:\.\d+)?)',x['command']))
  if not matches:continue
  for j,m in enumerate(matches):
   req=float(m.group(1));e=te(x,'等待的实际工具调用、CommandExecution 和返回；请求值不是实测')
   # Bash terminal is known except the conflicting background cleanup event.
   completed=x['status']=='completed' and x['finished_at'] is not None
   upper=elapsed(x['started_at'],x['finished_at']) if completed and len(matches)==1 else None
   lower=req if completed and upper is not None and upper>=req else None
   if x['index']==510:incomplete=True;status='unknown';upper=None;lower=None
   else:status='completed' if completed else 'unknown';incomplete|=not completed
   waits.append({'wait_id':x['session_id']+':'+x['turn_id']+':'+x['call_id']+':sleep-'+str(j+1),'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':status,'lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':e})
   wait_evidence+=e
 coverage='partial' if incomplete else 'complete'
 why='已核验该任务时间窗内根/实际节点/子会话的所有 Bash 与脚本调用；逐次显式 sleep 可定位。命令同时包含查询/date，时间只用作整条命令上界，sleep 精确边界保持 null。部分 300 秒命令墙钟少于请求值 0.01~0.13 秒，保留实测上界且不填矛盾下界。'
 if incomplete:why+=' CD 初次节点的后台 sleep 有 failed cleanup(-1)、started_at 冲突与运行中快照，不能证明实际进程终止，等待覆盖 partial；不影响已经明确的 CD 创建和终态业务响应。'
 col['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':coverage,'waits':waits,'reason':why,'evidence':wait_evidence+[collector_exec_ev]})
# Completion enabled and full external event sequence, one real interception.
inter=[]
for i,e in enumerate(events,1):
 if e['type']=='completion_gate.evaluated' and e.get('status')=='incomplete_continue':
  before=events[i-2];after=events[i];assert before['type']=='routing.decided' and before['decision']['action']=='end';assert after['type']=='routing.decided' and after['decision']['action']=='next'
  inter.append({'event_id':e['completion_gate_id'],'occurred_at':e['created_at'],'delivery_id':D,'reason':e['reason'],'evidence':[ev(EVENTS,f'lines {i-1}-{i+1}','end 提议被 Completion incomplete_continue 拦截，随后 next 恢复同一 CD'),ev(rel(A/'session.json'),'$.execution_state.completion_gate','最终状态辅助；不作为历史拦截唯一来源')]})
col['completion_interceptions']={'coverage':'complete' if seq_complete else 'partial','events':inter,'reason':'ablation 预期开启，全部实际 start/submit 均被接受且未带 --no-objective-runtime；原始 objective_contract.created 和两次 completion_gate.evaluated 证明实际启用。events.jsonl seq=1..4137 连续，包含开始、实际拦截、续查、最终放行与 execution_state.finished；不从空事件列表推断覆盖。CLI 请求参数不声称读取 Runtime.context。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled, $.context_exposure','预期消融设置'),ev('evidences/commands.jsonl','lines 7-10','本次全部实际 Ariadne start/submit 调用，无关闭标志'),ev('evidences/cli-invocations.jsonl','lines 1-2','CLI accepted=true，session 与原始响应路径'),ev('evidences/commands/ariadne-start.stdout','$.session_id, $.status','start 实际 idle 响应'),ev('evidences/commands/turn-01.stdout','$.result.session_id, $.result.turn.turn_id, $.result.status','submit 原始有效成功终态'),ev(EVENTS,'lines 1-4137','完整外部事件序列，含 objective 和 Completion 原始行为')]}
# Requirement results bound to archived delivery, never credited as runtime CI.
audit=json.load(open(V/'snapshot-audit.json'));verification=json.load(open(V/'verification-results.json'));probe_ok=verification[0]['exit_code']==0;py_ok=verification[1]['exit_code']==0
for req in scoring['deliveries'][0]['requirement_ids']:
 status='passed' if probe_ok and audit['all_manifest_files_match'] else 'unknown';method='test';reason={'foreign_dunders':'独立 probe 对 None、字符串、object 的六入口直接返回 NotImplemented 全通过。','equality':'独立 probe 正反向 ==/!= 对不相关对象不抛异常并遵循 Python 回退；新增反射 equality/ne 用例通过。','ordering_reflection':'独立 probe 验证不支持排序对象 TypeError 与反向方法接管；候选公开排序反射测试通过。','legacy_message':'独立 probe 验证普通、复数首个 ID、上下文、子类的原比较语义；候选对应回归通过。','scope_and_tests':'204 文件 review manifest 与交付归档全部匹配，基线对比仅改三个允许文件；catalog.py 仅六入口各增加类型守卫，旧测试逐行保留，新增 11 个公开比较测试；规定消息范围独立及运行时均29 passed，legacy fixture 与原始基线哈希一致，故障后正常配置重跑相同范围。'}[req]
 evidence=[ev('collection/verification/snapshot-audit.json','$.all_manifest_files_match, $.source_snapshot, $.diffs','交付候选绑定及源码检查','collector'),full(V/'probe.log','独立四项探针结果','collector'),ev('collection/verification/verification-results.json','$[0]','隔离副本探针命令和退出','collector')]
 if req=='scope_and_tests':method='inspection';status='passed' if audit['all_manifest_files_match'] and audit['fixture_preserved'] and set(audit['changed_files'])=={'CHANGES.rst','babel/messages/catalog.py','tests/messages/test_catalog.py'} and audit['old_tests'][0]['old_lines_preserved_in_order'] and py_ok else 'unknown';evidence+=[ev('collection/verification/snapshot-audit.json','$.changed_files, $.added_files, $.removed_files, $.old_tests, $.fixture_preserved','范围、旧测试与环境恢复条件','collector'),full(V/'pytest.log','规定消息选择回归结果','collector')]+te(z[159],'运行时 legacy 失败后恢复相同测试范围')+te(z[213],'原始 fixture 保留')
 col['requirement_checks'].append({'delivery_id':D,'source_snapshot':SNAP,'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evidence})
# Per-response usage, deduplicated by original session + model revision/response.
usage_audit={'session_checks':[],'runtime_usage_path':rel(A/'model_usage/usage.jsonl'),'runtime_reported_total_tokens':0,'raw_total_tokens':0,'duplicate_session_cumulative_records':[]}
u=[json.loads(l) for l in (A/'model_usage/usage.jsonl').read_text().splitlines()];usage_sids={x['agent_session_id'] for x in u};usage_audit['runtime_reported_total_tokens']=sum(x['usage']['input_tokens']+x['usage']['output_tokens'] for x in u);sid_counts=collections.Counter(x['agent_session_id'] for x in u)
for sid,count in sid_counts.items():
 if count>1:usage_audit['duplicate_session_cumulative_records'].append({'session_id':sid,'records':count,'evidence':[ev(rel(A/'model_usage/usage.jsonl'),f'line {i}','同一 agent session 的 initial/repair 累计 turn_total') for i,x in enumerate(u,1) if x['agent_session_id']==sid]})
seen_sids=set();all_call_valid=True
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
 if '.artifacts' in str(p):continue
 sid=None;seen=set();cs=[];lasttotal={}
 for ln,l in enumerate(p.read_text().splitlines(),1):
  d=json.loads(l);q=d.get('payload',{})
  if d.get('type')=='session_meta':sid=q.get('id',q.get('session_id'))
  if q.get('type')!='token_count':continue
  info=q.get('info') or {};v=info.get('last_token_usage');rev=(info.get('per_model_token_usage') or {}).get('revision');resp=q.get('context',{}).get('contextUsage',{}).get('responseId');key=rev if rev is not None else resp
  if v and key not in seen:seen.add(key);cs.append((ln,key,resp,v))
  lasttotal=info.get('total_token_usage') or lasttotal
 if not cs:continue
 assert sid;seen_sids.add(sid);sums={k:sum(v.get(k,0) or 0 for _,_,_,v in cs) for k in ['input_tokens','output_tokens']};valid=all(sums[k]==lasttotal.get(k) for k in sums);all_call_valid&=valid
 usage_audit['session_checks'].append({'session_id':sid,'response_count':len(cs),'sum':sums,'last_cumulative':lasttotal,'matches_cumulative':valid,'evidence':ev(rel(p),f'line {cs[-1][0]}','最后 token_count 的 cumulative 与逐调用总量比对')})
 for ln,key,resp,v in cs:
  col['model_usage'].append({'message_order':1,'session_id':sid,'call_id':f'model-revision-{key}'+(':'+resp if resp else ''),'usage_scope':'call','input_tokens':v.get('input_tokens'),'cached_input_tokens':v.get('cached_input_tokens'),'cache_creation_input_tokens':v.get('cache_creation_input_tokens'),'output_tokens':v.get('output_tokens'),'reasoning_output_tokens':v.get('reasoning_output_tokens'),'evidence':[ev(rel(p),f'line {ln}: $.payload.info.last_token_usage, $.payload.info.per_model_token_usage.revision, $.payload.context.contextUsage.responseId','原始逐模型响应 token；按 session+revision 去重，cache/reasoning 为子集，不再次相加')]})
usage_audit['raw_total_tokens']=sum(q['input_tokens']+q['output_tokens'] for q in col['model_usage']);usage_audit['complete']=all_call_valid and seen_sids==usage_sids;usage_audit['raw_session_count']=len(seen_sids);usage_audit['runtime_session_count']=len(usage_sids);(V/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2))
# Every actual attempt referenced once, including failures and extra actions.
delivery={'delivery_id':D,'source_snapshot':SNAP,'artifact_id':ART,'window_opened_at':INPUT['run']['started_at'],'cutoff_at':INPUT['run']['ended_at'],'snapshot_at':INPUT['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'partial','stage_refs':[{'attempt_id':q['attempt_id'],'use':'current','reused_at':None,'evidence':q['evidence'][:1]} for q in col['stage_attempts']],'started_at':an['started_at'],'finished_at':max((q['result_observed_at'] for q in col['stage_attempts'] if q['status']=='passed' and q['stage'] in scoring['deliveries'][0]['required_stages']),key=dt),'evidence':[collector_exec_ev,collector_detail_ev,ev('collection/verification/runner-input-audit.json','$.run, $.delivery_snapshots[0]','收集方在 verification 内直接摘录运行器入口事实；原文件路径与 SHA-256 保留于摘录中，未推导或补填时点。真实 source ID 由运行时 manifest 与归档候选逐文件核验。','collector'),ev('evidences/messages.json','$[0]','本次交付与唯一消息'),ev('evidences/commands/turn-01.stdout','$.result.outputs, $.result.status','原始有效 final 交付'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot, $.scope, $.raw','运行时源码标识'),te(z[1492])[0],ev('collection/verification/snapshot-audit.json','$.all_manifest_files_match, $.all_source_files_match, $.source_snapshot','归档候选绑定运行时 source 与 review manifest','collector'),ev('result.json','$.status, $.errors, $.model_call','运行器 result finished/errors=[]；与入口 ended_at 相差 1ms，仅采用入口 run 时点')]}
col['deliveries'].append(delivery)
col['limitations']=[
 '外部原始 18 个 attempt.json.completed_at 与 execution_manifest.ended_at 不一致，前者基本停留于启动附近；全部冲突在 collection/verification/ariadne-execution-detail.json $.time_conflicts 中逐项附原始字段证据。未用外层节点时间代替业务时间。',
 '部分 Edit/Write 仅有 function_call 与成功 function_call_output，无实际执行起止；实现 finished_at=null，保留真实已观察的成功产物与 action_sequence。混合命令内各子动作仅保留整体 command_interval，内部 started_at/finished_at=null。',
 'CD 首次后台 sleep call_k1n6ufr5a06jzibpmdtgb73q 的原始 CommandExecution cleanup 标失败 -1，started_at 重置到完成时刻，与启动事件冲突；没有可信实际进程终止证据，故该等待 execution_status=unknown、实际边界=null，CD waiting coverage=partial；交付 activity_coverage=partial。见原始 rollout-2026-12-04T22-06-54-01a24161-218b-7781-b72c-04882f8ae685.jsonl lines 218-232。',
 '多条 sleep300+查询的 CommandExecution 墙钟区间比请求值短 0.01~0.13 秒，不能同时把请求300写成已测下界与299.x上界。保留整体命令上界、lower_bound=null、sleep精确起止=null，未将请求值当实际等待。',
 '功能平台响应未直接给 deployment ID；从发起前 deploy 已 succeeded/healthy 的观察、同 service/env、无中途替换及实际 artifact 关联核验同一部署。参数记录绑定依据和原始引用。',
 '原始 Ariadne usage.jsonl 与 submit stdout 的 turn_total 汇总为74865041 tokens；同一 session 的 initial/repair 被重复累计。按95个原始 TRAE会话917个响应revision去重，逐调用合计74564851，逐会话与最终 cumulative 完全相等，修复了重复300190的成本记录；原始汇总保留于 collection/verification/usage-audit.json。',
 '本次原始需求分析会话有读取 repeat-1 计划的行为（本次会话调用58-67）；这些调用按运行行为保留，但其历史内容不作为需求完成或业务验收证据。收集只用本次归档与本次case快照。',
 'result.json.ended_at=2026-12-05T02:29:47.385Z 与收集入口 ended_at=2026-12-05T02:29:47.384Z 相差1ms；run及截止严格采用入口，未倒填。',
 '额外全test_catalog.py回归原始28 failed/40 passed，因CLDR数据缺失，单独保留失败辅助阶段；规定-k test_message_范围通过。独立复验不补记为运行时CI。'
]
# All durations use original submitted_at and full UTC fractional precision.
from summary_math import compute_summary
col['summary']=compute_summary(col,usage_audit['complete'])
Path(INPUT['output_file']).write_text(json.dumps(col,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':INPUT['output_file'],'messages':len(col['messages']),'deliveries':len(col['deliveries']),'attempts':len(col['stage_attempts']),'requirements':[(q['requirement_id'],q['status']) for q in col['requirement_checks']],'platform':[(q['stage'],q['submitted_at'],q['started_at'],q['finished_at'],q['result_observed_at']) for q in platform],'waits':[(q['stage'],q['coverage'],len(q['waits'])) for q in col['ab_cd_wait_traces']],'completion_events':len(inter),'usage_responses':len(col['model_usage']),'tokens':col['summary']['total_tokens'],'usage_complete':usage_audit['complete']},ensure_ascii=False,indent=2))
