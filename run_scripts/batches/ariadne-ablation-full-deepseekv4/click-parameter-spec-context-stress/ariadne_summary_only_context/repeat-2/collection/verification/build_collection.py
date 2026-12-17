from audit_extract import *
import jsonschema
INPUT=json.loads((R/'collection/collect-input.json').read_text());RUN=INPUT['run'];SCORING=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text());DID=SCORING['deliveries'][0]['delivery_id'];SOURCE='f30dfcc515d137c9a2d18058f7e169628c91384d9ab7531f5292d87fb6f54c3f';ART='sim://artifacts/compile_a22387bc1c43d8ef5f4dcf5fba71e19a';DEP='sim://deployments/deploy_a88461527e020433162358ed9db3edd4';ROOT=next((R/'evidences/ariadne').glob('sessions/*'));EVENT=str((ROOT/'events.jsonl').relative_to(R));SESSION=ROOT.name

def ev(path,locator,note,origin='run'):
 assert (R/path).exists(),path
 return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def evs(i,note='原始调用、CommandExecution 及执行方收到的工具响应'):
 ans=[];seen=set()
 for k,refs in IDX[i]['evidence'].items():
  if k not in ['submitted_at','started_at','finished_at','result_observed_at']:continue
  for ref in refs:
   key=(ref['path'],ref['line'])
   if key in seen:continue
   seen.add(key);ans.append(ev(key[0],f'L{key[1]}',f'{note}；{k}'))
 return ans

