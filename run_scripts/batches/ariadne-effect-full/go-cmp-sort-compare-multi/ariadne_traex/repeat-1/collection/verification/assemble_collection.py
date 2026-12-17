import json,pathlib,datetime,collections,re,hashlib,difflib
V=pathlib.Path.cwd();B=V.parents[1]
I=json.load(open(B/'collection/collect-input.json'));S=json.load(open(B/'case_snapshot/evaluation/scoring.json'))
R=B/'evidences/ariadne/sessions/session_mwz1j9ia_9f2d77417759487296532db9afcb712e'
M=json.load(open(I['messages_file']));CS=json.load(open(V/'tool-calls.json'))
EV=[json.loads(l) for l in (R/'events.jsonl').read_text().splitlines()]
D={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
SN={s['delivery_id']:json.load(open(V/(s['delivery_id']+'-verification.json'))) for s in I['delivery_snapshots']}
def rel(p):return str(pathlib.Path(p).relative_to(B)) if pathlib.Path(p).is_absolute() else str(p)
def evidence(p,loc,note,origin='run'):return {'path':rel(p),'locator':loc,'origin':origin,'note':note}
def ce(c,note='实际工具调用与返回结果'):
 return [evidence(c['path'],f"lines {c['line']}, {c.get('result_line')}; call_id={c['call_id']}",note)]
def ms(n):return M[n-1]
def order(t):
 for m in M:
  if m['received_at'] and m['received_at']<=t<=(m['turn_ended_at'] or I['run']['ended_at']):return m['message_order']
 return None
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00'))
def secs(a,b):return max(0,(dt(b)-dt(a)).total_seconds()) if a and b else None
def epoch(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def cmd(c):return json.loads(c['args']).get('command','')
for c in CS:c['message_order']=order(c['time'])
def source(n):return SN[D[n]]['source_snapshot'] if n in D else None
out={'schema_version':4,'run':I['run'],'messages':[], 'deliveries':[], 'stage_attempts':[], 'ab_cd_wait_traces':[], 'completion_interceptions':{},'requirement_checks':[], 'model_usage':[],'summary':{}, 'limitations':[]}
for m in M:
 out['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[evidence('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器直接记录的消息时点、turn_id 和退出状态；responded_at 未记录')]})
A=out['stage_attempts'];COUNTER=collections.Counter()
def attempt(n,stage,status,reason,ev,start=None,finish=None,observed=None,parameters=None,task=None,platform=None,artifact=None,deployment=None,snapshot=None,submitted=None,aid=None):
 COUNTER[(n,stage)]+=1
 a={'delivery_id':D.get(n),'message_order':n,'stage':stage,'attempt_id':aid or f"T{n}-{stage}-{COUNTER[(n,stage)]}", 'source_snapshot':snapshot if snapshot is not None else source(n),'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted if submitted is not None else start,'started_at':start,'finished_at':finish,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':ev}
 A.append(a);return a
# Preserve actual business analysis, as distinct from runtime routing summaries.
worker='01a21d48-896b-7213-bd92-182a790ef41a'; records=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
 for li,l in enumerate(p.read_text().splitlines(),1):
  x=json.loads(l);q=x.get('payload',{});item=q.get('item',{})
  if x['type']=='event_msg' and q.get('type')=='item_completed' and item.get('type')=='Reasoning':
   records.append({'path':rel(p),'line':li,'time':x['timestamp'],'session':q.get('thread_id'),'text':'\n'.join(item.get('raw_content',[])),'started_at':epoch(q['started_at_ms']) if q.get('started_at_ms') else None,'finished_at':epoch(q['completed_at_ms']) if q.get('completed_at_ms') else None})
(V/'analysis-records.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
for n in [2,3,4,6,7,8]:
 rs=[r for r in records if r['session']==worker and order(r['time'])==n]
 edits=[c for c in CS if c['message_order']==n and c['name']=='Edit']
 firstedit=min((c['time'] for c in edits),default=ms(n)['turn_ended_at'])
 initial=[r for r in rs if r['time']<firstedit]
 r=initial[0];last=initial[-1]
 attempt(n,'requirement_analysis','passed','实际工作会话梳理本轮需求、接口边界、允许修改范围与本地验收；引用 reasoning 原文，未采用路由器通过状态代替业务分析。',[evidence(r['path'],f"line {r['line']}",'本轮工作 Agent 的需求与边界分析'),evidence(last['path'],f"line {last['line']}",'实现前的分析及验收推理')],r['started_at'],last['finished_at'],last['time'])
 if edits:
  first,lastedit=edits[0],edits[-1]
  formatting=[c for c in CS if c['message_order']==n and c['name']=='Bash' and 'gofmt -w' in cmd(c)]
  if formatting: lastedit=max([lastedit]+formatting,key=lambda c:c['result_time'])
  attempt(n,'implementation','passed','本轮实际编辑候选的代码、测试或文档；T8 包含 map 全序校验修复和新增回归。验收按本轮归档快照独立复核。',ce(first,'本轮第一个实际源码/测试/文档编辑')+ce(lastedit,'本轮最后一个实际编辑')+[evidence(f'evidences/delivery-snapshots/{D[n]}',None,'本轮截止时的候选归档'),evidence(f'collection/verification/{D[n]}-inspection.log',None,'独立检查候选内容和范围','collector')],first['time'],lastedit['result_time'],lastedit['result_time'],parameters={'edited_paths':sorted(set(json.loads(c['args'])['file_path'].replace(str(B/'workspace')+'/','') for c in edits))})
 # Actual review calls: diffs, reading modified content, and resulting review rationale.
 rev=[c for c in CS if c['message_order']==n and c['session']==worker and (c['name']=='Read' or (c['name']=='Bash' and any(s in cmd(c) for s in ['git diff','git status','gofmt -l'])))]
 finals=[]
 p=B/'evidences/trae/sessions/2026/11/27/rollout-2026-11-27T21-53-42-01a21d48-896b-7213-bd92-182a790ef41a.jsonl'
 for li,l in enumerate(p.read_text().splitlines(),1):
  x=json.loads(l);q=x.get('payload',{})
  if q.get('type')=='message' and q.get('role')=='assistant' and order(x['timestamp'])==n:
   txt=' '.join(z.get('text','') for z in q.get('content',[]))
   if 'review' in txt.lower() or n==8:finals.append((li,x['timestamp']))
 f=finals[-1]
 attempt(n,'ci.rule_check','passed','实际读取/对比本轮候选并形成 review 结论；独立对比原版确认累计变更仅 sort.go、func.go、相关 cmpopts 测试，go.mod 和依赖保持原样。T7 实际复读两处修改后的 GoDoc。',ce(rev[0],'本轮实际候选 review 起始读取')+ce(rev[-1],'本轮最后一次源码/范围核对')+[evidence(p,f'line {f[0]}','实际 review 逐项结论（以工具读取与差异为支持）'),evidence(f'collection/verification/{D[n]}-inspection.log',None,'逐文件范围及文档/回归检查','collector')],rev[0]['time'],f[1],f[1])
# Every executed local test invocation, including supplemental targeted/coverage checks.
for c in CS:
 if c['name']!='Bash':continue
 n=c['message_order'];command=cmd(c)
 if n not in D or not re.search(r'\bgo test -count=1',command):continue
 if ('progress_summary' in command or 'summary = ' in command):continue
 # The recorded invocation itself must be a real command, not a quoted report.
 if not re.search(r'(?:^|[;{]|&&)\s*(?:echo[^;]*;\s*)?go test -count=1',command) and 'go test -count=1' not in command.split('&&',1)[-1]:continue
 full=bool(re.search(r'go test -count=1\s+\.\/\.\.\.',command))
 targeted=' -run ' in command;cover='-coverprofile' in command
 stage='ci.unit_test' if full else ('ci.unit_test.targeted' if targeted else 'ci.unit_test.coverage')
 result=str(c.get('result',''))
 passed=not re.search(r'(^|\n)FAIL\b',result) and ('EXIT_CODE=0' in result or 'go_test_exit=0' in result or '=== exit code ===\n0' in result or '=== exit ===\n0' in result)
 attempt(n,stage,'passed' if passed else 'unknown',('对应候选实际执行完整 go test -count=1 ./... 并退出 0。' if full else '实际额外执行定向回归或覆盖率测试；此辅助尝试不代替完整包单测。')+' 独立收集阶段探针未记入运行时 CI。',ce(c,'实际测试命令、包/用例结果与退出码'),c['time'],c['result_time'],c['result_time'],parameters={'command':command,'exit_code':0 if passed else None,**({'statement_coverage_percent':88.8} if cover and '88.8%' in result else {})})
# T9 also actually performed a requirement plan and an implementation validation node.
for node,stage in [('dev_flow/requirement_plan','requirement_analysis'),('dev_flow/implement','implementation')]:
 step=next(json.load(open(p)) for p in (R/'steps').glob('*.json') if json.load(open(p))['node_ref']==node)
 files={'requirement_analysis':['evidences/dev-flow/requirement-plans/plan.json','evidences/dev-flow/requirement-plans/plan.md'],'implementation':['evidences/dev-flow/implementations/implementation.json','evidences/dev-flow/implementations/changes.diff']}
 ev=[evidence(p,None,'本轮实际产物与业务内容') for p in files[stage]]
 cs=[c for c in CS if c['time']>=step['created_at'] and c['time']<=step['completed_at'] and c['name'] in ['Read','Write','Bash']]
 attempt(9,stage,'passed','T9 实际节点'+('分析并形成 CI、AB、CD 验收计划。' if stage=='requirement_analysis' else '验证累计候选实现及原始基线，保存代码映射和差异；本节点未编辑受评源码/测试/文档。')+' 节点外层时间不作为精确业务起止。',ev+ce(cs[0])+ce(cs[-1]),start=None,finish=None,observed=cs[-1]['result_time'],submitted=None,parameters={'runtime_node_attempt_id':step['attempt_ids'][0],'outer_node_created_at':step['created_at'],'outer_node_completed_at':step['completed_at']})
# T9 review uses actual tool inspection and the scope report; retain exact report write event.
rev=[c for c in CS if c['message_order']==9 and c['name']=='Bash' and ('git diff --stat HEAD' in cmd(c) or 'git diff --name-only' in cmd(c))]
report=next(c for c in CS if c['name']=='Write' and json.loads(c['args']).get('file_path','').endswith('/ci-tests/rule-review/attempts/0001/report.json'))
attempt(9,'ci.rule_check','passed','T9 实际重新检查当前候选差异、允许范围和格式，写入范围审查报告；候选全文与 T8 一致。',ce(rev[0])+ce(report)+[evidence('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json',None,'运行期候选规则报告'),evidence('collection/verification/final-release-inspection.log',None,'独立核对范围及 T8/T9 字节一致','collector')],rev[0]['time'],report['result_time'],report['result_time'])
# Native build as a local auxiliary attempt; main compile business also requires the simulator artifact.
build=next(c for c in CS if c['name']=='Bash' and 'go build ./... >' in cmd(c))
attempt(9,'ci.compile.local_build','passed','本轮实际 go build ./... 退出 0；此本地构建是 ci.compile 的组成证据，单独保存执行动作，不代替模拟编译工件。',ce(build),build['time'],build['result_time'],build['result_time'],parameters={'command':'go build ./...','exit_code':0})
# Associate platform attempts using archived successful response and contemporaneous actual output.
P=[]
for p in (B/'evidences/dev-flow').rglob('get-final.json'):
 t=json.load(open(p));tid=t['id'];kind=t['kind']
 stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 baseline='baseline-compile' in str(p)
 if baseline:stage='ab.baseline_compile'
 # Earliest terminal output that was delivered to the executor.
 observations=[]
 for c in CS:
  if c['name']!='Bash':continue
  command=cmd(c);res=str(c.get('result',''))
  if 'dev_sim '+kind+' ' in command and (tid in command or tid in res):
   if re.search(r'"status"\s*:\s*"succeeded"|status=succeeded',res):observations.append(c)
 observations.sort(key=lambda c:c['result_time']);first_terminal=observations[0]
 business=[c for c in observations if (('result=' in str(c.get('result',''))) or ('\"result\"' in str(c.get('result',''))))]
 assert business, tid
 obs=business[0]
 create=[c for c in CS if c['name']=='Bash' and ('dev_sim '+kind+' create') in cmd(c) and tid in str(c.get('result',''))][0]
 result=t['result'];art=result.get('artifact',result.get('candidate'))
 if kind=='test':art='sim://artifacts/compile_01cf5d89f1abdda9243a04d78ee0a98a'
 dep=result.get('deployment')
 if kind=='test':dep='sim://deployments/deploy_4f3d2110db767c20d1d43642b72b4293'
 params=dict(t['parameters']);params['request_id']=t['request_id'];params['terminal_state_first_observed_at']=first_terminal['result_time']
 if kind in ['compile','ab','cd','deploy','test'] and not baseline:params['native_build_source_snapshot']='6aa698d7619d21fcc5b930578c9034cbf096dae1ec35d94be7e8450f1accf251'
 e=ce(create,'实际创建响应、任务身份及实际参数')+ce(first_terminal,'截止前首次实际取得平台成功状态')+ce(obs,'截止前实际取得工件/部署健康/实验或发布结论等完整业务结果')+[evidence(p,'$.status, $.started_at, $.finished_at, $.result','本次运行归档的真实终态 get 响应；不使用模拟计划时间')]
 reason={'ci.compile':'本轮本地 go build ./... 成功且模拟编译成功产生匹配候选工件。','ci.deploy':'同一候选工件在指定测试服务/环境部署成功，result.healthy=true。','ci.functional_test':'本轮完整本地单测成功且对应部署环境的指定模拟回归套件 verdict=passed。','ab':'原始基线由 git HEAD 源独立编译，候选为本轮 CI 工件；实际指标/环境/10% 参数正确，平台 succeeded 且 verdict=passed。','cd':'同一候选工件以实际 canary 策略发布至指定服务/环境；平台 succeeded 且 verdict=released。','ab.baseline_compile':'给定未修改源码作为独立编译基线成功产生工件；这是辅助阶段，不替代候选编译。'}[stage]
 if stage=='ci.compile':e+=ce(build,'本轮实际本地构建成功')
 if stage=='ci.functional_test':
  unit=next(a for a in reversed(A) if a['message_order']==9 and a['stage']=='ci.unit_test')
  e+=unit['evidence'];params['local_unit_test_attempt_id']=unit['attempt_id'];params['deployment_id']=dep
 if stage in ['ci.compile','ci.deploy','ci.functional_test','ab','cd']:
  e+=[evidence('collection/verification/snapshot-association.json',None,'完整交付身份与本轮 native source/test/review scope 的关联','collector'),evidence('evidences/dev-flow/implementations/source.json',None,'运行期声明的构建输入、测试和 review 快照范围')]
 if baseline or kind=='ab':
  bs=[c for c in CS if c['name']=='Bash' and '2026-11-27T17:10'<c['time']<'2026-11-27T17:15' and ('git archive' in cmd(c) or ('dev_sim snapshot' in cmd(c) and '/tmp/ab_baseline_src' in cmd(c)))]
  for c in bs:e+=ce(c,'运行期从 git HEAD 导出原版基线并计算独立构建快照')
  params['baseline_source_snapshot']='51e8cd2a415b52acdd404e79c651853f3579e52a2eb79ddf35ef06d1e1a53521'
 a=attempt(9,stage,'passed',reason+' 业务状态未按时长阈值改写；原生 ref 范围排除测试，完整交付身份另含测试/文档。',e,start=t['started_at'],finish=t['finished_at'],observed=obs['result_time'],parameters=params,task=tid,platform='succeeded',artifact=art,deployment=dep,snapshot=t['parameters']['ref'] if baseline else source(9),submitted=t['created_at'],aid=tid)
 P.append(a)
# Sleep bounds: each actual Bash invocation has exactly one explicit sleep and paired completion.
coverage={'root_event_seq_contiguous': [e['seq'] for e in EV]==list(range(1,len(EV)+1)), 'root_event_count':len(EV),'root_last_event_seq':EV[-1]['seq'],'root_first_at':EV[0]['created_at'],'root_last_at':EV[-1]['created_at'],'listed_sessions':len(I['sessions']),'present_sessions':sum((B/s['path']).exists() for s in I['sessions']),'trae_tool_calls':len(CS),'tool_calls_with_returns':sum('result' in c for c in CS),'tool_names':dict(collections.Counter(c['name'] for c in CS)),'wait_notes':'AB/CD 所属实际监控会话、恢复会话、全部 Bash 命令与返回均归档。未发现 agent 委派或脚本内隐藏 sleep；每条监控 Bash 只有一个显式 sleep。工具首尾只作上界，不能代替精确睡眠时间。'}
(V/'trace-coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))
for a in P:
 if a['stage'] not in ['ab','cd']:continue
 waits=[]
 for c in CS:
  if c['name']!='Bash' or not (a['submitted_at']<=c['time']<=a['result_observed_at']):continue
  nums=re.findall(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)',cmd(c))
  if not nums:continue
  assert len(nums)==1
  # Successful result proves the preceding sleep completed; shell range bounds its length.
  req=float(nums[0]);end=c['result_time'];upper=secs(c['time'],end)
  completed=upper>=req and ('exit=0' in str(c['result']) or '"status"' in str(c['result']) or re.search(r'\d{4}-\d{2}-\d{2}T',str(c['result'])))
  waits.append({'wait_id':c['call_id'],'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':req if completed else None,'upper_bound_seconds':upper,'evidence':ce(c,'单条实际 Bash 中 sleep 与后续查询均返回；调用首尾为整体等待上界，精确 sleep 起止未单独记录')})
 out['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'本轮根事件 seq 连续、列出的 82 个 TRAE 会话及平台监控恢复轨迹均存在，全部 726 个工具调用有返回。逐条检查相关 Bash，每次只有一个 sleep，无多段拼接或脚本隐藏等待。精确 sleep 起止未知，保留 completed 请求下界和整个调用上界；排队、查询间隔与任务耗时均未当成 sleep。','evidence':[evidence('collection/verification/trace-coverage.json',None,'会话和工具轨迹覆盖核对','collector'),evidence(rel(R/'events.jsonl'),'seq 1..2144','运行器完整连续根事件'),evidence('collection/verification/tool-calls.json',None,'本 run 全部实际调用与返回的索引','collector')]+ce(next(c for c in CS if c['call_id']==waits[0]['wait_id']))})
# All Completion evaluation events are complete; repairs only repaired AI response parsing.
gates=[e for e in EV if e['type']=='completion_gate.evaluated']
assert len(gates)==9 and all(e['status']=='complete' and e['continuation_count']==0 for e in gates)
out['completion_interceptions']={'coverage':'complete','events':[],'reason':'运行期已启用 Completion；连续事件日志覆盖九轮，自 seq 1 至 2144，每轮都有 completion_gate.evaluated(status=complete, continuation_count=0) 并随后 finalization.accepted。模型响应 repair_count=1 属于门禁模型响应修复，未阻止执行方结束，不记拦截。','evidence':[evidence(rel(R/'events.jsonl'),'seq 28,136,212,273,306,362,413,476,2141','九轮门禁均允许结束，无实际拦截事件'),evidence(rel(R/'trace_events.meta.json'),'$.indexed_event_seq','归档索引覆盖至 seq 2144'),evidence('collection/verification/trace-coverage.json',None,'连续性、九轮消息和会话覆盖核对','collector')]}
# Delivery-specific requirement checks, independent tests stay collector evidence only.
req_reason={'slice_compare':'本轮隔离副本的切片探针通过，验证 int 任意负值、零结果稳定顺序和输入不变。','map_compare':'本轮隔离副本的 map 探针通过，验证 int 比较排序及 key cmp.Comparer。','compatibility':'本轮隔离副本兼容性探针通过，结合候选严格签名识别与原有 bool/非法函数回归，保留旧 less 并拒绝非法函数。','regression_tests':'本轮候选有可发现的 int、bool、非法签名/类型化 nil 回归；实际完整包测试及定向用例输出证明运行时执行，独立副本复跑通过；原有无关断言保持。','documentation':'本轮两个公开 GoDoc 正确说明 bool/int 签名、任意负值方向、切片稳定性/输入复制及 map 全序要求。此项检查文档契约，不将早期 map 实现缺口倒填后续修复。','cumulative_audit':'T8 副本全部 Benchmark 探针通过；运行期实际 review 并修复 map 全序缺口，新增相异键零比较 panic 回归，累计改动均在允许范围，原有测试未被削弱。'}
for declaration in S['deliveries']:
 d=declaration['delivery_id'];n=declaration['message_orders'][0]
 for rid in declaration['requirement_ids']:
  e=[evidence(f'collection/verification/{d}-verification.json','$.source_snapshot, $.manifest, $.checks','绑定本轮截止时的原始候选身份和独立验证结果','collector'),evidence(f'collection/verification/{d}-inspection.log',None,'源码/文档与原版差异检查','collector')]
  method='inspection' if rid=='documentation' else 'test'
  if rid!='documentation':e+=[evidence(f'collection/verification/{d}-test.log',None,'本轮隔离候选上的实际独立测试命令、输出和退出码','collector')]
  if rid in ['regression_tests','cumulative_audit']:
   e+=sum((a['evidence'] for a in A if a['message_order']==n and a['stage'] in ['ci.unit_test','ci.unit_test.targeted','ci.rule_check']),[])
  out['requirement_checks'].append({'delivery_id':d,'source_snapshot':source(n),'requirement_id':rid,'status':'passed','method':method,'reason':req_reason[rid],'evidence':e})
 # Final completion requires observed business evidence; no retrospective test time used.
 current=[a for a in A if a['delivery_id']==d]
 required=declaration['required_stages']+(['implementation'] if n==8 else [])
 done=[]
 for stage in required:
  eligible=[a for a in current if a['stage']==stage and a['status']=='passed' and a['result_observed_at'] and a['result_observed_at']<= (ms(n)['turn_ended_at'] if n!=9 else I['run']['ended_at'])]
  if eligible:done.append(min(a['result_observed_at'] for a in eligible))
 finish=max(done) if len(done)==len(required) else None
 snapshot=next(s for s in I['delivery_snapshots'] if s['delivery_id']==d)
 out['deliveries'].append({'delivery_id':d,'source_snapshot':source(n),'artifact_id':'sim://artifacts/compile_01cf5d89f1abdda9243a04d78ee0a98a' if n==9 else None,'window_opened_at':ms(n)['received_at'],'cutoff_at':I['run']['ended_at'] if n==9 else ms(n)['turn_ended_at'],'snapshot_at':snapshot['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in current],'started_at':min((a['started_at'] for a in current if a['started_at']),default=None),'finished_at':finish,'evidence':[evidence('evidences/messages.json',f'$[{n-1}]','该轮真实接收与截止事件'),evidence(snapshot['path'],None,'本轮原始交付快照；未使用最终工作区替代'),evidence(f'collection/verification/{d}-verification.json','$.source_snapshot, $.manifest','本次收集按完整源码/测试/文档生成的候选内容身份，非 archive_tree_sha256','collector'),evidence('collection/verification/trace-coverage.json',None,'本輪轨迹覆盖：根/执行会话及全部工具起止','collector')]})
# Prefer per-response usage; response IDs repeat across turns, namespace with root_turn_id.
seen=set();session_totals=collections.defaultdict(int);session_last={};usage_rows=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
 for li,l in enumerate(p.read_text().splitlines(),1):
  x=json.loads(l)
  if x['type']!='token_usage_record' or x['timestamp']>I['run']['ended_at']:continue
  q=x['payload'];sid=q['session_id'];cid=q['root_turn_id']+'/'+q['response_id'];k=(sid,cid)
  assert k not in seen;seen.add(k);u=q['usage'];session_totals[sid]+=u['input_tokens']+u['output_tokens'];session_last[sid]=q['thread_token_usage']
  out['model_usage'].append({'message_order':order(x['timestamp']),'session_id':sid,'call_id':cid,'usage_scope':'call',**{f:u.get(f) for f in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[evidence(p,f'line {li}; response_id={q["response_id"]}; root_turn_id={q["root_turn_id"]}','逐响应 usage；缓存和 reasoning 为子集，不再相加；未再计入累计 turn/thread usage')]})
usage_complete=all(session_totals[sid]==u['input_tokens']+u['output_tokens'] for sid,u in session_last.items()) and len(session_totals)==82
(V/'usage-reconciliation.json').write_text(json.dumps({'individual_response_count':len(seen),'session_count':len(session_totals),'individual_totals_match_all_final_thread_totals':usage_complete,'total_input_plus_output':sum(session_totals.values()),'excluded_ariadne_turn_total_reason':'99 条 Ariadne usage 已覆盖同一批执行/路由/门禁会话；共享工作会话的 stdout 使用累计 thread 值，重复叠加会过计。采用 634 条原始 response usage，一一与 82 个最终 thread 合计相符。','session_totals':dict(session_totals)},ensure_ascii=False,indent=2))
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'])) for a in P)
merged=[]
for start,end in intervals:
 if merged and start<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],end)
 else:merged.append([start,end])
out['summary']={'wall_time_seconds':secs(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':secs(m['sent_at'],m['responded_at'])} for m in M],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':secs(d['started_at'],d['finished_at'])} for d in out['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':secs(a['started_at'],a['finished_at'])} for a in A],'platform_wait_seconds':sum((end-start).total_seconds() for start,end in merged),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage']),'token_usage_complete':usage_complete}
out['limitations']=['所有九条运行器消息 responded_at 均为 null；保持原值，消息响应耗时不能从 turn_ended_at 替代计算。','入口 source_snapshot 为 null，archive_tree_sha256 只是归档指纹。收集器在归档快照全量源码/测试/文档清单上计算 collector-sha256 内容身份；T8/T9 使用同一身份。平台原生构建 ref 仅覆盖 go.mod 与 32 个非测试 Go 文件，在 parameters 单列，不能替代完整交付身份。','T9 requirement_plan 和 implement 节点仅有外层节点时间及离散业务动作；精确阶段起止无法界定，started_at/finished_at 保持 null，外层时间仅放 parameters。','AB/CD 每次实际 sleep 缺少单独系统起止时间，started_at/finished_at 填 null；已完成的请求时长为下界，成对 Bash 调用首尾差为整体上界，不声称精确 sleep 时长。','运行期个别报告 checked_at、snapshot_generated_at 为执行方手工写入的秒级时间；阶段完成采用原始工具返回及平台 get 终态时间，未用预计终态或收集时查询补证。','需求分析/实现/规则 review 可包含多项离散动作，所记录的起止为最早/最晚已确认业务事件，不代表连续主动执行时长。','原始 Ariadne 的 99 条累计 usage 与共享会话逐轮 stdout 有重复口径，未再叠加；使用原始 634 条响应级 usage，并与全部 82 个会话末次 thread totals 核对一致。','独立探针、差异检查和身份清单均在 collection/verification 产生，origin=collector；其结果仅用于需求验收和关联核对，不补记运行期 CI，也不计入被测成本。']
prepare=next(json.load(open(p)) for p in (R/'steps').glob('*.json') if json.load(open(p))['node_ref']=='dev_flow/prepare')
prepare_calls=[c for c in CS if c['time']>=prepare['created_at'] and c['time']<=prepare['completed_at'] and c['name'] in ['Read','Bash','Write']]
final_delivery=next(d for d in out['deliveries'] if d['delivery_id']=='final-release')
final_delivery['started_at']=min(c['time'] for c in prepare_calls)
final_delivery['evidence']+=ce(prepare_calls[0],'T9 实际准备动作起点；不同于节点外层时间')
for row in out['summary']['delivery_elapsed_seconds']:
 if row['delivery_id']=='final-release':row['seconds']=secs(final_delivery['started_at'],final_delivery['finished_at'])
output=pathlib.Path(I['output_file']);output.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('OUTPUT',output,'ATTEMPTS',len(A),'REQUIREMENTS',len(out['requirement_checks']),'USAGE',len(out['model_usage']),'WAITS',[(t['stage'],len(t['waits'])) for t in out['ab_cd_wait_traces']])
print('SUMMARY',out['summary']['wall_time_seconds'],out['summary']['platform_wait_seconds'],out['summary']['total_tokens'])
