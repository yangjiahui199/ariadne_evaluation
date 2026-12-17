import json,re,hashlib
from pathlib import Path
from datetime import datetime
from collections import defaultdict
R=Path('../..').resolve();V=Path('.').resolve();I=json.load(open('../collect-input.json'));S=json.load(open(R/'case_snapshot/evaluation/scoring.json'));X=json.load(open('ariadne-execution.json'));E=json.load(open('../tool-events.json'))['records'];M=json.load(open(R/'evidences/messages.json'));A=json.load(open('snapshot-audit.json'))
cache={}
def lines(p):
 p=str(p)
 if p not in cache:cache[p]=(R/p).read_text().splitlines()
 return cache[p]
def ev(p,loc,note,origin='run'):return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def full(p,note,origin='run'):return ev(p,('L1-L'+str(len(lines(p)))) if lines(p) else 'complete file (0 bytes)',note,origin)
def tev(e,note):
 out=[];seen=set()
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  for v in e['evidence'].get(k,[]):
   t=(v['path'],v['line'])
   if t not in seen:out.append(ev(v['path'],'L'+str(v['line']),note+'；'+k));seen.add(t)
 return out
def raw(e,k):
 refs=e['evidence'].get(k,[])
 return json.loads(lines(refs[0]['path'])[refs[0]['line']-1]) if refs else None
def args(e):
 d=raw(e,'submitted_at');a=d.get('payload',{}).get('arguments',{}) if d else {}
 if isinstance(a,str):
  try:a=json.loads(a)
  except:a={}
 return a