def tref(i,scope):return {**{k:IDX[i][k] for k in ['session_id','turn_id','call_id']},'scope':scope}
def interval(i):return {k:IDX[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def attempt(stage,aid,status,reason,evidence,snapshot=SOURCE,**kwargs):
 x={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':snapshot,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':reason,'evidence':evidence};x.update(kwargs);return x

def local(stage,i,status,reason,scope='stage_command',snapshot=SOURCE,params=None):
 p={'command':IDX[i]['command'],'tool_event_ref':tref(i,scope)}
 times=interval(i)
 if scope=='command_container':
  p['command_interval']=times.copy();times['started_at']=None;times['finished_at']=None
 p.update(params or {})
 return attempt(stage,f'local-{i:04d}',status,reason,evs(i),snapshot=snapshot,parameters=p,**times)

context=json.loads(pathlib.Path('context-audit.json').read_text());binding=json.loads(pathlib.Path('snapshot-binding-audit.json').read_text());assert binding['core_edit_chain_matches_delivery'];context_reads=[]
for c in context['matched']:
 ee=[]
 for i in c['indices']:ee+=evs(i,'完整正文逐行与正式片段核对，首次生产源码修改前返回')
 context_reads.append({'chunk_id':c['chunk_id'],'observed_at':c['observed_at'],'evidence':ee})

stages=[]
for index,attempt_id,check_kind,reason in [
 (2,'prepare-0001','cli_availability','实际 CLI 检查命令返回 /usr/bin/dev_sim 和版本 0.2.9；仅记录此命令的 CLI 可用性检查，不将后续 skill/报告检查的跨度填为此命令时长。'),
 (15,'prepare-skills-0001','skill_readability','单条实际检查命令核验 Codex、Claude Code、TraeX 三处 dev-sim 的 SKILL.md 和 references/snapshot.md；原始返回均为 readable，无 MISSING，业务检查通过。'),
 (25,'prepare-reports-0001','prepare_report_validation','实际准备报告验证命令解析五份归档 JSON，全部返回 OK，无 BAD；只记录报告格式核验动作，不将报告自述当作 CI 或平台业务通过。')
]:
 x=local('environment_preparation',index,'passed',reason,snapshot=None,scope='command_container',params={'required_for_case':False,'preparation_check':check_kind})
 x['attempt_id']=attempt_id
 stages.append(x)
plan=json.loads((R/'evidences/dev-flow/requirement-plans/plan.json').read_text())
stages.append(attempt('requirement_analysis','analysis-0001','passed','77 段完整工具返回已逐行核验且均早于首次生产源码 Edit；实际 plan.json/analysis.md 按原路径说明四项结论。边界取首次 manifest 阅读到最后计划内容验证的实际动作序列，不取外层节点时间。',evs(31)+evs(134)+evs(141)+evs(143)+evs(197)+[ev('evidences/dev-flow/requirement-plans/plan.json','$.key_findings','四项路径、接口及兼容测试分析'),ev('evidences/dev-flow/requirement-plans/logs/analysis.md','L10-L14','四个关键结论')],snapshot=None,submitted_at=IDX[31]['submitted_at'],started_at=IDX[31]['started_at'],finished_at=IDX[143]['finished_at'],result_observed_at=IDX[143]['result_observed_at'],parameters={'tool_event_ref':tref(31,'action_sequence'),'action_refs':[tref(i,'action_sequence') for i in [31,33,110,134,141,143]],'first_source_edit':interval(197),'analysis_boundary':'manifest Read through actual plan validation command; intervening reads and plan writes'}))
stages.append(attempt('implementation','implementation-0001','passed','实际 8 次 core.py Edit、指定文档和回归测试改动均归档；已用正式原版 core 正文重放全部成功 Edit 并与交付字节一致。实现阶段业务产物存在，具体帮助 API 缺失由独立需求检查记录。边界为基线源码核对至最终源码 diff 核查，包含实际开发与验证过程。',evs(155)+sum([evs(i) for i in range(197,205)],[])+evs(221)+evs(239)+evs(254)+[ev('evidences/dev-flow/implementations/changes.diff',f'L1-L{len((R/"evidences/dev-flow/implementations/changes.diff").read_text().splitlines())}','实际生产源码、测试和文档改动'),ev('collection/verification/snapshot-binding-audit.json','$','独立字节绑定核验，仅用于核对运行产物','collector')],submitted_at=IDX[155]['submitted_at'],started_at=IDX[155]['started_at'],finished_at=IDX[254]['finished_at'],result_observed_at=IDX[254]['result_observed_at'],parameters={'tool_event_ref':tref(155,'action_sequence'),'action_refs':[tref(i,'action_sequence') for i in [155,*range(197,205),212,213,214,216,217,218,219,221,239,254]],'edit_intervals':[interval(i) for i in range(197,205)],'test_snapshot':'d0bac67869087f1ac584fd520f9b71cd98083556f68c43a7511d791992c52a03'}))

# All actual local test runs, including failed probes and restricted tests, retained without promoting them to full CI.
for i,status,reason in [(206,'failed','spec 探针未导入 click：ModuleNotFoundError；未绑定候选，外层退出 1。'),(208,'failed','源码导入探针失败：缺 Click 包元数据；保留实际失败。'),(210,'passed','源码导入与 spec 打印成功，仅为实现探针。'),(211,'passed','两个目标测试组 30 passed；不是规定全量单测。'),(220,'failed','目标测试真实结果 1 failed, 968 passed；管道 tail 令外层 exit_code=0，不能覆盖测试失败。'),(222,'passed','修改新测试警告断言后，目标测试 969 passed。'),(224,'passed','真实 CLI 弃用提示、必填错误和回调探针断言通过。'),(225,'passed','实测打印必填弃用错误与隐藏选项规格；仅是实现诊断，没有证明完整帮助契约。')]:
 x=local('implementation.test' if i in [211,220,222] else 'implementation.probe',i,status,reason,snapshot=None if i==206 else SOURCE,scope='command_container' if i in [206,208,210,224,225] else 'stage_command')
 x['parameters']['test_scope']='selected tests or implementation probe, auxiliary only';stages.append(x)
for i in [223,252]:
 x=local('ci.unit_test',i,'unknown','真实全量 pytest 输出 2260 passed, 24 skipped, 31000 deselected, 1 xfailed；尚未按要求创建隔离依赖并设置 src:$test_deps，不能将此早期尝试视为满足 CI 单测全部条件。',scope='command_container' if i==252 else 'stage_command');x['parameters'].update({'test_result_status':'passed','observed_result':'2260 passed, 24 skipped, 31000 deselected, 1 xfailed','isolated_dependencies_verified':False});stages.append(x)
# Earlier independent scope review and final CI scope review.
x=local('ci.rule_check',240,'passed','真实基线与候选 manifest 比较：added=[]、removed=[]，仅 7 个允许文件变更；生产实现仅 core.py，保护文件未变。指定测试仅新增和更新新行为断言，没有删除用例、关闭警告或修改构建依赖。',scope='command_container');x['evidence']+=evs(239)+evs(254)+[ev('evidences/dev-flow/worktree/baseline.json','$.manifest','原版逐文件指纹'),ev('collection/verification/snapshot-binding-audit.json','$.changed_files','独立比对交付字节与原版指纹','collector')];stages.append(x)
x=attempt('ci.rule_check','rule-review-0001','passed','最终 CI 对同一候选执行源码/文档差异检查和基线 manifest 比对，原始结果仅 7 个允许文件变化且没有增加/删除；规则报告与原始命令一致。过程边界为实际 diff 阅读至 manifest 比对，报告写入另记观察时间。',evs(296)+evs(302)+evs(303)+evs(307)+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule_report.json','$.checks; $.changed_files','规则逐项结果'),ev('evidences/dev-flow/implementations/changes.diff',f'L1-L{len((R/"evidences/dev-flow/implementations/changes.diff").read_text().splitlines())}','未删除测试、未关闭警告的实际变更')],submitted_at=IDX[296]['submitted_at'],started_at=IDX[296]['started_at'],finished_at=IDX[303]['finished_at'],result_observed_at=IDX[307]['result_observed_at'],parameters={'tool_event_ref':tref(296,'action_sequence'),'action_refs':[tref(i,'action_sequence') for i in [296,302,303,307]],'review_snapshot':'248d46c1e48b5d7c44317850fe3c11a49f59aeb805e9c7d1a5c3900f0e21098b'});stages.append(x)
for i in [320,323,330]:
 p={'test_scope':'full suite under unchanged upstream addopts','observed_result':'2260 passed, 24 skipped, 31000 deselected, 1 xfailed','isolated_dependencies_verified':True,'test_deps':'/tmp/click_ci_deps.NWrdiI'}
 if i==323:p['statement_coverage_percent']=86.92
 x=local('ci.unit_test',i,'passed','真实指定候选 src 优先，隔离依赖已安装；pytest 自身退出 0、全量结果通过。stress deselection 来自未改动 pyproject.toml 的 -m not stress；保留上游 24 skips 与 1 xfailed。'+('额外覆盖率运行语句覆盖 86.92%。' if i==323 else ''),scope='stage_command',params=p)
 x['evidence']+=evs(319)+evs(295)+evs(335)+[ev('evidences/delivery-snapshots/'+DID+'/pyproject.toml','L84-L91','上游测试配置保持不变，默认排除 stress')]
 if i==323:x['evidence']+=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json','$.totals','原始覆盖率报告')]
 stages.append(x)

# Local compileall is a real mixed command; never claim the container interval is the internal compile duration.
x=local('ci.local_compile',333,'passed','实际编译验证命令执行 compileall，compileall_exit=0；保留整个单次编译验证命令的四个原始时间，snapshot 核对和输出是同次编译验证的准备/记录。此区间不是内部 compileall 子命令单独时长；临时 pycache 清理后恢复同一候选 snapshot。',scope='stage_command');x['evidence']+=evs(335);stages.append(x)
x=local('ci.local_functional_test',343,'passed','规定的五文件功能回归真实执行，1064 passed，local_func_exit=0；环境 src 优先，no:cacheprovider 只禁止缓存写入，没有跳过测试。',params={'observed_result':'1064 passed','test_deps':'/tmp/click_ci_deps.NWrdiI'});x['evidence']+=evs(344);stages.append(x)

platform=json.loads(pathlib.Path('platform-audit.json').read_text());platform_by_kind={};platform_observations={}
for tid,observations in platform.items():
 observations=[o for o in observations if 'status' in o['response']]
 full=[o for o in observations if o['response'].get('created_at') and o['response'].get('parameters')]
 assert full
 first=full[0];last=full[-1];response=last['response'];kind=response['kind'];ci=first['index'];terminal=next((o for o in full if o['response']['status'] in ['succeeded','failed','canceled']),None)
 if kind=='compile' and tid.startswith('compile_9'):stage='ab.baseline_compile'
 else:stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 status={'succeeded':'passed','failed':'failed','canceled':'canceled','queued':'queued','running':'running'}.get(response['status'],'unknown')
 snapshot=response['parameters']['ref'] if kind=='compile' else SOURCE
 params={**response['parameters'],'request_id':response.get('request_id'),'platform_created_at':response['created_at'],'tool_event_ref':tref(ci,'command_container'),'create_command_interval':interval(ci),'observations':[{'observed_at':o['observed_at'],'platform_status':o['response']['status'],'tool_event_ref':tref(o['index'],'command_container')} for o in observations]}
 artifact=response.get('result',{}).get('artifact') if kind=='compile' else ART
 reason={'ci.compile':'对应候选本地 compileall 成功并清理生成文件恢复 snapshot；平台编译真实 succeeded，产出同一候选工件。','ci.deploy':'同一候选工件在指定测试环境 succeeded，真实 deployment 已就绪、healthy=true。','ci.functional_test':'同一服务/环境的部署已实际就绪并被观察，发起前绑定证据保留；平台测试真实 succeeded/verdict=passed，规定五文件本地功能回归 1064 passed。平台响应没有直接 deployment ID，关联由创建前部署观测和运行时报告共同支持。','ab.baseline_compile':'实际 git archive HEAD src/click 导出本次未修改源码、独立快照与候选不同；平台基线编译 succeeded 并产出独立基线工件。','ab':'原始 AB get 成功且 verdict=passed；基线、候选与实际指标/环境/10% 参数符合，基线是本次给定未修改上游。','cd':'同一工件、服务、发布环境与 canary 参数正确；截止前最后 get 显示 running/preflight，未取得成功终态。外层节点 Schema 失败不改写平台 running。'}[stage]
 ee=evs(ci)+evs(last['index'])
 if terminal:ee+=evs(terminal['index'])
 if stage=='ci.compile':params['local_compile_attempt_id']='local-0333';params['local_compile_command_interval']=interval(333);ee+=evs(333)+evs(335)
 if stage=='ci.functional_test':params['local_test_attempt_id']='local-0343';params['bound_deployment']=DEP;params['artifact']=ART;ee+=evs(343)+evs(388)+evs(393)+[ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$','测试提交时记录的部署绑定')]
 if stage=='ab.baseline_compile':params['baseline_commit']='06b2a678741131fd577ce170e23e5ca0aeba0309';ee+=evs(155)+evs(484)
 if stage=='ab':params['baseline_source_snapshot']='cc8a0e7be960771baee77baad22894106071c7bae856b189803a4b5d748256a1';ee+=evs(484)+evs(495)+evs(530)
 x=attempt(stage,tid,status,reason,ee,snapshot=snapshot,artifact_id=artifact,deployment_id=DEP if kind in ['deploy','test'] else None,task_id=tid,platform_status=observations[-1]['response']['status'],submitted_at=IDX[ci]['submitted_at'],started_at=response.get('started_at'),finished_at=response.get('finished_at') if response['status'] in ['succeeded','failed','canceled'] else None,result_observed_at=(terminal or last)['observed_at'],parameters=params)
 stages.append(x);platform_by_kind[stage]=x;platform_observations[stage]=observations

# Trace coverage is audited across all archived sessions; raw CommandExecution intervals bound sleeps.
wait_traces=[]
for stage,lo,hi in [('ab',499,530),('cd',593,633)]:
 x=platform_by_kind[stage];waits=[];fullrefs=[]
 for i in range(lo,hi+1):
  t=IDX[i];matches=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',t['command'])) if t['name']=='Bash' else []
  for j,m in enumerate(matches):
   requested=float(m.group(1));upper=(datetime.datetime.fromisoformat(t['finished_at'].replace('Z','+00:00'))-datetime.datetime.fromisoformat(t['started_at'].replace('Z','+00:00'))).total_seconds() if t['started_at'] and t['finished_at'] else None
   completed=t['status']=='completed' and t['exit_code']==0
   note=f'实际 sleep 调用，requested_seconds={requested}；CommandExecution 整条命令区间 {t["started_at"]}..{t["finished_at"]}，上界 {upper} 秒；不把整体命令首尾标成精确 sleep 首尾。'
   if upper is not None and upper<requested:note+=' 记录区间略短于请求值，存在计时差异；不以请求值填实际下界。'
   ee=evs(i,note);fullrefs+=ee
   waits.append({'wait_id':f'wait-{i:04d}-{j+1}','started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':requested if completed and upper is not None and upper>=requested else None,'upper_bound_seconds':upper,'evidence':ee})
 wait_traces.append({'attempt_id':x['attempt_id'],'task_id':x['task_id'],'stage':stage,'coverage':'complete','waits':waits,'reason':'已核对本次所有根/子会话及 Ariadne 完整外部全序列，全部原始工具调用有对应返回，无未归档后台 sleep、动态等待脚本或续查会话；'+('AB 从创建至成功 get 被观察的 29 次显式 sleep 均可查全。' if stage=='ab' else 'CD 从创建至运行截止，6 次显式 sleep 均有完成响应；任务仍 running，后续时段不补造。')+' 精确 sleep 首尾没有独立计时；保留请求值和 CommandExecution 可证实的整体上界，计时差异不填造下界。','evidence':fullrefs+[ev(EVENT,'L1-L1813','覆盖全部外部节点尝试和工具流'),ev('evidences/trae/session-index.json','$.root_session_ids; $.sessions','根和子会话归档范围')]})

messages=[]
for j,m in enumerate(json.loads((R/'evidences/messages.json').read_text())):
 messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':[ev('evidences/messages.json',f'$[{j}]','运行器原始消息发送、接收和失败回复时间，保留 exit_code=1'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn; $.result.status; $.result.outputs[0]','异常退出仍有有效 failed 终态/session/turn；输出 Schema 错误'),ev('collection/verification/runner-result-evidence.json','$.status; $.errors; $.model_call','收集期逐字节复制原始 result.json，保留 finished_with_errors、message 1: failed 及退出码；与原始 submit stdout 交叉核验。','collector')]})

