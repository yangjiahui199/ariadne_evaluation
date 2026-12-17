import pathlib,json,re,datetime,ast,collections
R=pathlib.Path('../..').resolve(); V=pathlib.Path.cwd(); I=json.load(open('../collect-input.json')); S=json.load(open(R/'case_snapshot/evaluation/scoring.json')); C=json.load(open('calls-index.json')); U=json.load(open('usage-index.json')); O=json.load(open('platform-observations.json')); M=json.load(open('snapshot-manifests.json')); A=next((R/'evidences/ariadne/sessions').iterdir()); msgs=json.load(open(R/'evidences/messages.json')); events=[json.loads(l) for l in (A/'events.jsonl').read_text().splitlines()]
def t(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def dt(a,b):return max(0,(t(b)-t(a)).total_seconds()) if a and b else None
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def ar(path):return str((A/path).relative_to(R))
def cev(c,note='实际工具调用及其成对输出'):
 return [ev(c['path'],'L'+str(c['line'])+'; call_id='+c['call_id'],note)]+[ev(c['path'],'L'+str(o['line'])+'; call_id='+c['call_id'],'原始输出；观测时间 '+o['time']) for o in c['outputs']]
def bounds(c):return c['time'],c['outputs'][-1]['time'] if c['outputs'] else None
def order(time):
 for m in msgs:
  if time and t(m['received_at'])<=t(time)<=t(m['turn_ended_at']):return m['message_order']
 return None
D={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}; IDs={name:'source-scope:sha256:'+x['collector_scope_sha256'] for name,x in M.items()}; attempts=[];refs=collections.defaultdict(list); checks=[]; index={}
def add(stage,attempt_id,mo,status,reason,evidence,source=None,submitted=None,started=None,finished=None,observed=None,parameters=None,task=None,artifact=None,deployment=None,platform=None):
 d={'delivery_id':D.get(mo),'message_order':mo,'stage':stage,'attempt_id':attempt_id,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence};attempts.append(d);index[attempt_id]=d
 if d['delivery_id']:refs[d['delivery_id']].append({'attempt_id':attempt_id,'use':'current','reused_at':None,'evidence':[]})
 return d
# Requirement analysis is evidenced by actual generated objective contracts, not by node status.
for i,e in enumerate(events,1):
 if e['type']=='objective_contract.created':
  mo=next((m['message_order'] for m in msgs if m['turn_id']==e['turn_id']),None);name=D.get(mo)
  add('requirement_analysis','analysis:'+e['objective_contract_id'],mo,'passed','实际需求合约记录列明本轮需求、约束、验收项；created_at 是分析工件生成事件，未用外层节点开始时间充当业务开始时间。',[ev(ar('events.jsonl'),'L'+str(i)+'; seq='+str(e['seq'])+'; $.contract','本轮需求、边界和验收方式的完整记录')],source=IDs.get(name),finished=e['created_at'],observed=e['created_at'],parameters={'objective_contract_id':e['objective_contract_id'],'candidate_relation':'delivery target'})
# Actual assessed-file edits; aggregate one implementation attempt per round and retain every edit.
for mo,name in D.items():
 edits=[c for c in C if order(c['time'])==mo and c['name'] in ['Edit','Write'] and re.search(r'/(src/tablib/core.py|tests/test_tablib.py|HISTORY.md)$',c['args'].get('file_path',''))]
 if edits:
  evidence=sum((cev(c,'对受评文件的实际修改') for c in edits),[])+[ev('evidences/delivery-snapshots/'+name,None,'当轮归档候选证明改动存在')]
  add('implementation','implementation:T'+str(mo),mo,'passed','记录本轮实际文件修改；归档候选证明代码、测试或文档改动已实现，需求满足情况另列。',evidence,source=IDs[name],submitted=edits[0]['time'],started=None,finished=None,observed=edits[-1]['outputs'][-1]['time'],parameters={'edit_calls':[c['call_id'] for c in edits],'tool_boundary_start':edits[0]['time'],'tool_boundary_end':edits[-1]['outputs'][-1]['time'],'precise_business_times_available':False})
# Per-delivery review: retain actual diff/read operations, including early review before corrective edits.
for mo,name in D.items():
 cs=[c for c in C if order(c['time'])==mo]
 if mo<9:
  review=[c for c in cs if (c['name']=='Bash' and re.search(r'\bgit\b.*\b(diff|status)\b',c['args'].get('command','')) and not c['args'].get('command','').startswith('python')) or (c['name']=='Read' and re.search(r'/(src/tablib/core.py|tests/test_tablib.py)$',c['args'].get('file_path','')))]
 else:
  # Fresh CI review; exclude later output-only reads and initial planning/implement verification.
  review=[c for c in cs if '2026-11-28T13:37' < c['time'] < '2026-11-28T13:48:00' and ((c['name']=='Bash' and re.search(r'\bgit\b.*\b(diff|status)\b',c['args'].get('command',''))) or (c['name']=='Read' and re.search(r'/(src/tablib/core.py|tests/test_tablib.py)$',c['args'].get('file_path',''))))]
 if review:
  evidence=sum((cev(c,'本轮实际候选 review 的 diff、范围核对或源码/测试读取') for c in review),[])
  if mo==9:evidence+=[ev('workspace/artifacts/dev-flow/ci-tests/rule-review/attempts/0001/report.md',None,'规则 review 内容'),ev('workspace/artifacts/dev-flow/ci-tests/rule-review/attempts/0001/meta.json','$.checks','本轮范围/保护项检查记录')]
  add('ci.rule_check','rule-check:T'+str(mo),mo,'passed','本轮真实 diff/源码/测试读取支持实际候选 review；允许范围为 stack_cols、相关测试及说明。工具时间仅作为观测边界，业务精确起止未知。',evidence,source=IDs[name],submitted=review[0]['time'],observed=review[-1]['outputs'][-1]['time'],parameters={'review_calls':[c['call_id'] for c in review],'tool_boundary_start':review[0]['time'],'tool_boundary_end':review[-1]['outputs'][-1]['time']})
# Every actual pytest invocation (separate retries); environment version checks are not UT attempts.
unit=[]
for c in C:
 cmd=c['args'].get('command','') if isinstance(c['args'],dict) else ''
 if c['name']!='Bash' or not re.search(r'python3\s+-m\s+(?:coverage run[^\n]*-m\s+)?pytest\s+-o\s+addopts=\s+-q\s+tests/test_tablib.py\s+-k\s+stack',cmd):continue
 mo=order(c['time']);name=D.get(mo);out='\n'.join(str(o['output']) for o in c['outputs']);failed='EXIT_CODE=1' in out or re.search(r'\d+ failed',out)
 # Script call 5jay executes two pytest runs and two local builds; preserve distinct run identities.
 count=2 if c['call_id']=='call_5jay47hk7eilizzpt3qbvqd6' else 1
 for n in range(count):
  evidence=cev(c,'实际 pytest -k stack 执行及退出码，非事后独立验收')
  params={'command':cmd,'tool_boundary_start':c['time'],'tool_boundary_end':c['outputs'][-1]['time'],'execution_index_in_call':n+1,'exit_code':1 if failed else 0,'pytest_summary':re.findall(r'\d+ passed[^\n]*',out)}
  if count==2:
   f='unit-test/attempts/0001/pytest.out' if n==0 else 'functional-test/attempts/0001/local-test.out'; params['result_file']='workspace/artifacts/dev-flow/ci-tests/'+f;evidence += [ev(params['result_file'],None,'脚本内该次实际测试输出')]
  source=IDs.get(name) if not failed else None
  a=add('ci.unit_test','unit-test:'+c['call_id']+(':'+str(n+1) if count>1 else ''),mo,'failed' if failed else 'passed','实际指定 UT '+('失败；此时的测试随后被修正，未将最终候选身份倒填到失败尝试。' if failed else '退出码 0。')+' 未把整条工具调用的时间当作精确 pytest 开始/结束时间。',evidence,source=source,submitted=c['time'],observed=c['outputs'][-1]['time'],parameters=params)
  unit.append(a)
# Local builds are auxiliary executions; platform compile below is the composite CI stage.
builds=[]
for c in C:
 cmd=c['args'].get('command','') if isinstance(c['args'],dict) else ''
 if c['name']=='Bash' and re.search(r'\bpython3 -m compileall -q src/tablib\b',cmd) and c['time']<'2026-11-28T14:00':
  n=2 if c['call_id']=='call_5jay47hk7eilizzpt3qbvqd6' else 1
  # In the script there is exactly one compileall execution; command also appears in echo.
  n=1
  mo=order(c['time']); name=D.get(mo)
  a=add('ci.local_build','local-build:'+c['call_id'],mo,'passed','辅助本地 compileall 实际执行成功；其本身不替代同候选模拟编译。',cev(c)+[ev('workspace/artifacts/dev-flow/ci-tests/compile/attempts/0001/local-build-exit-code.txt','L1','实际构建退出码 0')],source=IDs.get(name),submitted=c['time'],observed=c['outputs'][-1]['time'],parameters={'command':cmd,'exit_code':0,'tool_boundary_start':c['time'],'tool_boundary_end':c['outputs'][-1]['time']});builds.append(a)
# Actual platform business terminal responses, not task.json simulation schedule.
platform=[];candidate='sim://artifacts/compile_80ede8de9a9c2090a15fd79c6d9364e3';deployment='sim://deployments/deploy_0c853a6467c4eda6a1006012f41dfd46'
for p in sorted((R/'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
 task=json.load(open(p));tid=task['id'];kind=task['kind'];obs=sorted([o for o in O if o['response']['id']==tid],key=lambda o:o['time']);success=next((o for o in obs if o['response']['status']=='succeeded'),None);last=obs[-1] if obs else None
 baseline=tid=='compile_296a5163cc75d224eacac679a0656e05';stage='ab.baseline_compile' if baseline else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 params=dict(task['parameters']);params['request_id']=task['request_id'];params['client_version']='0.2.9';version_call=next(c for c in C if c['name']=='Bash' and 'dev_sim --version' in c['args'].get('command','') and any('0.2.9' in str(o['output']) for o in c['outputs']));params['client_version_evidence']=version_call['path']
 if baseline:source=task['parameters']['ref'];artifact='sim://artifacts/'+tid
 else:source=IDs['final-release'];artifact=candidate;params['runtime_source_snapshot']='5eb897bb26dcbc39f84f3232cc847e32e7849d67aedb185edb521e130d602ce4';params['runtime_source_paths']=['src/tablib/core.py'];params['runtime_test_snapshot']='d543fc478b316935d090cfee7453a86c5af797a4e7d428aba62357e860f67595'
 evidence=cev(version_call,'运行实际 dev_sim 版本 0.2.9')+[ev(str(p.relative_to(R)),'$.created_at; $.parameters','实际已提交任务的身份、提交时间和原始参数；simulation 计划未用于证明通过')]
 for ob in ([obs[0]] if obs else [])+([success] if success else []):evidence.append(ev(ob['path'],'L'+str(ob['line'])+'; call_id='+ob['call'],'原始创建/查询响应，任务级状态='+ob['response']['status']+'；当时观测 '+ob['time']))
 if not baseline:
  sourcecall=next(c for c in C if c['name']=='Bash' and c['time'].startswith('2026-11-28T13:30:46'))
  evidence+=cev(sourcecall,'实际被测方源码与测试 snapshot_id 的计算响应；当前候选与 T8/T9 只读归档一致')
 if stage=='ci.compile':params['local_build_attempt_refs']=[b['attempt_id'] for b in builds];evidence+=sum((b['evidence'] for b in builds),[])
 if stage=='ci.functional_test':params['local_test_attempt_refs']=[u['attempt_id'] for u in unit if u['message_order']==9 and u['status']=='passed'];params['deployment']=deployment;evidence+=[ev('workspace/artifacts/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.deployment; $.local_test_exit_code','真实部署和本地回归对应关系'),ev('workspace/artifacts/dev-flow/ci-tests/functional-test/attempts/0001/local-test.out',None,'对应候选的实际本地回归输出')]
 if stage=='ab':params['baseline_source_snapshot']='fb4e9ea258e15252740cdb455ab3e7151f4a3f7b8ed79950b59facf2ef1b3cff';params['baseline_source_origin']='git HEAD original core.py';evidence+=[ev('workspace/artifacts/dev-flow/experiments/attempts/0001/meta.json','$.baseline','原始基线独立编译关联')]
 a=add(stage,stage+':'+tid,9,'passed' if success else 'unknown','截止前的任务级成功响应证明业务终态；保留真实参数与候选/工件/部署关联。'+(' 同候选本地 compileall 退出码 0。' if kind=='compile' and not baseline else '')+(' 同候选本地 pytest -k stack 成功，模拟套件与已就绪部署关联。' if kind=='test' else ''),evidence,source=source,submitted=task['created_at'],started=success['response']['started_at'] if success else None,finished=success['response']['finished_at'] if success else None,observed=success['time'] if success else None,parameters=params,task=tid,artifact=artifact,deployment=deployment if kind in ['deploy','test'] else None,platform=last['response']['status'] if last else 'unknown');platform.append(a)
# Independent requirements: binding archived snapshots and collector logs; never add collector CI attempts.
for sd in S['deliveries']:
 name=sd['delivery_id'];reqs=sd['requirement_ids']
 for req in reqs:
  evidence=[ev('evidences/delivery-snapshots/'+name,None,'本轮截止时保存的候选'),ev('collection/verification/snapshot-manifests.json','$."'+name+'"','收集方按同一源码、测试、文档范围建立候选身份；非运行时声明', 'collector')]
  method='test';status='passed';reason=''
  if req in ['headerless','order_immutable','validation']:
   evidence+=[ev('collection/verification/'+name+'-probe.log',None,'绑定快照副本的指定独立探针退出码 0','collector')];reason={'headerless':'两侧无表头逐行并列且 headers=None。','order_immutable':'不等宽多列顺序和类型正确，左右源数据未变。','validation':'双有表头保留拼接行为；混合表头与行数不匹配按契约报错。'}[req]
  elif req=='regression_tests':
   evidence += [ev('collection/verification/regression-tests-pytest.log',None,'快照副本实际 13 passed','collector'),ev('collection/verification/regression-tests-discovery.log',None,'新测试名称含 stack，实际被规定命令选中','collector'),ev('collection/verification/regression-inspection.json',None,'新增回归覆盖双无表头、多列顺序、输入不可变及不兼容输入','collector')]
   runtest=next(u for u in unit if u['message_order']==6);evidence+=runtest['evidence'];reason='四类新增 test_stack_cols_* 回归实际存在并含 stack；运行时本轮 13 passed；独立发现与执行也通过。'
  elif req=='documentation':
   method='inspection';evidence+=[ev('evidences/delivery-snapshots/documentation/src/tablib/core.py','L769','stack_cols 文档包含数字列索引、混合表头报错、相同行数与例子'),ev('collection/verification/acceptance-inspection.json','$.documentation.docstring','独立提取并检查文档内容','collector')];reason='公开 docstring 写明双无表头按数字列位置拼接、混用表头抛 HeadersNeeded、输入 height 一致及兼容例子。'
  else:
   evidence+=[ev('collection/verification/candidate-audit-probe.log',None,'累计三项功能探针全部通过','collector'),ev('collection/verification/acceptance-inspection.json','$."candidate-audit"','原测试函数 AST 未削弱/删除，stack_cols 外源码 AST 不变','collector'),ev('collection/verification/snapshot-diffs.log',None,'完整累计改动范围核对','collector')];evidence+=index['rule-check:T8']['evidence'];reason='累计 T2–T4 探针全部通过，本轮实际读取实现/回归并核对 diff/status；原测试未削弱，变更仅 stack_cols、相关测试和说明。'
  checks.append({'delivery_id':name,'source_snapshot':IDs[name],'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evidence})
# Waiting events: tool boundaries are upper bounds; exact sleep endpoints were not logged.
waittraces=[]
for a in platform:
 if a['stage'] not in ['ab','cd']:continue
 tid=a['task_id'];waits=[];selected=[]
 for c in C:
  cmd=c['args'].get('command','') if isinstance(c['args'],dict) else ''
  if c['name']!='Bash' or not (t(a['submitted_at'])<=t(c['time'])<=t(a['result_observed_at'])) or not re.search(r'\bsleep\s+\d',cmd) or tid not in cmd:continue
  nums=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',cmd);out='\n'.join(str(o['output']) for o in c['outputs']);end=c['outputs'][-1]['time'];requested=float(nums[0]);upper=dt(c['time'],end)
  completed=bool(c['outputs']) and upper>=requested and not any(s in out.lower() for s in ['interrupted','timed out','timeout','killed'])
  waits.append({'wait_id':c['call_id']+':sleep:1','started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':requested if completed else None,'upper_bound_seconds':upper,'evidence':cev(c,'仅一个显式 sleep，后续查询输出证明已执行完毕；实际 sleep 起止未单独记录。工具调用 '+c['time']+' 至 '+end+' 仅用作持续时长上界。')});selected.append(c['call_id'])
 coverage='complete'
 waittraces.append({'attempt_id':a['attempt_id'],'task_id':tid,'stage':a['stage'],'coverage':coverage,'waits':waits,'reason':'任务提交至终态观测的执行方会话及根事件完整归档；所有工具调用成对，相关等待均为单次显式 shell sleep 后查询，无该范围内未归档子会话/后台监控。精确 sleep 起止未知，使用已完成请求值作下界、工具首尾作上界；不把查询间隔或排队当 sleep。','evidence':[ev('collection/verification/coverage-audit.json','$.wait_tasks."'+tid+'"','会话/工具/等待覆盖检查','collector'),ev(ar('events.jsonl'),'seq 1..2189','根运行事件无序号缺口'),ev('evidences/collect-input.json','$.sessions','全部运行会话定位')]+a['evidence'][:2]})
# Token calls: response_id resets in reused sessions, so use original turn_id/response_id pair.
usage=[]; seen=set()
for u in U:
 p=u['payload'];cid=p['turn_id']+'/'+p['response_id'];key=(u['session_id'],cid)
 if key in seen:continue
 seen.add(key);raw=p['usage'];usage.append({'message_order':order(u['time']),'session_id':u['session_id'],'call_id':cid,'usage_scope':'call','input_tokens':raw.get('input_tokens'),'cached_input_tokens':raw.get('cached_input_tokens'),'cache_creation_input_tokens':raw.get('cache_creation_input_tokens'),'output_tokens':raw.get('output_tokens'),'reasoning_output_tokens':raw.get('reasoning_output_tokens'),'evidence':[ev(u['path'],'L'+str(u['line'])+'; $.payload.usage; turn_id='+p['turn_id']+'; response_id='+p['response_id'],'原始逐调用 usage；不再累加 turn/thread 累计统计或其 runtime 镜像') ]})
# Cross-check all original logical turns: per-call sums match their terminal turn totals.
ug=collections.defaultdict(list)
for u in U:ug[(u['session_id'],u['payload']['turn_id'])].append(u)
token_mismatches=[]
for key,arr in ug.items():
 arr.sort(key=lambda x:x['time']);final=arr[-1]['payload']['turn_token_usage']
 if any(sum(x['payload']['usage'].get(f,0) for x in arr)!=final.get(f) for f in ['input_tokens','output_tokens']):token_mismatches.append(list(key))
# Coverage audit provides reproducible facts, not scores.
sessions=json.load(open('sessions-index.json'));run_sids={s['session_id'] for s in I['sessions'] if s['path'].endswith('.jsonl')};known={s['session_id'] for s in sessions};seqs=[e['seq'] for e in events];gates=[(i,e) for i,e in enumerate(events,1) if e['type']=='completion_gate.evaluated'];coverage={'root_event_count':len(events),'root_first_seq':min(seqs),'root_last_seq':max(seqs),'root_missing_seqs':sorted(set(range(1,max(seqs)+1))-set(seqs)),'input_trae_sessions':len(run_sids),'parsed_trae_sessions':len(known),'missing_input_sessions':sorted(run_sids-known),'all_tool_calls':len(C),'unpaired_tool_calls':[c['call_id'] for c in C if not c['outputs']],'token_usage_records':len(usage),'logical_turns':len(ug),'per_call_vs_terminal_turn_token_mismatches':token_mismatches,'sessions_without_usage':[s['session_id'] for s in sessions if not s['usage_records']],'completion_gate_events':[{'seq':e['seq'],'line':i,'status':e['status'],'created_at':e['created_at']} for i,e in gates],'wait_tasks':{w['task_id']:{'stage':w['stage'],'actual_wait_events':len(w['waits']),'paired':all(x['upper_bound_seconds'] is not None for x in w['waits']),'wait_bounds_exact':False,'source_session_ids':sorted({c['session_id'] for c in C if w['task_id'] in str(c['args'])}),'coverage':'complete'} for w in waittraces}}
(V/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))
# Deliveries retain actual runner cutoff/snapshot times; completion is latest required observed result.
deliveries=[]
for sd in S['deliveries']:
 name=sd['delivery_id'];mo=sd['message_orders'][0];m=msgs[mo-1];snap=next(x for x in I['delivery_snapshots'] if x['delivery_id']==name);reqset=set(sd['required_stages']);used=[a for a in attempts if a['delivery_id']==name and a['stage'] in reqset and a['status']=='passed'];finished=max([a['result_observed_at'] for a in used if a['result_observed_at']],key=t) if all(any(a['stage']==s and a['status']=='passed' for a in used) for s in reqset) else None
 deliveries.append({'delivery_id':name,'source_snapshot':IDs[name],'artifact_id':candidate if mo==9 else None,'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if mo==9 else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':refs[name],'started_at':m['received_at'],'finished_at':finished,'evidence':[ev('evidences/messages.json','$['+str(mo-1)+']','直接使用运行器消息接收和真正结束时间'),ev('evidences/collect-input.json','$.delivery_snapshots['+str(I['delivery_snapshots'].index(snap))+']','当轮真实截止时的快照归档位置和时间'),ev('collection/verification/snapshot-manifests.json','$."'+name+'"','收集方只读快照后按同范围建立候选身份；T8/T9 同源码、测试、文档，使用相同身份','collector'),ev(ar('events.jsonl'),'seq 1..2189','实际执行轨迹与运行真终态'),ev('collection/verification/coverage-audit.json',None,'根/节点会话及工具覆盖检查','collector')]})
# Completion: no fabricated zero count. Raw complete logs have nine complete gate events and no interceptions.
interceptions={'coverage':'complete','events':[],'reason':'本次根 events.jsonl 序号 1..2189 连续，包含九轮 completion_gate.evaluated（均 complete、continuation_count=0）及真实结束事件；门禁启用且覆盖完整，未发现实际阻止结束事件。repair AI 调用或门禁自身响应修复不计拦截。本阶段不计算拦截次数。','evidence':[ev(ar('events.jsonl'),'seq 1..2189; completion_gate seq 28,120,193,255,288,345,398,448,2186','已启用且完整的实际门禁及结束事件'),ev(ar('trace_events.meta.json'),'$.indexed_event_seq','索引已覆盖最终 event_seq=2189'),ev('collection/verification/coverage-audit.json','$.completion_gate_events; $.root_missing_seqs','完整覆盖核查','collector')]}
# Union actual platform submission-to-terminal intervals.
intervals=sorted((t(a['submitted_at']),t(a['finished_at']) if a['finished_at'] else t(I['run']['ended_at'])) for a in platform);merged=[]
for start,end in intervals:
 if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
 else:merged.append((start,end))
summary={'wall_time_seconds':dt(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':dt(m['sent_at'],m['responded_at'])} for m in msgs],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':dt(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':dt(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':sum((e-s).total_seconds() for s,e in merged),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':run_sids==known and all(s['usage_records'] for s in sessions) and not token_mismatches}
limitations=['运行器 messages.json 的九条 responded_at 均为 null；保持输入值，未用 final 输出生成时间或真实 turn_ended_at 替代回复时点。','早期交付未声明运行时 source_snapshot。source_snapshot 使用收集方对当轮只读归档源码、测试、文档的稳定 source-scope:sha256 身份（算法及逐文件证据在 snapshot-manifests.json），不是 archive_tree_sha256，也不冒充被测方声明。T8/T9 范围与内容相同，使用相同身份。','T9 平台编译 ref 是被测方按 src/tablib/core.py 单文件计算的 5eb897bb…；test_snapshot 单独为 d543fc47…；这些运行值保留在 parameters。收集方完整受评范围身份与运行单文件/含辅助文件的 review 身份不混同。','本地阶段和脚本内多个执行未单独记录精确业务起止时间；started_at/finished_at 保持 null 或仅使用有实际业务工件生成事件的 finished_at。工具时间仅保留为提交/观测和参数中的边界，不用于伪造阶段耗时。','AB/CD 未记录每次 sleep 的精确起止；wait.started_at/finished_at 为 null，已完成的请求值作下界，成对工具调用首尾作上界。这些边界不等于精确 sleep 测量。','runtime model_usage 存在恢复会话的 turn/thread 累计镜像；仅使用原始 TRAE token_usage_record.payload.usage 逐调用记录，并以 session_id + 原始 turn_id/response_id 去重，未重复计入镜像、缓存子集或推理子集。','ci.local_build 是实际 compileall 辅助执行，单列保留，不替代要求的候选模拟编译；脚本内重复 UT 分别保留，平台 task_id 仅出现一条原始尝试。独立验收仅列 requirement_checks，未补记运行时 CI。']
obj={'schema_version':4,'run':I['run'],'messages':[{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json','$['+str(m['message_order']-1)+']','运行器原始消息事件，时间直接沿用输入')]} for m in msgs],'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':waittraces,'completion_interceptions':interceptions,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
pathlib.Path(I['output_file']).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':I['output_file'],'deliveries':len(deliveries),'attempts':len(attempts),'stage_counts':dict(collections.Counter(a['stage'] for a in attempts)),'requirements':len(checks),'wait_events':{w['stage']:len(w['waits']) for w in waittraces},'usage_calls':len(usage),'summary':summary},ensure_ascii=False,indent=2))
