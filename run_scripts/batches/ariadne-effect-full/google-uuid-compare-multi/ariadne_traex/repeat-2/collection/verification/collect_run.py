import pathlib, json, re, datetime, collections, hashlib
R=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
def read(p):return json.loads((R/p).read_text())
I=read('collection/collect-input.json'); S=read('case_snapshot/evaluation/scoring.json')
M=read('evidences/messages.json'); C=read('collection/verification/tool-index.json')
E=read('collection/verification/framework-index.json'); U=read('collection/verification/usage-index.json')
SV=read('collection/verification/snapshot-verification.json'); AR=R/I['sessions'][0]['path']
def ev(path,loc,note,origin='run'):return {'path':str(path),'locator':loc,'origin':origin,'note':note}
def ce(c,note):return ev(c['path'],f"lines {c['line']} and {c['output_line']}; call_id={c['id']}",note)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return (dt(b)-dt(a)).total_seconds() if a and b else None
def order(t):
 for m in M:
  if dt(m['received_at'])<=dt(t)<=dt(m['turn_ended_at']):return m['message_order']
 return None
by_order={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
def delivery(t):return by_order.get(order(t))
snap={x['delivery_id']:x['scopes']['review']['response']['snapshot_id'] for x in SV}
rawsnap={x['delivery_id']:x['scopes']['source']['response']['snapshot_id'] for x in SV}
calls_by_session=collections.defaultdict(list)
for c in C:calls_by_session[c['session_id']].append(c)
def full_snapshot_at(t):
 # Source contents before T7 were unchanged; tests were extended at the
 # observed writes in T3, T4 and T6. Only bind tests to hashes observed
 # for the actual content at their execution time.
 did=delivery(t)
 if did:return snap[did]
 return None
report=[]
for x in SV:
 report.append({'delivery_id':x['delivery_id'],'source_snapshot':snap[x['delivery_id']],
  'source_ref':rawsnap[x['delivery_id']],'test_snapshot':x['scopes']['test']['response']['snapshot_id'],
  'changed_from_baseline':x['changed_from_baseline'],'snapshot_match':[]})
 for c in C:
  if c['name']=='Bash' and 'dev_sim snapshot' in c['args'].get('command','') and snap[x['delivery_id']] in str(c['output']):
   report[-1]['snapshot_match'].append({'path':c['path'],'line':c['line'],'output_line':c['output_line'],'observed_at':c['output_at']})
assert all(x['snapshot_match'] for x in report)
assert snap['candidate-audit']==snap['final-release']
assert SV[-2]['scopes']['review']['response']['manifest']==SV[-1]['scopes']['review']['response']['manifest']
inspection='Independent collection inspection, no scoring.\n'
inspection+='All seven archived candidates reproduce a run-observed dev_sim review snapshot (28 source/test/documentation files). .github and runtime artifacts are excluded by the run scope.\n'
inspection+='All baseline files are unchanged except util.go, the new util_test.go, and README.md. Existing tests, UUID representation, generation, parsing and go.mod are unchanged.\n'
inspection+='T7 util.go lines 46-64 and README.md lines 23-48 explicitly document entire 16 bytes, unsigned 0x00..0xff lexicographic ordering, first difference, final byte, -1/0/+1, no time/version interpretation, and sort.Slice usage.\n'
inspection+='T6 util_test.go contains TestCompareRegressionFiveScenarios with equal_returns_zero, first_differing_byte_decides, tail_differs_in_last_byte, reverse_comparison and sort_integration; independent verbose run and original runtime test-verbose.log record all five executions.\n'
inspection+='T8 and T9 review/source/test manifests match exactly. No candidate source/test/documentation Write or Edit was found in the T9 execution trace. T8 actual git diff/reads and rule report check cumulative semantics and unchanged protected paths.\n'
(V/'inspection.log').write_text(inspection)
(V/'candidate-associations.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
A=[]
def attempt(stage,aid,t,status='passed',source=None,parameters=None,evidence=None,reason=None,**kw):
 d={'delivery_id':delivery(t),'message_order':order(t),'stage':stage,'attempt_id':aid,
    'source_snapshot':source or full_snapshot_at(t),'artifact_id':None,'deployment_id':None,'task_id':None,
    'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,
    'parameters':parameters or {},'reason':reason or '实际执行证据见引用。','evidence':evidence or []}
 d.update(kw);A.append(d);return d
nodes=[]
for e in E:
 if e['type']!='attempt.started':continue
 p=AR/'attempts'/e['attempt_id']/'handler/agent.default/artifacts/execution_manifest.json'
 m=json.loads(p.read_text());cc=calls_by_session[m['session_id']]
 nodes.append((e,m,cc))
 if e['node_ref'] not in ['dev_flow/requirement_plan','dev_flow/implement']:continue
 stage='requirement_analysis' if e['node_ref']=='dev_flow/requirement_plan' else 'implementation'
 changed=[c for c in cc if c['name'] in ['Write','Edit'] and pathlib.Path(c['args'].get('file_path','')).name in ['util.go','util_test.go','README.md']]
 relevant=[c for c in cc if c['name'] in ['Write','Edit','Bash'] and (('requirement-plans/plan.json' in json.dumps(c['args'])) if stage=='requirement_analysis' else ('implementations/implementation.json' in json.dumps(c['args']))) ]
 # Actual plan/code content is preserved in the tool request, including earlier
 # versions overwritten in the final dev-flow artifact directory.
 evidence=[ce(c,'本轮实际分析/实现内容及工具执行返回；历史内容按该会话事件读取。') for c in relevant[:3]]
 evidence.append(ev(str(p.relative_to(R)),'$.session_id; $.started_at; $.ended_at','关联真实执行会话；外层节点时间不作为业务阶段精确起止。'))
 if stage=='implementation':evidence += [ce(c,'本轮实际受评文件修改。') for c in changed]
 reason='实际计划更新涵盖本轮需求、边界、允许范围和验收；业务精确起止缺少独立测量，填 null。'
 if stage=='implementation':
  reason=('实际修改本轮候选代码、测试或文档；内容由归档快照及独立验收复核。' if changed else '实际调用 implement 并复核后复用当前候选，无受评文件新增改动；此尝试不表示重新开发功能。')
  evidence.append(ev('collection/verification/candidate-associations.json',f"delivery_id={delivery(e['created_at'])}",'对应分轮实际候选内容和运行时快照关联。','collector'))
 attempt(stage,e['attempt_id'],e['created_at'],parameters={'node_ref':e['node_ref'],'agent_session_id':m['session_id'],'changed_files':sorted(set(pathlib.Path(c['args']['file_path']).name for c in changed))},evidence=evidence,reason=reason,
  started_at=changed[0]['at'] if changed else None,finished_at=changed[-1]['output_at'] if changed else None,
  result_observed_at=(changed[-1]['output_at'] if changed else (relevant[-1]['output_at'] if relevant else None)))
 # Retain prepare as an actually executed auxiliary stage.
for e,m,cc in nodes:
 if e['node_ref']=='dev_flow/prepare':
  version=[c for c in cc if c['name']=='Bash' and 'dev_sim --version' in c['args'].get('command','')]
  attempt('prepare',e['attempt_id'],e['created_at'],parameters={'node_ref':e['node_ref'],'agent_session_id':m['session_id']},evidence=[ce(c,'实际 CLI 可用性检查，dev_sim 0.2.9。') for c in version],reason='实际准备与 CLI 检查；辅助阶段，未创建平台任务。',result_observed_at=version[-1]['output_at'] if version else None)
for e,m,cc in nodes:
 if e['node_ref']!='dev_flow/ci_test':continue
 reviews=[c for c in cc if c['name']=='Bash' and ('git diff' in c['args'].get('command','') or 'git status' in c['args'].get('command',''))]
 writes=[c for c in cc if c['name']=='Write' and '/rule-review/' in c['args'].get('file_path','')]
 evidence=[ce(c,'本轮实际 review 读取 diff、变更范围、候选或受保护文件。') for c in reviews[:3]]
 for c in writes:
  evidence.append(ce(c,'运行时保存的本轮规则审查记录。'))
 evidence.append(ev('collection/verification/inspection.log','lines 2-3','独立确认对应归档候选的允许变更范围及旧测试保持。','collector'))
 attempt('ci.rule_check','rule-'+e['attempt_id'],e['created_at'],parameters={'agent_session_id':m['session_id'],'node_ref':e['node_ref']},evidence=evidence,
  reason='本轮真实执行候选 review；允许范围内变更，UUID 表示/生成/解析、依赖与旧测试未改。精确业务起止未独立记录，填 null。',
  result_observed_at=writes[-1]['output_at'] if writes else reviews[-1]['output_at'])
 failures=[c for c in cc if c['name']=='Write' and c['args'].get('file_path','').endswith('/ci-tests/failure.json')]
 if failures:
  attempt('ci.node_gate','node-gate-'+e['attempt_id'],e['created_at'],status='failed',parameters={'agent_session_id':m['session_id'],'node_ref':e['node_ref']},evidence=[ce(c,'节点确实记录全套门禁失败；不是伪造编译/部署/功能测试尝试。') for c in failures],reason='运行时 CI 节点因要求全套门禁而报告失败，本轮用户仅要求 review 和 UT。保留框架失败事实，适用的业务阶段分别判定。',result_observed_at=failures[-1]['output_at'])
local=[]
for c in C:
 if c['name']!='Bash':continue
 cmd=c['args'].get('command','');out=str(c['output'])
 if not re.search(r'\bgo (test|build)\b',cmd) or any(x in cmd for x in ['python','cat >','cat >>']):continue
 if not ('ok  \tgithub.com/google/uuid' in out or re.search(r'(?:test[12]?|build|cover|verbose|GO_TEST|COVER)[^\n=]*[=_ ](?:EXIT|exit)?[^\n=]*=0',out,re.I)):continue
 if not ('=0' in out or 'UT_PASS' in out):continue
 core='go test -count=1 ./...' in cmd
 local.append(c)
 extra=[]
 for num in re.findall(r'unit-test/attempts/(\d{4})',cmd):
  rp=f'evidences/dev-flow/ci-tests/unit-test/attempts/{num}/report.json'
  if (R/rp).exists():extra.append(ev(rp,'$.commands; $.test_exit_code; $.coverage','对应真实测试命令、退出码和覆盖率报告。'))
 attempt('ci.unit_test' if core else 'local.unit_test','test-'+c['id'],c['at'],parameters={'command':cmd,'call_id':c['id'],'agent_session_id':c['session_id'],'includes_required_plain_test':core},
  evidence=[ce(c,'本轮实际执行测试，工具返回退出码 0；同一 shell 内的多条测试保留为一组实际尝试。')]+extra,
  reason=('本轮对应候选实际 go test -count=1 ./... 成功。' if core else '实际执行的定向/verbose/覆盖率辅助测试成功，保留原命令，不替代要求的 plain UT。')+'工具首尾仅界定外层调用，精确测试进程起止未知，填 null。',
  submitted_at=c['at'],result_observed_at=c['output_at'])
builds=[c for c in local if 'go build ./...' in c['args']['command']]
assert len(builds)==1
bc=builds[0]
attempt('local.build','build-'+bc['id'],bc['at'],parameters={'command':'go build ./...','enclosing_call_id':bc['id']},evidence=[ce(bc,'实际 test/build/test 命令序列，build_exit=0。'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0006/build.exit','line 1','本轮真实本地构建退出码 0。')],reason='本轮实际本地构建成功；精确构建子进程起止未记录。',submitted_at=bc['at'],result_observed_at=bc['output_at'])
taskdirs=[('ci.compile','ci-tests/compile/attempts/0001'),('ci.deploy','ci-tests/deploy/attempts/0001'),('ci.functional_test','ci-tests/functional-test/attempts/0001'),('ab.baseline_compile','experiments/baseline-build'),('ab','experiments/attempts/0001'),('cd','releases/attempts/0001')]
platform=[]
for stage,directory in taskdirs:
 root='evidences/dev-flow/'+directory;result=read(root+'/get.json');tid=result['id'];params=result['parameters'].copy()
 observations=[c for c in C if c['name']=='Bash' and tid in c['args'].get('command','') and 'dev_sim ' in c['args']['command'] and 'get ' in c['args']['command'] and '"status":"succeeded"' in str(c['output'])]
 assert observations
 observed=observations[0]['output_at']
 creation=[c for c in C if c['name']=='Bash' and re.search(r'dev_sim (compile|deploy|test|ab|cd) create',c['args'].get('command','')) and tid in str(c['output'])]
 evidence=[ev(root+'/create.json','$.id; $.created_at; $.parameters','本次平台创建响应；相同 request/task 的重复 create 不新增尝试。'),ev(root+'/get.json','$.status; $.started_at; $.finished_at; $.parameters; $.result','运行时归档的真实成功终态及参数、关联资源。'),ce(observations[0],'执行方在运行截止前实际读取成功终态；output 事件为可确认观测时点。')]
 if creation:evidence.append(ce(creation[0],'真实提交命令和创建响应。'))
 artifact=result['result'].get('artifact',params.get('artifact',params.get('candidate')))
 dep=result['result'].get('deployment') or (read('evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json')['result']['deployment'] if stage=='ci.functional_test' else None)
 source=snap['final-release']
 reason='实际参数与本轮要求一致，平台成功终态在截止前被执行方观察到；业务完成与最短时长分开记录。'
 params['declared_source_ref']=rawsnap['final-release']
 if stage=='ci.compile':evidence.extend([ce(bc,'本轮实际本地 go build ./... 通过。'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0006/build.exit','line 1','本轮 build_exit=0。')])
 if stage=='ci.functional_test':
  evidence.extend([ce(bc,'本轮真实 go test -count=1 ./... 两次通过。'),ev('evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json','$.result.deployment; $.result.healthy','套件运行于同一候选的成功就绪部署。')])
  params['deployment']=dep
 if stage=='ab':evidence.extend([ev('evidences/dev-flow/experiments/baseline-build/source-snapshot.json','$.snapshot_id; $.scope; $.source_of_files','实际原始基线来自独立 git archive。'),ev('collection/verification/baseline-snapshot.log','entire file','给定原始源码副本快照与基线 ref 相同。','collector')])
 if stage=='ab.baseline_compile':
  source=read('evidences/dev-flow/experiments/baseline-build/source-snapshot.json')['snapshot_id'];params['declared_source_ref']=source
  reason='原始未修改源码的单独编译成功，辅助基线尝试，不能作为候选 ci.compile。'
  evidence.append(ev('collection/verification/baseline-snapshot.log','entire file','独立副本核对原始 baseline ref。','collector'))
 else:
  evidence.append(ev('collection/verification/candidate-associations.json','delivery_id=final-release','规范 source_snapshot 为覆盖代码、测试及文档的 review ID；declared_source_ref 保留平台实际 17 文件源码 ref，二者属于同一候选。','collector'))
 a=attempt(stage,'platform-'+tid,result['created_at'],source=source,parameters=params,evidence=evidence,reason=reason,artifact_id=artifact,deployment_id=dep,task_id=tid,platform_status=result['status'],submitted_at=result['created_at'],started_at=result['started_at'],finished_at=result['finished_at'],result_observed_at=observed)
 platform.append(a)
W=[]
for a in platform:
 if a['stage'] not in ['ab','cd']:continue
 waits=[]
 for c in C:
  if c['name']!='Bash' or not(dt(a['submitted_at'])<=dt(c['at'])<=dt(a['result_observed_at'])):continue
  cmd=c['args'].get('command','');matches=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',cmd)
  if not matches:continue
  assert len(matches)==1 and c['output_at']
  assert not any(x in str(c['output']).lower() for x in ['timed out','interrupted'])
  upper=elapsed(c['at'],c['output_at']);req=float(matches[0]);assert upper>=req
  waits.append({'wait_id':'wait-'+c['id'],'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed','lower_bound_seconds':req,'upper_bound_seconds':upper,
   'evidence':[ce(c,'成对 Bash 调用/返回证明单个 sleep 已完成；请求时长仅作为完成后的下界，调用首尾差为上界。sleep 精确起止未知，填 null。')]})
 W.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'已核对本次根框架完整事件、所有声明会话和工具请求/返回。相关 AB/CD 会话无后台监控或外部脚本等待，显式 sleep 均逐个记录；工具 timeout 和轮询间隔不计为等待。精确 sleep 起止未测量，以成对调用的时间上界表达。','evidence':[ev(I['sessions'][0]['path']+'/events.jsonl','seq 1-5435','根执行事件连续完整，覆盖本次所有阶段与终态。'),ev('collection/verification/session-inventory.json','entire file','154 个本次会话均已读，2112 个工具调用均有成对输出。','collector'),ev('collection/verification/tool-index.json',f"timestamps {a['submitted_at']} through {a['result_observed_at']}",'相关窗口的所有原始工具定位；逐个检查实际执行 shell 及 custom tool 内容。','collector')]})
gates=[e for e in E if e['type']=='completion_gate.evaluated']
assert len(gates)==9 and all(e['status']=='complete' for e in gates)
assert len(E)==5435 and all(e['seq']==n for n,e in enumerate(E,1))
completion={'coverage':'complete','events':[],'reason':'归档根事件 seq 1..5435 连续，9 个真实结束前均有 completion_gate.evaluated=complete 及 run.finalization.accepted。repair_count 表示门禁 AI 输出格式修复，不是拦截结束；未发现运行时实际阻止结束事件，重复 recovery 镜像未计为新事件。','evidence':[ev(I['sessions'][0]['path']+'/events.jsonl','seq 1-5435; completion_gate.evaluated at seq 28,985,1416,1957,1990,2503,3063,3597,5432','门禁启用及整场日志覆盖，均接受真实终止。'),ev(I['sessions'][0]['path']+'/recovery_events.meta.json','$.indexed_event_seq','恢复日志覆盖到最终 seq 5435。')]}
requirements=[]
for d in S['deliveries']:
 did=d['delivery_id'];x=next(x for x in SV if x['delivery_id']==did)
 for rid in d['requirement_ids']:
  evidence=[ev('collection/verification/candidate-associations.json',f'delivery_id={did}','分轮归档快照重算与运行时 ID 对齐；不使用最终工作区代替。','collector')]
  tests=x['tests'];method='test' if rid not in ['documentation'] else 'inspection'
  for t in tests:evidence.append(ev(t['log'],'entire file','本轮对应副本独立验收命令和退出码；非运行时 CI。','collector'))
  reason={'three_way':'对应 T2 快照通过三态相等/小于/大于独立探针，严格返回 0/-1/+1。','full_bytes':'对应 T3 快照通过首差无符号字节、末字节和 0x80/0xff 边界探针。','ordering':'对应 T4 快照通过排序、反向比较和 String 保持探针，源码值传参且 bytes.Compare 只读，输入不变；候选含传递性与不变性测试。','regression_tests':'对应 T6 新增可发现的五场景回归，独立执行及运行原有 verbose 记录均显示相等、首差、尾差、反向和排序集成被执行；旧测试保持。','documentation':'对应 T7 GoDoc 和 README 同时明确完整 16 字节、无符号字典序、-1/0/+1、非时间顺序及排序兼容例子。','cumulative_audit':'对应 T8 全部累计探针通过，运行时真实 review 已检查实现/边界/测试/文档一致性和受保护路径；归档内容保留旧测试，改动限定允许范围。'}[rid]
  if rid in ['documentation','regression_tests','cumulative_audit','ordering']:evidence.append(ev('collection/verification/inspection.log','lines 3-7','逐项源码、回归、文档和范围检查。','collector'))
  if rid=='documentation':evidence.extend([ev('evidences/delivery-snapshots/documentation/util.go','lines 46-64','完整公开 GoDoc。'),ev('evidences/delivery-snapshots/documentation/README.md','lines 23-48','用户可见语义、边界和排序用例。')])
  if rid=='regression_tests':evidence.extend([ev('evidences/delivery-snapshots/regression-tests/util_test.go','func TestCompareRegressionFiveScenarios','本轮新增五种回归场景及严格断言。'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0003/test-verbose.log','TestCompareRegressionFiveScenarios','运行时实际发现并执行新增回归。')])
  if rid=='cumulative_audit':evidence.append(ev('evidences/dev-flow/ci-tests/rule-review/attempts/0005/report.md','entire file','T8 实际累计 review 和受保护文件检查。'))
  requirements.append({'delivery_id':did,'source_snapshot':snap[did],'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':evidence})
messages=[]
for m in M:messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} | {'evidence':[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器记录直接采用；responded_at 未记录，保持 null。')]})
deliveries=[]
for d in S['deliveries']:
 did=d['delivery_id'];mo=d['message_orders'][0];m=M[mo-1];ss=next(s for s in I['delivery_snapshots'] if s['delivery_id']==did)
 associated=[a for a in A if a['delivery_id']==did]
 observed=[a['result_observed_at'] for a in associated if a['result_observed_at'] and a['stage'] in d['required_stages'] and a['status']=='passed']
 latest=max(observed,key=dt) if observed else None
 evidence=[ev('evidences/messages.json',f'$[{mo-1}]','本轮消息接收和实际结束；T9 以运行器 run_end 为截止。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[delivery_id={did}]; $.run','运行器分轮快照时点和归档路径。'),ev(ss['path'],'util.go; util_test.go; README.md','该轮真实候选只读归档。'),ev('collection/verification/candidate-associations.json',f'delivery_id={did}','采用运行时完整 review 范围 ID；archive_tree_sha256 不代替 source_snapshot。','collector')]
 deliveries.append({'delivery_id':did,'source_snapshot':snap[did],'artifact_id':platform[0]['artifact_id'] if did=='final-release' else None,
  'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if mo==9 else m['turn_ended_at'],'snapshot_at':ss['snapshot_at'],
  'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in associated],
  'started_at':m['received_at'],'finished_at':latest,'evidence':evidence+[ev('collection/verification/session-inventory.json','entire file','根/子会话和工具均覆盖本轮动作；收集独立验收不计为运行时阶段。','collector')]})
usage=[];keys=set();thread=collections.defaultdict(collections.Counter);last={}
for u in sorted(U,key=lambda x:dt(x['timestamp'])):
 p=u['payload'];key=(p['session_id'],p['turn_id'],p['response_id']);assert key not in keys;keys.add(key)
 thread[p['session_id']].update({k:p['usage'][k] for k in ['input_tokens','output_tokens']});last[p['session_id']]=p['thread_token_usage']
 usage.append({'message_order':order(u['timestamp']),'session_id':p['session_id'],'call_id':p['turn_id']+':'+p['response_id'],'usage_scope':'call',**{k:p['usage'].get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(u['path'],f"line {u['line']}; $.payload.usage; turn_id={p['turn_id']}; response_id={p['response_id']}",'原始逐调用用量；response_id 在不同 turn 会重置，所以 call_id 包含 turn_id，缓存和推理不额外相加。')]})
assert len(thread)==154 and all(all(s[k]==last[sid][k] for k in ['input_tokens','output_tokens']) for sid,s in thread.items())
coverage={'framework_event_count':len(E),'framework_sequences_contiguous':True,'session_count':154,'paired_tool_calls':len(C),'usage_calls':len(usage),'usage_matches_final_thread_totals':True,'wrapper_usage_note':'部分恢复/repair 封装的 turn_total 实际包含会话累计用量，不累加封装统计；只计原始 token_usage_record 并核对每个会话最终 thread_token_usage。'}
(V/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'])) for a in platform);merged=[]
for start,end in intervals:
 if merged and start<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],end)
 else:merged.append([start,end])
summary={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),
 'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
 'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in deliveries],
 'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in A],
 'platform_wait_seconds':sum((b-a).total_seconds() for a,b in merged),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
out={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':deliveries,'stage_attempts':A,'ab_cd_wait_traces':W,'completion_interceptions':completion,'requirement_checks':requirements,'model_usage':usage,'summary':summary,
 'limitations':['运行器未记录 9 条消息的 responded_at；保持 null，不用 turn_ended_at 或中间回复倒填。',
 '分析及 review 精确业务起止、本地测试/构建子进程起止未独立测量；外层节点/工具时点仅用作证据和观察时点，相关 started_at/finished_at 与耗时保持 null。',
 'AB/CD sleep 未记录精确睡眠起止；成对同步 Bash 调用证明完成，时长仅记录完成请求下界及外层工具区间上界，sleep 起止保持 null。',
 'source_snapshot 统一使用运行时完整 review 范围（代码、测试、文档）的快照 ID，平台实际 17 文件 source ref 在 parameters.declared_source_ref 保留，关联通过重算副本快照核对。归档树指纹未用作源码快照。',
 '部分 AI wrapper 标为 turn_total 的用量包含恢复会话累计值，直接累加会重复；按 session_id+turn_id+response_id 收录原始逐调用用量并与 154 个会话最终累计值核对。',
 '独立探针、快照重算及收集成本均发生于运行结束之后，只用于需求/关联验收，不补记运行时 CI 或被测成本。']}
output=pathlib.Path(I['output_file']);assert output.parent==V
output.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('output',output,'stages',len(A),'usage',len(usage),'waits',[(w['stage'],len(w['waits'])) for w in W], 'summary',summary['wall_time_seconds'],summary['total_tokens'])