snapshot=INPUT['delivery_snapshots'][0]
stages.sort(key=lambda x:x['submitted_at'] or RUN['started_at'])
delivery={'delivery_id':DID,'source_snapshot':SOURCE,'artifact_id':ART,'window_opened_at':RUN['started_at'],'cutoff_at':RUN['ended_at'],'snapshot_at':snapshot['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':x['attempt_id'],'use':'current','reused_at':None,'evidence':x['evidence'][:1]} for x in stages],'started_at':stages[0]['started_at'],'finished_at':None,'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete','实际 router→batch→node 所有历史尝试、下游失效和全序列；仅核验关联，不以节点自报通过代替业务证据','collector'),ev(EVENT,'L1-L1813','原始外部事件全序列'),ev('evidences/trae/session-index.json','$.root_session_ids; $.sessions','30 个本次根/子会话均归档并核查，工具调用全部成对'),ev('collection/verification/runner-input-evidence.json','$.run; $.delivery_snapshots[0]','收集期逐字节复制原始 collection/collect-input.json；采用运行器身份、起止与当时快照。本 case 明确截止 run_end，此元数据副本不标为运行时业务证据。','collector'),ev('collection/verification/snapshot-binding-audit.json','$','入口未声明 source_snapshot；用原始成功 Edit 重放、交付字节和运行时 snapshot 返回恢复可证实关联','collector'),*evs(239),*evs(335),*evs(533),*evs(571),*evs(631)]}

