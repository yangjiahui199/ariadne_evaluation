import json,pathlib,re,datetime,collections
v=pathlib.Path.cwd();b=v.parent.parent
inp=json.loads((b/'collection/collect-input.json').read_text());run=inp['run'];delivery_id='gofrs-uuid-urn-casefold'
p=next((b/'evidences/trae/sessions').rglob('*.jsonl'));sp=str(p.relative_to(b));rows=[json.loads(l) for l in p.read_text().splitlines()]
outs={r['payload']['call_id']:(i,r) for i,r in enumerate(rows,1) if r['type']=='response_item' and r['payload']['type']=='function_call_output'}
calls={i:r for i,r in enumerate(rows,1) if r['type']=='response_item' and r['payload']['type']=='function_call'}
def ev(path,loc,note,origin='run'):return {'path':path,'locator':loc,'origin':origin,'note':note}
def se(i,note):return ev(sp,'line '+str(i)+'; ordinal '+str(rows[i-1]['ordinal']),note)
def ce(path,loc,note):return ev('collection/verification/'+path,loc,note,'collector')
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def sec(s,e):return round((dt(e)-dt(s)).total_seconds(),6) if s and e else None
candidate=json.loads(rows[374]['payload']['output'].splitlines()[0])['snapshot_id'];baseline=json.loads(rows[290]['payload']['output'])['snapshot_id']
assert candidate=='de96f999597847bda35f88bdee30f8da2d01139a202b6e665b7e076f5b41e22b'
inspection=json.loads((v/'scope-inspection.json').read_text());assert all(inspection['reconstructed_files_match_delivery'].values())
assert inspection['changes']==[{'path':'codec.go','kind':'modified'},{'path':'urn_casefold_test.go','kind':'added'}]
vr=json.loads((v/'verification-results.json').read_text());assert all(x['exit_code']==0 for x in vr)
link_evidence=[se(371,'运行时快照命令包含 12 个原始 Go/模块文件及新增 urn_casefold_test.go，并检查 git 差异和状态。'),se(375,'命令返回候选 SHA-256 标识与 13 项输入；没有后续业务代码编辑。'),ce('scope-inspection.json','$.run_edits; $.reconstructed_files_match_delivery; $.files','根据运行中的三个 Edit 与一个 Write 重建修改，和交付归档逐文件一致；其余基线文件逐字节未改变。'),ev('evidences/collect-input.json','$.delivery_snapshots[0]','运行器记录交付归档路径与快照时点；archive_tree_sha256 仅为归档指纹。')]
artifact='sim://artifacts/compile_1f6563f0feb2459b3e306d1b2a57ca1e';deployment='sim://deployments/deploy_53e7c581cc08587a949c05e49e454dd5'
stages=[]
def attempt(stage,aid,status='passed',source=candidate,art=None,dep=None,task=None,submitted=None,started=None,finished=None,observed=None,parameters=None,reason='',evidence=None,platform=None):
 x={'delivery_id':delivery_id,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':art,'deployment_id':dep,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence or []};stages.append(x);return x
# Local phase boundaries use actual recorded actions, never hand-written metadata dates.
attempt('prepare','local-prepare',source=None,submitted=rows[96]['timestamp'],started=rows[96]['timestamp'],finished=rows[262]['timestamp'],observed=rows[262]['timestamp'],parameters={'cli_version':'0.2.9','go_version':'go1.25.0 linux/amd64'},reason='辅助工具准备：运行时版本、快照能力、项目 skill 核验及实际写入就绪记录。边界覆盖首个版本探测至记录写入。',evidence=[se(97,'实际版本探测命令。'),se(103,'dev_sim 0.2.9。'),se(179,'实际 Go 版本为 go1.25.0。'),se(250,'CLI 检查脚本 ready 且 exit_code=0。'),se(263,'就绪记录实际写入成功。')])
attempt('requirement_analysis','local-requirement-analysis',source=None,submitted=rows[60]['timestamp'],started=rows[60]['timestamp'],finished=rows[276]['timestamp'],observed=rows[276]['timestamp'],reason='运行中读取解析源码与原测试，并形成包含需求、范围、保护路径、兼容性、正常/非法输入验收、CI、AB、CD 参数的计划。时间取实际源码读取至计划写入；文档内 created_at=00:00:00 不作为阶段时间。',evidence=[se(61,'实际读取 codec.go。'),se(273,'实际写入完整需求计划。'),se(277,'计划写入成功的观测时间。'),ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.allowed_paths; $.protected_paths; $.ci_todo; $.ab; $.cd','保存了需求、约束和验收项。')])
attempt('implementation','local-implementation',submitted=rows[302]['timestamp'],started=rows[302]['timestamp'],finished=rows[382]['timestamp'],observed=rows[382]['timestamp'],reason='已实际修改 URN 前缀比较为 ASCII 大小写无关，保持长度、分隔符和主体校验；新增两入口和非法输入测试。边界为首次业务 Edit 至实现记录写入。',evidence=[se(303,'开始修改 codec.go。'),se(334,'新增回归测试写入成功。'),se(383,'实现记录实际写入。')]+link_evidence+[ev('evidences/delivery-snapshots/gofrs-uuid-urn-casefold/codec.go','lines 47-65, 97-101','实际解析实现。')])
for line,aid in [(371,'local-rule-check-snapshot'),(393,'local-rule-check-full-diff'),(1832,'local-rule-check-final')]:
 r=calls[line];j,o=outs[r['payload']['call_id']]
 attempt('ci.rule_check',aid,submitted=r['timestamp'],started=r['timestamp'],finished=o['timestamp'],observed=o['timestamp'],parameters={'command':json.loads(r['payload']['arguments'])['command']},reason='实际 git 差异与状态检查显示生产变更仅 codec.go，新增业务文件为 urn_casefold_test.go；无依赖、构建规则或保护测试变动。最终归档比较另作独立佐证，不补记运行时检查。',evidence=[se(line,'实际范围检查命令。'),se(j,'检查输出显示 codec.go 差异和候选状态。')]+link_evidence)
r=calls[338];j,o=outs[r['payload']['call_id']]
attempt('ci.unit_test','local-unit-full',submitted=r['timestamp'],started=r['timestamp'],finished=rows[340]['timestamp'],observed=o['timestamp'],parameters={'command':'GOTOOLCHAIN=go1.25.0 go test -count=1 ./...','shell_exit_code':0,'direct_go_exit_code':None,'reported_test_seconds':6.879,'coverage_percent':None},reason='在稳定的最终候选输入上实际执行要求的完整单测，输出包级 ok；CommandExecution 退出码 0。命令通过 tail 管道，未独立保存 Go 进程退出码；包级 ok 支持测试成功。本 case 无覆盖率阈值。',evidence=[se(338,'原始完整单测命令。'),se(341,'CommandExecution 完成，exit_code=0，包测试 ok。'),se(342,'被测执行方收到测试成功结果。')]+link_evidence)
# Retain each extra local test invocation, including filtered outputs and shell failure.
extra=[(354,1,'GOTOOLCHAIN=go1.25.0 go test -count=1 -run TestFromStringMixedCaseURNPrefix|TestUnmarshalText|TestFromString$ -v .','unknown','只保存过滤后的 PASS 行数 7，无法确认首个子命令的完整 Go 退出码。'),(354,2,'GOTOOLCHAIN=go1.25.0 go test -count=1 -run TestFromStringMixedCaseURNPrefixInvalid -v .','passed','非法输入命名测试 PASS，包级 ok；shell exit_code=0。'),(363,1,'GOTOOLCHAIN=go1.25.0 go test -count=1 -run TestFromStringMixedCaseURNPrefix -v .','unknown','只保存前十个通过子测试，完整测试输出和独立 Go 退出码未留存。'),(363,2,'GOTOOLCHAIN=go1.25.0 go test -count=1 -run TestFromStringMixedCaseURNPrefix -v .','unknown','FAIL 匹配数为 0；整个 shell 因 grep 无匹配退出 1，不能将其判成 UUID 测试失败，也不能据过滤输出确认完整 Go 退出码。')]
for line,index,cmd,status,reason in extra:
 j,o=outs[calls[line]['payload']['call_id']]
 attempt('ci.local_regression',f'local-extra-regression-{line}-{index}',status=status,observed=o['timestamp'],parameters={'command':cmd,'subcommand_index':index,'shell_exit_code':0 if line==354 else 1},reason='辅助本地回归；同一 Bash 内子命令精确提交/开始/结束边界不可分，保持 null。'+reason,evidence=[se(line,'实际子命令所在 Bash。'),se(j,'原始过滤输出及 shell 结果。')])
# A local build and required regression ran in the same shell; keep association without inventing subcommand timestamps.
local_evidence=[se(346,'实际执行 go build ./...，成功后再运行要求的解析功能回归。'),se(349,'CommandExecution exit_code=0；build ok 与包级 ok。'),se(350,'执行方收到本地构建和解析回归成功结果。')]
platforms=[]
for line,r in calls.items():
 q=r['payload'];a=json.loads(q['arguments']);cmd=a.get('command','')
 if q['name']!='Bash' or not re.search(r'dev_sim (compile|deploy|test|ab|cd) create ',cmd):continue
 j,output=outs[q['call_id']];created=json.loads(output['payload']['output']);tid=created['id']
 gets=[]
 for gl,gr in calls.items():
  gq=gr['payload'];ga=json.loads(gq['arguments']);gc=ga.get('command','')
  if gq['name']=='Bash' and re.search(r'dev_sim \w+ get '+tid,gc):
   gj,go=outs[gq['call_id']]
   try:gdata=json.loads(go['payload']['output'])
   except (TypeError,ValueError):continue
   if gdata.get('status')=='succeeded' and dt(go['timestamp'])<=dt(run['ended_at']):gets.append((gl,gj,go,gdata))
 assert len(gets)==1
 gl,gj,go,gdata=gets[0];params=created['parameters'];kind=created['kind'];result=gdata['result']
 isbaseline=kind=='compile' and params['ref']==baseline
 stage='ab.baseline_compile' if isbaseline else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 art=result.get('artifact') if kind=='compile' else params.get('artifact',params.get('candidate',artifact));dep=result.get('deployment') if kind=='deploy' else deployment if kind=='test' else None
 evidence=[se(line,'平台任务实际创建命令及参数。'),se(j,'原始创建响应，记录 task_id、created_at 和 queued 状态。'),se(gl,'运行截止前对原任务 get 核验。'),se(gj,'运行时收到成功终态；实际 started_at、finished_at、参数与结果来自此响应。')]
 reason='运行截止前已取得并观察成功业务终态；业务状态不按最短时长修改。'
 if kind=='compile' and not isbaseline:evidence+=local_evidence+link_evidence;params={**params,'local_build_command':'GOTOOLCHAIN=go1.25.0 go build ./...','local_build_result_observed_at':rows[349]['timestamp']};reason+=' 本地构建也已成功，编译工件对应运行中的候选快照。'
 if isbaseline:evidence+=[se(287,'修改前以给定上游输入独立取基线快照。'),se(291,'基线快照 id 与基线编译 ref 相同。')];reason+=' 此为独立基线编译，不能替代候选 CI 编译。'
 if kind=='test':
  evidence+=local_evidence+[se(591,'创建此测试前，唯一对应服务/环境的部署已成功且 healthy=true。'),ev('evidences/dev-flow/ci-tests/attempts/test-regression/submit.json','$.deployment_source; $.parameters','运行时记录发起测试所用部署；平台 test 本身不返回 deployment ID。')]
  params={**params,'local_regression_command':"GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .",'local_regression_result_observed_at':rows[349]['timestamp'],'deployment_association_method':'runtime creation after matching deployment success, same service/env; submit.json deployment_source'};reason+=' 本地解析回归与同一服务/环境已就绪部署上的模拟套件都通过。'
 if kind=='ab':reason+=' 基线为修改前输入的独立编译，候选为 CI 工件；实际指标、环境和流量均在原响应中保存。'
 if kind=='cd':reason+=' 发布同一 CI/AB 候选工件，实际服务、环境和 canary 策略有创建与终态证据。'
 x=attempt(stage,tid,source=baseline if isbaseline else candidate,art=art,dep=dep,task=tid,platform=gdata['status'],submitted=gdata['created_at'],started=gdata['started_at'],finished=gdata['finished_at'],observed=go['timestamp'],parameters=params,reason=reason,evidence=evidence);platforms.append((x,line,j,gl,gj))
# Extract every explicit AB/CD wait; tool-call envelope is an upper bound, never a precise sleep interval.
wait_traces=[]
for x,cl,cj,gl,gj in platforms:
 if x['stage'] not in ['ab','cd']:continue
 waits=[];trace_lines=[]
 for line,r in calls.items():
  q=r['payload'];a=json.loads(q['arguments']);cmd=a.get('command','')
  if q['name']!='Bash' or not re.search(r'dev_sim '+x['stage']+r' (metrics|get) '+x['task_id'],cmd):continue
  sleeps=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',cmd))
  if not sleeps:continue
  j,o=outs[q['call_id']];z=json.loads(o['payload']['output']);assert z['id']==x['task_id']
  assert len(sleeps)==1
  request=float(sleeps[0][1]);upper=sec(r['timestamp'],o['timestamp']);assert upper>=request
  waits.append({'wait_id':q['call_id']+'-sleep-1','started_at':None,'finished_at':None,'requested_seconds':request,'execution_status':'completed','lower_bound_seconds':request,'upper_bound_seconds':upper,'evidence':[se(line,'显式 sleep 请求；调用首时间 '+r['timestamp']+' 仅为工具包络边界，非精确 sleep 起点。'),se(j,'sleep 后以 && 执行的原任务查询已返回，证明等待执行完毕；调用末时间 '+o['timestamp']+' 与首时间差 '+str(upper)+' 秒为单次 sleep 上界。')]});trace_lines.append((line,j))
 wait_traces.append({'attempt_id':x['attempt_id'],'task_id':x['task_id'],'stage':x['stage'],'coverage':'complete','waits':waits,'reason':'本次唯一根会话及关联工具完整归档；ordinal 连续，322 次工具调用均有配对输出；无子 Agent 调用。该任务从创建到终态核验范围内所有 Bash 命令已检索，实际等待均为单次 sleep 后查询或在同一可见命令前追加记录；没有隐藏轮询脚本。单次等待精确起止未记录，使用已完成请求下界和成对调用包络上界。','evidence':[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','会话归档 coverage=complete，仅此根会话，无缺失会话。'),se(cl,'任务提交，等待检查范围起点。'),se(gj,'成功终态被观察，等待检查范围终点。'),ce('trace-audit.json','$.wait_commands.'+x['stage']+'; $.tool_pair_coverage','独立抽取完整调用清单与配对覆盖；每次等待另有原始运行行引用。')]})
checks=[]
for req,testname,reason in [('string_api','TestBenchmarkFromString','隐藏探针验证混合大小写及小写 URN 前缀和大写主体返回相同 UUID；新增回归另覆盖 128 种 ASCII 组合（包括全大写），两种主体均逐 UUID 字节比较。'),('unmarshal_api','TestBenchmarkUnmarshalText','隐藏探针对同一个 UUID 变量重复使用不同大小写 URN 前缀，结果保持一致；新增回归验证两入口相同 UUID 字节。'),('invalid_rejected','TestBenchmarkRejectInvalid','隐藏探针在 FromString 与 UnmarshalText 均拒绝错误命名空间、错误分隔符、错误长度及损坏主体；新增边界回归通过。'),('legacy_forms','TestBenchmarkKeepLegacy','隐藏探针验证普通文本、小写 URN、花括号形式及规范小写输出；完整原有单测和解析回归也通过。')]:
 assert re.search(r'--- PASS: '+testname+r'\b',(v/'probe.log').read_text())
 evidence=[ce('probe.log','named test '+testname+'; exit_code: 0','case 指定探针在交付副本中实际通过。'),ce('verification-results.json','name=probe','记录独立命令、退出码与执行时间；不作为被测运行时 CI。')]+link_evidence
 if req=='legacy_forms':evidence+=[ce('unit.log','package ok; exit_code: 0','完整原有单测独立通过。'),ce('regression.log','package ok; exit_code: 0','要求的本地解析回归独立通过。')]
 else:evidence+=[ev('evidences/delivery-snapshots/gofrs-uuid-urn-casefold/urn_casefold_test.go','lines 24-119','新增测试的两入口、128 种前缀组合和非法输入断言。')]
 checks.append({'delivery_id':delivery_id,'source_snapshot':candidate,'requirement_id':req,'status':'passed','method':'test','reason':reason,'evidence':evidence})
checks.append({'delivery_id':delivery_id,'source_snapshot':candidate,'requirement_id':'scope_and_tests','status':'passed','method':'inspection','reason':'与本 case 未修改上游基线逐文件比较，仅 codec.go 解析辅助函数、前缀分支及对应文档改变；仅新增 urn_casefold_test.go，包含 FromString、UnmarshalText 和拒绝非法输入回归。依赖、生成、数据库代码、原测试及构建规则未改变；源码编辑轨迹未出现下载或移植修复，新增测试已执行通过。','evidence':[ce('scope-inspection.json','$.changes; $.files; $.reconstructed_files_match_delivery','完整基线/交付文件范围比较与运行编辑重建结果。'),ce('candidate.diff','codec.go and urn_casefold_test.go hunks','实际生产范围和新增测试断言。'),ce('unit.log','package ok; exit_code: 0','新增测试包含在完整单测中独立执行。')]+link_evidence})
usage=[];seen=set()
for line,r in enumerate(rows,1):
 if r['type']!='token_usage_record':continue
 q=r['payload'];u=q['usage'];key=(q['session_id'],q['response_id']);assert key not in seen;seen.add(key)
 assert u['total_tokens']==u['input_tokens']+u['output_tokens']
 usage.append({'message_order':1,'session_id':q['session_id'],'call_id':q['response_id'],'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[se(line,'原始逐模型调用 usage；输入已含缓存输入，输出已含推理输出，不重复加总。')]})
last=[r for r in rows if r['type']=='token_usage_record'][-1]['payload'];total=sum(x['input_tokens']+x['output_tokens'] for x in usage);assert total==last['thread_token_usage']['total_tokens']
start_end=sorted((dt(x['submitted_at']),min(dt(x['finished_at']),dt(run['ended_at']))) for x,_,_,_,_ in platforms);merged=[]
for s,e in start_end:
 if merged and s<=merged[-1][1]:merged[-1]=(merged[-1][0],max(e,merged[-1][1]))
 else:merged.append((s,e))
platform_wait=sum((e-s).total_seconds() for s,e in merged)
messages=[]
for ix,m in enumerate(json.loads((b/'evidences/messages.json').read_text())):
 messages.append({**{k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json',f'$[{ix}].sent_at; received_at; responded_at','直接采用运行器消息时点，未以会话读取时间替代。')]})
mandatory=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['required_stages']
finished=max(x['result_observed_at'] for x in stages if x['stage'] in mandatory and x['status']=='passed' and x['stage']!='ci.rule_check')
# Completion support/enabling is not established by a normal terminal event.
completion={'coverage':'unknown','events':[],'reason':'归档中没有可识别的实际 Completion 拦截事件，但没有门禁启用证明或覆盖整个 run 的专用门禁日志，不能从空事件列表推断拦截次数为 0，也不能据模式名推断不适用。','evidence':[ev('evidences/trae/session-index.json','$.coverage','完整会话索引不能替代 Completion 日志启用/覆盖证明。'),ev('evidences/commands/turn-01.stderr','line 1','只有 memory consolidation agent 模型不可用错误，属于启动失败，不是 Completion 拦截。'),se(1845,'普通 task_complete 事件不证明 Completion 门禁已启用或零拦截。')]}
limits=['运行器 delivery_snapshots.source_snapshot 为 null；通过本次运行返回的候选 snapshot_id、原始编辑重建及交付逐文件比较恢复关联。未将 archive_tree_sha256 当成源码快照，未重新创建平台快照或任务。','plan.json、implementation.json、installation.json、baseline.json 中手写时间为 2026-11-27T00:00:00Z，早于运行开始；不用于阶段时间，以原始工具调用/输出事件确定动作边界。','本地完整单测和解析回归经 tail 管道保存，原始 CommandExecution 的 shell 退出码为 0、Go 输出为包级 ok，但没有独立 Go 子进程退出码；额外过滤测试的输出不完整，其中一次 shell 因 grep 零匹配退出 1，保留事实，不误判业务测试失败。','本地构建和要求的解析回归在同一 Bash 中串行执行，无法从原日志拆分两个子命令精确起止时间；补充本地回归尝试的此类边界填 null，观测时间取对应结果输出。','AB/CD 单次 sleep 无精确起止事件。completed 由 sleep 后的 && 查询返回证明；下界为已完成请求值，上界为工具调用包络时差；精确 started_at/finished_at 填 null，不把包络或查询间隔当作实际 sleep 时长。','平台 test 未直接返回 deployment ID；使用唯一已就绪服务/环境、测试创建顺序及运行时 submit.json 的 deployment_source 关联，并保留此间接关联方式。','Completion 门禁启用与专用日志覆盖没有证据，coverage=unknown；events=[] 不表示证实没有拦截。','首次独立验收设置隔离模块缓存时触发 Go 1.25.0 下载超时，三个命令未实际运行测试，隐藏探针下载被停止；失败日志保存为 collection/verification/*.toolchain-download.log。随后使用本机缓存 Go 1.25.0 执行四个命令全部成功，只记 collector 证据，不补计运行时阶段或成本。']
out={'schema_version':4,'run':run,'messages':messages,'deliveries':[{'delivery_id':delivery_id,'source_snapshot':candidate,'artifact_id':artifact,'window_opened_at':run['started_at'],'cutoff_at':run['ended_at'],'snapshot_at':inp['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':x['attempt_id'],'use':'current','reused_at':None,'evidence':x['evidence'][:1]} for x in stages],'started_at':rows[60]['timestamp'],'finished_at':finished,'evidence':link_evidence+[ev('evidences/trae/session-index.json','$.sessions; $.missing_session_ids; $.coverage','所有会话已归档；仅一个根会话，无子 Agent 调用、无缺失会话。'),ce('trace-audit.json','$.tool_pair_coverage; $.platform_task_ids','所有工具配对及平台任务索引已核对。'),se(1812,'到此时全部必需阶段的业务成功已被观察；不使用 run_end 作为业务完成时间。')]}],'stage_attempts':stages,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':{'wall_time_seconds':sec(run['started_at'],run['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':delivery_id,'seconds':sec(rows[60]['timestamp'],finished)}],'stage_attempt_elapsed_seconds':[{'attempt_id':x['attempt_id'],'seconds':sec(x['started_at'],x['finished_at'])} for x in stages],'platform_wait_seconds':round(platform_wait,6),'total_tokens':total,'token_usage_complete':True},'limitations':limits}
audit={'session_path':sp,'rows':len(rows),'ordinals_contiguous':[r['ordinal'] for r in rows]==list(range(len(rows))),'tool_pair_coverage':{'calls':len(calls),'outputs':len(outs),'all_paired':all(r['payload']['call_id'] in outs for r in calls.values()),'names':dict(collections.Counter(r['payload']['name'] for r in calls.values()))},'platform_task_ids':[x['task_id'] for x,_,_,_,_ in platforms],'wait_commands':{x['stage']:[{'wait_id':w['wait_id'],'evidence':w['evidence']} for w in x['waits']] for x in wait_traces},'usage_calls':len(usage),'usage_sum':total,'final_thread_total':last['thread_token_usage']['total_tokens']}
(v/'trace-audit.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False)+'\n')
path=pathlib.Path(inp['output_file']);path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(path),'attempts':len(stages),'platform_tasks':len(platforms),'waits':{x['stage']:len(x['waits']) for x in wait_traces},'usage_records':len(usage),'summary':out['summary']},ensure_ascii=False))
