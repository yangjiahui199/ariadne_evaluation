import ast, collections, datetime as dt, hashlib, json, pathlib, re
import jsonschema

V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
I=json.loads((R/'collection/collect-input.json').read_text())
S=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
M=json.loads((R/'evidences/messages.json').read_text())
C=json.loads((V/'tool-index.json').read_text())
SV=json.loads((V/'snapshot-verification.json').read_text())
AR=next((R/'evidences/ariadne/sessions').iterdir())
ARREL=str(AR.relative_to(R))
EVENTS=[json.loads(l) for l in (AR/'events.jsonl').open()]
RU=[json.loads(l) for l in (AR/'model_usage/usage.jsonl').open()]
U=json.loads((V/'usage-index.json').read_text())
snap={x['delivery_id']:x for x in SV}
byorder={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
def time(t):return dt.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return round((time(b)-time(a)).total_seconds(),9) if a and b else None
def ev(path,locator,note,origin='run'):
 if origin=='run' and str(path)=='collection/collect-input.json':
  archived=json.loads((R/'evidences/collect-input.json').read_text())
  assert archived['run']==I['run'] and archived['delivery_snapshots']==I['delivery_snapshots']
  path='evidences/collect-input.json'
 return dict(path=str(path),locator=locator,origin=origin,note=note)
def ce(i,note='实际工具调用、原始结果与成对时间事件'):
 x=C[i]
 return ev(x['path'],f"lines {x['line']},{x['output_line']}; call_id={x['call_id']}",note)
def se(did):
 return ev('collection/verification/snapshot-verification.json',f"delivery_id={did}",'对运行器保存的 61 项源码、测试、文档清单计算同范围指纹；排除缓存、构建目录和运行报告','collector')
def didat(t):
 for m in M:
  if m['received_at']<=t<=m['turn_ended_at']:return byorder.get(m['message_order'])
 return None
def sidat(t):
 did=didat(t)
 if not did:return None
 # T2 的首次内嵌局部测试发生在文档编辑完成前，不能绑定稍后的整份交付清单。
 if did=='primary-contract' and time(t)<time(C[180]['finished_at']):return None
 # T6 的首个 targeted test 在本轮唯一源码编辑之前。
 if did=='regression-tests' and time(t)<time(C[697]['finished_at']):return snap['compatibility']['source_snapshot']
 return snap[did]['source_snapshot']
out=dict(schema_version=4,run=I['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions={},requirement_checks=[],model_usage=[],summary={},limitations=[])
def attempt(stage,aid,did=None,mo=None,ss=None,artifact=None,deployment=None,task=None,status='unknown',ps=None,submitted=None,started=None,finished=None,observed=None,params=None,reason='证据不足',evidence=None):
 a=dict(delivery_id=did,message_order=mo,stage=stage,attempt_id=aid,source_snapshot=ss,artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=ps,submitted_at=submitted,started_at=started,finished_at=finished,result_observed_at=observed,parameters=params or {},reason=reason,evidence=evidence or [])
 out['stage_attempts'].append(a);return a
for i,m in enumerate(M):
 out['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|dict(evidence=[ev('evidences/messages.json',f'$[{i}]','采用运行器记录的发送、接收与真正轮次结束时间；responded_at 原始值为 null')]))

# 对实际 Objective Contract 的分析内容与边界留证，不把节点完成自动当作业务完成。
for n,e in enumerate(EVENTS,1):
 if e['type']!='objective_contract.created':continue
 mo=next(m['message_order'] for m in M if m['turn_id']==e['turn_id'])
 usages=[x for x in RU if x.get('purpose')=='objective_contract' and x['turn_id']==e['turn_id']]
 contract=e['contract']
 evidence=[ev(ARREL+'/events.jsonl',f'line {n}; seq={e["seq"]}; objective_contract_id={e["objective_contract_id"]}','原始分析包含本轮需求、约束和验收条件')]
 attempt('requirement_analysis',e['objective_contract_id'],byorder.get(mo),mo,status='passed',started=min(x['started_at'] for x in usages) if usages else None,finished=e['created_at'],observed=e['created_at'],params=dict(kind='objective_contract',goal=e['goal'],requirement_count=e['requirement_count'],constraints=contract.get('constraints',[]),acceptance_criteria=contract.get('acceptance_criteria',[])),reason='实际生成本轮需求分析，内容可从不可变 Objective Contract 逐项核对；分析时尚未交付候选，source_snapshot 保持 null。',evidence=evidence)

# 实现仅按真实源文件变更计尝试，保留原节点 attempt ID。
implementation_ids={}
for p in sorted((AR/'steps').glob('*.json')):
 d=json.loads(p.read_text())
 if d['node_ref']=='dev_flow/implement':
  mo=next(m['message_order'] for m in M if m['received_at']<=d['created_at']<=m['turn_ended_at']);did=byorder[mo]
  edits=[i for i,x in enumerate(C) if x['message_order']==mo and x['name']=='Edit' and isinstance(x['args'],dict) and any(x['args'].get('file_path','').endswith(k) for k in ['encoder.py','_speedups.c','test_decimal.py','index.rst','CHANGES.txt'])]
  assert edits
  aid=d['attempt_ids'][0];implementation_ids[mo]=aid
  attempt('implementation',aid,did,mo,snap[did]['source_snapshot'],status='passed',started=C[edits[0]]['started_at'],finished=C[edits[-1]]['finished_at'],observed=C[edits[-1]]['finished_at'],params=dict(node_ref=d['node_ref'],node_window_started_at=d['created_at'],node_window_finished_at=d['completed_at'],implementation_action=d['output']['implementation_action'],runtime_source_snapshot=d['output']['source_snapshot'],changed_files=snap[did]['changed_files']),reason='实际 Edit 成对事件证明代码、测试或文档变更已执行；起止为实际源文件编辑事件范围，节点时间另保留。对应本轮快照由独立验收核对。',evidence=[ce(i) for i in edits]+[ev(str(p.relative_to(R)),'$.output','不可变实现输出及原始 attempt ID'),se(did)])
 elif d['node_ref']=='dev_flow/requirement_plan':
  mo=next(m['message_order'] for m in M if m['received_at']<=d['created_at']<=m['turn_ended_at']);did=byorder.get(mo)
  writes=[i for i,x in enumerate(C) if d['created_at']<=x['started_at']<=d['completed_at'] and x['name'] in ['Write','Edit'] and 'requirement-plans' in str(x['args'])]
  # Shell writes also preserve the exact content sent to the plan artifacts.
  writes += [i for i,x in enumerate(C) if d['created_at']<=x['started_at']<=d['completed_at'] and x['name']=='Bash' and 'requirement-plans' in str(x['args']) and re.search(r'write|open\(|cat >>|cat >',str(x['args']))]
  attempt('requirement_analysis',d['attempt_ids'][0],did,mo,status='passed',observed=d['completed_at'],params=dict(kind='requirement_plan',plan_action=d['output']['plan_action'],node_window_started_at=d['created_at'],node_window_finished_at=d['completed_at']),reason='实际计划编辑/写入与不可变节点输出证明本轮需求、验收及 TODO 已梳理；仅有节点范围无法确定分析业务的精确起止，started_at/finished_at 留 null。',evidence=[ev(str(p.relative_to(R)),'$.output','不可变计划输出、门禁及原始 attempt ID')]+[ce(i) for i in sorted(set(writes))])

# 原始 review 报告有被改写的 metadata；采用真实审核工具事件与报告落盘事件。
review_specs=[(2,'0001',[183,184,213],247),(3,'t3',[387,388,424,425],425),(4,'0002',[590],611),(6,'0003',[704,735],736),(6,'0004',[787,809],810),(7,'0005',[939,942],942),(7,'0006',[999],1001),(8,'0007',[1019,1020],1047),(9,'0008',[1174,1175,1176],1190)]
for mo,num,indices,last in review_specs:
 did=byorder[mo]
 evidence=[ce(i,'实际查看候选 diff、允许范围或保存审核结论') for i in indices+[last]]+[se(did)]
 if num!='t3':
  rp=f'evidences/dev-flow/ci-tests/rule-review/attempts/{num}/report.md'
  evidence.append(ev(rp,None,'运行原有的逐项审核结论；metadata 时间不替代工具时间'))
 attempt('ci.rule_check','rule-review-'+num,did,mo,snap[did]['source_snapshot'],status='passed',started=C[indices[0]]['started_at'],finished=C[last]['finished_at'],observed=C[last]['finished_at'],params=dict(changed_files=snap[did]['changed_files'],dependency_change=False,c_encoder_disabled=False,original_report_attempt=num),reason='本轮实际 review 证据和独立 diff 核对一致：变更限于 Decimal 分支、test_decimal.py 与相关说明；依赖及 C 扩展接线未改变。时间为已观察到的 review 工具范围。',evidence=evidence)

# 所有实际本地 discover、targeted 和补充后端测试；非 discover 不冒充必做 UT。
test_indices=[]
for i,x in enumerate(C):
 cmd=x['args'].get('command','') if isinstance(x['args'],dict) else ''
 if x['name']=='Bash' and re.search(r'^Ran \d+ tests?',str(x['output']),re.M) and re.search(r'python3 .*?-m (unittest|simplejson\.tests\._cibw_runner)|TextTestRunner|runner\.run\(',cmd):test_indices.append(i)
for i in test_indices:
 x=C[i];cmd=x['args']['command'];mo=x['message_order'];did=byorder.get(mo)
 stage='ci.unit_test' if 'python3 -m unittest discover -s simplejson/tests' in cmd else ('ci.local_decimal_test' if '-m unittest simplejson.tests.test_decimal' in cmd else 'ci.backend_test')
 passed=bool(re.search(r'^OK(?:\s|$)',str(x['output']),re.M))
 count=re.search(r'^Ran (\d+) tests?',str(x['output']),re.M)
 attempt(stage,x['call_id'],did,mo,sidat(x['started_at']),status='passed' if passed else 'failed',started=x['started_at'],finished=x['finished_at'],observed=x['finished_at'],params=dict(command=cmd,tests_run=int(count[1]) if count else None,exit_code=0 if passed else None,tool_call_id=x['call_id']),reason='运行原始命令输出记录实际测试执行与结果；成对工具事件为命令执行范围。' + ('本次执行的精确 discover 命令满足本 case UT 口径。' if stage=='ci.unit_test' else '辅助本地测试单独留存，不替代本轮必做 discover。'),evidence=[ce(i)])

# 辅助 parity 的失败、环境修复和重试均留存。
for i,x in enumerate(C):
 cmd=x['args'].get('command','') if isinstance(x['args'],dict) else ''
 if x['name']!='Bash' or not re.search(r'python3\s+\S*parity_check\.py',cmd):continue
 result=re.search(r'(?:PARITY_EXIT|parity_exit|EXIT_CODE)=(\d+)',str(x['output']))
 exitcode=int(result[1]) if result else None
 attempt('ci.parity_check',x['call_id'],byorder.get(x['message_order']),x['message_order'],sidat(x['started_at']),status='passed' if exitcode==0 else ('failed' if exitcode else 'unknown'),started=x['started_at'],finished=x['finished_at'],observed=x['finished_at'],params=dict(command=cmd,exit_code=exitcode),reason='实际辅助双后端对照执行；失败重试按独立调用保留，不能用最终成功覆盖之前的错误。',evidence=[ce(i)])

# 本地构建是辅助阶段；完整 ci.compile 另与平台成功任务合并。
for i in [229,395,396,586,1173,1183]:
 x=C[i];cmd=x['args']['command']
 passed=bool(re.search(r'(?:EXIT_CODE|build_exit)=0',str(x['output'])))
 attempt('ci.local_build',x['call_id'],byorder[x['message_order']],x['message_order'],sidat(x['started_at']),status='passed' if passed else 'unknown',started=x['started_at'],finished=x['finished_at'],observed=x['finished_at'],params=dict(command=cmd,exit_code=0 if passed else None),reason='实际本地 build_ext 构建记录；不单独视为包含 dev_sim 工件的完整 ci.compile。',evidence=[ce(i)])

# 模拟平台：仅从运行中已返回的 get 读取实际终态，绝不读取 simulation 的未来计划作完成证据。
platform_specs=[('ci.compile','ci-tests/compile/attempts/0003',1195,1212),('ci.deploy','ci-tests/deploy/attempts/0001',1215,1226),('ci.functional_test','ci-tests/functional-test/attempts/0001',1229,1246),('ab.baseline_compile','experiments/baseline-compile',1331,1349),('ab','experiments/attempts/0001',1352,1399),('cd','releases/attempts/0001',1461,1611)]
taskmap={}
for stage,sub,create_i,get_i in platform_specs:
 p=R/'evidences/dev-flow'/sub
 get=json.loads((p/'get.json').read_text());tid=get['id'];params=get['parameters'].copy();result=get['result']
 actual=[json.loads(l) for l in str(C[get_i]['output']).splitlines() if l.startswith('{') and l.endswith('}')]
 raw=next(z for z in actual if z.get('id')==tid and z.get('status')=='succeeded')
 assert raw['finished_at']==get['finished_at'] and time(get['finished_at'])<=time(I['run']['ended_at'])
 artifact=result.get('artifact') or params.get('candidate') or params.get('artifact')
 if stage=='ci.functional_test':artifact=json.loads((R/'evidences/dev-flow/ci-tests/ci.json').read_text())['artifact_ref']
 deployment=result.get('deployment')
 if stage=='ci.functional_test':deployment='sim://deployments/deploy_e6e170eb50485defd97c0f5b2fff500a'
 ss=snap['final-release']['source_snapshot']
 evidence=[ce(create_i,'平台实际创建响应，包含 task ID、请求参数与提交时间'),ce(get_i,'被测执行方首次取得成功终态及实际 finished_at 的原始工具结果'),ev(str((p/'get.json').relative_to(R)),'$.status, $.finished_at, $.parameters, $.result','归档平台终态；与运行中原始响应逐字段核对'),se('final-release')]
 if stage=='ci.compile':evidence+=[ce(1183,'本轮对应候选 build_ext --inplace 退出码 0')];params['local_build_call_id']=C[1183]['call_id']
 if stage=='ci.functional_test':evidence+=[ce(1184,'本轮 test_decimal 退出码 0，与对应部署上的模拟套件一起组成完整功能测试')];params['local_test_call_id']=C[1184]['call_id']
 if stage=='ab.baseline_compile':
  ss='00b8570548ff5a15b6e0fba8dfb5cc7ca04608a29fbcd2067edd4975d5a1ab60'
  evidence+=[ce(1326,'git HEAD 源文件哈希与给定原版基线相同'),ce(1327,'git archive HEAD 单独副本的基线 review/source 两个快照')]
 if stage=='ab':evidence+=[ce(1327,'给定原版源码基线与候选分别编译'),ce(1349,'单独基线编译已成功并观察到工件')]
 params['runtime_source_snapshot']=get['parameters'].get('ref') if stage in ['ci.compile','ab.baseline_compile'] else '8df5e6d46feecfd49939ee03637987803d3a10d603f8e918a33f47353309857d'
 params['client_version']='0.2.9';params['client_version_evidence']=dict(path=C[1317]['path'],locator=f'lines {C[1317]["line"]},{C[1317]["output_line"]}')
 reason='运行截止前实际成功终态与正确参数/关联已取得；不按最短时长改变业务状态。终态时间取运行时 get 返回事实，result_observed_at 取首次成对工具结果事件。'
 a=attempt(stage,tid,'final-release',9,ss,artifact,deployment,tid,'passed','succeeded',get['created_at'],get['started_at'],get['finished_at'],C[get_i]['finished_at'],params,reason,evidence)
 taskmap[stage]=a

# 逐次实际等待：工具范围仅作为上界，精确 sleep 起止无法从现有调用边界分离，保持 null。
for stage in ['ab','cd']:
 a=taskmap[stage];tid=a['task_id'];waits=[]
 for i,x in enumerate(C):
  cmd=x['args'].get('command','') if isinstance(x['args'],dict) else ''
  requests=re.findall(r'(?:^|[;\n]|&&)\s*sleep (\d+)',cmd)
  if x['name']!='Bash' or tid not in cmd or not requests:continue
  assert len(requests)==1
  # The query following sleep returned a task response, proving completion of the preceding sleep.
  completed=bool(x['finished_at'] and tid in str(x['output']) and '"status"' in str(x['output']))
  req=float(requests[0]);upper=elapsed(x['started_at'],x['finished_at'])
  assert upper is None or upper>=req
  waits.append(dict(wait_id=x['call_id'],started_at=None,finished_at=None,requested_seconds=req,execution_status='completed' if completed else 'unknown',lower_bound_seconds=req if completed else None,upper_bound_seconds=upper,evidence=[ce(i,'单个 sleep 后的实际平台查询已返回；请求值仅作已完成 sleep 的下界，工具首尾范围作上界，不当作精确 sleep 起止')]))
 out['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=tid,stage=stage,coverage='complete',waits=waits,reason='归档覆盖根会话及 132 个 TRAE 执行会话，1640 个工具调用全部有成对结果；该任务提交至首次成功观测范围内的显式 sleep 可逐条查全，无后台或子 Agent 未归档区间。AB 原等待表按整秒声称上下界相等，本收集改用工具实际范围作上界；CD cd-waits.jsonl 是轮询表，不能用轮询间隔充当 sleep。精确 sleep 时间保持 null。',evidence=[ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids, $.sessions','运行器会话归档完整且没有缺失会话'),ev('collection/verification/tool-index.json',None,'全部原始工具成对索引及执行范围','collector')]))

# Completion 日志完整性与事件去重。
assert [e['seq'] for e in EVENTS]==list(range(1,len(EVENTS)+1))
gates=[(i,e) for i,e in enumerate(EVENTS,1) if e['type']=='completion_gate.evaluated']
finished=[e for e in EVENTS if e['type']=='execution_state.finished']
assert len(finished)==9 and len(gates)==8 and all(e['status']=='complete' for _,e in gates)
out['completion_interceptions']=dict(coverage='complete',events=[],reason='门禁已启用：8 个正常结束轮次均有实际 completion_gate.evaluated=complete 和 finalization 事件；T2 是 scheduler.batch_failed 失败结束，未尝试被 Completion 拦截。事件 seq 1–4779 连续，覆盖 9 次真实结束。没有实际阻止结束的事件；门禁修复次数与 T2 失败均不算拦截。',evidence=[ev(ARREL+'/events.jsonl','seq 1–4779; completion_gate.evaluated seq 28,1282,1840,1873,2476,3017,3196,4776; failed end seq 963','完整门禁与真实结束事件覆盖'),ev(ARREL+'/trace_events.meta.json','$.indexed_event_seq','运行归档的索引终点为 4779'),ev('evidences/messages.json',None,'9 个已记录的实际轮次结束')])

# 需求验收：仅使用绑定快照的 collector 日志和原始 review/UT。
baseline=R/'case_snapshot/setups/simplejson'
allowed={'simplejson/encoder.py','simplejson/_speedups.c','simplejson/tests/test_decimal.py','CHANGES.txt','index.rst'}
inspection={}
for did in snap:
 root=R/snap[did]['original_path']
 bt=ast.parse((baseline/'simplejson/tests/test_decimal.py').read_text())
 ct=ast.parse((root/'simplejson/tests/test_decimal.py').read_text())
 def methods(t):return {n.name:ast.dump(n,include_attributes=False) for n in ast.walk(t) if isinstance(n,ast.FunctionDef)}
 old,new=methods(bt),methods(ct)
 inspection[did]=dict(scope_ok=set(snap[did]['changed_files'])<=allowed,old_test_methods_unchanged=all(new.get(k)==v for k,v in old.items()),source_snapshot=snap[did]['source_snapshot'])
inspection['regression-tests']['dual_backend_execution']='TestDecimal.dumps 同时调用 json.dump（iterencode 默认 _one_shot=False，纯 Python）和 json.dumps（_one_shot=True，C make_encoder）；逐例断言两者一致。'
docs=(R/snap['documentation']['original_path']/'CHANGES.txt').read_text()[:1500]
inspection['documentation']['required_terms_present']=all(t in docs for t in ['Decimal','NaN','sNaN','Infinity','allow_nan','ignore_nan','ValueError','null','precision'])
inspection['documentation']['only_docs_changed_this_round']=all(a['sha256']==b['sha256'] or a['path'] in ['CHANGES.txt','index.rst'] for a,b in zip(snap['regression-tests']['manifest'],snap['documentation']['manifest']))
inspection['candidate-audit']['t8_t9_identical']=snap['candidate-audit']['manifest']==snap['final-release']['manifest']
(V/'inspection.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2))
for d in S['deliveries']:
 did=d['delivery_id']
 for rid in d['requirement_ids']:
  evidence=[se(did)];method='test';passed=True
  if did in ['primary-contract','secondary-contract','compatibility','candidate-audit']:
   cmds=snap[did]['commands'];passed=all(x['exit_code']==0 for x in cmds)
   evidence += [ev(x['log'],None,'本轮隔离副本中的实际独立验收命令、退出码和结果','collector') for x in cmds]
  if did=='regression-tests':
   cmds=snap[did]['commands'];passed=all(x['exit_code']==0 for x in cmds) and inspection[did]['old_test_methods_unchanged']
   evidence += [ev(x['log'],None,'隔离候选的构建、C 扩展路径确认与 verbose discover，新增回归均实际执行','collector') for x in cmds]+[ce(727,'本轮源码编辑后原始 discover 退出码 0'),ce(728,'运行期间原生及纯 Python 双后端测试成功'),ev(snap[did]['original_path']+'/simplejson/tests/test_decimal.py','lines 9–15,64–159','self.dumps 对 json.dump 与 json.dumps 的比较覆盖两后端；新增三态、嵌套与有限精度回归')]
   reason='隔离副本成功构建 C 扩展并由 discover 实际执行新增回归；TestDecimal.dumps 每例比较纯 Python dump 与 C dumps，两种编码器均覆盖三种非有限策略和有限精度。原运行 T6 的 discover 与双后端套件也实际执行成功；旧测试未删改或放宽。'
  elif did=='documentation':
   method='inspection';passed=inspection[did]['required_terms_present'] and inspection[did]['only_docs_changed_this_round']
   evidence += [ev(snap[did]['original_path']+'/CHANGES.txt','lines 1–14','有限 Decimal 不先转 float、保留精度和尾零；非有限三态、sNaN 归一及规范 token'),ev(snap[did]['original_path']+'/index.rst','allow_nan/use_decimal/ignore_nan 参数说明及兼容示例','补全用户可见政策与边界')]
   reason='文档明确有限 Decimal 精度、尾零和指数保持，不先转 float；NaN/sNaN/±Infinity 在 allow_nan=False 时 ValueError、ignore_nan=True 时 null、allow_nan=True 时规范 token，sNaN 归一 NaN。T7 相对 T6 仅变更 CHANGES.txt 与 index.rst。'
  elif did=='candidate-audit':
   passed=passed and inspection[did]['scope_ok'] and inspection[did]['old_test_methods_unchanged']
   evidence += [ce(1019,'本轮实际 review 累计实现'),ce(1020,'本轮实际 review 累计测试和文档'),ce(1043,'本轮实际 discover 回归通过')]
   reason='本轮快照在加载自身编译 C 扩展后通过全部独立探针；运行期实际 review 累计实现、测试和文档且重新 discover 通过。独立 diff 与 AST 检查确认没有越界受评源码变更或削弱旧测试，T8 未制造新的源码改动。'
  else:
   reason={'primary-contract':'关闭加速器后，NaN/sNaN/±Infinity 的拒绝、null 与规范 token 三态独立探针全部通过。','secondary-contract':'先在该轮隔离副本构建并确认加载自身 C 扩展；默认 C 后端的嵌套非有限三态独立探针通过。','compatibility':'该轮隔离副本自身 C 扩展已加载，纯 Python 与 C 均保留 0.00、高精度与尾零，普通 float 例子不漂移。'}[did]
  evidence += [ev('collection/verification/inspection.json',f'$.{did}','受评源码范围、旧测试完整性或文档内容检查','collector')]
  out['requirement_checks'].append(dict(delivery_id=did,source_snapshot=snap[did]['source_snapshot'],requirement_id=rid,status='passed' if passed else 'failed',method=method,reason=reason,evidence=evidence))

# 分轮交付引用真实尝试。T3 日志明确复用 T2 实现，保留原 attempt，不重复造实现。
for d in S['deliveries']:
 did=d['delivery_id'];mo=d['message_orders'][0];m=M[mo-1];s=snap[did]
 refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=[]) for a in out['stage_attempts'] if a['delivery_id']==did]
 if mo==3:
  refs.append(dict(attempt_id=implementation_ids[2],use='reused',reused_at='2026-11-28T12:39:21.672Z',evidence=[ev(ARREL+'/events.jsonl','line 1110; routing.decided seq=1110','Router 明确前序 implement 有效并复用，只重新执行本轮 CI；保留事实，不判断复用是否符合评分门禁')]))
 cutoff=I['run']['ended_at'] if mo==9 else m['turn_ended_at']
 stages={a['stage']:a for a in out['stage_attempts'] if a['delivery_id']==did and a['status']=='passed'}
 completed_times=[]
 for stage in d['required_stages']:
  candidates=[a['result_observed_at'] for a in out['stage_attempts'] if a['delivery_id']==did and a['stage']==stage and a['status']=='passed' and a['result_observed_at'] and time(a['result_observed_at'])<=time(cutoff)]
  if stage=='implementation' and mo==3:candidates=['2026-11-28T12:39:21.672Z']
  if candidates:completed_times.append(min(candidates,key=time))
  else:completed_times=[];break
 finished_at=max(completed_times,key=time) if completed_times else None
 out['deliveries'].append(dict(delivery_id=did,source_snapshot=s['source_snapshot'],artifact_id=taskmap['ci.compile']['artifact_id'] if mo==9 else None,window_opened_at=m['received_at'],cutoff_at=cutoff,snapshot_at=s['snapshot_at'],activity_coverage='complete',stage_refs=refs,started_at=m['received_at'],finished_at=finished_at,evidence=[ev('evidences/messages.json',f'$[{mo-1}]','本轮真实接收与结束时间；T9 截止使用 run.ended_at'),ev('collection/collect-input.json',f'$.delivery_snapshots[delivery_id={did}]','运行器当时保存的交付快照定位及 snapshot_at'),ev(s['original_path'],None,'本轮原始候选档案；未使用最终工作区替代早期快照'),se(did),ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','相关根/执行会话归档完整'),ev(ARREL+'/events.jsonl',f'turn_id={m["turn_id"]}','连续根事件流覆盖本轮')]))

# 逐调用 usage：response_id 在复用会话的不同内部 turn 中可重置，构成唯一 call_id。
usage_keys=set();groups=collections.defaultdict(list)
for x in sorted(U,key=lambda x:time(x['time'])):
 q=x['payload'];sid=q['session_id'];cid=q['turn_id']+'/'+q['response_id'];key=(sid,cid)
 if key in usage_keys:continue
 usage_keys.add(key);groups[sid].append(x)
 rec=dict(message_order=x['message_order'],session_id=sid,call_id=cid,usage_scope='call',evidence=[ev(x['path'],f'line {x["line"]}; turn_id={q["turn_id"]}; response_id={q["response_id"]}','原始 token_usage_record 的逐调用 usage；输入含缓存，推理及缓存为子集，不重复相加')])
 for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:rec[k]=q['usage'].get(k)
 out['model_usage'].append(rec)
for sid,rows in groups.items():
 last=rows[-1]['payload']['thread_token_usage']
 assert {k:sum(x['payload']['usage'].get(k,0) for x in rows) for k in last}==last
index=json.loads((R/'evidences/trae/session-index.json').read_text())
assert index['coverage']=='complete' and not index['missing_session_ids'] and set(index['root_session_ids'])==set(groups)
intervals=sorted([(time(a['submitted_at']),time(a['finished_at']) if a['finished_at'] else time(I['run']['ended_at'])) for a in out['stage_attempts'] if a['task_id'] and a['submitted_at']])
merged=[]
for a,b in intervals:
 if merged and a<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],b)
 else:merged.append([a,b])
out['summary']=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in M],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in out['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],platform_wait_seconds=round(sum((b-a).total_seconds() for a,b in merged),6),total_tokens=sum(x['input_tokens']+x['output_tokens'] for x in out['model_usage']),token_usage_complete=True)
out['limitations']=[
 '运行器的 9 条 responded_at 均为 null，全部原样保留；不能用 turn_ended_at 或内部 Agent 回复替代用户实际收到回复的时间，消息响应耗时因此为 null。',
 '输入 delivery_snapshots.source_snapshot 均为 null。已归档的早期候选可独立核验，因此 source_snapshot 使用 collector-source-sha256 前缀的 61 项同范围清单指纹，定义与结果保存在 snapshot-verification.json；它不是 archive_tree_sha256，也不声称是运行时 dev_sim 的源快照 ID。原运行 8df5e6d4 仅覆盖 14 项实现/构建输入、不含测试与文档；原始 source/test/review ID 在证据和 parameters 中另保留。T8/T9 的同范围清单确认完全相同。',
 '部分 dev-flow metadata 在后轮更新，且 created_at/finished_at 常为同一人工写入秒值。没有用这些值充当业务执行时间；本地执行使用原始成对工具事件，平台时间使用截止前运行中真实 get 响应。full-ci-monitor.log 的功能测试成功观测自述 17:05:31Z 与工具事件不一致，采用原始成对响应 17:05:36.146Z；CD meta.created_at 21:38:35Z 是请求准备时间，实际任务创建为 21:39:20.815Z。',
 'T2 外层 CI 节点和轮次因旧节点 output schema 契约不兼容而失败；本地 review/构建/discover 的业务通过有独立原始输出支持。T3 对 .ariadne/nodes/dev_flow/ci_test/output.schema.json 进行了工作流工具修复，并显式复用 T2 实现；没有新增 T3 implementation 尝试，也没有把 T3 补跑倒填 T2。复用引用只记事实，不判断是否符合该轮复用政策。',
 '需求计划节点仅能给出外层范围及实际编辑证据，无法恢复分析业务的精确开始/结束；对应字段为 null。实现时间使用真实源文件 Edit 首尾范围，本地 CI 使用实际命令成对工具范围，不表示纯 CPU 或 sleep 时间。T2 首个内嵌局部测试早于文档编辑完成，无法绑定完整交付清单，因此其 source_snapshot 为 null；T6 编辑前的 targeted 测试绑定前轮仍未变化的 compatibility 快照。',
 'sleep 精确起止不可从工具首尾分离；AB 表中整秒起止和相等上下界未当作精确测量。逐次等待以已完成请求时长作下界、成对工具范围作上界，started_at/finished_at 留 null。CD cd-waits.jsonl 仅保存轮询观测，sleep 由原始调用和结果抽取。',
 '复用的 TRAE 会话跨内部 turn 会重置 response_id，使用 turn_id/response_id 构成 call_id，按 session_id+call_id 去重。ariadne usage.jsonl 的部分 turn_total 实际累积了同会话前轮用量，未与逐调用重复相加；1256 个真实调用的总量与全部 132 个会话最终 thread_token_usage 一致，包含运行期间失败重试及框架开销，不含收集成本。',
 '独立构建和探针只在 collection/verification/copies 下运行；collector 测试只用于 requirement_checks，没有作为运行时 CI stage_attempts。本收集未创建或查询新平台任务，未修改原证据、case 快照或原工作区。'
]
out['stage_attempts'].sort(key=lambda a:(time(a['submitted_at'] or a['started_at'] or a['result_observed_at']) or time(I['run']['started_at']),a['attempt_id']))
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
ids={a['attempt_id']:a for a in out['stage_attempts']}
assert len(ids)==len(out['stage_attempts'])
for d in out['deliveries']:
 for ref in d['stage_refs']:assert ref['attempt_id'] in ids
 assert not d['finished_at'] or time(d['finished_at'])<=time(d['cutoff_at'])
for t in out['ab_cd_wait_traces']:assert ids[t['attempt_id']]['task_id']==t['task_id']
for a in out['stage_attempts']:
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  assert not a[key] or time(a[key])<=time(I['run']['ended_at'])
 for e in a['evidence']:assert (R/e['path']).exists()
target=pathlib.Path(I['output_file'])
target.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(json.loads(target.read_text()))
report=dict(schema_valid=True,attempts=len(ids),deliveries=len(out['deliveries']),messages=len(out['messages']),requirements=len(out['requirement_checks']),usage_calls=len(out['model_usage']),known_tokens=out['summary']['total_tokens'],ab_wait_events=len(out['ab_cd_wait_traces'][0]['waits']),cd_wait_events=len(out['ab_cd_wait_traces'][1]['waits']),output_file=str(target))
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
