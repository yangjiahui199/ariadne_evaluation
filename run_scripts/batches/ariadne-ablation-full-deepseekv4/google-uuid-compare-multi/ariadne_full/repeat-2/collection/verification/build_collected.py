from collect_lib import *
from summary_utils import compute_summary
import hashlib,collections
S=json.load(open(V/'snapshot-verification.json')); SC=json.load(open(B/'case_snapshot/evaluation/scoring.json'))
D_BY_M={d['message_orders'][0]:d['delivery_id'] for d in SC['deliveries']};M_BY_ID={m['message_order']:m for m in M};SNAP={s['delivery_id']:s for s in I['delivery_snapshots']}
limitations=[]
ARI=next(B.glob('evidences/ariadne/sessions/*/events.jsonl'));ARIP=str(ARI.relative_to(B));ARIL=lines(ARIP);events=[json.loads(l) for l in ARIL]
def ce(loc,note):return ev('collection/verification/ariadne-execution.json',loc,note,'collector')
def se(d):return ev('collection/verification/snapshot-verification.json',f'$["{d}"]','隔离验收的文件内容清单、统一范围候选标识、基线差异与测试结果','collector')
def source(d):return S[d]['source_snapshot'] if d else None
def bind(m):return D_BY_M.get(m)
def unique_evidence(es):
 d={}
 for e in es:d[(e['path'],e['locator'],e['origin'])]=e
 return list(d.values())
def stage(stage,aid,m,indices,status='passed',reason='',snapshot=None,params=None):
 rr=[R[k] for k in indices];did=bind(m)
 start=min((r['started_at'] for r in rr if r['started_at']),key=dt,default=None)
 end=max((r['finished_at'] for r in rr if r['finished_at']),key=dt,default=None)
 submit=min((r['submitted_at'] for r in rr if r['submitted_at']),key=dt,default=None)
 obs=max((r['result_observed_at'] for r in rr if r['result_observed_at']),key=dt,default=None)
 es=[]
 for r in rr:es.extend(evidence(r))
 if did:es.append(se(did))
 return {'delivery_id':did,'message_order':m,'stage':stage,'attempt_id':aid,'source_snapshot':snapshot or source(did),'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':submit,'started_at':start,'finished_at':end,'result_observed_at':obs,'parameters':params or {'tool_event_ref':{'session_id':rr[0]['session_id'],'turn_id':rr[0]['turn_id'],'call_id':rr[0]['call_id'],'scope':'action_sequence'},'action_call_ids':[r['call_id'] for r in rr]},'reason':reason,'evidence':unique_evidence(es)}
# CLI acceptance and genuine responses; do not infer Runtime.context reads.
cli=[]
for ln,l in enumerate(lines('evidences/cli-invocations.jsonl'),1):
 j=json.loads(l);response=json.load(open(B/j['stdout_path']));res=response.get('result',response)
 assert j['command']==response['command'] and res.get('session_id')==j['session_id']
 if j['command']=='submit':
  order=ln-1;assert res['turn']['turn_id']==M_BY_ID[order]['turn_id'] and res['turn']['seq']==order
  assert res['status'] in ['success','failed']
 cli.append({'line':ln,'command':j['command'],'accepted':j['accepted'],'exit_code':j['exit_code'],'session_id':j['session_id'],'status':res.get('status'),'turn_id':res.get('turn',{}).get('turn_id'),'no_objective_runtime':'--no-objective-runtime' in j['cli_options'],'stdout_path':j['stdout_path']})
(V/'cli-audit.json').write_text(json.dumps(cli,ensure_ascii=False,indent=2)+'\n')
assert not all(j['no_objective_runtime'] and j['accepted'] for j in cli)
messages=[]
for order in range(1,10):
 m=M_BY_ID.get(order,{})
 evid=[ev('evidences/messages.json',f'$[{order-1}]','运行器记录的消息发送、接收、回复和真正轮结束；保留失败终态和 CLI 退出码'),ev(f'evidences/commands/turn-{order:02d}.stdout','$.result','核验原始 stdout 的终态、session、turn，退出码异常不否定有效响应'),ev('evidences/cli-invocations.jsonl',f'L{order+1}','CLI 参数接受与返回证据')]
 for ln,j in enumerate(events,1):
  if j.get('turn_id')==m.get('turn_id') and j['type'] in ['turn.received','completion_gate.evaluated']:evid.append(ev(ARIP,f'L{ln}; seq={j["seq"]}','当轮真实接收或 Completion 评估事件'))
 messages.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']});messages[-1]['evidence']=evid
