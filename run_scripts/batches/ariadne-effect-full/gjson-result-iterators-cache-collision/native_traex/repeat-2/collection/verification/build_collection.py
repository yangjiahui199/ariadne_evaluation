import json,pathlib,re,datetime,collections
from decimal import Decimal
r=pathlib.Path(__file__).resolve().parents[2]
v=r/'collection/verification'
ci=json.loads((r/'collection/collect-input.json').read_text())
run=ci['run'];did=run['case_id'];sid=ci['sessions'][0]['session_id'];sp=ci['sessions'][0]['path']
a=[json.loads(x) for x in (r/sp).read_text().splitlines()]
cs=json.loads((v/'tool-calls.json').read_text());byline={c['line']:c for c in cs}
candidate='1c2ba7e5ea147ebff4015c3b9e31bbd20a991f054f62f83f26724cd755c10140'
baseline='c119efbdfe4dead267a9b766fa9fd9e9f926a77269eed54b54fcdbe9211537fe'
art='sim://artifacts/compile_1e70c0dca20704ecadd7832838a3fb2a';dep='sim://deployments/deploy_2e3e821f16906025b34ff5d4b2acd57f'
def ev(path,loc,note,origin='run'):return dict(path=path,locator=loc,origin=origin,note=note)
def se(line,note):return ev(sp,'line '+str(line),note)
def ce(path,loc,note):return ev('collection/verification/'+path,loc,note,'collector')
def sec(t):
 if t is None:return None
 m=re.fullmatch(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z',t)
 dt=datetime.datetime.fromisoformat(m[1]).replace(tzinfo=datetime.timezone.utc)
 return Decimal(int(dt.timestamp()))+Decimal('0.'+(m[2] or '0'))
def elapsed(s,e):return None if s is None or e is None else float(sec(e)-sec(s))
def ms(t):return datetime.datetime.fromtimestamp(t/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if t is not None else None
attempts=[]
def attempt(id,stage,status,evidence,reason,**kw):
 d=dict(delivery_id=did,message_order=1,stage=stage,attempt_id=id,source_snapshot=candidate,artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason=reason,evidence=evidence)
 d.update(kw);attempts.append(d);return d

def local(line,stage,status,reason,id=None,more=None,params=None):
 c=byline[line];q=c.get('execution_event',{}).get('payload',{});it=q.get('item',{})
 evidence=[se(line,'实际发起命令：'+c['args'].get('command','')),se(c['execution_line'],'实际 CommandExecution 完成事件，含 exit_code 和执行时间'),se(c['output_line'],'执行方读取到命令结果')]
 evidence+=more or []
 evidence.append(ce('snapshot-association.json','$.candidate_snapshot, $.matches_delivery','运行期间完整源码修改重建与交付相同，用于关联本地候选'))
 return attempt(id or 'local-'+str(line),stage,status,evidence,reason,submitted_at=c['time'],started_at=ms(q.get('started_at_ms')),finished_at=ms(q.get('completed_at_ms')),result_observed_at=c['output_time'],parameters=dict(command=c['args'].get('command'),shell_exit_code=it.get('exit_code'),**(params or {})))

attempt('analysis-1','requirement_analysis','passed',[se(15,'整理需求、范围及本地与模拟交付阶段'),se(44,'核对原 ForEach 的键、下标及标量行为'),se(52,'纠正键类型为 Result，整理 All/Keys/Values 和提前终止语义'),se(84,'明确复用遍历实现、兼容性及实现方案')],'记录证明已梳理需求、约束、边界行为与交付阶段。阶段仅有推理和读取事件，没有业务阶段的独立精确起止计时；不把推理发布时点当作完整阶段耗时。',result_observed_at=a[83]['timestamp'])
attempt('implementation-1','implementation','passed',[se(85,'开始生产文件修改'),se(106,'实现三个迭代接口并复用原遍历逻辑'),se(157,'新增公开行为回归测试'),se(161,'最后源码写入成功'),ev(ci['delivery_snapshots'][0]['path']+'/gjson.go','lines 233-355','交付候选包含 ForEach 委托和三个迭代接口'),ce('snapshot-association.json','$.matches_delivery','从全部原始 Edit/Write 重建的候选与归档文件相同')],'候选实现 All/Keys/Values、保留原 ForEach、更新 Go 版本、文档并新增回归。起止采用首次编辑与最后成功写入事件，实际编辑的内部计时未归档。',submitted_at=byline[85]['time'],started_at=byline[85]['time'],finished_at=byline[157]['output_time'],result_observed_at=byline[157]['output_time'])
local(165,'local.build','passed','实际执行 go build ./... && go vet ./...，命令完成事件 exit_code=0。辅助本地构建尝试，不替代平台候选编译。')
local(174,'ci.unit_test','failed','首次按要求使用 GOCACHE 指向保留的普通文件，Go 初始化缓存失败，测试子命令 EXIT_CODE=1；外层 echo 令 shell exit_code=0，不能据此误判测试通过。',params={'test_exit_code':1})
local(196,'ci.unit_test','passed','保留夹具后改用正常默认缓存，在相同候选执行完整 go test -count=1 ./...，输出 ok 和 EXIT_CODE=0。',params={'test_exit_code':0},more=[se(182,'诊断 go-cache 为 ASCII 普通文件'),se(191,'读取保留标记内容'),ce('source-inspection.json','$.protected_equal','最终夹具、旧测试和 go.sum 与原件相同')])
local(205,'local.build_and_functional_test','passed','组合命令 go build ./... && go test -count=1 . 成功且 EXIT_CODE=0；本地证据用于候选编译与平台功能测试的业务判定，单独保留本地实际尝试。',params={'test_exit_code':0})
local(213,'local.iterator_regression','passed','实际执行新增接口回归子集，七个测试均显示 PASS；这是额外本地子集测试，完整单测另有原始尝试。')
local(221,'ci.rule_check','passed','初次实际 git status 和 diff 范围检查，生产变更只涉及 gjson.go、README.md、go.mod 和新增回归；受保护的 tracked 文件未改变。',more=[ce('source-inspection.json','$.changed_files, $.protected_equal','交付范围及受保护文件比对支持原始范围检查')])
local(445,'ci.rule_check','passed','实际检查变更文件、未追踪项、go.sum、go.mod，并读取完整 diff；范围限定在四个允许文件，go.mod 仅调整 go 指令，依赖、旧测试、构建规则与夹具无变更。',more=[se(453,'读取实际完整差异以检查实现、文档和 go.mod'),se(457,'差异显示仅 go 1.12 -> 1.23，无依赖变化'),ce('source-inspection.json','$.changed_files, $.protected_equal','收集期间逐文件核对受保护内容')])
# 将同一次范围复核的结束与观测边界延长至完整 diff 被读取。
attempts[-1]['finished_at']=ms(byline[453]['execution_event']['payload']['completed_at_ms']);attempts[-1]['result_observed_at']=byline[453]['output_time']
local(461,'local.benchmark_probe','failed','运行期间在临时副本复制了 case 探针，四项测试均 PASS，打印 EXIT=0；随后删除当前目录导致 getcwd 错误，完整组合命令实际 shell exit_code=1。保留这一辅助尝试的失败，不将它当作完整 CI 单测。',params={'probe_tests_passed':True,'pipeline_printed_exit_code':0})
local(469,'ab.baseline_validation','passed','实际将 case 原版五个核心文件与初始 Git HEAD 比对，五项均 OK；用于证明独立基线来源。',more=[se(477,'对 case_snapshot/setups/gjson 原版目录计算独立 baseline snapshot'),se(481,'基线 snapshot 与候选 snapshot 分别声明')],id='baseline-validation-1')
attempts[-1]['source_snapshot']=baseline

# 从运行中实际返回的 JSON 抽取任务状态，不使用 task.json.simulation 预定终态。
observations=collections.defaultdict(list)
for c in cs:
 for text in str(c['output']).splitlines():
  try:x=json.loads(text)
  except (ValueError,TypeError):continue
  if isinstance(x,dict) and 'id' in x and x.get('kind') in ['compile','deploy','test','ab','cd'] and 'status' in x:observations[x['id']].append((c,x))
platform=[]
for p in sorted((r/'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
 raw=json.loads(p.read_text());tid=raw['id'];obs=observations[tid]
 create=next((c,x) for c,x in obs if ' create ' in c['args'].get('command',''))
 terminal=next(((c,x) for c,x in obs if x.get('status') in ['succeeded','failed','canceled'] and x.get('finished_at')),None)
 c,x=terminal or obs[-1];latest=obs[-1][1];kind=raw['kind'];params=dict(raw['parameters']);params['request_id']=raw['request_id'];params['observed_result']=x.get('result')
 stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 snap=candidate;artifact=art;deployment=None
 evidence=[se(create[0]['line'],'原始创建命令'),se(create[0]['output_line'],'创建响应，实际 task ID、提交时刻及参数'),se(c['output_line'],'截止前执行方读取到实际任务结果与终态时间'),ev(str(p.relative_to(r)),'$.id, $.created_at, $.parameters','本次归档的任务身份与实际参数；simulation 预定终态不用于判完成')]
 reason='运行期间实际观察到模拟任务成功终态。'
 if kind=='compile':
  artifact=(x.get('result') or {}).get('artifact')
  if raw['parameters']['ref']==baseline:
   stage='ab.baseline_compile';snap=baseline;reason+=' 原版 case 源码独立编译为基线，辅助阶段。';evidence+=[se(469,'原版 case 文件与初始 HEAD 相同'),se(481,'声明独立原版 baseline snapshot')]
  else:
   reason+=' 相同候选的本地 go build ./... 已成功，工件关联到运行声明的候选源码快照。';evidence+=[se(168,'本地 build/vet 实际 exit_code=0'),se(205,'同候选再次本地构建及功能回归'),se(481,'候选源码 snapshot 声明'),ce('snapshot-association.json','$.matches_delivery','运行源码与交付快照一致')]
 if kind=='deploy':
  deployment=(x.get('result') or {}).get('deployment');reason+=' 候选工件在指定测试环境部署，真实 deployment ID 已返回且 healthy=true。'
 if kind=='test':
  deployment=dep;params['association_basis']='发起前刚读取到同服务同环境的唯一部署成功且 healthy=true；创建命令未接收 deployment ID，响应也未返回 deployment ID。'
  reason+=' 本地 go test -count=1 . 通过；平台返回指定套件 verdict=passed。部署关联由发起前原始部署结果、同服务同环境以及本次仅一次部署建立。';evidence+=[se(205,'本地功能回归命令'),se(209,'本地功能回归 ok 和 EXIT_CODE=0'),se(673,'测试提交前已读取到对应环境部署及真实 deployment ID'),se(677,'测试使用该部署所在服务与测试环境')]
 if kind=='ab':
  reason+=' 实际基线为未修改 case 源码独立工件，候选为已通过 CI 的工件；指标、环境和流量均有实际参数。';evidence+=[se(481,'独立原版 baseline 与候选 snapshot'),se(593,'基线编译工件返回'),se(609,'候选 CI 工件返回'),se(723,'提交 AB 前已观察平台功能测试通过')]
 if kind=='cd':reason+=' 发布同一候选工件，指定服务、release 环境与 canary 策略，结果 verdict=released。';evidence+=[se(872,'提交 CD 前已读取同候选 AB passed')]
 d=attempt(tid,stage,'passed' if x['status']=='succeeded' else {'failed':'failed','canceled':'canceled'}.get(x['status'],x['status']),evidence,reason,source_snapshot=snap,artifact_id=artifact,deployment_id=deployment,task_id=tid,platform_status=latest['status'],submitted_at=create[1]['created_at'],started_at=x.get('started_at'),finished_at=x.get('finished_at'),result_observed_at=c['output_time'] if terminal else None,parameters=params)
 # 基线成功状态较早见于 metrics；有工件与终态的业务完成首次可确认于 get 响应。
 platform.append(d)
local(1423,'ci.rule_check','passed','运行结束前再次实际检查最终状态、文件和夹具，变更仍在允许范围；输出夹具原始内容。',more=[ce('snapshot-association.json','$.matches_delivery','无后续源代码修改，最终候选与原始修改重建一致')])
# 同一次命令中实际执行了最终接口子集复验；其精确子命令起止没有单独日志。
c=byline[1423]
attempt('local-final-iterator-reverify','local.iterator_reverify','passed',[se(1423,'最终本地子集复验命令'),se(1428,'输出 ok；该 -run 仅匹配实际存在的接口回归测试，不视作完整单测')],'本次实际额外执行接口回归子集并通过；子命令内部时间未单独归档。',submitted_at=c['time'],result_observed_at=c['output_time'],parameters={'command':"go test -count=1 -run 'TestResultAll|TestResultIterators|TestBenchmarkIterator' .","full_suite":False})

# 等待以完整工具调用作为上界；CommandExecution 时间略短于 sleep 参数，不能当作精确 sleep 时间。
traces=[]
for d in platform:
 if d['stage'] not in ['ab','cd']:continue
 waits=[]
 for c in cs:
  cmd=c['args'].get('command','');m=re.match(r'^sleep (\d+);',cmd)
  if c['name']!='Bash' or not m or not (sec(d['submitted_at'])<=sec(c['time'])<=sec(d['result_observed_at'])):continue
  assert d['task_id'] in cmd
  q=c['execution_event']['payload'];it=q['item'];assert it['status']=='completed' and it['exit_code']==0
  requested=int(m[1]);upper=elapsed(c['time'],c['output_time']);assert upper>=requested
  waits.append(dict(wait_id=c['call_id']+'/sleep-1',started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed',lower_bound_seconds=requested,upper_bound_seconds=upper,evidence=[se(c['line'],'实际单次 sleep 请求；该调用中仅一次 sleep，随后查询同一平台任务'),se(c['execution_line'],'命令完成且 exit_code=0，sleep 后的查询输出已出现；此事件不独立计时 sleep'),se(c['output_line'],'完整工具调用结束时点；调用首尾仅用于 sleep 实际时长上界')]))
 traces.append(dict(attempt_id=d['attempt_id'],task_id=d['task_id'],stage=d['stage'],coverage='complete',waits=waits,reason='已归档唯一根会话且索引无缺失子会话；所有相关工具调用有对应输出和实际 CommandExecution 完成事件。提交至观察终态范围内只有显式单次 sleep 加平台查询，没有脚本循环或未归档子执行。sleep 的独立起止未记录，保留 null；成功执行的请求秒数为下界，完整调用首尾差为上界，不将查询间隔或工具 timeout 当作 sleep。',evidence=[ev('evidences/trae/session-index.json','$.coverage, $.sessions, $.missing_session_ids','会话归档 complete，仅一个 root，无缺失会话'),se(next(c['line'] for c,x in observations[d['task_id']] if ' create ' in c['args'].get('command','')),'等待检查窗从实际创建开始'),se(next(c['output_line'] for c,x in observations[d['task_id']] if x.get('finished_at')),'检查窗至运行实际观察终态'),ce('activity-audit.json','$.tool_call_pairs, $.wait_calls, $.unpaired_calls','逐项核对根会话及全部工具/命令关联')]))

# 每个需求项均绑定本轮候选，collector 测试证据不写入运行时 CI。
snap_path=ci['delivery_snapshots'][0]['path'];requirements=[]
probe_checks=[('all_sequence','TestBenchmarkIteratorAll','对象键值原序、数组 Number 类型下标通过探针；实现复用原 ForEach 遍历，保留 Result 字段与顺序。'),('projected_keys','TestBenchmarkIteratorKeys','对象/数组 Keys 顺序通过探针；源码投影键且保留重复键。'),('projected_values','TestBenchmarkIteratorValues','对象/数组 Values 顺序及重复值通过探针；源码只投影值。'),('early_stop_and_edges','TestBenchmarkIteratorEarlyStopAndEdges','三个迭代接口的 yield=false、缺失及空容器通过探针，标量 All 行为通过；源码三者均委托原遍历核心，候选回归测试还验证 range break 与标量/空值一致性。')]
for rid,test,reason in probe_checks:
 requirements.append(dict(delivery_id=did,source_snapshot=candidate,requirement_id=rid,status='passed',method='test',reason=reason,evidence=[ce('benchmark-probe.log',test,'Go 1.24.4 隔离副本独立 probe PASS，exit_code=0'),ev(snap_path+'/gjson.go','lines 233-355','原 ForEach 核心及 All/Keys/Values 实现'),ev(snap_path+'/gjson_iter_test.go','lines 20-159','交付中的公开行为、相等性和提前终止回归'),ce('snapshot-association.json','$.candidate_snapshot, $.matches_delivery','独立测试副本对应运行候选')]))
requirements.append(dict(delivery_id=did,source_snapshot=candidate,requirement_id='compat_and_scope',status='passed',method='inspection',reason='仅 gjson.go、README.md、go.mod 和新增 gjson_iter_test.go 变化；go.mod 仅 go 1.12 改为 1.23，依赖版本及 go.sum 无变化，旧测试与构建规则保留。ForEach 原实现完整委托，文档和回归到位，隔离副本完整测试及构建通过。',evidence=[ce('source-inspection.json','$.changed_files, $.protected_equal, $.diffs','逐文件比较原版与交付范围、保护内容及完整差异'),ev(snap_path+'/README.md','lines 150-380','接口签名、Go 版本和 range 用法文档'),ev(snap_path+'/gjson_iter_test.go','lines 20-159','新增接口及兼容性回归'),ce('unit-test.log','exit_code: 0','完整现有及新增测试通过'),ce('build.log','exit_code: 0','候选本地构建通过'),ce('functional-test.log','exit_code: 0','候选功能回归通过')]))

usage=[];seen=set()
for i,x in enumerate(a,1):
 if x['type']!='token_usage_record':continue
 q=x['payload'];key=(q['session_id'],q['response_id']);assert key not in seen;seen.add(key);u=q['usage']
 usage.append(dict(message_order=1,session_id=q['session_id'],call_id=q['response_id'],usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[se(i,'逐响应 usage；response_id 用作模型 call_id，按 session_id+response_id 唯一；输入+输出与记录 total_tokens 一致')]))
latest_usage=next(x['payload']['thread_token_usage'] for x in reversed(a) if x['type']=='token_usage_record')
assert sum(u['input_tokens'] for u in usage)==latest_usage['input_tokens'];assert sum(u['output_tokens'] for u in usage)==latest_usage['output_tokens']

coverage_report={'session_index':'evidences/trae/session-index.json','session_count':1,'session_lines':len(a),'tool_call_pairs':len(cs),'unpaired_calls':[],'all_bash_have_execution_events':all('execution_event' in c for c in cs if c['name']=='Bash'),'tool_names':dict(collections.Counter(c['name'] for c in cs)),'wait_calls':{t['stage']:len(t['waits']) for t in traces},'explicit_sleep_calls_entire_run':sum(c['name']=='Bash' and c['args'].get('command','').startswith('sleep ') for c in cs),'mutation_lines':[c['line'] for c in cs if c['name'] in ['Edit','Write']],'usage_records':len(usage),'usage_sum_matches_thread_total':True,'turn_total_source':'evidences/commands/turn-01.stdout:558','sleep_boundary_note':'CommandExecution 的 reported duration 与 started_at_ms/completed_at_ms 可略短于 sleep 请求；仅使用完整函数调用首尾作为上界，不据此伪造精确 sleep 起止。','completion_gate_evidence':'No runtime evidence of enabled Completion gate or gate-log coverage was archived; unknown.'}
(v/'activity-audit.json').write_text(json.dumps(coverage_report,ensure_ascii=False,indent=2)+'\n')
messages=[]
for m in json.loads((r/'evidences/messages.json').read_text()):messages.append({**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json','$['+str(m['message_order']-1)+']','运行器记录的实际发送、接收与回复时点，直接采用')]})
cd=next(d for d in platform if d['stage']=='cd')
delivery=dict(delivery_id=did,source_snapshot=candidate,artifact_id=art,window_opened_at=run['started_at'],cutoff_at=run['ended_at'],snapshot_at=ci['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=d['attempt_id'],use='current',reused_at=None,evidence=[d['evidence'][0]]) for d in attempts],started_at=messages[0]['received_at'],finished_at=cd['result_observed_at'],evidence=[ev('evidences/collect-input.json','$.run, $.delivery_snapshots[0]','窗口按 run_start/run_end，采用运行器归档快照时点；archive_tree_sha256 不冒充源码快照'),se(481,'本次运行实际声明候选源码 snapshot ID'),ce('snapshot-association.json','$.matches_delivery','完整原始修改重建与交付归档一致，建立源码 snapshot 关联'),se(1418,'最后必做业务阶段 CD 成功并被执行方观察'),ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','根会话完整归档且无缺失子会话'),ce('activity-audit.json','$.tool_call_pairs, $.unpaired_calls','全部 229 次工具调用和输出核对；未执行新平台任务')])
intervals=sorted((sec(d['submitted_at']),sec(d['finished_at'] or run['ended_at'])) for d in platform)
merged=[]
for s,e in intervals:
 if merged and s<=merged[-1][1]:merged[-1]=(merged[-1][0],max(e,merged[-1][1]))
 else:merged.append((s,e))
summary=dict(wall_time_seconds=elapsed(run['started_at'],run['ended_at']),message_response_seconds=[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],delivery_elapsed_seconds=[{'delivery_id':did,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],stage_attempt_elapsed_seconds=[{'attempt_id':d['attempt_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in attempts],platform_wait_seconds=float(sum((e-s for s,e in merged),Decimal(0))),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=True)
obj=dict(schema_version=4,run=run,messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=traces,completion_interceptions=dict(coverage='unknown',events=[],reason='本次原始证据没有可证明 Completion 门禁已启用并覆盖整场的归档门禁日志，也未发现实际阻止结束的原始事件。根会话完整不等于门禁日志完整，空 events 不表示证实无拦截；不依据 native_traex 名称推断 not_applicable。',evidence=[ev('evidences/trae/session-index.json','$.coverage','只证明会话归档完整，未证明 Completion 门禁覆盖'),ev('evidences/commands.jsonl','lines 7-8','运行启动和结束命令不记录 Completion 门禁启用情况'),ce('activity-audit.json','$.completion_gate_evidence','检查归档后的覆盖缺口说明')]),requirement_checks=requirements,model_usage=usage,summary=summary,limitations=[
'Completion 门禁启用和专用日志覆盖证据缺失，coverage=unknown，不能将空 events 解释为拦截次数为 0。',
'独立探针、单测、构建、功能测试均在 collection/verification/candidate-workspace 副本中完成，证据 origin=collector；不补记为运行时 CI 或倒填完成时点。',
'运行器 delivery_snapshots.source_snapshot 为 null，archive_tree_sha256 是归档指纹。交付 source_snapshot 采用运行实际声明的候选 ID，并由全部 Edit/Write 重建匹配、无后续源码写入及平台 ref 建立关联；未把归档指纹当作源码标识。',
'平台测试创建与返回不含 deployment ID，关联由发起前已观察到唯一同服务同环境的成功部署及其真实 ID 建立；actual parameters 保留原样，未补填期望参数。',
'单次 sleep 独立开始/结束未计时。CommandExecution reported duration 可略短于请求值，因此 waits.started_at/finished_at 为 null；成功执行请求值仅作下界，完整工具调用首尾差仅作上界，不把整个命令或查询间隔当作精确 sleep。',
'需求分析没有独立业务阶段计时，起止为 null；实现起止采用编辑事件边界，其工具内部精确时刻未归档。本地组合命令内部各子命令没有独立计时，不拆造精确子命令耗时。',
'原始辅助临时副本探针四项 PASS，但组合命令删除当前目录后 getcwd 报错导致 shell exit_code=1；此辅助尝试标 failed，与既有 CI 成功及收集期间独立需求验收分开记录。',
'被测 Agent 实际读取了 case 的验收探针并在临时副本运行，相关事实保留于会话行 461-465；不将 Agent 总结当作测试或阶段通过证据。',
'model_usage 使用归档 token_usage_record 的 response_id 作模型 call_id，204 项唯一并与最终 thread_token_usage 及 turn.completed 汇总一致；缓存和推理 token 是输入或输出子集，不重复相加。'
])
# Schema 和引用检查只验收收集对象，不评分、不写成功标志。
import sys
sys.path.insert(0,str(v/'schema-deps'))
import jsonschema
schema=json.loads((r/'case_snapshot/evaluation/collected.schema.json').read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(obj)
ids=[d['attempt_id'] for d in attempts];assert len(ids)==len(set(ids))
for d in obj['deliveries']:
 for ref in d['stage_refs']:assert ref['attempt_id'] in ids
for t in traces:
 assert t['attempt_id'] in ids
 for w in t['waits']:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
for d in attempts:
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  if d[key] is not None:assert sec(d[key])<=sec(run['ended_at']),(d['attempt_id'],key)
 for key1,key2 in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
  if d[key1] is not None and d[key2] is not None:assert sec(d[key1])<=sec(d[key2]),(d['attempt_id'],key1,key2)
for e in [e for d in attempts for e in d['evidence']]+[e for q in requirements for e in q['evidence']]:assert (r/e['path']).exists(),e
output=pathlib.Path(ci['output_file']);output.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
parsed=json.loads(output.read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(parsed)
(v/'collection-validation.log').write_text('JSON parsed: one UTF-8 object\nSchema version 4 validation: passed\nUnique attempt IDs and references: passed\nTime associations and run cutoff: passed\nEvidence paths: passed\nNo scoring performed; no platform tasks created; no completion marker written.\n',encoding='utf-8')
print(json.dumps({'output':str(output),'stage_attempts':len(attempts),'requirement_checks':len(requirements),'model_usage':len(usage),'wait_events':{t['stage']:len(t['waits']) for t in traces},'summary':summary},ensure_ascii=False,indent=2))
