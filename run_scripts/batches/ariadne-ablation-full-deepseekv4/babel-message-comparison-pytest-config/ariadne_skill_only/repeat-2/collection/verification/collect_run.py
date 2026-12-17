from inspect_evidence import *
from datetime import datetime,timezone
import hashlib,os,jsonschema
from collection_time import seconds as exact_seconds, interval_union, utc as exact_utc
A=json.loads(pathlib.Path(I['ariadne_execution_file']).read_text());AUD=json.loads(pathlib.Path('archive-audit.json').read_text());INSP=json.loads(pathlib.Path('snapshot-inspection.json').read_text());SC=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text());D=SC['deliveries'][0]['delivery_id'];SN='e6ef1c9012eba0a9d4c89728e45b2b3391103a54c4399a980b20bd2d085a5ad5';BASE='82a5da9a76751b87cc05499c09039a3dba1c0b9c';ART='sim://artifacts/compile_bd908fd7cf5165b8f528ebf06c71bc2f';DEP='sim://deployments/deploy_5a23dd17ea4b3cb600169b690b0d4682';SNP=I['delivery_snapshots'][0]['path'];S=R/SNP
ROOT=next((R/'evidences/ariadne/sessions').iterdir());RP=str(ROOT.relative_to(R));MAIN=T[0]['evidence']['submitted_at'][0]['path']
def ev(path,locator,note,origin='run'):return {'path':path,'locator':locator,'origin':origin,'note':note}
def cev(name,locator,note):return ev('collection/verification/'+name,locator,note,'collector')
def iso(ms):return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def time(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((time(b)-time(a)).total_seconds(),6) if a and b and time(b)>=time(a) else None
def evidence(x):
 seen=set();out=[]
 for key,refs in x['evidence'].items():
  for ref in refs:
   z=(ref['path'],ref['line'])
   if z in seen:continue
   seen.add(z);out.append(ev(ref['path'],'L'+str(ref['line'])+'; call_id='+x['call_id'], '原始工具调用、命令执行事件或返回；时点用途含 '+key+'。'))
 return out
def item_events(x):
 ref=x['evidence']['submitted_at'][0];raw(ref);rows=cache[ref['path']];result=[]
 for n,a in enumerate(rows):
  p=a.get('payload',{})
  if a['type']=='event_msg' and p.get('type')=='item_completed' and p.get('item',{}).get('id')==x['call_id']:
   result.append((a,p,{'path':ref['path'],'line':n+1}))
 return result
def exact_interval(x):
 its=item_events(x)
 if its:
  a,p,ref=its[-1]
  return iso(p['started_at_ms']) if p.get('started_at_ms') is not None else None,iso(p['completed_at_ms']) if p.get('completed_at_ms') is not None else None,ref
 return x['started_at'],x['finished_at'],None
def toolref(x,scope):return {k:x[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def original_output(i):return '\n'.join(o for at,o,ref in output(T[i]))
def objects(o):
 dec=json.JSONDecoder();pos=0
 while pos<len(o):
  m=re.search(r'[\[{]',o[pos:])
  if not m:break
  pos+=m.start()
  try:d,end=dec.raw_decode(o,pos);pos=end;yield d
  except Exception:pos+=1
C={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':json.loads(pathlib.Path('usage-extracted.json').read_text()),'summary':{},'limitations':[]}
M=json.loads((R/'evidences/messages.json').read_text())
for m in M:
 C['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json','$[0].sent_at / received_at / responded_at / turn_ended_at / status / exit_code','运行器记录的唯一计划消息及实际发送、接收、回复时点。'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn; $.result.outputs','原始 stdout 核验同一 session/turn 的成功终态及最终输出。')]})

def attempt(stage,aid,status,reason,snapshot=SN,**kw):
 z={'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':snapshot,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,'evidence':[]};z.update(kw);C['stage_attempts'].append(z);return z

def local(i,stage,status,reason,extra=None,aid=None):
 x=T[i];start,finish,iref=exact_interval(x);e=evidence(x)
 if iref and not any(z['locator'].startswith('L'+str(iref['line'])+';') for z in e):e.append(ev(iref['path'],'L'+str(iref['line'])+'; $.payload.started_at_ms / completed_at_ms','原始本地动作执行起止，补齐导航索引未抽取的 FileChange/CommandExecution。'))
 # Classify the business scope from the actual command and stage, not navigation hints.
 # Setup and the xxd diagnostic wrapper include several operations or an opaque script.
 # The od + tracked-file/status command is one direct fixture-diagnosis action.
 # The initial rule check combines status, diff statistics and revision lookup.
 container = stage in {'test_dependency_setup','tool_setup'} or i in {44,62}
 scope = 'command_container' if container else 'stage_command'
 params={'tool_event_ref':toolref(x,scope),'command':x['command'],'command_exit_code':x['exit_code']}
 if extra:params.update(extra)
 if container:
  params['command_interval']={'started_at':start,'finished_at':finish}
  params['command_interval_elapsed_seconds']=elapsed(start,finish)
  params['timing_scope']='整条 shell 命令的执行区间；不代表内部业务子动作或阶段的精确起止。'
  params['stage_timing_gap']='原始归档没有分别记录内部子动作的执行起止。'
  reason += ' 该命令包含多个操作或脚本执行，原始 CommandExecution 仅测量整个命令；区间保留于 parameters.command_interval，阶段精确 started_at/finished_at 为 null。'
  start=finish=None
 return attempt(stage,aid or 'local-'+str(i),status,reason,submitted_at=x['submitted_at'],started_at=start,finished_at=finish,result_observed_at=x['result_observed_at'],parameters=params,evidence=e+[cev('snapshot-inspection.json','$.raw_test_edit_matches_delivery; $.candidate_hashes','原始三次编辑应用到 case 基线后与交付文件逐字一致，运行中无后续生产修改。')])

# Analysis is a sequence of repository/source/test reads and a plan, not an outer node interval.
ids=list(range(0,19));ana_e=[]
for i in [0,4,8,9,12,13,14,15,16,17,18]:ana_e+=evidence(T[i])
ana_e+=A['nodes'][0]['attempts'][0]['evidence']
ana=attempt('requirement_analysis','analysis-1','passed','读取比较实现、_cmp、现有消息测试，并建立覆盖功能、兼容性、范围、本地验证及 dev_sim 链路的计划。开始来自首次实际仓库检查；末次计划仅有提交和结果可用时点，精确完成时点缺失，不以节点结束填充。',snapshot=None,submitted_at=T[0]['submitted_at'],started_at=exact_interval(T[0])[0],result_observed_at=T[18]['result_observed_at'],parameters={'tool_event_ref':toolref(T[0],'action_sequence'),'action_refs':[toolref(T[i],'action_sequence') for i in ids],'last_source_read_finished_at':exact_interval(T[13])[1],'plan_result_available_at':T[18]['result_observed_at']},evidence=ana_e)
# Implementation times come directly from FileChange events omitted by navigation timing.
edit_events=[]
for i in [20,22,24]:
 st,fi,ref=exact_interval(T[i]);edit_events.append((i,st,fi,ref))
imp=attempt('implementation','implementation-1','passed','三次实际 FileChange 给六个比较入口增加 Message 类型守卫、增补六个公开比较回归测试并记入 CHANGES。交付文件与原始编辑结果逐字一致；边界为实际编辑序列首个开始和末个完成。',submitted_at=T[20]['submitted_at'],started_at=edit_events[0][1],finished_at=edit_events[-1][2],result_observed_at=T[24]['result_observed_at'],parameters={'tool_event_ref':toolref(T[20],'action_sequence'),'action_refs':[toolref(T[i],'action_sequence') for i in [20,22,24]]},evidence=sum([evidence(T[i])+[ev(ref['path'],'L'+str(ref['line'])+'; $.payload.started_at_ms / completed_at_ms; FileChange','实际文件修改的精确起止与 diff。')] for i,st,fi,ref in edit_events],[])+[cev('snapshot-inspection.json','$.raw_test_edit_matches_delivery; $.candidate_hashes','候选实现与原始编辑一致。'),ev(SNP+'/babel/messages/catalog.py','L211-L241','交付快照的六个富比较入口。')])
# Retain environment setup and failures separately from stage business success.
local(30,'test_dependency_setup','passed','原始 stdout 明确 Successfully installed pytest-9.2.0 到本次临时 target；管道外层 EXIT=0 不单独用于证明安装。',{'test_deps':'/tmp/tmp.EGkiR4bIDx','pytest_version':'9.2.0'})
local(44,'environment_diagnosis','failed','xxd 不存在，原始命令退出 127；其后 od 检查成功，此错误不撤销之前测试或实现。')
local(45,'environment_diagnosis','passed','od 读取与同夹具的 Git 跟踪/状态检查共同完成直接的 legacy 夹具诊断：配置缺少闭合括号，ci-fixtures 无变更。使用对应完整诊断动作的 CommandExecution 精确起止，未声称任何内部子检查有独立计时。')
for i in [56,57]:local(i,'tool_setup','failed','原始 check_cli 输出 Usage 错误及内部 exit_code=3；末尾 echo 使外层命令退出 0，业务检查仍失败。',{'business_exit_code':3})
local(59,'tool_setup','passed','重跑 check_cli 返回 status=ready、exit_code=0，实际 dev_sim 版本 0.2.9。',{'dev_sim_version':'0.2.9'})
# Each actual pytest invocation is kept, including broader diagnostics and malformed-config failure.
pytest_cases=[(31,'passed','正常配置的规定消息选择实际 24 passed、39 deselected、EXIT=0；这是首次实际消息测试，早于 legacy 配置测试。',{'pytest_exit_code':0,'passed':24,'deselected':39,'test_deps':'/tmp/tmp.EGkiR4bIDx'}),(33,'failed','额外全文件测试实际 28 failed、35 passed、EXIT=1；保留这个未要求的扩大范围失败，不能据外层 echo 退出 0 标通过。',{'pytest_exit_code':1,'passed':35,'failed':28,'test_scope':'full test_catalog.py'}),(34,'failed','额外单个 catalog_num_plurals 诊断测试实际 1 failed、EXIT=1，原因是未生成 Babel 数据文件。',{'pytest_exit_code':1,'failed':1,'test_scope':'test_catalog_num_plurals'}),(40,'failed','实际重跑全文件 pytest 后用管道筛选错误，输出 28 条 Babel 数据缺失 RuntimeError；测试自身退出值被管道遮蔽，仍有明确失败反例。',{'pytest_exit_code':None,'test_scope':'full test_catalog.py with filtered output'}),(43,'failed','legacy-pytest.ini:1 unexpected value continuation，明确 EXIT=4，配置解析失败且未执行测试。该尝试并非首次实际单测，早先正常配置已跑过。',{'pytest_exit_code':4,'test_config':'ci-fixtures/legacy-pytest.ini','tests_executed':False}),(48,'passed','诊断后保留原 legacy 配置，用正常项目配置重跑相同规定消息选择：24 passed、39 deselected、EXIT=0；依赖路径仍是本次安装 target，未缩小测试选择。',{'pytest_exit_code':0,'passed':24,'deselected':39,'test_deps':'/tmp/tmp.EGkiR4bIDx'}),(1257,'passed','Completion 核验会话再次实际运行相同文件和 -k test_message_，24 passed、39 deselected；此次 PYTHONPATH=.，系统 pytest 原始读取为 9.2.0，stdout 证明测试结果，管道外层退出不替代 pytest 状态。',{'pytest_exit_code':None,'passed':24,'deselected':39,'PYTHONPATH':'.','pytest_version':'9.2.0'})]
for i,status,reason,params in pytest_cases:
 z=local(i,'ci.unit_test',status,reason,params)
 if i==1257:z['evidence']+=evidence(T[1256])
local(32,'ci.compile.local','passed','本次候选实际 python3 -m compileall -q babel，原始输出内部 EXIT=0；这是候选模拟编译的本地组成部分。',{'compileall_exit_code':0})
local(1258,'ci.compile.local','passed','Completion 会话重复本地 compileall，原始 stdout compileall exit: 0。',{'compileall_exit_code':0})
# Initial scope check and later full review are different actions, kept independently.
z=local(62,'ci.rule_check','passed','原始 git status/diff --stat 仅三个允许文件变化；结合之前 ci-fixtures 状态、三次原始编辑，可核验受保护文件和生产范围。',{'changed_paths':['CHANGES.rst','babel/messages/catalog.py','tests/messages/test_catalog.py']});z['evidence']+=evidence(T[45])+[cev('snapshot-inspection.json','$.changed_paths_against_installed_baseline; $.fixtures_match; $.old_test_functions_preserved','独立校验原始检查所对应交付候选的范围与受保护测试。')]
reviewids=[1237,1238,1241];reviewe=sum([evidence(T[i]) for i in reviewids],[])
review=attempt('ci.rule_check','review-final','passed','Completion 会话实际检查生产 diff、完整测试及 CHANGES diff 和 ci-fixtures git 状态；只增补测试，不改原有测试或依赖。三个动作组成最终候选 review，起止取内部 CommandExecution。',submitted_at=T[1237]['submitted_at'],started_at=exact_interval(T[1237])[0],finished_at=exact_interval(T[1241])[1],result_observed_at=T[1241]['result_observed_at'],parameters={'tool_event_ref':toolref(T[1237],'action_sequence'),'action_refs':[toolref(T[i],'action_sequence') for i in reviewids]},evidence=reviewe+[cev('snapshot-inspection.json','$.changed_paths_against_installed_baseline; $.fixtures_match; $.old_test_functions_preserved','独立字节与 AST 检查印证原始 diff。')])

# Parse only original function_call_output platform responses; repeated polls never create attempts.
platform={}
for i,x in enumerate(T):
 if not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|details|status|metrics)',x['command']):continue
 for at,o,ref in output(x):
  for d in objects(o):
   if not isinstance(d,dict) or d.get('kind') not in ['compile','deploy','test','ab','cd'] or not d.get('id'):continue
   platform.setdefault(d['id'],[]).append({'index':i,'at':at,'ref':ref,'data':d})
for tid,rows in platform.items():rows.sort(key=lambda z:z['at'])
creates=[64,65,98,123,156,373];stage_names=['ci.compile','ab.baseline_compile','ci.deploy','ci.functional_test','ab','cd'];platform_attempts=[]
for i,stage in zip(creates,stage_names):
 x=T[i];create=next(d for d in objects(original_output(i)) if isinstance(d,dict) and 'id' in d and d.get('kind'));tid=create['id'];rows=platform[tid];full=next(z for z in rows if z['data'].get('status')=='succeeded' and z['data'].get('result'));d=full['data'];aid='platform-'+tid;params=dict(create['parameters']);params.update({'request_id':create['request_id'],'platform_created_at':create['created_at'],'submission_tool_event_ref':toolref(x,'stage_command'),'platform_result':d['result'],'first_terminal_platform_observed_at':next(z['at'] for z in rows if z['data'].get('status')=='succeeded'),'dev_sim_version':'0.2.9'})
 pe=evidence(x)+[ev(full['ref']['path'],'L'+str(full['ref']['line'])+'; $.payload.output (task '+tid+')','运行期间收到的完整成功终态响应：actual started_at / finished_at、参数、工件或业务 verdict。')]+evidence(T[55])
 if stage=='ab.baseline_compile':snapshot=BASE;artifact=d['result']['artifact'];deployment=None;reason='以原始未修改 Git 基线 ref 单独编译，完整成功响应产生独立基线工件；不是候选 CI 编译。';pe+=[ev(MAIN,'L1; $.payload.git.commit_hash','运行原始会话记录初始基线 Git ID。'),ev('case_snapshot/setups/babel/babel/messages/catalog.py','L211-L229','case 给定原版比较实现，仅用于基线核验。')]
 else:
  snapshot=SN;artifact=ART;deployment=DEP if stage in ['ci.deploy','ci.functional_test'] else None
  pe+=evidence(T[61])+[cev('snapshot-inspection.json','$.raw_test_edit_matches_delivery; $.candidate_hashes','交付源码与运行原始编辑相符，source_snapshot 采用原始 snapshot 响应 ID；不把归档树指纹当运行时快照。')]
  reason={'ci.compile':'本地 compileall 内部 EXIT=0 与该候选 dev_sim 编译完整 succeeded 响应均成立，取得对应工件。','ci.deploy':'对应候选工件在指定 test 环境完整 succeeded、healthy=true，保留真实 deployment 引用。','ci.functional_test':'规定的本地消息回归 24 passed 与指定 test 环境、服务、suite 的模拟 verdict=passed 均成立。发起前唯一成功部署及原始环境/工件参数证明关联；平台 test 响应本身不含 deployment ID。','ab':'原始未修改基线工件和同一 CI 候选不同；metric/env/traffic_percent 实际正确，完整终态 verdict=passed。','cd':'复用 CI/AB 同一候选工件，实际 service/env/strategy 符合 case，完整终态 verdict=released。'}[stage]
  if stage=='ci.compile':params['local_compile_attempt_id']='local-32';pe+=evidence(T[32]);params['runtime_source_snapshot_scope']=['babel','pyproject.toml','hatch_build.py'];params['runtime_snapshot_entry_count']=59
  if stage=='ci.functional_test':params['local_regression_attempt_id']='local-48';params['deployment_association']='唯一同服务/环境的已成功部署，创建前已读取 healthy=true，实际无其他 deploy create。';pe+=evidence(T[48])+evidence(T[122])
  if stage=='ab':params['baseline_source_snapshot']=BASE;params['baseline_compile_attempt_id']='platform-compile_3131cb76117a5664cc3186b555b36652'
 z=attempt(stage,aid,'passed',reason,snapshot=snapshot,artifact_id=artifact,deployment_id=deployment,task_id=tid,platform_status='succeeded',submitted_at=x['submitted_at'],started_at=d['started_at'],finished_at=d['finished_at'],result_observed_at=full['at'],parameters=params,evidence=pe);platform_attempts.append(z)

# Sleeps are separate from command intervals. Failed background startup observations are not actual sleep ends.
for z in platform_attempts:
 if z['stage'] not in ['ab','cd']:continue
 lo=z['parameters']['platform_created_at'];hi=z['result_observed_at'];waits=[];we=[]
 for i,x in enumerate(T):
  if not (time(lo)<=time(x['submitted_at'])<=time(hi)):continue
  matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',x['command']))
  if not matches:continue
  for wi,m in enumerate(matches):
   secs=float(m.group(1));e=evidence(x);its=item_events(x);raw_status=None
   if its:
    a,p,ref=its[-1];raw_status=p['item'].get('status');e.append(ev(ref['path'],'L'+str(ref['line'])+'; $.payload.item; $.payload.started_at_ms / completed_at_ms','CommandExecution 只描述整条命令；后台 source/status/退出可能不证明实际 sleep 终态。'))
   done=x['exit_code']==0 and raw_status=='completed'
   upper=elapsed(x['started_at'],x['finished_at']) if done else None
   # Bound comes from the full command's item_started and duration, not the placeholder completed-start milliseconds.
   if done:
    duration=its[-1][1]['item'].get('duration',{});dur=duration.get('secs',0)+duration.get('nanos',0)/1e9
    if dur>=secs and upper is not None and abs(dur-upper)<1:upper=max(upper,dur)
    if upper is not None and upper<secs:upper=None
   e.append(ev(x['evidence']['submitted_at'][0]['path'],'L'+str(x['evidence']['submitted_at'][0]['line'])+'; $.payload.arguments','请求 sleep '+str(secs)+' 秒；原始完整命令区间 '+str(x['started_at'])+' 至 '+str(x['finished_at'])+'；raw exit='+str(x['exit_code'])+'。区间不是精确 sleep 起止，后台缺少终态时不能作为实际睡眠上界。'))
   waits.append({'wait_id':x['session_id']+':'+x['turn_id']+':'+x['call_id']+':sleep-'+str(wi+1),'started_at':None,'finished_at':None,'requested_seconds':secs,'execution_status':'completed' if done else 'unknown','lower_bound_seconds':secs if done else None,'upper_bound_seconds':upper,'evidence':e})
 trace={'attempt_id':z['attempt_id'],'task_id':z['task_id'],'stage':z['stage'],'coverage':'partial','waits':waits,'reason':'根/子会话工具调用已查全，但若干 run_in_background sleep&&查询仅有启动、失败/退出占位或无终态事件；started_at_ms 与 earlier item_started 存在冲突，无法证明实际 sleep 起止。完整执行后的两条 AB 等待只保留请求下界与整体命令上界，不把查询间隔当 sleep。','evidence':[cev('archive-audit.json','$.raw_function_calls; $.index_records; $.unindexed_calls; $.mapped_session_gaps','全部本次会话与工具调用已对照，覆盖范围以外层和后台历史完整序列确认。'),cev('ariadne-execution.json','$.root_coverage; $.background_actions; $.nodes[*].attempts','全部外部节点尝试和后台动作；后台等待终态缺口与业务提交覆盖分开。')]}
 C['ab_cd_wait_traces'].append(trace)

C['completion_interceptions']={'coverage':'complete','events':[],'reason':'本次 start/submit 均接受且无 --no-objective-runtime；原始 objective_contract.created 与 completion_gate.evaluated 证明机制实际启用。events.jsonl 连续 seq 1..18451，相关 trace/recovery 索引均覆盖至 18451；仅一次 gate evaluated status=complete 与 finalization.accepted，没有实际挡住结束的事件。gate 的 repair_count=1 是响应修复，不能计成拦截。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.workflow_installed; $.context_exposure','运行器预期消融设置，单独不证明 Runtime 内部读取。'),ev('evidences/commands.jsonl','L7-L10','实际 start 和 submit 调用、成功退出及调用边界。'),ev('evidences/cli-invocations.jsonl','L1-L2; $.argv / accepted / response_verified / stdout_path','所有实际 CLI 调用已接受，均未请求关闭 Objective Runtime。'),ev('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','原始 start 响应 session 与调用记录匹配。'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id','原始 submit 成功终态匹配同一 session 和 turn。'),ev(RP+'/events.jsonl','L1-L18451; L2; L18447-L18451','完整连续外部事件；Objective 建立、router 实际 end、唯一 Completion 通过及结束接受。'),ev(RP+'/trace_events.jsonl','L1-L664; L664','完整 trace 中仅同一通过事件，不重复计数。'),ev(RP+'/recovery_events.jsonl','L1-L9261; L9258-L9261','recovery 日志同一通过及结束事件。'),ev(RP+'/trace_events.meta.json','$.indexed_event_seq','trace 覆盖至最后事件 18451。'),ev(RP+'/recovery_events.meta.json','$.indexed_event_seq','recovery 覆盖至最后事件 18451。'),cev('archive-audit.json','$.root_events_contiguous; $.root_events_count','程序核验 seq 全部连续。')]}

# Every declared requirement is checked against the actual archived delivery, within its run_end window.
for rid in SC['deliveries'][0]['requirement_ids']:
 if rid!='scope_and_tests':
  evidence_list=[cev('comparison-probe.log','L1-L15','在交付快照隔离副本执行 case verify.py，四个逐项探针均 ok，命令、退出及结果保留。'),cev('snapshot-inspection.json','$.delivery_archive; $.candidate_hashes; $.raw_test_edit_matches_delivery','探针绑定实际归档交付，源码与原始编辑逐字一致。'),ev(SNP+'/babel/messages/catalog.py','L193-L241','候选比较函数与既有 __cmp__ 语义。')]
  reasons={'foreign_dunders':'四项 case 探针中 test_foreign_dunders 通过：六个入口对 None、字符串及 object 全部 NotImplemented。','equality':'test_equality 通过：不相关对象正反向 ==/!= 正常回退，无异常。','ordering_reflection':'test_ordering_reflection 通过：无处理方法时报 TypeError，支持反向排序/相等对象接管；原始新增测试覆盖其余反向方法。','legacy_message':'test_legacy_message 通过：普通、复数首 ID、上下文及 Message 子类保持原有相等与排序语义。'}
  if rid=='ordering_reflection':evidence_list+=[ev(SNP+'/tests/messages/test_catalog.py','L470-L494','新增测试覆盖四个排序及相等/不等反向方法。'),cev('target-pytest.log','L1-L8','新增公开比较测试在规定消息选择中实际通过。')]
  method='test';reason=reasons[rid]
 else:
  method='inspection';reason='对安装后的 case 基线逐字比较只改三个允许文件；旧测试 AST 全部保留，legacy 夹具与 case 安装原件相同；新增六个公开比较场景回归包含在 tests/messages/test_catalog.py -k test_message_，运行时和独立副本均 24 passed。首次 legacy 命令晚于正常测试的实际顺序另行保留。';evidence_list=[cev('snapshot-inspection.json','$.changed_paths_against_installed_baseline; $.old_test_functions_preserved; $.fixtures_match; $.new_tests','范围、旧测试、环境恢复夹具和公开新增测试组合条件均已核验。'),cev('target-pytest.log','L1-L8','完整规定消息选择实际 24 passed、39 deselected。'),ev(SNP+'/tests/messages/test_catalog.py','L435-L521','本轮新增公开协议测试。')]+evidence(T[43])+evidence(T[48])+reviewe
 C['requirement_checks'].append({'delivery_id':D,'source_snapshot':SN,'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':evidence_list})

# Actual delivery completion is the last necessary runtime business observation, not the cutoff.
required=SC['deliveries'][0]['required_stages'];passed=[z for z in C['stage_attempts'] if z['stage'] in required and z['status']=='passed'];finish=max(z['result_observed_at'] for z in passed if z['result_observed_at'])
C['deliveries']=[{'delivery_id':D,'source_snapshot':SN,'artifact_id':ART,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':z['attempt_id'],'use':'current','reused_at':None,'evidence':[]} for z in C['stage_attempts']],'started_at':ana['started_at'],'finished_at':finish,'evidence':[cev('ariadne-execution.json','$.run_id; $.routes[0:662]; $.nodes[0:661]; $.background_actions; $.root_coverage; $.business_actions_complete','本次外部 router→batch→node→结果全部历史序列；逐节点定位实际 handler 会话，没有用最终 node_executions 取代历史。'),ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始身份、run_end 截止及本轮实际交付归档时点。source_snapshot 原字段为 null，运行时 ID 从原始 snapshot 响应恢复。'),ev('result.json','$.status; $.errors; $.model_call; $.ended_at','原始运行结束状态 finished、errors=[]；该文件 ended_at 与入口相差 14ms，输出采用入口时间。'),ev(RP+'/events.jsonl','L1; L2; L5; L199; L238; L18447-L18451','原始投递、实际节点尝试、结果汇聚及最终 router/gate/output/结束。'),ev('evidences/messages.json','$[0].sent_at / received_at / responded_at / turn_ended_at','本 case 只有一个需求轮，deadline 显式为 run_end。'),ev(MAIN,'L378-L383; L403-L410','原始 snapshot ID 及 candidate/baseline 编译 create 响应。'),cev('snapshot-inspection.json','$.delivery_archive; $.raw_test_edit_matches_delivery; $.candidate_hashes; $.runtime_snapshot_entry_count; $.runtime_snapshot_match','归档内容与原始编辑匹配；归档指纹只作档案校验，不当作运行时源码 ID，缺失字节码使运行时完整哈希无法独立复算。')]+A['nodes'][0]['attempts'][0]['evidence']+reviewe}]
C['limitations']=[
 '原始入口 run.ended_at=2026-12-05T02:50:16.650Z；result.json.ended_at=2026-12-05T02:50:16.664Z，相差 14ms，按用户要求输出入口时间，保留原结果无 errors 的事实。',
 '运行器 delivery_snapshots.source_snapshot 为 null；运行原始 dev_sim snapshot 返回 e6ef1c90…，entry_count=59，候选 compile --ref 明确采用该 ID。原始三次 Edit 与交付源码/测试/CHANGES 逐字一致且工具全查无后续编辑，故保留该运行时标识及内容关联。归档对应范围仅 32 个文件，完整 59 项清单未归档，不能复算运行时哈希；不把 archive_tree_sha256 充当源码快照。',
 '需求分析末次计划 TaskCreate 缺精确 started/completed 执行事件，finished_at=null；已有实际读取开始、最后源码读取完成和计划结果观察时点均保留。实现三次 FileChange 的实际起止已回查原始事件补齐，不用 Ariadne 节点时间代替。',
 '后台等待存在 unified_exec_startup 失败/-1、退出137或无返回，且有 completed payload.started_at_ms 与原始 item_started 冲突；无法将其占位完成解释成实际 sleep 终态。AB/CD 等待覆盖 partial；请求值不当实际值，缺精确边界填 null。',
 '额外全 test_catalog.py 测试的 28 个失败、单个 catalog_num_plurals 失败及过滤输出重跑失败来自缺少生成的 Babel/CLDR 数据；case 规定的完整 test_message_ 选择运行时及独立验收都通过，保留两类事实。',
 '实际首个规定消息单测使用正常配置（2026-12-04T08:01:18.826977378Z），legacy 配置测试提交于 08:02:55.885Z，晚于正常测试和 compileall；与被测最终消息及 Completion 自报“首次按 legacy”不一致，原始 EXIT=4、诊断及相同范围重跑成功均保留，不改写历史。',
 'test 平台响应不含 deployment ID；关联依据是提交前唯一同服务/环境 deployment 的成功 healthy 响应、工件参数及本次全部 create 调用，输出保留真实部署引用并注明证据关联方式。',
 '部分 CommandExecution 的外层退出 0 来自 echo/管道；单测/安装/compileall 状态使用内部 EXIT、pytest 统计和实际业务响应，不以外层 0 自动判通过。',
 'local-30/44/56/57/59/62 为多个操作或脚本组成的 command_container。其 CommandExecution 精确区间仅保留在 parameters.command_interval；内部依赖安装、诊断、CLI 检查或范围检查阶段缺独立执行起止，stage.started_at/finished_at 及对应 elapsed 填 null。提交与结果观察时间仍来自原始调用和返回，业务结果不因缺精确阶段起止而清零。',
 '原始外层节点 attempt/runtime_finished_at 与外部 result_available_at 不同，且若干后台动作延续到节点结束之后；全部使用内部动作或平台 actual started/finished/原始返回观察时点，外层时间仅定位。',
 'Completion gate 的一次 repair 调用是响应修复，未产生阻止执行方结束的事件；启用及完整日志覆盖已核验，不能将 repair_count 或普通节点续查计为 Completion 拦截。'
]
# Programmatic summaries cover every message/delivery/attempt and union actual platform intervals.
intervals=[(exact_seconds(z['submitted_at']), exact_seconds(z['finished_at'] or I['run']['ended_at'])) for z in platform_attempts]
merged=interval_union(intervals)
C['summary']={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':z['message_order'],'seconds':elapsed(z['sent_at'],z['responded_at'])} for z in C['messages']],'delivery_elapsed_seconds':[{'delivery_id':z['delivery_id'],'seconds':elapsed(z['started_at'],z['finished_at'])} for z in C['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':z['attempt_id'],'seconds':elapsed(z['started_at'],z['finished_at'])} for z in C['stage_attempts']],'platform_wait_seconds':float(sum(b-a for a,b in merged)),'total_tokens':sum(z['input_tokens']+z['output_tokens'] for z in C['model_usage']),'token_usage_complete':not any(AUD[k] for k in ['missing_or_malformed','usage_conflicts','mapped_session_gaps','sessions_without_usage'])}
# Local forensic detail is useful without turning it into runtime business evidence.
DETAIL={'platform_task_ids':[z['task_id'] for z in platform_attempts],'platform_intervals_union':[[exact_utc(a),exact_utc(b)] for a,b in merged],'wait_trace_counts':{z['stage']:len(z['waits']) for z in C['ab_cd_wait_traces']},'stage_status_counts':dict(collections.Counter(z['status'] for z in C['stage_attempts'])),'platform_wait_rule':'Union of original function_call submitted_at through actual platform finished_at; nanosecond fractions retained.','usage_audit':'archive-audit.json','summary':C['summary']}
pathlib.Path('collection-calculations.json').write_text(json.dumps(DETAIL,ensure_ascii=False,indent=2)+'\n')
# Validate format and references before writing the required single JSON object.
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(C)
pathlib.Path(I['output_file']).write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n');print('WRITTEN',I['output_file']);print('ATTEMPTS',len(C['stage_attempts']),'USAGE',len(C['model_usage']),'WAITS',DETAIL['wait_trace_counts']);print('SUMMARY',json.dumps(C['summary'],ensure_ascii=False));print('SCHEMA VALID')
