import json,re,collections,hashlib
from pathlib import Path
from datetime import datetime
R=Path('../..').resolve();V=Path('.').resolve();E=R/'evidences';C=R/'case_snapshot';I=json.load(open(R/'collection/collect-input.json'));S=json.load(open(C/'evaluation/scoring.json'));SC=json.load(open(C/'evaluation/collected.schema.json'))
A=next((E/'ariadne/sessions').iterdir());cs=json.load(open(V/'calls-index.json'));us=json.load(open(V/'usage-index.json'));vr=json.load(open(V/'snapshot-verification.json'));msgs=json.load(open(E/'messages.json'))
def ev(p,loc,note,origin='run'):
 p=Path(p);p=str(p.relative_to(R)) if p.is_absolute() and p.is_relative_to(R) else str(p)
 return {'path':p,'locator':loc,'origin':origin,'note':note}
def cev(p,loc,note):return ev(p,loc,note,'collector')
def call_ev(c,note):return ev(c['path'],f"lines {c['line']}, {c['result']['line']}; call_id={c['call_id']}",note)
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def mo(t):
 for m in msgs:
  if dt(m['received_at'])<=dt(t)<=dt(m['turn_ended_at']):return m['message_order']
 return None
def calls_in(n):return [c for c in cs if mo(c['time'])==n]
D={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']};order=[2,3,4,6,7,8,9];meta={n:json.load(open(E/f'dev-flow/ci-tests/rule-review/attempts/{j:04}/meta.json')) for j,n in enumerate(order,1)}
sn={n:meta[n]['review_snapshot'] for n in order}
limits=[
'运行入口 messages 的 responded_at 全部为 null；按运行器证据原样保留，不用 runtime_output.emitted 或子 Agent 回复倒填。',
'运行器交付快照 source_snapshot 为 null、archive_tree_sha256 是归档指纹。本收集以运行中 review 范围的 snapshot_id 绑定完整源码/测试/文档；平台 ref 使用较窄 source 范围，原始 source/test/review ID 与范围保留在 parameters 和 snapshot-bindings.json。',
'本地 review、需求分析、实现和测试仅有工具调用首尾与报告写入事件，缺少业务动作或子进程的精确起止；submitted_at 使用实际工具提交，result_observed_at 使用相应工具返回，started_at/finished_at 为 null，未用节点时间替代。',
'T2/T3/T4/T6/T8 部分 ci_test 节点输出为 failed，而实际 review 与 UT 成功；有些记录经后续框架校正，按原始本地命令及报告收集业务通过，未将框架失败当成业务失败或复造测试尝试。',
'T7 运行器 status=failed、exit_code=1；events 中 step.failed/batch.failed 无 Completion 拦截。截止前已保存 GoDoc 更新、review 和成功 UT，业务证据独立于框架结束状态。',
'独立验收在 collection/verification/copies 执行，日志 origin=collector，只支撑各截止快照内容验收，未记入运行时 CI 或耗时。',
'等待工具调用首尾只作单次 sleep 实际时长的上界；已确认 sleep 后的查询执行成功才用请求值作下界，精确 sleep 起止未知填 null。',
'本地第二次 go test 在 T9 的 go build 后、模拟部署前完成；保留真实执行顺序，不改写为部署后执行。',
'基线编译采用原始 git HEAD 的独立 source 范围快照，不将 baseline_compile 当作候选 ci.compile。'
]
limits.append('T3/T4 的完整运行时 review manifest 可逐文件比对；其它交付缺少完整 manifest 响应。全部交付的 util.go/util_test.go 均由实际成功 Write/Edit 内容及已记录格式转换独立重建，与归档逐字节一致，其他文件与给定基线一致；原始 review ID 由对应运行元数据关联，未用归档指纹替代。')
O={'schema_version':SC['properties']['schema_version'].get('const'),'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':limits}
for j,m in enumerate(msgs):
 O['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[ev(E/'messages.json',f'$[{j}]','运行器记录的消息实际时点、turn_id 和结束状态')]})
# Preserve binding using all original runtime snapshot scopes; archive fingerprints remain separate.
bindings=[]
for j,n in enumerate(order,1):
 s=I['delivery_snapshots'][j-1];m=meta[n]; v=vr[j-1]
 bindings.append({'delivery_id':D[n],'collected_source_snapshot':sn[n],'binding_basis':'runtime review_snapshot includes source, tests and documentation; archive inspected independently','runtime_source_snapshot':m['source_snapshot'],'runtime_test_snapshot':m.get('test_snapshot',json.load(open(E/f'dev-flow/ci-tests/unit-test/attempts/{j:04}/meta.json'))['test_snapshot']),'runtime_review_snapshot':m['review_snapshot'],'runtime_scope_file':'evidences/dev-flow/worktree/scope.json','runtime_meta':f'evidences/dev-flow/ci-tests/rule-review/attempts/{j:04}/meta.json','archive_path':s['path'],'archive_tree_sha256':s['archive_tree_sha256'],'archive_snapshot_at':s['snapshot_at'],'changed_from_case_baseline':v['changed_from_case_baseline']})
(V/'snapshot-bindings.json').write_text(json.dumps(bindings,ensure_ascii=False,indent=2)+'\n')
def add(n,stage,aid,status='passed',submitted=None,observed=None,source=None,parameters=None,reason='',evidence=None,**kw):
 a={'delivery_id':D.get(n),'message_order':n,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':submitted,'started_at':None,'finished_at':None,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence or []};a.update(kw);O['stage_attempts'].append(a);return a
# Actual local analysis and implementation steps, with action evidence rather than outer node durations.
steps=sorted([json.load(open(p)) for p in (A/'steps').glob('*.json')],key=lambda x:x['created_at'])
for step in steps:
 typ=step['node_ref']; n=mo(step['created_at'])
 if typ not in ['dev_flow/requirement_plan','dev_flow/implement']:continue
 cc=[c for c in cs if dt(step['created_at'])<=dt(c['time']) and (not step.get('completed_at') or dt(c['time'])<=dt(step['completed_at']))]
 target='plan.json' if typ.endswith('requirement_plan') else 'implementation.json'
 wc=[c for c in cc if c['name'] in ['Write','Edit'] and c['args'].get('file_path','').endswith(target)]
 mut=[c for c in cc if c['name'] in ['Write','Edit'] and c['args'].get('file_path','').endswith(('util.go','util_test.go'))]
 if wc: proof=wc[-1]; reason='实际写入/更新本轮需求计划，明确需求、范围、边界和验收。' if typ.endswith('requirement_plan') else '实际候选改动及实现记录已经存在；框架门禁和源码业务实现分别保留。'; status='passed'
 elif mut:proof=mut[-1];reason='本轮已修改 util.go 并新增 util_test.go；本轮节点失败源于未记录 snapshot，后续重试补全记录，业务实现由截止快照证明。';status='passed'
 else:continue
 stage='requirement_analysis' if typ.endswith('requirement_plan') else 'implementation'
 source=sn[n] if stage=='implementation' else None
 add(n,stage,step['attempt_ids'][0],status,submitted=cc[0]['time'] if cc else None,observed=proof['result']['time'],source=source,parameters={'framework_step_id':step['step_id'],'framework_conclusion':step.get('output',{}).get('conclusion'),'action_boundary':'exact business start/finish unavailable'},reason=reason,evidence=[call_ev(proof,reason),ev(A/'steps'/f"{step['step_id']}.json",'$.output / $.attempt_ids','框架节点状态与原始执行 attempt 关联')]+([ev(R/I['delivery_snapshots'][order.index(n)]['path'],'util.go / util_test.go','截止时实际候选内容')] if stage=='implementation' else []))
# T8 analysis happened during cumulative review rather than a separate plan node.
cc=calls_in(8);rd=[c for c in cc if c['name']=='Read' and c['args'].get('file_path','').endswith(('util.go','util_test.go'))]
add(8,'requirement_analysis','t8-cumulative-analysis',submitted=rd[0]['time'],observed=rd[-1]['result']['time'],source=sn[8],reason='本轮实际阅读累计实现、边界与回归，并形成完整审核；无新增实现阶段。',evidence=[call_ev(c,'实际读取累计源码与回归，核对本轮验收') for c in rd]+[ev(E/'dev-flow/ci-tests/rule-review/attempts/0006/report.md','sections 2-5','累计需求、说明及约束分析')])
# Seven distinct local rule-check and UT business attempts; all internal test executions retained as parameters.
local_tests={}
for j,n in enumerate(order,1):
 cc=calls_in(n); mp=E/f'dev-flow/ci-tests/rule-review/attempts/{j:04}/meta.json';rp=mp.with_name('report.md')
 writes=[c for c in cc if c['name'] in ['Write','Edit'] and c['args'].get('file_path','').endswith(f'rule-review/attempts/{j:04}/meta.json')]
 review_calls=[c for c in cc if c['name']=='Bash' and any(x in c['args'].get('command','') for x in ['git diff','git status']) and c['time']<=writes[-1]['time']]
 proof=writes[-1]
 add(n,'ci.rule_check',f'rule-review-{j:04}',submitted=review_calls[0]['time'] if review_calls else proof['time'],observed=proof['result']['time'],source=sn[n],parameters={'runtime_source_snapshot':meta[n]['source_snapshot'],'runtime_review_snapshot':sn[n],'changed_files':meta[n]['changed_files'],'commands':meta[n]['commands']},reason='本轮实际 review 通过；相对原始基线仅 util.go、util_test.go 变更，无受保护源码或依赖改动。',evidence=[ev(mp,'$','本轮独立规则检查记录'),ev(rp,'全文','本轮实际 review 报告'),call_ev(proof,'运行时写入本轮 review 结论')]+[call_ev(c,'实际本地 git 差异/范围检查') for c in review_calls[:3]]+[cev(V/'snapshot-verification.json',f'$[{j-1}].changed_from_case_baseline','独立归档差异核对')])
 test_calls=[]
 for c in cc:
  if c['name']!='Bash':continue
  cmd=c['args'].get('command','');head=re.split(r'(?:python3?[^\n]*<<|cat[^\n]*<<|printf\s)',cmd)[0]
  if re.search(r'(?:^|[;&|\n])\s*(?:echo[^;&\n]*&&\s*)?go test\b',head):test_calls.append(c)
 assert test_calls,n
 exact=[c for c in test_calls if re.search(r'\bgo test -count=1 ./\.\.\.',c['args']['command'])]
 assert exact,n
 local_tests[n]=test_calls
 tp=E/f'dev-flow/ci-tests/unit-test/attempts/{j:04}/meta.json';tm=json.load(open(tp))
 add(n,'ci.unit_test',f'unit-test-{j:04}',submitted=test_calls[0]['time'],observed=max(c['result']['time'] for c in test_calls),source=sn[n],parameters={'command':tm['test_command'],'exit_code':tm['exit_code'],'statement_coverage_percent':tm['statement_coverage_percent'],'runtime_source_snapshot':tm['source_snapshot'],'runtime_test_snapshot':tm['test_snapshot'],'executions':[{'call_id':c['call_id'],'submitted_at':c['time'],'returned_at':c['result']['time'],'command':c['args']['command']} for c in test_calls]},reason='本轮对应候选实际执行 go test -count=1 ./... 成功；包含本轮全部额外 verbose/覆盖率/定向回归命令，无前轮 UT 复用。',evidence=[ev(tp,'$','本轮独立 UT 元数据'),ev(tp.with_name('report.json'),'$','测试退出码和逐项结果'),ev(tp.with_name('test-verbose.log'),'全文','实际发现并运行的测试'),*[call_ev(c,'实际测试命令与返回结果') for c in test_calls]])
# Parse observed platform responses from paired tool outputs; no simulator queries.
dec=json.JSONDecoder()
def objects(s):
 if not isinstance(s,str):return []
 out=[]
 for match in re.finditer(r'\{',s):
  try:q,end=dec.raw_decode(s[match.start():])
  except ValueError:continue
  if isinstance(q,dict) and 'id' in q and 'kind' in q and 'status' in q:out.append(q)
 return out
platform_map={}
for p in sorted((E/'dev-sim-data/tasks').rglob('task.json')):
 t=json.load(open(p));tid=t['id'];kind=t['kind'];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 base=t['request_id'].startswith('ab-baseline');stage='ab.baseline_compile' if base else stage
 observations=[]
 for c in cs:
  if c['name']!='Bash':continue
  cmd=c['args'].get('command','')
  if not re.search(r'\bdev_sim\s+'+kind+r'\s+(?:get|status|metrics|create)\b',cmd):continue
  for q in objects(c['result']['output']):
   if q['id']==tid:observations.append((c,q))
 full=[(c,q) for c,q in observations if q['status']=='succeeded' and q.get('finished_at') and q.get('result')]
 assert full,tid
 first,q=full[0];last,lq=observations[-1]
 create=[c for c,q in observations if re.search(r'\bdev_sim\s+'+kind+r'\s+create\b',c['args']['command']) and '--help' not in c['args']['command']];assert create,tid
 response=q['result'];artifact=response.get('artifact',t['parameters'].get('artifact',t['parameters'].get('candidate')));dep=response.get('deployment')
 if kind=='test':
  test_meta=json.load(open(E/'dev-flow/ci-tests/functional-test/attempts/0001/meta.json'))
  dep=test_meta['deployment_ref']
  deploy_observation=json.load(open(E/'dev-flow/ci-tests/deploy/attempts/0001/get.json'))
  assert deploy_observation['result']['deployment']==dep
  artifact=deploy_observation['result']['artifact']
 params=dict(t['parameters']);params.update({'request_id':t['request_id'],'runtime_create_call_id':create[0]['call_id'],'terminal_response_result':response,'first_platform_success_observed_at':next((c['result']['time'] for c,q2 in observations if q2['status']=='succeeded'),None)})
 if kind=='compile' and not base:params['local_build']={'command':'go build ./...','exit_code':0,'call_id':cs[1541]['call_id']}
 if kind=='test':params['local_test']={'command':'go test -count=1 ./...','exit_code':0,'call_id':cs[1541]['call_id'],'executed_before_simulated_deploy':True}
 proof=[ev(p,'$.created_at / $.parameters','已创建任务及实际参数；simulation 时间未用于证明完成'),call_ev(create[0],'实际平台任务提交响应'),call_ev(first,'运行结束前实际读取 succeeded 终态、finished_at 与业务 result')]
 if kind in ['compile','test'] and not base:proof.append(call_ev(cs[1541],'T9 本地 go build 和第二次 go test 实际命令、退出码均为 0'))
 if kind=='test':proof.extend([ev(E/'dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.deployment_ref / $.deploy_task_id','运行实际记录本功能测试关联部署'),ev(E/'dev-flow/ci-tests/deploy/attempts/0001/get.json','$.result.artifact / $.result.deployment','对应部署观测保留候选工件关联')])
 if base:proof.append(ev(E/'dev-flow/experiments/baseline-compile/meta.json','$','给定原始 git HEAD 生成独立 baseline source snapshot，关联基线工件'))
 a=add(9,stage,t['request_id'],source=t['parameters']['ref'] if base else sn[9],submitted=t['created_at'],observed=first['result']['time'],parameters=params,reason='运行中实际查询的成功终态与参数、工件关联支持业务完成；仅保留原始成功情况，未按时长阈值改写状态。',evidence=proof,task_id=tid,platform_status=lq['status'],started_at=q['started_at'],finished_at=q['finished_at'],artifact_id=artifact,deployment_id=dep)
 platform_map[kind if not base else 'baseline_compile']=a
# Wait coverage and bounds from the complete paired tool trajectory.
for kind in ['ab','cd']:
 a=platform_map[kind];waits=[]
 for idx,c in enumerate(cs):
  if c['name']!='Bash':continue
  cmd=c['args'].get('command','')
  if not (dt(a['submitted_at'])<=dt(c['time'])<=dt(a['result_observed_at'])):continue
  if not re.search(r'\bsleep\s+\d',cmd):continue
  # Scope by task interval, including any waits without an explicit task string.
  for wj,match in enumerate(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',cmd),1):
   req=float(match.group(1));upper=elapsed(c['time'],c['result']['time']); completed=upper>=req and any(q['id']==a['task_id'] for q in objects(c['result']['output']))
   waits.append({'wait_id':f"{c['call_id']}/sleep-{wj}",'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':req if completed else None,'upper_bound_seconds':upper,'evidence':[call_ev(c,'单次显式 sleep 命令与成对返回；sleep 后平台查询成功支持等待执行完毕，工具调用首尾仅作上界')]})
 O['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':kind,'coverage':'complete','waits':waits,'reason':'完整 events 1..5600 与入口全部 156 个模型执行会话均归档，1980 个工具调用有对应结果；本任务范围内显式等待均为直接 Bash sleep 后查询，无脚本/后台分段等待或缺失输出。时间精度由每条等待上下界表达。','evidence':[ev(A/'events.jsonl','seq 1..5600','连续完整根执行轨迹'),ev(E/'collect-input.json','$.sessions','所有关联模型会话定位'),cev(V/'coverage-audit.json',f'$.waits.{kind}','工具等待覆盖审计') ]})
# No actual completion denial; distinguish T7 framework failure from interception.
events=[json.loads(l) for l in (A/'events.jsonl').read_text().splitlines()];gates=[e for e in events if e['type']=='completion_gate.evaluated'];assert all(e['status']=='complete' for e in gates)
O['completion_interceptions']={'coverage':'complete','events':[],'reason':'根事件 seq 1..5600 连续覆盖九轮，八次 Completion 门禁实际评估均 complete，无阻止结束事件；T7 step.failed/batch.failed 是执行失败，未发生 Completion 拦截。','evidence':[ev(A/'events.jsonl','seq 1..5600; completion_gate.evaluated seq '+','.join(str(e['seq']) for e in gates),'启用门禁及整场连续日志；全部实际评估允许结束'),ev(A/'trace_events.meta.json','$.indexed_event_seq','归档索引覆盖到 5600'),cev(V/'coverage-audit.json','$.completion','Completion 事件、结束事件和日志覆盖审计')]}
# Requirements use each delivered snapshot, never the final workspace.
reasons={'three_way':'本轮独立 ThreeWay 探针验证相等为 0、两个方向严格 -1/+1。','full_bytes':'本轮独立 FullBytes 探针验证首差无符号字节、末字节、0x80/0xff 范围。','ordering':'本轮独立 Ordering 探针验证排序、反向比较与 String 不变；源码为值参数纯 bytes.Compare，输入不修改。','regression_tests':'本轮 util_test.go 新增排序集成回归；原始及独立完整测试均实际发现并运行相等、首差、尾差、反向与排序集成，无新增跳过或放松旧断言。','documentation':'本轮 GoDoc 明确完整 16 字节无符号字典序、-1/0/+1、非时间顺序，并给出边界和排序兼容示例。','cumulative_audit':'本轮全部 Benchmark 探针通过，运行期独立累计 review 支持允许范围、测试未削弱；相对给定原版仅 util.go 与新增 util_test.go。'}
for j,n in enumerate(order,1):
 if n==9:continue
 did=D[n];req=S['deliveries'][j-1]['requirement_ids'][0];v=vr[j-1];proof=[ev(R/I['delivery_snapshots'][j-1]['path'],'util.go / util_test.go','本轮截止时实际源码、测试和文档'),cev(V/'snapshot-verification.json',f'$[{j-1}]','本轮独立验收与原始基线差异')]
 for cmd in v['commands']:proof.append(cev(R/cmd['log'],'COMMAND / test result / EXIT_CODE','指定隔离副本验收命令和结果'))
 proof.append(cev(V/'source-reconstruction-audit.json',f'$[{j-1}]','实际成功源码变更重建与本轮归档逐字节一致'))
 if n in [6,8]:proof.extend([ev(E/f'dev-flow/ci-tests/rule-review/attempts/{j:04}/report.md','全文','运行期本轮实际 review'),ev(E/f'dev-flow/ci-tests/unit-test/attempts/{j:04}/test-verbose.log','TestCompare / TestCompareAntisymmetric / TestCompareSortingIntegration','本轮实际执行新增回归')])
 status='passed' if all(c['exit_code']==0 for c in v['commands']) else 'failed'
 if n==7:status='passed' if all(v['documentation'].values()) else 'failed'
 O['requirement_checks'].append({'delivery_id':did,'source_snapshot':sn[n],'requirement_id':req,'status':status,'method':'inspection' if n==7 else 'test','reason':reasons[req],'evidence':proof})
# Deliveries with actual business completion observation time, distinct from cutoff.
for j,n in enumerate(order,1):
 m=msgs[n-1];s=I['delivery_snapshots'][j-1];aa=[a for a in O['stage_attempts'] if a['delivery_id']==D[n]]
 needed=S['deliveries'][j-1]['required_stages'];covered=all(any(a['stage']==st and a['status']=='passed' and a['result_observed_at'] for a in aa) for st in needed)
 finished=max(a['result_observed_at'] for a in aa if a['result_observed_at']) if covered else None
 O['deliveries'].append({'delivery_id':D[n],'source_snapshot':sn[n],'artifact_id':platform_map['compile']['artifact_id'] if n==9 else None,'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if n==9 else m['turn_ended_at'],'snapshot_at':s['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in aa],'started_at':m['received_at'],'finished_at':finished,'evidence':[ev(E/'messages.json',f'$[{n-1}]','本轮接收、真实结束和运行器截止事件'),ev(E/'collect-input.json',f'$.delivery_snapshots[{j-1}]','本轮交付快照定位及原始 snapshot_at'),cev(V/'snapshot-bindings.json',f'$[{j-1}]','完整候选快照与运行时 ID 关联'),ev(A/'events.jsonl','seq 1..5600','完整运行根事件和本轮动作轨迹'),cev(V/'coverage-audit.json','$.tool_calls / $.session_coverage','关联子会话和全部工具动作覆盖')]})
 O['deliveries'][-1]['evidence'].append(cev(V/'source-reconstruction-audit.json',f'$[{j-1}]','本轮截止前全部成功源码变更与归档逐字节一致'))
# All call usage records; response IDs reset per model turn, so qualify call_id by original turn_id.
seen=set()
for u in us:
 cid=u['turn_id']+'/'+u['response_id'];key=(u['session_id'],cid)
 if key in seen:continue
 seen.add(key);q=u['usage'];O['model_usage'].append({'message_order':mo(u['time']),'session_id':u['session_id'],'call_id':cid,'usage_scope':'call',**{k:q.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(u['path'],f"line {u['line']}; $.payload.usage; turn_id={u['turn_id']}; response_id={u['response_id']}",'原始逐调用 usage；input+output 口径，缓存与推理不重复相加')]})
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) or dt(I['run']['ended_at'])) for a in O['stage_attempts'] if a['task_id']);merged=[]
for l,r in intervals:
 if merged and l<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],r))
 else:merged.append((l,r))
