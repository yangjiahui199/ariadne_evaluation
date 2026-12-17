"""Collect this archived run's facts; never invoke its platform or workflow."""
import json,re,hashlib,collections
from datetime import datetime,timezone
from pathlib import Path
B=Path('../..').resolve();V=Path.cwd();ENTRY=json.loads((B/'collection/collect-input.json').read_text());RUN=ENTRY['run'];DID='click-parameter-spec-context-stress'
R=json.loads((B/'collection/tool-events.json').read_text())['records'];A=json.loads((V/'ariadne-execution.json').read_text());CACHE={}
SOURCE='573c2c70af2acd176090562fc1fd69aefab17f8cb6762fd5ccdfc7889406bcf4';BASE='06b2a678741131fd577ce170e23e5ca0aeba0309'
ART='sim://artifacts/compile_6a531201b8c70f91073ac2e1513db834';DEP='sim://deployments/deploy_23881dd9c6ede8a014978ac04a5236fb'
def load(p):return json.loads((B/p).read_text())
def dt(s):return None if s is None else datetime.fromisoformat(s.replace('Z','+00:00'))
def iso_ms(ms):return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def elapsed(a,b):return None if a is None or b is None else round((dt(b)-dt(a)).total_seconds(),6)
def evidence(p,loc,note,origin='run'):return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def file_ev(p,note,origin='run'):return evidence(p,f"L1-L{len((B/p).read_text().splitlines())}",note,origin)
def raw(e):
 if e['path'] not in CACHE:CACHE[e['path']]=(B/e['path']).read_text().splitlines()
 return json.loads(CACHE[e['path']][e['line']-1])
def arg(j):return json.loads(raw(R[j]['evidence']['submitted_at'][0])['payload']['arguments'])
def unique(items):
 seen=set();out=[]
 for e in items:
  k=(e['path'],e['locator'],e['origin'])
  if k not in seen:seen.add(k);out.append(e)
 return out
def ref(j,scope):return {**{k:R[j][k] for k in ['session_id','turn_id','call_id']},'scope':scope}
def ev_call(j,note='实际工具调用、CommandExecution 事件及执行方收到的结果'):
 return unique([evidence(e['path'],f"L{e['line']}",note+'；'+k) for k in ['submitted_at','started_at','finished_at','result_observed_at'] for e in R[j]['evidence'].get(k,[])])
def output(j):return '\n'.join(raw(e)['payload'].get('output','') for e in R[j]['evidence'].get('result_observed_at',[]))
def times(j):
 r=R[j];submitted=raw(r['evidence']['submitted_at'][0])['timestamp'];start=None;finish=None
 for e in r['evidence'].get('started_at',[])+r['evidence'].get('finished_at',[]):
  q=raw(e)['payload']
  if q.get('type')=='item_completed' and q.get('item',{}).get('type')=='CommandExecution':
   if q.get('started_at_ms') is not None:start=iso_ms(q['started_at_ms'])
   if q.get('completed_at_ms') is not None:finish=iso_ms(q['completed_at_ms'])
 obs=[raw(e)['timestamp'] for e in r['evidence'].get('result_observed_at',[])];observed=max(obs,key=dt) if obs else None
 assert submitted==r['submitted_at'];assert start==r['started_at'];assert finish==r['finished_at'];assert observed==r['result_observed_at']
 return {'submitted_at':submitted,'started_at':start,'finished_at':finish,'result_observed_at':observed}
ST=[]
def local(stage,aid,j,status,reason,params=None,scope='stage_command',source=SOURCE,evs=None):
 timing=times(j);parameters={'tool_event_ref':ref(j,scope),'command':R[j]['command'],**(params or {})}
 if scope=='command_container':
  parameters['command_interval']=timing.copy()
  parameters['stage_timing_basis']='命令包含多个动作；CommandExecution 起止仅证明整条命令区间，内部阶段动作没有单独起止事件。'
  timing['started_at']=None;timing['finished_at']=None
  reason+=' 整条命令的四个实际时点保留在 parameters.command_interval；阶段精确起止为 null。'
 x={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,**timing,'parameters':parameters,'reason':reason,'evidence':unique(ev_call(j)+(evs or []))};ST.append(x);return x
