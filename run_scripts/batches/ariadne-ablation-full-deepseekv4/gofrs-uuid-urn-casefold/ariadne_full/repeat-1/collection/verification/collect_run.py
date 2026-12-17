import json,re,datetime,collections,hashlib
from pathlib import Path
V=Path(__file__).resolve().parent
I=json.loads((V.parent/'collect-input.json').read_text()); R=Path(I['run_dir']); D=json.loads(Path(I['tool_events_file']).read_text())['records']; X=json.loads(Path(I['ariadne_execution_file']).read_text()); S=json.loads((Path(I['case_root'])/'evaluation/scoring.json').read_text()); DID=S['deliveries'][0]['delivery_id']
cache={}
def lines(p):
 p=R/p if not Path(p).is_absolute() else Path(p)
 if str(p) not in cache:cache[str(p)]=p.read_text().splitlines()
 return cache[str(p)]
def raw(ref):return json.loads(lines(ref['path'])[ref.get('line',1)-1])
def ev(p,loc,note,origin='run'):return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def file_ev(p,note,origin='run'):return ev(p,f'L1-L{len(lines(p))}',note,origin)
def refs(i,note='原始工具调用、CommandExecution 及执行方收到的返回'):
 out=[];seen=set()
 for k,v in D[i]['evidence'].items():
  for q in v:
   key=(q['path'],q['line'])
   if key not in seen:out.append(ev(q['path'],f"L{q['line']}",note+'；'+k));seen.add(key)
 return out
