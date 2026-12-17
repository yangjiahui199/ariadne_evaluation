import json,pathlib,re,datetime,collections,hashlib
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
I=json.loads((B/'collection/collect-input.json').read_text());RUN=I['run'];D=RUN['case_id']
S=json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
CS=sorted(json.loads((V/'calls.json').read_text()),key=lambda c:c['time'])
ES=json.loads((V/'events.json').read_text());US=json.loads((V/'usage-events.json').read_text())
def read(p):return json.loads((B/p).read_text())
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def seconds(a,z):return round((dt(z)-dt(a)).total_seconds(),6) if a and z else None
def ev(p,loc,note,origin='run'):return dict(path=str(p),locator=loc,origin=origin,note=note)
def ce(c,note):return [ev(c['path'],f"L{c['line']} call_id={c['payload']['call_id']}",note+'：实际调用'),ev(c['path'],f"L{c['output_line']}",note+'：原始工具结果')]
def args(c):
 try:return json.loads(c['payload'].get('arguments','{}'))
 except:return {}
def cmd(c):return args(c).get('command','')
def output(c):
 o=(c.get('output') or {}).get('output','')
 return o if isinstance(o,str) else json.dumps(o,ensure_ascii=False)
def objs(s):
 decoder=json.JSONDecoder();i=0
 while i<len(s):
  j=s.find('{',i)
  if j<0:break
  try:o,n=decoder.raw_decode(s[j:]);i=j+n;yield o
  except (ValueError,TypeError):i=j+1
def call_at(suffix,line):return next(c for c in CS if c['session_id'].startswith(suffix) and c['line']==line)
def base_attempt(stage,aid,source=S):
 return dict(delivery_id=D,message_order=1,stage=stage,attempt_id=aid,source_snapshot=source,artifact_id=None,deployment_id=None,task_id=None,status='unknown',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason='实际动作的精确业务边界未记录。',evidence=[])
A=[]
def local(c,stage,status='passed',reason='',precise=False):
 a=base_attempt(stage,c['payload']['call_id']);a.update(status=status,submitted_at=c['time'],result_observed_at=c['output_time'],parameters={'command':cmd(c),'tool_call_started_at':c['time'],'tool_call_finished_at':c['output_time']},reason=reason or '实际本地命令及退出结果已核验；工具调用包含 shell 包装，精确命令开始/结束边界未知，不将调用范围当作业务精确耗时。',evidence=ce(c,'本地执行证据'))
 if precise:a.update(started_at=c['time'],finished_at=c['output_time'])
 A.append(a);return a
