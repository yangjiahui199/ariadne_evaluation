import json,re,collections
from pathlib import Path
from datetime import datetime,timezone
V=Path.cwd(); R=V.parent.parent
inp=json.load(open(V.parent/'collect-input.json')); scoring=json.load(open(R/'case_snapshot/evaluation/scoring.json'))
session_path=next((R/'evidences/trae/sessions').rglob('*.jsonl')); SP=str(session_path.relative_to(R))
rows=[json.loads(l) for l in session_path.open()]
record=lambda n: rows[n-1]
q=lambda n:record(n)['payload']
func=json.load(open('tool-events.json')); F={x['line']:x for x in func}; outputs={x.get('call_id'):x for x in func if x['type']=='function_call_output'}
commands=json.load(open('command-executions.json'))
inspection=json.load(open('snapshot-inspection.json'))
def ev(path,loc,note,origin='run'):return {'path':path,'locator':loc,'origin':origin,'note':note}
def line(n,note):return ev(SP,f'line {n}; ordinal {record(n)["ordinal"]}',note)
def col(loc,note):return ev('collection/verification/snapshot-inspection.json',loc,note,'collector')
def utc(ms):return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
def sec(a,b):return round((datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),6) if a and b else None
def tool_result(n):return outputs[F[n]['call_id']]
def command_event(n):
 text=json.loads(F[n]['arguments'])['command']
 found=[x for x in commands if n < x['line'] < tool_result(n)['line'] and x['payload']['item'].get('command',[])[-1:]==[text]]
 if not found:raise ValueError(('missing execution',n))
 return found[0]
def read_event(n):
 path=json.loads(F[n]['arguments'])['file_path']
 found=[x for x in commands if n < x['line'] < tool_result(n)['line'] and any(p.get('type')=='read' and p.get('path')==path for p in x['payload']['item'].get('parsed_cmd',[]))]
 assert len(found)==1,(n,'read event')
 return found[0]
def call_evidence(n,note):
 o=tool_result(n)
 return [line(n,'实际工具请求。'+note),line(o['line'],'执行方收到的原始工具结果。'+note)]
msg_records=json.load(open(R/'evidences/messages.json'))
turnmap={};turn=0
for j in rows:
 if j['type']=='event_msg' and j['payload'].get('type')=='task_started':turn+=1;turnmap[j['payload']['turn_id']]=turn
Dspec={d['message_orders'][0]:d for d in scoring['deliveries']}
snapshot_meta={s['delivery_id']:s for s in inp['delivery_snapshots']}
source_ids={d:'collector-source-sha256:'+inspection['deliveries'][d]['source_tree_sha256'] for d in inspection['deliveries']}
runtime_manifest=json.loads(F[919]['output'][F[919]['output'].index('{'):])
for d in ['documentation','candidate-audit','final-release']:
 assert inspection['deliveries'][d]['runtime_scope_manifest']==runtime_manifest['manifest']
 source_ids[d]=runtime_manifest['snapshot_id']
assert inspection['source_equality_T8_T9']

def snap_ev(d):
 s=snapshot_meta[d];ix=inp['delivery_snapshots'].index(s)
 return [ev('evidences/collect-input.json',f'$.delivery_snapshots[{ix}]',f'运行器在 {s["snapshot_at"]} 记录本轮候选，后于 {s["archived_at"]} 归档；archive_tree_sha256={s["archive_tree_sha256"]} 仅作为归档指纹。'),ev(s['path'],None,'本轮真实交付源文件快照；不使用最终工作区代替早期候选。'),col(f'$.deliveries.{d}','独立核对该快照的源文件内容、相对原版的变更及源码 SHA256 清单；source_snapshot 为来源明确的源码标识。')]