args=[]
for i,r in enumerate(D):
 q=r['evidence']['submitted_at'][0];e=raw(q);p=e['payload'];assert p['type']=='function_call' and p['call_id']==r['call_id'];assert e['timestamp']==r['submitted_at'];a=json.loads(p['arguments']);args.append(a)
 for o in r['observations']:
  e=raw(o);assert e['payload']['type']=='function_call_output' and e['payload']['call_id']==r['call_id'];assert e['timestamp']==o['timestamp']
 for key,ms in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
  if r[key] and r['name']=='Bash':
   q=r['evidence'][key][0];e=raw(q);p=e['payload'];assert p['type']=='item_completed' and p['item']['id']==r['call_id'];t=datetime.datetime.fromtimestamp(p[ms]/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z');assert t==r[key]
def outputs(i):return [(o,raw(o)['payload']['output']) for o in D[i]['observations']]
def ref(i,scope):return {k:D[i][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def interval(i):return {k:D[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return (dt(b)-dt(a)).total_seconds() if a and b else None
SOURCE=json.loads((R/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/source-snapshot.json').read_text())['snapshot_id'];TEST=json.loads((R/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/test-snapshot.json').read_text())['snapshot_id'];ART='sim://artifacts/compile_81328aebc3c5f9de02ca2b2904b35047';DEP='sim://deployments/deploy_067eb7e5f9cf48f3153228afbcb5c8c8'
A=[]
def add(stage,aid,reason,evidence,**kw):
 a=dict(delivery_id=DID,message_order=1,stage=stage,attempt_id=aid,source_snapshot=SOURCE,artifact_id=None,deployment_id=None,task_id=None,status='passed',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason=reason,evidence=evidence);a.update(kw);A.append(a);return a
# Local action sequences: only actual inner actions bound the process, never outer node times.
def sequence(stage,first,last,ids,reason,paths,finish=True,source=SOURCE):
 evidence=sum((refs(i) for i in ids),[])+[file_ev(p,'运行时业务产物') for p in paths]
 return add(stage,'local-'+stage,reason,evidence,source_snapshot=source,submitted_at=D[first]['submitted_at'],started_at=D[first]['started_at'],finished_at=D[last]['finished_at'] if finish else None,result_observed_at=D[last]['result_observed_at'],parameters={'tool_event_ref':ref(first,'action_sequence'),'action_refs':[ref(i,'action_sequence') for i in ids],'action_intervals':[interval(i) for i in ids]})
sequence('prepare',4,25,[4,11,13,14,25],'实际检查 dev_sim 0.2.9、安装并核验三种 agent 的 skill，产物校验成功；属实际执行的辅助阶段，不替代任何 CI。',['evidences/dev-flow/prepare/installation.json'],source=None)
# Installation is a process across commands, not a standard analysis/implementation/review action_sequence override.
prepare_attempt=A[-1]
prepare_attempt['parameters'].pop('tool_event_ref')
prepare_attempt['parameters']['action_refs']=[{k:D[i][k] for k in ['session_id','turn_id','call_id']} for i in [4,11,13,14,25]]
prepare_attempt['parameters']['process_description']='Actual installation and verification across the cited commands; start/end are process boundaries, not the duration of the first command.'
sequence('requirement_analysis',38,80,[38,39,40,41,68,69,73,74,78,80],'实际读取解析实现、两入口和现有回归，产出需求/范围/兼容性/验收及 CI→AB→CD 计划并校验。边界来自内部读取至计划产物校验；写操作无精确执行起止，保留其调用/返回区间。',['evidences/dev-flow/requirement-plans/plan.json','evidences/dev-flow/requirement-plans/logs/analysis.md'],source=None)
sequence('implementation',86,151,[86,88,92,93,117,121,122,123,127,128,131,133,140,144,148,151],'候选代码的 ASCII 前缀比较和双入口回归已实现。实际源码/计划读取、Edit/Write、快照及末次自检组成过程；末次自检前后无源码修改，候选 manifest 与交付归档逐文件一致。',['evidences/dev-flow/implementations/changes.diff','evidences/dev-flow/implementations/source.json'])
sequence('ci.rule_check',164,196,[164,188,189,190,191,195,196],'已实际检查 diff、go.mod、基线及候选 manifest：仅 codec.go 解析和注释变动，新增测试，其余保护文件不变。最终报告 Write 有成功返回但无精确完成事件，finished_at 保留 null；不影响业务判定。',['evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule_report.md','evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-snapshot.json','evidences/dev-flow/worktree/baseline.json'],finish=False)
# Mixed command intervals do not become exact subcommand intervals.
for i,stages in [(131,['ci.unit_test','ci.local_build','ci.local_functional_test']),(151,['ci.unit_test']),(192,['ci.unit_test']),(193,['ci.local_build','ci.local_functional_test'])]:
 out='\n'.join(s for o,s in outputs(i));assert 'ok  \tgithub.com/gofrs/uuid/v5' in out
 if i==131:assert out.count('EXIT=0')==3
 if i==193:assert 'BUILD_EXIT=0' in out and 'REGRESSION_EXIT=0' in out
 if i==192:assert 'EXIT=0' in out and 'coverage: 99.7%' in out
 for stage in stages:
  mixed=i!=192
  params={'tool_event_ref':ref(i,'command_container' if mixed else 'stage_command'),'command':D[i]['command'],'command_interval':interval(i),'test_snapshot':TEST}
  if i==192:params['statement_coverage_percent']=99.7
  add(stage,f'local-{i}-{stage}','对应候选上的 Go 1.25.0 命令成功，核验了测试输出与内部退出码。'+('本命令含多个动作，其区间只记在 command_interval；子动作精确起止未知。' if mixed else '单测命令执行区间来自 CommandExecution，覆盖全包并报告 99.7% 语句覆盖率。'),refs(i)+([] if i!=192 else [file_ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage-func.txt','运行时覆盖率报告')]),submitted_at=D[i]['submitted_at'],started_at=None if mixed else D[i]['started_at'],finished_at=None if mixed else D[i]['finished_at'],result_observed_at=D[i]['result_observed_at'],parameters=params)
platform_specs=[('ci.compile',205,215),('ci.deploy',219,228),('ci.functional_test',232,241),('ab.baseline_compile',293,310),('ab',314,380),('cd',448,592)]
P={}
for stage,ci,gi in platform_specs:
 def task_json(i):
  for o,out in outputs(i):
   for l in out.splitlines():
    if l.startswith('{'):
     try:d=json.loads(l)
     except ValueError:continue
     if d.get('id') and d.get('kind'):return o,d
  raise AssertionError(i)
 co,create=task_json(ci);go,get=task_json(gi);assert create['id']==get['id'] and get['status']=='succeeded' and get['result']
 params=dict(create['parameters']);params.update({'request_id':create['request_id'],'platform_created_at':create['created_at'],'submit_tool_event_ref':ref(ci,'command_container'),'terminal_tool_event_ref':ref(gi,'command_container')})
 artifact=ART;source=SOURCE;deploy=None;reason=''
 if stage=='ci.compile':
  assert params['repo']=='gofrs/uuid' and params['ref']==SOURCE and get['result']['artifact']==ART
  params['local_build_action_refs']=[ref(131,'command_container'),ref(193,'command_container')];reason='本地 go build 的内部退出码为 0，平台终态 succeeded 产出同一 SOURCE 的候选工件。'
 elif stage=='ci.deploy':
  assert params['artifact']==ART and get['result']['deployment']==DEP and get['result']['healthy'] is True and params['env']=='gofrs-uuid-urn-casefold-test';deploy=DEP;reason='候选工件部署至规定测试环境，终态成功且 healthy=true，保留真实部署引用。'
 elif stage=='ci.functional_test':
  assert get['result']['verdict']=='passed' and params['suite']=='gofrs-uuid-urn-casefold-regression' and params['service']=='gofrs-uuid-urn-casefold' and params['env']=='gofrs-uuid-urn-casefold-test';deploy=DEP;params['deployment_link_basis']='发起前已观察唯一测试部署 healthy=true；create 的 env/service 与该部署一致，232 命令及230/231前置动作绑定本轮部署。平台响应本身未给 deployment ID。';params['local_functional_test_action_refs']=[ref(131,'command_container'),ref(193,'command_container')];reason='本地限定功能回归及同一服务/环境的模拟套件均通过。平台未返回 deployment ID，关联依据发起前已观察并选用的唯一部署。'
 elif stage=='ab.baseline_compile':
  source=params['ref'];artifact=get['result']['artifact'];params['baseline_reconstruction_action_ref']=ref(291,'command_container');reason='以 git HEAD:codec.go 和未改动的其它源码在临时目录重建上游基线并实际计算快照，随后独立编译成功；不替代候选 CI 编译。'
 elif stage=='ab':
  assert params['candidate']==ART and params['baseline']=='sim://artifacts/compile_622f2e7caedcad98c4689a486bf158c1' and get['result']['verdict']=='passed';assert all(params[k]==v for k,v in S['expected_parameters']['ab'].items());reason='独立未修改基线工件与通过 CI 的同一候选工件按实际指标/环境/流量提交，实验成功且 verdict=passed。监控中的一次 shell 语法错误未产生新的平台尝试。'
 elif stage=='cd':
  assert params['artifact']==ART and get['result']['verdict']=='released';assert all(params[k]==v for k,v in S['expected_parameters']['cd'].items());reason='按实际服务/环境/canary 策略发布 CI 与 AB 验证过的同一候选工件，原始终态 succeeded 且 verdict=released。'
 evidence=refs(ci)+refs(gi)
 if stage=='ci.compile':evidence+=refs(131)+refs(193)
 if stage=='ci.functional_test':evidence+=refs(193)+refs(228)+refs(230)+refs(231)
 if stage=='ab.baseline_compile':evidence+=refs(291)+refs(286)+[file_ev('evidences/dev-flow/worktree/baseline.json','未修改基线文件 hashes'),ev('collection/verification/snapshot-audit.json','$.baseline_setup_checked_files; $.baseline_setup_mismatches','基线22个文件逐一匹配本case给定的上游源码','collector')]
 a=add(stage,'platform-'+create['id'],reason,evidence,source_snapshot=source,artifact_id=artifact,deployment_id=deploy,task_id=create['id'],platform_status=get['status'],submitted_at=D[ci]['submitted_at'],started_at=get['started_at'],finished_at=get['finished_at'],result_observed_at=go['timestamp'],parameters=params);P[stage]=a
# Retain actual failed local diagnostics without converting them to failed release tasks.
for i,stage in [(416,'cd.preflight_inspection'),(456,'cd.monitoring_diagnostics')]:
 add(stage,f'local-{i}-{stage}','目录/运行归档检查命令退出 '+str(D[i]['exit_code'])+'；原始输出保留。此命令没有发起平台任务，不推翻后续发布成功事实。',refs(i),status='failed',submitted_at=D[i]['submitted_at'],started_at=D[i]['started_at'],finished_at=D[i]['finished_at'],result_observed_at=D[i]['result_observed_at'],parameters={'tool_event_ref':ref(i,'command_container'),'command':D[i]['command'],'command_interval':interval(i),'exit_code':D[i]['exit_code']})
# Sort by actual submission; do not duplicate polling tasks.
A.sort(key=lambda a:(a['submitted_at'] or '',a['attempt_id']))
W=[]
for stage in ['ab','cd']:
 a=P[stage];waits=[]
 for i,r in enumerate(D):
  if r['session_id']!=D[314 if stage=='ab' else 448]['session_id'] or not (dt(a['submitted_at'])<=dt(r['submitted_at'])<=dt(a['result_observed_at'])):continue
  match=re.search(r'(?:^|[;\n])\s*sleep\s+([0-9]+)',r['command'])
  if not match:continue
  requested=float(match.group(1));out='\n'.join(s for o,s in outputs(i));failed=i==366
  assert r['finished_at'] and r['result_observed_at']
  # Pair command and return to prove execution. The envelope is an upper bound, not an exact sleep interval.
  upper=elapsed(r['submitted_at'],r['result_observed_at']);lower=0 if failed else requested
  if failed:upper=0
  assert upper>=lower
  waits.append(dict(wait_id=f'wait-{r["call_id"]}',started_at=None,finished_at=None,requested_seconds=requested,execution_status='interrupted' if failed else 'completed',lower_bound_seconds=lower,upper_bound_seconds=upper,evidence=refs(i,'实际等待命令与成对执行/返回；'+('shell 解析报错，sleep 未执行，实际等待为 0。' if failed else '命令完整执行，sleep 正常返回；上下界为请求下界和调用至返回的整体上界，非精确 sleep 起止。CommandExecution 整体区间为 '+str(interval(i))))))
 W.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=stage,coverage='complete',waits=waits,reason='提交至终态被观察期间的实际 handler 全会话已归档并核对全部工具调用；没有任务接手、子会话或含隐藏等待的监控脚本，全部显式等待均有成对 CommandExecution/返回，后台附件可回查。外部框架轮询间隔不记作 sleep。命令含 echo 或查询，精确 sleep 起止为 null；部分命令的 ms 区间略小于请求值，保留原事件并使用更宽的调用/返回上界。',evidence=[file_ev(D[314 if stage=='ab' else 448]['evidence']['submitted_at'][0]['path'],'该平台任务实际执行及等待的完整 handler 会话')]+refs(314 if stage=='ab' else 448)+refs(380 if stage=='ab' else 592)))
# All raw sessions and calls coverage, independent of index.
seen_calls=set();session_meta=[];raw_session_evidence=[];usage=[];usage_audit=[]
keys=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
 rel=str(p.relative_to(R));events=[json.loads(l) for l in lines(rel)];meta=next(e for e in events if e['type']=='session_meta');sid=meta['payload']['id'];session_meta.append(sid);raw_session_evidence.append(file_ev(rel,'完整 TRAE 会话，核验工具与模型用量覆盖'))
 prev={k:0 for k in keys};current=None;last=None;lastline=None
 for n,e in enumerate(events,1):
  payload=e.get('payload',{})
  if e['type']=='response_item' and payload.get('type')=='function_call':seen_calls.add((sid,payload['call_id']))
  if e['type']=='event_msg' and payload.get('type')=='task_started':current=payload['turn_id'];last=None
  if e['type']=='event_msg' and payload.get('type')=='token_count':last=payload['info']['total_token_usage'];lastline=n
  if e['type']=='event_msg' and payload.get('type')=='task_complete':
   assert last is not None and current==payload['turn_id'];delta={k:last.get(k,0)-prev.get(k,0) for k in keys};assert all(v>=0 for v in delta.values());prev={k:last.get(k,0) for k in keys}
   usage.append(dict(message_order=1,session_id=sid,call_id=current,usage_scope='turn',**delta,evidence=[ev(rel,f'L{lastline}; $.payload.info.total_token_usage','真实 session 累计 usage；相减前一 turn 累计值后取得本 turn 用量，修复/续查不重复统计'),ev(rel,f'L{n}; $.payload.turn_id','真实 turn 完成边界与用量归属')]));usage_audit.append({'session_id':sid,'turn_id':current,'last_token_line':lastline,'turn_complete_line':n,'delta':delta,'cumulative':dict(prev)})
 assert current and last
assert seen_calls=={(r['session_id'],r['call_id']) for r in D}
assert set(session_meta)=={s['session_id'] for s in I['sessions'] if s['path'].startswith('evidences/trae/')}
(V/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2)+'\n')
ROOT=next((R/'evidences/ariadne/sessions').iterdir());EP=str((ROOT/'events.jsonl').relative_to(R));events=[json.loads(l) for l in lines(EP)];assert [e['seq'] for e in events]==list(range(1,len(events)+1))
assert len(events)==1671 and events[0]['type']=='turn.received' and events[-1]['type']=='execution_state.finished'
assert json.loads((R/'evidences/commands/turn-01.stdout').read_text())['result']['status']=='success'
assert json.loads((R/'evidences/commands/turn-01.stdout').read_text())['result']['turn']['turn_id']==events[0]['turn_id']
assert json.loads((R/'result.json').read_text())['errors']==[]
gates=[(n,e) for n,e in enumerate(events,1) if e['type'].startswith('completion_gate.')];assert len(gates)==1 and gates[0][1]['status']=='complete'
M=json.loads(Path(I['messages_file']).read_text());messages=[{k:m[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json',f'$[{j}]','运行器记录的计划消息实际时点'),ev(EP,'L1; $.created_at','原始 turn.received 接收时间'),ev(EP,'L1669; $.created_at','原始 runtime_output.emitted 回复时间')]} for j,m in enumerate(M)];assert [m['message_order'] for m in messages]==[1]
# Evidence links for this delivery use the external full execution sequence as requested.
xe=ev('collection/verification/ariadne-execution.json','$.routes; $.nodes[*].attempts; $.evidence','本次外部 router→batch→node→结果完整历史及实际会话关联','collector')
delivery=dict(delivery_id=DID,source_snapshot=SOURCE,artifact_id=ART,window_opened_at=I['run']['started_at'],cutoff_at=I['run']['ended_at'],snapshot_at=D[133]['result_observed_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in A],started_at=next(a['started_at'] for a in A if a['stage']=='requirement_analysis'),finished_at=P['cd']['result_observed_at'],evidence=refs(133,'运行期间实际观察到候选源码/测试/全树快照')+[xe,ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','原始运行器归档的身份、窗口与交付快照定位；对应字段与收集入口一致','run'),ev('case_snapshot/evaluation/scoring.json','$.deliveries[0].window_start; $.deliveries[0].deadline','case 明确声明 run_start/run_end 为窗口边界'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot','运行时实际候选源码标识'),ev('collection/verification/snapshot-audit.json','$.manifest_mismatches; $.extra_archive_files; $.diff; $.file_hashes','独立逐文件核验交付归档与运行时 manifest 一致，archive_tree_sha256 未当作源码快照','collector')]+refs(593)+P['cd']['evidence'])
checks=[]
logs=json.loads((V/'verification-retry-results.json').read_text());assert len(logs)==4 and all(l['exit_code']==0 for l in logs)
probe=(V/'verify-retry-1.log').read_text();tests={'string_api':'TestBenchmarkFromString','unmarshal_api':'TestBenchmarkUnmarshalText','invalid_rejected':'TestBenchmarkRejectInvalid','legacy_forms':'TestBenchmarkKeepLegacy'}
for rid in S['deliveries'][0]['requirement_ids']:
 evidence=[ev('collection/verification/snapshot-audit.json','$.source_snapshot; $.file_hashes; $.manifest_mismatches','验收对象绑定本次交付且与运行候选一致','collector')]
 if rid in tests:
  assert f'--- PASS: {tests[rid]}' in probe
  n=next(n for n,l in enumerate(probe.splitlines(),1) if f'--- PASS: {tests[rid]}' in l);evidence+=[ev('collection/verification/verify-retry-1.log',f'L{n}','隔离副本中的 case 隐藏探针命名测试通过','collector'),ev('collection/verification/verification-retry-results.json','$[0].argv; $[0].exit_code','实际 Go 1.25.0 命令及退出码 0','collector')];reason=tests[rid]+' 通过；case 探针仅加入 verification 副本，未补记运行时 CI。'
 else:
  reason='逐文件核验仅 codec.go 解析相关改动及新增 _test.go，保护测试/依赖/构建规则未改；新增双入口穷举与非法输入回归，独立全包和功能回归均通过。';evidence+=[ev('collection/verification/snapshot-audit.json','$.diff; $.manifest_mismatches; $.extra_archive_files; $.baseline_setup_mismatches','仅两文件差异且完整交付匹配','collector'),file_ev('evidences/delivery-snapshots/gofrs-uuid-urn-casefold/codec_urn_casefold_test.go','新增双入口、128种前缀及拒绝非法输入回归'),file_ev('evidences/dev-flow/implementations/changes.diff','生产差异仅限解析逻辑及说明注释'),ev('collection/verification/verification-retry-results.json','$[1]; $[2]; $[3]','独立全包/构建/功能回归通过','collector')]
 checks.append(dict(delivery_id=DID,source_snapshot=SOURCE,requirement_id=rid,status='passed',method='inspection' if rid=='scope_and_tests' else 'test',reason=reason,evidence=evidence))
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(I['run']['ended_at'])) for a in A if a['task_id']);merged=[]
for start,end in intervals:
 if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
 else:merged.append((start,end))
limitations=[
 '原始 CLI start/submit 均 accepted=true、exit_code=0，不带 --no-objective-runtime；原始事件确有 Objective 创建和 Completion 检查。请求参数未被解释为 Runtime.context 读取。result.json status=finished、errors=[]。',
 '混合命令的内部 UT/本地构建/功能回归没有子命令精确执行事件，相关 started_at/finished_at 为 null，保留 CommandExecution 总区间；rule-review 的最后 Write 无精确完成时点，finished_at=null。分析/实现边界用实际读写和产物校验过程，不使用外层节点时长。',
 '部分 sleep 的 CommandExecution 区间比请求300/150秒略短（例如 call_x350j4ddp0m4jbkzikqwloef 为299.877秒），原始时钟有小幅差异；不将其视为精确 sleep 时长。已完整执行的请求只用作下界，调用至收到返回区间作为上界；wait 精确起止均为null。',
 'AB 监控 call_zlb6g31y770o2fsa8qvktb48 因引号语法错误退出2，sleep未执行；保留 interrupted 请求及0实际时长界，不新建AB尝试。另保留两个CD本地检查失败，其不影响已观察的平台成功事实。',
 '首次独立验收因默认 Go 工具链下载网络超时未执行测试，日志及退出保存在 verification-results.json 和 verify-1..4.log；使用预装Go1.25.0重试全部通过，独立验收不补记运行时CI。',
 '平台 test create/get 未提供 deployment ID；关联以同轮发起前观察到的唯一服务/环境匹配的健康部署、原始命令及选用证据核验，非从期望参数补值。',
 'Ariadne handler usage 的 completed_at 误记为调用启动附近，且修复续查 usage 是同 session 累计值；使用实际 TRAE task/CommandExecution 时间取证，按真实turn累计差值去重成本，不重复计入外层usage或它的早期完成时间。'
]
completion=dict(coverage='complete',events=[],reason='完整原始外部事件 seq 1..1671、CLI成功响应、Completion trace与meta均覆盖本轮；唯一 Completion evaluated 为 complete，随后 finalization accepted。修复无效响应不是实际门禁拦截；未发现实际阻止结束事件。',evidence=[file_ev(EP,'原始外部事件完整全序列'),file_ev(str((ROOT/'trace_events.meta.json').relative_to(R)),'原始trace索引覆盖至seq1671'),ev(EP,'L1667-L1671','Router end、唯一门禁complete、输出及实际finalization accepted'),file_ev(str((ROOT/'objective_traces/completion_gate_b6869b329f864f5abfd6b7e1bb90245f/trace.json').relative_to(R)),'Completion初始响应、修复与最终complete轨迹'),ev('evidences/ablation.json','$.objective_runtime_enabled','预期Objective开启，与实际事件核验'),file_ev('evidences/cli-invocations.jsonl','实际接受的CLI参数及响应关联'),file_ev('evidences/commands.jsonl','实际start/submit调用与退出'),ev('evidences/commands/turn-01.stdout','$.result.status; $.result.turn; $.result.paths','原始CLI成功终态和session/turn')])
summary=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],delivery_elapsed_seconds=[{'delivery_id':DID,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],stage_attempt_elapsed_seconds=[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in A],platform_wait_seconds=sum((end-start).total_seconds() for start,end in merged),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=True)
C=dict(schema_version=4,run=I['run'],messages=messages,deliveries=[delivery],stage_attempts=A,ab_cd_wait_traces=W,completion_interceptions=completion,requirement_checks=checks,model_usage=usage,summary=summary,limitations=limitations)
coverage=dict(raw_session_count=len(session_meta),raw_function_call_count=len(seen_calls),indexed_function_call_count=len(D),raw_sessions=raw_session_evidence,platform_task_ids=[a['task_id'] for a in A if a['task_id']],ab_cd_wait_counts={w['stage']:len(w['waits']) for w in W},platform_interval_union=[(a.isoformat(),b.isoformat()) for a,b in merged],result_error_evidence=ev('result.json','$.status; $.errors; $.model_call','本次运行结束状态、错误列表与CLI结果'),outer_manifest_conflicts=[])
for p in ROOT.glob('attempts/*/handler/agent.default/artifacts/execution_manifest.json'):
 man=json.loads(p.read_text());node=next(n for n in X['nodes'] if any(a['session_id']==man['session_id'] for a in n['attempts']));attempt=node['attempts'][0]
 if attempt['finished_at']!=man['ended_at']:coverage['outer_manifest_conflicts'].append({'path':str(p.relative_to(R)),'locator':'$.ended_at','attempt_finished_at':attempt['finished_at'],'manifest_ended_at':man['ended_at'],'note':'不用于内部业务阶段的精确起止'})
(V/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')
# Attach original session/manifest coverage without treating derived tool index as run evidence.
delivery['evidence'] += [ev('collection/verification/coverage-audit.json','$.raw_sessions; $.raw_function_call_count; $.platform_task_ids; $.outer_manifest_conflicts','程序核验全部根/子会话工具动作与外部执行全序列；定位回指真实原始会话','collector')]
if coverage['outer_manifest_conflicts']:limitations.append('外部 attempt.finished_at 与 execution_manifest.ended_at 有冲突，逐项保存在 coverage-audit.json；内部阶段采用原始业务工具及平台响应，未盲取更早节点完成时点。')
Path(I['output_file']).write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':I['output_file'],'stage_attempts':len(A),'platform_tasks':len(P),'waits':coverage['ab_cd_wait_counts'],'usage_turns':len(usage),'total_tokens':summary['total_tokens']},ensure_ascii=False))
