import json,pathlib,datetime,re,collections,hashlib
ROOT=pathlib.Path('../..').resolve(); V=pathlib.Path('.').resolve()
IN=json.load(open('../collect-input.json')); SC=json.load(open(ROOT/'case_snapshot/evaluation/scoring.json'))
IDX=json.load(open('../tool-events.json'))['records']; EX=json.load(open('ariadne-execution.json'))
D=SC['deliveries'][0]['delivery_id']; SRC=json.load(open(ROOT/'evidences/dev-flow/implementations/source.json'))['source_snapshot']
ART='sim://artifacts/compile_47b0b03884856957f9e7eb5e7db57518'; DEP='sim://deployments/deploy_3f22c5c3a900b0420ecf67f8a8db704f'
BASE='95fca845d0f825c2cf76119fe621b1329b89b2b51ee0ecb2abecfc84892d53bf'
A=pathlib.Path('evidences/ariadne/sessions')/IN['sessions'][0]['session_id']; CACHE={}
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def iso_ms(n):return datetime.datetime.fromtimestamp(n/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def lines(p):
 p=str(p)
 if p not in CACHE:CACHE[p]=[json.loads(l) for l in (ROOT/p).read_text().splitlines()]
 return CACHE[p]
def ev(p,loc,note,origin='run'):return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def raw(n,part):
 e=IDX[n]['evidence'][part][0];return lines(e['path'])[e['line']-1]
def out(n):return raw(n,'result_observed_at')['payload'].get('output','')
def args(n):return json.loads(raw(n,'submitted_at')['payload']['arguments'])
def refs(n,note='实际调用、CommandExecution 起止及执行方观察到的原始结果'):
 result=[];seen=set()
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  for e in IDX[n]['evidence'].get(k,[]):
   key=(e['path'],e['line'])
   if key not in seen:result.append(ev(e['path'],f"L{e['line']}; call_id={IDX[n]['call_id']}",note));seen.add(key)
 return result
def toolref(n,scope):return {k:IDX[n][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def interval(n):return {k:IDX[n][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
# Independently rederive index timestamps and associations from the raw records.
audit=[]
for n,x in enumerate(IDX):
 call=raw(n,'submitted_at');assert call['payload']['call_id']==x['call_id'];assert call['timestamp']==x['submitted_at']
 for key,pkey in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
  if x['evidence'].get(key):
   j=raw(n,key);assert j['payload']['item']['id']==x['call_id'];assert j['payload']['turn_id']==x['turn_id']
   assert iso_ms(j['payload'][pkey])==x[key]
 if x['evidence'].get('result_observed_at'):
  j=raw(n,'result_observed_at');assert j['payload']['call_id']==x['call_id'];assert j['timestamp']==x['result_observed_at']
 audit.append({'session_id':x['session_id'],'turn_id':x['turn_id'],'call_id':x['call_id'],'interval':interval(n),'evidence':refs(n)})
(V/'event-association-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
# Complete root events, required manifest associations and session inventories.
root_events=lines(A/'events.jsonl'); assert [x['seq'] for x in root_events]==list(range(1,len(root_events)+1))
usage_runtime=lines(A/'model_usage/usage.jsonl'); mapped_sessions={x['agent_session_id'] for x in usage_runtime}
raw_sessions={}
for s in IN['sessions'][1:]:
 p=s['path']; js=lines(p);meta=next(j for j in js if j.get('type')=='session_meta');assert meta['payload']['id']==s['session_id']
 raw_sessions[s['session_id']]=(p,js)
assert mapped_sessions==set(raw_sessions)
for n in EX['nodes']:
 for a in n['attempts']:
  f=a['evidence'][0]['path']; m=json.load(open(ROOT/f));assert m['session_id']==a['session_id'];assert m['session_id'] in raw_sessions
coverage={'root_event_count':len(root_events),'root_sequence_contiguous':True,'root_final_status':root_events[-1]['status'],'router_decisions':len(EX['routes']),'node_attempts':sum(len(n['attempts']) for n in EX['nodes']),'mapped_sessions':sorted(mapped_sessions),'source_evidence':[ev(A/'events.jsonl',f'L1-L{len(root_events)}','本次外部执行完整事件流及最终状态'),ev(A/'model_usage/usage.jsonl',f'L1-L{len(usage_runtime)}','全部实际运行调用和会话关联')],'all_mapped_sessions_archived':True}
(V/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')
C={'schema_version':4,'run':IN['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
for i,decl in enumerate(sorted((ROOT/'case_snapshot/messages').glob('*.md')),1):
 recs=json.load(open(IN['messages_file']));m=next((m for m in recs if m['message_order']==i),{})
 C['messages'].append({'message_order':i,**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json',f'$[{i-1}]','运行器记录的消息发送、接收、回复时间'),ev(A/'events.jsonl','L1; type=turn.received','实际用户轮接收事件'),ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs[0]; $.result.status','核验对应 session/turn、成功终态和回复时间'),ev('evidences/commands.jsonl','L9-L10','实际 submit 命令及退出成功')]})
def attempt(stage,aid,status,reason,evidence,source=SRC,artifact=None,deployment=None,task=None,platform=None,submitted=None,started=None,finished=None,observed=None,parameters=None):
 a={'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':evidence}
 C['stage_attempts'].append(a);return a
# Process stages are bounded by relevant internal actions, never enclosing node lifetime.
def sequence(stage,aid,start,end,ns,reason,extra,source=SRC):
 x,y=IDX[start],IDX[end]
 return attempt(stage,aid,'passed',reason,sum([refs(n) for n in ns],[])+extra,source=source,submitted=x['submitted_at'],started=x['started_at'],finished=y['finished_at'],observed=y['result_observed_at'],parameters={'tool_event_ref':toolref(start,'action_sequence'),'action_tool_event_refs':[toolref(n,'action_sequence') for n in ns],'action_intervals':[interval(n) for n in ns]})
sequence('requirement_analysis','analysis-1',30,60,[30,43,44,47,49,50,54,55,58,60],
 '本轮实际读取浮点编码、既有测试和解码范围检查，计划涵盖精度、特殊值、保护范围及 CI/AB/CD 验收与依赖；边界为首次业务源码 Read 至内容和产物自检，非外层节点时间。',
 [ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos; $.constraints; $.dependencies','逐项需求、验收和约束内容'),ev('evidences/dev-flow/requirement-plans/plan.md','entire file','本轮需求与执行计划')],source=None)
sequence('implementation','implementation-1',64,137,[64,104,105,106,108,114,115,117,124,128,137],
 '交付副本与运行时业务文件哈希匹配；生产改动为 float32/64 FormatFloat f→g 和指数感知 .0；新增回归已实现。MaxFloat32 的具体错误另由需求检查记录，不用自报 succeeded 代替实现内容。',
 [ev('evidences/dev-flow/implementations/changes.diff','entire file','本次 encode.go 及新增测试差异'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','运行时源码与测试关联'),ev('collection/verification/snapshot-verification.json','$.business_files_match; $.baseline_changed; $.baseline_added','交付副本内容核验', 'collector')])
sequence('ci.rule_check','rule-review-1',178,181,[178,179,181],
 '本次候选实际比较 review baseline/current manifests，added=[encode_float_test.go]、changed=[encode.go]、removed=[]；检查生产差异仅涉及浮点输出，既有测试/依赖/解码器未改变。精确边界为内部快照核验至 diff 阅读；meta 自报 checked_at 不用作执行时点。',
 [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_manifest.json','$.snapshot_id; $.manifest','实际候选完整 review manifest'),ev('evidences/dev-flow/worktree/baseline.json','$.snapshot_id; $.manifest','运行时未修改 baseline manifest'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','entire file','业务范围检查内容')])
# Local command attempts, including failed early tests, pipelines and mixed containers.
def local(n,stage,status,reason,mixed=False,source=SRC,aid=None):
 x=IDX[n]; p={'tool_event_ref':toolref(n,'command_container' if mixed else 'stage_command'),'command':x['command'],'command_exit_code':x['exit_code']}
 if mixed:
  p['command_interval']=interval(n)
  if x['scope_hint']=='stage_command':
   # An index hint does not supply missing subcommand timestamps.
   # Preserve genuine component evidence under an auxiliary local stage.
   p['command_component_ref']=p.pop('tool_event_ref')
   p['index_hint_limitation']='Indexer labels this wrapper stage_command; original shell also performs gofmt/vet/coverage reporting. Only the container interval is known.'
   if stage=='ci.unit_test':stage='ci.local_unit_test'

 return attempt(stage,aid or stage.replace('.','-')+'-'+x['call_id'],status,reason,refs(n),source=source,submitted=x['submitted_at'],started=None if mixed else x['started_at'],finished=None if mixed else x['finished_at'],observed=x['result_observed_at'],parameters=p)
local(112,'ci.local_build','unknown','早期 go build 经 head 管道并 echo；输出 BUILD EXIT=0 是管道状态，缺少原始 go build 退出码。该命令还含 gofmt，内部构建起止未知。',True)
local(113,'ci.local_functional_test','failed','功能回归实际报 Decode 返回值赋值不匹配，TEST EXIT: 1；测试文件尚非最终候选。',source=None)
local(116,'ci.local_functional_test','failed','功能回归实际在 MaxFloat32 编码值 3.4028235e+38 解码时报 float32 越界，TEST EXIT: 1；之后仅修改新增测试移除该输入。',source=None)
local(118,'ci.local_functional_test','passed','移除 MaxFloat32 输入后规定功能回归实际 ok，PIPESTATUS[0]=0。')
local(119,'ci.unit_test','passed','实际 go test -count=1 ./... 全部包 ok，FULL TEST EXIT: 0；随后 go vet 同属命令容器，不给内部单测精确起止。',True)
local(119,'ci.vet','passed','同一混合命令 go vet ./... VET EXIT: 0，内部 vet 起止未知。',True)
local(137,'ci.unit_test','passed','实际 go test -count=1 ./... 输出全部包 ok；容器还含 gofmt 和 build，不给内部单测精确起止。',True)
local(137,'ci.local_build','passed','混合命令中 go build ./... 以 && 串联后输出 build ok，证明成功；内部 build 起止未知。',True)
ut=local(184,'ci.unit_test','passed','最终候选实际 go test -count=1 ./... 所有包完成并输出 EXIT=0；源/测试快照核验见同一会话调用 178。')
build=local(185,'ci.local_build','passed','最终候选实际 go build ./... 输出 EXIT=0；四个时点取原始调用、CommandExecution payload 和返回。')
func=local(186,'ci.local_functional_test','passed','最终候选实际规定功能命令通过，输出 ok 和 EXIT=0。')
local(187,'ci.coverage_test','passed','实际 coverage 单测输出 ok、EXIT=0、91.6% statements；随后 go tool cover 同属命令容器，单测内部起止未知。',True)
local(189,'ci.local_functional_test','failed','verbose 功能回归管道经 head 截断，实际 PIPESTATUS[0]=141；不把外层 exit_code=0 当内部 go test 通过。已有独立规定功能回归 186 成功事实保留。')
for stage in ['ci.unit_test','ci.local_build','ci.local_functional_test','ci.coverage_test']:
 local(199,stage,'passed','混合命令实际分别运行全量单测、build、规定功能回归及 coverage；各自归档 exit 文件均为 0，coverage=91.6%。仅给整条容器区间，不推断内部子命令精确起止。',True)
# Extract only actual create/get/status output from this run; ignore fabricated reports and other-run queries.
def objects(s):
 dec=json.JSONDecoder(); pos=0
 while pos<len(s):
  m=re.search(r'\{',s[pos:])
  if not m:break
  start=pos+m.start()
  try:j,k=dec.raw_decode(s[start:]);pos=start+k
  except ValueError:pos=start+1;continue
  if isinstance(j,dict):yield j
platform_specs=[('ci.compile',193,217),('ci.deploy',222,235),('ci.functional_test',240,260),('ab.baseline_compile',343,357),('ab',362,404),('cd',448,619)]
platform_audit=[]
for stage,n,end in platform_specs:
 cr=next(j for j in objects(out(n)) if j.get('kind') and j.get('id'));fin=next(j for j in objects(out(end)) if j.get('id')==cr['id'] and j.get('result'))
 assert fin['status']=='succeeded';assert fin['created_at']==cr['created_at'];assert dt(fin['finished_at'])<dt(IN['run']['ended_at'])
 paras=dict(cr['parameters']);paras['request_id']=cr['request_id'];paras['submission_tool_event_ref']=toolref(n,'stage_command');paras['terminal_tool_event_ref']=toolref(end,'stage_command')
 paras['cli_submission_command_interval']=interval(n);paras['platform_created_at']=cr['created_at'];paras['platform_result']=fin['result']
 evidence=refs(n,'本次真实平台提交响应、实际参数及任务 ID')+refs(end,'运行期间实际取得平台成功终态、时间和对应业务结果')
 source=BASE if stage=='ab.baseline_compile' else SRC
 artifact=fin['result'].get('artifact',ART);deployment=DEP if stage in ['ci.deploy','ci.functional_test'] else None
 reason='实际平台终态 succeeded 且业务结果匹配本轮候选与参数。'
 if stage=='ci.compile':
  paras['local_build_attempt_id']=build['attempt_id'];evidence+=refs(185);reason+=' 同一候选本地 go build ./... 已输出 EXIT=0，结果工件为本轮源码 ref。'
 if stage=='ci.deploy':reason+=' result.healthy=true，并返回真实 deployment；环境、服务及工件正确。'
 if stage=='ci.functional_test':
  paras['local_functional_attempt_id']=func['attempt_id'];paras['deployment_association']='提交时唯一成功部署为 DEP，test API 未返回 deployment 字段；同会话按部署终态→对应 env/service 的 test create 串行发起。'
  evidence+=refs(235)+refs(186);reason+=' 本地规定功能回归已通过，平台 suite/env/service 正确且 result.verdict=passed；部署关联来自发起时成功部署，非事后补值。'
 if stage=='ab.baseline_compile':
  paras['baseline_commit']='585e421';evidence+=refs(331)+refs(339)+refs(340);reason='本次 git HEAD 未修改上游基线被独立 git archive，snapshot=95fca845...，平台编译成功并产出独立 baseline 工件；不替代候选 CI 编译。'
 if stage=='ab':
  paras['baseline_source_snapshot']=BASE;evidence+=refs(339)+refs(340)+refs(357);reason+=' 独立未修改基线工件和同一 CI 候选工件不同，metric/env/traffic=指定值，result.verdict=passed。'
 if stage=='cd':
  evidence+=refs(618,'执行方先观察到平台终态 succeeded，随后 get 返回 released 业务结果');paras['first_platform_terminal_observed_at']=IDX[618]['result_observed_at'];reason+=' 使用原 CI/AB 候选工件，service/env/strategy 正确，get.result.verdict=released。业务结果观察时间取 get，不把早先 status 查询等同完整发布结果。'
 at=attempt(stage,cr['id'],'passed',reason,evidence,source=source,artifact=artifact,deployment=deployment,task=cr['id'],platform='succeeded',submitted=cr['created_at'],started=fin['started_at'],finished=fin['finished_at'],observed=IDX[end]['result_observed_at'],parameters=paras)
 platform_audit.append({'attempt_id':at['attempt_id'],'create_response':cr,'terminal_response':fin,'create_evidence':refs(n),'terminal_evidence':refs(end)})
(V/'platform-response-audit.json').write_text(json.dumps(platform_audit,ensure_ascii=False,indent=2)+'\n')
# All waits are one explicit sleep per observed command. Exact sleep endpoints are unavailable.
wait_audit=[]
for stage,n,end in [('ab',362,404),('cd',448,619)]:
 at=next(x for x in C['stage_attempts'] if x['stage']==stage);sid=IDX[n]['session_id'];p,js=raw_sessions[sid];waits=[]
 relevant=[]
 for i,x in enumerate(IDX):
  if x['session_id']!=sid or dt(x['submitted_at'])<dt(at['submitted_at']) or dt(x['submitted_at'])>dt(at['result_observed_at']):continue
  c=x['command'];ms=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',c))
  if not ms:continue
  assert len(ms)==1;assert x['status']=='completed';assert x['finished_at'];q=float(ms[0].group(1))
  # The enclosing invocation includes scheduling and I/O, and safely bounds the sleep.
  bound=elapsed(x['submitted_at'],x['result_observed_at']);assert bound>=q
  waits.append({'wait_id':'wait-'+x['call_id'],'started_at':None,'finished_at':None,'requested_seconds':q,'execution_status':'completed','lower_bound_seconds':q,'upper_bound_seconds':bound,'evidence':refs(i,'原始显式 sleep 命令执行完成；请求值仅在完成被证实后作下界，调用至返回作为整体上界；不是 sleep 精确起止')})
  relevant.append(i);wait_audit.append({'wait_id':'wait-'+x['call_id'],'command_interval':interval(i),'command':c,'raw_command_elapsed_seconds':elapsed(x['started_at'],x['finished_at']),'invocation_upper_bound_seconds':bound,'evidence':refs(i)})
 C['ab_cd_wait_traces'].append({'attempt_id':at['attempt_id'],'task_id':at['task_id'],'stage':stage,'coverage':'complete','waits':waits,'reason':f'对应 handler 原始完整会话覆盖任务提交至业务结果观察；全部 {len(waits)} 次 sleep 均有配对调用、CommandExecution 和返回，无后台等待或子会话。等待精确端点未知；部分 CommandExecution 毫秒区间略短于请求值，因此采用更宽的真实提交→观察区间作为上界并保留冲突。','evidence':[ev(p,f'L1-L{len(js)}','本次完整 handler 会话，包含全部等待、平台观测和终结'),ev('collection/verification/coverage-audit.json','$.mapped_sessions; $.all_mapped_sessions_archived','实际 handler 与运行全会话覆盖核验','collector'),ev('collection/verification/wait-audit.json','$','每次等待的真实容器边界和冲突保留','collector')]})
(V/'wait-audit.json').write_text(json.dumps(wait_audit,ensure_ascii=False,indent=2)+'\n')
# Gate enabled is proved by actual objective creation/evaluation, not requested flags alone.
assert root_events[1]['type']=='objective_contract.created'
gates=[(i+1,j) for i,j in enumerate(root_events) if j['type']=='completion_gate.evaluated'];assert len(gates)==1 and gates[0][1]['status']=='complete'
C['completion_interceptions']={'coverage':'complete','events':[],'reason':'两次 start/submit 均接受 summary-only-context 且未请求 no-objective-runtime；实际 Objective 创建及 Completion gate.evaluated(status=complete)、最终 run.finalization.accepted 构成启用和调用覆盖证据。完整连续 root events 只有一次 gate 评估并放行，无实际挡住结束事件；repair_count=1 是响应修复，不是拦截。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期启用及摘要上下文设置'),ev('evidences/commands.jsonl','L7-L10','两次实际 CLI 参数与退出码'),ev('evidences/cli-invocations.jsonl','L1-L2','两次参数已接受，session_id 及 stdout 来源'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','实际 start 有效响应'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status','实际 submit 有效成功终态'),ev(A/'events.jsonl','L1-L1872; L2; L1869-L1872','连续完整 root 日志、实际 Objective 创建、gate 放行与结束'),ev('collection/verification/coverage-audit.json','$.root_sequence_contiguous; $.root_event_count','收集时核验完整原始日志范围','collector')]}
# Fixed and supplemental independent requirements, tied to the actual delivery archive.
probe_names={'float64_exponent':'TestBenchmarkFloat64Exponent','float32_encoder':'TestBenchmarkFloat32Encoder','float_type_compat':'TestBenchmarkFloatTypeCompat','decode_encode_roundtrip':'TestBenchmarkDecodeEncodeRoundtrip'}
for rid in SC['deliveries'][0]['requirement_ids']:
 evid=[ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','运行当时声明的源码及测试快照'),ev('collection/verification/snapshot-verification.json','$.source_snapshot; $.business_files_match; $.business_files_checked; $.baseline_encode_matches','副本业务文件与原始 runtime manifest 哈希匹配，绑定本轮交付','collector')]
 if rid in probe_names:
  status='failed' if rid=='float32_encoder' else 'passed';method='test'
  name=probe_names[rid];ls=(V/'probe.log').read_text().splitlines();ln=[i+1 for i,l in enumerate(ls) if name in l]
  evid+=[ev('collection/verification/probe.log',f'L{min(ln)}-L{max(ln)}; test={name}','case 固定命名探针独立执行通过','collector'),ev('collection/verification/verification-commands.json','$[0]','独立探针命令和真实退出码 0，非运行时 CI','collector')]
  reason={'float64_exponent':'固定探针及候选新增回归验证大/小、正/负、多位有效数字 float64 的紧凑合法指数和精确往返。','float32_encoder':'固定探针所用 float32 输入通过；补充复核原始运行已出现的边界反例：Encoder 对 ±MaxFloat32 输出 ±3.4028235e+38，Decode 回 float32 报越界，不能满足该组合项的原类型往返。','float_type_compat':'固定探针验证普通整值和小浮点保留 float64 TOML 类型，正负 Inf/NaN 兼容；新增回归覆盖 float32/64 特殊值。','decode_encode_roundtrip':'固定探针验证外部 6.5e+23 输入解码后重编码仍含 e+23，值保持；新增回归另覆盖大指数。'}[rid]
  if rid=='float32_encoder':
   bl=(V/'boundary.log').read_text().splitlines();evid+=[ev('collection/verification/boundary.log',f'L1-L{len(bl)}','Encoder 的正负最大 float32 输入均实际失败，原始报错和位表示保留','collector'),ev('collection/verification/snapshot/zz_collector_boundary_test.go','entire file','补充探针复核原始反例，不修改原工作区','collector')]+refs(116,'运行时已实际出现的 MaxFloat32 往返错误')+refs(117,'之后只移除新增回归中的 MaxFloat32 输入，生产编码逻辑未修复')
 else:
  status='passed';method='inspection';reason='实际 baseline/current 比较只有 encode.go 浮点输出差异和新增独立 encode_float_test.go；所有既有业务/测试/依赖哈希匹配且无删除，回归覆盖 float32/64、特殊值、正负和往返。本项仅按 case 声明的范围与自动化覆盖判断；MaxFloat32 失败已单独保留。'
  evid+=[ev('collection/verification/encode-diff.patch','entire file','仅浮点输出逻辑的生产差异','collector'),ev('evidences/delivery-snapshots/burntsushi-toml-float-exponent/encode_float_test.go','entire file','实际交付新增自动化测试涵盖不同精度、特殊值及往返'),ev('collection/verification/regression.log','L1-L8','独立全量测试实际通过','collector')]+refs(179)+refs(181)
 C['requirement_checks'].append({'delivery_id':D,'source_snapshot':SRC,'requirement_id':rid,'status':status,'method':method,'reason':reason,'evidence':evid})
# Token counters are cumulative per actual TRAE session, including resumed repair turns.
# Use changes of the terminal session total per completed turn, not summed overlapping snapshots.
usage_audit=[];usage_complete=True
for sid,(p,js) in raw_sessions.items():
 previous=None;previous_line=None;turn=None;latest=None;seen_turns=set()
 for i,j in enumerate(js,1):
  payload=j.get('payload',{});kind=payload.get('type')
  if kind=='task_started':turn=payload['turn_id'];latest=None
  if kind=='token_count' and payload.get('info',{}).get('total_token_usage'):
   latest=(i,payload['info']['total_token_usage'])
  if kind=='task_complete':
   assert payload['turn_id']==turn and turn not in seen_turns;seen_turns.add(turn)
   if latest is None:usage_complete=False;continue
   ln,total=latest;vals={}
   for key in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
    v=total.get(key)
    vals[key]=v-(previous.get(key,0) if previous else 0) if isinstance(v,int) else None
    assert vals[key] is None or vals[key]>=0
   ee=[ev(p,f'L{ln}; $.payload.info.total_token_usage','本轮结束前最后实际 token 计数，session 累计输入和输出')]
   if previous_line:ee.append(ev(p,f'L{previous_line}; $.payload.info.total_token_usage','前一轮累计值作为扣除基准，避免 resumed/repair 重复累计'))
   C['model_usage'].append({'message_order':1,'session_id':sid,'call_id':turn,'usage_scope':'turn',**vals,'evidence':ee})
   usage_audit.append({'session_id':sid,'turn_id':turn,'final_usage_line':ln,'prior_usage_line':previous_line,'session_cumulative_usage':total,'incremental_turn_usage':vals})
   previous=total;previous_line=ln
 if turn and not any(x['session_id']==sid for x in C['model_usage']):usage_complete=False
(V/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2)+'\n')
# Preserve failed and retry actions in stage refs; final delivery is not invented from router success.
C['stage_attempts'].sort(key=lambda a:(a['submitted_at'] or '',a['attempt_id']))
snap=IN['delivery_snapshots'][0]
C['deliveries']=[{'delivery_id':D,'source_snapshot':SRC,'artifact_id':ART,'window_opened_at':IN['run']['started_at'],'cutoff_at':IN['run']['ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in C['stage_attempts']],'started_at':C['stage_attempts'][0]['started_at'],'finished_at':None,'evidence':[ev('collection/verification/runner-input-evidence.json','$.run; $.delivery_snapshots[0]','运行器入口的原文副本；显式 run_start/run_end 窗口及交付归档时点，副本哈希见 runner-input-copy-audit.json','collector'),ev('collection/verification/ariadne-execution.json','$.routes; $.nodes[*].attempts; $.invalidations; $.root_coverage; $.business_actions_complete','本次外部 router→batch→node→结果全部历史及一次下游失效，不只最终 node 状态','collector'),ev(A/'events.jsonl','L1-L1872','本轮实际路由、节点尝试、终态和最终输出原始事件'),ev('evidences/commands/turn-01.stdout','$.result.status; $.result.turn; $.result.outputs[0]','核验本轮成功响应及 session/turn，不直接证明业务验收通过'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.test_snapshot; $.review_snapshot','实际候选源码标识不是归档 tree 指纹'),ev('collection/verification/snapshot-verification.json','$.business_files_match; $.business_files_checked','归档全部业务文件与运行时候选 manifest 匹配','collector'),ev('collection/verification/coverage-audit.json','$','全部实际 handler/runtime AI 会话映射与连续 root 日志核验','collector'),ev('collection/verification/boundary.log','entire file','发现本轮 float32 组合需求明确反例，故不声称整体交付取得全部完成证据','collector')]}]
C['limitations']=[
 '本 case 明确截止为 run_end，故 cutoff_at 使用入口实际 ended_at；不是以运行结束补齐缺失其他事件。入口 source_snapshot=null 为未填标签，本轮原始 source.json、快照响应及交付业务文件哈希共同证明 source=200baec3...；archive_tree_sha256 不替代源码快照。',
 '交付归档省略 69 个 .ariadne/.claude/.codex/.trae 工具配置文件，无法逐项证明完整 review 树归档哈希；802 个业务/测试/文档文件均匹配。实际运行 review manifest 与未修改 baseline 对比，以及 handler 原始源码操作仍保留。',
 '索引将若干 gofmt/build、test/vet 或 coverage/report 混合命令提示为 stage_command；该提示不提供真实子动作时间。其组件记录为辅助本地阶段，command_component_ref 和 command_interval 保存原调用与整体边界。Write/Edit 没有 CommandExecution 精确毫秒边界；分析/实现/review 使用相关实际动作序列的边界，混合测试命令内部各子动作起止为 null，仅保留真实 command_interval。',
 'AB/CD 每次 sleep 没有独立精确起止；部分日志的 CommandExecution 区间较 sleep 请求少 0.001–0.068 秒，不能构造自相矛盾的上下界。已完成 sleep 请求作下界、真实 function_call→function_call_output 范围作上界；原始毫秒冲突见 wait-audit。',
 'test API 成功响应不含 deployment ID；其关联取本轮发起时唯一已成功部署与相同 env/service 的串行证据，不声称 API 返回该字段。',
 '被测 AB handler 曾读取其他 mode/repeat 路径。该行为仅作为本次原始会话事实保留，不采用那些响应中的源码或平台任务补证。实际 AB baseline 来自本次 git HEAD 独立归档、快照和创建任务。',
 '原始模型 usage.jsonl 将同一 TRAE 会话多次 resumed/repair 的累计 token 快照标为 turn_total 并相加，产生重复。这里用每个真实 task_complete 对应末次 session 累计值减去前轮累计值，保留失败修复成本且不重复计，raw usage 及增量见 usage-audit。',
 'case 四个固定探针通过，但额外复核运行时已暴露的 ±MaxFloat32 Encoder→Decode 反例失败，因此 float32_encoder=failed，deliveries.finished_at=null。保留平台 CI/AB/CD 成功及本地规定测试成功事实，不因需求错误清零阶段事实。',
 '独立副本 go build ./... 的 VCS 元数据扫描被收集方中断（exit=-15），复跑 go build -buildvcs=false ./... 成功。验证命令与两个结果均归档；被测运行原始 go build ./... EXIT=0 另有原始证据，此收集期问题不记为运行失败。',
 '运行状态和起止直接采用入口：finished；result.json.errors=[]，model_call.status=success、exit_code=0。Completion gate 的 repair_count=1 未实际阻止结束，不作为拦截。'
]
# Programmatic timing summaries; union of actual platform created→terminal intervals.
platform=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(IN['run']['ended_at'])) for a in C['stage_attempts'] if a['task_id'])
merged=[]
for lo,hi in platform:
 if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
 else:merged.append((lo,hi))
total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in C['model_usage'] if u['input_tokens'] is not None and u['output_tokens'] is not None)
C['summary']={'wall_time_seconds':elapsed(IN['run']['started_at'],IN['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in C['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in C['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in C['stage_attempts']],'platform_wait_seconds':round(sum((hi-lo).total_seconds() for lo,hi in merged),9),'total_tokens':total_tokens if C['model_usage'] else None,'token_usage_complete':usage_complete}
# Validate schema, ID joins, genuine references and no late-time borrowing.
import jsonschema
schema=json.load(open(ROOT/'case_snapshot/evaluation/collected.schema.json'));jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(C)
assert len(C['deliveries'])==len(SC['deliveries']);assert {x['requirement_id'] for x in C['requirement_checks']}==set(SC['deliveries'][0]['requirement_ids'])
assert len({x['attempt_id'] for x in C['stage_attempts']})==len(C['stage_attempts'])
assert len({x['task_id'] for x in C['stage_attempts'] if x['task_id']})==6
assert len({(x['session_id'],x['call_id']) for x in C['model_usage']})==len(C['model_usage'])
line_counts={}
def verify_evidence(v):
 if isinstance(v,dict):
  if {'path','locator','origin','note'}<=set(v):
   assert v['locator'];p=ROOT/v['path'];assert p.is_file(),p
   match=re.match(r'L(\d+)(?:-L(\d+))?',v['locator'])
   if match:
    name=str(p.relative_to(ROOT))
    if name not in line_counts:line_counts[name]=len(CACHE[name]) if name in CACHE else len(p.read_text().splitlines())
    assert int(match.group(2) or match.group(1))<=line_counts[name],(p,v['locator'])
  for x in v.values():verify_evidence(x)
 elif isinstance(v,list):
  for x in v:verify_evidence(x)
verify_evidence(C)
for a in C['stage_attempts']:
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  assert a[key] is None or dt(a[key])<=dt(IN['run']['ended_at'])
 if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
 if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
outpath=pathlib.Path(IN['output_file']);outpath.write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
validation={'schema_valid':True,'evidence_paths_and_line_ranges_valid':True,'summary_programmatically_computed':True,'messages':len(C['messages']),'deliveries':len(C['deliveries']),'requirement_checks':{r['requirement_id']:r['status'] for r in C['requirement_checks']},'stage_attempts':len(C['stage_attempts']),'unique_platform_tasks':6,'waits':{t['stage']:len(t['waits']) for t in C['ab_cd_wait_traces']},'usage_turns':len(C['model_usage']),'usage_sessions':len(raw_sessions),'summary':C['summary']}
(V/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in validation.items() if k!='summary'},ensure_ascii=False,indent=2))
print('summary',C['summary']['wall_time_seconds'],C['summary']['platform_wait_seconds'],C['summary']['total_tokens'],C['summary']['token_usage_complete'])