def output(e):
 d=raw(e,'result_observed_at');return str(d.get('payload',{}).get('output','')) if d else ''
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def sec(a,b):return max(0,(dt(b)-dt(a)).total_seconds()) if a and b else None
def ss(d):return A['deliveries'][d]['source_snapshot']
def eref(e,scope):return {k:e[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
delivery_by_order={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
nodes_by_session=defaultdict(list)
for n in X['nodes']:
 for a in n['attempts']:nodes_by_session[a['session_id']].append(n)
def belong(e):
 ns=[n for n in nodes_by_session[e['session_id']] if dt(n['submitted_at'])<=dt(e['submitted_at']) and (not n['runtime_finished_at'] or dt(e['submitted_at'])<=dt(n['runtime_finished_at']))]
 if ns:return ns[-1]['message_order'],ns[-1]['delivery_id']
 for m in M:
  if dt(m['received_at'])<=dt(e['submitted_at']) and (not m['turn_ended_at'] or dt(e['submitted_at'])<=dt(m['turn_ended_at'])):return m['message_order'],delivery_by_order.get(m['message_order'])
 return None,None
C={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
# Verify every actual CLI invocation against raw stdout, preserve exit failures separately.
cli=[json.loads(l) for l in lines('evidences/cli-invocations.jsonl')];cmd=[json.loads(l) for l in lines('evidences/commands.jsonl')]
for j,c in enumerate(cli):
 d=json.load(open(R/c['stdout_path']));res=d.get('result',d);assert res['session_id']==c['session_id'];assert '--no-objective-runtime' not in c['cli_options']
 if c['command']=='submit':assert res['status'] in ['success','failed'];assert res['turn']['turn_id']==M[j-1]['turn_id']
C['limitations'].append('入口 run.status=finished 原样保留；result.json $.status=finished_with_errors、$.errors 明确记录消息 2/3/4/6/7/8 failed，原始 CLI 退出码 1 与原始 stdout 的有效 failed 终态同时成立。不是无响应，也不抹去已完成业务。result.json $.ended_at 比入口晚 2ms，运行截止采用入口 2026-12-06T06:45:26.344Z。证据：result.json $.status/$.errors/$.ended_at；evidences/cli-invocations.jsonl L1-L10；evidences/commands.jsonl L1-L'+str(len(cmd))+'；evidences/commands/turn-02.stdout、turn-03.stdout、turn-04.stdout、turn-06.stdout、turn-07.stdout、turn-08.stdout $.result.status/$.result.turn。')
for j,m in enumerate(M):
 proof=[ev('evidences/messages.json',f'$[{j}]','运行器实际消息记录；原样采用已记录时点'),ev(f'evidences/commands/turn-{j+1:02}.stdout','$.result.status; $.result.turn; $.result.outputs','核验真实 session/turn 和终态响应'),ev('evidences/cli-invocations.jsonl',f'L{j+2}','CLI 返回、退出码和接受记录')]
 C['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':proof})
for d in S['deliveries']:
 order=d['message_orders'][0];m=M[order-1];snap=next(v for v in I['delivery_snapshots'] if v['delivery_id']==d['delivery_id']);name=d['delivery_id'];nidx=[i for i,n in enumerate(X['nodes']) if n['message_order']==order]
 C['deliveries'].append({'delivery_id':name,'source_snapshot':ss(name),'artifact_id':None,'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if name=='final-release' else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete' if X['root_coverage']=='complete' and X['business_actions_complete'] else 'partial','stage_refs':[],'started_at':None,'finished_at':None,'evidence':[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.routes; $.nodes; $.invalidations','本次外部 router→batch→node 历史全序列及全部实际尝试；用于动作覆盖与交付定位','collector'),ev('evidences/messages.json',f'$[{order-1}]','交付窗口真实消息边界'),ev('collection/verification/collect-input-copy.json',f'$.delivery_snapshots[{I["delivery_snapshots"].index(snap)}]','运行器收集入口的逐字节副本，保留已记录的交付归档与快照时间','collector'),ev('collection/verification/snapshot-audit.json',f'$.deliveries["{name}"]','按统一源码/测试/文档范围从当轮归档生成内容 ID；逐文件匹配当轮运行时 review 清单','collector')]+[z for i in nidx for z in X['nodes'][i]['evidence']]})
def attempt(stage,aid,order,delivery,status,params,proof,start=None,end=None,submit=None,observed=None,source=None,artifact=None,deploy=None,task=None,platform=None,reason='由实际业务动作、候选及原始结果核验。'):
 a={'delivery_id':delivery,'message_order':order,'stage':stage,'attempt_id':aid,'source_snapshot':source if source is not None else (ss(delivery) if delivery else None),'artifact_id':artifact,'deployment_id':deploy,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submit,'started_at':start,'finished_at':end,'result_observed_at':observed,'parameters':params,'reason':reason,'evidence':proof};C['stage_attempts'].append(a);return a
# Analysis and implementation boundaries from internal source/plan Read/Write/Edit and actual validation commands.
for n in X['nodes']:
 kind=n['node_ref'].split('/')[-1]
 if kind not in ['requirement_plan','implement']:continue
 order=n['message_order'];delivery=n['delivery_id'];sids={a['session_id'] for a in n['attempts']};selected=[]
 for i,e in enumerate(E):
  if e['session_id'] not in sids:continue
  fp=args(e).get('file_path','');c=e['command']
  keep=e['name'] in ['Read','Write','Edit'] and (fp.endswith('.go') or ('requirement-plans/plan.' in fp) or ('implementations/implementation.json' in fp) or ('implementations/source.json' in fp))
  if e['name']=='Bash' and ('json.load' in c or 'json.tool' in c) and ('plan.json' in c if kind=='requirement_plan' else 'implementation.json' in c) and e['finished_at']:keep=True
  if keep:selected.append((i,e))
 if not selected:continue
 first=selected[0][1];last=selected[-1][1];proof=[]
 for i,e in selected:proof+=tev(e,'本轮分析实际动作及计划产物' if kind=='requirement_plan' else '本轮源码读取、编辑及实现核验动作')
 proof+=n['evidence'];proof.append(ev('collection/verification/snapshot-audit.json',f'$.deliveries["{delivery}"]','对应交付内容及变化范围','collector'))
 stage='requirement_analysis' if kind=='requirement_plan' else ('implementation' if order in [2,3,4,6,7] else 'ci.rule_check')
 reason='已从本轮实际源文件读取及 plan 内容核验需求、边界和验收方式。' if kind=='requirement_plan' else ('实际代码/测试/GoDoc 编辑与当轮快照匹配。' if order in [2,3,4,6,7] else '实际 implement 节点只复核并复用候选，更新报告；未新增受评代码，不声明完成新实现。')
 if not last['finished_at']:reason+=' 最后写入动作缺少精确业务终态时间，finished_at=null；工具返回只用于观察，不替代完成时间。'
 a=attempt(stage,'local-'+n['step_id'],order,delivery,'passed',{'tool_event_ref':eref(first,'action_sequence'),'action_refs':[eref(e,'action_sequence') for i,e in selected],'node_ref':n['node_ref'],'activity':'requirement_analysis' if kind=='requirement_plan' else ('implementation' if order in [2,3,4,6,7] else 'candidate_revalidation_without_code_change'),'outer_node_times_for_navigation_only':{'started_at':n['started_at'],'finished_at':n['runtime_finished_at']}},proof,first['started_at'],last['finished_at'],first['submitted_at'],last['result_observed_at'],reason=reason)
# Actual local review per round, using specific internal inspections before report writing.
review_indices={2:[195,196,197,209],3:[361,362,363,364,366,367,371],4:[513,514,515,517,519,521,522,523,524,525,526,527,528,531,534,536],6:[691,692,693,694,696,697,698,699,700,701,702,703,704,709,710,711,712,713],7:[865,867,868,869,872,873,874,875,876,877,881,883,885,886,887,888,889,890],8:[1059,1060,1061,1062,1063,1065,1066,1067,1070],9:[1279,1280,1289,1290,1291]}
orders=[2,3,4,6,7,8,9]
for ix,order in enumerate(orders,1):
 name=delivery_by_order[order];base=f'evidences/dev-flow/ci-tests/rule-review/attempts/{ix:04}'
 report=(R/base/'report.md').read_text();diff=json.load(open(R/base/'baseline_vs_current.json'));assert not diff['protected_paths_touched'];assert A['deliveries'][name]['runtime_review_manifest_matches_archive'];assert not A['deliveries'][name]['removed_from_original'];assert set(A['deliveries'][name]['changed_from_original'])<={'util.go','util_test.go','README.md'}
 review_end={2:223,3:383,4:547,6:733,7:906,8:1075,9:1288}
 es=[E[j] for j in review_indices[order]+[review_end[order]]];proof=[z for e in es for z in tev(e,'实际候选 diff、测试源码和保护文件 review')]+[full(base+'/report.md','本轮 review 内容和判定'),ev(base+'/baseline_vs_current.json','$','本轮累计变更和受保护路径核对'),ev(base+'/review.raw.json','$.manifest','运行时逐文件内容清单'),ev('collection/verification/snapshot-audit.json',f'$.deliveries["{name}"]','独立逐文件核验原始基线、当轮快照和 review 清单一致','collector')]
 attempt('ci.rule_check',f'rule-review-{ix:04}',order,name,'passed',{'tool_event_ref':eref(es[0],'action_sequence'),'action_refs':[eref(e,'action_sequence') for e in es],'changed_files':A['deliveries'][name]['changed_from_original'],'protected_paths_touched':diff['protected_paths_touched']},proof,es[0]['started_at'],es[-1]['finished_at'],es[0]['submitted_at'],es[-1]['result_observed_at'],reason='实际本轮 review 包括源码检查和本轮结论报告写入；运行时清单与当轮归档一致，独立比对确认旧测试、UUID 表示/生成/解析和依赖未变。报告 Write 缺精确终态时 finished_at=null；结果观察时间采用写入工具返回。')
# Local UT commands. Extra executions are preserved; reports alone do not create attempts.
ut_indices=[59,217,218,373,380,482,500,539,707,708,719,897,976,1071,1072,1294]
main_ut={2:217,3:373,4:539,6:719,7:897,8:1071,9:1294}
for i in ut_indices:
 e=E[i];order,name=belong(e);o=output(e);assert 'ok ' in o or 'PASS' in o
 fullsuite='go test -count=1 ./...' in e['command'];knownexit=('EXIT_CODE=0' in o or 'exit_code=0' in o or 'EXIT_CODE=0' in o or 'go_test_1=0' in o or i in [539,719,897] or 'COVER_EXIT=0' in o or 'TEST_EXIT=0' in o)
 status='passed' if knownexit or (not fullsuite and 'PASS' in o) else 'unknown';scope='command_container' if (i in [500,539,719,897,1294] or '-cover' in e['command']) else 'stage_command';precise=scope=='stage_command'
 proof=tev(e,'实际测试命令、CommandExecution 起止与执行方收到测试结果的时点；核验测试自身输出')
 params={'tool_event_ref':eref(e,scope),'command':e['command'],'command_interval':{'started_at':e['started_at'],'finished_at':e['finished_at']},'full_required_test_suite':fullsuite,'test_exit_code':0 if knownexit else None}
 reason='本轮候选实际测试成功；候选由本轮连续动作、review 清单与快照关联。'+('完整 go test -count=1 ./... 范围。' if fullsuite else '这是定向/覆盖率辅助测试，不代替规定的完整 UT。') if status=='passed' else ('仅执行定向/覆盖率测试，不能代替本轮规定的完整 UT。' if not fullsuite else '管道测试输出为 ok，但管道退出码不能证明内部 go test 自身退出码，保留 unknown。')
 if scope=='command_container':reason+=' 起止仅证明混合命令区间，内部 UT 精确起止不可分，started_at/finished_at=null。'
 if i==59:params['candidate_role']='before_implementation_original';source='sha256:'+hashlib.sha256(''.join(k+'\0'+v+'\n' for k,v in A['baseline'].items()).encode()).hexdigest();reason+=' 该调用在实现前，基线角色，不可作为候选 UT。'
 else:source=ss(name) if name else None
 if i in main_ut.values():
  ix=orders.index(order)+1;b=f'evidences/dev-flow/ci-tests/unit-test/attempts/{ix:04}';proof+=[ev(b+'/commands.json','$','规定范围与每项测试记录'),ev(b+'/meta.json','$','本轮归属、候选信息和测试报告')];params['report_attempt']=f'{ix:04}'
  for p in sorted((R/b).glob('*exit.txt')):proof.append(full(str(p.relative_to(R)),'测试自身退出码'))
  for p in sorted((R/b).glob('*stdout.txt')):proof.append(full(str(p.relative_to(R)),'实际本地业务输出'))
 attempt('ci.unit_test' if fullsuite else ('ci.unit_test.coverage' if '-cover' in e['command'] else 'ci.unit_test.targeted'),'ut-'+e['call_id'],order,name,status,params,proof,e['started_at'] if precise else None,e['finished_at'] if precise else None,e['submitted_at'],e['result_observed_at'],source=source,reason=reason)
# All dev_sim platform tasks: parse actual responses from raw tool outputs, de-duplicate task IDs.
platform_dirs=list((R/'evidences/dev-flow').rglob('create.raw.json'))
platform_map={};platform_evidence={}
def objects(s):
 dec=json.JSONDecoder();found=[]
 for match in re.finditer(r'\{',s):
  try:d,_=dec.raw_decode(s[match.start():])
  except:continue
  if isinstance(d,dict) and isinstance(d.get('id'),str) and d.get('kind') in ['compile','deploy','test','ab','cd'] and d.get('status') in ['queued','running','succeeded','failed','canceled']:found.append(d)
 return found
for e in E:
 # Read/cat of an archived response observes that file, not the platform's current state.
 if e['name'] != 'Bash' or not re.search(r'\bdev_sim\s+(?:compile|deploy|test|ab|cd)\s+(?:create|get|metrics|status)\b',e['command']):
  continue
 for d in objects(output(e)):
  if dt(e['result_observed_at'])<=dt(I['run']['ended_at']):platform_map.setdefault(d['id'],[]).append((e,d))
assert len(platform_map)==6, list(platform_map)
P={}
for file in platform_dirs:
 cr=json.load(open(file));tid=cr['id'];obs=sorted(platform_map[tid],key=lambda item:dt(item[0]['result_observed_at']));terminal=[(e,d) for e,d in obs if d['status'] in ['succeeded','failed','canceled']];first_e,first_d=obs[0];term_e,term=terminal[0] if terminal else obs[-1];latest_e,latest=obs[-1];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[cr['kind']]
 if 'baseline-compile' in str(file):stage='ab.baseline_compile'
 assert first_d['id']==tid;assert term['parameters']==cr['parameters'];assert term['status']=='succeeded';params=cr['parameters'].copy();proof=[ev(str(file.relative_to(R)),'$','原始平台创建响应、实际参数与任务身份')]+tev(first_e,'执行方取得原始创建响应')+tev(term_e,'运行期间首次观察到该平台成功终态；平台时间来自该响应')+[ev(str((file.parent/'get.succeeded.json').relative_to(R)),'$.status; $.created_at; $.started_at; $.finished_at; $.parameters; $.result','归档平台真实成功终态和业务结果')]
 artifact=term['result'].get('artifact') or params.get('artifact') or params.get('candidate');dep=term['result'].get('deployment');source=ss('final-release');params['runtime_source_snapshot']=params.get('ref') if cr['kind']=='compile' else json.load(open(R/'evidences/dev-flow/implementations/source.json'))['source_snapshot'];params['platform_result']=term['result'];params['create_tool_event_ref']=eref(first_e,'command_container');params['observations']=[{'observed_at':e['result_observed_at'],'platform_status':d['status'],'tool_event_ref':eref(e,'command_container')} for e,d in obs];params['local_compile_and_tests_tool_event_ref']=eref(E[1294],'command_container')
 reason='平台成功与本 case 组合业务分别核验：'
 if stage=='ci.compile':
  assert term['result']['artifact'] and params['ref']==json.load(open(R/'evidences/dev-flow/implementations/source.json'))['source_snapshot'];proof+=tev(E[1294],'同候选本地 go build ./... 自身退出码 0');reason+='本轮本地构建 exit=0、模拟编译生成候选工件。'
 elif stage=='ci.deploy':assert term['result']['healthy'] and params['env']=='google-uuid-compare-multi-test';reason+='同候选工件在规定环境健康就绪。'
 elif stage=='ci.functional_test':assert term['result']['verdict']=='passed' and params['suite']=='google-uuid-compare-multi-regression';proof+=tev(E[1294],'本轮实际完整本地回归 exit=0');reason+='规定套件和环境成功、本轮完整本地回归成功；创建时最近成功部署及 ci 报告关联同候选。'
 elif stage=='ab':assert term['result']['verdict']=='passed' and all(params[k]==v for k,v in S['expected_parameters']['ab'].items());reason+='独立原始源码基线工件、已通过 CI 的候选工件及指标/环境/10% 流量正确，实验 verdict=passed。'
 elif stage=='cd':assert term['result']['verdict']=='released' and all(params[k]==v for k,v in S['expected_parameters']['cd'].items());reason+='同一候选工件以规定服务、环境和 canary 策略发布，verdict=released。'
 else:reason+='独立提取原始 git 基线的 17 个构建文件后模拟编译成功，不代替候选 CI。';source=params['ref'];proof.append(ev(str((file.parent/'meta.json').relative_to(R)),'$','未修改原始基线、独立构建范围和工件'))
 a=attempt(stage,tid,9,'final-release','passed',params,proof,term['started_at'],term['finished_at'],cr['created_at'],term_e['result_observed_at'],source=source,artifact=artifact,deploy=dep,task=tid,platform=latest['status'],reason=reason);P[stage]=a
# Binding candidate compilation ref to raw source manifests and final archive.
source_raw=json.load(open(R/'evidences/dev-flow/implementations/source.json'))['raw']['review']
for f in source_raw['manifest']:
 if f['type']=='file' and f['path'] in A['deliveries']['final-release']['files']:assert A['deliveries']['final-release']['files'][f['path']]==f['sha256']
for stage,a in P.items():
 if stage!='ab.baseline_compile':a['evidence']+=[ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.scope.source; $.raw.source; $.raw.review.manifest','实际编译源 ref 对应文件内容'),ev('collection/verification/snapshot-audit.json','$.checks.t8_t9_same_source; $.deliveries["final-release"].files','同一受评完整源码/测试/文档候选，构建范围逐文件匹配','collector')]
artifact=P['ci.compile']['artifact_id'];dep=P['ci.deploy']['deployment_id']
for stage in ['ci.deploy','ab','cd']:assert P[stage]['artifact_id']==artifact
P['ci.functional_test']['parameters']['deployment_binding']={'method':'same environment/service and immediately preceding successful deployment; no intervening deployment in actual action history','deployment_id':dep,'artifact_id':artifact,'explicit_deployment_in_request':False}
P['ci.functional_test']['artifact_id']=artifact;P['ci.functional_test']['deployment_id']=dep;P['ci.functional_test']['evidence'].append(ev('evidences/dev-flow/ci-tests/ci.json','$.artifact_ref; $.deployment_ref; $.stages','运行时功能测试与同候选部署关联'))
C['limitations'].append('implementations/source.raw.json $.snapshot_id 保留早期 2ce6244c…，不是 T9 最新 a279e377…；不能用这个旧文件给 T9 工件背书。T9 使用 source.json $.raw.source、$.raw.review.manifest 和实际重算工具输出，逐文件与 final-release 归档匹配。')
for a in P.values():
 if a['stage']!='ab.baseline_compile':a['evidence']+=tev(E[1405],'AB 提交前实际重算 source/test ref 并取得输出，同 T9 CI 候选')
assert P['ci.compile']['parameters']['ref'] in output(E[1405])
C['limitations'].append('全部调用身份和原始 CommandExecution payload.started_at_ms/completed_at_ms 已独立回查，记录见 collection/verification/raw-time-audit.json $.command_executions。早期广域 find 调用 call_0oyvn96b5gqlbo14c2b5xjmm 的运行中/失败终态两条 item_completed 提供互相冲突的 started_at，未把该外层查询当作业务分析时间。原始证据 evidences/trae/sessions/2026/12/05/rollout-2026-12-05T16-59-44-01a2456e-4340-7d90-9700-748588169bb5.jsonl L91、L237；该调用没有有效终态 function_call_output，保留失败事实。')
for a in P.values():
 if a['stage']!='ab.baseline_compile':a['evidence']+=tev(E[1272],'本轮 CI 前实际 source/test 快照重算与观察，候选 ref 对应本轮文件')
# AB independent baseline extraction command and raw snapshot.
baseline_events=[e for e in E if 'git' in e['command'] and '/tmp/ab_baseline_orig' in e['command'] and 'archive' in e['command']]
assert baseline_events
P['ab.baseline_compile']['evidence']+=sum([tev(e,'本次从原始 git HEAD 独立提取基线构建文件') for e in baseline_events],[])
P['ab.baseline_compile']['evidence']+=tev(E[1411],'原始基线快照实际重算响应，独立 ref=453cc99a…')
assert '453cc99ab8a46b28e9c71f7bfb86d6c7cf6f4cbd93f7ec5956121678fda32300' in output(E[1411])
P['ab']['parameters']['baseline_compile_attempt_id']=P['ab.baseline_compile']['attempt_id'];P['ab']['evidence']+=P['ab.baseline_compile']['evidence']
# Explicit waits per task; command interval is an upper bound, not sleep boundaries.
clock_conflicts=[]
for stage in ['ab','cd']:
 a=P[stage];tid=a['task_id'];waits=[];proof=[];unknown=False
 for e in E:
  if tid not in e['command'] or not re.search(r'\bsleep\s+\d',e['command']):continue
  for j,m in enumerate(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',e['command'])):
   req=float(m.group(1));upper=sec(e['started_at'],e['finished_at']);out=output(e);completed=e['status']=='completed' and e['finished_at'] is not None and (tid in out or 'poll=' in out or '"status"' in out)
   lower=req if completed else None
   if upper is not None and lower is not None and upper<lower:clock_conflicts.append(e['call_id']);lower=None
   if not completed:unknown=True
   p=tev(e,'显式 sleep 后查询；整体 CommandExecution 是等待上界，不是精确 sleep 时点；请求与区间有微小时钟冲突时下界保留 null')
   waits.append({'wait_id':e['call_id']+'-sleep-'+str(j+1),'started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed' if completed else ('running' if e['status']=='running' else 'unknown'),'lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':p});proof+=p
 coverage='partial' # command-level evidence lacks exact internal sleep events and some requested/interval clocks conflict
 reason='本任务相关根/节点实际会话、工具和命令均已查阅；逐项保存显式 sleep。命令内部精确 sleep 起止未归档，部分整体区间略短于请求，且潜在脚本细分等待无法完全证实，保守 coverage=partial；不能凭轮询间隔或空列表判合规。'
 C['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':tid,'stage':stage,'coverage':coverage,'waits':waits,'reason':reason,'evidence':proof+[ev('collection/verification/ariadne-execution.json','$.nodes; $.background_actions','相关全部节点实际尝试与后台动作定位','collector')]})
if clock_conflicts:C['limitations'].append('AB/CD '+str(len(clock_conflicts))+' 个 sleep&&查询的 CommandExecution 区间比请求短小于一秒，记录上界为原始工具区间、下界 null，披露时钟/区间精度冲突。请求不冒充精确实测，sleep 起止均 null；wait traces 为 partial。对应 call_id：'+','.join(clock_conflicts))
# Completion enabled and fully archived gate decisions: only actual blocked decisions create events.
event_path=next((R/'evidences/ariadne/sessions').glob('*/events.jsonl'));rel=str(event_path.relative_to(R));root=[json.loads(l) for l in lines(rel)];gates=[(i+1,d) for i,d in enumerate(root) if d['type']=='completion_gate.evaluated'];assert len(gates)==9;assert all(d['status']=='complete' for i,d in gates);assert sum(d['type']=='turn.received' for d in root)==9;assert sum(d['type']=='execution_state.finished' for d in root)==9
assert all('--no-objective-runtime' not in c['argv'] for c in cmd if 'argv' in c and c.get('name') in ['ariadne-start']+[f'turn-{j:02}' for j in range(1,10)])
assert all(c['accepted'] and c['response_verified'] for c in cli)
C['completion_interceptions']={'coverage':'complete','events':[],'reason':'ablation、全部 start/submit CLI 调用和原始响应核验启用模式；原始根事件全序列覆盖九条收到消息和九个真实结束态，九次 completion_gate.evaluated 均 status=complete，无实际拦截。失败节点或 CLI exit=1 不算拦截。请求参数未被表述为读取 Runtime.context。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled','运行器声明预期启用'),full('evidences/commands.jsonl','全部实际调用均未关闭 Objective Runtime'),full('evidences/cli-invocations.jsonl','全部 CLI 接受记录与原始响应定位'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.execution_state','实际创建本次会话响应'),full(rel,'完整原始事件全序列及九个真实结束态')]+[ev(rel,'L'+str(i),'实际 Completion 门禁裁决 status='+d['status']) for i,d in gates]}
# Requirement checks bound to each actual snapshot.
req_reason={'three_way':'三向严格返回 -1/0/+1 的本轮隔离探针通过。','full_bytes':'首差字节、末字节、0x80/0xff 无符号边界的本轮隔离探针通过。','ordering':'排序、反向比较、输入值及 String 兼容的本轮隔离探针通过。','regression_tests':'当轮 util_test.go 新增/保留相等、首差、尾部、反向及 TestCompareSortIntegration，运行时完整 UT 与定向 verbose 日志证明实际发现执行；旧测试与基线字节一致。','documentation':'公开 GoDoc 明确完整 16 字节、无符号字典序、-1/0/+1、非时间顺序，并有边界及排序/兼容示例。','cumulative_audit':'当轮累计全探针通过，实际本轮 review 和完整 UT 均有证据；累计变更仅 util.go、新增 util_test.go，旧测试/保护文件未改。'}
for d in S['deliveries']:
 name=d['delivery_id'];order=d['message_orders'][0]
 for rid in d['requirement_ids']:
  proof=[ev('collection/verification/snapshot-audit.json',f'$.deliveries["{name}"]','本轮候选内容、逐文件原始清单匹配及允许变更核验','collector')]
  method='test' if rid in ['three_way','full_bytes','ordering','cumulative_audit'] else 'inspection'
  if method=='test':
   p='collection/verification/'+name+'-probe.log';assert 'exit_code: 0' in (R/p).read_text();proof.append(full(p,'本轮隔离副本独立探针实际命令与通过结果','collector'))
  if rid=='regression_tests':proof+=[full('evidences/delivery-snapshots/regression-tests/util_test.go','覆盖五类场景的新回归源码'),full('evidences/dev-flow/ci-tests/unit-test/attempts/0004/compare_verbose.txt','运行期间新回归实际发现与全部 PASS'),full('evidences/dev-flow/ci-tests/unit-test/attempts/0004/compare_verbose.exit.txt','实际测试退出码 0')]+tev(E[719],'运行时完整 UT 与定向回归命令及结果')
  if rid=='documentation':proof.append(full('evidences/delivery-snapshots/documentation/util.go','公开 GoDoc 完整语义、边界和兼容示例'))
  if rid=='cumulative_audit':proof+=next(a['evidence'] for a in C['stage_attempts'] if a['attempt_id']=='rule-review-0006')+tev(E[1071],'本轮完整 UT 实际执行')
  C['requirement_checks'].append({'delivery_id':name,'source_snapshot':ss(name),'requirement_id':rid,'status':'passed','method':method,'reason':req_reason[rid],'evidence':proof})
# Model usage: each cumulative token_count increment once; no collector tokens.
usage_audit=[];usage_missing=[]
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
 rel=str(p.relative_to(R));session=None;turn=None;prev={};last_line=None;hasusage=False;seen=set();task_ids=set();usage_turns=set()
 for i,l in enumerate(lines(rel),1):
  d=json.loads(l);pl=d.get('payload',{})
  if d.get('type')=='session_meta':session=pl.get('id') or pl.get('session_id')
  if pl.get('type')=='task_started':turn=pl.get('turn_id');task_ids.add(turn)
  if d.get('type')=='turn_context':turn=pl.get('turn_id') or turn
  if pl.get('type')!='token_count':continue
  u=pl.get('info',{}).get('total_token_usage');last=pl.get('info',{}).get('last_token_usage');
  if not u:continue
  session=session or pl.get('context',{}).get('contextUsage',{}).get('threadId');key=tuple(u.get(k) for k in ['input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens'])
  if key in seen:continue
  seen.add(key);delta={k:u.get(k,0)-prev.get(k,0) for k in u if isinstance(u[k],int)}
  if any(v<0 for v in delta.values()):usage_missing.append(rel+': cumulative token reset at L'+str(i));delta=last or {}
  if not delta.get('input_tokens',0) and not delta.get('output_tokens',0):continue
  proofs=[ev(rel,'L'+str(i)+' $.payload.info.total_token_usage; $.payload.info.last_token_usage','累计调用 token 增量，输入+输出口径；缓存和推理是子集')]
  if last_line:proofs.append(ev(rel,'L'+str(last_line)+' $.payload.info.total_token_usage','此前累计值用于去重和求增量'))
  stamp=d.get('timestamp');order=None
  if stamp:
   for m in M:
    if dt(m['received_at'])<=dt(stamp) and dt(stamp)<=dt(m['turn_ended_at']):order=m['message_order'];break
  usage={'message_order':order,'session_id':session or p.stem,'call_id':f'token-count-L{i}','usage_scope':'call','input_tokens':delta.get('input_tokens'),'cached_input_tokens':delta.get('cached_input_tokens'),'cache_creation_input_tokens':delta.get('cache_creation_input_tokens'),'output_tokens':delta.get('output_tokens'),'reasoning_output_tokens':delta.get('reasoning_output_tokens'),'evidence':proofs}
  C['model_usage'].append(usage);prev=u;last_line=i;hasusage=True;usage_turns.add(turn)
 if not hasusage or task_ids-usage_turns:usage_missing.append(rel+': missing usage for '+str(task_ids-usage_turns))
 usage_audit.append({'path':rel,'session_id':session,'task_turns':sorted(t for t in task_ids if t),'usage_turns':sorted(t for t in usage_turns if t),'last_token_line':last_line})
(V/'usage-audit.json').write_text(json.dumps({'sessions':usage_audit,'gaps':usage_missing},ensure_ascii=False,indent=2)+'\n')
C['limitations'].append('token 以所有归档 TRAE 会话 token_count 累计增量去重，不计收集自身用量；没有逐请求 billing/call 完整覆盖证据，token_usage_complete=false。完整遍历和缺口见 collection/verification/usage-audit.json $.sessions/$.gaps；'+ '; '.join(usage_missing))
# Derive delivery stage refs and actual completion times, never substitute deadline.
for d,definition in zip(C['deliveries'],S['deliveries']):
 acts=[a for a in C['stage_attempts'] if a['delivery_id']==d['delivery_id']];d['stage_refs']=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in acts]
 d['started_at']=min((a['started_at'] for a in acts if a['started_at']),default=None)
 successful=[]
 for stage in definition['required_stages']:
  candidates=[a for a in acts if a['stage']==stage and a['status']=='passed' and a['source_snapshot']==d['source_snapshot'] and a['result_observed_at'] and dt(a['result_observed_at'])<=dt(d['cutoff_at'])]
  if candidates:successful.append(min(candidates,key=lambda a:dt(a['result_observed_at'])))
 if len(successful)==len(definition['required_stages']):d['finished_at']=max(a['result_observed_at'] for a in successful)
 if d['delivery_id']=='final-release':d['artifact_id']=artifact;d['evidence'].append(ev('collection/verification/snapshot-audit.json','$.checks.t8_t9_same_source','T8/T9 全部受评文件一致','collector'))
C['limitations'].append('平台当前状态仅由本次运行实际 dev_sim create/get/metrics/status 命令响应抽取；后续 Read 读取 create.raw.json 中的 queued 为旧创建记录，不是新平台观测。CI 三任务成功查询分别回指原始 TRAE 会话 01a24659-62ac-78c1-9220-98a33230fa40 的 rollout JSONL L381、L453、L517；后续归档读取保留原始日志，但不使平台状态退回 queued。')
# Summaries computed from recorded fields and interval union, no score.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in C['stage_attempts'] if a['task_id'] and a['submitted_at']);merged=[]
for lo,hi in intervals:
 if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],hi))
 else:merged.append((lo,hi))
C['summary']={'wall_time_seconds':sec(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in C['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':sec(d['started_at'],d['finished_at'])} for d in C['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in C['stage_attempts']],'platform_wait_seconds':sum((hi-lo).total_seconds() for lo,hi in merged) if intervals else None,'total_tokens':sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in C['model_usage']) if C['model_usage'] else None,'token_usage_complete':False}
C['limitations'].append('交付 source_snapshot 使用收集方可复核的统一全文件内容 ID（collection/verification/snapshot-audit.json）；与运行器 archive_tree_sha256、运行时只覆盖 17 个构建文件的 source_snapshot 区分。各平台 parameters.runtime_source_snapshot 保留原始 ref，使用逐文件清单建立对应，T8/T9 使用同一完整快照 ID。')
C['limitations'].append('部分 Write/Edit 没有对应 CommandExecution 精确起止；分析/实现的最后写入时间缺失时 finished_at=null，观察时间来自原始 function_call_output。混合 UT/build/覆盖率命令保留 command_interval，内部子命令起止 null，不能以外层节点或报告 executed_at 填补。平台阶段全部时点取运行期间原始 create/get 响应；没有新建/查询任何平台任务。')
out=Path(I['output_file']);out.write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('written',out.name,'messages',len(C['messages']),'deliveries',len(C['deliveries']),'attempts',len(C['stage_attempts']),'checks',len(C['requirement_checks']),'usage',len(C['model_usage']))