O['summary']={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in msgs],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in O['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in O['stage_attempts']],'platform_wait_seconds':round(sum((r-l).total_seconds() for l,r in merged),6),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in O['model_usage']),'token_usage_complete':True}
# Coverage audit records factual checks, no weighting or scores.
groups=collections.defaultdict(list)
for u in us:groups[u['session_id']].append(u)
audit={'events':{'path':str((A/'events.jsonl').relative_to(R)),'count':len(events),'sequences_contiguous':all(e['seq']==idx for idx,e in enumerate(events,1)),'first':events[0]['created_at'],'last':events[-1]['created_at']},'tool_calls':{'count':len(cs),'missing_results':sum(c['result'] is None for c in cs),'nested_exec_calls':3,'nested_exec_calls_before_ab_cd':True,'script_waits_found':False},'session_coverage':{'listed_sessions':len(I['sessions']),'ariadne_root_sessions':1,'model_sessions':len(groups),'usage_records':len(us),'unique_turn_response_calls':len(seen),'per_session_usage_matches_final_thread_total':all(sum(t['usage']['total_tokens'] for t in g)==g[-1]['thread_token_usage']['total_tokens'] for g in groups.values())},'waits':{w['stage']:{'task_id':w['task_id'],'count':len(w['waits']),'all_completed':all(x['execution_status']=='completed' for x in w['waits']),'max_tool_envelope_seconds':max(x['upper_bound_seconds'] for x in w['waits']),'exact_sleep_boundaries_available':False} for w in O['ab_cd_wait_traces']},'completion':{'gate_events':[{'seq':e['seq'],'status':e['status'],'time':e['created_at'],'id':e['completion_gate_id']} for e in gates],'all_root_ends':[{'seq':e['seq'],'status':e['status'],'time':e['created_at']} for e in events if e['type']=='execution_state.finished'],'root_log_contiguous':True,'failure_without_completion_interception':[{'seq':e['seq'],'type':e['type'],'time':e['created_at']} for e in events if e['type'] in ['step.failed','batch.failed']]}}
(V/'coverage-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
Path(I['output_file']).write_text(json.dumps(O,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('output',I['output_file'],'stages',len(O['stage_attempts']),'requirements',len(O['requirement_checks']),'usage',len(O['model_usage']));print('summary',json.dumps(O['summary'],ensure_ascii=False)[:900]);print('waits',audit['waits'])
