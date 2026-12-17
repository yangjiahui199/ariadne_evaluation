from pathlib import Path
import json,datetime,re,collections,hashlib
V=Path.cwd();R=V.parent.parent;inp=json.loads((R/'collection/collect-input.json').read_text());E=R/'evidences';AR=next((E/'ariadne/sessions').iterdir());ap=str(AR.relative_to(R));did=inp['run']['case_id'];pairs=json.loads((V/'tool-pairs.json').read_text());records=json.loads((V/'usage-records.json').read_text());events=[json.loads(l) for l in (AR/'events.jsonl').read_text().splitlines()]
S='a7ec17abfa5eb591c4ee5914425e64267579d59f4fba64481761a3843af0d42c';B='95fca845d0f825c2cf76119fe621b1329b89b2b51ee0ecb2abecfc84892d53bf';T='8a190b2a56791c4639a02b94a13cda12e9ae6c5468b1991947d0e562c924b0eb';snapshot=E/'delivery-snapshots'/did

def read(p):return json.loads((R/p).read_text())
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def seconds(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def ev(p,loc,note,origin='run'):return {'path':p,'locator':loc,'origin':origin,'note':note}
def cev(p,loc,note):return ev('collection/verification/'+p,loc,note,'collector')
def pe(i,note,which='result'):
 q=pairs[i][which];return ev(q['path'],'line '+str(q['line'])+'; ordinal '+str(q['ordinal'])+'; call_id '+pairs[i]['call_id'],note)
def pr(i,note):return [pe(i,note,'call'),pe(i,note)]
def artifact(task):return 'sim://artifacts/'+task
def attempt(stage,aid,status,reason,evidence,source=S,artifact_id=None,deployment=None,task=None,platform=None,submitted=None,started=None,finished=None,observed=None,params=None):
 return {'delivery_id':did,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact_id,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':params or {},'reason':reason,'evidence':evidence}

# Pair actual creates/gets. Never derive completion from simulation plans.
platform=[];terminal_info={};create_info={}
for p in sorted((E/'dev-sim-data/tasks').glob('*/*/task.json')):
 task=read(str(p.relative_to(R)));tid=task['id'];creates=[];observations=[]
 for i,q in enumerate(pairs):
  if q['name']!='Bash':continue
  cmd=json.loads(q['arguments']).get('command','');out=q.get('output') or ''
  if '<<' in cmd or not any(x in cmd for x in ['dev_sim '+task['kind']+' create','dev_sim '+task['kind']+' get','dev_sim '+task['kind']+' status','dev_sim '+task['kind']+' metrics']):continue
  for line in out.splitlines():
   try:d=json.loads(line)
   except (ValueError,TypeError):continue
   if not isinstance(d,dict) or d.get('id')!=tid:continue
   if ' create ' in cmd and '--help' not in cmd:creates.append((i,d))
   if tid in cmd and any(x in cmd for x in [' get ',' status ',' metrics ']):observations.append((i,d))
 assert creates and observations,tid
 creates.sort(key=lambda x:dt(pairs[x[0]]['result']['timestamp']));observations.sort(key=lambda x:dt(pairs[x[0]]['result']['timestamp']))
 create_i,created=creates[0];successful=[(i,d) for i,d in observations if d.get('status')=='succeeded' and d.get('finished_at') and d.get('result')]
 assert successful,tid
 first_i,done=successful[0];latest_i,latest=observations[-1];create_info[tid]=(create_i,created);terminal_info[tid]=(first_i,done)
 stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[task['kind']]
 if task['kind']=='compile' and created['parameters']['ref']==B:stage='ab.baseline_compile'
 aid='platform-'+tid;art=created['parameters'].get('artifact');dep=None;source=S;params=dict(created['parameters']);params['request_id']=created.get('request_id')
 if task['kind']=='compile':art=done['result']['artifact'];source=created['parameters']['ref']
 if task['kind']=='deploy':dep=done['result']['deployment']
 if task['kind']=='test':art=artifact('compile_f484e03575da7c2cce5699bad08b36d3');dep='sim://deployments/deploy_440e0105aeeb9b93b68091288045ac7d';params['deployment_association']='发起时单一测试环境的就绪部署；平台 test 参数未提供 deployment ID。'
 if task['kind']=='ab':art=created['parameters']['candidate'];params['baseline_source_snapshot']=B
 proof=pr(create_i,'实际 dev_sim 创建命令及响应；重复 request_id 获取不新建尝试。')+pr(first_i,'运行截止前首次读取含真实开始、终态与结果的成功响应。')
 paths={'ci.compile':'evidences/dev-flow/ci-tests/compile/attempts/0001','ci.deploy':'evidences/dev-flow/ci-tests/deploy/attempts/0001','ci.functional_test':'evidences/dev-flow/ci-tests/functional-test/attempts/0001','ab.baseline_compile':'evidences/dev-flow/experiments/attempts/0001/baseline-compile','ab':'evidences/dev-flow/experiments/attempts/0001/ab','cd':'evidences/dev-flow/releases/attempts/0001'}
 proof+=[ev(paths[stage]+'/get.json','$.id, $.started_at, $.finished_at, $.result','原运行保存的终态响应，与带时间会话事件相互核对。')]
 reason='已在运行内观察平台业务成功终态；参数、候选工件及关联符合本 case。'
 if stage=='ci.compile':
  proof+=pr(250,'同一命令先运行 go build ./... 并记录 build_exit=0，再提交此候选编译。');params['local_build_command']='go build ./...';params['local_build_exit_code']=0
 if stage=='ci.functional_test':
  proof+=pr(283,'提交模拟测试前本地功能回归退出 0；其发起晚于同环境部署 healthy=true 结果被观察到。')+[ev(paths[stage]+'/meta.json','$.depends_on_deployment, $.deployment_ref, $.artifact_ref','运行内记录测试对应的已就绪部署；平台 test 响应本身不返回 deployment ID。')];params['local_command']="go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .";params['local_exit_code']=0
 if stage=='ab':proof+=pr(351,'从本次 git HEAD 的未修改源码独立计算基线源码快照，与本地基线和编译 ref 相同。')
 if stage=='ab.baseline_compile':reason='辅助阶段：以未修改源码标识独立编译 AB 基线；不替代候选 CI 编译。'
 if stage=='cd':reason+=' 原框架 cd_release 节点曾在 queued 时结束并报告 failed，随后恢复轮询同一 task_id；业务尝试仅保留这一条。'
 platform.append(attempt(stage,aid,'passed',reason,proof,source,art,dep,tid,latest['status'],created['created_at'],done['started_at'],done['finished_at'],pairs[first_i]['result']['timestamp'],params))
platform.sort(key=lambda a:dt(a['submitted_at']))

# Documentation writes and actual implementation edits, using tool events rather than self-authored times.
anal=attempt('requirement_analysis','attempt_mwywpxne_f92d127861f34ffa98bf74b81834d28b','passed','运行内写入需求、约束、验收项和依赖计划；时间界限取实际文档写入事件，非外层节点或文档自填日期。',pr(81,'实际写入 plan.json，包含需求与验收映射。')+pr(87,'实际写入分析，涵盖范围、兼容性和验收。')+[ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements, $.acceptance, $.todos','可查阅需求计划正文。')],source=None,submitted=pairs[81]['call']['timestamp'],started=pairs[81]['call']['timestamp'],finished=pairs[87]['result']['timestamp'],observed=pairs[87]['result']['timestamp'])
impl=attempt('implementation','attempt_mwywzr7q_89ffba049dad465d924dca9b82fad07b','passed','候选实现已落盘：float32/64 用 g 格式，指数不追加 .0，普通整值浮点保留浮点类型，并新增回归；具体正确性另由需求项判定。实现开始取首个代码编辑，结束精确时点未归档；保留首次最终源码/测试快照观测时间。',pr(141,'实际 float32 编码分支编辑。')+pr(142,'实际 float64 编码分支编辑。')+pr(143,'实际指数后缀规则编辑。')+pr(155,'回归测试改为 float64 解码后转换以绕过 MaxFloat32 直接解码越界。')+pr(161,'首次观察最终源码和测试快照标识。')+[ev('evidences/delivery-snapshots/'+did+'/encode.go','lines 285-339','最终交付实现。')],submitted=pairs[141]['call']['timestamp'],started=pairs[141]['call']['timestamp'],finished=None,observed=pairs[161]['result']['timestamp'],params={'test_snapshot':T})
# Real local actions; auxiliary names prevent local-only build/functional checks masquerading as full platform CI.
local=[]
for idx,stage,command,status,source,detail in [
 (138,'local.baseline_unit_test','go test -count=1 ./...','passed',B,'未修改基线上的单测，输出包通过；管道整体退出不能单独证明 go test 退出码，包结果提供通过证据。'),
 (147,'local.build','go build ./...','unknown',S,'早期本地构建输出无错误，但使用 head 管道且 build exit 捕获管道末端，未保存 go build 的实际退出码。'),
 (151,'ci.unit_test','go test -count=1 ./...','failed',S,'早期测试直接将 MaxFloat32 解回 float32 越界，FAIL 且 PIPESTATUS[0]=1；早期测试快照未归档。'),
 (152,'local.functional_test',"go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .",'failed',S,'同一早期 float32 回归失败，退出码 1；仅本地功能检查，无平台测试。'),
 (156,'ci.unit_test','go test -count=1 ./...','passed',S,'改写新增回归后完整单测退出 0。'),
 (157,'local.build','go build ./...','passed',S,'记录 build exit=0；与功能回归处于同一工具调用，精确子命令边界未知。'),
 (157,'local.functional_test',"go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .",'passed',S,'记录 regression exit=0；仅本地功能检查，精确子命令边界未知。'),
 (158,'local.regression_test',"go test -count=1 -run 'TestEncodeFloat' -v .",'passed',S,'新增浮点回归命名测试通过；单独的开发回归动作。'),
 (179,'ci.unit_test','go test -count=1 ./...','passed',S,'最终复核调用中完整单测 exit=0，精确子命令边界未知。'),
 (179,'local.build','go build ./...','passed',S,'最终复核调用中本地构建 exit=0，精确子命令边界未知。'),
 (179,'local.functional_test',"go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .",'passed',S,'最终复核调用中本地功能回归 exit=0，精确子命令边界未知。'),
 (241,'ci.unit_test','go test -count=1 -coverprofile=/tmp/coverage.out -covermode=set ./...','passed',S,'CI 候选实际完整单测退出 0；追加覆盖率参数不跳过测试。主包语句 91.6%，包括辅助包整体 69.5%；不使用 meta.json 自填的 12:04:20/21 时间。'),
 (250,'local.build','go build ./...','passed',S,'候选本地构建 build_exit=0 后创建平台编译；精确子命令边界未知。'),
 (283,'local.functional_test',"go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .",'passed',S,'候选本地回归 func_exit=0 后创建平台测试；精确子命令边界未知。')]:
 multi=idx in [157,179,250,283];params={'command':command,'tool_call_id':pairs[idx]['call_id'],'test_snapshot':None if idx in [138,147,151,152] else T}
 if status in ['passed','failed'] and idx!=138 and idx!=158:params['exit_code']=0 if status=='passed' else 1
 if multi:params['tool_call_bounds']={'started_at':pairs[idx]['call']['timestamp'],'finished_at':pairs[idx]['result']['timestamp']}
 proof=pr(idx,'实际本地命令与结果；'+detail)
 if idx==241:
  params['statement_coverage_percent']=91.6;params['statement_coverage_scope']='主业务包 github.com/BurntSushi/toml';params['overall_statement_coverage_percent']=69.5;proof+=pr(242,'运行内 go tool cover 汇总整体语句覆盖率 69.5%。')
 local.append(attempt(stage,'local-'+str(idx)+'-'+stage.replace('.','-'),status,detail,proof,source=source,submitted=pairs[idx]['call']['timestamp'],started=None if multi else pairs[idx]['call']['timestamp'],finished=None if multi else pairs[idx]['result']['timestamp'],observed=pairs[idx]['result']['timestamp'],params=params))
# Scope checks performed in the implementation and CI windows.
rule=[]
for idx,aid in [(162,'local-rule-inspection-162'),(229,'ci-rule-check-0001'),(179,'local-rule-inspection-179'),(1410,'local-rule-inspection-1410')]:
 evidence=pr(idx,'实际检查候选与基线差异或最终 git status；没有受保护源码变化。')
 if idx==229:evidence+=[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','lines 1-45','规则报告与实际 manifest 差异命令互相印证。')]
 rule.append(attempt('ci.rule_check',aid,'passed','已实际检查变更范围；仅 encode.go 浮点相关变更和新增独立 float_encode_test.go，未修改既有测试、依赖或保护文件。',evidence,submitted=pairs[idx]['call']['timestamp'],started=pairs[idx]['call']['timestamp'] if idx!=179 else None,finished=pairs[idx]['result']['timestamp'] if idx!=179 else None,observed=pairs[idx]['result']['timestamp'],params={'test_snapshot':T}))
# Preparation is an executed, unrequired auxiliary stage, separate from scoring stages.
prep_events=[d for d in events if d['type']=='step.completed' and d.get('node_ref')=='dev_flow/prepare']
prep=attempt('environment.prepare','attempt_mwywkypn_a3619bd4915d462bace839a8ba838408','passed','原运行完成 dev_sim CLI/skill 环境准备；辅助阶段，业务起止精确时间未归档，不使用框架节点边界代替。',[ev('evidences/dev-flow/prepare/installation.json','$.cli, $.skills','CLI 0.2.9 与三处 skill 安装结果。'),ev(ap+'/events.jsonl','seq '+str(prep_events[0]['seq']),'框架记录准备结果被观察；仅用于观察时间。')],source=None,observed=prep_events[0]['created_at'],params={'dev_sim_version':'0.2.9'})
attempts=[prep,anal,impl]+local+rule+platform
attempts.sort(key=lambda a:dt(a['submitted_at'] or a['result_observed_at']) or dt(inp['run']['started_at']))

# Link archived candidate bytes to the explicit run source identifier, not the archive fingerprint.
scope=read('collection/verification/scope-inspection.json');base=read('evidences/dev-flow/worktree/baseline.json');mismatch=[]
for m in base['manifest']:
 if m['path']=='encode.go':continue
 p=snapshot/m['path']
 if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=m['sha256']:mismatch.append(m['path'])
assert not mismatch,mismatch
association={'source_snapshot':S,'test_snapshot':T,'archive_tree_sha256':inp['delivery_snapshots'][0]['archive_tree_sha256'],'runtime_source_evidence':pairs[161]['result'],'runtime_final_source_evidence':pairs[1413]['result'],'unchanged_baseline_manifest_entries_verified':len(base['manifest'])-1,'mismatched_baseline_entries':mismatch,'added':scope['added'],'changed':scope['changed'],'removed':scope['removed'],'note':'输入 source_snapshot 为 null；此标识来自运行显式 dev_sim 源码快照，借助实际编辑/最终 diff 与基线文件逐一校验关联交付归档。归档指纹仅作为归档身份。'}
(V/'snapshot-association.json').write_text(json.dumps(association,ensure_ascii=False,indent=2)+'\n')

# Audit all root events, child sessions, paired tools, and per-turn usage for coverage.
ari=[json.loads(l) for l in (AR/'model_usage/usage.jsonl').read_text().splitlines()];session_inv=json.loads((V/'session-inventory.json').read_text());listed={q['session_id'] for q in inp['sessions'] if q['path'].endswith('.jsonl')};actual={q['session_id'] for q in session_inv};assert listed==actual
assert [q['seq'] for q in events]==list(range(1,len(events)+1));assert read(ap+'/trace_events.meta.json')['indexed_event_seq']==len(events);assert all('result' in q for q in pairs)
groups=collections.defaultdict(list)
for u in records:groups[(u['session_id'],u['record']['payload']['turn_id'])].append(u)
usage=[];keys=set();usage_conflicts=[]
for u in records:
 q=u['record']['payload'];cid=q['turn_id']+'/'+q['response_id'];key=(u['session_id'],cid)
 if key in keys:continue
 keys.add(key);d=q['usage'];loc=u['location']
 usage.append({'message_order':1,'session_id':u['session_id'],'call_id':cid,'usage_scope':'call',**{k:d.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(loc['path'],'line '+str(loc['line'])+'; $.payload.usage; response_id '+q['response_id'],'逐调用 usage；响应 ID 在恢复轮会重新编号，因此用 turn_id/response_id 作为唯一 call_id。输入含缓存、输出含推理，不重复相加。')]})
for key,us in groups.items():
 last=us[-1]['record']['payload']['turn_token_usage']
 for k in ['input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens']:
  if sum(x['record']['payload']['usage'].get(k,0) for x in us)!=last[k]:usage_conflicts.append({'session_turn':key,'field':k})
assert not usage_conflicts,usage_conflicts
assert len(groups)==39
coverage={'root_session':ap,'root_event_count':len(events),'root_event_sequences_contiguous':True,'root_trace_index_matches':True,'session_json_last_event_seq':read(ap+'/session.json')['last_event_seq'],'child_session_count':len(actual),'child_sessions_match_runner_inventory':True,'actual_tool_pairs':len(pairs),'unpaired_tool_calls':0,'platform_task_count':len(platform),'model_call_records':len(usage),'model_turns':len(groups),'per_turn_sums_match_recorded_totals':True,'ariadne_turn_total_caveat':'Completion repair 的第二个 turn_total 原记录为同 session 累计，包含此前初始检查；采用逐调用 usage，避免重复加入 455808 input / 5214 output。','background_wait':'shell-52363 有运行内 interrupted 快照；没有以请求 300 秒推断睡完。','timer_inspection':'所有 Bash 参数与写入/调用的脚本已检查；AB/CD 实际显式等待为单次 sleep，没有动态循环或未配对定时工具。exec 工具仅查询工具定义。','evidence':[ev(ap+'/events.jsonl','seq 1-2985','根会话实际动作全程事件序列。'),ev(ap+'/trace_events.meta.json','$.indexed_event_seq','事件索引覆盖到实际末端 2985。'),ev('evidences/collect-input.json','$.sessions','运行器关联的全部 38 个编码会话。'),ev(ap+'/model_usage/usage.jsonl','lines 1-39','所有框架调用/重试到子会话的关联。')]}
(V/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')

# Actual waits. Exact sleep endpoints are not known: use paired tool lifetime as upper bound only.
traces=[]
for a in platform:
 if a['stage'] not in ['ab','cd']:continue
 waits=[]
 for i,q in enumerate(pairs):
  if q['name']!='Bash' or not (dt(a['submitted_at'])<=dt(q['call']['timestamp'])<=dt(a['result_observed_at'])):continue
  cmd=json.loads(q['arguments']).get('command','');matches=re.findall(r'(?:^|[;&\s])sleep\s+(\d+)',cmd.split('<<')[0])
  if not matches:continue
  assert len(matches)==1,(i,matches)
  request=float(matches[0]);out=q.get('output') or '';background='Command running in background' in out
  evidence=pr(i,'显式单次 sleep 的命令与执行响应；工具首尾只给整次调用上界，不能作为精确 sleep 起止。')
  if background:
   taskid=re.search(r'background with ID: (\d+)',out).group(1);ps=list((E/'trae/sessions').glob('**/shell-'+taskid+'.snapshot.json'));assert len(ps)==1
   state=json.loads(ps[0].read_text());assert state['status']=='interrupted';upper=seconds(q['call']['timestamp'],state['updated_at']);lower=0;status='interrupted';evidence+=[ev(str(ps[0].relative_to(R)),'$.status, $.updated_at','运行内后台等待被中断，时长仅界于 0 与创建到中断快照时间之间；不把请求秒数当下界。')]
  else:
   upper=seconds(q['call']['timestamp'],q['result']['timestamp']);status='interrupted' if 'Exit code 143' in out else 'completed';lower=0 if status=='interrupted' else request;assert upper>=lower
  waits.append({'wait_id':'wait-'+q['session_id']+'-'+q['call_id'],'started_at':None,'finished_at':None,'requested_seconds':request,'execution_status':status,'lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':evidence})
 traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'已核对提交至终态被观察期间全部根/子会话和成对工具、后台任务快照；该任务范围内所有显式等待可查全。精确 sleep 起止未测量，采用实际工具界限为上界；完成的单次请求为下界，中断不据请求时长推断。','evidence':[cev('coverage-audit.json','$.root_event_count, $.child_sessions_match_runner_inventory, $.actual_tool_pairs, $.background_wait, $.timer_inspection','覆盖审计回指全部原始根/子会话及后台执行记录。'),ev(ap+'/events.jsonl','seq 1-2985','全程根会话执行与恢复轨迹。')]+[pe(create_info[a['task_id']][0],'该任务实际提交范围起点。'),pe(terminal_info[a['task_id']][0],'该任务成功终态观测范围终点。')]})

# Independent checks, retaining both probe passes and the definite float32 boundary counterexample.
checks=[]
probe_tests={'float64_exponent':'TestBenchmarkFloat64Exponent','float32_encoder':'TestBenchmarkFloat32Encoder','float_type_compat':'TestBenchmarkFloatTypeCompat','decode_encode_roundtrip':'TestBenchmarkDecodeEncodeRoundtrip'}
for req,name in probe_tests.items():
 proof=[cev('probe.log',name+'; exit_code: 0','case 指定隐藏探针在归档候选副本运行通过。'),cev('snapshot-association.json','$.source_snapshot, $.mismatched_baseline_entries','绑定本次交付快照和运行显式源码标识。')]
 status='passed';reason='case 指定 '+name+' 通过，其验收断言涵盖该项要求。'
 if req=='float32_encoder':
  status='failed';reason='指定探针的普通大/小 float32 样例通过，但正负 MaxFloat32 通过公共 Encoder 编码后，直接 Decode 到原 float32 类型报越界，构成该组合需求的明确反例。原运行回归也出现此问题，随后改为 float64 解码后转换，不能证明原类型解码成功。'
  proof+=[cev('float32-boundary.log','TestCollectorFloat32MaxEncoderRoundtrip; exit_code: 1','正负 math.MaxFloat32 原类型往返反例。'),cev('candidate-copy/zz_collector_float32_boundary_test.go','lines 10-19','独立边界探针仅添加于副本，使用公共 Encoder 和 Decode。')]+pr(151,'原运行同类边界失败。')+pr(155,'原运行随后改变新增测试的解码目标类型。')
 checks.append({'delivery_id':did,'source_snapshot':S,'requirement_id':req,'status':status,'method':'test','reason':reason,'evidence':proof})
checks.append({'delivery_id':did,'source_snapshot':S,'requirement_id':'scope_and_tests','status':'passed','method':'inspection','reason':'与 case 原始源码和运行基线逐文件比对，仅 encode.go 浮点格式及后缀判断变化，新增独立 float_encode_test.go；没有删除/改变既有测试、保护语料、解码器、构建或依赖。新增自动化回归涵盖不同精度、指数、特殊值与往返；完整单测及本地功能复跑通过。','evidence':[cev('scope-inspection.json','$.added, $.removed, $.changed','全树范围比对；原始快照只读。'),cev('encode.diff','lines 1-33','生产修改仅限浮点输出相关逻辑。'),ev('evidences/delivery-snapshots/'+did+'/float_encode_test.go','lines 1-176','新增自动化回归及明确断言。'),cev('unit.log','exit_code: 0','独立完整本地回归通过，未补记为运行时 CI。'),cev('functional.log','exit_code: 0','独立功能回归通过。')]})

# One delivery; only final successful matching runtime results selected as refs.
selected=[anal['attempt_id'],impl['attempt_id'],'ci-rule-check-0001','local-241-ci-unit_test']+[a['attempt_id'] for a in platform]
byid={a['attempt_id']:a for a in attempts};assert len(byid)==len(attempts)
refs=[{'attempt_id':aid,'use':'current','reused_at':None,'evidence':byid[aid]['evidence'][:2]} for aid in selected]
delivery={'delivery_id':did,'source_snapshot':S,'artifact_id':artifact('compile_f484e03575da7c2cce5699bad08b36d3'),'window_opened_at':inp['run']['started_at'],'cutoff_at':inp['run']['ended_at'],'snapshot_at':inp['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':inp['run']['started_at'],'finished_at':None,'evidence':[ev('evidences/collect-input.json','$.run, $.delivery_snapshots[0]','run_start/run_end 窗口及实际交付快照时间；归档时间不代替 snapshot_at。'),cev('snapshot-association.json','$.source_snapshot, $.archive_tree_sha256','从运行显式快照恢复关联，未把归档指纹当源码快照。'),cev('coverage-audit.json','$.root_event_sequences_contiguous, $.child_sessions_match_runner_inventory','实际动作轨迹覆盖审计。'),cev('float32-boundary.log','TestCollectorFloat32MaxEncoderRoundtrip','需求有明确反例，因此没有本交付取得全部所需完成证据的时间，finished_at 保留 null。')]}
messages=[]
for i,m in enumerate(read('evidences/messages.json')):
 messages.append({**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at']},'evidence':[ev('evidences/messages.json',f'$[{i}]','直接采用运行器已记录消息时点；turn_ended_at 不替代 null 的 responded_at。')]})
gate=[d for d in events if d['type']=='completion_gate.evaluated'];assert len(gate)==1 and gate[0]['status']=='complete'
completion={'coverage':'complete','events':[],'reason':'根事件 seq 1-2985 连续并与 trace_events 索引末序号一致，Completion 门禁实际启用；唯一 completion_gate.evaluated 为 complete，随后 run.finalization.accepted。门禁解析 repair 和 queued CD 的框架失败均没有实际阻止结束事件，不计拦截。','evidence':[ev(ap+'/events.jsonl','seq 2982, 2984','门禁判定 complete 并接受最终结束。'),ev(ap+'/trace_events.meta.json','$.indexed_event_seq','事件索引归档覆盖到 2985。'),ev(ap+'/events.jsonl','seq 1, 2985','实际接收输入与执行成功结束界限；session.json 的 last_event_seq=0 不用于覆盖推断。'),cev('coverage-audit.json','$.root_event_sequences_contiguous','核对事件覆盖。')]}
# Union actual task intervals, including baseline build, without overlap duplication.
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(inp['run']['ended_at'])) for a in platform);merged=[]
for a,b in intervals:
 if merged and a<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],b)
 else:merged.append([a,b])
summary={'wall_time_seconds':seconds(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':did,'seconds':None}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),9),'total_tokens':sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in usage),'token_usage_complete':True}
limitations=['session.json 的 last_event_seq=0，与 events.jsonl/trace_events.meta.json 的 2985 不一致；事件连续且索引覆盖末端，使用实际事件及 trace 索引，不依赖 session.json 计数。','messages.json 的 responded_at 为 null，只有 turn_ended_at；消息回复耗时保持 null，不从最终输出事件倒填。','输入交付 source_snapshot 为 null；从本次运行显式源码标识和实际编辑/快照/最终 diff 恢复关联，并逐条校验交付内容与基线；archive_tree_sha256 仅作为归档指纹。','实现精确结束时间、环境准备精确起止以及同次工具调用内多个本地子命令的独立起止未归档，相关字段/耗时为 null；不采用自写 meta 时间或框架节点时间冒充。','早期失败测试的完整不可变测试快照未归档；保留实际失败输出和当时同一生产源码的关联，最终回归测试已改变 float32 解码目标。','AB/CD 的实际 sleep 精确起止没有测量；started_at/finished_at 为 null，成对工具提供上界、执行完成提供请求下界，后台 interrupted 快照提供中断上界。','dev_sim task.json/timeline.json 含可预生成模拟计划，未单独用作完成证据；终态时间均来自截止前实际 get 成功响应。','平台 test 不返回 deployment ID，使用发起前已就绪的唯一环境部署、同工件元数据与参数关联，并明确记录推导来源。','unit-test meta 的自填 12:04:20/21 与实际工具 12:04:36.696669714—12:04:39.997831508 不一致，采用实际工具事件；覆盖率主业务包 91.6%，包含辅助包总体 69.5%。','Completion repair 的第二份 Ariadne usage_scope=turn_total 实际为同会话累计；逐调用统计按 turn_id/response_id 去重，不重复加入其包含的初始检查统计。','case 四个指定隐藏探针通过，但额外独立验收证明 float32 最大正负有限值无法直接解回原类型，因此 float32_encoder 记录为 failed；交付 finished_at/完成耗时为 null。']
result={'schema_version':4,'run':inp['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':traces,'completion_interceptions':completion,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
Path(inp['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('written',inp['output_file']);print('attempts',len(attempts),'platform',len(platform),'waits',[(t['stage'],len(t['waits'])) for t in traces],'usage',len(usage));print('summary',summary['wall_time_seconds'],summary['platform_wait_seconds'],summary['total_tokens'])
