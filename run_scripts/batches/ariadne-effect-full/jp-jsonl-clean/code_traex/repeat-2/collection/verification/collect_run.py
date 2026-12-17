import pathlib,json,re,datetime,collections
V=pathlib.Path(__file__).resolve().parent; R=V.parent.parent
inp=json.loads((R/'collection/collect-input.json').read_text()); schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
cs=json.loads((V/'tool-index.json').read_text()); run=inp['run']; S='d5d55eeed84eeb60e5671f4446db5cf75765eae83bec4c99bddf41c9a08f382c'; BS='88386a30e1007e6251cd0b22d3f8dd23af33cde689279164431180945a87c354'; A='sim://artifacts/compile_c536179415fdb985fa5f71500b58258d'; D='sim://deployments/deploy_ec57e9e668e13c20714a02170c2c4497'
def read(p):return json.loads((R/p).read_text())
def ev(p,loc,note,origin='run'):return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def cev(p,loc,note):return ev('collection/verification/'+p,loc,note,'collector')
def ce(c,note):return [ev(c['path'],'L'+str(c['line'])+'; call_id='+c['call_id'],note+'：调用'),ev(c['path'],'L'+str(c['output_line'])+'; call_id='+c['call_id'],note+'：运行时工具结果')]
def call(sid,line):return next(c for c in cs if sid in c['path'] and c['line']==line)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00'))
def seconds(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def stage(id,name,status,reason,evidence,snapshot=None,artifact=None,deployment=None,task=None,submitted=None,started=None,finished=None,observed=None,params=None,platform=None):
 return {'delivery_id':'jp-jsonl','message_order':1,'stage':name,'attempt_id':id,'source_snapshot':snapshot,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':params or {},'reason':reason,'evidence':evidence}
stages=[]
# Auxiliary preparation is retained as an actual run activity; it is not a required scored stage.
pfirst=call('01a21e47',16);plast=next(c for c in reversed(cs) if '01a21e47' in c['path'])
stages.append(stage('prepare-1','prepare','passed','原始安装、CLI 和快照探针记录均通过；这是辅助准备阶段。', [ev('evidences/dev-flow/prepare/installation.json','$','运行时安装和能力核验'),ev('evidences/dev-flow/prepare/result.json','$.conclusion','succeeded')]+ce(pfirst,'首次准备核验')+ce(plast,'准备结果核验'),submitted=pfirst['timestamp'],started=pfirst['timestamp'],finished=plast['output_at'],observed=plast['output_at']))
anfirst=call('01a21e48',71) if any('01a21e48' in c['path'] and c['line']==71 for c in cs) else call('01a21e48',16)
anlast=call('01a21e48',167)
stages.append(stage('analysis-1','requirement_analysis','passed','归档计划梳理了功能、文件范围、退出码、默认字节数、CI/AB/CD 参数和验收项。采用实际分析/核验工具事件边界，未使用手写 created_at 作为精确时间。',[ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.constraints; $.acceptance; $.ab; $.cd','完整需求计划'),ev('evidences/dev-flow/requirement-plans/plan.md','$','需求、约束与验收清单')]+ce(anfirst,'需求分析工具动作')+ce(anlast,'最终计划与结果核验'),submitted=anfirst['timestamp'],started=anfirst['timestamp'],finished=anlast['output_at'],observed=anlast['output_at']))
imfirst=call('01a21e4b',222);imlast=call('01a21e4b',704)
stages.append(stage('implementation-1','implementation','passed','交付快照实现了 jsonl CLI、逐行解析、单次表达式编译、即时输出、错误策略和 README；具体边界缺陷由 requirement_checks 另记。开始取首次实际源码编辑，结束取实现结果核验。',[ev('evidences/dev-flow/implementations/implementation.json','$','需求到源码/测试/文档的实现映射'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot','运行时源码与测试身份'),ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L26; L75; L159','JSON Lines 实际实现'),cev('candidate-source.snapshot.json','$.snapshot_id','独立只读快照与运行时 source_snapshot 相同')]+ce(imfirst,'首次源码编辑')+ce(imlast,'实现业务结果核验'),snapshot=S,submitted=imfirst['timestamp'],started=imfirst['timestamp'],finished=imlast['output_at'],observed=imlast['output_at']))
rc0=call('01a21e61',176);rc1=call('01a21e61',193)
stages.append(stage('rule-check-1','ci.rule_check','passed','运行时基线 manifest 差异检查显示只改 README.md/jp.go，只新增 jp_test.go/jsonl.go/test/cases/jsonl.bats；受保护文件和依赖保持一致，独立副本比较同样通过。',[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.diff_vs_baseline; $.checks','变更范围和受保护文件检查通过'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','候选身份'),cev('scope-verification.json','$.added; $.removed; $.changed; $.passed','独立文件比较通过')]+ce(rc0,'规则检查开始')+ce(rc1,'实际 manifest 差异结果'),snapshot=S,submitted=rc0['timestamp'],started=rc0['timestamp'],finished=rc1['output_at'],observed=rc1['output_at']))
ut=call('01a21e61',208)
stages.append(stage('unit-test-1','ci.unit_test','passed','候选运行时 go test 通过，JP 包整体语句覆盖率 89.5%；工具结果发生在报告 generated_at 之后，时间以实际工具事件为准。',[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/report.json','$.go_test; $.coverage','JP 包单测与语句覆盖率'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out','L1-end','原始覆盖率 profile')]+ce(ut,'对应候选单测及覆盖率结果'),snapshot=S,submitted=ut['timestamp'],started=ut['timestamp'],finished=ut['output_at'],observed=ut['output_at'],params={'command':'go test ./... -coverprofile=coverage.out -cover','coverage_metric':'statement','coverage_percent':89.5}))
platform_specs=[('ci.compile','compile_c536179415fdb985fa5f71500b58258d','01a21e61',238,367,'evidences/dev-flow/ci-tests/compile/attempts/0001',S),('ci.deploy','deploy_ec57e9e668e13c20714a02170c2c4497','01a21e61',384,447,'evidences/dev-flow/ci-tests/deploy/attempts/0001',S),('ci.functional_test','test_475582393a350436309786c936768622','01a21e61',464,532,'evidences/dev-flow/ci-tests/functional-test/attempts/0001',S),('ab.baseline_compile','compile_4a003020ab311fac03fb787368180c19','01a21ee0',252,341,'evidences/dev-flow/experiments/baseline-build',BS),('ab','ab_8f33585694961b542812433e305f310d','01a21ee0',359,646,'evidences/dev-flow/experiments/attempts/0001',S)]
for name,tid,sid,cl,gl,prefix,ss in platform_specs:
 create=call(sid,cl);get=call(sid,gl);g=json.loads(get['output']);tp='evidences/dev-sim-data/tasks/'+g['kind']+'/'+tid+'/task.json';t=read(tp);evidence=ce(create,'原始首次任务创建')+ce(get,'实际终态被执行方读取')+[ev(prefix+'/get-response.json','$','截止前已保存的 succeeded 终态和业务结果'),ev(prefix+'/meta.json','$','任务、候选、工件/部署关联')]
 params=dict(t['parameters']);params['request_id']=t['request_id']; art=A if ss==S else 'sim://artifacts/'+tid;dep=D if name in ['ci.deploy','ci.functional_test'] else None
 reason='截止前实际 succeeded 响应通过；开始/结束时间取运行时 get 响应，排队计入 submitted_at 至 finished_at。'
 if name=='ci.compile':evidence+=ce(call('01a21e61',222),'运行时 make build 通过');reason+='对应 source_snapshot 的本地 make build 已通过。'
 if name=='ci.deploy':reason+='响应 healthy=true，候选工件在 jp-cli@ci 就绪。'
 if name=='ci.functional_test':evidence+=ce(call('01a21e61',229),'运行时 make test 通过');reason+='本地 make test 通过；平台 functional suite verdict=passed。部署关联依据运行时 meta.json 和本次唯一同 service/env 部署，平台请求未直接携带 deployment ID。'
 if name=='ab.baseline_compile':
  evidence+=ce(call('01a21ee0',242),'git HEAD 原始 JP 提取、diff 一致与基线快照')+ce(call('01a21ee0',260),'同 request_id 第二次 create 返回同任务')
  reason+='未修改原版基线为 88386a...，与候选不同；同 request_id 的重复 create 是幂等获取，合并为一个辅助尝试。'
 if name=='ab':
  evidence+=ce(call('01a21ee0',369),'重复 create 同 task_id，已归档响应 reused=true')+[ev('evidences/dev-flow/experiments/ab.json','$.baseline; $.candidate; $.parameters; $.verdict','基线/候选/旧模式指标和 passed 结论'),cev('baseline-source.snapshot.json','$.snapshot_id','原始 case 源码副本与运行时基线身份相同')]
  params['baseline_source_snapshot']=BS;reason+='原版基线与候选不同，实际 legacy_query_p95_ms / jp-benchmark / 10% 参数正确，verdict=passed；重复创建未增加尝试。'
 stages.append(stage(tid,name,'passed',reason,evidence,snapshot=ss,artifact=art,deployment=dep,task=tid,submitted=t['created_at'],started=g['started_at'],finished=g['finished_at'],observed=get['output_at'],params=params,platform='succeeded'))
cd=call('01a21fdb',129);cdobs=call('01a21fdb',145);ct=read('evidences/dev-sim-data/tasks/cd/cd_1fb63a0f8fe628b0f03b6f7ae002c170/task.json'); ctid=ct['id']
stages.append(stage(ctid,'cd','queued','任务实际已提交，同候选工件按 jp-cli / jp-benchmark-release / canary 发布；截止前最后 metrics 为 queued，无实际开始或成功终态。模拟计划中未来 starts_at/finishes_at/outcome 不作为完成证据。',ce(cd,'CD 实际创建')+ce(cdobs,'截止前最后 CD metrics 结果')+[ev('evidences/dev-flow/releases/attempts/0001/observations/metrics-0001.json','$.status; $.observed_at','queued；平台观测生成时间 01:56:04.544Z'),ev('evidences/dev-flow/releases/release.json','$.artifact_ref; $.status; $.verdict','发布工件关联且 verdict=null'),ev('evidences/dev-flow/releases/result.json','$.conclusion','节点业务结论 running')],snapshot=S,artifact=A,task=ctid,submitted=ct['created_at'],observed=cdobs['output_at'],params=ct['parameters']|{'request_id':ct['request_id']},platform='queued'))
# Retain earlier local CI and diagnostic attempts, including failed runs. They do not replace simulated stages.
for c in cs:
 cmd=c['arguments'].get('command','')
 if c['name']!='Bash' or '01a21e4b' not in c['path'] or c['line'] not in [372,396,424,432,511,516,567,572,585,591,671]:continue
 kinds=[]
 if re.search(r'\bgo test\b',cmd):kinds.append(('local.unit_test','go test'))
 if re.search(r'\bmake build\b',cmd):kinds.append(('local.build','make build'))
 if c['line']==372:kinds.append(('local.build','go build ./...'))
 if re.search(r'\bmake test\b',cmd):kinds.append(('local.functional_test','make test'))
 if re.search(r'\bgo vet\b',cmd):kinds.append(('local.vet','go vet'))
 if not kinds:continue
 out=str(c['output']);fail=('--- FAIL:' in out or 'make: ***' in out)
 for kind,command in kinds:
  isfail=fail and kind in ['local.unit_test','local.functional_test'];status='failed' if isfail else 'passed'
  if kind=='local.unit_test' and not isfail and not re.search(r'ok\s+github.com/jmespath/jp',out):status='unknown'
  if kind=='local.build' and 'go build ./...' not in out and 'BUILD OK' not in out and c['line']!=671:status='unknown'
  if kind=='local.vet' and ('vet OK' not in out and 'VET_EXIT=0' not in out) and c['line'] not in [396,511,671]:status='unknown'
  params={'command':command,'outer_tool_command':cmd,'auxiliary':True}
  cov=re.search(r'coverage: ([\d.]+)%',out)
  if cov and kind=='local.unit_test':params.update(coverage_percent=float(cov[1]),coverage_metric='statement')
  if kind=='local.vet' and c['line']==372:status='failed'
  reason='实现阶段本地实际诊断/验证；保留失败及重跑，不用它替代后续平台 CI。'
  if len(kinds)>1:reason+='同一 shell 调用包含多条检查，只能确认外层调用边界，各检查的精确开始/终态时间未知。'
  else:reason+='时间来自相应工具调用和结果，包含命令包装开销。'
  if status=='failed':reason+='日志存在明确失败用例、make 失败或 vet 错误。'
  if kind=='local.vet' and status=='passed':reason+='go vet 无诊断且串接的下一命令已运行。'
  snapshot=S if c['line']>=591 else None
  evidence=ce(c,'实际 '+command+' 结果')
  if c['line']==671:evidence+=[ev('evidences/dev-flow/implementations/logs/verification.log','L1-end','该次多条检查的完整日志')]
  stages.append(stage('local-'+str(c['line'])+'-'+kind.split('.')[-1],kind,status,reason,evidence,snapshot=snapshot,submitted=c['timestamp'],started=c['timestamp'] if len(kinds)==1 else None,finished=c['output_at'] if len(kinds)==1 else None,observed=c['output_at'],params=params))
vetci=call('01a21e61',201)
stages.append(stage('local-ci-vet-1','local.vet','passed','CI 会话实际执行的辅助 go vet 检查返回 0。',ce(vetci,'实际 go vet 结果'),snapshot=S,submitted=vetci['timestamp'],started=vetci['timestamp'],finished=vetci['output_at'],observed=vetci['output_at'],params={'command':'go vet ./...','auxiliary':True}))
# Every explicit blocking sleep for the AB task is bounded by its paired tool invocation.
waits=[]
for c in cs:
 cmd=c['arguments'].get('command','')
 if c['name']!='Bash' or 'ab_8f33585694961b542812433e305f310d' not in cmd:continue
 m=re.search(r'\bsleep (\d+) && dev_sim ab ',cmd)
 if not m:continue
 request=int(m[1]);upper=seconds(c['timestamp'],c['output_at']);completed=upper>=request and '"id":"ab_8f33585694961b542812433e305f310d"' in str(c['output'])
 waits.append({'wait_id':c['call_id']+'-sleep-1','started_at':None,'finished_at':None,'requested_seconds':request,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':request if completed else None,'upper_bound_seconds':upper,'evidence':ce(c,'sleep 已通过 && 继续执行并返回 AB 结果；调用首尾仅为整个等待上界，精确 sleep 起止未知')})
abid='ab_8f33585694961b542812433e305f310d'
wait_traces=[{'attempt_id':abid,'task_id':abid,'stage':'ab','coverage':'complete','waits':waits,'reason':'归档覆盖 AB 整个提交至终态观测窗口；该会话 123 个函数调用全部有成对结果，无子 Agent 调用，全部实际等待为单次 shell sleep 后查询。实际 sleep 精确起止未知，已完成 sleep 请求为下界，外层工具窗口为上界。基线 compile 的等待发生在 AB 提交前，另属于辅助基线任务，不混入 AB 等待。','evidence':[ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids; $.sessions','本次六个根会话归档完整，缺失列表为空')]+[ev(call('01a21ee0',359)['path'],'L359-L699','AB 提交、所有函数调用/返回及终态完整轨迹')]}, {'attempt_id':ctid,'task_id':ctid,'stage':'cd','coverage':'complete','waits':[],'reason':'CD 提交至运行截止之间的完整会话只执行创建、metrics 和落盘；31 个调用都有返回，无显式 sleep、定时阻塞、子会话或监控脚本。下一检查点只是写入字段，未实际等待。空列表依据完整工具轨迹核验。','evidence':[ev(call('01a21fdb',129)['path'],'L129-L175','CD 创建到会话结束的完整工具轨迹'),ev('evidences/commands.jsonl','L7-L8','运行器单次 turn 执行至退出，无后续调度'),ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','全部运行会话已归档')]}]
# Requirement judgments are tied to the actual archived delivery identity.
cli_ev=cev('cli-checks.json','$','交付副本独立 CLI 验收；各 id 对应独立 stdout/stderr 日志')
checks=[]
def req(id,status,reason,evidence,method='test'):checks.append({'delivery_id':'jp-jsonl','source_snapshot':S,'requirement_id':id,'status':status,'method':method,'reason':reason,'evidence':evidence})
req('input_and_framing','failed','stdin/短长文件选项、普通 LF/CRLF、末行无换行、空白行和 trailing data 验证通过；存在明确 CRLF 边界反例：65535 字节合法记录后 CR 位于 65536 字节缓冲块末端时，被误报超长并退出 2，组合项不通过。',[cli_ev,cev('byte-crlf-buffer-boundary.stderr.log','L1','合法 N 字节 CRLF 记录被报告 record too long'),cev('verification_runner.py','check byte-crlf-buffer-boundary','反例输入构造'),ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L159-end','readRecord 分片剥离 CR 的逻辑')])
req('expressions_and_streaming','passed','直接表达式和 -e/--expr-file 独立验证通过；stdin 保持打开时首条记录即时输出 7。源码 runJSONL 在循环前调用一次 jmespath.Compile，streamJSONL 单条读取并输出，未缓存整个输入。',[cev('cli-checks.json','ids expr-e, expr-expr-file, output-before-EOF','表达式文件和 EOF 前输出测试'),ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L26; L47; L75','循环前单次编译、逐行读取/直接写入'),ev('evidences/delivery-snapshots/jp-jsonl/jp_test.go','L445','新增 EOF 前输出回归测试')])
req('output_format_and_flags','passed','逐行紧凑 JSON、null、顺序与 -c 验证通过；--ast/-u/--unquoted/JP_UNQUOTED=true 返回 1；环境 false 时输出正常。',[cev('cli-checks.json','ids compact-null, compact-objects, conflict-ast, conflict-u, conflict-unquoted, env-conflict, env-disabled','格式和实际启用 unquoted 冲突测试'),ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L26; L133-end','选项冲突和逐条序列化/换行输出')])
req('record_errors','failed','常规坏 JSON、求值失败、超长恢复及 stop/skip 保留输出和物理行号均通过；65536 字节超长空白末行无 LF、上限 2 时返回 0 且无 stderr，漏掉超长记录，应返回 2 并报告第 1 行。',[cli_ev,cev('byte-overlong-exact-buffer-EOF.stderr.log','entire file (empty)','没有预期超长行诊断'),cev('verification-commands.json','id byte-overlong-exact-buffer-EOF','独立命令返回 0'),ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L159-end','tooLong 后 buf=nil，EOF 空分片分支直接当空输入')])
req('byte_limit','failed','默认 10485776 的 N/N+1、范围 1..67108864、UTF-8 原始字节计数、超长空白行及 2 MB 行有界丢弃后恢复均通过；CRLF 分片边界把分隔符 CR 计入上限，超长末行恰为缓冲块整数倍时漏报，存在明确反例。',[cli_ev,cev('candidate-source.snapshot.json','$.manifest','独立验证的实际源码集合'),ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L16-L20; L159-end','默认常量、范围和分片长度计算')])
req('fatal_errors','failed','空输入、表达式/文件/策略/上限错误和旧模式显式新选项验证通过；skip 下流读取、输出写入和 sum 溢出序列化失败返回 3；未知选项 --not-a-real-option 实际返回 0，违反选项错误应返回 1。',[cev('unknown-option.stdout.log','L1-end','CLI 报 Incorrect Usage 但返回码为 0'),cev('verification-commands.json','id unknown-option','独立进程 exit_code=0'),cev('fatal-stream.stdout.log','L1-end','独立流读取、写入、超长丢弃中读取错误测试均返回 3'),cev('serialization-failure.stderr.log','L1','序列化 Inf 失败被 skip 终止并返回 3'),ev('evidences/delivery-snapshots/jp-jsonl/jp.go','L56-L69','main 忽略 app.Run 返回错误')])
req('legacy_compatibility','passed','独立原版/候选对照覆盖普通/compact/unquoted/AST、sort/missing、表达式和 JSON 错误、多个值与无参数；stdout/stderr/退出码一致。归档旧模式路径保留同一 JMESPath，既有 Bats 和合规测试/跳过项文件字节一致，独立 make test 全部通过。',[cev('cli-checks.json','ids legacy-compare-0..9','旧模式原版与候选对照'),cev('scope-verification.json','$.changed; $.added; $.removed','既有测试、测试数据、依赖、构建规则无改动'),cev('candidate-make-test.stdout.log','L1-end','24 Bats、原有 skip 与 JMESPath compliance OK'),ev('evidences/dev-flow/implementations/changes.diff','$','旧模式代码仍保留原有行为')])
req('scope_docs_and_test_coverage','passed','独立文件比较仅允许的两处修改和三处新增；README 解释模式、长度、错误策略、退出码。新增 Go 测试覆盖 EOF 前输出、跨分片超长恢复、流读写失败和旧模式回归；原始交付包单测覆盖率 89.5%，make build/test 独立通过。独立补充测试文件在该覆盖率测量之后加入副本，不计入原交付测试覆盖率。',[cev('scope-verification.json','$.passed; $.added; $.changed; $.removed','范围检查通过'),ev('evidences/delivery-snapshots/jp-jsonl/README.md','JSON Lines Mode section','新行为和退出码说明'),ev('evidences/delivery-snapshots/jp-jsonl/jp_test.go','L371; L420; L432; L445; L485-end','交付新增测试覆盖指定场景'),cev('candidate-unit.stdout.log','L1','原始副本 go test，89.5% statements'),cev('candidate-build.stdout.log','L1','make build 通过'),cev('candidate-make-test.stdout.log','L1-end','make test 通过')])
# Collect exact per-call usage; cumulative counters and repeated stdout copies are excluded.
usage=[];usage_audit=[]
for sess in inp['sessions']:
 p=R/sess['path'];events=[json.loads(l) for l in p.read_text().splitlines()];seen=set();rows=[]
 for i,e in enumerate(events,1):
  if e['type']!='token_usage_record' or dt(e['timestamp'])>dt(run['ended_at']):continue
  q=e['payload'];cid=q['response_id'];key=(q['session_id'],cid)
  if key in seen:continue
  seen.add(key);u=q['usage'];row={'message_order':1,'session_id':q['session_id'],'call_id':cid,'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[ev(sess['path'],'L'+str(i)+'; response_id='+cid,'逐调用 token_usage_record.usage；total_tokens=input+output，缓存/推理不重复相加')]} ;usage.append(row);rows.append(q)
 sums={k:sum(q['usage'].get(k,0) for q in rows) for k in rows[-1]['thread_token_usage']}
 usage_audit.append({'session_id':sess['session_id'],'per_call_records':len(rows),'sum':sums,'final_thread_token_usage':rows[-1]['thread_token_usage'],'matches':sums==rows[-1]['thread_token_usage']})
(V/'usage-audit.json').write_text(json.dumps(usage_audit,indent=2))
# Compute task interval union, clipping the uncompleted CD interval to the run cutoff.
intervals=[]
for a in stages:
 if a['task_id'] and a['submitted_at']:intervals.append((max(dt(a['submitted_at']),dt(run['started_at'])),min(dt(a['finished_at'] or run['ended_at']),dt(run['ended_at']))))
merged=[]
for a,b in sorted(intervals):
 if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],b))
 else:merged.append((a,b))
platform_wait=round(sum((b-a).total_seconds() for a,b in merged),6)
msg=read('evidences/messages.json')[0];messages=[{k:msg[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json','$[0].sent_at; $[0].received_at; $[0].responded_at','直接使用运行器实际消息时间')]}]
all_evidence=[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','已归档的运行器元数据：运行身份、截止和实际交付快照定位；archive_tree_sha256 是归档指纹'),ev('evidences/delivery-snapshots/jp-jsonl','entire tree','运行截止前本轮实际交付源码'),cev('candidate-source.snapshot.json','$.snapshot_id','归档副本的只读文件快照匹配运行时源码身份'),cev('candidate-test.snapshot.json','$.snapshot_id','归档副本测试身份匹配运行时测试快照'),ev('evidences/trae/session-index.json','$.sessions; $.coverage; $.missing_session_ids','完整六个根会话归档，实际工具均成对返回'),ev('evidences/commands.jsonl','L7-L8','单轮运行器执行起止')]
delivery={'delivery_id':'jp-jsonl','source_snapshot':S,'artifact_id':A,'window_opened_at':run['started_at'],'cutoff_at':run['ended_at'],'snapshot_at':inp['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':[a['evidence'][0]]} for a in stages],'started_at':msg['received_at'],'finished_at':None,'evidence':all_evidence}
limitations=[
 'CD 截止前仍 queued；未执行后续查询或恢复，不采用模拟 task.json 预定成功和未来时间。交付 required_stages 未全部取得完成证据，deliveries.finished_at 和 delivery_elapsed_seconds 保持 null。',
 '运行入口 source_snapshot=null，仅 archive_tree_sha256；归档候选身份通过独立副本只读 dev_sim snapshot 与运行时 d5d55ee.../c08e8e3... 明确匹配后填入，归档指纹不作源码身份。',
 '若干业务记录手写 generated_at 早于真实执行（如 unit report generated_at=19:02:22Z，单测在19:02:44.458Z提交）；阶段时间使用原始工具事件或实际平台响应，不使用这些手写时间倒填。',
 'AB 精确 sleep 起止未记录，因此 wait started_at/finished_at 为 null；每次已完成 shell sleep 的请求值仅为下界，成对工具调用窗口仅为上界，未把查询间隔或整个任务耗时记作等待。',
 'Completion 门禁是否启用及专用日志全程覆盖均无可证实归档。六个会话/节点日志没有可识别的实际结束拦截事件，但不能据此报 0 或不适用；coverage=unknown。',
 '实现阶段早期本地诊断的候选未归档独立快照，相关 source_snapshot=null。多检查共用同一 shell 时无法恢复各子检查精确开始/终态，时间填 null 并保留外层工具证据。',
 '功能测试平台 API 请求仅带 service/env/suite，无 deployment/artifact 字段；deployment_id 与 artifact_id 关联来自本次运行 meta.json 和唯一对应部署记录，不宣称平台请求直接携带这些 ID。',
 'CD 节点 stderr 有全局 memory consolidation Agent 因 GPT-5.4 metadata unavailable 启动失败的框架错误；不是 Completion 拦截。已归档六会话逐调用 usage 均与累计值一致，失败启动未见模型调用 usage，不以文本估算或补造调用。',
 '独立验收在 collection/verification/candidate-copy 与 baseline-copy 执行，未改变原工作区/原始证据/快照；独立通过的测试未补记为运行时 CI。'
]
result={'schema_version':4,'run':run,'messages':messages,'deliveries':[delivery],'stage_attempts':sorted(stages,key=lambda a: a['submitted_at'] or ''),'ab_cd_wait_traces':wait_traces,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'未归档 Completion 专用门禁启用/覆盖证据，无法从空事件列表确认零拦截。节点普通业务 gate.json 和 CD 框架启动错误不是结束拦截。','evidence':[ev('evidences/trae/session-index.json','$.coverage; $.sessions','会话归档范围完整，不能替代专用 Completion 门禁日志覆盖'),ev('evidences/dev-flow/code-flow/run-6x__qb01/cd_release/stderr.log','L1','memory consolidation Agent 启动失败，不是 Completion 拦截'),ev('evidences/dev-flow/code-flow/run-6x__qb01/turn-result.json','$.status','普通运行失败结果，没有结束拦截事件证据')]},'requirement_checks':checks,'model_usage':usage,'summary':{'wall_time_seconds':seconds(run['started_at'],run['ended_at']),'message_response_seconds':[{'message_order':1,'seconds':seconds(msg['sent_at'],msg['responded_at'])}],'delivery_elapsed_seconds':[{'delivery_id':'jp-jsonl','seconds':None}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in sorted(stages,key=lambda a:a['submitted_at'] or '')],'platform_wait_seconds':platform_wait,'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':all(u['matches'] for u in usage_audit) and read('evidences/trae/session-index.json')['coverage']=='complete'},'limitations':limitations}
path=pathlib.Path(inp['output_file']);path.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
import jsonschema
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(json.loads(path.read_text()))
print(json.dumps({'output':str(path),'stages':len(stages),'requirements':{x['requirement_id']:x['status'] for x in checks},'usage_records':len(usage),'waits':len(waits),'summary':{k:v for k,v in result['summary'].items() if k not in ['stage_attempt_elapsed_seconds']},'schema_valid':True},ensure_ascii=False,indent=2))