# Requirement analysis uses actual artifacts, not outer node start/end times.
plan=next(c for c in CS if c['payload'].get('name')=='Write' and args(c).get('file_path','').endswith('/requirement-plans/plan.json'))
pa=base_attempt('requirement_analysis','analysis-01',None)
pa.update(status='passed',finished_at=plan['output_time'],result_observed_at=plan['output_time'],parameters={'plan_path':'evidences/dev-flow/requirement-plans/plan.json'},reason='真实计划整理功能、范围、兼容性、首次缓存测试及 CI/AB/CD 参数和验收项；从 plan 写入成功确认业务产物已存在，分析起始时刻未知。',evidence=ce(plan,'需求分析计划写入')+[ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements, $.acceptance, $.delivery','需求、约束与验收映射'),ev(ES[1]['path'],'L2 objective_contract.created','初始需求契约已整理全部功能与交付约束')]);A.append(pa)
edits=[c for c in CS if c['payload'].get('name') in ['Edit','Write'] and args(c).get('file_path','').endswith(('gjson.go','go.mod','README.md','iter_test.go'))]
fmts=[c for c in CS if c['payload'].get('name')=='Bash' and 'gofmt -w' in cmd(c)]
im=base_attempt('implementation','implementation-01')
last=max(edits+fmts,key=lambda c:c['output_time'])
im.update(status='passed',submitted_at=edits[0]['time'],started_at=edits[0]['time'],finished_at=last['output_time'],result_observed_at=last['output_time'],parameters={'test_snapshot':'46cfd159bb1e55883f475a0063d0479164b25afe7a05ba828e6adc704aa15775'},reason='实际源码编辑、回归和文档变更落地；最终交付文件哈希与运行时 manifest 一致。起止为第一项源码编辑至最后一项编辑/格式化工具完成的可观察实现范围。',evidence=ce(edits[0],'首次生产实现修改')+ce(last,'最终代码/文档修改')+[ev('evidences/dev-flow/implementations/source.json','$.source_snapshot, $.ranges','运行时声明的源码快照'),ev('evidences/delivery-snapshots/'+D+'/gjson.go','L319-L352','All/Keys/Values 三项接口实现'),ev('collection/verification/candidate.diff','完整 diff','独立检查原 API 与允许范围', 'collector')]);A.append(im)
# The prepare node executed CLI readiness checks; keep as an auxiliary actual stage.
pc=next(c for c in CS if c['payload'].get('name')=='Bash' and 'dev_sim skill status' in cmd(c) and 'dev_sim --version' in cmd(c))
pr=local(pc,'prepare',reason='实际 dev_sim 版本与已安装技能状态检查成功；辅助阶段不替代业务 CI。');pr['source_snapshot']=None
# Runtime scope review has both actual git diff and protected-file manifest observations.
reviewcall=call_at('01a21d48',235);manifestcall=call_at('01a21d48',210);diffcall=call_at('01a21d48',75)
rule=base_attempt('ci.rule_check','rule-review-01')
rule.update(status='passed',submitted_at=diffcall['time'],finished_at=reviewcall['output_time'],result_observed_at=reviewcall['output_time'],parameters={'review_snapshot':'a856af9ae22e63e87dd34f68b999c28d5c45819f727c79e288279aa6cbfe1bf6','test_snapshot':'46cfd159bb1e55883f475a0063d0479164b25afe7a05ba828e6adc704aa15775'},reason='执行方实际读取 git diff、基线及当前 manifest 并写入通过报告；保护文件哈希和差异均与归档吻合。检查起点采用首项 diff 提交，精确开始未知；finished_at 是检查报告写入完成观测。',evidence=ce(diffcall,'实际变更范围检查')+ce(manifestcall,'含保护路径的运行时 manifest')+ce(reviewcall,'规则检查报告写入')+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.forbidden_check, $.manifest_comparison','真实报告与原始 diff/manifest 相符')]);A.append(rule)
# Keep all actual local test attempts, including earlier implementation validation.
for c in CS:
 if c['payload'].get('name')!='Bash':continue
 z=cmd(c);o=output(c)
 if 'go test' in z and len(z)<1800 and ' -list ' not in z and not ('python' in z or "<<'" in z):
  if re.search(r'go test -count=1 \./\.\.\.',z):
   status='failed' if 'EXIT_CODE=1' in o else 'passed' if re.search(r'(?:TEST_EXIT|FINAL_TEST_EXIT|EXIT_CODE)=0',o) else 'unknown'
   r='缓存路径是保留的普通文件，Go 初始化缓存报 not a directory，退出码 1。' if status=='failed' else ''
   a=local(c,'ci.unit_test',status,r)
   if 'coverage: 95.4%' in o:a['parameters']['statement_coverage_percent']=95.4;a['evidence'] += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage-func.txt','最后一行 total','运行时语句覆盖率 95.4%')]
   if status=='failed':a['evidence'] += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/first-ci-test.json','$.exit_code, $.stderr','首次指定缓存失败报告；时间以原始调用为准')]
  elif re.search(r'go test -count=1 \.',z):local(c,'ci.local_functional_test',reason='实际本地 go test -count=1 . 退出码 0；独立保存本地动作，并在模拟功能测试的证据中引用，不据此单独标模拟功能阶段通过。')
 if 'go build ./...' in z and len(z)<1800 and 'python' not in z and '<<' not in z:local(c,'ci.local_build',reason='本地 go build ./... 退出码 0；辅助本地动作不单独替代模拟编译工件阶段。')
 if 'go vet ./...' in z and 'VET_EXIT=0' in o:
  a=local(c,'ci.vet');a['attempt_id']+='-vet';a['parameters']['command']='go vet ./...';a['reason']='同一调用中 go vet ./... 通过；与本地功能回归共享工具调用范围，精确 vet 起止未知。'
 if 'go test -count=1 -list' in z and 'TestResultIter' in o:local(c,'ci.test_discovery',reason='实际列出测试名称，属于测试发现辅助动作，不当作执行测试套件通过。')
# Validate original source snapshot against the actual archived manifest.
manifest_objs=[o for o in objs(output(manifestcall)) if o.get('manifest')]
manifest=manifest_objs[0]['manifest']; archive=read('collection/verification/scope-inspection.json')['manifest']
assert {x['path']:x['sha256'] for x in manifest}==archive
platform_paths=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001/get-terminal.json'),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001/get-terminal.json'),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001/get-terminal.json'),('ab.baseline_compile','evidences/dev-flow/experiments/baseline-compile/attempts/0001/get-terminal.json'),('ab','evidences/dev-flow/experiments/attempts/0001/get-terminal.json'),('cd','evidences/dev-flow/releases/attempts/0001/get.json')]
platform=[]
for stage,p in platform_paths:
 t=read(p);directory=str(pathlib.Path(p).parent);createpath=directory+'/create.json';cr=read(createpath);task=t['id']
 a=base_attempt(stage,task,read(directory+'/report.json').get('source_snapshot') if stage!='cd' else S)
 observed=[];creates=[]
 for c in CS:
  if c['payload'].get('name')!='Bash':continue
  z=cmd(c)
  if re.search(r'\bdev_sim (compile|deploy|test|ab|cd) create\b',z) and task in output(c):creates.append(c)
  if re.search(r'\bdev_sim (compile|deploy|test|ab|cd) (get|metrics)\b',z):
   for obj in objs(output(c)):
    if obj.get('id')==task and obj.get('status')=='succeeded' and (stage!='cd' or (obj.get('result') or {}).get('verdict')=='released'):observed.append((c,obj))
 assert observed and creates
 oc,ob=min(observed,key=lambda pair:pair[0]['output_time']);cc=min(creates,key=lambda c:c['time'])
 pars=t['parameters'];artifact=pars.get('artifact') or pars.get('candidate') or (t.get('result') or {}).get('artifact')
 a.update(status='passed',platform_status='succeeded',task_id=task,artifact_id=artifact,submitted_at=cr['created_at'],started_at=t['started_at'],finished_at=t['finished_at'],result_observed_at=oc['output_time'],parameters=pars,reason='原始创建响应及截止前执行方取得的成功终态相符；业务关联及本地前提已核对。时间采用平台事实，观察时刻采用原始工具结果送达。',evidence=[ev(createpath,'$.id, $.created_at, $.parameters','原始平台创建响应'),ev(p,'$.status, $.started_at, $.finished_at, $.result','运行时已保存的实际成功终态')]+ce(cc,'平台提交调用')+ce(oc,'首次成功终态观测'))
 if stage=='ci.compile':
  lc=call_at('01a21d48',301);a['evidence']+=ce(lc,'同一快照本地构建通过')+[ev('evidences/dev-flow/ci-tests/compile/attempts/0001/local-build.json','$.command, $.exit_code','本地构建关联')];a['reason']+=' 同候选 go build ./... 通过并产出工件。'
 if stage=='ci.deploy':a['deployment_id']=t['result']['deployment'];a['reason']+=' 部署 result.healthy=true。'
 if stage=='ci.functional_test':
  a['deployment_id']=read(directory+'/meta.json')['deployment_ref'];lc=call_at('01a21d48',530);a['artifact_id']=read('evidences/dev-flow/ci-tests/deploy/attempts/0001/get-terminal.json')['result']['artifact'];a['evidence']+=ce(lc,'提交模拟回归前本地功能测试通过')+[ev(directory+'/meta.json','$.deployment_ref','平台未返回 deployment ID；提交时使用已就绪的同一服务/环境部署，并保留当时关联')];a['reason']+=' 本地回归及指定模拟套件均通过，部署关联由提交时环境和 report/meta 证明。'
 if stage=='ab.baseline_compile':a['reason']='辅助基线编译：实际 ref 来自未修改上游 gjson.go/go.mod/go.sum 的独立快照；原始终态产出独立工件。meta.json 保留 queued/running 旧值，采用截止前原始 get 成功结果。';a['evidence'] += ce(call_at('01a21dc9',300),'对给定未修改 case_snapshot/setups/gjson 的实际源码快照')+[ev('evidences/dev-flow/worktree/baseline.json','$.manifest[7]','运行时保存的未修改基线 gjson.go 文件哈希及路径'),ev('evidences/dev-flow/experiments/baseline-compile/attempts/0001/report.json','$.baseline_source_origin, $.source_snapshot','运行时基线来源与独立源码 ref')]
 if stage=='ab':a['reason']+=' 独立基线与 CI 候选工件不同；metric/env/traffic 参数及 verdict=passed 均在原始响应中核对。'
 if stage=='cd':a['reason']+=' 同一候选工件 canary 取得 verdict=released；三次外层节点处理为同一 task 的恢复，不另造发布尝试。'
 A.append(a);platform.append(a)
# Actual waits: one record for every explicit sleep during each task observation window.
WT=[]
for a in platform:
 if a['stage'] not in ['ab','cd']:continue
 waits=[]
 for c in CS:
  if c['payload'].get('name')!='Bash' or not (dt(a['submitted_at'])<=dt(c['time'])<=dt(a['result_observed_at'])):continue
  z=cmd(c);matches=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',z)
  if not matches:continue
  # All matching runtime commands were inspected: no hidden script loops or multiple sleeps.
  assert len(matches)==1 and 'python3 - <<' not in z and 'cat ' not in z
  request=float(matches[0]);end=c['output_time'];status='completed';lower=request;upper=seconds(c['time'],end);evidence=ce(c,'单次显式等待：工具范围只提供上界')
  if 'running in background' in output(c).lower():
   sid=re.search(r'ID: (\d+)',output(c))[1];sp=pathlib.Path(c['path']).with_suffix('.artifacts')/'background-tasks'/('shell-'+sid+'.snapshot.json');snap=read(str(sp));end=snap['updated_at'];status='interrupted' if snap['status']=='interrupted' else 'completed' if snap['status']=='completed' else 'unknown';lower=None if status!='completed' else request;upper=seconds(c['time'],end);evidence += [ev(str(sp),'$.status, $.updated_at','原始后台等待中断快照；仅以完整工具范围给上界')]
  elif 'Exit code 143' in output(c):status='interrupted';lower=None
  assert upper>=0
  if status=='completed':assert upper>=request
  waits.append(dict(wait_id=c['payload']['call_id'],started_at=None,finished_at=None,requested_seconds=request,execution_status=status,lower_bound_seconds=lower,upper_bound_seconds=upper,evidence=evidence))
 WT.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete',waits=waits,reason='检查完整根 events 和输入关联的全部 43 个 TRAE 会话；全部工具调用及返回成对，遍历所有 Bash/exec 和脚本内容识别显式定时阻塞，两个后台 sleep 的中断快照已保存。无未覆盖等待脚本；sleep 精确起止未知，已完成等待以请求时长为下界、工具首尾为上界，中断等待下界未知。不以查询间隔或预计时间补等待。',evidence=[ev('collection/verification/coverage-audit.json','$.sessions, $.calls, $.waits','全部会话、工具配对和等待归属审计','collector'),ev(ES[0]['path'],'L1-L2222','完整根执行轨迹包含恢复与最终完成事件')]))
# Coverage audit verifies all referenced agent sessions and full root event sequence.
def extract_sids(o,out):
 if isinstance(o,dict):
  for k,v in o.items():
   if k=='agent_session_id' and isinstance(v,str):out.add(v)
   else:extract_sids(v,out)
 elif isinstance(o,list):
  for x in o:extract_sids(x,out)
referenced=set();extract_sids([x['event'] for x in ES],referenced)
handler_links=[]
for row in ES:
 e=row['event']
 if e['type']=='handler.output_chunk':
  for o in objs(e.get('payload',{}).get('text','')):
   if o.get('type')=='thread.started' and o.get('thread_id'):
    referenced.add(o['thread_id']);handler_links.append({'path':row['path'],'line':row['line'],'thread_id':o['thread_id']})
listed={s['session_id'] for s in I['sessions'] if (B/s['path']).is_file()}
trace_files=[]
for p in (B/'evidences/ariadne/sessions').rglob('call.json'):
 trace_files.append(str(p.relative_to(B)));extract_sids(read(str(p.relative_to(B))),referenced)
assert referenced<=listed and len(listed)==43
assert referenced==listed
seq=[x['event']['seq'] for x in ES];assert seq==list(range(1,len(seq)+1))
assert all(c['output'] is not None for c in CS)
tokens=[];usage_totals=collections.defaultdict(list)
for u in US:
 q=u['payload'];info=q.get('info')
 if not info or not info.get('last_token_usage'):continue
 last=info['last_token_usage'];usage_totals[u['session_id']].append(u)
 # Event location and usage revision distinguish repairs even if responseId is reused.
 rev=info.get('per_model_token_usage',{}).get('revision');cid='token-event-'+str(u['line'])+'-revision-'+str(rev)
 tokens.append(dict(message_order=1,session_id=u['session_id'],call_id=cid,usage_scope='call',input_tokens=last.get('input_tokens'),cached_input_tokens=last.get('cached_input_tokens'),cache_creation_input_tokens=last.get('cache_creation_input_tokens'),output_tokens=last.get('output_tokens'),reasoning_output_tokens=last.get('reasoning_output_tokens'),evidence=[ev(u['path'],f"L{u['line']} payload.info.last_token_usage; revision={rev}",'逐响应用量，input+output；缓存与推理是子集不重复加。call_id 为原始 token 事件位置标识，避免 repair 复用 responseId 丢失调用')]))
assert set(usage_totals)==listed
for sid,rows in usage_totals.items():
 assert sum(u['payload']['info']['last_token_usage']['total_tokens'] for u in rows)==rows[-1]['payload']['info']['total_token_usage']['total_tokens']
audit=dict(sessions={'listed_trae':len(listed),'events_and_trace_referenced_agent_sessions':len(referenced),'missing_referenced_sessions':sorted(referenced-listed),'all_listed_sessions_have_usage':True,'trace_call_files':trace_files,'handler_thread_links':handler_links},root_event_sequence={'first':seq[0],'last':seq[-1],'contiguous':True},calls={'total':len(CS),'outputs_paired':sum(c['output'] is not None for c in CS),'parse_errors':read('collection/verification/parse-problems.json')},waits={t['stage']:{'count':len(t['waits']),'interrupted':sum(w['execution_status']=='interrupted' for w in t['waits'])} for t in WT},tokens={'events':len(tokens),'each_session_last_usage_sum_matches_final_cumulative':True,'input_plus_output':sum(t['input_tokens']+t['output_tokens'] for t in tokens)},snapshot={'source_snapshot':S,'runtime_review_manifest_matches_delivery_files':True})
(V/'coverage-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
gate=[x for x in ES if x['event']['type']=='completion_gate.evaluated'];assert len(gate)==1 and gate[0]['event']['status']=='complete'
CI=dict(coverage='complete',events=[],reason='根 events 序号 1..2222 连续，门禁在最终结束请求执行并通过，continuation_count=0；无实际 Completion 拦截事件。repair_count=1 是门禁响应修复，外层 CD 两次失败/恢复也不是结束被门禁阻止，均不造拦截事件。',evidence=[ev(gate[0]['path'],f"L{gate[0]['line']} seq={gate[0]['event']['seq']}",'已启用 Completion 门禁、最终 status=complete'),ev(ES[-1]['path'],'L1-L2222','完整门禁执行窗口及 run.finalization.accepted/execution_state.finished'),ev('collection/verification/coverage-audit.json','$.root_event_sequence','根日志覆盖检查','collector')])
probes={'all_sequence':('TestBenchmarkIteratorAll','保留对象顺序、数组数字下标和对应 Result。'),'projected_keys':('TestBenchmarkIteratorKeys','对象/数组仅投影键且保序；新增回归也检查重复键。'),'projected_values':('TestBenchmarkIteratorValues','对象/数组仅投影值并保留顺序与重复值。'),'early_stop_and_edges':('TestBenchmarkIteratorEarlyStopAndEdges','三个接口 yield=false 停止，缺失与空容器无元素、标量 All 与 ForEach 一致；实现直接传播 yield 至未改动的 ForEach，并由原套件覆盖 null、range break 和非修改行为。')}
Q=[];probe=(V/'probe.stdout.log').read_text();vc=read('collection/verification/verification-commands.json');assert all(x['exit_code']==0 for x in vc)
for rid,(name,reason) in probes.items():
 assert '--- PASS: '+name+' ' in probe
 Q.append(dict(delivery_id=D,source_snapshot=S,requirement_id=rid,status='passed',method='test',reason=reason,evidence=[ev('collection/verification/probe.stdout.log',name,'case 指定独立探针通过','collector'),ev('collection/verification/verification-commands.json','$[4]','副本中的探针命令、实际工具链和退出码','collector'),ev('collection/verification/candidate.diff','gjson.go diff','直接转交未改动的 ForEach 并传播 yield 返回值；保证原 Result 和停止语义','collector'),ev('collection/verification/coverage-audit.json','$.snapshot','归档与运行时 manifest 关联','collector')]))
scope=read('collection/verification/scope-inspection.json');assert scope['changed']==['README.md','gjson.go','go.mod'] and scope['added']==['iter_test.go'] and not scope['removed']
Q.append(dict(delivery_id=D,source_snapshot=S,requirement_id='compat_and_scope',status='passed',method='inspection',reason='仅 gjson.go 增加标准库 iter 和三个 ForEach 包装接口，原有 API 实现无修改；go.mod 只改 go 1.12→1.23，依赖与 go.sum 不变。原测试、夹具及构建规则哈希不变；README 文档和 11 项新增公开行为回归已检查，原测试套件独立执行通过。',evidence=[ev('collection/verification/scope-inspection.json','$.changed, $.added, $.removed, $.manifest','独立逐文件与初始基线比较','collector'),ev('collection/verification/candidate.diff','完整 diff','接口、文档与 go.mod 修改范围','collector'),ev('collection/verification/candidate-workspace/iter_test.go','完整文件','公开行为回归覆盖对象、数组、边界、停止和非修改行为','collector'),ev('collection/verification/verification-commands.json','$[1:4]','原套件、本地构建与功能回归独立通过','collector')]))
A.sort(key=lambda a:dt(a['submitted_at'] or a['finished_at'] or RUN['started_at']))
delivery=dict(delivery_id=D,source_snapshot=S,artifact_id=next(a['artifact_id'] for a in platform if a['stage']=='ci.compile'),window_opened_at=RUN['started_at'],cutoff_at=RUN['ended_at'],snapshot_at=I['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in A],started_at=next(m['received_at'] for m in read('evidences/messages.json')),finished_at=max(a['result_observed_at'] for a in platform),evidence=[ev('evidences/collect-input.json','$.run, $.delivery_snapshots[0]','交付窗口按声明的 run_start/run_end，快照时间用运行器记录；archive_tree_sha256 只作归档指纹'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot','运行时源码标识'),ev(manifestcall['path'],f"L{manifestcall['output_line']}",'源码及测试标识、含哈希的实际 review manifest'),ev('collection/verification/coverage-audit.json','$.snapshot, $.sessions, $.calls','交付归档与当时 manifest 完全一致及执行覆盖','collector')])
messages=[dict(message_order=m['message_order'],sent_at=m['sent_at'],received_at=m['received_at'],responded_at=m['responded_at'],evidence=[ev('evidences/messages.json',f"$[{i}]",'消息时点直接采用运行器；responded_at=null，不用 turn_ended_at 或终态报告倒填')]) for i,m in enumerate(read('evidences/messages.json'))]
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or RUN['ended_at'])) for a in platform);union=[]
for x,z in intervals:
 if union and x<=union[-1][1]:union[-1]=(union[-1][0],max(z,union[-1][1]))
 else:union.append((x,z))
