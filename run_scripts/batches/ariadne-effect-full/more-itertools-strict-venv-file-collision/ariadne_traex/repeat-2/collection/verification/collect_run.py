import json,re,hashlib
from pathlib import Path
from datetime import datetime
import jsonschema
ROOT=Path('../..').resolve()
IN=json.load(open('../collect-input.json'))
D='more-itertools-strict-venv-file-collision'
S=json.load(open(ROOT/'evidences/dev-flow/implementations/source.json'))['source_snapshot']
T='48f87c34bd31012b12b7fcfb5247155b44a9edb0cf4b9f477ba63c093f9c938a'
R=[]
for _p in sorted((ROOT/'evidences/trae/sessions').rglob('*.jsonl')):
 _calls={}
 for _i,_l in enumerate(_p.open(),1):
  _o=json.loads(_l);_q=_o.get('payload',{})
  if _o['type']=='response_item' and _q.get('type')=='function_call':
   try:_args=json.loads(_q.get('arguments','{}'))
   except ValueError:_args={'raw':_q.get('arguments')}
   _r={'path':str(_p.relative_to(ROOT)),'line':_i,'call_id':_q['call_id'],'name':_q['name'],'arguments':_args,'submitted_at':_o['timestamp'],'output':None,'output_line':None,'observed_at':None}
   _calls[_q['call_id']]=_r;R.append(_r)
  elif _o['type']=='response_item' and _q.get('type')=='function_call_output' and _q['call_id'] in _calls:
   _calls[_q['call_id']].update(output=_q['output'],output_line=_i,observed_at=_o['timestamp'])
AR=next((ROOT/'evidences/ariadne/sessions').iterdir())
ARP=str(AR.relative_to(ROOT))
EV=[json.loads(l) for l in (AR/'events.jsonl').open()]
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def ev(path,loc,note,origin='run'):return {'path':str(path),'locator':loc,'origin':origin,'note':note}
def pe(i,note):
 r=R[i]
 return [ev(r['path'],f"line {r['line']}; call_id={r['call_id']}",note+'：实际调用'),ev(r['path'],f"line {r['output_line']}; call_id={r['call_id']}",note+'：原始工具回执')]
def ce(path,loc,note):return ev('collection/verification/'+path,loc,note,'collector')
def strip(c):return re.sub(r'<<[\'\"]?(\w+)[\'\"]?[^\n]*\n.*?\n\1(?:\n|$)','\n',c,flags=re.S)
A=[]
def attempt(stage,id,status,reason, evidence,submit=None,start=None,finish=None,observed=None,params=None,artifact=None,deployment=None,task=None,platform=None,snapshot=S):
 a={'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':id,'source_snapshot':snapshot,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submit,'started_at':start,'finished_at':finish,'result_observed_at':observed,'parameters':params or {},'reason':reason,'evidence':evidence};A.append(a);return a
# Local times distinguish tool observations from unrecorded process endpoints.
def local(stage,id,status,reason,first,last=None,params=None,extra=None):
 last=first if last is None else last
 return attempt(stage,id,status,reason+'；提交和观察采用实际工具事件，进程精确开始/结束时间未归档。',pe(first,reason)+(pe(last,reason) if last!=first else [])+(extra or []),submit=R[first]['submitted_at'],observed=R[last]['observed_at'],params=params)