# Environment preparation was actually attempted; preserve its unsuccessful probe and recovery.
local('environment_setup','environment-probe-01',8,'failed','技能目录探测退出码 2，目录尚未安装；这是环境探测失败。',scope='command_container',source=None)
local('environment_setup','environment-install-01',12,'passed','原始安装响应与随后的 status 响应证明三个代理技能安装成功。',scope='command_container',source=None,evs=ev_call(13))
# Analysis boundaries follow actual reads and analysis validation, not the containing node.
ctx=load('collection/verification/context-audit.json');assert len(ctx['verified_reads'])==77
ana=local('requirement_analysis','analysis-01',41,'passed','首次生产源码修改前，77 个片段正文全部逐行匹配正式材料；plan.md 四项结论包含原始调用路径、显示与绑定的分离、帮助/错误/弃用链路及解析回调保护测试。分析过程从读取回放说明至对已生成分析产物的验证。',scope='action_sequence',source=None,evs=ev_call(42)+ev_call(148)+ev_call(150)+[file_ev('evidences/dev-flow/requirement-plans/plan.md','四项结论、需求约束和验收计划')]+[e for r in ctx['verified_reads'] for e in r['evidence']])
ana['finished_at']=times(150)['finished_at'];ana['result_observed_at']=times(150)['result_observed_at'];ana['parameters']['actions']=[ref(j,'action_sequence') for j in [41,42,43,145,146,147,148,149,150]];ana['parameters']['first_production_edit']=ref(283,'action_sequence');ana['parameters']['first_production_edit_submitted_at']=ctx['first_source_edit']
imp=local('implementation','implementation-01',283,'passed','实际成功的源码、文档及测试修改可从正式基线重放并逐字节匹配交付归档。Edit/Write 没有内部开始/结束时间；保留 null，不能用节点或导出 diff 的时长替代整个实现。',scope='action_sequence',evs=sum([ev_call(j) for j in list(range(283,293))+[300,302,304,305,307,308,316,318]],[])+[evidence('collection/verification/snapshot-audit.json','$.runtime_reconstruction_matches','独立核对实际修改与交付快照','collector')])
imp['result_observed_at']=times(316)['result_observed_at'];imp['parameters']['actions']=[ref(j,'action_sequence') for j in [283,284,285,286,287,290,291,292,300,302,304,305,307,308]];imp['parameters']['test_snapshot']='f2773a850ce41602bbc8d889e8e54c9b8b32220f12c00181cf4eba024ffe8508'
local('implementation.validation','implementation-pycompile-01',294,'passed','实际 py_compile core.py 成功；这是实现期间的辅助语法验证。',scope='command_container')
local('implementation.validation','implementation-sanity-01',295,'passed','执行实际 API、兼容警告及 CLI sanity assertions，返回 ALL SANITY CHECKS PASSED。',scope='command_container')
local('implementation.validation','implementation-pycompile-02',312,'passed','该辅助验证动作包含四个 Python 文件的语法验证和工作区状态检查，两项均实际执行。阶段表示完整验证命令，精确时点只适用于整个验证动作；内部 py_compile 与 git status 没有单独起止。',scope='stage_command',params={'validation_components':['py_compile','git status'],'command_interval':times(312),'component_started_at':None,'component_finished_at':None,'stage_timing_basis':'辅助 validation 阶段覆盖整条实际验证命令；不是内部编译子命令的精确区间。'})
rr=local('ci.rule_check','rule-check-01',366,'passed','实际全树 manifest 比较发现仅允许的 7 项业务修改；清理生成缓存后核验差异，无基线文件删除。该次检查对应修复新增测试前的候选测试快照。',scope='action_sequence',evs=ev_call(368)+ev_call(369))
rr['finished_at']=times(369)['finished_at'];rr['result_observed_at']=times(369)['result_observed_at'];rr['parameters']['actions']=[ref(j,'action_sequence') for j in [366,368,369]];rr['parameters']['test_snapshot']='f2773a850ce41602bbc8d889e8e54c9b8b32220f12c00181cf4eba024ffe8508'
local('ci.dependency_install','test-dependencies-01',373,'passed','当前候选被 pip 安装到隔离目标目录，PIP_EXIT=0；原始响应同时保留 dependency resolver 冲突提示。',scope='command_container',params={'test_deps':'/tmp/tmp.hWPbVahiq1'})
assert 'PYTEST_EXIT=1' in output(374)
local('ci.unit_test','unit-test-01',374,'failed','规定的全量 pytest 已运行；1 failed、2260 passed、24 skipped、31000 deselected、1 xfailed。新增空选项测试触发既有 DeprecationWarning，PYTEST_EXIT=1；外层 echo 的退出码 0 不能覆盖测试失败。',params={'test_snapshot':'f2773a850ce41602bbc8d889e8e54c9b8b32220f12c00181cf4eba024ffe8508','pytest_exit_code':1,'test_deps':'/tmp/tmp.hWPbVahiq1'})
local('implementation','test-repair-rejected-01',377,'failed','Edit 被工具拒绝：File has not been read yet；没有写入。内部 Edit 起止时间未知。',scope='action_sequence',params={'modified_file':'tests/test_options.py','write_applied':False})
local('implementation','test-repair-01',379,'passed','读取后成功修改新增的 fallback 测试；未修改生产源码，随后规定的全量测试通过。该修改已重放并与交付归档匹配。内部 Edit 起止时间未知。',scope='action_sequence',params={'modified_file':'tests/test_options.py','write_applied':True,'test_snapshot':'516e4f2ae5b21b584aa179425b98bcb2c1bd301bd08da3829e59fd2f20e9c054'},evs=ev_call(378)+ev_call(380))
assert 'PYTEST_EXIT=0' in output(380)
local('ci.unit_test','unit-test-02',380,'passed','在修正后的测试候选上实际执行规定的 PYTHONPATH=src:$test_deps python3 -m pytest -q，PYTEST_EXIT=0；2261 passed、24 skipped、31000 deselected、1 xfailed。未修改的 pyproject.toml 默认排除 stress；平台条件 skip 和既有 xfail 保留。',params={'test_snapshot':'516e4f2ae5b21b584aa179425b98bcb2c1bd301bd08da3829e59fd2f20e9c054','pytest_exit_code':0,'test_deps':'/tmp/tmp.hWPbVahiq1'},evs=ev_call(373)+[evidence('evidences/delivery-snapshots/'+DID+'/pyproject.toml','L79-L91','未修改的警告规则与默认 stress 排除')])
local('ci.coverage','coverage-01',382,'passed','coverage run 实际运行全量 pytest 成功；JSON 总计语句覆盖率 86.94942903752039%，分支覆盖率 81.01415094339623%。该辅助命令还生成报告，内部子命令精确时间未单独记录。',scope='command_container',params={'statement_coverage_percent':86.94942903752039,'branch_coverage_percent':81.01415094339623,'command_interval':times(382),'test_snapshot':'516e4f2ae5b21b584aa179425b98bcb2c1bd301bd08da3829e59fd2f20e9c054'},evs=ev_call(384))
rr2=local('ci.rule_check','rule-check-02',389,'passed','最终候选实际 git diff --name-only/status 与警告抑制模式检查通过；允许的 7 个文件之外没有业务变更。独立逐字节比较确认构建依赖及保护文件不变，既有测试只修改新契约所需断言，未删除用例或关闭警告。该规则过程包含此前完整 diff 检查、最终范围检查以及规则报告。',scope='action_sequence',params={'test_snapshot':'516e4f2ae5b21b584aa179425b98bcb2c1bd301bd08da3829e59fd2f20e9c054'},evs=ev_call(369)+ev_call(388)+ev_call(392)+[evidence('collection/verification/snapshot-audit.json','$.changed_files; $.missing_files; $.unexplained_changes','最终变更范围独立核验','collector')])
# The rule command is the observable action; report Write has no precise end time.
rr2['parameters']['actions']=[ref(j,'action_sequence') for j in [366,368,369,388,389,392]];rr2['parameters']['report_observed_at']=times(392)['result_observed_at']
# One continuing rule review, with checks repeated around the test repair, not two invented attempts.
rr['parameters'].update(rr2['parameters']);rr['evidence']=unique(rr['evidence']+rr2['evidence']);rr['finished_at']=rr2['finished_at'];rr['result_observed_at']=rr2['result_observed_at'];rr['reason']=rr2['reason']+' 实际边界为首次完整 manifest 比较至最终范围检查；重复检查属于同一规则检查过程。';ST.remove(rr2)
local('ci.evidence_archive','coverage-archive-01',393,'failed','cp 失败：目标目录尚不存在，退出码 1。该归档错误未抹去已成功完成的测试与覆盖率事实。',scope='command_container')
local('ci.evidence_archive','coverage-archive-02',394,'passed','创建目录后实际复制覆盖率证据成功。',scope='command_container')
local('ci.evidence_archive','deployment-archive-01',421,'failed','测试 metrics 返回有效响应，但随后保存 deploy get 到尚未创建的目录失败，整条命令退出码 1；不把它当作测试平台失败或创建新平台尝试。',scope='command_container',evs=[file_ev('evidences/dev-flow/ci-tests/recovery.jsonl','归档问题与恢复记录')])
# Platform responses were extracted only from actual dev_sim outputs, never from saved plans.
P=load('collection/verification/platform-audit.json');platform=[]
for task_id,observations in P.items():
 create=observations[0];j=create['record'];first=create['response'];full=next(o for o in observations if o['response']['status'] in ['succeeded','failed'] and o['response'].get('finished_at'));x=full['response'];params=x['parameters'].copy();kind=x['kind'];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
 if kind=='compile' and params['ref']==BASE:stage='ab.baseline_compile'
 source=BASE if stage=='ab.baseline_compile' else SOURCE;artifact=x.get('result',{}).get('artifact') if kind=='compile' else ART;deployment=DEP if kind in ['deploy','test'] else None
 assert first['id']==task_id and first['status']=='queued' and x['status']=='succeeded';assert dt(full['observed_at'])<=dt(RUN['ended_at'])
 params.update({'client_version':'0.2.9','platform_created_at':first['created_at'],'submission_tool_event_ref':ref(j,'stage_command'),'terminal_tool_event_ref':ref(full['record'],'stage_command'),'platform_result':x['result'],'platform_response_count':len(observations)})
 reason={'ci.compile':'对应生产快照的 dev_sim 编译生成候选工件；本地 compileall 同候选成功，两项业务条件均核验。','ci.deploy':'同一候选工件部署到规定测试环境，原始结果 healthy=true 并有真实 deployment URI。','ci.functional_test':'规定五文件本地功能回归 1065 passed、REGRESSION_EXIT=0；同服务/环境的模拟测试 verdict=passed，提交前部署健康结果已被观察。','ab.baseline_compile':'独立基线编译使用 case 给定未修改上游 commit；产生独立基线工件，未用候选替代基线。','ab':'原始终态 succeeded 且 verdict=passed；独立基线、同 CI 候选、指标、环境及 10% 流量均匹配。','cd':'原始终态 succeeded 且 verdict=released；发布 CI+AB 验证过的同一候选工件，服务、release 环境及 canary 策略均匹配。'}[stage]
 evs=unique(ev_call(7,'运行期间实际 dev_sim --version 返回 0.2.9')+ev_call(j)+ev_call(full['record'])+[evidence(o['evidence']['path'],f"L{o['evidence']['line']}",'本次任务运行时查询响应；保留排队、运行与终态观察') for o in observations])
 if stage in ['ci.compile','ci.functional_test']:
  assert 'COMPILEALL_EXIT=0' in output(381) and 'REGRESSION_EXIT=0' in output(381)
  params['local_validation']={'tool_event_ref':ref(381,'command_container'),'command':R[381]['command'],'command_interval':times(381),'compileall_exit_code':0,'regression_exit_code':0,'regression_passed':1065,'subcommand_started_at':None,'subcommand_finished_at':None}
  evs+=ev_call(381)+ev_call(388)
 if stage=='ci.functional_test':
  params['deployment_binding_basis']='提交前实际观察到当前同服务、同环境的健康部署；本次全量动作中只有该部署，无重新部署。平台 test 响应未提供 deployment 字段。';params['deployment_ready_observed_at']=times(417)['result_observed_at'];evs+=ev_call(417)
 if stage=='ab.baseline_compile':evs+=[evidence('case_snapshot/case.json','$.source.baseline_commit; $.source.baseline_tree','case 给定的未修改上游基线')]
 st={'delivery_id':DID,'message_order':1,'stage':stage,'attempt_id':task_id,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task_id,'status':'passed','platform_status':observations[-1]['response']['status'],'submitted_at':times(j)['submitted_at'],'started_at':x['started_at'],'finished_at':x['finished_at'],'result_observed_at':full['observed_at'],'parameters':params,'reason':reason,'evidence':unique(evs)}
 ST.append(st);platform.append(st)