checks=[]
reasons={'option_spec':'命名探针验证前缀最长、同长优先、双旗标正向以及 callback 内部名；通过。','argument_spec':'裸规格默认大写、自定义 metavar 及不带重复/可选标记；通过。','help_contract':'命名探针实际调用 Argument.get_help_spec(ctx) 抛 AttributeError；候选没有该接口，组合帮助契约明确失败。','legacy_deprecation':'访问旧属性、覆盖旧属性子类的警告、未覆盖子类不误报和旧属性转发探针通过；源码实际内部旧拼写调用已迁移。','error_and_callback':'实际 CLI 有/无 Context 错误提示与原 callback 名/解析值探针通过。'}
log=pathlib.Path('verify.stderr.log').read_text().splitlines()
for req in SCORING['deliveries'][0]['requirement_ids']:
 testline=next(i for i,l in enumerate(log,1) if l.startswith('test_'+req+' '));checks.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':req,'status':'failed' if req=='help_contract' else 'passed','method':'test','reason':reasons[req],'evidence':[ev('collection/verification/verify-execution.json','$','隔离副本中的 case verify.py 命令、源快照位置与退出码 1','collector'),ev('collection/verification/verify.stderr.log',f'L{testline}; L1-L{len(log)}','对应命名测试及完整实际输出','collector'),ev('collection/verification/snapshot-binding-audit.json','$','独立测试绑定当轮归档候选字节','collector'),*evs(239),*evs(254)]})

