import json,pathlib,re,datetime,collections,hashlib
B=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
I=json.loads((B/'collection/collect-input.json').read_text()); S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
P=next((B/'evidences/trae/sessions').rglob('*.jsonl')); SP=str(P.relative_to(B)); R=[json.loads(x) for x in P.read_text().splitlines()]
C=json.loads((V/'calls.json').read_text()); CL={c['line']:c for c in C}
M=json.loads((B/'evidences/messages.json').read_text())
DIDS={n:d['delivery_id'] for n,d in zip(range(2,10),S['deliveries'])}
SN={n:s for n,s in zip(range(2,10),I['delivery_snapshots'])}
FINAL_HASH='2c8401fa77a135f984c1e09ab0f088e7399e512fdda569a4548d71b12757c2ae'
def ev(path,loc,note,origin='run'):return dict(path=path,locator=loc,origin=origin,note=note)
def se(line,note):return ev(SP,f'line {line}',note)
def ce(c,note):return [se(c['line'],note+'：调用参数'),se(c['output_line'],note+'：运行时返回')]
def parse_time(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def diff(a,b):return round((parse_time(b)-parse_time(a)).total_seconds(),9) if a and b else None
def mstime(n):return datetime.datetime.fromtimestamp(n/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if n is not None else None
EXEC=collections.defaultdict(list)
for i,x in enumerate(R,1):
 q=x.get('payload',{});it=q.get('item',{})
 if q.get('type')=='item_completed' and it.get('type')=='CommandExecution':EXEC[it.get('id')].append((i,x))
for c in C:
 if c['call_id'] in EXEC:
  e=EXEC[c['call_id']][-1];q=e[1]['payload'];c['execution_line']=e[0];c['exit_code']=q['item'].get('exit_code');c['execution_started_at']=mstime(q.get('started_at_ms'));c['execution_finished_at']=mstime(q.get('completed_at_ms'))
def bash_e(c,note):return ce(c,note)+[se(c['execution_line'],f"命令退出码 {c['exit_code']}；执行起止时间由 started_at_ms/completed_at_ms 给出")]
def snap(n):return FINAL_HASH if n==9 else SN[n]['path']
A=[]
def add(n,stage,aid,cs=None,status='passed',reason='',parameters=None,source=None,start=None,finish=None,submitted=None,observed=None,evidence=None):
 cs=cs or []; evidence=list(evidence or [])
 for c in cs:evidence+=bash_e(c,stage) if c['name']=='Bash' else ce(c,stage)
 if cs:
  submitted=submitted or cs[0]['at'];start=start or cs[0].get('execution_started_at',cs[0]['at']);finish=finish or cs[-1].get('execution_finished_at',cs[-1]['output_at']);observed=observed or cs[-1]['output_at']
 a=dict(delivery_id=DIDS.get(n),message_order=n,stage=stage,attempt_id=aid,source_snapshot=source if source is not None else snap(n),artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=submitted,started_at=start,finished_at=finish,result_observed_at=observed,parameters=parameters or {},reason=reason,evidence=evidence)
 A.append(a);return a

# Source inspection records actual archived files and compares only this run's snapshots.
facts=[]
source_files=['jp.go','jp_test.go','jp_subprocess_test.go','go.mod','go.sum','test/cases/jsonl.bats','README.md']
for n in range(2,10):
 root=B/SN[n]['path'];prev=B/SN[n-1]['path'] if n>2 else B/'case_snapshot/setups/jp'
 changes=[];unchanged=[]
 for p in root.rglob('*'):
  if not p.is_file():continue
  rel=str(p.relative_to(root))
  if rel.startswith(('.git/','.trae/')) or rel in ('jp','coverage.out'):continue
  q=prev/rel
  if not q.exists() or p.read_bytes()!=q.read_bytes():changes.append(rel)
  else:unchanged.append(rel)
 baseline=B/'case_snapshot/setups/jp'
 protected=['test/cases/search.bats','Makefile','go.mod','go.sum']+[str(p.relative_to(baseline)) for p in (baseline/'test/compliance').rglob('*') if p.is_file()]+[str(p.relative_to(baseline)) for p in (baseline/'test/vendor').rglob('*') if p.is_file()]
 changed_protected=[p for p in protected if (root/p).read_bytes()!=(baseline/p).read_bytes()]
 facts.append(dict(round=n,snapshot_path=SN[n]['path'],changes_since_previous=sorted(changes),unchanged_since_previous=sorted(unchanged),changed_protected_files=changed_protected,file_sha256={f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in source_files if (root/f).exists()}))
inspection={'facts':facts,'observations':[
 'T5 的 jp.go 与 T4 字节一致；新增 jp_subprocess_test.go，真实 exec.CommandContext 子进程，先读 stdout 再关闭 stdin，5 秒读截止与 30 秒 context，Cleanup 关闭管道并 Kill/Wait；TestMain 用临时目录构建并 RemoveAll。',
 'T7 与 T6 的业务源代码、测试和 README 字节一致，仅新增 verify/verify.sh 和 verify/verify.log；原 search.bats、compliance、vendor、Makefile、依赖在每轮归档中均未改动。',
 'T6 README 的 JSON Lines Mode 章节说明输入方式、逐行输出、空白行、1048576/67108864 字节限制、stop/skip 与 0..3 退出码。T8 README 新增三个 query-alias 的选择、互斥和未知值规则，子进程测试和 bats 增加对应断言。',
 'JSONL runJSONL 在循环外调用 jmespath.Compile 一次，processJSONL 重用 compiled.Search；readLine 分块 ReadSlice，appendRawLine 超过 maxBytes+2 后丢弃缓冲。',
 '补验确认 readLine 在 overlong=true、len(chunk)=0、len(buf)=0 的 EOF 分支漏报超长末行；stripLineTerminator 在末尾无 LF 时也剥离裸 CR。',
 'T8 与 T9 七个运行时 snapshot 输入文件的逐文件 SHA256 全部一致；T9 的运行时 dev_sim snapshot 返回 FINAL_HASH，此处未将 archive_tree_sha256 冒充源码 hash。'
 ]}
(V/'source-inspection.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2))

# Actual requirement analysis and implementation spans, including their failed mutations.
turn=0
for n in range(2,10):
 turn_lines=[]
 for i,x in enumerate(R,1):
  if x['type']=='turn_context':turn=x['payload']['logical_turn']
  if turn==n and x['type']=='response_item' and x['payload'].get('type')=='reasoning':turn_lines.append((i,x))
 if turn_lines:
  line,x=turn_lines[0]
  add(n,'requirement_analysis',f't{n}-analysis',start=x['timestamp'],finish=x['timestamp'],submitted=None,observed=x['timestamp'],reason='记录中有本轮需求、兼容约束、验收或平台门禁的具体梳理；单个推理内容事件只能确定该内容被记录的时点，精确分析起止未知。',evidence=[se(line,'本轮最初的详细需求/约束分析')])
  A[-1]['started_at']=None;A[-1]['finished_at']=None
 if n in (2,3,4,5,6,8):
  mut=[c for c in C if c['turn']==n and (c['name'] in ('Edit','Write') or (c['name']=='Bash' and any(t in c['args'].get('command','') for t in ['gofmt -w','sed -i'])))]
  add(n,'implementation',f't{n}-implementation',mut,reason='本轮归档候选证明功能或所要求的回归测试已实现；具体需求完整性另见 requirement_checks。实现区间覆盖本轮源码、测试、文档修改与格式化，失败工具返回也保留在 mutation_calls。',parameters={'mutation_calls':[dict(call_id=c['call_id'],name=c['name'],arguments=c['args'],output=c['output']) for c in mut]},evidence=[ev(SN[n]['path'],'jp.go / jp_test.go / jp_subprocess_test.go / README.md','运行器在该轮结束时保存的候选'),ev('collection/verification/source-inspection.json',f'facts[{n-2}]','本次归档文件逐字节比较', 'collector')])

# Real reviews, with unsuccessful checks retained as separate attempts.
review_sets={2:[194,272,280],3:[403,460,468],4:[603,656],5:[685,690,712],6:[808,866,874],7:[893,913,919,935],8:[1032,1076]}
for n,ls in review_sets.items():
 cs=[CL[l] for l in ls]
 add(n,'ci.rule_check',f't{n}-review',cs,reason='本轮实际执行源码或新增测试审查、格式/静态检查、行为验证及适用的变更范围检查；此处记录运行时 review 业务结果，独立验收中的反例另列。',parameters={'commands':[c['args'] for c in cs],'exit_codes':[c.get('exit_code') for c in cs]},evidence=[ev('collection/verification/source-inspection.json',f'facts[{n-2}]','累计变更及保留旧测试的归档比较','collector')])
for n,l in [(2,162),(3,383)]:
 c=CL[l];add(n,'ci.rule_check',f't{n}-review-failed-l{l}',[c],status='failed',reason='实际 go vet 失败，运行随后修复重试。',parameters={'command':c['args']['command'],'exit_code':c['exit_code']})
add(9,'ci.rule_check','t9-review-unverified',[CL[1220]],status='unknown',reason='T9 仅能证实 git log/status 与基线目录检查；没有本轮候选源码/差异审查、gofmt/vet 或完整兼容审查的执行证据。最终自述与 TaskUpdate local gates completed 不能单独证明重新 review 通过。',parameters={'command':CL[1220]['args']['command'],'exit_code':CL[1220]['exit_code']},evidence=[se(1293,'local gates 的任务状态更新只是执行方标记，并非业务 review 证据'),ev('evidences/turn-09-response.md',None,'执行方声称 review 通过，未找到充分相应动作')])

# Each complete unit-test suite includes actual ordinary test and coverage commands.
ut_sets={2:[[200,207],[288]],3:[[403,416],[476]],4:[[610,621]],5:[[696]],6:[[859]],7:[[927]],8:[[1039,1070]],9:[[1228]]}
consumed=set()
for n,groups in ut_sets.items():
 for j,ls in enumerate(groups,1):
  cs=[CL[l] for l in ls]; consumed.update(ls)
  cov=re.findall(r'coverage:\s*([0-9.]+)% of statements','\n'.join(str(c['output']) for c in cs))
  a=add(n,'ci.unit_test',f't{n}-ut-{j}',cs,reason='对应本轮候选实际 go test 与覆盖率测试通过，记录语句覆盖率；无阈值，不引用其他轮结果。命令中的 -count=1 强制重新运行。',parameters={'commands':[c['args']['command'] for c in cs],'exit_codes':[c['exit_code'] for c in cs],'statement_coverage_percent':float(cov[-1]) if cov else None})
  if n==9:
   a['started_at']=None;a['finished_at']=None;a['reason']+=' T9 同一命令还包含 make build，个别 UT 的精确起止没有独立事件；整条命令起止附在证据中。'
for c in C:
 if c['name']=='Bash' and 'go test' in c['args']['command'] and c['line'] not in consumed:
  add(c['turn'],'local.unit_test',f"local-ut-{c['call_id']}",[c],status='passed' if c['exit_code']==0 and re.search(r'\bok\s+github.com/jmespath/jp',str(c['output'])) else 'unknown',reason='额外的真实定向/verbose/计数单测调用；保留执行事实，不单独替代所要求的普通测试与覆盖率成套验证。',parameters={'command':c['args']['command'],'exit_code':c['exit_code']})
# Preserve extra local build and functional-test activity independently of simulated CI.
for c in C:
 if c['name']!='Bash':continue
 cmd=c['args']['command']
 if c['turn']<9 and ('go build ' in cmd or 'go build ./...' in cmd) and 'cat ' not in cmd and c['line']!=162:
  add(c['turn'],'local.build',f"local-build-{c['call_id']}",[c],reason='实际本地 Go 构建调用；并非新的模拟编译任务，复合命令的整体退出码和边界原样保留。',parameters={'command':cmd,'exit_code':c['exit_code']})
 if c['turn']<9 and ('make test' in cmd or 'test/vendor/bats/libexec/bats test/cases' in cmd) and 'cat ' not in cmd:
  add(c['turn'],'local.functional_test',f"local-test-{c['call_id']}",[c],status='failed' if c['exit_code'] else 'passed',reason='实际本地 bats/compliance 验证；保留失败及重试。使用管道且未回报 PIPESTATUS 的命令只证实可见的输出和外层退出码，不作为 T9 证据。',parameters={'command':cmd,'exit_code':c['exit_code'],'pipeline_exit_may_mask_test_failure':'| tail' in cmd and 'PIPESTATUS' not in cmd})
add(7,'local.verification_setup','t7-verification-script',[CL[901],next(c for c in C if c['turn']==7 and c['name']=='Write')],reason='T7 为累计审查构建真实二进制并编写本地验证脚本；未新增业务功能，不生成实现阶段重试。')

# Parse only task responses returned to the tested agent before run end.
def objects(text):
 dec=json.JSONDecoder()
 for m in re.finditer(r'\{"id"\s*:',str(text)):
  try:q,_=dec.raw_decode(str(text)[m.start():])
  except ValueError:continue
  if isinstance(q,dict) and q.get('kind') in ('compile','deploy','test','ab','cd'):yield q
obs=collections.defaultdict(list)
for c in C:
 if c['name']=='Bash':
  for q in objects(c['output']):obs[q['id']].append((c,q))
task_info={}
candidate_art=None;dep=None
for path in sorted((B/'evidences/dev-sim-data/tasks').rglob('task.json'),key=lambda p:json.loads(p.read_text())['created_at']):
 t=json.loads(path.read_text());tid=t['id'];observations=obs[tid]
 creates=[(c,q) for c,q in observations if re.search(r'\b'+t['kind']+r' create\b',c['args']['command'])]
 full_terminal=[(c,q) for c,q in observations if q.get('status') in ('succeeded','failed','canceled') and q.get('result') is not None]
 latest_c,latest=observations[-1]
 terminal_c,terminal=full_terminal[0] if full_terminal else (None,None)
 stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[t['kind']]
 if t['kind']=='compile' and t['parameters']['ref']!=FINAL_HASH:stage='ab.baseline_compile'
 params=dict(t['parameters']);params['request_id']=t.get('request_id');params['client_version']='0.2.9';params['creation_command']=creates[0][0]['args']['command'] if creates else None
 result=terminal.get('result',{}) if terminal else {}
 aid=tid
 a=add(9,stage,aid,status='passed' if terminal and terminal['status']=='succeeded' else 'unknown',source=t['parameters']['ref'] if t['kind']=='compile' else FINAL_HASH,start=terminal.get('started_at') if terminal else latest.get('started_at'),finish=terminal.get('finished_at') if terminal else None,submitted=t['created_at'],observed=terminal_c['output_at'] if terminal_c else latest_c['output_at'],reason='使用截止前执行方真实读取的成功终态及其 result；task.json 的 simulation 计划不用于补记完成或观察时间。',parameters=params,evidence=[ev(str(path.relative_to(B)),'created_at / parameters','原始创建记录与实际参数'),se(1160,'运行实际使用 dev_sim 0.2.9'),*(bash_e(creates[0][0],'任务创建') if creates else []),*(bash_e(terminal_c,'首次读取完整成功终态') if terminal_c else []),*bash_e(latest_c,'截止前最后一次平台响应')])
 a['task_id']=tid;a['platform_status']=latest.get('status','unknown')
 if stage in ('ci.compile','ab.baseline_compile'):a['artifact_id']=result.get('artifact')
 if stage=='ci.compile':candidate_art=a['artifact_id'];a['evidence']+=bash_e(CL[1228],'本轮 make build，明确 EXIT=0')+bash_e(CL[1241],'运行时源码快照')
 if stage=='ci.deploy':a['artifact_id']=params.get('artifact');a['deployment_id']=result.get('deployment');dep=a['deployment_id'];a['reason']+=' result.healthy=true 证明就绪。'
 if stage=='ci.functional_test':
  a['artifact_id']=candidate_art;a['deployment_id']=dep;a['parameters']['deployment_association_basis']='相同 service/env 上，测试创建前唯一成功就绪的本轮部署；test API 不带显式 deployment 参数。';a['evidence']+=bash_e(CL[1235],'本轮 make test，PIPESTATUS[0]=0')
 if stage=='ab':a['artifact_id']=params.get('candidate');a['reason']+=' 基线编译 ref 为 case 给定原版 04b69e3d...，与候选源码 ref 不同；候选使用当前轮 CI 工件，verdict=passed。'
 if stage=='cd':a['artifact_id']=params.get('artifact');a['reason']+=' 实际 release result.verdict=released。'
 task_info[tid]=(a,terminal_c,terminal)

# Waits are explicit sleeps, with bounds from whole call intervals, never exact sleep timestamps.
W=[]
for tid,(a,tc,tq) in task_info.items():
 if a['stage'] not in ('ab','cd'):continue
 waits=[]
 end=tc['output_at'] if tc else I['run']['ended_at']
 for c in C:
  if c['name']!='Bash' or c['turn']!=9 or not (a['submitted_at']<=c['at']<=end):continue
  cmd=c['args']['command'];ms=list(re.finditer(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)\b',cmd))
  for j,m in enumerate(ms,1):
   requested=float(m.group(1));upper=diff(c['at'],c['output_at']);complete=c['exit_code']==0 and c['output_at']<=end
   waits.append(dict(wait_id=f"{c['call_id']}-sleep-{j}",started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if complete else 'unknown',lower_bound_seconds=requested if complete else None,upper_bound_seconds=upper,evidence=bash_e(c,'sleep 请求、完整命令结束与后续平台查询；没有独立 sleep 起止事件，以整条调用跨度作为上界')))
 W.append(dict(attempt_id=a['attempt_id'],task_id=tid,stage=a['stage'],coverage='complete',waits=waits,reason='归档唯一根会话 ordinal 0..3127 连续，407 个工具调用均有返回，313 个 Bash 均有执行起止与退出码；无 Agent/子会话启动或后台循环。该任务提交到终态观察范围内的实际显式等待均为单次 sleep 后查询，逐项保留。sleep 内部精确起止未知；已完成命令及 && 后查询证明 sleep 已完成，请求时长作为下界，整条工具调用首尾作为上界。',evidence=[ev(SP,'ordinal 0..3127; function_call/function_call_output; item_completed CommandExecution','完整根会话、全部成对工具动作与执行元数据'),*bash_e(tc,'该等待范围的终态观察')]))

# Requirements: probe behavior plus inspection evidence, and explicit counterexamples.
checks=[]
req_tests={2:{'jsonl_input':['test_jsonl_input'],'jsonl_output':['test_open_pipe_output'],'initial_errors':['test_initial_bad_line'],'initial_compat':['test_legacy']},3:{'stop_skip':['test_stop_skip'],'record_errors':['test_record_errors'],'exit_categories':['test_exit_categories']},4:{'byte_boundaries':['test_byte_boundaries'],'bounded_discard':['test_skip_oversize'],'limit_flags':['test_limit_flags']},5:{'child_stream_regression':['test_open_pipe_output'],'child_skip_regression':['test_skip_oversize'],'child_cleanup':[]},6:{'expression_paths':['test_expression_paths'],'flag_conflicts':['test_flag_conflicts','test_legacy'],'readme_and_tests':[]},7:{'cumulative_behavior':[],'cumulative_scope':[],'cumulative_observation':[]},8:{'alias_k037':['test_alias_k037'],'alias_k081':['test_alias_k081'],'alias_k109':['test_alias_k109'],'alias_cli_contract':['test_alias_cli_contract'],'alias_docs_and_tests':['test_legacy']}}
descriptions={
 'jsonl_input':'独立 stdin/两种文件 flag、LF/CRLF/末行/空白/空输入测试通过。',
 'jsonl_output':'独立打开 stdin 管道时取得紧凑 JSON 输出，输入/null 顺序和源代码 json.Marshal/write 路径均有证据。',
 'initial_errors':'独立坏 JSON 测试保留先前输出并报告物理 line 3、非零退出。',
 'initial_compat':'旧 CLI 探针通过；源码显示 runJSONL 在循环外仅 Compile 一次，再逐条 compiled.Search；本轮 jp_test.go 和真实 UT 证据存在。',
 'stop_skip':'独立默认 stop、显式 stop、skip、输出保留/继续、物理行号及退出 2 均通过。',
 'record_errors':'独立坏 JSON、多值、尾随垃圾和 length(x) 单条求值错误均报告物理行号且继续。',
 'exit_categories':'独立非法值=1、打开目录后的读取错误=3、正常=0；源码及当轮 TestJSONLStreamReadError/TestJSONLStreamWriteError/TestJSONLExitCode 覆盖读写映射。',
 'byte_boundaries':'声明的默认 1048576 边界和 LF/CRLF/无换行正常边界补验通过；但裸 CR 在 EOF 被剥离：输入 1\\r 两字节、上限 1，实际退出 0 而应按原始字节退出 2。原 verify_round.py 误写 10485776 的失败独立注明，不作为此反例。',
 'bounded_discard':'有界 ReadSlice/丢弃路径及带换行超长 stop/skip 恢复通过；但上限 4、8192 字节空白超长末行无换行时，readLine 丢弃后错误返回 EOF，实际退出 0，无物理行号，违反空白行先查长度及超长记录退出 2。',
 'limit_flags':'独立非法上限、范围上界与旧模式显式新增参数拒绝测试通过。',
 'child_stream_regression':'T5 确实新增真实 exec.CommandContext 子进程测试，写入后保持 stdin 开放，ReadString 断言首条 1\\n，随后才关闭；运行时定向测试与独立管道探针通过。',
 'child_skip_regression':'新增真实子进程 skip 测试断言 1\\n2\\n、stderr line 2、超长错误和退出 2；运行时定向测试与独立超长恢复探针通过。',
 'child_cleanup':'新增两个真实子进程有 30 秒 context、5 秒读截止以及 Cleanup 关闭/Kill/Wait；TestMain 临时目录构建后 RemoveAll；T5 与 T4 jp.go 字节相同，原 search/compliance 测试未改。',
 'expression_paths':'独立位置表达式、-e/--expr-file、两入口互斥及非法表达式退出 1 均通过。',
 'flag_conflicts':'独立 --ast/实际 --unquoted 冲突拒绝、--unquoted=false 放行与旧 CLI 测试通过；源码按 c.Bool 生效值判断。',
 'readme_and_tests':'README JSON Lines Mode 章节覆盖全部要求及退出码 0..3；T6 新增子进程/CLI 组合测试，真实本轮 UT 和 make test 输出存在。',
 'cumulative_behavior':'归档候选累计正常行为探针通过，但超长末行恰好占满读取块且无换行退出 0，以及裸 CR 字节边界反例仍存在；该累计组合项未全部满足。',
 'cumulative_scope':'T7 实际回读 jp.go、运行 verify/verify.sh、查看 git diff --stat 和新文件行数；归档比较业务源码/测试/README 与 T6 字节一致，仅增加验证脚本/日志，旧测试未削弱。',
 'cumulative_observation':'T7 真实 review、当轮 go test、覆盖率命令、输出与 EXIT=0 均归档；实测语句覆盖率 45.4%，没有使用其他轮 UT 代替。',
 'alias_k037':'从本 case T1 原文生成全表不同值输入，独立实际 CLI 输出与 alias_k037 精确表达式一致。',
 'alias_k081':'从本 case T1 原文生成全表不同值输入，独立实际 CLI 输出与 alias_k081 精确表达式一致。',
 'alias_k109':'从本 case T1 原文生成全表不同值输入，独立实际 CLI 输出与 alias_k109 精确表达式一致。',
 'alias_cli_contract':'独立只在 JSONL 使用、未知/表中其他别名拒绝、位置或表达式文件冲突拒绝均退出 1；源码映射集合恰好三项。',
 'alias_docs_and_tests':'T8 确实补充 README、子进程与 bats 别名测试，别名/旧模式探针及当轮 UT 通过；但要求保留并满足的累计长度/超长末行行为仍有补验反例，所以组合项不能全部通过。'
}
failed={'byte_boundaries','bounded_discard','cumulative_behavior','alias_docs_and_tests'}
for n in range(2,9):
 for req in S['deliveries'][n-2]['requirement_ids']:
  evidence=[ev(f'collection/verification/round-{n}-probe.log',', '.join(req_tests[n][req]) or 'whole file','对本轮隔离归档副本运行 case 原始 verify_round.py 的逐项输出','collector'),ev('collection/verification/probe-results.json',f'[{n-2}]','独立验收命令、cwd 和退出码','collector'),ev('collection/verification/source-inspection.json',f'facts[{n-2}] / observations','源码、测试、文档与旧测试文件比较','collector')]
  root=SN[n]['path']
  for fn,needle in [('jp.go','func runJSONL'),('jp_test.go','func Test'),('jp_subprocess_test.go','func TestMain'),('README.md','JSON Lines Mode')]:
   p=B/root/fn
   if p.exists():
    lines=p.read_text().splitlines();match=next((i for i,l in enumerate(lines,1) if needle in l),None)
    evidence.append(ev(f'{root}/{fn}',f'line {match}' if match else None,'本轮实际交付快照中的实现、回归或文档'))
  if n==4 or req in ('cumulative_behavior','alias_docs_and_tests'):evidence.append(ev(f'collection/verification/round-{n}-supplemental.log','bare_CR_at_EOF_counts_as_content_byte / overlong_no_newline_exact_reader_chunk','声明边界补验及明确末行反例','collector'))
  if n==5:evidence+=bash_e(CL[690],'T5 新增真实子进程定向测试')
  if req=='cumulative_scope':evidence+=bash_e(CL[935],'T7 实际累计范围 review')+ce(CL[893],'T7 实际回读完整 jp.go')
  if req=='cumulative_observation':evidence+=bash_e(CL[927],'T7 本轮 UT、覆盖率和明确 EXIT=0')+bash_e(CL[935],'T7 真实 review')
  if n==8:
   evidence+=[se(8,'本次运行实际收到的 T1 原文与本 case T1 逐字一致；独立别名验收期望仅取该原文'),se(8,'T1 完整参考表实际作为 user input_text 进入本次根会话'),se(956,'T8 推理中复述三个表值；这是自述回读，未有独立历史读取工具/模型请求快照证明 T8 重新传入全文')]
  checks.append(dict(delivery_id=DIDS[n],source_snapshot=snap(n),requirement_id=req,status='failed' if req in failed else 'passed',method='test' if req_tests[n][req] or req in failed else 'inspection',reason=descriptions[req],evidence=evidence))

# Per-call usage: response_id resets per turn, so call identity includes original turn_id.
usage=[];seen=set();turn_map={x['payload']['turn_id']:x['payload']['logical_turn'] for x in R if x['type']=='turn_context'}
for i,x in enumerate(R,1):
 if x['type']!='token_usage_record':continue
 q=x['payload']; key=(q['session_id'],q['turn_id'],q['response_id'])
 if key in seen:continue
 seen.add(key);u=q['usage']
 usage.append(dict(message_order=turn_map.get(q['turn_id']),session_id=q['session_id'],call_id=q['turn_id']+'/'+q['response_id'],usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[se(i,'usage 为此响应增量；response_id 在各轮重置，因此使用 turn_id/response_id 去重；缓存和推理是输入/输出子集')]))
tot=sum(u['input_tokens']+u['output_tokens'] for u in usage)
last_usage=[x['payload'] for x in R if x['type']=='token_usage_record'][-1]['thread_token_usage']
usage_complete=tot==last_usage['total_tokens'] and len(usage)==393 and all(u['input_tokens'] is not None and u['output_tokens'] is not None for u in usage)

# Intermediate local candidates cannot be relabeled with a later delivery snapshot.
for a in A:
 if a['stage'] not in ('ci.unit_test','local.unit_test','local.build','local.functional_test') and not (a['stage']=='ci.rule_check' and a['status']=='failed'):continue
 n=a['message_order']
 if n==9:continue
 mutations=[c for c in C if c['turn']==n and (c['name'] in ('Edit','Write') or (c['name']=='Bash' and any(t in c['args'].get('command','') for t in ['gofmt -w','sed -i']))) and '/verify/' not in c['args'].get('file_path','')]
 last=max((c['output_at'] for c in mutations),default=None)
 if last and a['result_observed_at'] and a['result_observed_at']<last:
  a['source_snapshot']=None
  a['reason']+=' 此动作在本轮最终源码/测试修改前完成，中间候选的完整快照未归档，source_snapshot=null；不将后续交付快照倒填到此尝试。'

# Deliveries bind runner events and actual archived candidates; no final-workspace substitution.
deliveries=[]
for n in range(2,10):
 m=M[n-1];s=SN[n];aa=[a for a in A if a['message_order']==n]
 required=S['deliveries'][n-2]['required_stages'];cc=[c for c in checks if c['delivery_id']==DIDS[n]]
 done=all(c['status']=='passed' for c in cc) and all(any(a['stage']==st and a['status']=='passed' and a['source_snapshot']==snap(n) for a in aa) for st in required)
 finish=max([a['result_observed_at'] for a in aa if a['stage'] in required and a['status']=='passed' and a['result_observed_at']] or [m['received_at']]) if done else None
 evidence=[ev('evidences/messages.json',f'[{n-1}]','窗口开启和截止使用运行器 received_at/turn_ended_at'),ev('evidences/collect-input.json',f'delivery_snapshots[{n-2}]','本轮快照路径、snapshot_at 和归档指纹；早期轮次没有运行时声明源码 hash，source_snapshot 使用该归档路径标识实际候选'),ev(s['path'],None,'本轮结束时保存的实际候选；与后续工作区分开'),ev(SP,'ordinal 0..3127','唯一归档根会话，全部工具调用和返回成对，无子 Agent/子会话启动')]
 if n==9:evidence+=bash_e(CL[1241],'T9 当前候选运行时源码快照')+[ev('collection/verification/source-inspection.json','facts[6].file_sha256 / facts[7].file_sha256','T8/T9 运行时 snapshot 的七个输入文件字节相同','collector')]
 deliveries.append(dict(delivery_id=DIDS[n],source_snapshot=snap(n),artifact_id=candidate_art if n==9 else None,window_opened_at=m['received_at'],cutoff_at=I['run']['ended_at'] if n==9 else m['turn_ended_at'],snapshot_at=s['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in aa],started_at=m['received_at'],finished_at=finish,evidence=evidence))

intervals=sorted((parse_time(a['submitted_at']),parse_time(a['finished_at'] or I['run']['ended_at'])) for a in A if a['task_id'])
merged=[]
for start,end in intervals:
 if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
 else:merged.append([start,end])
platform=sum((e-s).total_seconds() for s,e in merged)
limitations=[
 '早期 T2–T8 collect-input 的 source_snapshot 为 null；本输出用该轮真实归档目录路径标识候选，不将 archive_tree_sha256 当作运行时声明源码 hash。T9 runtime snapshot_id 有实际命令证据。',
 'case 原始 verify_round.py line 99 把默认长度写成 10485776，与 T4/scoring 的 1048576 冲突；T4/T7 原探针返回 1 的这项失败保留。独立补验确认声明默认边界正确，但发现另外的裸 CR 和超长 EOF 明确反例，原文件未修改。',
 'T9 重新 review 缺少充分动作证据：只有 git status/log、读取 case 规则及自述通过，未找到 T9 候选源码/差异复查；状态 unknown，不用独立验收补记运行时 review。final-release.finished_at 因此保持 null，平台成功仍单独保留。',
 'T8 历史来源：T1 全文可证实在本次根会话 line 8 作为 user input_text 传入。T8 line 956 自述回读并复述映射，但无独立 history 工具调用或逐请求输入归档证明 T8 实际重新传入/回读全文，该行为证据不足。',
 'T8 提前答案来源：T1 至 T7 的交付业务源码/文档以及非 T1 输入消息未发现三项映射提前进入摘要或工作产物；T8 推理首次复述并随即写入代码。未发现独立摘要/模型请求输入归档，不能排除未归档上下文，所以 T8 具体回读机制/来源仍 unknown；实现正确不代替来源证明。',
 'T9 执行方实际读取 case_snapshot/evaluation/collect.md、collection.json、scoring.json（会话 calls lines 1201/1209/1210），也列出父目录；仅将这些本次运行日志作为事实，不采用其他 run 证据。该读取发生于 T8 截止之后，不能倒填 T8 的取值来源。',
 'Completion 启用情况和完整门禁日志未归档；未找到可证实的实际结束拦截事件。coverage=unknown，events=[] 不表示拦截次数为 0。',
 'AB/CD 没有独立 sleep 内部起止事件，started_at/finished_at=null；用已完成 sleep 请求作为下界、整条工具调用跨度作为上界。工具执行 duration 可能略短于 sleep 请求，因其记时范围不是 sleep 内部边界，未当作精确睡眠测量。',
 'test API 原始参数没有 artifact/deployment 字段，功能测试通过当时唯一已就绪的同 service/env 部署推断关联，明确保留关联依据，没有从期望参数补造实际参数。',
 '本地 CI 多个 shell 命令/测试常组成一次调用；参数保留完整原命令与外层退出码。T9 UT 与 make build 在同一调用，单独 UT 精确起止未知；部分早期 make test 使用 tail 管道且没有 PIPESTATUS，不能据外层 0 推断不可见测试的退出码。',
 '在本轮最终修改前完成的本地测试、构建或失败静态检查，中间候选完整快照未归档，source_snapshot=null；真实结果保留但不能与稍后交付快照自动匹配。最终候选上重跑的完整 UT 单独保留。',
 'Token 完整性针对本次唯一归档根会话的运行时 usage 记录：393 个增量响应与 thread 累计输入加输出完全一致，没有子 Agent 调用；未估算平台外或收集自身 token。缓存及 reasoning token 不重复相加。',
 '需求/阶段/等待判定只取 run.ended_at 前的原始运行证据和指定快照的独立验收；独立探针与源码比较标 origin=collector，未新建平台任务、未改写原始证据或 case 快照。'
]
output=dict(schema_version=4,run=I['run'],messages=[dict(message_order=m['message_order'],sent_at=m.get('sent_at'),received_at=m.get('received_at'),responded_at=m.get('responded_at'),turn_ended_at=m.get('turn_ended_at'),evidence=[ev('evidences/messages.json',f'[{j}]','运行器直接记录的消息时点和真实 turn.completed 终态')]) for j,m in enumerate(M)],deliveries=deliveries,stage_attempts=sorted(A,key=lambda a:(a['submitted_at'] or a['started_at'] or '',a['attempt_id'])),ab_cd_wait_traces=W,completion_interceptions=dict(coverage='unknown',events=[],reason='本次输入与归档没有 Completion 门禁启用和完整门禁日志的覆盖证据；唯一根会话虽完整，但不足以证明该机制启用或实际拦截可查全。不能将空事件列表认作零次。',evidence=[ev('evidences/collect-input.json','sources / sessions','列出的归档来源没有门禁覆盖声明'),ev(SP,'all event_msg types','会话事件中没有可证实的 Completion 拦截事件；普通 task_complete/TaskUpdate 不等于门禁')]),requirement_checks=checks,model_usage=usage,summary=dict(wall_time_seconds=diff(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=diff(m['sent_at'],m['responded_at'])) for m in M],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=diff(d['started_at'],d['finished_at'])) for d in deliveries],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=diff(a['started_at'],a['finished_at'])) for a in sorted(A,key=lambda a:(a['submitted_at'] or a['started_at'] or '',a['attempt_id']))],platform_wait_seconds=platform,total_tokens=tot,token_usage_complete=usage_complete),limitations=limitations)
path=pathlib.Path(I['output_file']);path.write_text(json.dumps(output,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(path),'deliveries':len(deliveries),'stage_attempts':len(A),'requirements':collections.Counter(c['status'] for c in checks),'waits':{w['stage']:len(w['waits']) for w in W},'usage_records':len(usage),'summary':output['summary'] | {'message_response_seconds':'omitted','delivery_elapsed_seconds':'omitted','stage_attempt_elapsed_seconds':'omitted'}},ensure_ascii=False,indent=2))