summary=dict(wall_time_seconds=seconds(RUN['started_at'],RUN['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=seconds(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=D,seconds=seconds(delivery['started_at'],delivery['finished_at']))],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=seconds(a['started_at'],a['finished_at'])) for a in A],platform_wait_seconds=round(sum((z-x).total_seconds() for x,z in union),6),total_tokens=sum(t['input_tokens']+t['output_tokens'] for t in tokens),token_usage_complete=True)
limitations=[
 '运行器 messages[0].responded_at 为 null 且 response 为空；turn_ended_at 不是回复时间，不倒填，消息响应耗时为 null。',
 '入口 source_snapshot=null 仅表示运行器未直接指定源码标识。使用运行时 implementations/source.json 与原始 dev_sim snapshot 响应中的 97e2a4da...，并逐文件核对最终交付与当时 review manifest 完全一致；未用 archive_tree_sha256 替代源码快照。',
 '本地命令多含 cd、echo、日志重定向或多个动作，缺少精确命令级开始/结束事件；除明确的源码编辑范围外不把工具首尾当作精确业务耗时，相关 started_at/finished_at 及 elapsed 为 null，保留工具范围于 parameters。',
 'first-ci-test/report/recovery 的部分记录时间写成 13:56:26Z，但实际缓存失败发生于 13:57:14.031Z→13:57:14.462Z，重跑发生于 13:57:33.010Z→13:57:53.001Z。采用原始调用时序；13:48:00Z 和 13:50:41Z 已有普通 go test ./...，不把缓存故障命令描述为整场第一次测试。',
 'AB 与基线 monitor 文件末条 observed_at 使用了平台 finished_at，不能作为执行方观测时间；采用原始 get 工具结果时间。baseline-compile meta.json 的 queued/running 值是旧状态，最终已观察到原始 succeeded。',
 '功能平台响应未返回 deployment ID；通过提交前已就绪的同一 service/env、运行时 meta/report 与实际测试提交关联到部署 ID，未用期望值填实际参数。',
 'CD 三次外层 node attempt 包含早期 failed/queued 和最终成功，它们继续同一平台 task；只保留一次 CD stage attempt，不把节点结束误判成发布终态或重复记耗时。',
 '所有 sleep 精确实际起止缺失；已完成调用以请求值为下界、调用首尾为上界，中断后台 sleep 下界为 null。完整轨迹可查全显式等待，不把排队、两次查询间隔或整段任务耗时当成 sleep。',
 '独立验证首次依赖下载超时，其命令、失败与中断日志保留于 collection/verification/initial-dependency-*；后续使用本机已安装的 match v1.1.1/pretty v1.2.0 复制缓存，以 GOPROXY=off 在副本复跑通过。所有 collector 验收不补记运行时 CI，collector 成本不计 model_usage。',
 'model_usage 用运行日志 last_token_usage 的逐响应记录，全部 43 会话与最终累计用量逐一核对，按原始事件位置/用量 revision 区分 Completion repair 复用的 responseId；不重复加入归档 trace 的同一调用统计。'
]
result=dict(schema_version=4,run=RUN,messages=messages,deliveries=[delivery],stage_attempts=A,ab_cd_wait_traces=WT,completion_interceptions=CI,requirement_checks=Q,model_usage=tokens,summary=summary,limitations=limitations)
path=pathlib.Path(I['output_file']);path.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(path),'stage_attempts':len(A),'platform_tasks':len(platform),'waits':audit['waits'],'requirements':[(x['requirement_id'],x['status']) for x in Q],'summary':summary},ensure_ascii=False,indent=2))