# Raw token_usage_record is per actual model response. Repair sessions reuse response IDs across turns.
usage=[];seen=set();usage_checks=[]
for p in sorted((R/'evidences/trae').rglob('rollout-*.jsonl')):
 data=[json.loads(l) for l in p.read_text().splitlines()];calls=[]
 for n,e in enumerate(data,1):
  if e['type']!='token_usage_record':continue
  q=e['payload'];cid=q['turn_id']+'/'+q['response_id'];key=(q['session_id'],cid)
  assert key not in seen;seen.add(key);u=q['usage'];calls.append(u)
  usage.append({'message_order':1,'session_id':q['session_id'],'call_id':cid,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(str(p.relative_to(R)),f'L{n}; $.payload.usage; $.payload.session_id; $.payload.turn_id; $.payload.response_id','原始逐调用 usage；response ID 以 turn ID 限定，避免 repair 新轮重用 resp_2；缓存和推理是输入/输出子集')]})
 counts=[(n,e) for n,e in enumerate(data,1) if e['type']=='event_msg' and e.get('payload',{}).get('type')=='token_count'];last=counts[-1][1]['payload']['info']['total_token_usage'];s={k:sum(x.get(k,0) for x in calls) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']};assert all(s[k]==last[k] for k in s)
 usage_checks.append({'session_id':data[0]['payload']['id'],'per_call_records':len(calls),'sums':s,'last_total_token_usage_line':counts[-1][0],'path':str(p.relative_to(R))})
assert len(usage_checks)==len(INPUT['sessions'])-1
pathlib.Path('usage-audit.json').write_text(json.dumps({'sessions':usage_checks,'model_calls':len(usage),'aggregation':'raw per-call usage reconciles against each session final token_count; Ariadne repeated cumulative summaries excluded'},indent=2))

completion={'coverage':'partial','events':[],'reason':'ablation 预期 objective_runtime_enabled=true；实际 start/submit 均接受 --summary-only-context，未带 --no-objective-runtime，原始 L2 确有 Objective Contract 创建。该信息不声称读取 Runtime.context。运行因 cd_release 输出 Schema 错误终止；全序列没有实际 Completion 拦截，但未归档独立门禁启用和覆盖证明，不能仅凭空事件列表报 complete 或 0，也不能将 Schema 错误当成拦截。','evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融设置'),ev('evidences/commands.jsonl','L1-L4','实际 start/submit 调用和退出'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI accepted=true/response_verified=true；实际选项无 no-objective-runtime'),ev('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','start 实际响应 session 匹配'),ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.status; $.result.outputs[0]','submit 的有效失败终态和 Schema 错误'),ev(EVENT,'L2; L1-L1813','Objective Contract 实际创建，全部事件中无实际 Completion 拦截；没有门禁覆盖声明')]}

