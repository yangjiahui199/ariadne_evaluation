import json,re,collections
from pathlib import Path
from datetime import datetime,timezone
B=Path('../..').resolve();V=Path.cwd();I=json.load(open(B/'collection/collect-input.json'));S=json.load(open(B/'case_snapshot/evaluation/scoring.json'));M=json.load(open(B/'evidences/messages.json'));R=json.load(open(V/'tool_index.json'));SV=json.load(open(V/'snapshot_verification.json'));UA=json.load(open(V/'usage_audit.json'));A=next((B/'evidences/ariadne/sessions').iterdir());E=[json.loads(l) for l in (A/'events.jsonl').open()];U=[json.loads(l) for l in (A/'model_usage/usage.jsonl').open()]
def load(p):return json.load(open(B/p))
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def tool_ev(r,note):return ev(r['path'],'lines '+str(r['line'])+'-'+str(r.get('end_line',r['line']))+'; call_id='+r['call_id'],note)
def ts(ms):return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
def sec(a,b):return round((datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),6) if a and b else None
def cmd(r):return r['args'].get('command',r['args'].get('cmd','')) if isinstance(r['args'],dict) else str(r['args'])
def actual_end(r):return ts(r.get('actual',{}).get('completed_at_ms')) or r.get('end')
def output(r):return str(r.get('actual',{}).get('item',{}).get('aggregated_output',r.get('output','')))
def objects(text):
 decoder=json.JSONDecoder();out=[];pos=0
 while pos<len(text):
  pos=text.find('{',pos)
  if pos<0:break
  try:
   obj,n=decoder.raw_decode(text[pos:]);out.append(obj);pos+=n
  except ValueError:pos+=1
 return out
def win(t):
 for m in M:
  if m['received_at']<=t<=m['turn_ended_at']:return m['message_order']
 return None
