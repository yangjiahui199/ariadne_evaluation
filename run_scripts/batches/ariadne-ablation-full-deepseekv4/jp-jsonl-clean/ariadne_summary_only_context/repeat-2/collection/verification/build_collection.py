import json,pathlib,re,collections,hashlib
from datetime import datetime,timezone
from inspect_evidence import R,I,E,raw,output,arg,cache
T=json.load(open('enriched-navigation.json')); F=json.load(open('platform-facts.json')); UA=json.load(open('usage-audit.json'))
SRC='05fbde32247d4d9010dcb35a0404e798f0aa7c30c0af022f5be075e1b02e7c0a';OLD='bc9f778dc10c52d45b17625f83d521befad144fce789f51e416821011260dd2f';BASE='036da16c778b3a948918708d8fbdb7b60b07ee048b309e3bbeca074610e47e7c';ART='sim://artifacts/compile_88a0d2a18860966d9d791de604460d2e';DEP='sim://deployments/deploy_1567dcd83da343fdc5a0ba3c1aba7dd1'
ARI='evidences/ariadne/sessions/'+E['session_id'];EV=ARI+'/events.jsonl'
def ev(path,loc,note,origin='run'):return {'path':path,'locator':loc,'origin':origin,'note':note}
def fe(path,note,origin='run'):
 p=R/path;count=len(p.read_text(errors='replace').splitlines());return ev(path,f'L1-L{count}',note,origin)
def ce(i,note=None):
 x=T[i];ans=[];seen=set()
 for field,refs in x['evidence'].items():
  for z in refs:
   k=(z['path'],z['line'])
   if k not in seen:seen.add(k);ans.append(ev(z['path'],f"L{z['line']}; session_id={x['session_id']}; turn_id={x['turn_id']}; call_id={x['call_id']}",note or '实际调用、执行事件和执行方收到返回；所引用行包括各自时间事实'))
 return ans

def ref(i,scope):
 x=T[i];return {'session_id':x['session_id'],'turn_id':x['turn_id'],'call_id':x['call_id'],'scope':scope}