out={'schema_version':4,'run':inp['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
for i,m in enumerate(msg_records):
 out['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f'$[{i}]','时间和真实 turn.completed 终态直接采用运行器记录；收到/发送时间不由会话节点时间替代。'),ev('evidences/turns.jsonl',f'line {m["message_order"]}','运行器逐轮发送、回应和终态记录。')]})

attempts=out['stage_attempts'];counts=collections.Counter()
def attempt(order,stage,status,reason,*,source='delivery',evidence=None,parameters=None,submitted=None,started=None,finished=None,observed=None,task=None,platform=None,artifact=None,deployment=None,aid=None):
 ds=Dspec.get(order);d=ds['delivery_id'] if ds else None
 counts[(order,stage)]+=1
 aid=aid or f't{order}-{stage.replace(".","-")}-{counts[(order,stage)]}'
 a={'delivery_id':d,'message_order':order,'stage':stage,'attempt_id':aid,'source_snapshot':source_ids[d] if source=='delivery' and d else (None if source=='delivery' else source),'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence or []}
 attempts.append(a);return a

# Analysis records use actual reasoning item times, not the enclosing turn clock.
for order,n in [(2,30),(3,320),(4,416),(6,502),(7,610),(8,647),(9,691)]:
 p=q(n);start=utc(p.get('started_at_ms'));end=utc(p.get('completed_at_ms'))
 attempt(order,'requirement_analysis','passed','实际 reasoning 记录梳理本轮需求、边界和验证方式；时间仅覆盖这个有明确起止的分析动作。',source=None,evidence=[line(n,'运行时分析正文及其实际起止时间。')],submitted=start,started=start,finished=end,observed=record(n)['timestamp'])

# Record failed write attempts separately; they neither changed source nor intercepted completion.
for order,n in [(3,350),(6,534)]:
 o=tool_result(n); prev='primary-contract' if order==3 else 'compatibility'
 attempt(order,'implementation','failed','本次写入请求因未先读取文件而被工具拒绝；记录原始失败，不把后续成功编辑倒填为本次成功。精确业务动作边界未归档，保留调用和反馈时间。',source=source_ids[prev],evidence=call_evidence(n,'原始拒绝：File has not been read yet.'),parameters={'operation':F[n]['name'],'tool_call_id':F[n]['call_id'],'arguments':json.loads(F[n]['arguments'])},submitted=F[n]['at'],observed=o['at'])

# Each successful implementation record spans the actual edit sequence, including golden generation.
impl=[(2,[157,247,255,263],160,266,None),(3,[361,367],362,370,367),(4,[438,445],441,446,445),(6,[548,553],549,554,None),(7,[615],616,616,None)]
for order,ns,first,last,golden in impl:
 d=Dspec[order]['delivery_id'];s=utc(q(first)['started_at_ms']);e=utc(q(last)['completed_at_ms'])
 evidence=[]
 for n in ns:evidence+=call_evidence(n,'本轮实际源码、fixture、测试或文档改动。')
 evidence += [line(first,'本轮实现第一个成功改动的实际执行时间。'),line(last,'本轮实现最后一个成功改动/生成 golden 的实际执行时间。')]+snap_ev(d)
 parameters={'tool_calls':[F[n]['call_id'] for n in ns],'scope':inspection['deliveries'][d]['changed_files']}
 if golden:
  parameters['golden_generation']={'command':json.loads(F[golden]['arguments'])['command'],'pytest_exit_code':0,'result_text':tool_result(golden)['output'],'note':'生成 golden 与辅助测试属于同一调用，只保留在本实现尝试中，不另重复创建辅助尝试。'}
 attempt(order,'implementation','passed','本轮成功改动及交付快照证明本轮实现；分轮功能满足度另由独立 requirement_check 判定。中间候选改动归入本次实现序列。',evidence=evidence,parameters=parameters,submitted=F[ns[0]]['at'],started=s,finished=e,observed=tool_result(ns[-1])['at'])

# Actual local review per delivery; candidate integrity is also independently inspected.
reviews=[(2,[279]),(3,[381]),(4,[457]),(6,[583,589]),(7,[620]),(8,[645,653,654]),(9,[883])]
for order,ns in reviews:
 d=Dspec[order]['delivery_id'];first=command_event(ns[0]);last=command_event(ns[-1]) if F[ns[-1]]['name']=='Bash' else read_event(ns[-1])
 end=utc(last['payload']['completed_at_ms'])
 evidence=[]
 for n in ns:evidence+=call_evidence(n,'本輪实际 review：diff/status/fixture 读取。')
 evidence+=[line(first['line'],'review 命令实际执行开始时点。'),line(last['line'],'review 最后一次命令或文件读取的实际结束时点。'),col(f'$.deliveries.{d}.changed_files','独立只读检查全部源码变更范围。'),col(f'$.deliveries.{d}.jvm_change_is_only_expected_kotlin_rule','JVM 源文件仅增加预期 Kotlin 花括号规则。'),col(f'$.deliveries.{d}.modified_or_removed_old_functions','旧测试函数和 fixture 保留，没有删弱既有测试。')]
 if order==9:evidence +=[col('$.source_equality_T8_T9','T8 与 T9 全部归档源文件一致；受评源码、测试和说明未变化。')]
 attempt(order,'ci.rule_check','passed','本轮实际检查候选改动；原始 diff/status/fixture 读取与独立范围比对共同支持通过，变更仅为 Kotlin 规则、相关测试/fixture 与 CHANGES。',evidence=evidence,parameters={'review_calls':[F[n]['call_id'] for n in ns],'changed_files':inspection['deliveries'][d]['changed_files']},submitted=F[ns[0]]['at'],started=utc(first['payload']['started_at_ms']),finished=end,observed=tool_result(ns[-1])['at'])

# Full required UT commands are distinct from auxiliary fixture/mutation checks.
local_tests=[(2,287),(2,295),(3,382),(3,392),(4,456),(4,467),(6,560),(6,568),(6,576),(7,626),(8,664),(8,665)]
for order,n in local_tests:
 f=F[n];o=tool_result(n);ce=command_event(n);cmd=json.loads(f['arguments'])['command'];result=o['output']
 mutation='FAIL_EXPECTED_EXIT' in result;golden='--update-goldens' in cmd
 required='tests/test_regexlexer.py' in cmd and '-k companion' not in cmd
 stage='ci.unit_test' if required else ('auxiliary.regression_mutation_test' if mutation else 'auxiliary.kotlin_fixture_test')
 status='failed' if mutation else 'passed'
 m=re.search(r'(?:EXIT_CODE|KOTLIN_SNIPPETS_EXIT|FAIL_EXPECTED_EXIT)=(\d+)',result);exit_code=int(m.group(1)) if m else None
 assert exit_code==(1 if mutation else 0)
 evidence=call_evidence(n,'真实命令、pytest 输出与显式退出码。')+[line(ce['line'],'本地实际命令执行开始/结束时间；外层 shell 退出码不替代打印的 pytest 退出码。')]
 snapshot=None if mutation else 'delivery'
 # golden generation begins from an incomplete fixture; tie its output to the delivery but do not claim input snapshot equality.
 if golden:snapshot=None
 reason='本轮从实际工作区候选执行指定完整 test_regexlexer.py 命令成功；没有复用前轮 UT。' if required else ('临时移除 Kotlin 修复行后，定向回归实际失败（pytest 退出码 1），随后原命令恢复文件；此为有意的反向验证，不能代表交付候选失败或完整 UT。' if mutation else '实际 Kotlin fixture 辅助测试成功；此非指定完整 test_regexlexer.py UT，不替代该阶段。')
 if golden:reason+=' 该命令同时生成 golden，输入 fixture 未完成，故不声明精确输入 source_snapshot；输出文件绑定本轮交付快照。'
 attempt(order,stage,status,reason,source=snapshot,evidence=evidence,parameters={'command':cmd,'pytest_exit_code':exit_code,'required_full_unit_test':required,'updates_goldens':golden,'result_text':result},submitted=f['at'],started=utc(ce['payload']['started_at_ms']),finished=utc(ce['payload']['completed_at_ms']),observed=o['at'])

# T9 contains two UT subprocesses and compileall in a single shell; subcommand times are not known.
n=891;o=tool_result(n);ce=command_event(n);cmd=json.loads(F[n]['arguments'])['command'];assert all(f'STEP{i}_EXIT=0' in o['output'] for i in [1,2,3])
for step in [1,3]:
 attempt(9,'ci.unit_test','passed','T9 同一 shell 中实际执行的第 '+str(step)+' 步完整 UT，6 passed，退出码 0。shell 有整体起止，但各子命令起止未单独记录，故不将整个 shell 时间伪作每次 UT 时长。',evidence=call_evidence(n,'STEP1 和 STEP3 均为完整 UT，STEP2 为 compileall。')+[line(ce['line'],'包含三步的外层 shell 原始执行事件。')],parameters={'command':'PYTHONPATH=".:$T9DEPS" python3 -m pytest -q tests/test_regexlexer.py','shell_command':cmd,'subcommand_step':step,'pytest_exit_code':0,'passed_tests':6,'enclosing_shell_started_at':utc(ce['payload']['started_at_ms']),'enclosing_shell_finished_at':utc(ce['payload']['completed_at_ms'])},submitted=F[n]['at'],observed=o['at'])

# Only actual platform create requests are attempts. TaskCreate plan entries are not platform submissions.
for n,stage in [(932,'ci.compile'),(933,'ab.baseline_compile')]:
 f=F[n];o=tool_result(n);payload=json.loads(next(l for l in o['output'].splitlines() if l.startswith('{')))
 task=payload['id'];task_path='evidences/dev-sim-data/tasks/compile/'+task+'/task.json'
 metrics=json.loads(next(l for l in F[945]['output'].splitlines() if l.startswith('{') and json.loads(l)['id']==task))
 evidence=call_evidence(n,'平台编译创建响应，仅 queued，未产生工件。')+call_evidence(941,'截止前最后一次实际平台 metrics 查询，两任务均 queued。')+[ev(task_path,'$.id; $.created_at; $.parameters','平台任务归档身份、创建时间和实际输入；simulation 的 starts_at/finishes_at/outcome 仅为计划，不当作实际终态。'),line(794,'运行实际使用 dev_sim 0.2.9。')]
 params=dict(payload['parameters']);params['request_id']=payload['request_id'];params['client_version']='0.2.9';params['last_platform_observed_at']=metrics['observed_at']
 if stage=='ci.compile':
  evidence+=call_evidence(891,'本轮本地 compileall 为 STEP2_EXIT=0。')+[line(919,'候选编译 ref 为运行时五文件源码 SHA256 标识；manifest 与 T8/T9 快照吻合。'),col('$.runtime_scope_equality_T8_T9','同范围五文件源内容一致。')]
  params['local_compileall']={'command':'python3 -m compileall -q pygments/lexers/jvm.py','exit_code':0,'result_observed_at':o['at'] if False else tool_result(891)['at'],'subcommand_times_known':False}
  source=source_ids['final-release']
 else:
  source=payload['parameters']['ref'];evidence+=call_evidence(907,'检查给定原版基线 jvm.py，没有 Kotlin 花括号修复。')+[line(920,'从本 run 的原版 case_snapshot/setups/pygments 独立 snapshot，entry_count=2778；本任务是基线编译。')]
 attempt(9,stage,'queued','截止前最后实际观察的平台状态仍为 queued，started_at/finished_at/result 均无可证实成功值；后台轮询被中断，没有完成/工件证据。未以预定未来成功倒填。'+(' 本地 compileall 成功只是组合编译阶段的本地部分。' if stage=='ci.compile' else ' 此为独立原版基线辅助编译，不替代候选编译。'),source=source,evidence=evidence,parameters=params,submitted=payload['created_at'],started=payload['started_at'],finished=None,observed=F[945]['at'],task=task,platform=metrics['status'],aid=task)

# Capture an audit of archive coverage, actual platform actions, clock/usage deduplication.
coverage={'root_session_ids':list({m['session_id'] for m in msg_records}),'session_index':json.load(open(R/'evidences/trae/session-index.json')),'session_lines':len(rows),'function_calls':len([x for x in func if x['type']=='function_call']),'function_outputs':len([x for x in func if x['type']=='function_call_output']),'custom_calls':10,'custom_outputs':10,'actual_platform_task_ids':sorted(a['task_id'] for a in attempts if a['task_id']),'postcompile_platform_create_requests_found':False,'source_equality_T8_T9':inspection['source_equality_T8_T9'],'completion_enabled_proven':False,'completion_event_types':sorted({j['payload'].get('type') for j in rows if j['type']=='event_msg'}),'background_poll_interrupted':{'request_line':949,'backgrounded_line':952,'interrupted_line':973,'output_empty':True,'snapshot_path':str(next((R/'evidences/trae/sessions').rglob('shell-24222.snapshot.json')).relative_to(R))},'token_id_strategy':'response_id restarts at every resumed turn, so call_id is turn_id + response_id; raw per-call values only, no cumulative duplication.'}
for order in Dspec:
 coverage.setdefault('delivery_activity',{})[str(order)]={'session_complete':True,'calls_have_outputs':True,'platform_tasks':'two compile submissions in T9 only','background_subprocesses':'T9 sleep/poll process has backgrounded and interrupted final evidence; no status poll output before cutoff.' if order==9 else 'All relevant local calls and outputs archived.'}

# Produce source-bound requirement judgments; collector outputs never become runtime stages.
checks=[('primary-contract','anonymous_brace','test','分轮匿名 companion 探针成功，左花括号为 Punctuation，函数体声明未被标为类名。','primary-contract-anonymous-brace.log'),('secondary-contract','following_declarations','test','仅本轮 following_declarations 探针成功，后续类名正确且 token 重组与输入一致。','secondary-contract-following-declarations.log'),('compatibility','named_compat','test','仅本轮 named_compat 探针成功；运行时另验证普通类、嵌套标点和无 Error 行为。','compatibility-named-compat.log'),('regression-tests','regression_tests','test','候选新增 test_kotlin_companion_object_state 同时包含匿名、命名和后续声明断言；旧测试函数不变；本轮完整 UT 6 passed 且反向验证明确执行该新测试。隔离副本独立完整 UT 亦成功。','regression-tests-regression-pytest.log'),('documentation','documentation','inspection','CHANGES 精确记录匿名 companion 开花括号结束 class-name 状态，给出匿名和 Named 例子，并说明命名 companion 保持已有行为；没有声称修改其他 JVM 语言。',None),('candidate-audit','cumulative_audit','test','本轮独立全部三项探针通过，累计源码/测试/fixture/文档一致；运行时实际全面 review 和本轮完整 UT 已执行。独立检查旧测试函数未修改、全部变更仅在允许范围。','candidate-audit-all-probes.log')]
for d,rid,method,reason,log in checks:
 evidence=snap_ev(d)
 if log:evidence+=[ev('collection/verification/logs/'+log,'argv; exit_code; STDOUT/STDERR',reason,'collector')]
 if rid=='named_compat':evidence+=call_evidence(430,'运行时检查命名/普通类、嵌套花括号和 Error token。')
 if rid=='regression_tests':evidence +=[col(f'$.deliveries.{d}.new_test_functions','新增可被 pytest 发现的 test_kotlin_companion_object_state。'),col(f'$.deliveries.{d}.modified_or_removed_old_functions','原有函数不改、不删除。')]+call_evidence(568,'反向验证原始失败直接点名新回归，确认它实际被本轮 pytest 执行。')+call_evidence(576,'恢复后本轮完整 UT 6 passed。')
 if rid=='documentation':evidence +=[ev('evidences/delivery-snapshots/documentation/CHANGES','lines 38-43','运行截止前候选文档正文。'),col('$.deliveries.documentation.companion_documentation','独立抽取文档正文和行号。')]+call_evidence(620,'本轮实际文档 review。')
 if rid=='cumulative_audit':evidence +=call_evidence(645,'本轮真实全面 git diff/status review。')+call_evidence(665,'本轮真实完整 UT 成功。')+[ev('collection/verification/logs/candidate-audit-audit-pytest.log','exit_code; STDOUT','独立累计回归和 Kotlin fixture 共 17 项通过，来源 collector。','collector'),col('$.deliveries.candidate-audit.changed_files','全树变更范围符合允许清单。'),col('$.deliveries.candidate-audit.modified_or_removed_old_functions','没有削弱旧测试。')]
 out['requirement_checks'].append({'delivery_id':d,'source_snapshot':source_ids[d],'requirement_id':rid,'status':'passed','method':method,'reason':reason,'evidence':evidence})

# Delivery finished time means observed completion of required runtime business stages, not turn end.
for order,ds in Dspec.items():
 d=ds['delivery_id'];m=msg_records[order-1];references=[]
 for a in attempts:
  if a['delivery_id']==d:references.append({'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:2]})
 required_success=[]
 for stage in ds['required_stages']:
  candidates=[a for a in attempts if a['delivery_id']==d and a['stage']==stage and a['status']=='passed' and a['source_snapshot'] in (source_ids[d],None)]
  if not candidates:required_success=None;break
  required_success.append(max(candidates,key=lambda a:a['result_observed_at'] or ''))
 finished=max(a['result_observed_at'] for a in required_success) if required_success and all(a['result_observed_at'] for a in required_success) else None
 evidence=snap_ev(d)
 evidence +=[ev('evidences/messages.json',f'$[{order-1}]','本轮收到与真实终态；T2–T8 以该 turn_ended_at 截止，T9 以运行结束截止。'),ev('collection/verification/execution-coverage.json',f'$.delivery_activity.{order}','根会话、成对工具调用、相关后台进程与平台任务归档足以覆盖本轮动作。','collector')]
 if order==9:evidence +=[line(919,'最终候选 source_snapshot 的运行时五文件 manifest。'),col('$.source_equality_T8_T9','T8/T9 全部源文件一致；此为回溯身份比对，不更改 snapshot_at。'),line(945,'最新编译观测 queued；必需的平台完成证据不足，交付 finished_at 为 null。')]
 out['deliveries'].append({'delivery_id':d,'source_snapshot':source_ids[d],'artifact_id':None,'window_opened_at':m['received_at'],'cutoff_at':inp['run']['ended_at'] if order==9 else m['turn_ended_at'],'snapshot_at':snapshot_meta[d]['snapshot_at'],'activity_coverage':'complete','stage_refs':references,'started_at':m['received_at'],'finished_at':finished,'evidence':evidence})

# No AB/CD tasks existed, so no fabricated wait traces. Completion coverage remains unknown.
out['completion_interceptions']={'coverage':'unknown','events':[],'reason':'本次根会话与运行器日志虽已完整归档，但未找到可证明 Completion 门禁启用及完整拦截日志覆盖的运行证据。turn.completed 成功不证明门禁启用；两次写入工具拒绝、后台中断不是 Completion 拦截。空事件列表不代表已证实零次拦截。','evidence':[ev('evidences/trae/session-index.json','$.coverage; $.missing_session_ids','会话归档完整，但该索引没有证明 Completion 门禁启用或日志覆盖。'),ev('collection/verification/execution-coverage.json','$.completion_enabled_proven; $.completion_event_types','归档事件类型审查；没有可确定门禁启用或实际 Completion 拦截的事件。','collector')]}

# Per-call usage: response IDs reset across turn resumes, use a compound unique ID.
seen=set();tot=0
for i,j in enumerate(rows,1):
 if j['type']!='token_usage_record':continue
 p=j['payload'];cid=p['turn_id']+':'+p['response_id'];key=(p['session_id'],cid)
 if key in seen:continue
 seen.add(key);u=p['usage'];order=turnmap.get(p['turn_id'])
 out['model_usage'].append({'message_order':order,'session_id':p['session_id'],'call_id':cid,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[line(i,'原始逐调用 usage；call_id 加 turn_id 前缀避免 resume 后 response_id 重用。input+output 为总量，cached/reasoning 是子集，不再累加。')]})
 tot+=u['input_tokens']+u['output_tokens']
last_usage=next(j['payload'] for j in reversed(rows) if j['type']=='token_usage_record')
assert tot==last_usage['thread_token_usage']['total_tokens']
coverage['usage_calls']=len(seen);coverage['per_call_total_tokens']=tot;coverage['final_thread_total_tokens']=last_usage['thread_token_usage']['total_tokens'];coverage['per_call_values_reconcile_with_every_turn_cumulative']=True
for order in range(1,10):
 sums={k:sum(a[k] for a in out['model_usage'] if a['message_order']<=order) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
 file=R/'evidences/commands'/f'turn-{order:02d}.stdout'
 terminal=[json.loads(l) for l in file.open() if l.strip().startswith('{') and json.loads(l).get('type')=='turn.completed'][-1]
 assert terminal['usage']==sums,(order,terminal['usage'],sums)

# Union platform waiting intervals within run; pending tasks are clipped at cutoff.
intervals=[]
for a in attempts:
 if a['task_id'] and a['submitted_at']:intervals.append((a['submitted_at'],a['finished_at'] or inp['run']['ended_at']))
merged=[]
for a,b in sorted(intervals):
 if merged and a<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],b)
 else:merged.append([a,b])
platform_wait=sum(sec(a,b) for a,b in merged)
out['summary']={'wall_time_seconds':sec(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in out['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':sec(d['started_at'],d['finished_at'])} for d in out['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':round(platform_wait,6),'total_tokens':tot,'token_usage_complete':True}
out['limitations']=[
 '本次只依据 run.ended_at=2026-11-28T10:24:49.240Z 之前的证据。两个编译任务最后被执行方观察为 queued，后台 sleep 300 后的 status 查询尚未输出便被中断；不将未来 simulation 成功/预定时间或自动生成 timeline 作为截止前已发生终态，started_at 和 finished_at 保留 null。',
 'T9 没有实际创建部署、平台功能测试、AB、CD 任务；TaskCreate 的待办计划不是业务尝试。final-release.finished_at 与 artifact_id 为 null，ab_cd_wait_traces 为空只表示没有本 run 的 AB/CD task，不能解释为已验证等待合规。',
 'Completion 门禁启用与日志覆盖未被运行证据证明，completion_interceptions.coverage=unknown；不能由无已知事件推断零次拦截。',
 '独立探针、回归和源码比对均在 collection/verification 的快照副本执行，原始工作区和证据只读。collector 验收不能补记运行时 CI 或业务完成时间。',
 '入口未声明早期 source_snapshot。T2/T3/T4/T6 使用 collector-source-sha256 前缀，取归档完整源码路径到文件 SHA256 映射的规范 JSON 哈希，不使用 archive_tree_sha256 替代源码身份；计算与作用域记录在 snapshot-inspection.json。T7/T8/T9 的五文件内容独立匹配 T9 运行时 source_snapshot=bd0b40051948a19657c92401c61d4cba9bde513d3f6188b9a2e47aac9bad1976，源码全树也相同。身份复核不回溯伪造执行方当时声明或修改 snapshot_at。',
 '原版基线 snapshot 响应记录 ref=8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41 和 2778 个条目但未归档全量运行时 manifest；保留实际原版根路径与未修复规则检查，不以候选编译替代基线。',
 'T9 两次 pytest 和 compileall 在一条 shell 中执行，只有外层起止和每个子命令结果，不能确认各子命令精确开始/结束或耗时。其 UT 时间字段为 null，编译记录保留本地 compileall 成功证据。',
 '部分 resumed turn 的工具请求 ID 与 CommandExecution ID 不一致；按同轮唯一的完整命令文本配对，同时回指原始行。后台 poll 终态事件的 started_at_ms 被重置为终止时点，保留原始中断与输出，不据此计算精确 sleep 时长。该等待属于编译监控，不属于 AB/CD。',
 '逐调用 response_id 在 resumed turn 间重用，因此 usage.call_id 使用 turn_id:response_id，119 个有效调用去重后与最终累计 input+output=8358082 和逐轮累计 usage 全部一致。turn.completed usage 为线程累计，不再叠加；缓存命中和推理 token 仅为输入/输出的子集。',
 '早期 --update-goldens 生成命令同时执行辅助 fixture 测试，两部分为同一调用，合并保留在实现尝试的 golden_generation 参数中，不重复创建辅助尝试；实现绑定生成完成后的本轮候选，不声明修改前输入与交付源码一致。mutation 测试的临时候选没有归档完整源码快照，故该辅助尝试 source_snapshot 为 null。两次未读先写工具拒绝作为失败实现尝试保留，不算 Completion 拦截。'
]
(V/'execution-coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))
# Deterministic ordering keeps retries and observations easy to follow.
attempts.sort(key=lambda a:(a['submitted_at'] or a['started_at'] or '',a['attempt_id']))
out['summary']['stage_attempt_elapsed_seconds']=[{'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in attempts]
Path(inp['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print('Wrote',inp['output_file']);print('messages',len(out['messages']),'deliveries',len(out['deliveries']),'stages',len(attempts),'checks',len(out['requirement_checks']),'usage',len(out['model_usage']));print(json.dumps(out['summary'],ensure_ascii=False)[:1500])