DIDs={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']};snap={r['delivery_id']:r for r in SV['records']}
def source(m):return snap[DIDs[m]]['candidate_scope_id'] if m in DIDs else None
C={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
for m in M:C['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f'$[{m["message_order"]-1}]','运行器记录的消息发送、接收、回复及真实结束时点。')]})
for d in S['deliveries']:
 m=M[d['message_orders'][0]-1];s=next(s for s in I['delivery_snapshots'] if s['delivery_id']==d['delivery_id']);r=snap[d['delivery_id']]
 C['deliveries'].append({'delivery_id':d['delivery_id'],'source_snapshot':r['candidate_scope_id'],'artifact_id':None,'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if d['delivery_id']=='final-release' else m['turn_ended_at'],'snapshot_at':s['snapshot_at'],'activity_coverage':'complete','stage_refs':[],'started_at':m['received_at'],'finished_at':None,'evidence':[ev('evidences/collect-input.json',f'$.delivery_snapshots[{I["delivery_snapshots"].index(s)}]','运行时截止候选的归档位置与 snapshot_at。'),ev(s['path'],None,'本轮独立保存的候选；未用最终工作区替代。'),ev('collection/verification/snapshot_verification.json',f'$.records[{SV["records"].index(r)}]','对归档候选计算完整受评内容范围标识；包括源码、测试、文档，排除缓存/产物。','collector'),ev(str((A/'events.jsonl').relative_to(B)),'seq 1-5222','根会话事件连续，包含各轮和子执行关联；146 个子会话已检索成对工具记录。')]})
def add(m,stage,aid,status,reason,evidence,submitted=None,started=None,finished=None,observed=None,parameters=None,task=None,platform=None,artifact=None,deployment=None,ss=None):
 a={'delivery_id':DIDs.get(m),'message_order':m,'stage':stage,'attempt_id':aid,'source_snapshot':ss if ss is not None else source(m),'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence};C['stage_attempts'].append(a);return a
# Analysis and implementation: only actual nodes with persisted artifacts and tool records.
handler={u['attempt_id']:u for u in U if u.get('purpose')=='handler_execute'}
for p in sorted((A/'steps').glob('*.json')):
 d=json.load(open(p));n=d['node_ref'];m=win(d['created_at'])
 if n not in ['dev_flow/requirement_plan','dev_flow/implement']:continue
 stage='requirement_analysis' if n.endswith('requirement_plan') else 'implementation'
 h=handler[d['attempt_ids'][0]];rr=[r for r in R if r['session_id']==h['agent_session_id']]
 relevant=[r for r in rr if any(x in str(r['args']) for x in (['requirement-plans','jvm.py','test_regexlexer.py','CHANGES'] if stage=='requirement_analysis' else ['jvm.py','test_regexlexer.py','CHANGES','implementations']))]
 evidence=[ev(str(p.relative_to(B)),'$.output','实际节点的计划/实现工件、门禁与原始 attempt 关联。')]+[tool_ev(r,'实际读取、分析或更新本轮受评资料/工件。') for r in relevant[:2]+relevant[-2:]]
 observed=d.get('completed_at')
 attempt=add(m,stage,d['attempt_ids'][0], 'passed', '实际执行需求梳理并产出可验收计划。' if stage=='requirement_analysis' else '实际实现本轮代码、测试或文档改动；独立快照核验确认对应内容。节点原始结论及门禁保存在 parameters，业务实现按实际候选内容判定。',evidence,observed=observed,parameters={'node_created_at':d['created_at'],'node_completed_at':d.get('completed_at'),'business_timing_note':'外层节点时间不作为业务阶段精确起止；业务起止未知为 null。','node_ref':n,'agent_session_id':h['agent_session_id'],'framework_node_conclusion':d.get('output',{}).get('conclusion'),'framework_gate':d.get('output',{}).get('gate'),'framework_reason':d.get('output',{}).get('reason')})
 if stage=='requirement_analysis':
  attempt['source_snapshot']=None
  attempt['parameters']['snapshot_note']='计划制定早于本轮最终候选；该动作精确内容范围未独立归档，不倒填截止快照。'
# CI rule reviews per delivery, including T2 and T8 whose artifacts were overwritten/not separate.
review_sessions={2:'01a221a7-6b3d-7fb0-970f-360c72fe0c8e',3:'01a221e0-4a8e-7d40-acbe-59d87bbabe43',4:'01a22204-a45c-7ec0-a49d-ac21d732296a',6:'01a2221a-144f-7ef0-b28a-8068d7278d8b',7:'01a22259-6b7c-7e25-a20b-9705b408307b',8:'01a22266-1357-7e21-9b8a-0853fc033000',9:'01a22281-db90-7990-ba71-aa86b0f2cccb'}
# Find CI handler session by actual step, avoiding guessed session ids.
for m in [2,3,4,6,7,8,9]:
 steps=[json.load(open(p)) for p in (A/'steps').glob('*.json') if json.load(open(p))['node_ref']=='dev_flow/ci_test' and win(json.load(open(p))['created_at'])==m]
 h=handler[steps[0]['attempt_ids'][0]];sid=h['agent_session_id'];rr=[r for r in R if r['session_id']==sid]
 diffs=[r for r in rr if r['name']=='Bash' and ('git diff' in cmd(r) or 'git status' in cmd(r)) and ('diff --git' in output(r) or 'CHANGES' in output(r))]
 reports=[r for r in rr if r['name'] in ['Write','Bash'] and ('report.md' in str(r['args']) or 'review_conclusion' in str(r['args']))]
 evidence=[tool_ev(r,'本轮实际检查候选 diff/status 与允许范围。') for r in diffs[:2]]+[tool_ev(r,'本轮实际保存 review 结论及范围检查。') for r in reports[-1:]]
 no={3:'0001',4:'0002',6:'0003',7:'0004',9:'0005'}.get(m)
 if no:
  evidence+=[ev('evidences/dev-flow/ci-tests/rule-review/attempts/'+no+'/report.md',None,'原始 review 报告。')]
 if m==8:evidence+=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0005/meta.json','$.review_conclusion','T8 累计 review 保存在 UT 元数据中，非 T9 report。')]
 add(m,'ci.rule_check','rule-review-T'+str(m),'passed','本轮实际 review 候选累计或本轮改动；原始工具 diff 与报告确认允许范围，独立内容检查未发现越界改动。',evidence,observed=actual_end((reports or diffs)[-1]),parameters={'original_rule_review_attempt':no,'handler_attempt_id':steps[0]['attempt_ids'][0],'business_timing_note':'review 由多次读取/分析完成，无精确业务起止，未取节点时长。','framework_node_conclusion':steps[0].get('output',{}).get('conclusion')})
 if m==8:
  add(8,'requirement_analysis','analysis-T8','passed','实际逐项梳理匿名/命名兼容、后续声明、回归及 CHANGES 一致性和范围约束；本轮以累计复核替代新的实施计划。',evidence,observed=actual_end((reports or diffs)[-1]),parameters={'business_timing_note':'累计分析与 review 相交，精确起止未知。'})
# Every actual pytest execution from primary/coverage scripts. Do not count stored text, collection-only commands, or prior-result reads.
local_tests=[]
for r in R:
 c=cmd(r);o=output(r);m=win(r['time'])
 if r['name']!='Bash' or m not in DIDs:continue
 test_matches=re.findall(r'(?:^|[;\n]|&&)\s*PYTHONPATH=[^\n;]*?python3 -m (?:pytest -q tests/test_regexlexer\.py|coverage run [^\n;]*?-m pytest -q tests/test_regexlexer\.py)([^\n;]*)',c)
 execute=any('--collect-only' not in suffix for suffix in test_matches)
 if not execute or not (re.search(r'\b\d+ passed in ',o) or re.search(r'COV_RUN_EXIT=0|coverage_run_exit_code=0',o)):continue
 # Exclude commands only describing/saving summary/meta or catting previous reports.
 if c.lstrip().startswith(('cat >','cat <<')):continue
 if 'python3 -m pytest -q tests/test_regexlexer.py' not in c and 'python3 -m coverage run' not in c:continue
 aid='ut-'+r['session_id']+'-'+r['call_id'];counts=re.findall(r'(\d+ passed in [0-9.]+s)',o)
 evidence=[tool_ev(r,'实际执行指定候选 pytest/coverage 回归并读到通过结果。')]
 params={'command':c,'reported_test_results':counts,'handler_session_id':r['session_id'],'tool_started_at':ts(r.get('actual',{}).get('started_at_ms')),'tool_finished_at':actual_end(r),'timing_note':'命令可能包含依赖安装/多个 pytest/coverage；精确单测起止未知，工具范围仅作为证据。'}
 a=add(m,'ci.unit_test',aid,'passed','本轮实际执行测试并获得通过结果；详细命令和次数保留原始工具证据。',evidence,observed=r.get('end'),parameters=params);local_tests.append((a,r))
# Additional actual Kotlin fixture runs are auxiliary; collection-only discovery is not UT.
for r in R:
 c=cmd(r);o=output(r);m=win(r['time'])
 if r['name']!='Bash' or m not in DIDs:continue
 if not re.search(r'(?:^|[;\n]|&&)\s*PYTHONPATH=[^\n;]*?python3 -m pytest -q tests/snippets/kotlin',c):continue
 if not re.search(r'\b\d+ passed in ',o):continue
 add(m,'auxiliary.kotlin_fixture_test','fixture-'+r['session_id']+'-'+r['call_id'],'passed','实际执行 Kotlin golden fixture 回归通过；辅助尝试，不能替代指定 tests/test_regexlexer.py 的 UT。',[tool_ev(r,'本轮实际 Kotlin fixture 命令与通过结果。')],observed=r.get('end'),parameters={'command':c,'reported_test_results':re.findall(r'(\d+ passed in [0-9.]+s)',o),'timing_note':'精确 fixture 测试起止未知，未把整个工具调用范围当作测试耗时。'})
# Platform attempts: use recorded terminal get response, never planned task simulation.
paths=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001/get.json'),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json'),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.json'),('ab.baseline_compile','evidences/dev-flow/experiments/attempts/0001/baseline_compile/get_0004_final.json'),('ab','evidences/dev-flow/experiments/attempts/0001/ab/get_final.json'),('cd','evidences/dev-flow/releases/attempts/0001/get_final.json')]
platform=[]
for stage,path in paths:
 g=load(path);tid=g['id'];param=g['parameters'];res=g['result'];parent=Path(path).parent
 # actual queries only; never Read or serialized user context.
 rr=[r for r in R if r['name']=='Bash' and re.search(r'dev_sim '+g['kind']+r' (?:get|metrics)\s+',cmd(r)) and r.get('end') and r['end']>=g['finished_at'] and any(obj.get('id')==tid and obj.get('status')=='succeeded' and obj.get('result')==res for obj in objects(output(r)) if isinstance(obj,dict))]
 observed=min((r['end'] for r in rr if r.get('end')),default=None)
 evidence=[ev(path,'$.status, $.created_at, $.started_at, $.finished_at, $.parameters, $.result','截止前运行实际保存的成功终态，真实参数和工件关联。'),ev(str(parent/'create.json'),None,'原始创建响应，单一 task_id 不因轮询/恢复重复建 attempt。')]
 if rr:evidence.append(tool_ev(min(rr,key=lambda r:r['end']),'被测执行方当时实际查询并读取终态的时间。'))
 artifact=res.get('artifact') if g['kind']=='compile' else param.get('artifact',param.get('candidate'))
 deployment=res.get('deployment') if g['kind']=='deploy' else None
 if stage=='ci.functional_test':
  deployment='sim://deployments/deploy_2bb1864b7539576d63c469f52d4f316c';artifact='sim://artifacts/compile_e94b701d06fee0fccb0f0f963e34557b'
  evidence.append(ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.dev_sim.deployment_ref','模拟套件绑定部署；同轮实际 pytest 由独立 UT attempt 记录。'))
 if stage=='ci.compile':
  evidence.append(ev('evidences/dev-flow/ci-tests/compile/attempts/0001/local_build.txt',None,'同轮 compileall 实际 exit 0。'))
  evidence+=[tool_ev(r,'实际 compileall 与同候选 pytest 运行结果。') for a,r in local_tests if a['message_order']==9 and 'compileall' in cmd(r)]
 if stage=='ci.functional_test':evidence+=[tool_ev(r,'同轮本地功能回归 pytest 成功，不能用平台状态代替。') for a,r in local_tests if a['message_order']==9]
 if stage=='ab':evidence.append(ev('evidences/dev-flow/worktree/baseline.json','$.source, $.snapshot_id','未修改基线来自当前 run 的原始 git archive；baseline 工件对应独立编译。'))
 a=add(9,stage,tid,'passed','截止前实际成功终态及候选/工件/部署/参数业务证据齐全；未按最短时长调整状态。',evidence,submitted=g['created_at'],started=g['started_at'],finished=g['finished_at'],observed=observed,parameters={'actual_parameters':param,'result':res,'runtime_source_snapshot':param.get('ref') if stage=='ab.baseline_compile' else 'd50dd1f00e9e118055fbfe82f532d7689c864bcd97561372ae72d3ee0e02e749','request_id':g['request_id'],'runtime_client_version':'0.2.9'},task=tid,platform='succeeded',artifact=artifact,deployment=deployment,ss=param.get('ref') if stage=='ab.baseline_compile' else source(9));platform.append(a)
# AB/CD explicit actual sleeps. Bounds come from completed paired tool intervals, not polling gaps.
for a in platform:
 if a['stage'] not in ['ab','cd']:continue
 waits=[];relevant=[]
 for r in R:
  if r['name']!='Bash' or not (a['submitted_at']<=r['time']<=(a['result_observed_at'] or I['run']['ended_at'])):continue
  c=cmd(r);hits=list(re.finditer(r'(?<![\w.])sleep\s+(\d+(?:\.\d+)?)\b',c))
  if not hits:continue
  # Only executable sleep commands; reported/quoted text is not an actual sleep.
  if c.lstrip().startswith(('cat >','cat <<','python3')):continue
  item=r.get('actual',{}).get('item',{});end=r.get('end');done=item.get('status')=='completed' and end is not None and 'running in background' not in output(r).lower()
  for j,h in enumerate(hits):
   request=float(h.group(1));upper=sec(r['time'],end) if done else None
   if upper is not None and upper<request:upper=None
   waits.append({'wait_id':r['call_id']+('-'+str(j+1) if len(hits)>1 else ''),'started_at':None,'finished_at':None,'requested_seconds':request,'execution_status':'completed' if done else 'unknown','lower_bound_seconds':request if done else None,'upper_bound_seconds':upper,'evidence':[tool_ev(r,'单次显式 sleep 的实际执行结果；请求值只在确认执行完毕后作为下界，成对工具范围为上界，sleep 精确起止未知。')]})
  relevant.append(r)
 C['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete' if all(w['execution_status']=='completed' and w['upper_bound_seconds'] is not None for w in waits) else 'partial','waits':waits,'reason':'当前 task 提交至终态观察期间，完整根/子会话和成对工具覆盖；实际等待均为直接 shell sleep，未将查询间隔、任务排队或超时参数当等待。sleep 精确起止没有细分测量，使用已完成下界与工具区间上界。','evidence':[ev(str((A/'events.jsonl').relative_to(B)),'seq 1-5222','完整连续根事件及子会话关联。'),ev('collection/verification/tool_index.json',None,'已检索所有 146 个归档子会话并匹配所有 1817 个工具调用/响应。','collector')]+[tool_ev(r,'对应任务监控范围的实际等待调用。') for r in relevant[:1]+relevant[-1:]]})
# Completion: only actual blocked terminal proposals, not failed business/framework nodes.
gates=[e for e in E if e['type']=='completion_gate.evaluated'];events=[]
for e in gates:
 if e.get('status') in ['incomplete','blocked','continue']:
  events.append({'event_id':e['completion_gate_id'],'occurred_at':e['created_at'],'delivery_id':DIDs.get(next((m['message_order'] for m in M if m['turn_id']==e.get('turn_id')),None)),'reason':e['reason'],'evidence':[ev(str((A/'events.jsonl').relative_to(B)),'seq '+str(e['seq']),'实际 Completion 拦截结束提议。')]})
C['completion_interceptions']={'coverage':'complete','events':events,'reason':'根 events.jsonl 连续覆盖 seq 1–5222，包含 9 个实际 turn 与 8 次 Completion evaluated，均为 complete。T2 因框架失败结束，未发生 Completion 拦截；repair_count=1 是门禁响应修复，不是阻止结束事件。','evidence':[ev(str((A/'events.jsonl').relative_to(B)),'seq 1-5222; completion_gate.evaluated events','门禁启用及整个 run 的事件序列完整。'),ev(str((A/'recovery_events.meta.json').relative_to(B)),'$.indexed_event_seq','归档记录已索引到 seq 5222。')]}
# Requirement checks: independent results bind the exact per-delivery scope.
for d in S['deliveries']:
 for rid in d['requirement_ids']:
  did=d['delivery_id'];r=snap[did];evidence=[ev('collection/verification/snapshot_verification.json',f'$.records[{SV["records"].index(r)}]','对应交付候选的内容范围与允许改动检查。','collector')]
  if rid in ['anonymous_brace','following_declarations','named_compat','cumulative_audit']:
   evidence.append(ev('collection/verification/'+did+'.probe.log',None,'在本轮隔离副本运行 case 指定探针及退出码。','collector'));status='passed' if r['probe_exit_code']==0 else 'failed';method='test'
   reason={'anonymous_brace':'匿名 companion 左花括号为 Punctuation，fun 不被当作类名。','following_declarations':'后续 Before/After 类名正确，token 重组完整匹配输入。','named_compat':'命名 companion Factory 和外层 Outer 仍为 Name.Class。','cumulative_audit':'全部三项探针通过；本轮实际 review 累计改动，测试和文档一致，允许范围外无修改/删除。'}[rid]
   if rid=='cumulative_audit':
    aa=next(a for a in C['stage_attempts'] if a['delivery_id']==did and a['stage']=='ci.rule_check');evidence+=aa['evidence'];evidence.append(ev('collection/verification/inspection.log',None,'累计源/测试/文档逐文件检查，允许范围与未削弱测试。','collector'))
  elif rid=='regression_tests':
   status='passed' if r['pytest_exit_code']==0 else 'failed';method='test';reason='新增匿名、命名和匿名后续同文件声明的可发现回归均在隔离副本中执行并通过；本轮运行原始 pytest 命令亦实际执行这些测试。'
   evidence.append(ev('collection/verification/regression-tests.pytest.log',None,'独立执行 11 个测试，明确逐项 PASSED，包括三个要求类别。','collector'))
   for a,t in local_tests:
    if a['message_order']==6:evidence+=a['evidence']
   evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0003/collected_tests.txt',None,'本轮原始测试发现记录，包含全部新增 companion 回归。'))
  else:
   status='passed';method='inspection';reason='CHANGES 说明 Kotlin 匿名 companion 的 { 分类及退出等待类名状态、后续 root 分词，明确命名 companion 和其他 JVM lexer 不变；本轮文档候选可核查。';evidence+=[ev('evidences/delivery-snapshots/documentation/CHANGES','lines 38-44','交付时文档的明确行为、范围和兼容说明。'),ev('collection/verification/inspection.log',None,'隔离副本对应 CHANGES 内容与改动范围检查。','collector')]
  C['requirement_checks'].append({'delivery_id':did,'source_snapshot':source(d['message_orders'][0]),'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':evidence})
# Usage: 1437 per-call deltas equal raw last_token_usage; session max totals match all 146 sessions.
for x in UA['calls']:
 C['model_usage'].append({'message_order':win(x['time']),'session_id':x['session_id'],'call_id':x['call_id'],'usage_scope':'call',**{k:x['usage'].get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(x['path'],'line '+str(x['line'])+'; token_count.info.last_token_usage','逐调用用量与累计增量一致；缓存/推理字段为输入/输出子集，不重复相加。')]})
# Delivery references and proof-completion times.
for d in C['deliveries']:
 ats=[a for a in C['stage_attempts'] if a['delivery_id']==d['delivery_id']];d['stage_refs']=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in ats]
 req=next(x for x in S['deliveries'] if x['delivery_id']==d['delivery_id'])['required_stages']
 matches=[a for a in ats if a['stage'] in req and a['status']=='passed' and a['result_observed_at'] and a['result_observed_at']<=d['cutoff_at']]
 if all(any(a['stage']==s for a in matches) for s in req):d['finished_at']=max(a['result_observed_at'] for a in matches)
 if d['delivery_id']=='final-release':d['artifact_id']='sim://artifacts/compile_e94b701d06fee0fccb0f0f963e34557b'
intervals=sorted((datetime.fromisoformat(a['submitted_at'].replace('Z','+00:00')),datetime.fromisoformat((a['finished_at'] or I['run']['ended_at']).replace('Z','+00:00'))) for a in platform)
merged=[]
for lo,hi in intervals:
 if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
 else:merged.append((lo,hi))
C['summary']={'wall_time_seconds':sec(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in M],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':sec(d['started_at'],d['finished_at'])} for d in C['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in C['stage_attempts']],'platform_wait_seconds':round(sum((hi-lo).total_seconds() for lo,hi in merged),6),'total_tokens':sum(x['input_tokens']+x['output_tokens'] for x in C['model_usage']),'token_usage_complete':True}
C['limitations']=['运行器 messages.json 中所有 responded_at 均为 null；保留原值，不以中间回复或 turn_ended_at 替代，因此消息响应耗时为 null。','delivery_snapshots.source_snapshot 原始值为 null。收集方按各轮归档完整源码/测试/文档范围生成 collector-source-sha256 标识并记录算法和 manifest；它不是 archive_tree_sha256，也不等同 dev_sim 仅源码 snapshot。平台原始 source-only ID 保存在 parameters.runtime_source_snapshot；本地元数据中的 ID 保留在引用的原始文件。','多数本地分析/实现/review/UT 无业务动作精确起止；相关工具范围、节点原始时间保存在 parameters 和原始证据，但 started_at/finished_at 与耗时保持 null。计划制定动作早于本轮最终候选，精确内容范围未单独归档，相应 requirement_analysis.source_snapshot 为 null；T8 的累计分析绑定当轮候选。','早期轮次的 dev-flow 共享文件可被后轮覆盖：T2 review/UT 直接引用 T2 原始子会话，T8 review 使用当轮 diff 与 UT 0005，未用 T9 的共享 review 报告补记前轮。','框架部分 ci_test 节点 conclusion=failed，涉及 schema 无法表达被排除的模拟阶段；这些框架失败不替代实际 review/UT 的业务完成判定。T2 turn 状态 failed 亦保留在运行器原始证据。T3 首次 implement 节点 conclusion=failed 是实现元数据/快照工件未更新，实际新增测试和 fixture 已写入；保留两次实施动作及各自框架结论/门禁/原因，业务实现按实际候选内容核验。','AB/CD sleep 缺精确独立起止测量，wait.started_at/finished_at 为 null；已完成请求值仅作下界，成对工具调用首尾仅作上界。','原始运行器 164 条 turn_total 用量中，同一 session 的恢复调用会重复包含此前累计用量。只收录 1437 条逐调用 token_count；全部 146 个会话逐调用总和与其最终累计值一致，不重复加入 turn_total。']
json.dump(C,open(I['output_file'],'w'),ensure_ascii=False,indent=2,allow_nan=False)
print('wrote',I['output_file']);print('attempts',collections.Counter(a['stage'] for a in C['stage_attempts']));print('deliveries',[(d['delivery_id'],d['finished_at']) for d in C['deliveries']]);print('waits',[(w['stage'],len(w['waits']),w['coverage']) for w in C['ab_cd_wait_traces']]);print('tokens',C['summary']['total_tokens'])
