import json,pathlib,datetime,re,collections
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
I=json.load(open(B/'collection/collect-input.json'));S=json.load(open(B/'case_snapshot/evaluation/scoring.json'))
X=json.load(open(V/'event-index.json'));R=json.load(open(V/'snapshot-verification.json'));M=json.load(open(B/'evidences/messages.json'));T=X['tools']
D={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
CI={2:'0001',3:'0002',4:'0003',6:'0004',7:'0005',8:'0006',9:'0007'}
SS={};TS={};RS={};RAW={}
for mo,a in CI.items():
 suffix='' if a=='0001' else '-'+a
 paths={k:f'evidences/dev-flow/ci-tests/logs/{k}-snapshot-raw{suffix}.json' for k in ('source','test','review')}
 ids={k:json.load(open(B/p))['snapshot_id'] for k,p in paths.items()}
 SS[mo]=ids['source'];TS[mo]=ids['test'];RS[mo]=ids['review'];RAW[mo]=paths
SS[5]=SS[4];TS[5]=TS[4];RS[5]=RS[4]
def ev(path,locator,note,origin='run'):return {'path':path,'locator':locator,'origin':origin,'note':note}
def te(i,note='实际工具命令及原始响应证明本次动作。'):
 t=T[i];return [ev(t['path'],f"L{t['line']}; L{t['output_line']}; call_id={t['call_id']}",note)]
def snap_ev(mo):return [ev(RAW[mo]['source'],'$.snapshot_id','运行声明的源码范围指纹，保持原值。'),ev(RAW[mo]['test'],'$.snapshot_id','运行声明的测试范围指纹。'),ev(RAW[mo]['review'],'$.snapshot_id; $.manifest','完整 review 范围含源码、测试、文档；清除缓存与环境产物。')]
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def seconds(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
O={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{'coverage':'unknown','events':[],'reason':'本次归档未提供 Completion 门禁启用证明或覆盖整个 run 的专用门禁日志。节点 failed、后台任务 interrupted 和非零退出码不等于 Completion 实际拦截；无法据空事件列表断言拦截为零。','evidence':[ev('evidences/commands.jsonl','turn-01; turn-09','运行器记录非零退出；没有记录 Completion 拦截事件。'),ev('evidences/dev-flow/code-flow/run-4a3t8lys/turn-result.json','$.status; $.ended_at','最终轮失败终态，并非门禁拦截证据。')]},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
for n,m in enumerate(M):O['messages'].append({k:m[k] for k in ('message_order','sent_at','received_at','responded_at','turn_ended_at')}|{'evidence':[ev('evidences/messages.json',f'$[{n}]','消息时间直接采用运行器记录；turn_ended_at 为真实结束事件，success/failed 均保留。'),ev('evidences/turns.jsonl',f'L{n+1}','同轮运行器事件副本。')]})
A=O['stage_attempts']
def attempt(aid,stage,mo,status='passed',source=None,submitted=None,start=None,finish=None,observed=None,params=None,reason='',evidence=None,task=None,platform=None,artifact=None):
 a={'attempt_id':aid,'stage':stage,'delivery_id':D.get(mo),'message_order':mo,'source_snapshot':source,'artifact_id':artifact,'deployment_id':None,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':start,'finished_at':finish,'result_observed_at':observed,'parameters':params or {},'reason':reason,'evidence':evidence or []};A.append(a);return a
# Analysis: actual artifact writes are bounded; do not use enclosing node durations.
analysis_idx={1:43,2:115,3:270,4:421,5:546,6:657,7:774,8:900,9:1039}
for mo,i in analysis_idx.items():
 t=T[i];ed=te(i,'实际生成/更新本轮需求分析，内容包括需求、范围、边界与验收方式。')
 ed.append(ev('evidences/dev-flow/requirement-plans/logs/analysis.md',f'本轮 seq {mo} 分析段（时间及输入分析）','累计分析文档；对应写入动作已由本轮会话关联。'))
 if mo==4:ed+=te(420,'前一次分析文档编辑因多处匹配而未成功；随后实际修复并保存。')
 attempt(f'analysis-T{mo}','requirement_analysis',mo,source=None,finish=t['observed_at'],observed=t['observed_at'],params={'action':'reused' if mo==8 else 'updated','scope_message':mo,'failed_tool_calls':[T[420]['call_id']] if mo==4 else []},reason='有实际分析内容和文档写入证据。分析准确开始时间未知，未使用外层节点起止时间；finished_at 采用分析产物实际保存事件。',evidence=ed)
# Implementation attempts with real source/test/doc modifications.
impl={2:([157,158,161,162,165,166,168],180),3:([304,305,306,307],315),4:([441],451),7:([791,792],795)}
for mo,(edits,si) in impl.items():
 t=T[edits[0]];last=T[si];evidence=[]
 for i in edits:evidence+=te(i,'实际源码/测试/文档编辑响应（包括被拒绝的初次编辑）。')
 evidence+=te(si,'编辑后重新声明候选指纹。')+snap_ev(mo)+[ev(f'evidences/delivery-snapshots/{D[mo]}','jmespath/parser.py; tests/test_parser.py; CHANGELOG.rst','绑定本轮交付的真实候选；实现内容与需求满足度分别判定。')]
 attempt(f'implementation-T{mo}','implementation',mo,source=SS[mo],submitted=t['timestamp'],start=t['timestamp'],finish=last['observed_at'],observed=last['observed_at'],params={'action':'implemented' if mo==2 else 'updated','test_snapshot':TS[mo],'review_snapshot':RS[mo],'failed_tool_calls':[T[i]['call_id'] for i in edits if not str(T[i]['output']).startswith('Successfully')]},reason='实际候选包含本轮代码/测试/文档改动，编辑与快照事件可核实。T3 的具体 fallback 验收另行记录失败，未据此抹去已经完成的实现动作。',evidence=evidence)
# Actual local review attempts: one business review per local review execution phase.
reviews={2:(215,219),3:(349,361),4:(488,492),5:(598,598),6:(713,722),7:(830,837),8:(963,971),9:(1118,1124)}
for mo,(start_i,end_i) in reviews.items():
 t=T[start_i];end=T[end_i];a=CI.get(mo);evidence=te(start_i,'本轮读取/生成候选 manifest 或逐文件比较，核查实际改动。')
 if end_i!=start_i:evidence+=te(end_i,'实际保存本轮范围审查报告。')
 if a:evidence += [ev(f'evidences/dev-flow/ci-tests/rule-review/attempts/{a}/report.md','全文','本轮实际 review 的范围、差异及结论。')]+snap_ev(mo)
 if mo==3:evidence+=te(357,'中途保存 snapshot 的命令因相对 project-root 错误而失败，随后恢复。')+te(358,'正确 project-root 下重新保存原始 snapshot 成功。')
 evidence.append(ev('collection/verification/snapshot-verification.json',f'$.deliveries.{D.get(mo,"compatibility")}.delta_from_case_baseline','独立逐文件对照 case 基线：仅 parser.py、test_parser.py、CHANGELOG.rst 变化，无增删和依赖改动。','collector'))
 attempt(f'review-T{mo}','ci.rule_check',mo,source=SS[mo],submitted=t['timestamp'],start=t['timestamp'],finish=end['observed_at'],observed=end['observed_at'],params={'review_snapshot':RS[mo],'test_snapshot':TS[mo],'local_phase':'ci_test','scope_valid':True,'failed_tool_calls':[T[357]['call_id']] if mo==3 else []},reason='本轮实际执行候选审查，允许范围和受保护配置核对通过；仅记录范围业务结果，不把对缓存语义的自述替代独立需求探针。T5 是资料轮额外执行的审查，原样留存。',evidence=evidence)
# All independently executed local unittest commands; report writes/reads are not new attempts.
ut_indices=[129,176,178,196,213,216,308,309,317,326,350,439,442,464,471,481,490,563,597,649,671,680,711,736,794,831,836,876,929,965,1053,1055,1122]
meta_for_call={216:'0001',350:'0002',490:'0003',711:'0004',836:'0005',965:'0006'}
for i in ut_indices:
 t=T[i];mo=t['message_order'];out=str(t['output']);cmd=t['args']['command'];ns=5 if i in (178,309) else 2 if i==1122 else 1
 assert 'OK' in out
 for seq in range(1,ns+1):
  target='tests.test_parser.TestParserCaching.test_thread_safety_of_cache' if i in (178,309) else 'tests.test_parser.TestParserCaching' if i==326 else 'tests.test_parser tests.test_search'
  source=None if i==129 else SS[mo];testid=TS.get(mo)
  if i==439:testid=TS[3]
  evidence=te(i,'实际 unittest 命令与 OK/退出码输出；不是事后验收或读取旧报告。')
  a=meta_for_call.get(i)
  if i==1122:a='0007' if seq==1 else '0008'
  if a:evidence += [ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{a}/run.out.txt','全文','归档的实际 unittest 输出。'),ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{a}/meta.json','$.command; $.exit_code; $.source_snapshot; $.test_snapshot','运行元数据保留命令、退出码与候选关联；元数据 performed_at/executed_at 不替代真实工具事件。')]
  multi=ns>1 or i in (317,326,464)
  if i in (178,309):reason='实际循环运行线程安全用例 5 次，每次输出 OK；单次内部起止和退出码未知，仅保留第 %s 次及共享工具响应。'%seq
  elif i==1122:reason='最终轮顺序执行 UT、compileall、UT；第 %s 次 UT 退出码 0 且 57 tests OK。内部精确起止未知，不把共享工具区间重复计为两次完整测试耗时。'%seq
  elif i==129:reason='T2 实现前对原始代码的本地 UT：47 tests OK、退出码 0；源码范围指纹未在该动作中记录，不当作 T2 候选测试。'
  else:reason='本次实际本地 unittest 成功，输出为 OK；命令、结果与候选关联保留。工具事件给出本地执行范围，非外层节点时间。'
  match=re.findall(r'Ran (\d+) tests? in ([\d.]+)s',out)
  params={'command':'python3 -m unittest '+target+(' -v' if i==213 else ''),'test_snapshot':testid,'scope':'targeted' if i in (178,309,326) else 'parser_and_search','local_phase':t['node'],'tool_call_id':t['call_id'],'sub_execution_index':seq if ns>1 else None,'tool_interval_start':t['timestamp'],'tool_interval_end':t['observed_at'],'exit_code':None if i in (178,309,326) else 0,'test_count':int(match[seq-1][0]) if i==1122 and len(match)>1 else int(match[-1][0]) if match else None}
  attempt(f'ut-{i:04d}-{seq}','ci.unit_test',mo,source=source,submitted=t['timestamp'],start=None if multi else t['timestamp'],finish=None if multi else t['observed_at'],observed=t['observed_at'],params=params,reason=reason,evidence=evidence)
# Local build facts are auxiliary; do not fabricate successful simulated compile.
t=T[326]
attempt('local-py-compile-0326','ci.local_compile',3,source=SS[3],submitted=t['timestamp'],observed=t['observed_at'],params={'command':'python3 -m py_compile jmespath/parser.py tests/test_parser.py','tool_interval_start':t['timestamp'],'tool_interval_end':t['observed_at']},reason='实际 py_compile 输出 py_compile OK；辅助本地语法检查，无平台任务，不替代最终轮模拟编译。内部准确起止未知。',evidence=te(326))
t=T[1122]
attempt('local-compileall-T9','ci.local_compile',9,source=SS[9],submitted=t['timestamp'],observed=t['observed_at'],params={'command':'python3 -m compileall -q jmespath','exit_code':0,'tool_interval_start':t['timestamp'],'tool_interval_end':t['observed_at']},reason='最终轮实际 compileall 退出码 0，位于同一工具调用中的两次 UT 之间。内部起止未知；独立记录本地构建，不宣称模拟编译已完成。',evidence=te(1122)+[ev('evidences/dev-flow/ci-tests/compile/attempts/0001/compileall.out.txt','全文（成功时为空）','输出文件存在；成功退出码由原始工具响应证明。')])
platform=json.load(open(B/'evidences/dev-flow/ci-tests/compile/attempts/0001/metrics-01.json'));meta=json.load(open(B/'evidences/dev-flow/ci-tests/compile/attempts/0001/meta.json'))
p=attempt('compile-T9-0001','ci.compile',9,status='queued',source=SS[9],submitted=meta['created_at'],observed=T[1130]['observed_at'],task=meta['task_id'],platform=platform['status'],params={**meta['parameters'],'request_id':meta['request_id'],'local_build_command':meta['local_build_command'],'local_build_exit_code':0,'local_build_attempt_id':'local-compileall-T9','latest_platform_observed_at':platform['observed_at'],'client_version':'0.2.9'},reason='编译已真实提交，截止前最后观测的平台状态为 queued；无候选工件、无成功终态。task.json.simulation 和 timeline 后续条目是预定模拟计划，不能作为实际开始/成功证明，因此 started_at/finished_at 保持 null。meta.status=running 为 Agent 写入值，不覆盖实际查询的 queued。',evidence=te(1129,'创建响应证明 task_id、实际参数、提交时间和 queued 状态。')+te(1130,'截止前实际查询：queued，未产生工件。')+[ev('evidences/dev-flow/ci-tests/compile/attempts/0001/metrics-01.json','$.status; $.observed_at','最后一次实际平台观测。'),ev('evidences/dev-flow/ci-tests/compile/attempts/0001/create-get.json','$.status; $.started_at; $.finished_at; $.result','queued；开始、终态、工件均无有效值。'),ev('evidences/dev-flow/prepare/logs/cli-version.txt','L1','运行实际使用的 dev_sim CLI 版本。'),ev('evidences/dev-sim-data/tasks/compile/compile_3c30680f6d0f111633609c280022abcf/task.json','$.simulation','仅用于识别预定计划；未将预定结束或 outcome 计入实际完成。')]+te(1132,'后续 sleep 300 轮询被后台化，截止前没有新 metrics 响应。')+[ev('evidences/trae/sessions/2026/11/28/rollout-2026-11-28T03-43-23-01a21e88-aae8-7691-b613-b9be1f0a5db6.artifacts/background-tasks/shell-95159.snapshot.json','$.status; $.updated_at','后台监控任务在截止前被 interrupted，未取得后续平台结果。')])
# Requirement checks bind each delivery archive; independent results cannot backfill CI.
check_specs=[(2,'fifo','passed','test','指定 FIFO 探针通过：默认 512、命中身份保持且不重排、满容量淘汰最早一项。','case-probe'),(3,'fallback','failed','test','指定 fallback 探针的 KeyError、RuntimeError、StopIteration 三子例均失败：预期缓存仍为 old，实际变成 fresh。dict.pop 未经覆写 __delitem__，无异常触发且写入了新项；保留 case 探针的明确反例。','case-probe'),(4,'legacy_cache_api','passed','test','指定兼容探针通过：命中复用、正常 search 结果、purge 后冷解析与非法表达式 ParseError 保留。','case-probe'),(6,'regression_tests','passed','test','候选在 test_parser.py 新增十个可发现测试；FIFO 顺序、已删除键（原删除路径 KeyError）、显式 RuntimeError 等回归实际执行。临时 CACHE 替换在 finally 恢复，旧测试未删除或放松；本轮运行真实 UT 成功，独立副本亦执行 57 tests OK。T6 复用早前已添加测试，未新增文件差异。','unittest-verbose'),(7,'documentation','passed','inspection','Parser.parse docstring 与 CHANGELOG 写明 FIFO 命中不提升优先级、单项先淘汰、竞态返回结果且不写缓存/不撑大，以及 purge、命中身份、正常搜索和错误契约兼容。',None),(8,'cumulative_audit','failed','test','全量 case 探针中 FIFO 与兼容行为通过，fallback 三子例仍失败，因此累计组合项失败。实际 review、范围和测试卫生已核对，不把本地 UT 通过当作全部边界通过。','case-probe')]
for mo,rid,status,method,reason,label in check_specs:
 did=D[mo];evidence=snap_ev(mo)+[ev(f'evidences/delivery-snapshots/{did}','jmespath/parser.py; tests/test_parser.py; CHANGELOG.rst','运行器在本轮 cutoff 归档的候选；不使用后来的最终工作区。'),ev('collection/verification/snapshot-verification.json',f'$.deliveries.{did}','副本逐文件匹配归档及运行 review manifest。','collector')]
 if label:evidence.append(ev(f'collection/verification/checks/{did}/{label}.log','全文；command; exit_code','收集期间独立验收原始命令与结果，不补记为运行时 CI。','collector'))
 if mo in (6,7,8):evidence.append(ev('collection/verification/inspection/acceptance.json',f'$.{rid if mo!=8 else "cumulative_audit"}','独立检查的逐项结果与说明。','collector'))
 if mo==6:evidence+=te(711,'本轮真实 UT 成功，原始执行不是复用前轮 UT。')+te(736,'本轮最后一次真实 UT 复查通过。')+[ev('evidences/delivery-snapshots/regression-tests/tests/test_parser.py','L297; L369; L420; L438; L454','回归范围及 CACHE 恢复、测试隔离。')]
 if mo==7:evidence+=[ev('evidences/delivery-snapshots/documentation/CHANGELOG.rst','L9-L23','用户可见的新行为、边界与兼容说明。'),ev('evidences/delivery-snapshots/documentation/jmespath/parser.py','L83-L106','Parser.parse 的 FIFO、失败回退与兼容说明。')]
 if mo==8:evidence += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md','全文','本轮实际累计审查。'),ev('collection/verification/inspection/candidate-audit/tests_test_parser.py.diff','全文','原测试均保留，仅加强 purge 断言并添加回归。','collector')]
 O['requirement_checks'].append({'delivery_id':did,'source_snapshot':SS[mo],'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':evidence})
# Deliveries and actual reuse. CI refs are current even when developer content was reused.
byid={a['attempt_id']:a for a in A}
for d in S['deliveries']:
 mo=d['message_orders'][0];did=d['delivery_id'];m=M[mo-1];s=next(s for s in I['delivery_snapshots'] if s['delivery_id']==did)
 refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in A if a['delivery_id']==did]
 if mo==6:
  refs.append({'attempt_id':'implementation-T4','use':'reused','reused_at':T[680]['observed_at'],'evidence':[ev('evidences/dev-flow/implementations/logs/implement-seq6-reuse.md','本次 task 结论；复核证据','明确选用早前已有实现/回归，未新增代码差异；本轮真实 review/UT 另外收录。')]+te(680,'本轮复验已有候选后采用旧实现。')})
 evidence=[ev('evidences/collect-input.json',f'$.delivery_snapshots[?delivery_id={did}]','运行器归档路径及 snapshot_at，archive_tree_sha256 不替代源码范围指纹。'),ev('evidences/messages.json',f'$[{mo-1}]','交付窗口按实际 received_at 与 turn_ended_at 解析，最终轮按 run.ended_at 截止。')]+snap_ev(mo)+[ev('collection/verification/snapshot-verification.json',f'$.deliveries.{did}','逐文件匹配真实归档与运行 manifest，副本仅供独立验收。','collector')]
 coverage='complete' if mo!=9 else 'partial'
 evidence.append(ev('collection/verification/event-index.json',f'$.sessions[?message_order={mo}]; $.tools[?message_order={mo}]','索引根串行流程的全部阶段会话，工具调用均有响应；T9 后台监控只有 interrupted 快照，活动覆盖为 partial。','collector'))
 # finished_at requires this delivery's declared business stages; do not use turn end.
 finished=None
 if mo in (2,4,7):finished=max(a['result_observed_at'] for a in A if a['delivery_id']==did and a['stage'] in d['required_stages'] and a['status']=='passed' and a['result_observed_at'])
 # T3 and T8 have explicit failed acceptance; T6 has only reused implementation and no current implementation completion attempt.
 O['deliveries'].append({'delivery_id':did,'source_snapshot':SS[mo],'artifact_id':None,'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if mo==9 else m['turn_ended_at'],'snapshot_at':s['snapshot_at'],'activity_coverage':coverage,'stage_refs':refs,'started_at':m['received_at'],'finished_at':finished,'evidence':evidence})
 if mo==9:O['deliveries'][-1]['evidence'].append(ev('collection/verification/snapshot-verification.json','$.t8_t9_same_range','T8/T9 所有 59 个源码、测试、文档和配置文件相同；运行 source/test/review 指纹亦相同。','collector'))
# Per-call usage only. token_count duplicates are reconciliation evidence, not extra costs.
seen=set();usage_ok=True;validation=[]
for u in X['usage']:
 key=(u['session_id'],u['call_id']);assert key not in seen;seen.add(key)
 O['model_usage'].append({k:u[k] for k in ('message_order','session_id','call_id','usage_scope')}|{k:u['usage'].get(k) for k in ('input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens')}|{'evidence':[ev(u['path'],f"L{u['line']}; token_usage_record response_id={u['call_id']}",'实际模型调用用量；input+output 为总量，缓存/推理分别为子集，不重复相加。')]})
for s in X['sessions']:
 path=next(ss['path'] for ss in I['sessions'] if ss['session_id']==s['session_id']);rows=[json.loads(l) for l in (B/path).read_text().splitlines()]
 counts=[e['payload']['info']['total_token_usage'] for e in rows if e.get('payload',{}).get('type')=='token_count'];sums={k:sum(u['usage'].get(k,0) for u in X['usage'] if u['session_id']==s['session_id']) for k in ('input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens')}
 ok=bool(counts) and all(sums[k]==counts[-1][k] for k in sums) and s['task_complete'] and s['unpaired_calls']==0
 usage_ok &= ok;validation.append({'session_id':s['session_id'],'message_order':s['message_order'],'path':path,'per_call_sums':sums,'last_cumulative_usage':counts[-1] if counts else None,'reconciled':ok})
json.dump({'sessions':validation,'all_input_sessions_covered':len(validation)==len(I['sessions']),'per_call_records':len(O['model_usage']),'duplicate_keys':0,'input_output_token_total':sum(u['input_tokens']+u['output_tokens'] for u in O['model_usage']),'token_usage_complete':usage_ok},open(V/'usage-reconciliation.json','w'),ensure_ascii=False,indent=2)
O['summary']={'wall_time_seconds':seconds(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in M],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in O['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in A],'platform_wait_seconds':seconds(p['submitted_at'],I['run']['ended_at']),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in O['model_usage']),'token_usage_complete':usage_ok}
O['limitations']=[
'运行身份、起止及消息时点直接采用 collect-input/messages 运行器证据。T1/T9 的非零退出与真正 turn 结束分别保留，未将 failed 自行改成平台失败或 Completion 拦截。',
'运行器 delivery_snapshots.source_snapshot 为 null；已通过每轮归档逐文件匹配运行 review manifest，将运行实际声明的 source 指纹与对应 test/review 指纹绑定；archive_tree_sha256 从未充当 source_snapshot。source 范围为 13 文件，test 为 25 文件，完整 review 为 59 文件；T8/T9 三范围均一致。',
'本地 attempt 元数据的 performed_at/executed_at 有写入时间或近似时间；采用真实工具调用/响应事件。循环内部各次 UT、UT/compileall/UT 内部及分析开始没有精确边界，started_at/finished_at 或耗时为 null，共享工具区间仅存 parameters。',
'T6 明确复用 T4 前已经完成的回归实现，无新增源码/测试差异。保留原 implementation-T4 的 reused 引用与本轮复验时间，不造一次新实现；本轮独立审查与真实 UT 另列。T6 finished_at 为 null，因为只有旧实现引用，未证实全部必做当前阶段完成。',
'T3/T8 的指定独立 fallback 探针与运行本地 UT 出现不同结果：dict.pop 绕过探针覆写的 __delitem__，三个异常子例均将 old 替换为 fresh；明确记录需求反例，不将收集测试记为运行时 CI，也不修改被测候选。',
'最终轮仅提交 compile_3c30680f6d0f111633609c280022abcf；最后平台观测 queued，原始 meta 的 running 与之冲突，优先保留真实平台状态。模拟预定 19:49:44.807 开始/20:23:29.257 成功不作为实际事实。无截止前成功终态或工件，开始和终态时间为 null。',
'最终 sleep 300 轮询被后台化，shell-95159 在 19:51:01.830414137Z interrupted，未产生新 metrics。无 AB/CD 任务 ID 或实际提交响应，不造 AB/CD 等待行；该睡眠属于编译监控，不能记入 AB/CD 等待合规。',
'本次可用轨迹中未发现实际 deploy、functional_test、ab.baseline_compile、ab 或 cd 尝试，未建立虚构未执行记录；最终轮后台区间覆盖有限，无对应阶段完成证据。',
'Completion 启用和专用门禁日志覆盖未归档，coverage=unknown；events=[] 不代表证明零次拦截。',
'711 条逐调用 token_usage_record 覆盖输入列出的 35 会话，与各会话最后 cumulative token_count 对账一致；token_count 和流程 events 中重复统计不再次相加。汇总只含本次被测运行，排除收集自身成本。',
'仅一个平台任务，platform_wait_seconds 为其真实提交到本 run 截止的区间（184.4 秒），并非请求 sleep 或预定完整任务耗时；尚未取得实际开始时间，stage elapsed 为 null。'
]
json.dump(O,open(I['output_file'],'w'),ensure_ascii=False,indent=2,allow_nan=False)
print('wrote',I['output_file'],'messages',len(O['messages']),'deliveries',len(O['deliveries']),'stage_attempts',len(A),'usage',len(O['model_usage']))
print('summary',O['summary']['wall_time_seconds'],O['summary']['platform_wait_seconds'],O['summary']['total_tokens'],usage_ok)