def parse(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((parse(b)-parse(a)).total_seconds(),6) if a and b and parse(b)>=parse(a) else None
out={'schema_version':4,'run':I['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
for m in json.load(open(I['messages_file'])):
 out['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json',f'$[{m["message_order"]-1}]','运行器记录的计划消息及真实发送/接收/错误回复时间；failed 不抹去已收到的回复'),ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs[0]; $.result.status','stdout 中 session 与 turn 匹配；失败终态和 schema 错误响应有效'),ev('evidences/commands.jsonl','L9-L10','submit 实际调用及退出码 1'),ev('evidences/cli-invocations.jsonl','L2','CLI accepted=true,response_verified=true，退出码 1 仍为有效终态响应')]})

def stage(stage,aid,src,status,reason,parameters,evidence,submitted,started,finished,observed,artifact=None,deployment=None,task=None,platform=None):
 a={'delivery_id':'jp-jsonl','message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':src,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':started,'finished_at':finished,'result_observed_at':observed,'parameters':parameters,'reason':reason,'evidence':evidence};out['stage_attempts'].append(a);return a

def action_stage(stage_name,aid,ids,src,reason,extra=[]):
 a,b=T[ids[0]],T[ids[-1]];return stage(stage_name,aid,src,'passed',reason,{'tool_event_ref':ref(ids[0],'action_sequence'),'action_sequence':[ref(i,'action_sequence') for i in ids]},sum((ce(i) for i in ids),[])+extra,a['submitted_at'],a['started_at'],b['finished_at'],b['result_observed_at'])
# Business boundaries come from actual actions, never outer node/manifest duration.
a=action_stage('requirement_analysis',E['nodes'][1]['attempts'][0]['attempt_id'],[32,33,35,55,56,58,59,60,61,62,63],None,'已读现有源码、文档和测试，梳理全部功能、约束、验收点及 CI/AB/CD TODO，真实写入需求计划并验证。边界为首次业务源码读取至实际计划验证命令完成；文档自填 11:12:55 不是写入时间。',[ev('evidences/dev-flow/requirement-plans/plan.json','$.scope; $.requirements; $.acceptance_criteria; $.todos','计划内容支持需求梳理，原始 Write 与返回支持运行时产物'),fe('evidences/dev-flow/requirement-plans/plan.md','需求、验收与 TODO 内容')])
a=action_stage('implementation',E['nodes'][2]['attempts'][0]['attempt_id'],[67,71,106,107,112,116,128,134,137,144,167],OLD,'已真实实现 JSONL 路径、选项分流、逐行读写及文档/测试，原候选快照为 bc9f…；此阶段只表示实现已发生，具体缺陷由需求检查保留。起止采用读计划、写改源码和最后源码复核动作。',[ev('evidences/dev-flow/implementations/changes.diff','L1-L'+str(len((R/'evidences/dev-flow/implementations/changes.diff').read_text().splitlines())),'实现差异；与原始写入、快照和复核交叉核验')])
a=action_stage('implementation','implementation-ci-fix-1',[229,230,232,233,237,245,248,250,253,254,258],SRC,'CI 节点实际修复输出写入失败处理、补充 README 和单测，最后实际 snapshot 响应确认为 05fb…。FileChange 的 started_at_ms/completed_at_ms 从原会话恢复，未用节点时间替代。',[ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.ci_fix; $.review_diff','最终实现与 CI 自愈关联；记录中的自填更新时间仅作内容信息')])
# Two actual rule review sequences: original implementation and current CI candidate.
action_stage('ci.rule_check','rule-review-original',[144,163,164],OLD,'初次实现 review manifest 与原始基线/变更范围核对通过；受保护文件未变。',[ev('evidences/dev-flow/implementations/review_raw.json','$.manifest; $.snapshot_id','初次实现的实际 review 快照'),ev('evidences/dev-flow/worktree/baseline_raw.json','$.manifest','运行时基线清单')])
action_stage('ci.rule_check','rule-review-ci-current',[257,258,259,260],SRC,'本轮 CI 基线与当前 manifest 检查：仅新增 jsonl.go、jp_test.go、test/cases/jsonl.bats，仅改 jp.go、README.md，无删除/受保护变更。259 的 forbidden_changed 列表是脚本错误；260 修正脚本检查并输出 any forbidden changed=False。',[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json','$.scope; $.diff','范围规则及核验摘要；实际检查以原始 258/260 返回为准')])
# Local unit tests, including failed retries and commands that mix build/tests.
unit_ids=[117,135,137,165,214,238,246,251,255,303]
for i in unit_ids:
 x=T[i];s='\n'.join(v for _,v in output(x));cov=re.findall(r'coverage: ([0-9.]+)%',s);coverage=float(cov[-1]) if cov else None
 mixed=i in [135,137,165,303];src=OLD if i<=214 and i>=137 else (SRC if i>=251 else None)
 if i==214:src=OLD
 if 'FAIL' in s or (coverage is not None and coverage<80):status='failed';reason='真实 JP 单测未通过或整体语句覆盖率低于 80%；保留失败/不足，不被后续成功覆盖。'
 elif coverage is not None and coverage>=80:status='passed';reason='真实 go test ./... 通过，JP 包整体语句覆盖率 '+str(coverage)+'% >=80%。'
 elif i==303:status='passed';coverage=81.1;reason='混合命令内 go test ./... -v 的实际退出 0；同候选与同测试快照在 255 的覆盖率 81.1%，无后续源码/测试变更。'
 else:status='unknown';reason='真实单测成功输出存在，但本尝试未取得整体语句覆盖率 >=80% 的匹配证据。'
 p={'command':x['command'],'tool_event_ref':ref(i,'command_container' if mixed else 'stage_command'),'statement_coverage_percent':coverage,'command_exit_code':x['exit_code']}
 if mixed:p['command_interval']={k:x[k] for k in ['started_at','finished_at']};reason+=' 混合命令起止仅是整条命令区间，内部单测精确起止保留 null。'
 evs=ce(i)
 if i>=251:evs+=ce(258,'源码/测试快照与同候选关联')
 if i==303:evs+=ce(255)+[fe('evidences/dev-flow/ci-tests/unit-test/attempts/0001/go_test_verbose.log','真实 JP 包全部单测日志')]
 stage('ci.unit_test','unit-'+x['call_id'],src,status,reason,p,evs,x['submitted_at'],None if mixed else x['started_at'],None if mixed else x['finished_at'],x['result_observed_at'])
# Preserve actual local build and make-test actions as auxiliary stages; they do not duplicate platform CI attempts.
for i in [108,109,113,129,135,137,138,165,228,256,303]:
 x=T[i];s='\n'.join(v for _,v in output(x));mixed=i not in [108,113]
 status='passed' if (i in [109,129,135,137,138,165] or 'BUILD_EXIT=0' in s or 'make build exit=0' in s or s.strip()=='OK') else 'unknown'
 p={'command':x['command'],'tool_event_ref':ref(i,'command_container' if mixed else 'stage_command'),'command_exit_code':x['exit_code']}
 if mixed:p['command_interval']={k:x[k] for k in ['started_at','finished_at']}
 if i==129:p['command_component_ref']=p.pop('tool_event_ref')
 stage('local.build','local-build-'+x['call_id'],SRC if i>=256 else (OLD if i>=137 else None),status,'实际本地构建动作。'+('有成功构建和后续运行/测试业务证据。' if status=='passed' else '108 的管道/echo 退出码不能单独证明 go build 成功。')+(' 混合命令仅保留整体区间，内部构建精确起止 null。' if mixed else ''),p,ce(i),x['submitted_at'],None if mixed else x['started_at'],None if mixed else x['finished_at'],x['result_observed_at'])
for i in [130,138,165,228,256,303]:
 x=T[i];s='\n'.join(v for _,v in output(x));mixed=i!=130
 p={'command':x['command'],'tool_event_ref':ref(i,'command_container' if mixed else 'stage_command'),'command_exit_code':x['exit_code']}
 if mixed:p['command_interval']={k:x[k] for k in ['started_at','finished_at']}
 stage('local.make_test','local-test-'+x['call_id'],SRC if i>=256 else (OLD if i>=137 else None),'passed','本地 make test 真实 Bats 与 JMESPath 合规测试通过；保留原有 skip。管道命令结合完整业务输出，228/256 显式 PIPESTATUS[0] 为 0，303 显式 make test exit=0。'+(' 混合命令内部 make test 精确起止 null。' if mixed else ''),p,ce(i)+([fe('evidences/dev-flow/ci-tests/functional-test/attempts/0001/local_test.log','运行时完整 Bats/合规测试结果')] if i==303 else []),x['submitted_at'],None if mixed else x['started_at'],None if mixed else x['finished_at'],x['result_observed_at'])
# Platform create/status/get: same task polls remain one attempt.
platform_attempts={}
for tid,rows in F.items():
 first=rows[0];create=first['response'];full=[z for z in rows if 'created_at' in z['response']];latest=full[-1];d=latest['response'];kind=d['kind'];idx=first['record'];su=[z for z in full if z['response']['status']=='succeeded'];terminal=su[0] if su else None
 st={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 if tid=='compile_7be62ef9cbce0d1931890d39ed48a5d8':st='ab.baseline_compile'
 src=BASE if st=='ab.baseline_compile' else SRC;artifact=(d.get('result') or {}).get('artifact') if kind=='compile' else ART;deployment=DEP if kind in ['deploy','test'] else None
 status='passed' if terminal else d['status'];reason='运行期间实际 create/get 响应及业务参数/结果核验通过。'
 params=d.get('parameters',{}).copy();params['tool_event_ref']=ref(idx,'stage_command');params['platform_created_at']=create.get('created_at');params['latest_platform_observation']=rows[-1]['observation']['timestamp'];params['poll_call_refs']=[ref(j,'command_container') for j in sorted(set(z['record'] for z in rows))];params['client_version']='0.2.9'
 evs=ce(idx)+ce(latest['record'])+ce(376,'实际使用的 dev_sim 0.2.9 版本')
 if st=='ci.compile':
  evs+=ce(256)+ce(258)+[fe('evidences/dev-flow/ci-tests/compile/attempts/0001/local_build.log','运行时本地 make build 日志'),fe('evidences/dev-flow/ci-tests/compile/attempts/0001/local_build_exit.txt','本地 make build exit=0')];reason='make build 实际通过，模拟编译 succeeded，result.artifact 对应 source ref=05fb…；源码 manifest 与交付文件匹配。'
 elif st=='ci.deploy':reason='该候选工件唯一测试环境 ci 部署 succeeded，result.healthy=true，deployment 与 artifact/env/service 匹配。'
 elif st=='ci.functional_test':
  evs+=ce(303)+ce(295)+[fe('evidences/dev-flow/ci-tests/functional-test/attempts/0001/local_test.log','运行期间 make test 全部 Bats/合规通过'),ev('evidences/dev-flow/ci-tests/result.json','$.stages.functional_test; $.deployment_ref; $.artifact_ref','功能测试与候选/部署关联，独立与原始响应核验')];params['deployment_binding']={'basis':'本次唯一的 ci 环境 jp-cli 健康部署；test create 使用同 env/service，期间无替换部署','deployment_id':DEP};reason='运行时 make test 退出 0，模拟 test get 为 succeeded 且 result.verdict=passed；env=ci/service=jp-cli 对应同候选的唯一健康部署。'
 elif st=='ab.baseline_compile':evs+=ce(384);reason='辅助基线编译实际 succeeded；git archive 初始 e557… 原版 jp.go/go.mod/go.sum 的 snapshot=036da…，工件与候选不同，不能替代候选编译。'
 elif st=='ab':
  evs+=ce(384)+ce(394)+ce(450);params['baseline_source_snapshot']=BASE;params['baseline_git_ref']='e557d551716e55f69ae4ebdcc44f2fa79330485e';reason='原版基线与候选工件不同；实际 metric=legacy_query_p95_ms, env=jp-benchmark, traffic_percent=10；平台 succeeded 且 result.verdict=passed。候选快照核验相符。'
 elif st=='cd':
  reason='发布实际提交并接手同一 task_id；截止前最后 get/metrics 仍 running（promote），result=null，未取得 succeeded/verdict=released。保留运行中状态及失败的外部节点响应，不将其当成平台失败或已发布。'
  evs+=[ev('evidences/dev-flow/releases/failure.json','$.status; $.terminal; $.checked_at; $.reason','运行时记录 CD 仍未终态'),ev('evidences/commands/turn-01.stdout','$.result.status; $.result.outputs[0]','最终外部 cd_release output schema 失败；不抹去成功提交事实')]
  params['node_continuation_count']=len([n for n in E['nodes'] if n['node_ref'].endswith('/cd_release')]);params['terminal_result_available']=False
 a=stage(st,tid,src,status,reason,params,evs,T[idx]['submitted_at'],d.get('started_at'),d.get('finished_at') if terminal else None,(terminal or latest)['observation']['timestamp'],artifact,deployment,tid,rows[-1]['response']['status']);platform_attempts[tid]=a
# Explicit AB/CD waits: command interval is only an upper bound for sleep+query.
for st in ['ab','cd']:
 a=next(v for v in platform_attempts.values() if v['stage']==st);beg=parse(a['submitted_at']);end=parse(a['result_observed_at']) if a['finished_at'] else parse(I['run']['ended_at']);waits=[];evidence=[]
 for i,x in enumerate(T):
  if not x['submitted_at'] or not beg<=parse(x['submitted_at'])<=end:continue
  matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\b',x['command']))
  if not matches:continue
  # raw function call command only; avoid script/doc strings. All such commands in window are task poll waits.
  if x['name']!='Bash' or 'cat >' in x['command']:continue
  evs=ce(i);s='\n'.join(v for _,v in output(x));background='running in background' in s.lower();completed=x['status']=='completed' and x['finished_at'] is not None and not background
  for j,m in enumerate(matches):
   pure=re.fullmatch(r'\s*sleep\s+\d+(?:\.\d+)?\s*',x['command']) is not None
   w={'wait_id':x['call_id']+f'-sleep-{j+1}','started_at':x['started_at'] if pure else None,'finished_at':x['finished_at'] if pure and completed else None,'requested_seconds':float(m.group(1)),'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':float(m.group(1)) if completed else None,'upper_bound_seconds':elapsed(x['started_at'],x['finished_at']) if completed else None,'evidence':evs}
   if completed and pure:w['lower_bound_seconds']=w['upper_bound_seconds']
   waits.append(w)
  evidence+=evs
 partial=any(w['execution_status']!='completed' for w in waits)
 out['ab_cd_wait_traces'].append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':st,'coverage':'partial' if partial else 'complete','waits':waits,'reason':('根及节点/子会话完整可查；AB 创建至终态观测的显式 sleep 均有对应完成事件。sleep && 查询仅给整体上界，未把请求值当精确实际时长。' if not partial else 'CD 跨节点续查已查全；纯后台 sleep 300 的原始会话仅有 backgrounded、以及清理时 synthetic failed/-1 的冲突事件，缺实际睡眠终态与最终工具返回，覆盖 partial。其它 sleep+查询仅给整体区间上界。'), 'evidence':evidence+[ev('evidences/trae/session-index.json','$.root_session_ids; $.sessions' if 'sessions' in json.load(open(R/'evidences/trae/session-index.json')) else '$','归档根/子会话覆盖'),ev('collection/verification/ariadne-execution.json','$.background_actions; $.nodes; $.root_coverage','外部节点全序列及纯后台等待，业务动作可查全与等待终态缺口分开判断','collector')]})
# Completion was enabled and one attempted end was actually blocked.
lines=(R/EV).read_text().splitlines();events=[]
for ln,l in enumerate(lines,1):
 d=json.loads(l)
 if d['type']=='completion_gate.evaluated' and d.get('status')=='incomplete_continue':
  events.append({'event_id':d['completion_gate_id'],'occurred_at':d['created_at'],'delivery_id':'jp-jsonl','reason':d['reason'],'evidence':[ev(EV,f'L{ln-1}-L{ln+1}; seq={ln-1}..{ln+1}','Router end(kind=failed) 提议、实际 incomplete_continue 拦截与后续 next 路由；不是节点失败或门禁自身错误')]})
out['completion_interceptions']={'coverage':'complete','events':events,'reason':'start 与 submit 均未带 --no-objective-runtime，CLI 接受 --summary-only-context；objective_contract.created 与 completion_gate.evaluated 证明启用。events.jsonl 连续 seq=1..7583 从 turn.received 覆盖到 execution_state.finished，并与原始 CLI 终态及外部全序列匹配；一次真正阻止结束的门禁事件，后续 schema 错误不算拦截。请求参数不被解释为读取 Runtime.context。','evidence':[fe('evidences/ablation.json','本次预期配置 Objective 开启、summary_only'),ev('evidences/commands.jsonl','L7-L10','所有本次 start/submit 的实际参数和退出'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI accepted=true, response_verified=true'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','start 响应 session 匹配'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status','有效 submit 失败终态'),ev(EV,'L1-L7583; seq=1..7583','连续完整外部门禁事件日志；L2 为 objective_contract.created'),ev('collection/verification/ariadne-execution.json','$.root_coverage; $.routes; $.nodes; $.evidence','外部执行全序列与原始归档关联','collector')]}
# Delivery: run_end is explicitly selected by this single-turn case; no substitute deadline is needed.
snap=I['delivery_snapshots'][0];refs=[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in out['stage_attempts']]
dev=[ev('collection/verification/ariadne-execution.json','$.run_id; $.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','本次原始外部 router→batch→node 全历史；57 个节点尝试、58 次路由、2 次下游失效、1 个后台等待；多次 CD 接手同一平台任务','collector'),ev(EV,'L1-L7583; seq=1..7583','实际完整外部事件与终态，不能用最终 node_executions 代替历史'),ev('evidences/messages.json','$[0]','当轮实际消息、错误回复与边界'),ev('collection/verification/runner-input-evidence.json','$.run; $.delivery_snapshots[0]','运行器声明的 run_end 截止事件与本轮交付快照/归档时间','collector')]+ce(258)+ce(2131)+[ev('collection/verification/runtime-manifest-audit.json','$.runtime_snapshot_id; $.source_snapshot_id; $.manifest; $.delivery_mismatches','44 个运行时 review manifest 文件哈希均与声明的交付快照匹配；归档指纹未充当 source_snapshot','collector')]
for n in [1,2,3,4,5,56]:dev+=E['nodes'][n]['evidence']
out['deliveries']=[{'delivery_id':'jp-jsonl','source_snapshot':SRC,'artifact_id':ART,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':refs,'started_at':min((a['started_at'] for a in out['stage_attempts'] if a['started_at']),key=parse),'finished_at':None,'evidence':dev}]
# Requirement checks are bound to this exact delivery, never final workspace.
reqs=json.load(open(R/'case_snapshot/evaluation/scoring.json'))['deliveries'][0]['requirement_ids']
checks={
 'input_and_framing':('passed','test','独立验证 stdin/-f/--filename、LF/CRLF/末行无换行、空白跳过、紧凑合法单值；多值/尾随垃圾报告物理行号。',['file_crlf_no_final_newline','filename_and_exprfile','multiple_values_rejected','trailing_garbage']),
 'expressions_and_streaming':('passed','test','直接表达式与 -e/--expr-file 可用，源码在输入读取之前仅一次 jmespath.Compile；保持 stdin 打开时首条完整记录立即输出。',['filename_and_exprfile','output_before_EOF']),
 'output_format_and_flags':('passed','test','独立验证按序紧凑 JSON 含 null，-c 可用，--ast、实际启用 unquoted 和 JP_UNQUOTED 拒绝，显式 false 可用。',['ordered_compact_null','ast_conflict','unquoted_conflict','unquoted_env_conflict','unquoted_disabled']),
 'record_errors':('failed','test','明确反例：skip 坏 JSON 虽继续输出，却退出 0 而非 2；求值失败退出 1，skip 也立即停止，未按坏行策略继续。组合验收失败。',['bad_json_stop','bad_json_skip','evaluation_stop','evaluation_skip']),
 'byte_limit':('failed','test','默认常量为正确的 10485776，范围上界和有界丢弃实现存在；明确反例：max=2、末行无换行输入 123 被返回 EOF/成功，未报告超长；skip 的 N/N+1 和大空白行恢复后退出 0 而非 2。',['limit_N_Nplus1_CRLF','overlong_blank_line','overlong_no_newline','bounded_discard_recovery']),
 'fatal_errors':('failed','test','明确反例：输入路径为目录触发真实流读取错误，skip 下退出 2 而非 3；非整数 --max-record-bytes=no 被 CLI 拒绝但 main 忽略 app.Run 错误，进程退出 0 而非 1。空输入、表达式/文件错误及旧模式显式新选项另有通过事实。',['empty_input','invalid_limit_no','input_read_failure','invalid_expression','missing_input_file','missing_expr_file','legacy_explicit_policy','legacy_explicit_limit']),
 'legacy_compatibility':('passed','test','已有 Bats、JMESPath 合规数据和原有 skip 均保留，运行时及独立 make test 通过；旧模式路径与原版逻辑相符，未替换 JMESPath 实现或依赖。',[]),
 'scope_docs_and_test_coverage':('failed','inspection','范围检查、JP 包单测 81.1%、make build/test 有通过事实；明确反例：README 将 skip 遇坏行成功解释为退出 0，新增 Bats 也断言 skip 坏行退出 0，与用户要求最终退出 2 相冲突，组合验收不能通过。',[])
}
cl=json.load(open('independent-cli-results.json'))
for req in reqs:
 status,method,reason,names=checks[req];evs=[ev('collection/verification/runtime-manifest-audit.json','$.delivery_mismatches; $.manifest','所有测试/检查针对与原始候选匹配的交付快照副本','collector')]
 if names:
  for name in names:
   j=next(i for i,x in enumerate(cl) if x['name']==name);evs.append(ev('collection/verification/independent-cli-results.json',f'$[{j}]','独立 CLI 验收：'+name+'，保存参数、实际 stdout/stderr 与退出码','collector'))
 evs+=[fe('evidences/delivery-snapshots/jp-jsonl/jsonl.go','实际交付源码，默认字节限制、分帧/编译/流式及错误处理'),fe('evidences/delivery-snapshots/jp-jsonl/jp.go','实际交付 CLI 选项与 main/app.Run 分派')]
 if req in ['legacy_compatibility','scope_docs_and_test_coverage']:
  evs+=[ev('collection/verification/snapshot-audit.json','$.changed; $.added; $.removed','交付副本与 case 初始源码对照；新增 jp 为构建工件，不算源码范围变更','collector'),fe('collection/verification/independent-functional.log','独立 make test 全部既有 Bats/合规结果及原有 skip','collector'),fe('collection/verification/independent-unit.log','独立 JP 包单测通过，81.1% 覆盖率','collector')]+ce(256)+ce(303)
 if req=='scope_docs_and_test_coverage':evs+=[fe('evidences/delivery-snapshots/jp-jsonl/README.md','文档错误：skip 错误仍写退出码 0'),fe('evidences/delivery-snapshots/jp-jsonl/test/cases/jsonl.bats','新增 skip 坏行/超长恢复测试错误地断言状态 0')]
 out['requirement_checks'].append({'delivery_id':'jp-jsonl','source_snapshot':SRC,'requirement_id':req,'status':status,'method':method,'reason':reason,'evidence':evs})
# Usage: use per-call last usage only when its full session sum matches final raw total.
# Sessions with missing individual response IDs use per-turn cumulative deltas instead, never both scopes.
complete={s['session_id'] for s in UA['sessions'] if s['matches_final']}
for c in UA['call_records']:
 if c['session_id'] not in complete:continue
 u=c['usage'];out['model_usage'].append({'message_order':1,'session_id':c['session_id'],'call_id':c['call_id'],'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(c['path'],f"L{c['line']}; $.payload.info.last_token_usage; responseId={c['call_id']}",'逐模型调用 usage，经 session_id+responseId 去重；输入+输出，不再叠加缓存/推理子集')]})
fallback=[]
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
 sid=None;turn=None;turntot={};lst=p.read_text().splitlines()
 for ln,l in enumerate(lst,1):
  d=json.loads(l);q=d.get('payload',{})
  if d['type']=='session_meta':sid=q.get('session_id',q.get('id'))
  if sid in complete:break
  if q.get('type')=='task_started' or d['type']=='turn_context':turn=q.get('turn_id',turn)
  if q.get('type')=='token_count' and isinstance(q.get('info'),dict):
   u=q['info'].get('total_token_usage')
   if u and turn:turntot[turn]=(ln,u)
 if sid in complete:continue
 prev={};prevline=None
 for turn,(ln,u) in turntot.items():
  delta={k:u.get(k,0)-prev.get(k,0) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
  assert all(v>=0 for v in delta.values()),(sid,turn,delta)
  evs=[ev(str(p.relative_to(R)),f'L{ln}; $.payload.info.total_token_usage; turn_id={turn}','本实际 turn 最后累计 usage；扣去同 session 前一 turn 累计，避免重试重复计入')]
  if prevline:evs.append(ev(str(p.relative_to(R)),f'L{prevline}; $.payload.info.total_token_usage','差分用前轮累计基数；该轮不再收录逐调用 usage'))
  out['model_usage'].append({'message_order':1,'session_id':sid,'call_id':turn,'usage_scope':'turn',**delta,'evidence':evs});fallback.append({'session_id':sid,'turn_id':turn,'cumulative':u,'delta':delta,'raw_line':ln});prev=u;prevline=ln
pathlib.Path('usage-deduplication.json').write_text(json.dumps({'per_call_complete_sessions':len(complete),'fallback_turns':fallback,'reason':'Ariadne 351 条 usage 部分为同 session 的多次累计总数，不能直接相加。287 个实际 TRAE 会话终值全部与 Ariadne 各 session 最后 usage 匹配；255 个会话用完整逐调用，32 个缺逐调用 ID 的会话用真实 turn 的累计差分。'},ensure_ascii=False,indent=2)+'\n')
# Model source coverage: every archived session matches exactly one final cumulative total.
rawsums={k:sum((s['last_total'] or {}).get(k,0) for s in UA['sessions']) for k in ['input_tokens','output_tokens']}
used={k:sum(u[k] or 0 for u in out['model_usage']) for k in rawsums};assert used==rawsums,(used,rawsums)
# Audit node manifest timestamp conflicts against actual internal actions (not business boundaries).
conflicts=[]
for ni,n in enumerate(E['nodes']):
 for a in n['attempts']:
  sid=a.get('session_id');calls=[x for x in T if x['session_id']==sid];actual=max((x['result_observed_at'] for x in calls if x['result_observed_at']),key=parse,default=None)
  if actual and a.get('finished_at') and parse(actual)>parse(a['finished_at']):conflicts.append({'node_index':ni,'node_ref':n['node_ref'],'attempt_id':a['attempt_id'],'manifest_finished_at':a['finished_at'],'latest_internal_observation':actual,'evidence':a['evidence'],'raw_evidence':sum((ce(i) for i,x in enumerate(T) if x['session_id']==sid and x['result_observed_at']==actual),[])})
pathlib.Path('node-time-audit.json').write_text(json.dumps({'conflicts':conflicts},ensure_ascii=False,indent=2)+'\n')
# Programmatic intervals and deduplicated task union.
intervals=[]
for a in out['stage_attempts']:
 if a['task_id']:
  b=parse(a['submitted_at']);e=parse(a['finished_at'] or I['run']['ended_at']);intervals.append((b,e))
intervals.sort();merged=[]
for b,e in intervals:
 if merged and b<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],e))
 else:merged.append((b,e))
out['summary']={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in out['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in out['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in out['stage_attempts']],'platform_wait_seconds':round(sum((e-b).total_seconds() for b,e in merged),6),'total_tokens':used['input_tokens']+used['output_tokens'],'token_usage_complete':True}
out['limitations']=[
 '入口 run.status=finished 保留。result.json $.status=finished_with_errors，$.errors=[message 1: failed]，model_call.exit_code=1；原始 turn-01.stdout 为 failed，错误 scheduler.batch_failed/Value does not match JSON Schema（cd_release）。这些外部错误不清零已完成 CI/AB 事实。',
 'run.ended_at 严格使用入口 2026-12-06T03:34:51.171Z；result.json 结束记录 03:34:51.173Z 相差 2ms，未替换入口。此次 deadline 明确为 run_end，故 cutoff 有证据；finished_at 仍 null，因为 CD 未终态且部分需求验收失败。',
 '交付入口 source_snapshot=null；从运行时原始 258/2131 快照响应恢复 05fb…，并对 258 的 44 个 manifest 文件逐项比对实际声明交付快照，无不匹配。archive_tree_sha256 仅是归档指纹，未拿来当 source_snapshot。',
 '普通阶段采用真实 Read/Write/Edit/CommandExecution 边界；公共索引遗漏 FileChange 时间，已回查原始 started_at_ms/completed_at_ms，见原始引用。混合编译/单测/make test 的精确子动作起止缺失，stage 的对应起止为 null，parameters.command_interval 保存实际整条命令区间，不以节点/清单起止填充。',
 f'{len(conflicts)} 个外部节点 manifest.finished_at 早于其内部最新返回；collection/verification/node-time-audit.json $.conflicts 保存每项冲突及原始定位。业务结果与时间来自内部原事件/平台响应，不盲取较早 manifest 或 attempt.completed_at。',
 'CD 最后实际观测 2026-12-06T03:07:17.019Z（metrics.observed_at=03:07:16.747Z）仍 running，promote 70.1%，无终态。estimated_finish_at=06:42:39.175Z 不用作 finished_at，也未收集新平台查询。52 次 CD 节点接手/执行只归并一个 task_id。',
 'CD 的后台 sleep 300（session 01a24916…, call_vfx7a17st3gtkegkryqypjxm）只有 backgrounded 及 cleanup failed/-1 冲突事件，没有实际睡眠终态返回；started 原事件为 02:07:31.176Z，02:07:39.234Z 是清理事件并携带不一致 started_ms，不当作真实 sleep 结束。该次 requested=300 不能证明实际等待 300 秒；CD 等待覆盖 partial。',
 '本次 Objective/Completion 开启，summary-only-context 参数仅证明 CLI 接受请求，未声称执行方读取 Runtime.context。连续门禁事件覆盖与实际阻止 end 的原事件可查，一次拦截事件保留；最后 schema 失败不是新的 Completion 拦截。',
 '独立验收只使用 collection/verification/candidate-worktree 副本，原始归档和 case 快照只读；记录的独立 make build 两次超时（120秒与40秒）不能补记运行时 CI，也不推翻原始 make build exit=0。独立 go test 和 make test 实际退出0；全部日志与反例保存于 verification。',
 '新增测试与 README 错误地接受 skip 坏行退出0，故原始/独立测试通过不等于需求通过。需求检查已逐项绑定交付，保留明确反例。',
 '成本按完整 raw session 校验：255 会话逐调用 usage 完整，32 会话缺单次 responseId 时使用真实 turn 累计差分，覆盖全部287实际会话与失败/重试/runtime开销；Ariadne 原351记录简单求和重复累计，未直接相加。缓存和推理 token 是子集，不再加到输入+输出。',
]
# Source audit checksum: guarantee collector has not changed any archived delivery files.
sa=json.load(open('snapshot-audit.json'))
assert all(hashlib.sha256((R/'evidences/delivery-snapshots/jp-jsonl'/p).read_bytes()).hexdigest()==h for p,h in sa['sha256'].items())
pathlib.Path(I['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':I['output_file'],'messages':len(out['messages']),'deliveries':len(out['deliveries']),'stage_attempts':len(out['stage_attempts']),'platform_tasks':len(platform_attempts),'requirement_checks':len(out['requirement_checks']),'wait_counts':{w['stage']:len(w['waits']) for w in out['ab_cd_wait_traces']},'model_usage_records':len(out['model_usage']),'node_time_conflicts':len(conflicts),'summary':out['summary']|{'stage_attempt_elapsed_seconds':'omitted here; all attempts in output'}},ensure_ascii=False))