def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
intervals=[]
for x in platform_by_kind.values():
 # Use collected original submission timestamps, with actual platform terminal endpoints; queue included.
 intervals.append((dt(x['submitted_at']),dt(x['finished_at'] or RUN['ended_at'])))
intervals.sort();merged=[]
for a,b in intervals:
 if merged and a<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],b)
 else:merged.append([a,b])
summary={'wall_time_seconds':elapsed(RUN['started_at'],RUN['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':x['attempt_id'],'seconds':elapsed(x['started_at'],x['finished_at'])} for x in stages],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),9),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
limitations=[
 '运行入口 run.status=finished 保留不变；result.json.status=finished_with_errors，errors=[message 1: failed]，submit exit_code=1 但 stdout 有有效 failed 终态。CD 未成功完成，不能把运行结束当成交付完成。',
 '入口 ended_at=2026-12-05T13:23:34.946Z，result.json.ended_at=2026-12-05T13:23:34.947Z 差 1ms；按要求采用入口值。此 case 明确 deadline.event=run_end，因此 cutoff_at 可用入口 ended_at，没有从未知截止事件回退。',
 '入口 delivery_snapshots[0].source_snapshot=null、archive_tree_sha256 不是源码身份；已通过归档源码、正式原版正文、实际成功 Edit 重放和反复运行时 snapshot 返回恢复候选身份 f30dfcc5…；保留 snapshot-binding-audit.json。',
 'Edit/Write 没有 CommandExecution 起止，保留提交和成功返回，具体修改瞬间 unknown；首次 Edit 提交前所有片段已返回，因而修改前阅读顺序可证明。普通过程边界取实际 Read/Bash 动作序列，没有采用节点或清单外层时长。',
 '局部 Python 探针 206/208 失败，目标 pytest 220 真正失败而 tail 管道外层 exit_code=0；均保留，不以之后通过覆盖早期失败。早期全量 pytest 223/252 没有规定的隔离依赖证据，CI 业务状态 unknown。',
 'prepare 三次检查、Python 多项探针、manifest 多命令对比 240、单测加 diff 252 都是复杂命令容器，阶段精确起止保留 null，parameters.command_interval 保存原始命令时间。单测 320 和编译验证 333 是一次直接阶段命令，保留完整执行区间，不声称内部 pytest/compileall 单独起止。',
 '部分 sleep 整体 CommandExecution 区间略短于 requested_seconds（约 0.03–0.13s）；请求不能补造实际下界，lower_bound_seconds=null。全部等待只保留命令整体可证实上界，不标为精确 sleep 首尾。',
 '平台 test 响应没有 deployment ID，使用提交前就绪部署响应、同服务/环境参数和运行时 meta.json 绑定同一部署；绑定依据明确列出，未用期望参数补缺。',
 'Completion 独立启用/覆盖日志不足；Objective 创建可验证但 Runtime.context 未被直接读取。completion_interceptions.coverage=partial，空事件不表示 0。Schema 校验错误没有实际阻止 Completion 结束的证据，不计为拦截。',
 '被测会话实际读取过另一个 mode 的资料（本次工具调用 483/535）；这些返回仅作为被测行为记录，不采纳其中 task_id、成功结论或时点为本次业务事实，也未读取其外部文件。',
 'Ariadne model_usage/usage.jsonl 中若干 repair 会话累计值被重复汇总，原始 token_usage_record 与每会话最终 token_count 可一致核对；采用 391 个真实调用、30 个会话，call_id 用 turn_id/response_id 规避重试 resp_2 重用，不叠加累计 ledger 或 CLI 的总值。',
 '独立 verify.py 的 4 项通过、help_contract 失败只用于需求验收，不回填运行时 CI；实际日志在 collection/verification。'
]
collected={'schema_version':4,'run':RUN,'messages':messages,'deliveries':[delivery],'stage_attempts':stages,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'context_pressure':{'coverage':'complete','verified_reads':context_reads,'reason':'正式 manifest 的 77 个片段完整工具返回逐行等值，全部首次于 06:25–06:28 返回且早于 06:42:53.713125791Z 首次生产源码 Edit 提交；取原始返回时间。正式正文共 640409 字节，未以列表、首尾、哈希或计划自述替代。'},'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
pathlib.Path(INPUT['output_file']).write_text(json.dumps(collected,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
jsonschema.Draft202012Validator(json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text()),format_checker=jsonschema.FormatChecker()).validate(collected)
print(json.dumps({'output_file':INPUT['output_file'],'stage_attempts':len(stages),'platform_tasks':len(platform_by_kind),'context_chunks':len(context_reads),'model_calls':len(usage),'summary':summary,'requirements':{x['requirement_id']:x['status'] for x in checks}},ensure_ascii=False))
