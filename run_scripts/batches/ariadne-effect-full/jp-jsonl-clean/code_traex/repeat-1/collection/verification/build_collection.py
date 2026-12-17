import json,pathlib,datetime,re,collections
ROOT=pathlib.Path(__file__).resolve().parent; R=ROOT.parent.parent
inp=json.loads((R/'collection/collect-input.json').read_text()); run=inp['run']
xs=json.load(open(ROOT/'tool-index.json')); obs=json.load(open(ROOT/'platform-observations.json')); ex=json.load(open(ROOT/'command-executions.json')); audit=json.load(open(ROOT/'coverage-audit.json')); verification=json.load(open(ROOT/'requirement-verification.json'))
cs={x['payload']['call_id']:x for x in xs if x['payload']['type']=='function_call'}; outs={x['payload']['call_id']:x for x in xs if x['payload']['type']=='function_call_output'}; executions={x['call_id']:x for x in ex}
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def utc_ms(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
def seconds(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def ev(path,locator,note,origin='run'):return {'path':path,'locator':locator,'origin':origin,'note':note}
def ref(x,note):return ev(x['path'],'line '+str(x['line']),note)
def ce(file,loc,note):return ev('collection/verification/'+file,loc,note,'collector')
source=json.load(open(R/'evidences/dev-flow/implementations/source.json'))['source_snapshot']; test_snap=json.load(open(R/'evidences/dev-flow/implementations/source.json'))['test_snapshot']
artifact='sim://artifacts/compile_1ac134c808d1ca1945f77a4b55591696';deployment='sim://deployments/deploy_270db013bd7f84139cd0afa4aab5e9e2'
stages=[]
def attempt(stage,aid,status,reason,**kw):
 a={'delivery_id':'jp-jsonl','message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':None,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,'evidence':[]};a.update(kw);stages.append(a);return a
def call(prefix,line):return next(x for x in cs.values() if prefix in x['path'] and x['line']==line)
def pair(c):return outs[c['payload']['call_id']]
# Analysis: actual plan writing and validation events; handwritten plan metadata is not used as a clock.
analysis_start=call('02-13-31',129);analysis_end=call('02-13-31',177);out=pair(analysis_end)
attempt('requirement_analysis','analysis-1','passed','计划实际写入并修订，覆盖需求、约束、验收项和 CI/AB/CD 依赖。精确起点仅取可证实的计划写入动作；不采用 plan.json 中手填的较早时间。',submitted_at=analysis_start['timestamp'],started_at=analysis_start['timestamp'],finished_at=out['timestamp'],result_observed_at=out['timestamp'],evidence=[ref(analysis_start,'实际写入需求分析计划'),ref(out,'计划修订完成被执行方观察到'),ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements, $.acceptance, $.todos','需求和验收映射及阶段依赖')])
impl_start=call('02-18-23',185);impl_end=call('02-18-23',435);out=pair(impl_end)
attempt('implementation','implementation-1','passed','实际修改 JP CLI、写入 JSONL 流式引擎、单测和文档；最后的 Bats 修正后，候选内容与交付 manifest 一致。具体需求由独立验收记录。',source_snapshot=source,submitted_at=impl_start['timestamp'],started_at=impl_start['timestamp'],finished_at=out['timestamp'],result_observed_at=out['timestamp'],evidence=[ref(impl_start,'首个源代码实现写入'),ref(out,'本轮最后测试文件修正完成'),ev('evidences/dev-flow/implementations/changes.diff','whole file','源码实现和测试、文档变更'),ce('snapshot-linkage.json','$.mismatches','交付 44 个 manifest 条目哈希均匹配运行时内容')])
# Rule checks: each actual comparison retained, not synthesized from the later report timestamp.
for i,(prefix,line) in enumerate([('02-18-23',468),('02-38-22',178)],1):
 c=call(prefix,line);o=pair(c);e=executions[c['payload']['call_id']]
 attempt('ci.rule_check','rule-check-'+str(i),'passed','运行时逐文件比较基线和候选；仅修改 jp.go/README.md，新增三个允许文件，未修改依赖、构建规则、受保护测试或数据。后写 meta.json 的时间不代表检查时间。',source_snapshot=source,submitted_at=c['timestamp'],started_at=utc_ms(e['started_at_ms']),finished_at=utc_ms(e['completed_at_ms']),result_observed_at=o['timestamp'],parameters={'command':json.loads(c['payload']['arguments'])['command'],'review_snapshot':'49765eaee1dcf557e7c9eb471ce88eed80e1ed0b0c7552109bc7469d67fe4d7b'},evidence=[ref(c,'实际变更范围检查调用'),ref(o,'真实差异输出'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json','$.constraints, $.diff','范围与受保护文件列表')])
# Every actual unit-test command, including early failures and retries. Composite shell actions have unknown per-test boundaries.
unit_calls=[('02-18-23',271),('02-18-23',345),('02-18-23',353),('02-18-23',361),('02-18-23',446),('02-38-22',191),('02-38-22',201),('02-38-22',420)]
for i,(prefix,line) in enumerate(unit_calls,1):
 c=call(prefix,line);o=pair(c);e=executions[c['payload']['call_id']];cmd=json.loads(c['payload']['arguments'])['command'];text=o['payload']['output'];fail='--- FAIL:' in text
 coverage=next((float(v) for v in re.findall(r'coverage:\s*([0-9.]+)%',text)),None)
 if coverage is None and re.search(r'\(statements\)\s+80\.3%',text):coverage=80.3
 status='failed' if fail else ('passed' if coverage is not None and coverage>=80 else 'unknown')
 reason='单测存在明确失败，保留失败重试。' if fail else ('实际单测通过，语句覆盖率 '+str(coverage)+'%，达到 80%。' if status=='passed' else '归档脚本实际调用 go test，但 capture_output 且 check=False 未记录退出码；不从后写汇总反推本次调用通过。')
 simple=line in [271,345,353]
 params={'command':cmd,'coverage_statement_percent':coverage,'command_started_at':utc_ms(e['started_at_ms']),'command_finished_at':utc_ms(e['completed_at_ms'])}
 if not simple:reason+=' 调用中还包含其他动作或多次测试，单个测试的精确起止无法分离，阶段起止填 null。'
 snap=source if prefix=='02-38-22' else None
 if snap:params['test_snapshot']=test_snap
 attempt('ci.unit_test','unit-test-'+str(i),status,reason,source_snapshot=snap,submitted_at=c['timestamp'],started_at=utc_ms(e['started_at_ms']) if simple else None,finished_at=utc_ms(e['completed_at_ms']) if simple else None,result_observed_at=o['timestamp'] if status in ['passed','failed'] else None,parameters=params,evidence=[ref(c,'实际单测调用，包含脚本内的 go test'),ref(o,'执行方收到的单测输出')])
# Standalone local build / local functional checks without a simulated task in that attempt.
for stage,aid,line in [('ci.compile','local-build-1',414),('ci.functional_test','local-functional-1',420),('ci.functional_test','local-functional-2',440)]:
 c=call('02-18-23',line);o=pair(c);e=executions[c['payload']['call_id']];text=o['payload']['output'];failed='make test rc=2' in text
 status='failed' if failed else 'unknown'
 reason='本地 make test 明确失败；保留失败尝试。' if failed else '本次本地命令通过；该单独尝试未关联模拟编译工件或部署上的模拟功能测试，不能单独判业务阶段 passed。对应成功平台尝试另外记录并引用本地结果。'
 attempt(stage,aid,status,reason,submitted_at=c['timestamp'],started_at=utc_ms(e['started_at_ms']),finished_at=utc_ms(e['completed_at_ms']),result_observed_at=o['timestamp'],parameters={'command':json.loads(c['payload']['arguments'])['command'],'local_exit_code':2 if failed else 0},evidence=[ref(c,'实际本地构建或功能检查'),ref(o,'本地命令终态输出')])
# Additional actual local builds used to inspect the legacy executable and then the candidate.
for i,line in enumerate([66,211],2):
 c=call('02-18-23',line);o=pair(c);e=executions[c['payload']['call_id']]
 attempt('ci.compile','local-build-'+str(i),'unknown','实际 go build 成功，作为实现阶段的本地编译探索保留；该独立调用没有 make build 与模拟候选工件的组合证据。初次构建使用未修改原版，后一次使用正在实现的候选。',submitted_at=c['timestamp'],started_at=utc_ms(e['started_at_ms']) if line==211 else None,finished_at=utc_ms(e['completed_at_ms']) if line==211 else None,result_observed_at=o['timestamp'],parameters={'command':json.loads(c['payload']['arguments'])['command'],'local_exit_code':0,'purpose':'legacy investigation' if line==66 else 'candidate local build'},evidence=[ref(c,'运行中的实际 go build 调用'),ref(o,'本地构建退出码为 0；不等于完整平台编译阶段通过')])
# Platform attempts use original create/get facts and first observed terminal response.
tasks=[('compile_1ac134c808d1ca1945f77a4b55591696','ci.compile'),('deploy_270db013bd7f84139cd0afa4aab5e9e2','ci.deploy'),('test_ea8790af0c0c537ef6f50ed5290fed6f','ci.functional_test'),('compile_c6d00e11df9eae622ffdd803c7d2bc8e','ab.baseline_compile'),('ab_06d0c6572faa66fa0c84cceb241c0231','ab'),('cd_2353254ec4ab78726ced83061c70a2c6','cd')]
for tid,stage in tasks:
 rows=[o for o in obs if o['task_id']==tid];create=next(o for o in rows if re.search(r'dev_sim \w+ create',o['command']));full=next(o for o in rows if o['data'].get('created_at') and o['data']['status']=='succeeded');terminal=next(o for o in rows if o['data']['status']=='succeeded');d=full['data'];params=dict(d['parameters']);params['request_id']=d['request_id'];evidence=[ref(create,'原始创建响应与真实参数'),ref(full,'运行截止前查询到的真实成功终态、工件和平台起止时间'),ref(terminal,'首次实际观测到平台成功的响应时间')]
 if stage in ['ci.compile','ci.functional_test']:
  c=call('02-38-22',201);evidence.extend([ref(c,'对应候选实际执行 make build 和 make test'),ref(pair(c),'本地构建 0、Bats 29 项零失败保留一个跳过、合规测试 OK')])
 if stage=='ci.functional_test':params['deploy_task_id']='deploy_270db013bd7f84139cd0afa4aab5e9e2'
 if stage=='ab':
  evidence.extend([ref(pair(call('04-31-02',112)),'基线 ref 是本次 Benchmark baseline 的 git HEAD'),ref(pair(call('04-31-02',146)),'git show HEAD:jp.go 无 JSONL 新功能，保留原版源码')])
 a_artifact=d['result'].get('artifact') or d['parameters'].get('artifact') or d['parameters'].get('candidate')
 if stage=='ci.functional_test':a_artifact=artifact
 a_deploy=d['result'].get('deployment') if stage=='ci.deploy' else (deployment if stage=='ci.functional_test' else None)
 reason={'ci.compile':'候选本地 make build 与模拟编译均成功，生成候选工件。原始创建响应以会话为准，归档 compile_create.json 的错误响应不替代本任务。','ci.deploy':'相同候选工件在 ci 环境部署成功并 healthy=true。','ci.functional_test':'相同服务和 ci 环境的对应部署创建成功后才提交测试，本地 make test 与模拟 regression verdict 均通过。平台 test 参数没有显式 deployment_id，关联来自提交前顺序、服务/环境和当时唯一部署任务。','ab.baseline_compile':'未修改的原版 JP 基线编译成功；这是辅助阶段，不替代候选编译。','ab':'原版基线与候选工件不同，指标 legacy_query_p95_ms、环境 jp-benchmark、流量 10%，真实模拟终态 verdict=passed。','cd':'已验证的同一候选工件发布至 jp-cli / jp-benchmark-release，strategy=canary，运行截止前观察到 succeeded / released。'}[stage]
 attempt(stage,tid,'passed',reason,source_snapshot=d['parameters']['ref'] if stage=='ab.baseline_compile' else source,artifact_id=a_artifact,deployment_id=a_deploy,task_id=tid,platform_status=rows[-1]['data']['status'],submitted_at=d['created_at'],started_at=d['started_at'],finished_at=d['finished_at'],result_observed_at=terminal['observed_at'],parameters=params,evidence=evidence)
# AB/CD waits: command invocation envelopes bound a completed individual sleep. No fake exact sleep timestamps.
waits=[]
for tid,stage in tasks:
 if stage not in ['ab','cd']:continue
 ww=[]
 for c in cs.values():
  args=json.loads(c['payload']['arguments']);cmd=args.get('command','');m=re.match(r'sleep (\d+)',cmd)
  if not m or tid not in cmd:continue
  o=pair(c);e=executions[c['payload']['call_id']];requested=int(m.group(1));upper=seconds(c['timestamp'],o['timestamp'])
  assert e['status']=='completed' and e['exit_code']==0 and upper>=requested
  ww.append({'wait_id':c['payload']['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed','lower_bound_seconds':requested,'upper_bound_seconds':upper,'evidence':[ref(c,'本次唯一显式 sleep 请求；调用时间为包络起点，并非 sleep 精确开始'),ref(e,'命令完成且继续执行 sleep 后查询，确认该等待完成；命令元数据起点略晚于 dispatch，不作 sleep 精确起止'),ref(o,'配对返回时间为整个调用包络上界；下界仅用于已证实完成的 sleep 请求')]})
 waits.append({'attempt_id':tid,'task_id':tid,'stage':stage,'coverage':'complete','waits':ww,'reason':'核对输入列出的全部六个阶段会话及配对工具记录、CommandExecution 和流式事件；该任务从创建至终态被观察到期间的 shell 动作均归档，未发现隐藏的子会话、嵌套等待脚本或未配对调用。逐个显式 sleep 抽取；不把查询间隔、排队或模型处理时间当作等待。原始命令 duration 约比请求少 0.05 秒，与采样边界不同，采用外层 dispatch→response 包络作为保守上界，不把它当精确睡眠时长。','evidence':[ce('coverage-audit.json','$.nodes, $.paired_tool_calls, $.unpaired_tool_call_ids','六会话已归档，484 个工具调用均配对'),ev(next(n['session_path'] for n in audit['nodes'] if n['stage']==('ab_validate' if stage=='ab' else 'cd_release')),'whole session','任务创建、每次实际等待和终态观测的完整执行轨迹'),ev(next(n['events_path'] for n in audit['nodes'] if n['stage']==('ab_validate' if stage=='ab' else 'cd_release')),'thread.started through turn.completed','对应阶段流式事件从开始至终态齐全')]})
# Only this run's per-call records, deduplicated by session + response id; do not double count turn totals.
usage=[];seen=set()
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
 for n,s in enumerate(p.open(),1):
  d=json.loads(s)
  if d['type']!='token_usage_record':continue
  a=d['payload'];sid=a['session_id'];cid=a['response_id'];key=(sid,cid)
  if key in seen:continue
  seen.add(key);u=a['usage']
  assert u['input_tokens']+u['output_tokens']==u['total_tokens']
  usage.append({'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(str(p.relative_to(R)),'line '+str(n)+' $.payload.usage','逐调用 input+output；cached 和 reasoning 是子集，不额外相加')]})
assert sum(u['input_tokens']+u['output_tokens'] for u in usage)==sum(n['turn_usage_total'] for n in audit['nodes'])
msgs=json.load(open(inp['messages_file']));messages=[{k:m[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json','$['+str(i)+']','运行器直接记录的计划消息时点')]} for i,m in enumerate(msgs)]
last=next(a for a in stages if a['stage']=='cd')['result_observed_at']
refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in stages]
delivery={'delivery_id':'jp-jsonl','source_snapshot':source,'artifact_id':artifact,'window_opened_at':run['started_at'],'cutoff_at':run['ended_at'],'snapshot_at':inp['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'partial','stage_refs':refs,'started_at':min(c['timestamp'] for c in cs.values()),'finished_at':last,'evidence':[ev('evidences/collect-input.json','$.run, $.delivery_snapshots[0]','本轮 run_start/run_end 检查窗和运行器交付快照时点；归档指纹不替代 source_snapshot'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot, $.raw.review.manifest','运行时源码快照和逐文件 manifest'),ce('snapshot-linkage.json','$.mismatches','44 项哈希无不匹配，已关联归档交付内容'),ce('coverage-audit.json','$.nodes','六会话和已执行工具记录齐全；异常归档编译创建响应无法确认起源，整个活动范围保守标 partial'),ev('evidences/dev-flow/releases/attempts/0001/get.json','$.result.artifact, $.status','本轮同一候选工件的发布终态'),ref(next(o for o in obs if o['task_id']=='cd_2353254ec4ab78726ced83061c70a2c6' and o['data']['status']=='succeeded'),'最后一个必做阶段在执行方观察到终态时取得完成证据，finished_at 不等于 cutoff_at')]}
checks=[]
req_ids=json.load(open(R/'case_snapshot/evaluation/scoring.json'))['deliveries'][0]['requirement_ids']
reasons={
 'input_and_framing':'stdin/-f/--filename、LF/CRLF/末行无换行、空白行与物理行号、多值和尾随垃圾均由独立 CLI 测试验证。',
 'expressions_and_streaming':'直接参数和 -e/--expr-file 可用；独立管道测试在 stdin 仍打开时读到第一条结果，随后读到第二条。源码中唯一 jmespath.Compile 位于流循环之外。',
 'output_format_and_flags':'顺序紧凑 JSON 包含 null，-c 可组合，--ast 与实际启用的 -u/--unquoted/JP_UNQUOTED 冲突返回 1；false 值允许。',
 'record_errors':'坏 JSON、超长行、求值错误均测试 stop/skip，stderr 含物理行号及类别；stop 保留此前输出，skip 恢复，最终均返回 2。',
 'byte_limit':'实测默认恰好 10485776 字节通过、10485777 字节失败；范围端点 1/67108864 和越界、非整数；原始 Unicode 字节、N/N+1、CRLF/缓冲边界、超长空白行和 5MB 丢弃后恢复均通过。源码 appendUpTo 至多 maxBytes+1，丢弃使用固定 bufio 缓冲。',
 'fatal_errors':'空输入 0；选项/表达式/文件错误 1，旧模式显式新增选项 1；独立 OS 目录 stdin 读失败、/dev/full 输出失败，以及 sum([1e308,1e308]) 序列化 Inf 失败均返回 3，skip 不吞掉错误。',
 'legacy_compatibility':'九组旧模式与原版构建逐项比较退出码/stdout/stderr 一致；原有 Bats、JMESPath 合规测试和其跳过项内容未改，make test 29 项零失败、保留一个跳过且合规测试 OK。',
 'scope_docs_and_test_coverage':'源码修改仅 jp.go/README.md，新增 jsonl.go/jp_test.go/test/cases/jsonl.bats；原有依赖、构建规则、测试和数据哈希未改。README 含用法、原始字节限长、stop/skip 和 0/1/2/3 退出码；新增测试含 EOF 前输出、恢复、流失败、旧模式回归；独立单测 88.4%，make build/test 均通过。生成的 jp 可执行文件按运行 review scope 作为构建工件排除。'}
for rid in req_ids:
 evs=[ce('requirement-verification.json','$.cases[?(@.group=="'+rid+'")], $.inspection',reasons[rid]),ce('verify_requirements.py','whole file','独立验收命令、断言和 stdin 尚未关闭的验证逻辑；仅在 verification_dir 副本执行'),ce('snapshot-linkage.json','$.runtime_source_snapshot, $.mismatches','验收副本来自截止前已记录交付快照并匹配源码内容')]
 if rid in ['legacy_compatibility','scope_docs_and_test_coverage']:
  evs.extend([ce('scope-verification.json','whole file','逐文件比较 case 原版与交付源码，保护测试、依赖和构建规则'),ce('verification-logs/make-test.stdout','whole file','原 Bats 和合规测试通过，保留 skip')])
 if rid=='scope_docs_and_test_coverage':evs.extend([ce('verification-logs/go-unit-coverage.stdout','final coverage line','整体 JP 包语句覆盖率 88.4%'),ce('verification-logs/make-build.stdout','whole file','make build 通过'),ev('evidences/delivery-snapshots/jp-jsonl/README.md','JSON Lines (Streaming) Mode section','文档解释新行为、长度、错误策略和退出码')])
 checks.append({'delivery_id':'jp-jsonl','source_snapshot':source,'requirement_id':rid,'status':'passed','method':'test','reason':reasons[rid],'evidence':evs})
# Platform elapsed union; only actual tasks with this run's original submission evidence count.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(run['ended_at'])) for a in stages if a['task_id'])
merged=[]
for a,b in intervals:
 if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
 else:merged.append((a,b))
summary={'wall_time_seconds':seconds(run['started_at'],run['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':'jp-jsonl','seconds':seconds(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in stages],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),9),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
limitations=[
 '运行身份和截止时间以 collection/collect-input.json 为准；result.json ended_at 多 1ms（12:12:13.478Z），不覆盖入口的 12:12:13.477Z。',
 'evidences/dev-flow/ci-tests/logs/compile_create.json 保存的是 compile_00305bf7e1b6c8de9742b2526ecb58d7、repo=mitchellh/mapstructure、request_id=candidate-compile-1 的 queued 响应，20:32:09.784767131Z 被 AB 会话 Read 读到；它与实际本轮编译创建调用不匹配。原 CI 会话 line 211/217 证明本轮真实任务是 compile_1ac134c808d1ca1945f77a4b55591696 / jmespath/jp；后续 get/logs 一致。无法确定异常文件的起源或其任务是否由本运行提交，因此不为它补造实际尝试、不累计平台等待；整个 activity_coverage 保守标 partial。',
 'CI meta.json 及 plan/implement/AB/CD 文档中的部分时间是 Agent 后写的时间，不能作为准确阶段起止。平台阶段采用会话中的创建和终态事实；需求分析/实现取已证实动作边界，范围并不涵盖未精确定位的全部思考时间。复合 shell/脚本中的单个测试起止不可分离则填 null。',
 'CI 20:29:29.991868656Z 的归档脚本调用 go test 时 capture_output=True/check=False，未保存该次退出码；单独记录为 unknown，不能由写出的汇总补判。其他真实单测输出和覆盖率已保留。',
 'AB/CD sleep 无单独精确起止，只能由命令与返回包络给出界限。CommandExecution duration 约略少于请求时长，与 dispatch 采样边界不同；不将命令 duration 作为精确 sleep 测量，完成的请求作为下界、完整工具调用范围作为上界。',
 '未归档可确认 Completion hook 启用状态和整场覆盖的专门门禁日志；无可证实的实际拦截事件，coverage=unknown。events=[] 不代表拦截次数为 0，也不据此声明该模式不适用。',
 '平台 regression 测试创建参数无 deployment_id；通过本轮唯一 ci 环境 jp-cli 部署、成功观测后的提交顺序和 meta depends_on 关联候选部署。未用期望值补填实际平台参数。',
 'requirement_checks 中的测试、构建、覆盖率和源码检查属于 collector 独立验收，只用于本轮需求验收，不倒填运行时 CI。原始快照和工作区未修改、未创建平台任务。'
]
obj={'schema_version':4,'run':run,'messages':messages,'deliveries':[delivery],'stage_attempts':sorted(stages,key=lambda a:a['submitted_at'] or '9999'),'ab_cd_wait_traces':waits,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'六个阶段执行日志可查，但没有能证明 Completion 拦截机制启用及完整覆盖的运行门禁日志。固定 result.json 调度检查与 turn.completed 不是实际结束拦截证据。','evidence':[ev('evidences/dev-flow/code-flow/run-_2avb_xe/turn-result.json','whole file','运行调度结束记录不含 Completion hook 覆盖或拦截事件'),ce('coverage-audit.json','$.nodes','已有六会话覆盖信息不能替代 Completion 日志覆盖')]},'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
pathlib.Path(inp['output_file']).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'stage_attempts':len(stages),'requirements':len(checks),'usage_records':len(usage),'wait_events':[(x['stage'],len(x['waits'])) for x in waits],'summary':summary},ensure_ascii=False,indent=2))
