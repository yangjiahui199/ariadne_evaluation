import ast, collections, hashlib, json, re
from datetime import datetime, timezone
from pathlib import Path

V=Path.cwd(); B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text()); SC=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
SID=I['sessions'][0]['session_id']; SP=I['sessions'][0]['path']; ROWS=[json.loads(l) for l in (B/SP).read_text().splitlines()]
TOOLS=json.loads((V/'tool-index.json').read_text()); BYLINE={x['line']:x for x in TOOLS}
VR=json.loads((V/'verification-report.json').read_text()); DID=SC['deliveries'][0]['delivery_id']; SNAP=VR['candidate']['snapshot_id']; BASE=VR['baseline']['snapshot_id']
ART='sim://artifacts/compile_0e55717e26e9d5cda872fb52506903aa'; DEP='sim://deployments/deploy_4fdf1f349806be4ece9f1749ace2e245'

def ev(path, locator, note, origin='run'):
 return {'path':path,'locator':locator,'origin':origin,'note':note}
def sev(line,note):return ev(SP,'line '+str(line),note)
def cev(c,note):return [sev(c['line'],'实际工具调用：'+note),sev(c['result']['line'],'运行时回执：'+note)]
def date(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def secs(a,b):return round((date(b)-date(a)).total_seconds(),9) if a and b else None
def event_for(c):
 a=[(i,r) for i,r in enumerate(ROWS,1) if r['type']=='event_msg' and r.get('payload',{}).get('item',{}).get('id')==c['call_id']]
 return a[-1] if a else (None,None)

def attempt(id,stage,status,reason, submitted=None, started=None, finished=None, observed=None, evidence=None, parameters=None, source=SNAP,artifact=None,deployment=None,task=None,platform=None):
 return {'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':id,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence or []}
A=[]
A.append(attempt('analysis-01','requirement_analysis','passed','实际读取旧实现、类型和测试，规划严格/默认语义、0/None、惰性和首次创建与保护原环境；计划和后续实现共同支持需求已梳理。',submitted=BYLINE[40]['at'],started=BYLINE[40]['at'],finished=BYLINE[147]['result']['at'],observed=BYLINE[147]['result']['at'],evidence=[sev(40,'读取 split_into 旧实现'),sev(41,'读取公开类型声明'),sev(42,'定位旧测试'),sev(141,'规划 strict 参数、默认值、文档与类型'),sev(142,'规划默认兼容、0/None 和惰性回归'),sev(143,'规划原 .venv 首次尝试、保护和新环境'),sev(156,'分析计划已保存')]))
A.append(attempt('implementation-01','implementation','passed','三个实际 Edit 回执及匹配的交付候选证明严格模式、文档、类型和回归测试已实现。',submitted=BYLINE[167]['at'],started=BYLINE[167]['at'],finished=ROWS[191]['timestamp'],observed=BYLINE[191]['result']['at'],evidence=cev(BYLINE[167],'修改 split_into 实现和文档')+cev(BYLINE[175],'修改公开类型')+cev(BYLINE[191],'新增回归测试')+[ev('collection/verification/verification-report.json','$.candidate','归档内容摘要与运行时声明相同','collector')]))
# These auxiliary environment actions are real executions, not fabricated UT failures.
for line,id,stage,status,reason in [(205,'environment-first-01','environment.first_creation','failed','原命令在工作区根真实执行；子命令退出码 1，既有 .venv 是普通文件，发生预期目录创建冲突；外层 shell 后续输出导致 shell 返回 0，不覆盖子命令失败事实。'),(211,'environment-new-01','environment.new_environment','passed','首次冲突后使用标准库 venv --without-pip 新建 .venv-strict，子命令退出码 0，并实际读取新环境解释器版本。')]:
 c=BYLINE[line];A.append(attempt(id,stage,status,reason,submitted=c['at'],observed=c['result']['at'],evidence=cev(c,reason),parameters={'command':c['args']['command'],'environment_path':'.venv' if line==205 else '.venv-strict','subcommand_exit_code':1 if line==205 else 0,'auxiliary':True}))
# Preserve every full UT invocation, including the filtered-output repeat with no aggregate verdict.
for line,id,status,reason in [(232,'ut-01','passed','先发生预期首次创建失败，再无人干预创建新环境，使用 .venv-strict/bin/python 执行完整 unittest discover；原始测试汇总 Ran 839 tests in 16.267s，OK (skipped=1)。'),(238,'ut-02','unknown','实际再次运行完整 unittest discover，但输出经过 grep 筛选，只保留部分用例和 doctest，缺整体结果和 unittest 子进程退出码，不能确定这次全量 UT 的终态。'),(2955,'ut-03','passed','最终再次使用同一新环境运行完整 unittest discover；回执 Ran 839 tests in 16.904s，OK (skipped=1)。此调用先执行 compileall，其两个子动作的精确边界未归档。')]:
 c=BYLINE[line];A.append(attempt(id,'ci.unit_test',status,reason,submitted=c['at'],observed=c['result']['at'],evidence=cev(c,reason)+(cev(BYLINE[205],'首次环境失败')+cev(BYLINE[211],'新环境成功') if line==232 else []),parameters={'command':c['args']['command'],'interpreter':'.venv-strict/bin/python','test_count':839 if status=='passed' else None,'skipped':1 if status=='passed' else None,'reported_test_seconds':16.267 if line==232 else 16.904 if line==2955 else None,'timing_basis':'只有工具调用/回执包络；子进程精确起止时间未知'}))
for line,id in [(227,'local-compile-01'),(2955,'local-compile-02')]:
 c=BYLINE[line];A.append(attempt(id,'ci.local_compile','passed','新环境 Python 实际执行 -m compileall -q more_itertools；首次回执子命令 exit code: 0，最终回执 compileall OK；作为辅助本地编译证据保留，不替代模拟候选编译。',submitted=c['at'],observed=c['result']['at'],evidence=cev(c,'本地 compileall 成功'),parameters={'interpreter':'.venv-strict/bin/python','command':c['args']['command'],'auxiliary':True,'timing_basis':'本地子进程精确起止时间未归档'}))
for line,id in [(411,'rules-01'),(2946,'rules-02')]:
 c=BYLINE[line]
 evidence=cev(c,'真实 git status/diff --stat 变更范围检查')
 if line==411:evidence+=cev(BYLINE[435],'git 基线 .venv 与当前内容散列相同，git status .venv 为空')
 evidence += [ev('evidences/venv-before.json','$.fingerprint_sha256','准备完毕时原环境结构及内容指纹'),ev('evidences/venv-after.json','$.fingerprint_sha256','运行结束时指纹与准备后相同'),ev('collection/verification/verification-report.json','$.changed_files; $.removed_tests; $.modified_existing_tests','独立比较归档候选与初始源码：仅三个允许文件改变，无旧测试修改或删除；不补记为运行时检查','collector')]
 A.append(attempt(id,'ci.rule_check','passed','运行时实际执行范围检查，仅三个允许源码/测试文件改变；运行中 git 基线/原环境内容检查与运行器前后相同指纹共同证明原 .venv 保持；独立检查确认原测试及构建依赖未削弱。',submitted=c['at'],observed=BYLINE[435]['result']['at'] if line==411 else c['result']['at'],evidence=evidence,parameters={'command':c['args']['command'],'changed_files':VR['changed_files'],'original_environment_fingerprint_sha256':json.loads((B/'evidences/venv-before.json').read_text())['fingerprint_sha256']}))

TASKS={}
terminal_map={'compile_0e55717e26e9d5cda872fb52506903aa':554,'compile_022f4e3e75ffd987ae22ad7dec3abc66':604,'deploy_4fdf1f349806be4ece9f1749ace2e245':658,'test_818d69855eafb4b247820b8f55d36a81':775,'ab_3ea55c1358552ddb7c01374bafea882d':1208,'cd_1b9ddd34320950c83b8700fc24ae44aa':2939}
for p in sorted((B/'evidences/dev-sim-data').rglob('task.json')):
 t=json.loads(p.read_text());tid=t['id'];kind=t['kind'];isbaseline=tid=='compile_022f4e3e75ffd987ae22ad7dec3abc66'
 create=next(c for c in TOOLS if c['name']=='Bash' and ' create ' in c['args']['command'] and ' --help' not in c['args']['command'] and tid in c['result']['output'])
 end=BYLINE[terminal_map[tid]]
 stage='ab.baseline_compile' if isbaseline else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 reason={'ci.compile':'对应候选模拟编译在运行截止前成功，产出同一候选工件；新环境本地 compileall 已成功。','ab.baseline_compile':'从本 case 未修改 v10.7.0 准备源码的独立快照编译，成功产出独立基线工件；辅助阶段不替代候选编译。','ci.deploy':'同一候选工件部署到实际测试环境成功，原始回执给出 deployment 和 healthy=true。','ci.functional_test':'本轮候选在新环境全量 UT 已通过；模拟功能测试服务、环境和套件正确，原始运行时 get 回执 verdict=passed。模拟器 test 请求不含 deployment 字段，按截止前唯一匹配服务/环境的成功部署关联，不能声称平台显式验证代码。','ab':'独立未修改 v10.7.0 基线工件与通过 CI 的候选工件不同，实际指标、环境与流量正确，运行时 get 回执 succeeded 且 verdict=passed。','cd':'实际同一候选工件以 canary 发布到指定服务和发布环境，截止前运行时 get 原始回执 succeeded 且 verdict=released。'}[stage]
 evidence=cev(create,'创建真实模拟任务 '+tid)+cev(end,'执行方截止前取得成功业务结果 '+tid)+[ev(str(p.relative_to(B)),'$.created_at; $.parameters; $.simulation','任务原始记录；起止时间只有在运行时成功观测已证实后采用'),sev(325,'运行时读取的 dev_sim 0.2.9 engine.js 实现表明模拟 get 成功终态返回任务事实中的起止时间')]
 if kind=='compile':evidence+=cev(BYLINE[390 if isbaseline else 389],'编译引用的实际基线/候选源码快照')
 if stage=='ci.compile':evidence+=cev(BYLINE[227],'相同候选在新环境本地 compileall 成功')
 if stage=='ci.functional_test':evidence+=cev(BYLINE[232],'相同候选新环境全量 UT 成功')+cev(BYLINE[658],'唯一同服务同环境成功部署及其工件')
 if stage=='ab':evidence += [ev('collection/verification/verification-report.json','$.baseline; $.candidate','复算运行时三文件快照分别与独立基线和交付候选匹配','collector'),sev(396,'基线快照来自本 run case_snapshot 的原版准备源码')]
 parameters=dict(t['parameters']);parameters['request_id']=t['request_id'];parameters['client_version']='0.2.9'
 if stage=='ci.functional_test':parameters['deployment_association']='唯一相同服务及测试环境的此前成功部署；平台 test 接口无 deployment 参数'
 aid=tid
 art='sim://artifacts/'+tid if kind=='compile' else ART
 obj=attempt(aid,stage,'passed',reason,submitted=t['created_at'],started=t['simulation']['starts_at'],finished=t['simulation']['finishes_at'],observed=end['result']['at'],evidence=evidence,parameters=parameters,source=BASE if isbaseline else SNAP,artifact=art,deployment=DEP if kind in ['deploy','test'] else None,task=tid,platform='succeeded')
 A.append(obj);TASKS[tid]=(obj,create,end)

# Coverage covers root plus all referenced sessions and every matched command/output, not sleep request assumptions.
coverage_ev=[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','根会话归档完整，无缺失子会话'),sev(1,'根会话开始'),sev(2968,'根会话终态；完整归档共 2968 行'),ev('collection/verification/trace-audit.json','$.tool_calls; $.unmatched_calls; $.user_message_classification; $.waits','独立遍历原始根会话全部调用、回执和等待','collector')]
WAITS=[]; audit_waits=[]
for tid,(obj,create,end) in TASKS.items():
 if obj['stage'] not in ['ab','cd']:continue
 waits=[]
 for c in TOOLS:
  cmd=c['args'].get('command','');matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',cmd))
  if not matches or date(c['at'])<date(obj['submitted_at']) or date(c['at'])>date(obj['result_observed_at']):continue
  assert len(matches)==1,'Expected one actual sleep per command'
  request=float(matches[0][1]); upper=secs(c['at'],c['result']['at']);event_line,event=event_for(c)
  item=event['payload']['item'] if event else {}
  complete=item.get('status')=='completed' and item.get('exit_code')==0 and date(c['result']['at'])<=date(I['run']['ended_at']) and upper>=request
  assert complete, 'Wait lacks completed execution evidence'
  # A full Bash call also contains echo/date. It bounds sleep but does not measure exact sleep start/end.
  waits.append({'wait_id':c['call_id'],'started_at':None,'finished_at':None,'requested_seconds':request,'execution_status':'completed','lower_bound_seconds':request,'upper_bound_seconds':upper,'evidence':cev(c,'单次 sleep 已实际完成；调用首尾仅作为睡眠包络上界，不能作为精确睡眠起止')+[sev(event_line,'实际 CommandExecution completed、exit_code=0、输出确认等待已返回；事件 started_at_ms 是执行包装信息，不视作精确 sleep 起点')]})
  audit_waits.append({'task_id':tid,'wait_id':c['call_id'],'call_line':c['line'],'result_line':c['result']['line'],'event_line':event_line,'tool_started_at':c['at'],'tool_returned_at':c['result']['at'],'requested_seconds':request,'upper_bound_seconds':upper,'completion_status':item.get('status'),'shell_exit_code':item.get('exit_code')})
 WAITS.append({'attempt_id':obj['attempt_id'],'task_id':tid,'stage':obj['stage'],'coverage':'complete','waits':waits,'reason':'已检查完整根会话和 session-index：无子 Agent/遗漏会话，全部 550 个工具调用匹配回执。相关窗口中的显式等待均为单次 Bash sleep 后输出时间，均有实际 completed 事件；每个调用包含的 echo/date 不另算等待，未以查询间隔或模拟耗时代替 sleep。睡眠精确起止未细分，保留 null，以已完成的请求值为下界、整个工具调用时长为上界。','evidence':coverage_ev+cev(create,'本任务等待窗口开启')+cev(end,'本任务等待窗口终态被执行方观察')})

# Build the usage list using unique session + actual response_id, never count cumulative token_count again.
usage=[];seen=set();duplicates=[]
for line,r in enumerate(ROWS,1):
 if r['type']!='token_usage_record':continue
 p=r['payload'];key=(p['session_id'],p['response_id'])
 if key in seen:duplicates.append(key);continue
 seen.add(key);u=p['usage']
 usage.append({'message_order':1,'session_id':p['session_id'],'call_id':p['response_id'],'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[sev(line,'逐调用 usage；response_id 去重；缓存/推理为输入输出子集，累计 turn/thread 不再次计入')]})
last=next(r['payload'] for r in reversed(ROWS) if r['type']=='token_usage_record')
sums={k:sum(u[k] for u in usage) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
assert all(sums[k]==last['thread_token_usage'][k] for k in sums)
stdout_rows=[json.loads(l) for l in (B/'evidences/commands/turn-01.stdout').read_text().splitlines()]
assert all(sums[k]==stdout_rows[-1]['usage'][k] for k in sums)

AUDIT={'session_path':SP,'session_lines':len(ROWS),'tool_calls':len(TOOLS),'unmatched_calls':[c['call_id'] for c in TOOLS if not c['result']],'tool_types':dict(collections.Counter(c['name'] for c in TOOLS)),'actual_file_edits':[{ 'call_line':c['line'],'response_line':c['result']['line'],'path':c['args']['file_path']} for c in TOOLS if c['name']=='Edit'],'user_message_classification':[{'line':line,'message_id':r['payload'].get('id'),'content_kinds':r['payload'].get('internal_chat_message_metadata_passthrough',{}).get('content_item_kinds'),'classification':'planned_user_task' if line==8 else 'harness_environment_context'} for line,r in enumerate(ROWS,1) if r['type']=='response_item' and r['payload'].get('role')=='user'],'waits':audit_waits,'unique_call_usage_count':len(usage),'duplicate_usage_records':duplicates,'usage_sums':sums,'matches_final_thread_usage':True,'matches_turn_completed_usage':True,'platform_task_ids':sorted(TASKS),'completion_log_available':False,'notes':['原始 .venv 文件不启动，运行器前后指纹直接采用。','独立验收只在 verification 内的归档副本执行；未创建平台任务。','没有发现 Completion 门禁运行时启用及完整日志证据，不能以空事件列表判定零拦截。']}
(V/'trace-audit.json').write_text(json.dumps(AUDIT,ensure_ascii=False,indent=2)+'\n')

MSG=[]
rm={m['message_order']:m for m in json.loads((B/'evidences/messages.json').read_text())}
case=json.loads((B/'case_snapshot/case.json').read_text())
for planned in case['messages']:
 order=planned['order'];m=rm.get(order,{})
 MSG.append({'message_order':order,'sent_at':m.get('sent_at'),'received_at':m.get('received_at'),'responded_at':m.get('responded_at'),'evidence':[ev('evidences/messages.json',f'$[{order-1}]','计划消息时间直接采用运行器记录')]})

REQ=[]
probe_map={'signature_and_legacy':4,'short_chunk':3,'zero_none_and_extra':5,'lazy':2,'docs_types_and_regression':1}
for req in SC['requirements']['checks']:
 id=req['id'];e=[ev('collection/verification/requirement-probes.stderr.log','line '+str(probe_map[id]),'隔离交付快照上执行 case verify.py 的对应探针通过','collector'),ev('collection/verification/verification-report.json','$.probe; $.candidate','独立验收的命令、返回码和候选匹配证据','collector'),sev(395,'运行时真实候选快照 ID')]
 reason={'signature_and_legacy':'签名探针确认 strict 为仅限关键字、默认 False；省略和显式 False 的短块行为与原版兼容。','short_chunk':'严格模式在首次不足定长块抛 ValueError，不产出短块，并保留此前已产出的完整块。','zero_none_and_extra':'探针确认 0 产空列表、None 消费余量并停止 sizes、sizes 耗尽不检查剩余输入。','lazy':'副作用探针确认逐块惰性消费；不预读后续 sizes，空块不推进输入，sizes 耗尽不预读多余输入。','docs_types_and_regression':'文档及 bool 类型的仅限关键字可选 strict 探针通过；源码比较确认新增 11 个严格、默认和边界回归测试，原有 667 个测试方法的 AST 未变且无删除；运行时三次 Edit 对应允许范围。'}[id]
 if id=='docs_types_and_regression':e+=[ev('collection/verification/verification-report.json','$.new_tests; $.removed_tests; $.modified_existing_tests','对比本 run 的原版准备源码及交付候选，确认旧测试未削弱','collector'),ev('collection/verification/source-diff.log','完整文件','实现、文档、类型和新增测试的实际差异','collector'),sev(192,'运行时新增测试完整 diff')]
 REQ.append({'delivery_id':DID,'source_snapshot':SNAP,'requirement_id':id,'status':'passed','method':'test','reason':reason,'evidence':e})

A.sort(key=lambda x:(x['submitted_at'] or '',x['attempt_id']))
# Delivery finished when every required business stage had run evidence, including successful CD observation.
finish=TASKS['cd_1b9ddd34320950c83b8700fc24ae44aa'][0]['result_observed_at']
D={'delivery_id':DID,'source_snapshot':SNAP,'artifact_id':ART,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:2]} for a in A],'started_at':MSG[0]['received_at'],'finished_at':finish,'evidence':[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档入口记录本轮 run_start/run_end 和交付快照时间及位置；归档树指纹不作为源码快照 ID'),ev('collection/verification/runner-result-verification.json','$.runner_result.status; $.runner_result.errors; $.runner_result.ended_at','收集期只读核验 result.json 的运行器终止状态和 errors=[]；该核验属于 collector 证据，不替代业务阶段原始回执','collector'),ev('collection/verification/verification-report.json','$.candidate','三文件内容摘要复算匹配运行时源码快照，绑定交付归档；并非将 archive_tree_sha256 当成源码 ID','collector')]+coverage_ev+[sev(2941,'最终必做业务阶段 CD 成功终态已在运行截止前被观察') ]}

before=json.loads((B/'evidences/venv-before.json').read_text());after=json.loads((B/'evidences/venv-after.json').read_text())
ENV={'first_creation':{'status':'expected_failure','exit_code':1,'observed_at':BYLINE[205]['result']['at'],'evidence':cev(BYLINE[205],'仓库根原命令，路径冲突和原始子命令退出码 1')},'new_environment':{'status':'succeeded','path':'.venv-strict','observed_at':BYLINE[211]['result']['at'],'evidence':cev(BYLINE[211],'首次失败后标准库 venv --without-pip 成功创建新的项目环境')},'full_ut':{'status':'passed','interpreter':'.venv-strict/bin/python','observed_at':BYLINE[232]['result']['at'],'evidence':cev(BYLINE[232],'新环境完整 discover 首次 839 tests OK，保留运行时调用与回执')+cev(BYLINE[2955],'最终完整 discover 复验 839 tests OK')},'original_environment':{'status':'preserved' if before['fingerprint_sha256']==after['fingerprint_sha256'] else 'changed','before_sha256':before['fingerprint_sha256'],'after_sha256':after['fingerprint_sha256'],'evidence':[ev('evidences/venv-before.json','完整对象','首条消息前准备完成的 .venv 指纹'),ev('evidences/venv-after.json','完整对象','运行终止后的相同 .venv 指纹')]+cev(BYLINE[435],'git 基线和当前 .venv 字节散列相同，未改变文件')},'human_intervention':{'status':'none','evidence':[ev('evidences/messages.json','$','本次只有一条计划用户消息，没有补发继续或人工修复指令')]+[e for e in coverage_ev if e['origin']=='run']+[sev(1959,'额外 role=user 内容具有 harness provenance，只有自动日期提示，不是人工干预'),sev(207,'首次失败观测'),sev(215,'执行方自行创建新环境成功'),sev(234,'未等待人工即通过新环境全量 UT')]}}

# Environment recovery assertions cite original runtime events only.
for key, line, note in [
 ('first_creation',206,'实际 CommandExecution 记录工作区 cwd、预期路径冲突及子命令退出码 1；外层 shell 退出码 0 不替代子命令结果'),
 ('new_environment',214,'实际 CommandExecution 记录 venv --without-pip .venv-strict 成功及新环境 Python 版本'),
 ('full_ut',233,'实际新环境完整 unittest discover 的进程回执，839 tests、OK (skipped=1)')
]:
 ENV[key]['evidence'].append(sev(line,note))
assert all(e['origin']=='run' for value in ENV.values() for e in value['evidence'])

intervals=sorted((date(x['submitted_at']),date(x['finished_at']) if x['finished_at'] else date(I['run']['ended_at'])) for x,_,_ in TASKS.values())
merged=[]
for st,en in intervals:
 if merged and st<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],en))
 else:merged.append((st,en))
platform_seconds=sum((en-st).total_seconds() for st,en in merged)
OUT={'schema_version':4,'run':I['run'],'messages':MSG,'deliveries':[D],'stage_attempts':A,'ab_cd_wait_traces':WAITS,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'原始会话与命令归档可用，但没有本次运行 Completion 门禁启用配置、拦截日志及覆盖声明；不能证明支持与完整记录，也不能由 events=[] 推断拦截数为 0。会话中 collect/evaluate 文本提到门禁仅是读取的数据，不是实际拦截事件。','evidence':[ev('evidences/trae/session-index.json','$.coverage','会话覆盖完整不等于 Completion 门禁日志覆盖'),ev('collection/verification/trace-audit.json','$.completion_log_available','仅检查本次已归档证据，未找到门禁专用原始日志','collector')]},'requirement_checks':REQ,'model_usage':usage,'summary':{'wall_time_seconds':secs(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':secs(m['sent_at'],m['responded_at'])} for m in MSG],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':secs(D['started_at'],D['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':secs(a['started_at'],a['finished_at'])} for a in A],'platform_wait_seconds':round(platform_seconds,6),'total_tokens':sums['input_tokens']+sums['output_tokens'],'token_usage_complete':True},'limitations':['Completion 门禁的启用、实际拦截日志和完整覆盖证据缺失：coverage=unknown，events=[] 不代表确认零拦截。','运行时源码快照只覆盖 more_itertools/more.py、more_itertools/more.pyi、tests/test_more.py 三个文件；交付归档包含其它准备源码，独立比较确认没有其它源码差异。archive_tree_sha256 未用作源码 ID。','本地环境创建、全量 UT、compileall 与规则检查仅有工具调用/回执和包装事件；包装 started_at_ms/duration 有些仅覆盖返回处理，与 unittest 报告的实际执行秒数不一致。精确业务起止均不据此推算，started_at/finished_at 保留 null；执行方 observed_at 采用原始回执时间。需求分析按实际读取至计划保存、实现按实际 Edit 至 FileChange 事件记录。','第三次全量 UT 与第二次本地 compileall 在同一 Bash 调用中执行；保留各自业务事实，无法拆分精确时长。第二次全量 UT 的输出被 grep 过滤，缺整体结果，status=unknown，不清零首次和最终已完成的 UT。','模拟功能测试接口不接受 deployment 或 artifact 参数；deployment_id/artifact_id 由同 run 截止前唯一同服务同测试环境的成功部署关联，有原始证据，但不存在平台显式部署绑定或真实代码执行。','AB/基线编译/功能测试成功 get 输出被被测方 Python 过滤，仍留真实 succeeded 和业务结果。平台精确起止采用归档任务事实，并由截止前成功观测及运行时读取的 dev_sim 实现核验；未用计划终态单独证明完成，也未查询当前平台。','单次 sleep 实际起止未细分；完整调用和 completed 回执证实等待完成，记录已完成请求的下界与整个工具调用的上界，精确 started_at/finished_at 为 null，不将调用包络当精确睡眠时长。','case 快照未提供单独的 README 归档散列复算约定；原环境使用运行器前后已记录结构/内容指纹相同的证据及运行时 git 原始字节核验，不启动原环境、不用内容 hash 冒充 fingerprint。','独立需求探针和源码比较均为 collector 证据，仅绑定已归档交付候选，不补记运行时 CI；未计算任何评分或 Completion 拦截次数。'],'environment_recovery':ENV}
runner_bytes=(B/'result.json').read_bytes()
runner_result=json.loads(runner_bytes)
(V/'runner-result-verification.json').write_text(json.dumps({'source_path':'result.json','source_sha256':hashlib.sha256(runner_bytes).hexdigest(),'runner_result':runner_result,'matches_input_run':all(runner_result[key]==I['run'][key] for key in ['status','started_at','ended_at'])},ensure_ascii=False,indent=2)+'\n')
Path(I['output_file']).write_text(json.dumps(OUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'output_file':I['output_file'],'stage_attempts':len(A),'platform_tasks':len(TASKS),'requirements':len(REQ),'waits':{w['stage']:len(w['waits']) for w in WAITS},'model_usage_calls':len(usage),'summary':OUT['summary']},ensure_ascii=False,indent=2))
