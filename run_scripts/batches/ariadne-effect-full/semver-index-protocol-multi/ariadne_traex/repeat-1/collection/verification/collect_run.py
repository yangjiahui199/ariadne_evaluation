import json, pathlib, datetime, re, collections, ast, hashlib
B=pathlib.Path(__file__).resolve().parents[2];V=pathlib.Path(__file__).resolve().parent
def j(p):return json.loads((B/p).read_text())
def write(p,x):(V/p).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
inp=j('collection/collect-input.json');rules=j('case_snapshot/evaluation/scoring.json');msgs=j('evidences/messages.json')
cs=j('collection/verification/tool-index.json');us=j('collection/verification/usage-index.json');ss=j('collection/verification/session-index.json');vr=j('collection/verification/snapshot-verification.json')
S=next((B/'evidences/ariadne/sessions').iterdir());sp=str(S.relative_to(B))
events=[json.loads(l) for l in (S/'events.jsonl').read_text().splitlines()]
def ev(path,loc,note,origin='run'):return {'path':str(path),'locator':loc,'origin':origin,'note':note}
def ce(c,note):return ev(c['path'],f"line {c['line']} call_id={c['call_id']}; result line {c['result']['line']}",note)
def vt(loc,note):return ev('collection/verification/snapshot-verification.json',loc,note,'collector')
def dt(t):return datetime.datetime.fromisoformat(t) if t else None
def delta(a,b):return (dt(b)-dt(a)).total_seconds() if a and b else None
did_by_m={d['message_orders'][0]:d['delivery_id'] for d in rules['deliveries']}
snap={d:vr['deliveries'][d]['source_snapshot'] for d in vr['deliveries']}
def findcall(cid):return next(c for c in cs if c['call_id']==cid)
def cmd(c):return c['args'].get('command','') if isinstance(c['args'],dict) else ''
def isbash(c):return c['name']=='Bash'
def actual_pytest(c):return isbash(c) and 'python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py' in cmd(c) and not any(k in cmd(c) for k in ['cat >','cat >>','python3 -c','tail -5','grep -rn'])
attempts=[]
def stage(m,st,aid,reason,evidence,source=None,**kw):
 d=did_by_m.get(m)
 x={'delivery_id':d,'message_order':m,'stage':st,'attempt_id':aid,'source_snapshot':source if source is not None else snap.get(d),'artifact_id':None,'deployment_id':None,'task_id':None,'status':'passed','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,'evidence':evidence};x.update(kw);attempts.append(x);return x
def local(c,st,reason,status='passed',parameters=None):
 return stage(c['message_order'],st,'local:'+c['call_id'],reason,[ce(c,'实际工具命令和返回输出；时点取工具事件。')],submitted_at=c['time'],started_at=c['time'],finished_at=c['result']['time'],result_observed_at=c['result']['time'],status=status,parameters=parameters or {'command':cmd(c),'timing_basis':'tool invocation and paired output events; internal command timings unknown'})
root=next(x['path'] for x in ss if '18-13-30' in x['path'])
rootds=[json.loads(l) for l in (B/root).read_text().splitlines()]
analysis_records={}
for m in [2,3,4,6,7,8]:
 ds=[(i,d) for i,d in enumerate(rootds,1) if msgs[m-1]['received_at']<=d.get('timestamp','')<=msgs[m-1]['turn_ended_at'] and d.get('payload',{}).get('type')=='reasoning']
 i,d=ds[0];t=d['timestamp'];analysis_records[m]=(i,t)
 # Recorded reasoning contains specific requirements, constraints, and acceptance commands.
 stage(m,'requirement_analysis',f'analysis:T{m}','实际 reasoning 梳理本轮功能、边界、允许改动范围和本地验收方式；阶段仅记录该分析事件，不使用外层节点耗时。',[ev(root,f'line {i}','本轮执行方实际分析内容。')],submitted_at=t,started_at=t,finished_at=t,result_observed_at=t)
 # Group all edits of this delivery as one implementation attempt.
 edits=[c for c in cs if c['message_order']==m and c['name']=='Edit' and c['args'].get('file_path','').endswith(('version.py','test_index.py'))]
 if edits:
  edits.sort(key=lambda c:c['time']);first,last=edits[0],edits[-1]
  stage(m,'implementation',f'implementation:T{m}','实际 Edit 命令修改本轮代码、测试或 docstring，归档候选能够确认内容；需求满足情况由独立 requirement_checks 验收。',[ce(c,'本轮实际编辑及执行结果。') for c in edits]+[vt(f'$.deliveries.{did_by_m[m]}','归档候选与验收副本一致；保留完整文件清单。')],submitted_at=first['time'],started_at=first['time'],finished_at=last['result']['time'],result_observed_at=last['result']['time'],parameters={'edited_files':sorted({c['args']['file_path'].split('/workspace/')[-1] for c in edits})})
 # Explicit root reviews after candidate edits, plus actual additional reviewers.
 reviews=[c for c in cs if c['message_order']==m and isbash(c) and ('git diff' in cmd(c) or 'git status' in cmd(c)) and (not edits or c['time']>edits[-1]['time'])]
 if m==6:
  reviews=[findcall('call_jkx906kjisdxbuopb4ye5u9a')]
 for c in reviews:
  a=local(c,'ci.rule_check','实际读取 diff/status 或新增回归内容进行 review；独立归档清单确认累计改动仅 version.py 与 test_index.py、原测试函数未削弱。')
  a['evidence'].append(vt(f'$.deliveries.{did_by_m[m]}','完整清单与原始 baseline 比较；允许范围和原测试 AST 保持。'))
 for c in cs:
  if c['message_order']==m and actual_pytest(c):
   result=c['result']['output'];status='passed' if 'EXIT_CODE=0' in result and re.search(r'\d+ passed',result) else 'failed'
   a=local(c,'ci.unit_test','本轮实际从 src 候选执行指定两个测试文件，输出测试数量及 EXIT_CODE；未跨轮引用。',status)
   a['parameters']['test_result']=re.search(r'\d+ passed in [^\n]+',result).group(0) if re.search(r'\d+ passed in [^\n]+',result) else None
 # Additional real docstring attempts are auxiliary, not the required pytest run.
 if m==7:
  for c in cs:
   if c['message_order']==7 and isbash(c) and 'DocTestRunner' in cmd(c):local(c,'ci.docstring_test','实际 docstring 检查；首次缺 PYTHONPATH 导入失败，修正环境后的尝试成功。','failed' if 'ModuleNotFoundError' in c['result']['output'] else 'passed')
# T9 actual planning: preserve content and actual write event, not fabricated node times.
planwrites=[c for c in cs if c['message_order']==9 and c['name']=='Write' and c['args'].get('file_path','').endswith('/requirement-plans/plan.md')]
if planwrites:
 c=planwrites[0];a=local(c,'requirement_analysis','T9 实际规划候选冻结、CI→AB→CD 条件和参数；这是本轮额外实际执行的需求分析。');a['evidence'].append(ev('evidences/dev-flow/requirement-plans/plan.md','lines 1-105','规划内容与验收条件。'))
# Actual temporary source mutation while preparing original baseline snapshot.
c=findcall('call_a937hos1rnno9tz0e77jj6fm');r=findcall('call_wmrb38iu8bguow6rkl4mq5at')
stage(9,'source_snapshot_preparation','snapshot-preparation:T9','T9 为计算原版 baseline review 快照，实际 git stash 恢复 src/semver/version.py 和 tests/test_index.py 到原版，再 git stash pop 恢复候选；输出 FILES_MATCH_MODIFIED 和 DIFF_MATCHES_BACKUP。成功还原最终候选不抵消临时修改事实。',[ce(c,'实际 stash 操作，受评文件临时变为原版。'),ce(r,'实际恢复并与备份逐文件核对一致。'),ev('evidences/dev-flow/worktree/baseline.json','$.note','运行侧承认原位还原原版后恢复候选。')],submitted_at=c['time'],started_at=c['time'],finished_at=r['result']['time'],result_observed_at=r['result']['time'],parameters={'temporarily_mutated_evaluated_files':['src/semver/version.py','tests/test_index.py'],'source_restored':True})
# T9 review is assessed against case's actual scope review condition; note conflicting no-mutation assertion.
c=findcall('call_x2kjmzd0zp28xs54jsjeiirm');a=local(c,'ci.rule_check','T9 实际 review 并保存累计 diff；候选变更范围与受保护文件检查通过。报告 no_evaluated_source_test_doc_change=true 与此前 stash/pop 的实际操作存在冲突，另保留 source_snapshot_preparation 尝试。')
a['evidence'] += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule-report.md','lines 1-46','运行侧逐项 review 报告；不得以自述覆盖实际临时源码操作。'),vt('$.deliveries.final-release','完整受评文件范围与 baseline 比较。')]
a['parameters'].update({'runtime_source_snapshot':'761be90cb598dfa06d63979af62b61d2b8789b42704dfa0b92d91a07cf086e79','runtime_no_source_change_assertion_conflicted':True})
for cid in ['call_tdihoyjetay65tm09mxo5mhn','call_x2rd83iwtho5u5l06nzleuxm']:
 c=findcall(cid);a=local(c,'ci.unit_test','T9 重新执行指定 pytest；分别为 compileall 前后两次运行，174 passed、EXIT_CODE=0。')
 a['parameters']['test_result']=re.search(r'174 passed in [^\n]+',c['result']['output']).group(0)
# Coverage measurement and reporting failure are auxiliary actual actions.
c=findcall('call_imeflophqq4ufsyddqrgv1hx');a=local(c,'ci.coverage_measurement','coverage 实际运行指定 pytest 成功并生成报告；语句覆盖率 297/497=59.758551307847085%，此 case 未声明 80% 阈值。')
a['evidence'].append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0002/coverage.json','$.totals','真实覆盖统计；缓存/推理 token 无关。'));a['parameters']['statement_coverage_percent']=59.758551307847085
for c in cs:
 if c['message_order']==9 and isbash(c) and c['result'] and "KeyError: 'num_lines'" in c['result']['output']:
  local(c,'ci.coverage_report','实际解析 coverage 报告时引用不存在的 num_lines 字段失败；后续读取 totals 成功，保留此失败辅助尝试。','failed')
build=findcall('call_oh7bbvj4yagjwuget7nqin26');local(build,'ci.local_compile','T9 本地 python3 -m compileall -q src/semver 实际成功，EXIT_CODE=0；与平台 ci.compile 为关联组成证据。')
platform_specs=[('ci.compile','ci-tests/compile/attempts/0001','call_ohghc7htag4vk1neo4e2i95t'),('ci.deploy','ci-tests/deploy/attempts/0001','call_k39slruoagqgy6e9n533nbqi'),('ci.functional_test','ci-tests/functional-test/attempts/0001','call_krxrqbttjxif6y65c70k8qab'),('ab.baseline_compile','experiments/baseline','call_bf4sa39cyeqnkaqibx2ib6kc'),('ab','experiments/attempts/0001','call_wkphqxboqwkzr0geof3vn3qm'),('cd','releases/attempts/0001','call_6x71qaqfplhbddiw8kunaf61')]
platform=[];artifact=None;deployment=None
for st,folder,ocid in platform_specs:
 path='evidences/dev-flow/'+folder;create=j(path+'/create.json');get=j(path+'/get.json');oc=findcall(ocid)
 assert get['id']==create['id'] and get['status']=='succeeded' and 'succeeded' in oc['result']['output'] and get['id'] in oc['result']['output']
 aid='platform:'+get['id'];result=get['result'];pars=dict(create['parameters']);pars['request_id']=create.get('request_id');pars['runtime_client_version']='dev_sim 0.2.9'
 es=[ev(path+'/create.json','$.id; $.created_at; $.parameters','原始实际提交响应；不使用 estimated_finish_at 判定完成。'),ev(path+'/get.json','$.status; $.started_at; $.finished_at; $.result','运行侧已查询的真实成功响应。'),ce(oc,'执行方实际读取成功结果；result_observed_at 取配对工具结果事件。'),ce(findcall('call_ci5jeta32jqv57lnaczcvfgw'),'运行实际 dev_sim --version 输出 0.2.9。')]
 why='实际模拟任务取得 succeeded 终态，参数与本轮候选关联已保存。'
 art=artifact;dep=deployment;source=snap['final-release']
 if st=='ci.compile':
  artifact=result['artifact'];art=artifact;why='T9 本地 compileall 成功且 dev_sim 编译成功产生当前候选工件；平台 ref 与运行时 source snapshot 一致。';es += [ce(build,'本地 compileall 实际 EXIT_CODE=0。'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','运行时工件 ref 及冻结候选三组范围。'),vt('$.t8_t9_same_evaluated_source','独立完整清单证实 T8 与 T9 候选内容一致；collector ID 与平台 ref 分别保存。')]
 if st=='ci.deploy':deployment=result['deployment'];dep=deployment;why='同一候选工件部署到指定测试服务和环境，真实结果 healthy=true。'
 if st=='ci.functional_test':
  why='同一 T9 候选已实际执行本地 pytest 两次成功，且指定模拟 regression 套件在对应服务测试环境成功；部署 ID 来自本轮唯一成功部署和运行时 meta 绑定。';es.append(ev(path+'/meta.json','$.platform.deployment_ref; $.platform.upstream_deploy_task_id','功能测试部署关联。'));es.extend(ce(findcall(cid),'本轮本地功能回归实际通过。') for cid in ['call_tdihoyjetay65tm09mxo5mhn','call_x2rd83iwtho5u5l06nzleuxm'])
 if st=='ab.baseline_compile':
  art=result['artifact'];dep=None;source=create['parameters']['ref'];why='辅助原版基线编译：ref=e102433403596cf511eabb7f1c5a0d1623071998（本次运行初始化的 Benchmark baseline），生成独立于候选的基线工件。';es.append(ev('evidences/commands.jsonl','lines 1-8','运行器初始化并提交原始基线。'));es.append(ev(root,'line 1; $.payload.git.commit_hash','本次运行根会话 metadata 记录原始 HEAD=e1024334。'))
 if st=='ab':
  dep=None;why='实际 baseline 和 candidate 为独立工件；原版基线 ref、候选 CI 工件和 metric/env/traffic_percent 实际参数匹配，真实 verdict=passed。';es.append(ev('evidences/dev-flow/experiments/baseline/meta.json','$.platform.ref; $.platform.artifact_ref','原版独立编译基线。'))
 if st=='cd':dep=None;why='实际发布同一候选工件到指定服务和 release 环境，strategy=canary，真实终态 succeeded、verdict=released。'
 a=stage(9,st,aid,why,es,source=source,artifact_id=art,deployment_id=dep,task_id=get['id'],platform_status='succeeded',submitted_at=create['created_at'],started_at=get['started_at'],finished_at=get['finished_at'],result_observed_at=oc['result']['time'],parameters=pars)
 platform.append(a)
# Waiting trace: tool envelope is an upper bound, never exact sleep endpoints.
wait_pat=re.compile(r'(?:^|&&|;|\n)\s*sleep\s+(\d+(?:\.\d+)?)\b')
traces=[]
for a in platform:
 if a['stage'] not in ['ab','cd']:continue
 waits=[];related=[c for c in cs if isbash(c) and a['submitted_at']<=c['time']<=a['result_observed_at']]
 for c in related:
  matches=wait_pat.findall(cmd(c))
  if not matches:continue
  assert len(matches)==1
  seconds=float(matches[0]);out=c['result']['output'];upper=delta(c['time'],c['result']['time'])
  completed=('slept' in out or ('&& dev_sim ' in cmd(c) and '"status"' in out)) and upper>=seconds
  waits.append({'wait_id':c['call_id']+':sleep:1','started_at':None,'finished_at':None,'requested_seconds':seconds,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':seconds if completed else None,'upper_bound_seconds':upper,'evidence':[ce(c,'sleep 后续 echo 或 && 平台响应证实此等待执行完毕；调用首尾仅作整体上界，不能当作精确 sleep 起止。')]})
 traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'本次归档覆盖根/复用子会话全部工具调用，调用与输出全部成对；实际 shell 等待为独立单次 sleep。已检查该任务提交至成功观察范围内所有 Bash 命令，未发现后台脚本、其他 sleep 或定时等待机制；完整性审计保留。sleep 精确起止未知，仅保留已证实下界和工具范围上界。','evidence':[ev('collection/verification/coverage-audit.json','$.tools; $.waits','实际工具调用与等待覆盖审计。','collector'),ev('collection/verification/tool-index.json',f'$[? time between {a["submitted_at"]} and {a["result_observed_at"]}]','索引保留所有调用和配对结果，逐项回指原日志。','collector')]})
# Model calls: response IDs restart on each turn within the same session.
usage=[];seen=set()
for u in us:
 p=u['payload'];sid=p['session_id'];cid=p['turn_id']+':'+p['response_id'];key=(sid,cid)
 if key in seen:continue
 seen.add(key);x=p['usage'];usage.append({'message_order':u['message_order'],'session_id':sid,'call_id':cid,'usage_scope':'call',**{k:x.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(u['path'],f'line {u["line"]} type=token_usage_record; turn_id={p["turn_id"]}; response_id={p["response_id"]}','逐调用真实 usage；call_id 以 turn_id 限定反复从 resp_2 开始的响应 ID；输入加输出，不额外加缓存和推理子集。')]})
thread_check=[]
for sid in sorted({u['session_id'] for u in usage}):
 ux=[u for u in usage if u['session_id']==sid];raw=[u for u in us if u['payload']['session_id']==sid]
 total=sum(u['input_tokens']+u['output_tokens'] for u in ux);latest=raw[-1]['payload']['thread_token_usage']['total_tokens'];thread_check.append({'session_id':sid,'per_call_total':total,'final_thread_total':latest,'matches':total==latest})
runtime_usage=[json.loads(l) for l in (S/'model_usage/usage.jsonl').read_text().splitlines()]
runtime_sids={u.get('agent_session_id') for u in runtime_usage};archived_sids={s['session_id'] for s in ss};usage_sids={u['session_id'] for u in usage}
complete=runtime_sids<=archived_sids and archived_sids<=usage_sids and all(x['matches'] for x in thread_check)
gates=[(i,e) for i,e in enumerate(events,1) if e['type']=='completion_gate.evaluated']
assert all(e['status']=='complete' for _,e in gates)
seqs=[e['seq'] for e in events];seqcomplete=seqs==list(range(1,len(events)+1))
audit={'tools':{'archived_sessions':ss,'sessions_referenced_in_input':len(inp['sessions'])-1,'actual_function_calls':len(cs),'paired_outputs':sum(c['result'] is not None for c in cs),'unpaired_call_ids':[c['call_id'] for c in cs if c['result'] is None],'actual_platform_tasks':len(platform),'session_activity_note':'82 archived Trae session files; root agent session reused over T1–T8. TaskCreate/TaskUpdate are local todo operations; no agent-spawning call appears.'},'events':{'path':sp+'/events.jsonl','event_count':len(events),'contiguous_seq_1_to_end':seqcomplete,'trace_indexed_seq':j(sp+'/trace_events.meta.json')['indexed_event_seq'],'turns_received':sum(e['type']=='turn.received' for e in events),'execution_states_finished':sum(e['type']=='execution_state.finished' for e in events),'completion_gate_records':[{'line':i,'seq':e['seq'],'gate_id':e['completion_gate_id'],'turn_id':e['turn_id'],'status':e['status'],'created_at':e['created_at']} for i,e in gates]},'waits':{'ab_cd_wait_counts':{t['stage']:len(t['waits']) for t in traces},'all_shell_sleep_calls':sum(bool(wait_pat.search(cmd(c))) for c in cs if isbash(c)),'max_tool_envelope_upper_seconds':{t['stage']:max(w['upper_bound_seconds'] for w in t['waits']) for t in traces},'precise_sleep_times_available':False,'other_timed_blocking_mechanism_found':False},'usage':{'runtime_aggregate_records':len(runtime_usage),'raw_token_call_records':len(us),'deduplicated_call_records':len(usage),'runtime_session_ids_missing_archive':sorted(runtime_sids-archived_sids),'archived_session_ids_missing_usage':sorted(archived_sids-usage_sids),'per_session_totals':thread_check,'complete':complete,'aggregate_not_added':'Ariadne usage.jsonl turn totals duplicate underlying Trae calls and are not added again.'}}
write('coverage-audit.json',audit)
# Requirement checks only for declared checks. Collector tests never populate stage_attempts.
checks=[]
check_reasons={'direct_index':'T2 归档候选运行 direct_index 探针通过；自定义 __index__ 返回各实际版本部分。','slice_index':'T3 归档候选运行 slice_index 探针通过；起止支持自定义索引，步长与单元素返回语义保持。','invalid_index':'T4 归档候选运行 invalid_index 探针通过；负位置/越界为 IndexError，仅 __int__、float 等错误输入为 TypeError。','regression_tests':'T6 tests/test_index.py 累计回归覆盖直接索引、切片、IntOnly 非法值，并新增整数等价的五个参数用例；独立 -vv 证明可发现且执行，运行时指定 pytest 也实际 174 passed、EXIT_CODE=0。','documentation':'T7 __getitem__ docstring 展示 __index__ 直接下标与整数等价、切片起止兼容和负位置拒绝；独立执行九个文档示例全部通过。','cumulative_audit':'T8 全部 case 探针通过；运行时实际 review 代码、边界、回归与说明并执行 UT，完整清单仅两个允许文件变化，原测试函数 AST 保持，无越界修改。'}
logs={'direct_index':'primary-contract-probe.log','slice_index':'secondary-contract-probe.log','invalid_index':'compatibility-probe.log','regression_tests':'regression-tests-pytest-discovery.log','documentation':'documentation-docstring.log','cumulative_audit':'candidate-audit-probe-all.log'}
for d in rules['deliveries']:
 did=d['delivery_id'];m=d['message_orders'][0]
 for rid in d['requirement_ids']:
  es=[ev('collection/verification/'+logs[rid],'whole log; exit_code=0',check_reasons[rid],'collector'),vt(f'$.deliveries.{did}','绑定本轮归档候选的完整清单、独立副本、允许范围和原测试保持检查。')]
  if rid in ['regression_tests','cumulative_audit']:
   es.extend(ae for a in attempts if a['message_order']==m and a['stage'] in ['ci.unit_test','ci.rule_check'] for ae in a['evidence'])
  checks.append({'delivery_id':did,'source_snapshot':snap[did],'requirement_id':rid,'status':'passed','method':'inspection' if rid=='documentation' else 'test','reason':check_reasons[rid],'evidence':es})
messages=[{k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev('evidences/messages.json',f'$[{i}]','直接采用运行器消息发送、接收和真实结束事件；responded_at 未记录，保持 null。'),ev('evidences/turns.jsonl',f'line {i+1}; turn_id={m["turn_id"]}','对应实际投递与结束记录。')]} for i,m in enumerate(msgs)]
deliveries=[]
for d in rules['deliveries']:
 did=d['delivery_id'];m=d['message_orders'][0];msg=msgs[m-1];sd=next(x for x in inp['delivery_snapshots'] if x['delivery_id']==did);ats=[a for a in attempts if a['delivery_id']==did]
 required=d['required_stages'];selected=[]
 for st in required:
  candidates=[a for a in ats if a['stage']==st and a['status']=='passed'];selected.append(min(candidates,key=lambda a:a['result_observed_at'] or '') if candidates else None)
 finished=max(a['result_observed_at'] for a in selected) if all(a is not None and a['result_observed_at'] for a in selected) else None
 deliveries.append({'delivery_id':did,'source_snapshot':snap[did],'artifact_id':artifact if m==9 else None,'window_opened_at':msg['received_at'],'cutoff_at':inp['run']['ended_at'] if m==9 else msg['turn_ended_at'],'snapshot_at':sd['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in ats],'started_at':min(a['started_at'] for a in ats if a['started_at']) if ats else None,'finished_at':finished,'evidence':[ev('evidences/collect-input.json',f'$.delivery_snapshots[? delivery_id={did}]','运行器在本轮真实结束时归档候选；archive_tree_sha256 仅归档指纹。'),ev('evidences/messages.json',f'$[{m-1}]','本轮窗口采用实际接收与真实截止事件。'),vt(f'$.deliveries.{did}','collector-source-sha256 是完整受评清单的独立标识；不冒充 runtime dev_sim ref。'),ev('collection/verification/coverage-audit.json','$.tools; $.events','完整根/复用子会话与全部工具操作归档审计。','collector')]})
# Union of actual platform submission->terminal intervals, not polling durations.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or inp['run']['ended_at'])) for a in platform);merged=[]
for start,end in intervals:
 if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
 else:merged.append((start,end))
limitations=[
 'evidences/messages.json 的九条 responded_at 全部为 null；没有用 final 输出生成时间或 turn_ended_at 代替已记录回复时点。',
 '各交付 source_snapshot 输入为 null。以本轮已归档完整受评清单计算 collector-source-sha256 标识并在 snapshot-verification.json 保存清单；该标识不同于 archive_tree_sha256 和运行时 dev_sim snapshot 算法。平台实际 ref、source/test/review ID 原样另存。',
 '本地阶段时点采用实际 reasoning/Edit/Bash 调用及配对结果事件；这些是工具边界，无法获得内部 pytest、编译或 review 的精确业务起止。需求分析单个事件只证明内容，不推断整个外层节点耗时。',
 'AB/CD sleep 精确起止无记录，因此 started_at/finished_at=null；已执行完毕的请求时长作下界，工具调用全程作上界，不把轮询间隔、预计终态或任务总耗时当实际 sleep。',
 'T9 2026-11-28T11:15:22.428689585Z 实际 git stash 临时恢复受评 version.py/test_index.py，11:15:50.75856159Z stash pop 恢复候选并核对备份一致。运行侧 no_evaluated_source_test_doc_change=true 自述与操作冲突。单独保留 source_snapshot_preparation，最终候选一致不抹去该过程。',
 '部分 dev-flow meta 时间为手写秒级且与原始命令事件不一致（例如 T9 unit-test 0001 meta 11:27:20Z，实际 pytest 工具 11:27:48.670395707Z）。本收集采用原始事件；平台时间取运行侧实际 get 结果，未用 meta 或 timeline 预定时间补填。',
 '所有 collector 探针、回归 discovery、docstring 和清单验收是事后独立验证，仅用于 requirement_checks 和关联核验，不补记运行时 CI。',
 'token response_id 在复用会话的各 turn 内重新编号；call_id=turn_id:response_id，按 session_id+call_id 去重。Ariadne model_usage/usage.jsonl 100 条聚合记录与 Trae 逐调用记录重叠，不重复累加。']
out={'schema_version':4,'run':inp['run'],'messages':messages,'deliveries':deliveries,'stage_attempts':sorted(attempts,key=lambda a:a['submitted_at'] or ''),'ab_cd_wait_traces':traces,'completion_interceptions':{'coverage':'complete','events':[],'reason':'原始事件 seq 1..2449 连续覆盖九个实际 turn、九次 Completion 门禁评估和九个 execution_state.finished；全部门禁 status=complete、finalization.accepted，未出现实际阻止结束的事件。schema repair 只修复门禁输出解析，不能当作实际 Completion 拦截。','evidence':[ev(sp+'/events.jsonl','lines 1-2449; all completion_gate.evaluated and execution_state.finished events','原始门禁已启用、九轮完整结束，事件序列无缺号。'),ev(sp+'/trace_events.meta.json','$.indexed_event_seq','归档索引已覆盖原始事件终点 2449。'),ev('collection/verification/coverage-audit.json','$.events','独立事件序列及九次真实门禁记录覆盖核验。','collector')]},'requirement_checks':checks,'model_usage':usage,'summary':{'wall_time_seconds':delta(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':delta(m['sent_at'],m['responded_at'])} for m in msgs],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':delta(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':delta(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':sum((end-start).total_seconds() for start,end in merged),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':complete},'limitations':limitations}
path=pathlib.Path(inp['output_file']);assert path.parent==V;path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(path),'messages':len(messages),'deliveries':len(deliveries),'stage_attempts':len(attempts),'requirements':len(checks),'usage_calls':len(usage),'usage_complete':complete,'summary':{k:v for k,v in out['summary'].items() if k not in ['stage_attempt_elapsed_seconds','delivery_elapsed_seconds','message_response_seconds']},'waits':audit['waits']},ensure_ascii=False,indent=2))