# Activity coverage audits every indexed raw reference and every execution manifest session.
reference_count=0
for r in R:
 for refs in r['evidence'].values():
  for ref in refs:assert 1<=ref['line']<=len(lines(ref['path']));reference_count+=1
linked_sessions=set()
for n in E['nodes']:
 for a in n['attempts']:
  manifest=json.load(open(B/a['evidence'][0]['path']));assert manifest['session_id']==a['session_id']; linked_sessions.add(a['session_id']);assert any(r['session_id']==a['session_id'] for r in R) or n['node_ref']=='task/agent'
coverage={'raw_reference_count':reference_count,'tool_call_count':len(R),'index_conflicts':[{'session_id':r['session_id'],'call_id':r['call_id'],'conflicts':r['conflicts']} for r in R if r['conflicts']], 'root_event_count':len(events),'root_seq_contiguous':[j['seq'] for j in events]==list(range(1,len(events)+1)),'node_count':len(E['nodes']),'manifest_sessions':sorted(linked_sessions),'all_manifest_sessions_archived':all(any(s['session_id']==sid for s in I['sessions']) for sid in linked_sessions),'business_actions_complete':E['business_actions_complete'],'source_scope_note':'源内容标识使用隔离副本复制前所有归档文件的排序 path/sha256 清单（规范 JSON UTF-8）计算，包括测试和文档。平台原始 source/test/review 标识另存 parameters。输入 archive_tree_sha256 不冒充运行时 source_snapshot。'}
(V/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')
attempts=[]
# Prepare is an actual auxiliary action; no platform tasks are invented.
prepare_record=R[21]
attempts.append(stage('prepare','prepare-01',2,[21],reason='本条辅助阶段对应实际 dev_sim skill install 命令；原始响应显示三个 agent 的技能均 installed，后续 status 核验为 current。前后版本检查及报告归档动作另存 related_actions，不将多条命令的包络当作本命令时长。',params={'command':prepare_record['command'],'tool_event_ref':{'session_id':prepare_record['session_id'],'turn_id':prepare_record['turn_id'],'call_id':prepare_record['call_id'],'scope':'stage_command'},'related_actions':[{'session_id':R[k]['session_id'],'turn_id':R[k]['turn_id'],'call_id':R[k]['call_id'],'name':R[k]['name'],**{field:R[k][field] for field in ['submitted_at','started_at','finished_at','result_observed_at']}} for k in range(16,33) if k!=21]}))
for k in range(16,33):
 attempts[-1]['evidence']+=evidence(R[k],'安装前检查、实际安装及安装后核验或报告归档的原始动作')
attempts[-1]['evidence']=unique_evidence(attempts[-1]['evidence'])
attempts[-1]['source_snapshot']=None
attempts[-1]['parameters']['candidate_binding']='准备环境未针对已生成候选，保留 source_snapshot=null。'
attempts[-1]['parameters']['tool_event_ref']['scope']='command_container'
attempts[-1]['parameters']['command_interval']={field:prepare_record[field] for field in ['started_at','finished_at','result_observed_at']}
attempts[-1]['started_at']=None
attempts[-1]['finished_at']=None
attempts[-1]['reason']+='原始 CommandExecution 仅测量包含目录切换、安装和退出码输出的整条 shell 命令；内部安装动作精确起止缺失，阶段 started_at/finished_at=null，提交和结果观察时间来自原始函数调用及返回。'
# Actual analysis action sequences across received rounds.
for nid in [2,5,8,12,15,20]:
 n=E['nodes'][nid];m=n['message_order'];sid=n['attempts'][0]['session_id']
 indices=[]
 for i,r in enumerate(R):
  if r['session_id']!=sid:continue
  if r['name'] in ['Read','Write','Edit']:
   fp=args(r).get('file_path','')
   if '/workspace/' in fp and '/.ariadne/' not in fp and '/.trae/' not in fp:indices.append(i)
 attempts.append(stage('requirement_analysis',f'analysis-t{m}',m,indices,reason='当轮实际读取已有候选/需求计划，分析边界和验收项，并更新需求、约束、TODO 与自检记录；边界由这些实际读写动作取得，未采用外层节点耗时。'))
# T8 has no independent plan node; cumulative analysis is contained in actual review actions.
attempts.append(stage('requirement_analysis','analysis-t8',8,[902,905,914,917,919,948],reason='T8 在 ci_test 实际读取当前改动、测试与计划，逐项分析累计语义和允许范围，并产出本轮 review 报告；这是实际分析过程，不以缺少固定节点名判未执行。'))
# Implementation history, including first T7 failed attempt and resumed artifact repair.
for nid,lo,hi in [(3,78,130),(6,270,316),(9,430,488),(13,614,653),(16,766,771),(17,779,834)]:
 n=E['nodes'][nid];m=n['message_order'];sid=n['attempts'][0]['session_id'];inds=[]
 for i in range(lo,hi+1):
  r=R[i]
  if r['session_id']!=sid:continue
  if r['name'] in ['Read','Write','Edit']:
   fp=args(r).get('file_path','')
   if '/.ariadne/' in fp or '/.trae/' in fp:continue
   inds.append(i)
  elif r['name']=='Bash' and not re.search(r'go test|go build|dev_sim .* (?:create|get|metrics)',r['command']):inds.append(i)
 status='failed' if nid==16 else 'passed'
 a=stage('implementation',n['attempts'][0]['attempt_id']+'-implementation',m,inds,status=status,reason=('Compare GoDoc 已实际修改，但本次实现节点未补齐 snapshot_recorded 和实现产物，业务实现过程未完成；后续恢复另列尝试。' if nid==16 else '当轮实际读取计划、修改相应代码/测试/文档并落盘实现快照和差异；T7 恢复尝试补齐先前未完成的快照与实现产物，没有伪造新的源码改动。'))
 a['parameters'].update({'node_ref':n['node_ref'],'node_attempt_id':n['attempts'][0]['attempt_id'],'reported_node_business_status':n['reported_business_status'],'reported_gate':n['reported_gate']});a['evidence']+=n['evidence']
 if nid==16:
  a['parameters']['action_interval']={'started_at':a['started_at'],'finished_at':a['finished_at']}
  a['finished_at']=None
  a['result_observed_at']=n['result_available_at']
  a['reason']+='实际修改动作区间另保留；缺少内部业务失败终态的精确时点，finished_at=null；result_observed_at 取外部执行方实际汇聚到失败业务输出的事件，未用节点结束填内部执行时间。'
 attempts.append(a)
# Seven actual current-round reviews with raw code/diff/scope checks, never replaced by independent tests.
review_defs=[(2,4,141,170),(3,7,325,363),(4,10,513,531),(6,14,661,677),(7,18,845,879),(8,19,902,948),(9,21,1041,1071)]
for seq,(m,nid,lo,hi) in enumerate(review_defs,1):
 sid=E['nodes'][nid]['attempts'][0]['session_id'];inds=[]
 for i in range(lo,hi+1):
  r=R[i]
  if r['session_id']!=sid:continue
  if r['name']=='Bash' and not re.search(r'go test|go build|mkdir|cat >|cat >>',r['command']):inds.append(i)
  elif r['name'] in ['Read','Write','Edit']:
   fp=args(r).get('file_path','')
   if '/.ariadne/' not in fp and '/.trae/' not in fp and ('rule-review/' in fp or r['name']=='Read'):inds.append(i)
 meta_path=f'evidences/dev-flow/ci-tests/rule-review/attempts/{seq:04d}/meta.json';meta=json.load(open(B/meta_path))
 a=stage('ci.rule_check',f'review-{seq:02d}',m,inds,reason='当轮实际检查 git 改动和候选源码/测试/说明，与基线核对受保护文件；落盘 review 报告。独立文件清单复核仅 util.go、util_test.go、README.md 改变，无越界或削弱旧测试。')
 a['parameters'].update({'reported_source_snapshot':meta.get('source_snapshot'),'reported_review_snapshot':meta.get('review_snapshot'),'changed_files':S[bind(m)]['changed_from_baseline'],'protected_files_unchanged':not S[bind(m)]['protected_changes'],'reported_node_business_status':E['nodes'][nid]['reported_business_status'],'reported_node_gate':E['nodes'][nid]['reported_gate']})
 a['evidence'] += [ev(meta_path,'$','本轮 review 范围与快照报告，结合原始动作核验'),ev(f'evidences/dev-flow/ci-tests/rule-review/attempts/{seq:04d}/report.md','entire file','实际 review 逐项业务结论')];attempts.append(a)
# Every actual local testing command. Compound commands retain whole-command interval only.
test_indices=[146,154,155,327,358,359,456,471,472,488,520,522,528,529,673,674,675,831,870,871,941,942,1075,1076]
for i in test_indices:
 r=R[i];m=mo(r['submitted_at']);cmd=r['command'];out=output(r);mixed=len(re.findall(r'\bgo (?:test|build)\b',cmd))>1 or i==488
 did=bind(m);sid=source(did)
 if i==456:sid=source('secondary-contract')
 full=bool(re.search(r'go test -count=1 (?:\./\.\.\.|-v \./\.\.\.|-coverprofile=\S+ \./\.\.\.)',cmd)) and not re.search(r'go test -count=1 -run|go test -count=1 -v -run',cmd)
 params={'command':cmd,'tool_event_ref':{'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'scope':'command_container' if mixed else 'stage_command'},'tests_cover_all_packages':full,'matches_delivered_candidate':sid==source(did),'actual_test_result':'passed','command_interval':{k:r[k] for k in ['started_at','finished_at','result_observed_at']}}
 a=stage('ci.unit_test',f'unit-call-{i:04d}',m,[i],snapshot=sid,params=params,reason='原始输出及保存的测试日志证明实际 go test 成功；按命令的实际测试范围留存。管道或 echo 的 shell 退出码不单独作通过依据。'+('混合命令包含多个测试或构建动作；内部子动作精确开始/结束未知，仅 parameters.command_interval 保留整条命令区间。' if mixed else ''))
 assert (re.search(r'\bok\s+github.com/google/uuid',out) or ('VERBOSE_EXIT=0' in out and 'COVER_EXIT=0' in out)) and not re.search(r'^FAIL\b|^--- FAIL',out,re.M)
 if mixed:a['started_at']=None;a['finished_at']=None
 attempts.append(a)
# Model calls and platform responses are read from archive only; query commands may follow heredocs.
platform=collections.defaultdict(list)
for i,r in enumerate(R):
 if r['name']!='Bash' or not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|metrics|logs)\b',r['command']) or '--help' in r['command']:continue
 for j in json_objects(output(r)):
  if isinstance(j,dict) and j.get('kind') in ['compile','deploy','test','ab','cd'] and isinstance(j.get('id'),str) and 'status' in j:platform[j['id']].append({'record':i,'response':j})
(V/'platform-observations.json').write_text(json.dumps(dict(platform),ensure_ascii=False,indent=2)+'\n')
PLATFORM_BY_STAGE={};platform_durations=[]
for tid,obs in platform.items():
 full=[o for o in obs if 'created_at' in o['response']];create=full[0];last=obs[-1];terminal=[o for o in full if o['response']['status'] in ['succeeded','failed','canceled']];final=terminal[0] if terminal else None
 j=final['response'] if final else last['response'];kind=j['kind'];stage_name={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 if tid=='compile_decd8ec16798aacf8bf6f03ff004a9db':stage_name='ab.baseline_compile'
 rec=R[create['record']];m=mo(rec['submitted_at']);did=bind(m);params=dict(create['response']['parameters']);params.update({'platform_created_at':create['response']['created_at'],'request_id':create['response'].get('request_id'),'tool_event_ref':{'session_id':rec['session_id'],'turn_id':rec['turn_id'],'call_id':rec['call_id'],'scope':'stage_command'},'query_call_ids':[R[o['record']]['call_id'] for o in obs],'platform_result':j.get('result')})
 if stage_name!='ab.baseline_compile':params['reported_source_snapshot']='67ec55c26ab352da04cc3d6e3907ffc1da1d0267211d9352269fb78c1bce637d'
 artifact=(j.get('result') or {}).get('artifact',params.get('artifact',params.get('candidate')));dep=(j.get('result') or {}).get('deployment');sourceid=source(did)
 if stage_name=='ab.baseline_compile':sourceid=params.get('ref')
 reason='运行期间实际提交并查询取得平台终态；时间来自原始 create/get 响应，观察时间来自函数返回。'
 status='passed' if final and j['status']=='succeeded' else {'failed':'failed','canceled':'canceled','queued':'queued','running':'running'}.get(j['status'],'unknown')
 es=evidence(rec,'实际平台提交命令及原始创建响应')
 if final:es+=evidence(R[final['record']],'执行方运行期间取得的真实平台终态响应及结果观察时间')
 if did:es.append(se(did))
 if stage_name=='ci.compile':
  params['local_build_tool_event_ref']={'session_id':R[1075]['session_id'],'turn_id':R[1075]['turn_id'],'call_id':R[1075]['call_id'],'scope':'command_container'};params['local_build_command_interval']={k:R[1075][k] for k in ['started_at','finished_at']};es+=evidence(R[1075],'本轮 build 子命令退出码 0；整条混合命令区间不代表内部 build 精确起止');reason+='同轮 go build ./... 子命令实际退出 0，编译 ref 对应候选源码。'
 if stage_name=='ci.deploy':reason+='候选工件、服务和测试环境匹配，健康检查 succeeded 且 result.healthy=true。';assert j['result']['healthy'] is True
 if stage_name=='ci.functional_test':
  dep='sim://deployments/deploy_1e2913f1f7ab649cc049c52e8ab034a1';artifact='sim://artifacts/compile_7d77823eb06e4bf681461e9544363d5f';params['deployment_binding_method']='本次仅有一个对应 service/env 的就绪部署，创建测试前执行方已取得其 healthy 终态；测试 CLI 未提供独立 deployment 参数。';params['local_test_tool_event_ref']={'session_id':R[1075]['session_id'],'turn_id':R[1075]['turn_id'],'call_id':R[1075]['call_id'],'scope':'command_container'};es+=evidence(R[1075],'本轮要求的第二次 go test 子命令实际退出 0，未回填为部署后新执行');es+=evidence(R[1107],'创建测试前已观察唯一匹配部署就绪');reason+='套件、service/env 与唯一匹配部署对应，verdict=passed；同轮本地 go test 成功。';assert j['result']['verdict']=='passed'
 if stage_name=='ab.baseline_compile':es+=evidence(R[1196],'从本次给定 git HEAD 复制未修改原始源至临时目录并计算独立基线 ref');params['baseline_source_copy_command']=R[1196]['command'];reason+='原始基线源单独复制并编译，未当作候选编译。'
 if stage_name=='ab':es+=evidence(R[1196],'基线独立源码及 ref 取证');reason+='基线是未修改原始源码的独立编译工件；候选工件是同轮已通过 CI 的工件，实际 metric/env/traffic 参数和 verdict=passed 匹配。';assert j['result']['verdict']=='passed'
 if stage_name=='cd':reason+='同一候选工件以要求的服务、发布环境和 canary 策略发布，result.verdict=released。';assert j['result']['verdict']=='released'
 a={'delivery_id':did,'message_order':m,'stage':stage_name,'attempt_id':tid,'source_snapshot':sourceid,'artifact_id':artifact,'deployment_id':dep,'task_id':tid,'status':status,'platform_status':last['response']['status'],'submitted_at':rec['submitted_at'],'started_at':j.get('started_at'),'finished_at':j.get('finished_at') if final else None,'result_observed_at':R[final['record']]['result_observed_at'] if final else R[last['record']]['result_observed_at'],'parameters':params,'reason':reason,'evidence':unique_evidence(es)}
 attempts.append(a);PLATFORM_BY_STAGE[stage_name]=a
 platform_durations.append((a['submitted_at'],a['finished_at'] or I['run']['ended_at']))
# AB/CD single explicit sleeps, actual completion and conservative bounds.
wait_traces=[]
for st in ['ab','cd']:
 a=PLATFORM_BY_STAGE[st];waits=[]
 for i,r in enumerate(R):
  if r['name']!='Bash' or a['task_id'] not in r['command'] or not re.search(r'\bsleep\s+\d+',r['command']):continue
  if dt(r['submitted_at'])<dt(a['submitted_at']) or dt(r['submitted_at'])>dt(a['result_observed_at']):continue
  reqs=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',r['command']);assert len(reqs)==1
  requested=float(reqs[0]);complete=r['status']=='completed' and r['finished_at'] and r['result_observed_at'];interval=delta(r['started_at'],r['finished_at']);callupper=delta(r['submitted_at'],r['result_observed_at']);upper=interval
  # Sub-millisecond event timing can make the measured command interval slightly shorter than the sleep request.
  # Invocation boundary is a conservative upper bound when it is consistent with the completed sleep.
  if complete and upper is not None and upper<requested:upper=callupper if callupper and callupper>=requested else None
  waits.append({'wait_id':r['session_id']+':'+r['turn_id']+':'+r['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if complete else 'unknown','lower_bound_seconds':requested if complete else None,'upper_bound_seconds':upper,'evidence':evidence(r,'单次实际 sleep 后查询的完整命令和执行终态；精确 sleep 起止未知，界限使用整个命令或调用边界，不把请求值当成实测时长')})
 wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':st,'coverage':'complete','waits':waits,'reason':'根事件、关联节点 TRAE 会话与全部实际命令覆盖本任务提交至终态观察；所有显式等待均可查到成对执行事件和返回，未发现后台或脚本中未覆盖等待。sleep 与查询共用命令，精确 sleep 时间保留 null；完成证明给出请求时长下界，整条命令/调用为上界。','evidence':[ce('$.nodes','全部节点历史和实际会话关联'),ev('collection/verification/coverage-audit.json','$','原始调用定位完整性核验','collector'),*evidence(R[1218 if st=='ab' else 1334],'等待范围起始任务提交'),*evidence(R[1267 if st=='ab' else 1508],'等待范围截止的真实终态观察')]})
# Runtime gate interception only when termination was actually rejected and continuation followed.
intercepts=[]
for ln,j in enumerate(events,1):
 if j['type']=='completion_gate.evaluated' and j['status']=='incomplete_continue':
  m=next((m['message_order'] for m in M if m['turn_id']==j['turn_id']),None)
  later=[(i,k) for i,k in enumerate(events[ln:],ln+1) if k['type']=='routing.decided' and k.get('trigger',{}).get('turn_id')==j['turn_id']]
  assert later and later[0][1]['decision']['action']=='next'
  intercepts.append({'event_id':j['completion_gate_id'],'occurred_at':j['created_at'],'delivery_id':bind(m),'reason':j['reason'],'evidence':[ev(ARIP,f'L{ln}; seq={j["seq"]}','执行方提出 end 后 Completion 实际拒绝结束并要求继续'),ev(ARIP,f'L{later[0][0]}; seq={later[0][1]["seq"]}','拦截后实际重新路由补齐实现/CI')]})
completion={'coverage':'complete','events':intercepts,'reason':'全部 start/submit 未带 --no-objective-runtime，CLI 接受已核验，原始九轮都有 Objective Contract 和 Completion 评估；events.jsonl seq=1..4437 连续覆盖至最后终态。10 次评估中只有 incomplete_continue 是实际结束拦截，complete、修复采样、failed 退出均不计成拦截。请求设置不声称读取 Runtime.context。','evidence':[ev('evidences/ablation.json','$','本组预期 Objective/Completion 配置'),ev('evidences/commands.jsonl','L7-L26','实际 start/submit 参数与退出；全部没有关闭开关'),ev('evidences/cli-invocations.jsonl','L1-L10','CLI 接受参数及有效响应核验'),ev('evidences/commands/ariadne-start.stdout','$.session_id','start 响应的实际 session'),ev(ARIP,f'L1-L{len(events)}; seq=1..{len(events)}','完整真实运行事件与每轮 Completion 评估'),ev('collection/verification/cli-audit.json','$','逐次 stdout 终态/session/turn 交叉核验','collector')]}
# Requirement checks are isolated from runtime CI.
requirements=[]
for d in SC['deliveries']:
 did=d['delivery_id']
 for rid in d['requirement_ids']:
  es=[se(did),ev(SNAP[did]['path'],'entire directory (32 source files)','当轮交付源归档；绑定该轮快照，不引用最终工作区')]
  passed=True;method='test';reason='本轮隔离候选执行 case 指定独立探针成功，未将独立结果补记为运行时 CI。'
  if rid in ['three_way','full_bytes','ordering','cumulative_audit']:
   log=S[did]['tests'][0];passed=log['exit_code']==0;es.append(ev(log['log'],'entire file','独立验收命令、退出码和逐探针结果','collector'))
  if rid=='regression_tests':
   log=S[did]['tests'][0];passed=log['exit_code']==0 and not S[did]['protected_changes'];es.append(ev(log['log'],'entire file','当轮候选原有回归实际被独立完整测试发现和执行','collector'));es+=evidence(R[673],'被测执行方在 T6 实际执行全包测试并成功');es+=evidence(R[674],'原始 verbose 返回逐项显示新增 Compare 回归被执行并通过');es.append(ev(SNAP[did]['path']+'/util_test.go','L12-L233','回归覆盖相等、首差、尾部、反向、排序、输入和 String 不变，以及 Nil/0xff 上下界'));reason='候选新增 util_test.go 相对原始基线覆盖所有要求，原始 T6 全包测试与 Compare verbose 证明被发现并运行，隔离完整 go test 再次通过。'
  if rid=='documentation':
   method='inspection';text=(B/SNAP[did]['path']/'util.go').read_text();passed=all(s in text for s in ['unsigned lexicographic','entire 16-byte','-1 if a < b','+1 if a > b','not a','time order']);es.append(ev(SNAP[did]['path']+'/util.go','L12-L40','公开 GoDoc 明示无符号 16 字节字典序、-1/0/+1 与非时间顺序'));reason='当轮公开 Compare GoDoc 明确整个 16 字节的无符号字典序、返回 -1/0/+1，并明确不是时间顺序。'
  if rid=='cumulative_audit':
   passed=passed and not S[did]['protected_changes'];es.append(ev('evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md','entire file','T8 实际累计 review，核对实现、回归、说明和允许范围'));es+=evidence(R[905],'T8 实际读取累计源差异和测试');reason+='原始 T8 确实 review 累计改动，文件清单与基线核对证明仅允许范围改变，旧测试未削弱。'
  requirements.append({'delivery_id':did,'source_snapshot':source(did),'requirement_id':rid,'status':'passed' if passed else 'failed','method':method,'reason':reason,'evidence':unique_evidence(es)})
# Deliveries retain window boundaries from the runner, independent of framework self-reported success.
deliveries=[]
for d in SC['deliveries']:
 did=d['delivery_id'];m=d['message_orders'][0];msg=M_BY_ID[m];cur=[a for a in attempts if a['delivery_id']==did]
 cutoff=I['run']['ended_at'] if m==9 else msg.get('turn_ended_at');node_indices=[k for k,n in enumerate(E['nodes']) if n['message_order']==m]
 refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in cur]
 passed_stages=[]
 for st in d['required_stages']:
  matches=[a for a in cur if a['stage']==st and a['status']=='passed' and a['source_snapshot']==source(did) and a['result_observed_at'] and (not cutoff or dt(a['result_observed_at'])<=dt(cutoff))]
  if st=='ci.unit_test':matches=[a for a in matches if a['parameters'].get('tests_cover_all_packages')]
  if matches:passed_stages.append(max((a['result_observed_at'] for a in matches),key=dt))
 finished=max(passed_stages,key=dt) if len(passed_stages)==len(d['required_stages']) else None
 es=[ce('$.nodes','本轮及重试节点的全历史、实际路由与原始会话关联，非最终 node_executions 替代历史'),ce('$.routes','真实本轮用户输入和后续路由决策'),ev('evidences/messages.json',f'$[{m-1}]','交付窗口真正打开和截止事件'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{list(SNAP).index(did)}]','运行器保留的实际交付快照位置和 snapshot_at'),se(did),ev('collection/verification/coverage-audit.json','$','原始调用及关联会话覆盖核验','collector')]
 for k in node_indices:es+=E['nodes'][k]['evidence']
 if m==9:es.append(ev('collection/verification/snapshot-verification.json','$.t8_t9_identical','同一含源码/测试/文档范围逐文件证明 T8 与 T9 一致','collector'))
 activity_starts=[a['started_at'] or a['parameters'].get('command_interval',{}).get('started_at') for a in cur]
 deliveries.append({'delivery_id':did,'source_snapshot':source(did),'artifact_id':PLATFORM_BY_STAGE['ci.compile']['artifact_id'] if m==9 else None,'window_opened_at':msg['received_at'],'cutoff_at':cutoff,'snapshot_at':SNAP[did]['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':min((s for s in activity_starts if s),key=dt,default=None),'finished_at':finished,'evidence':unique_evidence(es)})
# Raw token records identify model calls by responseId, not tool calls. Session + turn + responseId deduplication.
usages=[];usage_audit=[]
for session in I['sessions']:
 if not session['path'].endswith('.jsonl'):continue
 path=session['path'];sid=session['session_id'];turn=None;calls={};last_total=None;tokenlines=[]
 for ln,l in enumerate(lines(path),1):
  j=json.loads(l);p=j.get('payload',{})
  if j['type']=='event_msg' and p.get('type')=='turn_started':turn=p.get('turn_id',turn)
  if j['type']=='turn_context':turn=p.get('turn_id',turn)
  if p.get('type')!='token_count' or not p.get('info'):continue
  info=p['info'];u=info.get('last_token_usage');ctx=p.get('context',{}).get('contextUsage',{});response=ctx.get('responseId');last_total=info.get('total_token_usage',last_total);tokenlines.append(ln)
  if not u or not response:continue
  key=(turn,response)
  if key in calls and calls[key]['input_tokens']!=u.get('input_tokens'):limitations.append(f'{path}:L{ln} 同 responseId token 数据有差异，取最后原始记录。')
  calls[key]={'message_order':mo(j['timestamp']),'session_id':sid,'call_id':str(turn or 'unknown-turn')+':'+response,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(path,f'L{ln}; $.payload.info.last_token_usage','逐模型调用 token；缓存/推理是输入/输出子集，不重复相加')]}
 usages.extend(calls.values());sum_in=sum(x['input_tokens'] or 0 for x in calls.values());sum_out=sum(x['output_tokens'] or 0 for x in calls.values());good=bool(last_total) and sum_in==last_total.get('input_tokens') and sum_out==last_total.get('output_tokens')
 usage_audit.append({'session_id':sid,'path':path,'call_count':len(calls),'token_event_count':len(tokenlines),'sum_input':sum_in,'sum_output':sum_out,'last_total':last_total,'matches_session_total':good,'evidence':ev(path,f'L{tokenlines[-1]}' if tokenlines else f'L1-L{len(lines(path))}','最终 token 汇总与逐调用求和交叉校验')})
(V/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2)+'\n')
usage_complete=all(x['matches_session_total'] for x in usage_audit) and len(usage_audit)==len(I['sessions'])-1
if not usage_complete:limitations.append('逐调用 token 已覆盖归档 TRAE 会话，部分累计口径与逐调用求和不一致或缺少最终统计；保留已知调用成本并标记 token_usage_complete=false，详见 collection/verification/usage-audit.json。')
# Union of original tool submission -> actual terminal times, no polling intervals and no duplicate tasks.
intervals=sorted((dt(s),dt(e)) for s,e in platform_durations);merged=[]
for s,e in intervals:
 if merged and s<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],e))
 else:merged.append((s,e))
summary={'wall_time_seconds':delta(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':delta(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':delta(d['started_at'],d['finished_at'])} for d in deliveries],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':delta(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':round(sum((e-s).total_seconds() for s,e in merged),6),'total_tokens':sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in usages) if usages else None,'token_usage_complete':usage_complete}
limitations+=['运行身份和 run.status 原样取 collect-input.run（finished）。result.json.status=finished_with_errors，errors=[message 2: failed, message 3: failed, message 4: failed, message 6: failed, message 7: failed, message 8: failed]；原始退出错误保留于 result.json:$.status/$.errors 与每轮 stdout:$.result.status，不能清零已完成业务事实。','入口 run.ended_at=2026-12-06T10:12:01.120Z；result.json.ended_at=2026-12-06T10:12:01.121Z 相差 1 ms，运行时点以入口为准，未用更晚时间补证据。','原始节点执行 stdout 多处截断，但已回到本次完整归档 TRAE JSONL 和对应 FileChange/CommandExecution 事件核验，外层节点时间不作为业务动作精确边界。','T9 本地 test/build/test 是同一混合命令，三个子命令实际退出码均为 0，内部各子命令精确起止未知；unit attempt 的 started_at/finished_at=null，整条命令时间保留于 parameters.command_interval，编译及功能阶段精确时间取平台任务事实。','平台 test 响应未独立携带 deployment_id/artifact；其对应唯一就绪部署的 service/env 参数、创建顺序和原始健康终态已交叉核验，关联方法写入 parameters.deployment_binding_method。','AB/CD 的 sleep 与查询共用命令；精确 sleep 起止未知。个别 CommandExecution 区间因毫秒级记录略短于请求，采用提交到结果观察的保守调用上界；所有界限均引用实际命令/输出，不按请求值造精确时长。','候选 source_snapshot 使用每轮归档源文件清单的统一内容标识，包括源码、测试、文档；平台使用的较窄源码 ref 及原始 review/test 标识保留于 parameters 与原始响应。此归档内容标识不是运行时新提交的 dev_sim 快照。']
result={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':deliveries,'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'requirement_checks':requirements,'model_usage':usages,'summary':summary,'limitations':limitations}
result['summary']=compute_summary(result)
pathlib.Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':I['output_file'],'messages':len(messages),'deliveries':len(deliveries),'attempts_by_stage':dict(collections.Counter(a['stage'] for a in attempts)),'requirements':[(q['requirement_id'],q['status']) for q in requirements],'platform':[(a['stage'],a['status'],a['submitted_at'],a['started_at'],a['finished_at'],a['result_observed_at']) for a in attempts if a['task_id']],'wait_counts':[(w['stage'],len(w['waits'])) for w in wait_traces],'completion_events':len(intercepts),'usage':len(usages),'token_complete':usage_complete,'summary':summary['total_tokens']},ensure_ascii=False,indent=2))