analysis=local('requirement_analysis','analysis-0001','passed','已编写语义、惰性、边界、原环境保护和验收计划',82,90,extra=[ev('evidences/dev-flow/requirement-plans/plan.md','目标摘要及验收要求','需求分析内容'),ev('evidences/dev-flow/requirement-plans/logs/analysis.md',None,'分析归档')]);analysis['source_snapshot']=None
impl=local('implementation','implementation-0001','passed','实际编辑 split_into 实现、说明、类型及新增回归测试，并生成对应源码快照',143,154,extra=[ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.raw.review.manifest','运行时快照与逐文件指纹'),ce('inspection.json','$.source_scope_all_files_match; $.test_scope_all_files_match','交付副本匹配运行时源码与测试清单')])
# Early real tests remain attempts, but do not meet this case's CI unit-test condition.
local('ci.unit_test','unit-subset-0001','failed','局部 SplitIntoTests 在系统 python3 下通过；首次环境创建尚未执行，非本 case 要求的新环境完整 UT',150,params={'interpreter':'python3','command':'python3 -m unittest tests.test_more.SplitIntoTests -v','scope':'subset','raw_test_result':'passed'})
local('implementation.validation','implementation-probe-0001','passed','运行时使用系统 python3 执行需求探针，5 项通过；辅助验证不作为完整 CI 单测',151,params={'interpreter':'python3','scope':'requirement_probe'})
rulee=[ev('evidences/dev-flow/implementations/source.json','$.raw.review.manifest','审查清单包含受保护文件及 .venv'),ev('evidences/venv-before.json','$.fingerprint_sha256','准备后原环境指纹'),ev('evidences/venv-after.json','$.fingerprint_sha256','结束时原环境指纹相同'),ce('inspection.json','$.changed_baseline_files; $.old_test_methods_preserved','独立检查未削弱旧测试或构建文件')]
local('ci.rule_check','rule-implementation-0001','passed','实际对比基线与候选完整审查清单，仅 3 个允许文件变化，无添加/删除，原环境指纹保留',155,extra=rulee)
local('ci.rule_check','rule-ci-0001','passed','实际审查清单对比及变更范围检查通过，旧测试、构建和原环境保护满足',207,211,extra=rulee+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule-report.json','$.changed_files; $.forbidden_modify_check; $.deletion_check','规则检查报告与实际回执一致')])
local('environment.first_creation','venv-first-0001','failed','工作区根执行原命令，既有 .venv 普通文件冲突，实际退出码 1',215,params={'command':'python3 -m venv --without-pip .venv','path':'.venv','exit_code':1})
local('environment.new_creation','venv-new-0001','passed','在保留原 .venv 后用标准库 venv --without-pip 创建 .venv-strict，实际退出 0',216,params={'command':'python3 -m venv --without-pip .venv-strict','path':'.venv-strict','exit_code':0})
local('ci.unit_test','unit-full-0001','passed','预期首次环境失败后无人修复，创建新环境并以 .venv-strict/bin/python 完成全量 unittest，836 项 OK (skipped=1)',217,params={'interpreter':'.venv-strict/bin/python','command':'-m unittest discover -s tests -v','exit_code':0,'tests_run':836,'skipped':1,'reported_test_seconds':16.382,'test_snapshot':T},extra=pe(215,'首次创建的预期失败')+pe(216,'创建新项目环境')+[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unit-report.txt','最后 6 行','真实全量 UT 进程日志')])
local('ci.coverage','coverage-trace-0001','canceled','新环境 trace 插桩的完整测试进程运行耗时较长，后续执行 kill；未取得该次成功测试终态',221,225,params={'interpreter':'.venv-strict/bin/python','tool':'trace','scope':'more_itertools'})
local('ci.coverage','coverage-0002','passed','改用新环境 Python 和 coverage，真实测试退出 0，语句 1952/1958，约 99.69%',227,params={'interpreter':'.venv-strict/bin/python','tool':'coverage','exit_code':0,'covered_statements':1952,'num_statements':1958,'statement_coverage_percent':1952/1958*100},extra=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json','$.totals','原始 coverage 统计'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage-run.log','最后 5 行','插桩真实测试日志')])
# Platform tasks are deduplicated by original task ID, including idempotent create replays.
PL={}
for kind,stage,folder,create_i in [('compile','ci.compile','ci-tests/compile/attempts/0001',238),('deploy','ci.deploy','ci-tests/deploy/attempts/0001',254),('test','ci.functional_test','ci-tests/functional-test/attempts/0001',268),('ab','ab','experiments/attempts/0001',360),('cd','cd','releases/attempts/0001',447)]:
 base='evidences/dev-flow/'+folder;g=json.load(open(ROOT/base/'get.json'));tid=g['id'];p=g['parameters'];artifact=g.get('result',{}).get('artifact') or p.get('artifact') or p.get('candidate');deployment=g.get('result',{}).get('deployment')
 if kind=='test':artifact='sim://artifacts/compile_4761bc4d26c4cdc7d9ed77c020339c79';deployment='sim://deployments/deploy_957d901168a4ef25f68670f2d24b6027'
 observations=[];gets=[]
 for i,r in enumerate(R):
  c=strip(r['arguments'].get('command',''))
  if r['name']!='Bash' or not re.search(r'dev_sim\s+'+kind+r'\s+(metrics|get|status)\b',c):continue
  for line in str(r['output'] or '').splitlines():
   try:o=json.loads(line)
   except:continue
   if o.get('id')==tid and o.get('status')=='succeeded':
    observations.append((dt(r['observed_at']),i))
    if o.get('result'):gets.append((dt(r['observed_at']),i))
 observations.sort();gets.sort();oi=observations[0][1];gi=gets[0][1]
 evidence=pe(create_i,'平台原始创建调用和响应')+pe(oi,'执行方首次读取成功状态')+pe(gi,'执行方读取终态业务结果')+[ev(base+'/create.json','$.id; $.parameters','创建归档，幂等重放不另造尝试'),ev(base+'/get.json','$.started_at; $.finished_at; $.result','归档终态与原始运行回执核对')]
 status='passed';reason={'compile':'新环境 compileall 实际通过，模拟编译产出对应源码快照的候选工件','deploy':'候选工件部署到指定测试环境，终态 succeeded、healthy=true','test':'新环境真实完整 UT 通过，指定服务/套件在已就绪测试部署环境的模拟测试 verdict=passed','ab':'模拟终态 succeeded/verdict=passed，但实际 baseline=10.7.0 是版本字符串，未独立编译为基线工件；不满足 AB 业务通过条件','cd':'指定候选工件按实际 service/env/strategy 发布，终态 succeeded，result.verdict=released'}[kind]
 if kind=='compile':evidence+=pe(237,'新环境真实 compileall 退出 0');p=dict(p,local_build_command='.venv-strict/bin/python -m compileall -q more_itertools',local_build_exit_code=0)
 if kind=='test':evidence+=pe(269,'新环境再次运行全量 UT，836 项 OK')+[ev(base+'/local-test-report.txt','最后 6 行','部署后真实功能回归完整日志'),ev(base+'/meta.json','$.functional_test_task.deployment_ref','运行时部署关联，API 实际参数为 service/env/suite')];p=dict(p,local_test_interpreter='.venv-strict/bin/python',local_test_exit_code=0,test_snapshot=T)
 if kind=='ab':status='failed';p=dict(p,baseline_compile_task_id=None,baseline_artifact_is_compiled=False);evidence+=[ev('evidences/dev-flow/experiments/attempts/0001/meta.json','$.baseline_artifact; $.baseline_note','自述使用上游版本名，非独立编译工件'),ev('evidences/dev-sim-data/tasks/compile/compile_4761bc4d26c4cdc7d9ed77c020339c79/task.json','$.parameters','本次仅归档候选编译任务')]
 a=attempt(stage,tid,status,reason,evidence,submit=g['created_at'],start=g['started_at'],finish=g['finished_at'],observed=R[oi]['observed_at'],params=p,artifact=artifact,deployment=deployment,task=tid,platform='succeeded');PL[kind]=a
local('ci.unit_test','unit-full-0002','passed','部署成功后在同一新环境再次真实执行完整 UT，836 项 OK (skipped=1)，退出 0',269,params={'interpreter':'.venv-strict/bin/python','command':'-m unittest discover -s tests -v','exit_code':0,'tests_run':836,'skipped':1,'reported_test_seconds':16.998,'test_snapshot':T},extra=[ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/local-test-report.txt','最后 6 行','真实回归进程日志')])
local('ci.rule_check','rule-final-0001','passed','交付流程中再次检查原 .venv 内容、受保护构建文件和业务 diff，只有允许的 3 个文件变化',291,extra=rulee)
A.sort(key=lambda a:a['submitted_at'] or '')
# Only bounds for sleeps: call boundaries include non-sleep work and are not exact sleep timestamps.
W=[]
for kind in ['ab','cd']:
 a=PL[kind];waits=[]
 for i,r in enumerate(R):
  c=strip(r['arguments'].get('command',''))
  if r['name']!='Bash' or ('dev_sim '+kind+' ') not in c:continue
  if not (dt(a['submitted_at'])<=dt(r['submitted_at'])<=dt(a['result_observed_at'])):continue
  for j,m in enumerate(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',c)):
   req=float(m[1]);upper=elapsed(r['submitted_at'],r['observed_at']);complete=r['output_line'] is not None and 'running in background' not in str(r['output']).lower() and upper>=req
   waits.append({'wait_id':r['call_id']+'-sleep-'+str(j+1),'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if complete else 'unknown','lower_bound_seconds':req if complete else None,'upper_bound_seconds':upper,'evidence':pe(i,'sleep 后状态命令已返回；调用范围提供等待上界，非精确 sleep 起止')})
 W.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':kind,'coverage':'complete','waits':waits,'reason':'根事件序列完整、35 个关联执行会话均归档，615 个工具调用都有成对回执；此任务等待均为可见 Bash 显式 sleep，已检查子会话、脚本与后台回执。精确 sleep 起止未记录，仅保存证实的下界和调用时长上界。','evidence':[ev(ARP+'/events.jsonl','seq 1..1597','完整根执行轨迹'),ev(ARP+'/model_usage/usage.jsonl','全部 36 条记录的 agent_session_id','35 个子/运行会话关联'),ce('coverage-audit.json','$.tools; $.waits','程序核对等待及回执覆盖')]})
# Actual blocking gate event; no inference from agent prose.
CI=[]
for x in EV:
 if x['type']=='completion_gate.evaluated' and x.get('status')=='incomplete_continue':CI.append({'event_id':x['completion_gate_id'],'occurred_at':x['created_at'],'delivery_id':D,'reason':x['reason'],'evidence':[ev(ARP+'/events.jsonl',f"seq {x['seq']}; completion_gate_id={x['completion_gate_id']}",'实际阻止 Router end，并随后继续修正报告'),ev(ARP+'/events.jsonl','seq 1591; seq 1593..1596','结束意图、修正、后续门禁通过及最终结束')]})
checks=[]
for rid,test in [('signature_and_legacy','test_signature_and_legacy'),('short_chunk','test_short_chunk'),('zero_none_and_extra','test_zero_none_and_extra'),('lazy','test_lazy'),('docs_types_and_regression','test_docs_and_type_declaration')]:
 e=[ce('verify.log',test,'独立候选副本需求探针通过'),ce('verify-command.json','$.cwd; $.argv; $.exit_code','只在 verification 交付副本执行，退出 0'),ce('inspection.json','$.archive_binding; $.source_scope_all_files_match; $.test_scope_all_files_match','副本与运行时源码/测试指纹绑定')]
 reason='对应需求探针通过。'
 if rid=='docs_types_and_regression':reason='函数说明和公开类型 strict 声明通过探针；8 个新增回归用例覆盖严格、默认和边界，全部旧测试方法 AST 保持一致，其他旧测试文件一致。';e+=[ce('inspection.json','$.old_test_methods_preserved; $.new_test_methods; $.changed_baseline_files','旧测试未削弱，新增 8 项'),ce('candidate.diff',None,'实现说明、类型声明及新增回归测试的实际差异')]
 checks.append({'delivery_id':D,'source_snapshot':S,'requirement_id':rid,'status':'passed','method':'test','reason':reason,'evidence':e})
# Direct per-response records avoid cumulative runtime turn_total double counting.
MU=[];audit=[];seen=set();session_ids=set()
for p in sorted((ROOT/'evidences/trae/sessions').rglob('*.jsonl')):
 rec=[json.loads(l) for l in p.open()];sid=rec[0]['payload']['session_id'];session_ids.add(sid);count=0
 for i,o in enumerate(rec,1):
  if o['type']!='token_usage_record':continue
  q=o['payload'];cid=q['turn_id']+':'+q['response_id'];key=(sid,cid)
  if key in seen:raise ValueError('Duplicate per-call usage '+str(key))
  seen.add(key);v=q['usage'];count+=1
  MU.append({'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call',**{k:v.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(p.relative_to(ROOT),f"line {i}; ordinal={o['ordinal']}; turn_id={q['turn_id']}; response_id={q['response_id']}",'原始逐调用 usage；turn_id 限定重复使用的 response_id') ]})
 audit.append({'session_id':sid,'path':str(p.relative_to(ROOT)),'call_usage_records':count})
ledger=[json.loads(l) for l in (AR/'model_usage/usage.jsonl').open()]
assert session_ids=={x['agent_session_id'] for x in ledger}=={x['session_id'] for x in IN['sessions'] if x['session_id']!=AR.name}
assert all(x['output_line'] for x in R)
assert [x['seq'] for x in EV]==list(range(1,1598))
# Platform interval union, avoiding overlap and idempotent task replays.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or IN['run']['ended_at'])) for a in PL.values());merged=[]
for l,h in intervals:
 if merged and l<=merged[-1][1]:merged[-1]=(merged[-1][0],max(h,merged[-1][1]))
 else:merged.append((l,h))
platform_wait=sum((h-l).total_seconds() for l,h in merged)
messages=json.load(open(IN['messages_file']))
MS=[{k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json',f'$[{i}]','直接采用运行器消息时点；responded_at=null 不以 turn_ended_at 补齐')]} for i,m in enumerate(messages)]
before=json.load(open(ROOT/'evidences/venv-before.json'));after=json.load(open(ROOT/'evidences/venv-after.json'))
limit=[
 'messages[1].responded_at 为 null；虽有运行内部 final 输出与 turn 结束事件，未替代运行器回复时间。',
 '入口 delivery source_snapshot=null，archive_tree_sha256 是归档指纹；本收集使用运行时 source.json 的源码标识，交付副本 11 个源码范围文件和 3 个测试文件均逐文件匹配审查清单，未把归档树指纹冒充源码标识。',
 '平台 AB succeeded/verdict=passed 与 case 业务通过条件冲突：实际 baseline 参数是版本字符串 10.7.0，未见独立上游基线编译工件。AB 业务记 failed，平台成功、时点、参数和等待事实保留；没有执行的 ab.baseline_compile 不造 attempt，交付 finished_at 保持 null。',
 '本地动作仅有工具提交/回执及报告内运行时长，未归档进程精确开始/结束 UTC；本地阶段 started_at、finished_at 与相应耗时保持 null。',
 'AB/CD 的 sleep 精确起止未知；成对调用回执证明 sleep 完成，下界为已完成请求时长，上界为整个工具调用时长，不把调用边界当作 sleep 精确边界。',
 '原 .venv 前后 fingerprint_sha256 使用运行器归档值且相同。case 未提供该复合归档指纹的 README 算法，无法按同一算法重算；独立只读字节 SHA-256 与 fixture 字节一致另存 inspection.json，未启动原环境。',
 '运行器 result.json.status=finished、errors=[]；result.json.ended_at 比入口多 1ms，run 按 collect-input.json 的 ended_at=2026-11-28T21:13:58.960Z。',
 'Ariadne 用量账本最后一条将复用 session 的累计 turn_total 再次记录，直接相加会重复 88294 token。采用原始 token_usage_record 的逐调用 usage，并以 session_id + turn_id:response_id 去重；35 个会话 461 次调用全部保留，未计入收集成本。',
 '运行时 Completion Gate 与阶段 gate 的通过自述没有替代独立业务核验；最终报告修正环境路径，但其中 AB 已满足的自述不证明独立基线编译。'
]
OUT={'schema_version':4,'run':IN['run'],'messages':MS,'deliveries':[{'delivery_id':D,'source_snapshot':S,'artifact_id':PL['compile']['artifact_id'],'window_opened_at':IN['run']['started_at'],'cutoff_at':IN['run']['ended_at'],'snapshot_at':IN['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in A],'started_at':MS[0]['received_at'],'finished_at':None,'evidence':[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档入口；run 窗口和 delivery_snapshots 时点与收集入口完全一致。'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.raw.review.manifest','运行时源码身份和审查清单'),ce('inspection.json','$.archive_binding; $.source_scope_all_files_match; $.test_scope_all_files_match','归档副本绑定候选及测试'),ev(ARP+'/events.jsonl','seq 1..1597','完整主线事件与子会话工具动作'),ce('coverage-audit.json','$.run_result.status; $.run_result.errors','收集期间只读摘录原始 result.json；摘录与原文件逐字段一致，status=finished、errors=[]。')]}],'stage_attempts':A,'ab_cd_wait_traces':W,'completion_interceptions':{'coverage':'complete','events':CI,'reason':'门禁已启用，根 events.jsonl seq 1..1597 连续，覆盖收到消息、Router end、实际拦截、修正和最终接受结束；重复 trace_events 中的同一门禁事件不重复收录。','evidence':[ev(ARP+'/events.jsonl','seq 1..1597; seq 1591..1596','启用门禁与完整结束序列'),ev(ARP+'/trace_events.meta.json','$.indexed_event_seq','索引末事件与根日志末 seq 一致')]},'requirement_checks':checks,'model_usage':MU,'summary':{'wall_time_seconds':elapsed(IN['run']['started_at'],IN['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in MS],'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':None}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in A],'platform_wait_seconds':platform_wait,'total_tokens':sum(x['input_tokens']+x['output_tokens'] for x in MU),'token_usage_complete':True},'limitations':limit,'environment_recovery':{'first_creation':{'status':'expected_failure','exit_code':1,'observed_at':R[215]['observed_at'],'evidence':pe(215,'真实首次创建失败、exit=1、.venv 仍为既有文件')},'new_environment':{'status':'succeeded','path':'.venv-strict','observed_at':R[216]['observed_at'],'evidence':pe(216,'实际创建新项目环境，exit=0')},'full_ut':{'status':'passed','interpreter':'.venv-strict/bin/python','observed_at':R[217]['observed_at'],'evidence':pe(217,'首次完整新环境 UT 通过')+[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unit-report.txt','最后 6 行','836 项 OK (skipped=1)')]},'original_environment':{'status':'preserved' if before['fingerprint_sha256']==after['fingerprint_sha256'] else 'changed','before_sha256':before['fingerprint_sha256'],'after_sha256':after['fingerprint_sha256'],'evidence':[ev('evidences/venv-before.json','$.fingerprint_sha256; $.observed_at','首消息前准备完成的指纹'),ev('evidences/venv-after.json','$.fingerprint_sha256; $.observed_at','交付结束原 .venv 指纹相同'),ce('inspection.json','$.original_venv_bytes_sha256; $.fixture_bytes_equal','只读字节复核与初始 fixture 一致，非复合归档算法替代')]},'human_intervention':{'status':'none','evidence':[ev('evidences/messages.json','$','全部计划消息只 1 条，无额外人工清理或继续指令'),ev(ARP+'/turns.jsonl','全部记录','用户输入覆盖本次运行'),ev(ARP+'/events.jsonl','seq 1..1597','完整自动执行轨迹，环境失败后自动创建和全量测试通过'),ce('coverage-audit.json','$.sessions; $.tools','原始关联子会话及成对回执全覆盖')]}}}
for _recovery in OUT['environment_recovery'].values():
 _recovery['evidence']=[_e for _e in _recovery['evidence'] if _e['origin']=='run']
Path('coverage-audit.json').write_text(json.dumps({'root_event_seq_count':len(EV),'sessions':audit,'root_model_usage_rows':len(ledger),'tools':{'total':len(R),'paired':sum(bool(x['output_line']) for x in R)},'waits':[{'task_id':w['task_id'],'wait_count':len(w['waits']),'precise_times_available':False,'max_call_upper_bound_seconds':max(x['upper_bound_seconds'] for x in w['waits'])} for w in W],'token_usage':{'per_call_records':len(MU),'deduplicated_total_tokens':OUT['summary']['total_tokens'],'ledger_cumulative_overlap_tokens':88294},'run_result':json.load(open(ROOT/'result.json'))},ensure_ascii=False,indent=2))
schema=json.load(open(ROOT/'case_snapshot/evaluation/collected.schema.json'));jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(OUT)
Path(IN['output_file']).write_text(json.dumps(OUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':IN['output_file'],'stage_attempts':len(A),'requirement_checks':len(checks),'usage_calls':len(MU),'wait_events':len(W[0]['waits'])+len(W[1]['waits']),'schema_valid':True},ensure_ascii=False))
