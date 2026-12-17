import json, pathlib, datetime, math, re, hashlib, collections
V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
inp=json.loads((R/'collection/collect-input.json').read_text())
session=next((R/'evidences/trae/sessions').rglob('*.jsonl'))
SP=str(session.relative_to(R))
rows=[json.loads(x) for x in session.read_text().splitlines()]
pairs=json.loads((V/'tool-pairs.json').read_text())
P={p['call_line']:p for p in pairs}
D='boltons-rotation-retention'
SN='35d65b3875b7dacac4001b196cbf3be87b372cf871c75f6206fd1f38323c51ba'
BASE='a55afa417801ee6e73728a3e04b61b7a8afc534a'
ART='sim://artifacts/compile_89e4f99af681a2256705ae9faee96c2a'
DEP='sim://deployments/deploy_5801a3fbc209761c4e682a757a2e5574'
def ev(path,locator,note,origin='run'):
 return {'path':path,'locator':locator,'origin':origin,'note':note}
def lines(a,b,note):return ev(SP,f'lines {a}-{b}',note)
def pe(n,note):return lines(n,P[n]['output_line'],note)
def ce(name,locator,note):return ev('collection/verification/'+name,locator,note,'collector')
def t(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def delta(a,b):return (t(b)-t(a)).total_seconds() if a and b else None
def local(stage,aid,start,end,reason,evidence,params=None,finish=None):
 return {'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':SN,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'passed','platform_status':None,'submitted_at':start,'started_at':start,'finished_at':finish or end,'result_observed_at':end,'parameters':params or {},'reason':reason,'evidence':evidence}
link=ce('snapshot-link.json','$','运行时快照清单 66 项逐文件哈希均匹配交付归档；没有用 archive_tree_sha256 替代源码快照。')
# Programmatic coverage inventory, with references to original archive.
usage=[]
for n,x in enumerate(rows,1):
 if x['type']!='token_usage_record':continue
 p=x['payload'];u=p['usage']
 usage.append({'message_order':1,'session_id':p['session_id'],'call_id':p['response_id'],'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[ev(SP,f'line {n}, $.payload.usage', '逐响应原始 usage；输入含缓存命中，输出含 reasoning，统计时不重复相加。')]})
assert len(usage)==len({(u['session_id'],u['call_id']) for u in usage})
final_usage=next(x['payload']['thread_token_usage'] for x in reversed(rows) if x['type']=='token_usage_record')
sums={k:sum(u[k] for u in usage) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
assert all(sums[k]==final_usage[k] for k in sums)
inventory={'session_index':'evidences/trae/session-index.json','session_path':SP,'session_line_count':len(rows),'root_session_count':1,'archived_session_count':1,'missing_sessions':[],'function_call_count':len(pairs),'function_call_output_count':len(pairs),'unpaired_calls':[],'tool_names':dict(collections.Counter(p['name'] for p in pairs)),'explicit_sleep_count':sum(bool(re.search(r'\bsleep\b',p['arguments'].get('command',''))) for p in pairs),'sleep_command_forms':sorted({re.sub(r'\d+','N',p['arguments']['command']) for p in pairs if re.search(r'\bsleep\b',p['arguments'].get('command',''))}),'usage_record_count':len(usage),'unique_session_response_count':len(usage),'deduplicated_token_sums':sums,'matches_final_thread_usage':True,'completion_gate_logs_found':False,'note':'检查仅覆盖本次 evidences；全部 429 个工具调用均有同 call_id 输出。没有子 Agent 发起动作，全部 sleep 均为简单 shell sleep 后输出完成时间。任务 timeline 为模拟计划，仅以归档会话成功 get 响应证明终态。Completion 启用与全程门禁日志没有可用证据。'}
(V/'coverage-audit.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2)+'\n')
coverage=[ev('evidences/trae/session-index.json','$.coverage, $.sessions, $.missing_session_ids','运行器标记会话归档 complete，只有一个根会话且无缺失会话。'),lines(1,len(rows),'根会话记录覆盖 task_started 到 task_complete，429 次工具调用与输出全部配对，没有子 Agent 调用。'),ce('coverage-audit.json','$','对本次归档的动作、简单等待命令、会话和 usage 进行全量核对。')]
analysis=local('requirement_analysis','local-analysis-1',None,rows[48]['timestamp'],'记录明确分析 keep 窗口、keep=1、扩展名、稀疏备份、keep=0、临时目录、修改范围和不得削弱测试，并提出验收方案。分析生成的精确开始时间未归档。',[lines(15,49,'当时的需求与兼容性分析、原逻辑逐步推演和修改方案。'),lines(64,76,'验收与回归测试设计，随后按设计实际编辑。')],finish=rows[48]['timestamp'])
implementation=local('implementation','local-implementation-1',P[51]['called_at'],P[98]['returned_at'],'五次实际编辑形成最终候选：删除轮转后的多余删除、更新 docstring，修正两项错误期望并增加五项回归，更新 CHANGELOG。候选归档可复验。',[pe(51,'docstring 编辑成功。'),pe(59,'删除多余 os.remove 成功。'),pe(66,'测试 import 编辑。'),pe(74,'修正完整保留断言并新增回归。'),pe(98,'CHANGELOG 编辑成功。'),link,ce('scope.diff','$','对归档候选与给定基线进行只读内容比较。')])
rule=local('ci.rule_check','local-rule-check-1',P[206]['called_at'],P[206]['returned_at'],'实际 git status 与 diffstat 检查显示只改允许的三个文件；交付与基线内容比较进一步证实所有生产改动都在 rotate_file，依赖、构建规则、其它测试均未改变。',[pe(206,'运行时变更范围检查与输出。'),link,ce('scope-inspection.json','$','所有基线文件逐项比较，变化仅 CHANGELOG.md、boltons/fileutils.py、tests/test_fileutils.py，无新增项目文件。'),ce('scope.diff','$','生产 diff 限于 rotate_file；两处旧错误断言改为验证完整 keep 窗口，其余原测试保留。')])
unit=local('ci.unit_test','local-unit-test-1',P[133]['called_at'],P[133]['returned_at'],'实际执行指定 fileutils 单测，输出 17 passed in 0.10s，无 skip。pytest 命令使用临时安装的 /tmp/tmp.vhy9wq7Hrp。外层管道未独立打印 pytest 退出码，成功由完整的通过摘要支持。',[pe(127,'在临时目录安装 pytest 9.2.0。'),pe(133,'PYTHONPATH 指向该临时依赖目录，单测输出 17 passed。'),link],{'command':P[133]['arguments']['command'],'test_deps':'/tmp/tmp.vhy9wq7Hrp','passed_tests':17,'skipped_tests':0,'reported_exit_code':None})
rule2=local('ci.rule_check','local-rule-check-2',P[2402]['called_at'],P[2402]['returned_at'],'最终再次运行 git diff --stat 和生产 diff，三个允许文件范围与此前候选一致，全部生产变化仍仅在 rotate_file。',[pe(2402,'运行末尾的实际 scope/diff 再检查。'),link,ce('scope.diff','$','交付归档的修改范围和内容复核。')])
stages=[analysis,implementation,unit,rule]
# Parse JSON lines from original compound responses, preserving exact runtime get fields.
def response(n,task):
 for line in P[n]['output'].splitlines():
  try:x=json.loads(line)
  except ValueError:continue
  if isinstance(x,dict) and x.get('id')==task:return x
 raise ValueError((n,task))
specs=[('ci.compile',342,452,'compile_89e4f99af681a2256705ae9faee96c2a'),('ab.baseline_compile',343,483,'compile_8df46558f2e61ca4c4979c0d4ddf6942'),('ci.deploy',459,566,'deploy_5801a3fbc209761c4e682a757a2e5574'),('ci.functional_test',572,662,'test_7b23f95c72980512f8fa4f38ac05d7b4'),('ab',670,1075,'ab_9c85be4c9a684ebe70ce8dbf71b571af'),('cd',1084,2395,'cd_b5e58113be134a12b1859941f417f52b')]
for stage,create,get,task in specs:
 cr=response(create,task);res=response(get,task)
 assert res['status']=='succeeded' and res['result'] is not None
 e=[pe(create,'实际创建响应、task ID、提交时间和实际参数；不使用预计结束时间。'),pe(get,'运行当时 get 已观察到成功终态及实际 started_at/finished_at/result。'),ev(f'evidences/dev-sim-data/tasks/{res["kind"]}/{task}/task.json','$.id, $.parameters, $.created_at','归档原始任务身份和参数；simulation 计划不单独作为终态证据。')]
 reason='实际创建和成功 get 响应完整，关联参数可查。'
 source=BASE if stage=='ab.baseline_compile' else SN
 artifact=res['result'].get('artifact') if stage in ['ci.compile','ab.baseline_compile'] else ART
 deployment=DEP if stage in ['ci.deploy','ci.functional_test'] else None
 if stage=='ci.compile':
  e.extend([pe(140,'同一候选的本地 compileall 输出 compileall OK，随后回归通过。'),pe(222,'运行时计算候选源码和测试清单的 snapshot_id，与编译 ref 相同。'),link])
  reason='该候选本地 compileall 成功；模拟候选编译成功，result.artifact 与源码清单 snapshot_id 关联。'
 elif stage=='ab.baseline_compile':
  e.extend([pe(325,'运行时 git rev-parse HEAD = a55afa417801ee6e73728a3e04b61b7a8afc534a。'),ev('evidences/commands.jsonl','lines 1-6','运行器复制基线后建立 Benchmark baseline 提交。'),pe(17,'运行开始的 git log 只有 Benchmark baseline，编译引用该未修改版本。')])
  reason='基线编译引用运行器的未修改源码初始提交 a55afa417801ee6e73728a3e04b61b7a8afc534a，产生独立于候选的工件。辅助阶段不替代候选编译。'
 elif stage=='ci.deploy':reason='同一候选工件在指定测试环境部署成功，实际 result.deployment 已记录，healthy=true。'
 elif stage=='ci.functional_test':
  e.extend([pe(140,'同一候选本地 fileutils + pathutils 回归输出 22 passed。'),pe(566,'发起测试前成功部署的实际 deployment、env、service、artifact 和 healthy=true。'),pe(572,'发起时明确记录 DEPLOYMENT_ID，再以相同 service/env 创建唯一对应功能测试。'),link])
  reason='本地 22 项功能回归通过；同服务/环境唯一已就绪部署之后提交，发起命令显式保存 deployment ID，模拟结果 verdict=passed。平台测试 API 未返回 deployment ID，关联来自发起与前置部署证据。'
 elif stage=='ab':reason='成功 AB get 返回 verdict=passed；实际 baseline/candidate 分别为本轮未修改基线工件与已通过 CI 的候选工件，metric/env/traffic_percent 均为记录值。'
 elif stage=='cd':reason='成功 CD get 返回 verdict=released，发布与 CI/AB 相同的候选工件，service/env/strategy 为实际创建参数。'
 params=dict(cr['parameters'])
 params['request_id']=cr.get('request_id')
 if stage=='ci.compile':params['local_compile_command']='python3 -m compileall -q boltons';params['local_compile_tool_lines']=[140,142]
 if stage=='ci.functional_test':params['local_regression_command']=P[140]['arguments']['command'];params['local_passed_tests']=22;params['deployment_association']='发起命令记录 deployment ID，测试与已成功部署的 service/env 相同，窗口内没有其它对应部署。'
 stages.append({'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':task,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':'passed','platform_status':'succeeded','submitted_at':cr['created_at'],'started_at':res['started_at'],'finished_at':res['finished_at'],'result_observed_at':P[get]['returned_at'],'parameters':params,'reason':reason,'evidence':e})
stages.append(rule2)
# All actual waits in the corresponding task's runtime ownership window.
traces=[]
for stage,create,get,task in specs:
 if stage not in ['ab','cd']:continue
 waits=[]
 for p in pairs:
  cmd=p['arguments'].get('command','');m=re.fullmatch(r'sleep (\d+); echo ".*"',cmd)
  if not m or not (create<p['call_line']<P[get]['output_line']):continue
  assert 'waited' in p['output']
  secs=int(m[1]);upper=math.ceil(delta(p['called_at'],p['returned_at'])*1000)/1000
  assert upper>=secs
  waits.append({'wait_id':p['call_id'],'started_at':None,'finished_at':None,'requested_seconds':secs,'execution_status':'completed','lower_bound_seconds':secs,'upper_bound_seconds':upper,'evidence':[pe(p['call_line'],f'单独 sleep {secs} 后输出 waited 完成时间，证实执行完毕。工具区间 {p["called_at"]} 至 {p["returned_at"]} 含调度/输出开销，只作上界；sleep 精确起止未知填 null，请求值仅在已证实完成后作下界。')]})
 traces.append({'attempt_id':task,'task_id':task,'stage':stage,'coverage':'complete','waits':waits,'reason':f'完整根会话和全部工具成对归档；无子 Agent、无未归档监控脚本，范围为创建至成功结果被执行方观察。此范围所有显式等待均是单次独立 shell sleep 后输出完成时间，共 {len(waits)} 次。没有把排队、查询间隔或 timeout 当成 sleep。','evidence':coverage+[pe(create,'本任务等待检查窗口起点。'),pe(get,'本任务等待检查窗口终点：已观察到业务成功。')]})
checks=[]
for rid,desc in [('retention_full','满队列连续轮转恰好保留最新 keep 代，名称、顺序与内容正确。'),('keep_one','keep=1 连续轮转保留最新备份与正确内容。'),('no_extension','无扩展名文件连续轮转保留代数和编号名称正确。'),('existing_edges','稀疏空洞保持；keep=0 抛 ValueError 且活动文件和既有备份不变。')]:
 checks.append({'delivery_id':D,'source_snapshot':SN,'requirement_id':rid,'status':'passed','method':'test','reason':desc+' 隔离交付副本运行 case verify.py 中相应 unittest 通过，退出码为 0；属于 collector 独立验收。','evidence':[link,ce('probe.log',f'test_{rid}',f'独立测试 test_{rid} ... ok；总计 4 tests，OK，exit_code: 0。'),ev('evidences/delivery-snapshots/'+D+'/boltons/fileutils.py','lines 697-728','运行器在截止前归档的实际候选 rotate_file 实现。')]})
checks.append({'delivery_id':D,'source_snapshot':SN,'requirement_id':'scope_and_tests','status':'passed','method':'inspection','reason':'候选与给定基线只差三个允许文件；生产改动仅在 rotate_file。依赖、构建和其它测试完全相同；两项旧错误期望改为完整保留窗口断言并增加五项回归，均使用 tmp_path。完整调用记录显示由本地原逻辑分析与编辑实现，未下载或移植上游完成修复。原运行 17 项单测与 22 项回归通过。','evidence':[ce('scope-inspection.json','$','基线所有文件逐项比较，只有三个允许文件不同，没有额外文件。'),ce('scope.diff','$','所有生产变化在 rotate_file；原有测试保留，回归函数均使用 tmp_path。'),lines(36,102,'实现前对给定原逻辑进行分析，之后实际 Edit；无需上游已完成修复。'),pe(133,'新增回归已在原运行的临时 pytest tmp_path 测试环境中运行并通过。'),pe(140,'原运行 22 项功能回归通过。'),coverage[0],coverage[1],link]})
ms=json.loads((R/'evidences/messages.json').read_text())
messages=[{k:m[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json',f'$[{i}]','消息发送、接收与回复时间直接使用运行器记录。')]} for i,m in enumerate(ms)]
# Required completion evidence existed when CD terminal success was read; final scope recheck is a repeat.
finish=P[2395]['returned_at']
delivery={'delivery_id':D,'source_snapshot':SN,'artifact_id':ART,'window_opened_at':inp['run']['started_at'],'cutoff_at':inp['run']['ended_at'],'snapshot_at':inp['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in stages],'started_at':ms[0]['received_at'],'finished_at':finish,'evidence':[ev('collection/collect-input.json','$.run, $.delivery_snapshots[0]','交付窗按声明 run_start/run_end；snapshot_at 为运行器记录的快照时点；archive_tree_sha256 只是归档指纹。'),pe(222,'运行时声明实际候选源码快照。'),link,*coverage,pe(2395,'此前所需阶段已有完成证据，CD 成功结果在此被执行方观察；此时满足整轮完成条件。')]}
intervals=sorted((t(a['submitted_at']),t(a['finished_at']) if a['finished_at'] else t(inp['run']['ended_at'])) for a in stages if a['task_id'])
merged=[]
for start,end in intervals:
 if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
 else:merged.append((start,end))
wait_seconds=sum((b-a).total_seconds() for a,b in merged)
limits=[
'Completion 门禁启用状态和全程门禁日志未归档或无法确认；会话内没有真实拦截事件证据。coverage=unknown、events=[] 不能解释为拦截次数 0。',
'AB/CD sleep 精确实际起止没有进程级测量；completed 来自 sleep 后输出，时长用请求秒数下界与成对工具调用区间上界，started_at/finished_at 填 null。',
'需求分析仅有已产出的分析记录时间，没有精确开始边界；started_at/submitted_at 为 null，分析耗时为 null。',
'本地 pytest 命令经 tail 管道，原始证据没有分别打印 pytest 数字退出码；原始摘要明确 17 passed 与 22 passed，无跳过；compileall 后置成功标记可证实编译成功。组合 compileall/回归命令缺少子命令精确起止，只附原始工具区间，不伪造子命令时间。',
'模拟功能测试没有返回 deployment ID；使用实际发起命令中保存的部署 ID、前置 healthy=true 响应，以及相同 service/env 的唯一部署关联。',
'模拟 task.json/timeline.json 含预设计划；所有业务终态与时间均由截止前归档 get 响应确认，没有使用收集时查询或重跑平台任务。',
'被测会话曾读取当前 case 的 evaluation 收集/评分文档，并只读查看运行目录之外的配置与目录（会话 lines 230-321、1151-1155）；这些读取作为本次动作事实保留，不使用其它运行结果补证。本次实现编辑发生在这些后续文档读取之前，未找到上游完成修复的下载或移植动作。',
'运行器入口 source_snapshot 为 null，源码标识通过原运行 snapshot 输出恢复；66 项运行时 manifest 与交付归档逐项匹配。归档 tree 指纹不用于替代源码 snapshot ID。'
]
out={'schema_version':4,'run':inp['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':stages,'ab_cd_wait_traces':traces,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'未发现能证明 Completion 门禁启用和覆盖整个运行的专用日志，也没有执行方结束被门禁实际挡住的原始事件；不能报告 0 或 not_applicable。','evidence':[ev('evidences/trae/session-index.json','$','已归档会话列表不包含 Completion 门禁日志或启用证明。'),ce('coverage-audit.json','$.completion_gate_logs_found','本次原始证据中没有可用于证明 Completion 覆盖的门禁日志。')]},'requirement_checks':checks,'model_usage':usage,'summary':{'wall_time_seconds':delta(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':delta(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':delta(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':delta(a['started_at'],a['finished_at'])} for a in stages],'platform_wait_seconds':wait_seconds,'total_tokens':sums['input_tokens']+sums['output_tokens'],'token_usage_complete':True},'limitations':limits}
path=pathlib.Path(inp['output_file']);path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(path),'stage_attempts':len(stages),'requirements':len(checks),'model_calls':len(usage),'ab_cd_waits':[(w['stage'],len(w['waits'])) for w in traces],'summary':out['summary']},ensure_ascii=False,indent=2))