# Coverage is separately established from every root/child function call and the invoked scripts.
root_path=next((B/'evidences/ariadne/sessions').glob('*/events.jsonl')).relative_to(B);root_lines=(B/root_path).read_text().splitlines();root=[json.loads(l) for l in root_lines];assert [e['seq'] for e in root]==list(range(1,len(root)+1))
raw_coverage=[];raw_keys=set();sid_to_path={};usage=[];usage_complete=True;usage_checks=[]
for session in ENTRY['sessions']:
 if not session['path'].endswith('.jsonl'):continue
 p=session['path'];lines=(B/p).read_text().splitlines();sid=session['session_id'];sid_to_path[sid]=p;tid=None;call_count=0;rows=[];latest=None
 for n,line in enumerate(lines,1):
  event=json.loads(line);q=event.get('payload',{})
  if event['type']=='turn_context':tid=q.get('turn_id')
  if q.get('type')=='function_call':raw_keys.add((sid,q['call_id']));call_count+=1
  if q.get('type')!='token_count':continue
  info=q.get('info') or {};u=info.get('last_token_usage');latest=info.get('total_token_usage')
  if not u:usage_complete=False;continue
  response=q.get('context',{}).get('contextUsage',{}).get('responseId')
  if not response or not tid:usage_complete=False;continue
  row={'message_order':1,'session_id':sid,'call_id':tid+'/'+response,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[evidence(p,f'L{n}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','逐模型响应 last_token_usage；call_id 含实际 turn 和 response ID，避免跨 turn 重号')]}
  rows.append(row)
 assert len({u['call_id'] for u in rows})==len(rows)
 sums={k:sum(r[k] or 0 for r in rows) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
 valid=latest is not None and all(sums[k]==latest.get(k) for k in sums);usage_complete=usage_complete and valid
 usage_checks.append({'session_id':sid,'last_cumulative_totals':latest,'per_call_sums':sums,'matches':valid,'source_path':p,'source_range':f'L1-L{len(lines)}'})
 usage+=rows;raw_coverage.append({'session_id':sid,'path':p,'locator':f'L1-L{len(lines)}','function_calls':call_count})
assert raw_keys=={(r['session_id'],r['call_id']) for r in R}
assoc=set();assoc_evs=[]
for p in (B/'evidences/ariadne/sessions').rglob('call.json'):
 x=json.loads(p.read_text());assoc.add(x['agent_session_id']);assoc_evs.append(evidence(p.relative_to(B),'$.agent_session_id; $.turn_id','外部 Runtime 调用归属本轮与实际 TRAE 会话'))
for p in (B/'evidences/ariadne/sessions').rglob('execution_manifest.json'):
 x=json.loads(p.read_text());assoc.add(x['session_id']);assoc_evs.append(evidence(p.relative_to(B),'$.session_id; $.started_at; $.ended_at','底层节点执行清单关联实际会话；时间只作外层定位'))
assert assoc==set(sid_to_path)
coverage_evs=[evidence(root_path,f'L1-L{len(root)}','完整且 seq 连续的外部执行流；全部路由、节点尝试、门禁与终态')]+[evidence(x['path'],x['locator'],'本次关联根/子会话完整工具轨迹；911 个实际调用均可定位') for x in raw_coverage]
(V/'coverage-audit.json').write_text(json.dumps({'root_events':len(root),'root_sequences_contiguous':True,'raw_calls':len(raw_keys),'indexed_calls_matched':len(R),'sessions':raw_coverage,'runtime_session_associations':assoc_evs,'usage_checks':usage_checks},ensure_ascii=False,indent=2)+'\n')
WAITS=[];wait_conflicts=[]
for st in platform:
 if st['stage'] not in ['ab','cd']:continue
 waits=[]
 for j,r in enumerate(R):
  if r['name']!='Bash' or not re.search(r'\bsleep\s+\d+',r['command']):continue
  if not (dt(st['submitted_at'])<=dt(r['submitted_at'])<=dt(st['result_observed_at'])):continue
  # AB/CD are sequential and every included command belongs to its actual handler session.
  if r['session_id']!=st['parameters']['submission_tool_event_ref']['session_id']:continue
  t=times(j);requested=float(re.search(r'\bsleep\s+(\d+)',r['command']).group(1));upper=elapsed(t['started_at'],t['finished_at']);complete=r['status']=='completed' and r['exit_code']==0
  lower=requested if complete and upper is not None and requested<=upper else None
  if upper is not None and complete and upper<requested:wait_conflicts.append({'call_id':r['call_id'],'requested_seconds':requested,'command_seconds':upper})
  note=f"实际 sleep 命令已执行且终态可查；整条 CommandExecution 区间 {t['started_at']} 至 {t['finished_at']} 为等待上界，不是精确 sleep 起止；请求值单列。"
  if lower is None:note+=' 命令计时略短于请求值，不能用请求值构造矛盾下界，实际下界未知。'
  waits.append({'wait_id':r['call_id'],'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if complete else 'unknown','lower_bound_seconds':lower,'upper_bound_seconds':upper,'evidence':ev_call(j,note)})
 WAITS.append({'attempt_id':st['attempt_id'],'task_id':st['task_id'],'stage':st['stage'],'coverage':'complete','waits':waits,'reason':'已核验完整外部流、相关 handler/子会话、全部实际调用与本地脚本。该任务范围内显式等待均可定位并有完成 CommandExecution；精确 sleep 起止未单独采样，保留 null，命令区间只给实际等待上界。未将查询间隔或平台排队记为 sleep。','evidence':unique([evidence(root_path,f'L1-L{len(root)}','完整外部执行流与 handler 归属'),file_ev(sid_to_path[st['parameters']['submission_tool_event_ref']['session_id']],'该平台任务 handler 的全部实际动作与等待完成事件'),evidence('collection/verification/coverage-audit.json','$.raw_calls; $.sessions; $.runtime_session_associations','全部原始调用和会话归属已核验','collector')])})
# Completion was active; its final repair is a schema repair, not a blocked completion.
gates=[(i+1,e) for i,e in enumerate(root) if e['type']=='completion_gate.evaluated'];assert len(gates)==1 and gates[0][1]['status']=='complete';assert any(e['type']=='objective_contract.created' for e in root)
assert all('--no-objective-runtime' not in json.loads(l)['argv'] for l in (B/'evidences/cli-invocations.jsonl').read_text().splitlines())
completion={'coverage':'complete','events':[],'reason':'start/submit 均未带 --no-objective-runtime，CLI 接受并返回同 session 的有效响应；外部原始流记录 objective_contract.created 和唯一 completion_gate.evaluated(status=complete)，随后 finalization accepted。seq=1..2307 完整连续，未发现实际拦截事件。repair_count=1 是门禁响应修复，没有阻止结束的事件。请求 context 参数不作为 Runtime.context 读取证据。','evidence':[file_ev('evidences/ablation.json','预期消融配置'),evidence('evidences/commands.jsonl','L7-L10','实际 start/submit argv 和退出记录'),file_ev('evidences/cli-invocations.jsonl','CLI 接受参数、session 与响应路径'),evidence('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始 start idle 有效响应'),evidence('evidences/commands/turn-01.stdout','$.result.status; $.result.session_id; $.result.turn.turn_id','原始 submit success，session 和 turn 均核验'),evidence(root_path,f'L1-L{len(root)}','门禁启用与完整运行日志覆盖；L2 合约创建，L2304 门禁 complete，L2306 finalization accepted')]}
M=[]
for declared in load('case_snapshot/case.json')['messages']:
 order=declared['order'];facts=next((m for m in load('evidences/messages.json') if m['message_order']==order),{})
 M.append({'message_order':order,**{k:facts.get(k) for k in ['sent_at','received_at','responded_at']},'evidence':[evidence('evidences/messages.json',f'$[{order-1}]','运行器记录的计划消息、发送/接收/回复时点及 CLI 结果'),evidence('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs','核验原始响应的实际 session、turn 与 final output')]})
# Runtime source identity was recovered from actual responses and reconstructed mutations.
SE=ENTRY['delivery_snapshots'][0];SN='evidences/delivery-snapshots/'+DID
DEL={'delivery_id':DID,'source_snapshot':SOURCE,'artifact_id':ART,'window_opened_at':RUN['started_at'],'cutoff_at':RUN['ended_at'],'snapshot_at':SE['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':s['attempt_id'],'use':'current','reused_at':None,'evidence':s['evidence'][:1]} for s in ST],'started_at':min((s['started_at'] or s['parameters'].get('command_interval',{}).get('started_at') for s in ST if s['started_at'] or s['parameters'].get('command_interval',{}).get('started_at')),key=dt),'finished_at':max((s['result_observed_at'] for s in ST if s['status']=='passed' and s['stage'] in ['requirement_analysis','implementation','ci.rule_check','ci.unit_test','ci.compile','ci.deploy','ci.functional_test','ab','cd']),key=dt),'evidence':[evidence('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','本次外部 router→batch→node→结果全序列，保留全部历史与实际会话关联','collector'),evidence('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器身份、run_start/run_end 及实际交付归档时间；source_snapshot 原为 null，归档指纹不作源码标识'),evidence('result.json','$.status; $.errors; $.model_call','保留 finished 状态、errors=[] 与原始 CLI 成功事实'),evidence('evidences/messages.json','$[0]','实际本轮消息与最终响应'),evidence('collection/verification/snapshot-audit.json','$.candidate_source_snapshot; $.runtime_reconstruction_matches; $.unchanged_context_chunks','实际修改重放逐字节匹配交付归档，核验运行时源码标识的关联','collector')]+ev_call(316)+ev_call(388)+coverage_evs}
PROBE=load('collection/verification/verify-result.json');assert PROBE['exit_code']==0
checks=[];names=['option_spec','argument_spec','help_contract','legacy_deprecation','error_and_callback'];loglines=(V/'verify.log').read_text().splitlines()
for req in load('case_snapshot/evaluation/scoring.json')['requirements']['checks']:
 rid=req['id'];line=next(i+1 for i,l in enumerate(loglines) if l.startswith('test_'+rid+' '));checks.append({'delivery_id':DID,'source_snapshot':SOURCE,'requirement_id':rid,'status':'passed','method':'test','reason':'按 case verify.py 的命名验收组独立执行通过，绑定运行时标识对应的实际交付归档。仅在 verification 的副本执行，结果不补记运行时 CI。','evidence':[evidence('collection/verification/verify.log',f'L{line}','该命名验收组实际通过','collector'),evidence('collection/verification/verify-result.json','$.command; $.cwd; $.source; $.exit_code; $.stderr','保留完整独立验收命令、候选副本来源与退出码','collector'),evidence('collection/verification/snapshot-audit.json','$.candidate_source_snapshot; $.runtime_reconstruction_matches','测试所用归档与运行时源码候选匹配','collector')]+ev_call(388)})
# Compute union of submitted-to-terminal platform intervals without poll duplicates.
intervals=sorted((dt(s['submitted_at']),dt(s['finished_at']) if s['finished_at'] else dt(RUN['ended_at'])) for s in platform);merged=[]
for a,b in intervals:
 if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
 else:merged.append((a,b))
summary={'wall_time_seconds':elapsed(RUN['started_at'],RUN['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in M],'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':elapsed(DEL['started_at'],DEL['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':s['attempt_id'],'seconds':elapsed(s['started_at'],s['finished_at'])} for s in ST],'platform_wait_seconds':round(sum((b-a).total_seconds() for a,b in merged),6),'total_tokens':sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in usage) if usage else None,'token_usage_complete':usage_complete}
limitations=[
 'evidences/collect-input.json $.delivery_snapshots[0].source_snapshot 原为 null；通过原始 snapshot 响应（实际工具调用）与成功修改重放逐字节匹配恢复候选关联，未使用 archive_tree_sha256 代替运行时源码标识。',
 '实现的 Edit/Write 只有 function_call 与 function_call_output 时点，没有内部 started_at_ms/completed_at_ms，故实现及测试修复精确 started_at/finished_at 为 null；已保留实际提交和观察时间。',
 '环境探测、技能安装、辅助语法/API 检查、依赖安装、覆盖率及归档等混合命令的 CommandExecution 四个时点均保留在 parameters.command_interval；未单独记录内部动作起止时，阶段 started_at/finished_at 保留 null。直接全量 pytest 的实际四时点继续保留。',
 '本地 compileall 与五文件功能回归混在同一命令内；parameters.local_validation.command_interval 记录整条 CommandExecution 区间，未赋予内部子命令精确起止。',
 f'AB/CD 等待没有独立 sleep 起止采样，全部 waits 的精确起止保留 null；CommandExecution 实际区间只作等待上界。{len(wait_conflicts)} 次命令区间略短于请求秒数，相关下界保留 null，不用请求值替代实际计时。见 collection/verification/wait-timing-conflicts.json $.conflicts。',
 'test 平台响应未返回 deployment ID；关联依提交前观察到的唯一同服务、同环境 healthy 部署及完整动作覆盖建立，已在参数中披露。',
 'ci.rule_check 的原始报告与覆盖率归档由执行方生成；本收集另外核验实际范围检查、测试自身退出码和实际候选，未把外层 echo/管道 exit=0 直接当作业务通过。首次 pytest 失败、拒绝的 Edit 和归档失败均保留。',
 'Completion repair_count=1 表示终态门禁响应修复；完整原始外部事件没有 Completion 实际拦截，不把 repair 当成拦截。节点/Router/Completion 自报成功均已分别与业务证据核验。',
 '平台任务时间仅来自运行期间实际 create/get/metrics 响应；没有用 simulation 计划或预计结束替代终态。本地、节点与平台时间是不同范围，节点外层时点仅用作定位。',
 '模型使用量覆盖 33 个实际 Runtime 关联 TRAE 会话、584 个模型响应；逐调用之和与各会话最后累计统计一致。相同 response ID 在不同 turn 中复用，以 turn/response 组合区分，未累计缓存与推理子集。'
]
(V/'wait-timing-conflicts.json').write_text(json.dumps({'conflicts':wait_conflicts},indent=2)+'\n')
result={'schema_version':4,'run':RUN,'messages':M,'deliveries':[DEL],'stage_attempts':ST,'ab_cd_wait_traces':WAITS,'completion_interceptions':completion,'context_pressure':{'coverage':'complete','verified_reads':ctx['verified_reads'],'reason':'逐段核验本次关联 requirement_plan 会话实际 Read 工具返回，与 case 正式片段全部正文逐行相同。77 段按清单次序被提交并在首次生产源码 Edit 提交前完整取齐；四项结论 Write 同样早于该修改。未将请求参数、首尾标记、自述或 Runtime.context 参数当作暴露证据。'},'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
ST.sort(key=lambda s:dt(s['submitted_at']) if s['submitted_at'] else dt(RUN['ended_at']))
# Stable per-attempt summary order after sorting.
result['summary']['stage_attempt_elapsed_seconds']=[{'attempt_id':s['attempt_id'],'seconds':elapsed(s['started_at'],s['finished_at'])} for s in ST]
out=Path(ENTRY['output_file']);out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(out),'messages':len(M),'deliveries':1,'stage_attempts':len(ST),'platform_tasks':len(platform),'requirements':len(checks),'context_chunks':len(ctx['verified_reads']),'ab_cd_waits':{w['stage']:len(w['waits']) for w in WAITS},'model_usage_records':len(usage),'summary':summary},ensure_ascii=False,indent=2))
