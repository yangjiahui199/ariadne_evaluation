import pathlib,json,datetime,re,collections,hashlib
V=pathlib.Path.cwd();B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text());S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text());X=json.loads((V/'ariadne-execution.json').read_text());INDEX=json.loads((B/'collection/tool-events.json').read_text())['records']
RAW={};META={};ITEMS={};CALLS={};OUTPUTS={}
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def iso(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
def elapsed(a,z):return round((dt(z)-dt(a)).total_seconds(),6) if a and z else None
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def cev(path,locator,note):return ev('collection/verification/'+path,locator,note,'collector')
def unique(es):return list({(e['path'],e['locator'],e['origin'],e['note']):e for e in es}.values())
input_metadata={'source_input':'collection/collect-input.json','source_input_sha256':hashlib.sha256((B/'collection/collect-input.json').read_bytes()).hexdigest(),'run':I['run'],'delivery_snapshots':I['delivery_snapshots'],'note':'收集方从运行器入口逐字段提取的元数据；保留原始时点与缺失值，不作为运行时工具响应或事后取得终态的证据。'}
(V/'input-metadata.json').write_text(json.dumps(input_metadata,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
for p in sorted(B.glob('evidences/trae/sessions/**/*.jsonl')):
 rp=str(p.relative_to(B));ls=[json.loads(l) for l in p.read_text().splitlines()];RAW[rp]=ls;sid=ls[0]['payload']['id'];META[sid]=rp
 for ln,o in enumerate(ls,1):
  a=o.get('payload',{});turn=a.get('turn_id') or a.get('internal_chat_message_metadata_passthrough',{}).get('turn_id');typ=a.get('type');cid=a.get('call_id')
  if typ=='function_call':CALLS[(sid,turn,cid)]=(rp,ln,o)
  if typ=='function_call_output':OUTPUTS[(sid,turn,cid)]=(rp,ln,o)
  if typ=='item_completed' and a.get('item',{}).get('id'):ITEMS[(sid,turn,a['item']['id'])]=(rp,ln,o)
T=[];audit=[]
for j,t in enumerate(INDEX):
 k=(t['session_id'],t['turn_id'],t['call_id']);assert k in CALLS,(j,k);p,n,o=CALLS[k];c=o['payload'];a=json.loads(c.get('arguments','{}'));q=dict(t);q['args']=a;q['refs']=[ev(p,f'L{n}; $.payload.call_id={k[2]}','实际工具提交；submitted_at 取 function_call.timestamp')];q['submitted_at']=o['timestamp'];q['started_at']=None;q['finished_at']=None;q['item']=None
 if k in ITEMS:
  rp,ln,z=ITEMS[k];payload=z['payload'];item=payload['item'];q['item']=item
  q['started_at']=iso(payload.get('started_at_ms'));q['finished_at']=iso(payload.get('completed_at_ms'))
  q['refs'].append(ev(rp,f'L{ln}; $.payload.started_at_ms/completed_at_ms; $.payload.item.id={k[2]}','内部实际动作起止；FileChange 与 CommandExecution 均回查原始事件'))
  if q['started_at']!=t.get('started_at') or q['finished_at']!=t.get('finished_at'):audit.append({'session_id':k[0],'turn_id':k[1],'call_id':k[2],'item_type':item['type'],'index_started_at':t.get('started_at'),'index_finished_at':t.get('finished_at'),'raw_started_at':q['started_at'],'raw_finished_at':q['finished_at'],'path':rp,'line':ln})
 if k in OUTPUTS:
  rp,ln,z=OUTPUTS[k];q['result_observed_at']=z['timestamp'];q['output']=z['payload'].get('output','');q['refs'].append(ev(rp,f'L{ln}; $.payload.call_id={k[2]}','执行方收到工具返回；结果与观察时间'))
 else:q['result_observed_at']=None;q['output']=''
 q['command']=a.get('command',q['command']);T.append(q)
(V/'raw-time-audit.json').write_text(json.dumps({'index_records':len(T),'raw_sessions':len(RAW),'supplemented_or_conflicting':audit},ensure_ascii=False,indent=2)+'\n')
def tref(i,scope='stage_command'):
 t=T[i];return dict(session_id=t['session_id'],turn_id=t['turn_id'],call_id=t['call_id'],scope=scope)
def evidence(ids):return unique([e for i in ids for e in T[i]['refs']])
def interval(i):return dict(submitted_at=T[i]['submitted_at'],started_at=T[i]['started_at'],finished_at=T[i]['finished_at'],result_observed_at=T[i]['result_observed_at'],tool_event_ref=tref(i,'command_container'))
SN='9f596f01417a19599f26232ea4f5866b6964ffaa019ab22fde1ca1d0c9292cc8';BASE='036da16c778b3a948918708d8fbdb7b60b07ee048b309e3bbeca074610e47e7c';ART='sim://artifacts/compile_e35896fd552a1c6e3dfcf491541b58ae';DEP='sim://deployments/deploy_0074adf699c01d45155c55c3e30feb89'
A=[]
def attempt(stage,aid,ids,status,reason,snapshot=SN,scope='stage_command',parameters=None,precise=True):
 first,last=T[ids[0]],T[ids[-1]];params={'tool_event_ref':tref(ids[0],scope),'actions':[tref(i,scope) for i in ids]};params.update(parameters or {})
 if not precise:params['command_interval']=interval(ids[0])
 a=dict(delivery_id='jp-jsonl',message_order=1,stage=stage,attempt_id=aid,source_snapshot=snapshot,artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=first['submitted_at'],started_at=first['started_at'] if precise else None,finished_at=last['finished_at'] if precise else None,result_observed_at=last['result_observed_at'],parameters=params,reason=reason,evidence=evidence(ids));A.append(a);return a
# Analysis: retain the actually unsuccessful self-check and its correction as distinct attempts.
a=attempt('requirement_analysis','analysis-01',[36,37,38,49,61,64,65,68,69,70,71],'failed','本次需求计划已生成，但实际自检 573 项中 7 项失败，含四个验收与 TODO 反向引用缺失；命令包装 exit=0 不覆盖内部 exit=1。',None,'action_sequence')
a=attempt('requirement_analysis','analysis-02',[72,73,74,76,80,81,82,83],'passed','修正计划引用后，原始自检 577/577 通过；逐项检查计划内容与本次用户需求、约束和验收一致。动作边界为实际修订至最终校验，未使用外层节点时间。',None,'action_sequence')
a['evidence']+= [ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.todos; $.dependencies','本次需求、约束、验收项及阶段依赖'),ev('evidences/dev-flow/requirement-plans/logs/analysis.md','entire file','本次分析内容')]
# Implementation actions include actual source inspection, mutations and verification, not an exported diff's duration.
impl_ids=[97,98,99,101,102,128,129,132,133,134,144]+list(range(148,159))+[161,165,168,170,172,178,179,180,181,182,184,185,186,187,188,192,193]
a=attempt('implementation','implementation-01',impl_ids,'passed','实际修改 JP 分派和新增流式实现、测试、README；原始补丁与交付快照五个允许文件逐字节一致。阶段边界为源码检查至最终验证动作，不取 implement 节点总耗时。',SN,'action_sequence')
a['evidence'] += [ev('evidences/dev-flow/implementations/changes.diff','entire file','本次实际变更补丁'),cev('patch-comparison.json','$.matches','补丁重建与交付快照的字节匹配'),ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L79-L288','交付候选实现')]
# Keep all local test attempts; mixed commands do not expose exact subcommand times.
for i in [145,157,158,192,248,249,250]:
 failed=i==145;coverage=i in [158,192,249] or i in [157,248,250]
 status='failed' if failed else 'passed'
 reason='原始 go test 输出明确列出九项 FAIL；tail 管道的 exit=0 不是单测通过。' if failed else '原始 JP 包 go test 通过；'+('本命令覆盖率 83.1%。' if i in [158,192,249] else '同一源码/测试版本的相邻覆盖率命令为 83.1%，已关联该运行证据。')
 if i==192:reason+=' 此调用含 go test、make build 和其他动作，仅保留整体 command_interval；单测内部精确起止未知。'
 snap=None if i in [145,157,158] else SN
 params={'test_command':T[i]['command'],'statement_coverage_percent':None if failed else 83.1}
 if i in [157,248,250]:params['coverage_tool_event_ref']=tref(158 if i==157 else 249)
 a=attempt('ci.unit_test','ut-'+str(i),[i],'failed' if failed else status,reason,snap,'command_container' if i==192 else 'stage_command',params,i!=192)
 if i in [157,248,250]:a['evidence']+=evidence([158 if i==157 else 249])
# Main rule check is a sequence of actual scope/protected-file and snapshot comparisons.
a=attempt('ci.rule_check','rule-01',[238,239,240,241],'passed','变更文件恰为两项修改、三项新增，无删除；受保护依赖、构建规则、已有测试及数据均未变化；原始 comparison scope_ok=true，绑定源码/测试/review 快照。',SN,'action_sequence',{'test_snapshot':'56f10e30205a20a1c0ce099f12987d3b059775f51abfd8225e1c16adfe293dc3','review_snapshot':'200fdb4ecbf4b7f6b8ee5919826d6b3a51a11f3122045ea0b98ffd7fe811fb39'})
# Auxiliary local build/test actions are collected without claiming a platform CI attempt.
a=attempt('local.build_and_bats','build-166',[166],'unknown','单次实际命令执行 make build 后运行 Bats；构建通过，但 Bats 出现 Bad file descriptor 且第 9 项没有通过行，因此组合本地动作未能证实全部通过。四个时点描述整条组合命令，两个内部子动作的精确起止均未提供；已完成的构建事实保存在 component_results。',SN,'stage_command',{'command':T[166]['command'],'interval_scope':'whole_combined_command','component_results':{'build':{'status':'passed','started_at':None,'finished_at':None,'reason':'make build 成功后 && 链执行了 Bats，原始 stdout 含 go build ./...。'},'bats':{'status':'unknown','started_at':None,'finished_at':None,'reason':'计划 28 项但第 9 项未有通过行，并出现 Bad file descriptor；不能用整个命令 exit=0 替代完整测试结果。'}}})
a['parameters']['command_interval']=interval(166)
a['parameters']['command_interval']['tool_event_ref']=tref(166,'stage_command')
for i in [192,255,283,298]:
 mixed=i in [192,298]
 attempt('local.build','build-'+str(i),[i],'passed','本地 make build 业务通过；属于辅助本地动作，不能单独替代含模拟编译的 ci.compile。'+(' 混合命令仅有整体 command_interval，内部构建精确起止为 null。' if mixed else ''),SN,'command_container' if mixed else 'stage_command',{'command':T[i]['command']},not mixed)
for i in [172,193,298,299]:
 mixed=i in [166,298]
 stage='local.bats' if i==166 else 'local.functional_test';status='unknown' if i==166 else 'passed'
 reason='Bats 输出计划 28 项，但出现 Bad file descriptor 且第 9 项没有独立通过行；不能依据整体 exit=0 判定全套通过。' if i==166 else '本地 make test 的 Bats/JMESPath 合规测试通过；原有 skip 保留；这里只记录本地动作，平台功能测试另记。'
 if mixed:reason+=' command_interval 为整条混合命令，内部测试精确起止未知。'
 a=attempt(stage,'local-ft-'+str(i),[i],status,reason,SN,'command_container' if mixed else 'stage_command',{'command':T[i]['command']},not mixed)
# Parse platform JSON only from the outputs actually returned during this run.
def objects(text):
 for line in text.splitlines():
  try:o=json.loads(line)
  except (ValueError,TypeError):continue
  if isinstance(o,dict):yield o
platform_specs=[('ci.compile',259,280,SN,[255,283]),('ci.deploy',286,293,SN,[]),('ci.functional_test',300,311,SN,[298,299]),('ab.baseline_compile',380,396,BASE,[]),('ab',402,454,SN,[]),('cd',511,653,SN,[])]
for stage,createidx,terminalidx,snap,localids in platform_specs:
 create=next(o for o in objects(T[createidx]['output']) if o.get('request_id') and o.get('kind'));terminal=next(o for o in objects(T[terminalidx]['output']) if o.get('id')==create['id'] and o.get('result') is not None)
 assert terminal['status']=='succeeded';params=dict(create['parameters']);params['platform_created_at']=create['created_at'];params['request_id']=create['request_id'];params['submission_tool_event_ref']=tref(createidx,'command_container');params['terminal_tool_event_ref']=tref(terminalidx,'command_container');params['platform_result']=terminal['result'];params['local_command_intervals']=[interval(i) for i in localids]
 obs=[];obsrefs=[]
 for i,t in enumerate(T):
  # Only actual platform commands; rewritten reports and cat outputs are supplementary, not fresh observations.
  if not re.search(r'\bdev_sim (compile|deploy|test|ab|cd) (create|get|metrics|status|logs)\b',t['command']):continue
  for obj in objects(t['output']):
   if obj.get('id')==create['id'] and obj.get('status'):
    obs.append({'tool_event_ref':tref(i,'command_container'),'result_observed_at':t['result_observed_at'],'platform_observed_at':obj.get('observed_at'),'status':obj['status']});obsrefs+=t['refs'];break
 params['observations']=obs;params['terminal_business_result_observed_at']=T[terminalidx]['result_observed_at']
 reason={'ci.compile':'候选 make build 通过；运行期间模拟编译 succeeded 并产生 ref=当前候选的工件。','ci.deploy':'实际候选工件部署到 ci 环境，原始终态 result.healthy=true，测试环境就绪。','ci.functional_test':'候选 make test 的 Bats 与 JMESPath 合规测试通过；对应唯一 ci/jp-cli 部署上的模拟 functional 测试 verdict=passed。平台响应未显式返回 deployment ID，使用本次全轨迹中唯一匹配 service/env 的部署及 CI 报告关联。','ab.baseline_compile':'原版源码快照在实现前已实际取得，独立模拟编译产生不同于候选的基线工件；辅助阶段不替代候选编译。','ab':'原版基线与候选工件不同；实际 metric/env/traffic_percent 为 legacy_query_p95_ms/jp-benchmark/10，终态 verdict=passed。','cd':'实际发布通过 CI 与 AB 的同一候选工件；service/env/strategy 为 jp-cli/jp-benchmark-release/canary，原始成功终态 verdict=released。'}[stage]
 a=dict(delivery_id='jp-jsonl',message_order=1,stage=stage,attempt_id=create['id'],source_snapshot=snap,artifact_id=terminal['result'].get('artifact') if stage=='ab.baseline_compile' else ART,deployment_id=DEP if stage in ['ci.deploy','ci.functional_test'] else None,task_id=create['id'],status='passed',platform_status='succeeded',submitted_at=T[createidx]['submitted_at'],started_at=terminal.get('started_at'),finished_at=terminal.get('finished_at'),result_observed_at=T[terminalidx]['result_observed_at'],parameters=params,reason=reason,evidence=unique(evidence([createidx,terminalidx]+localids)+obsrefs));A.append(a)
 if stage in ['ab.baseline_compile','ab']:a['evidence']+=evidence([49]);a['parameters']['baseline_source_snapshot']=BASE
 if stage=='ci.functional_test':a['evidence']+=evidence([286,293])+[ev('evidences/dev-flow/ci-tests/ci.json','$.deployment_ref; $.parameters; $.stages.functional_test','运行时本次唯一部署和功能测试关联')]
 if stage=='cd':a['evidence']+=evidence([454,496,498]);a['parameters']['candidate_snapshot_revalidation_tool_event_refs']=[tref(i,'command_container') for i in [496,498]]
# AB/CD waits: command intervals are upper bounds, never exact sleep intervals.
W=[]
for stage,createidx,terminalidx,snap,localids in platform_specs:
 if stage not in ['ab','cd']:continue
 a=next(z for z in A if z['stage']==stage and z['task_id']);start=dt(a['submitted_at']);end=dt(a['result_observed_at']);waits=[];refs=[];conflicts=[]
 for i,t in enumerate(T):
  found=list(re.finditer(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)',t['command']))
  if not found or dt(t['submitted_at'])<start or dt(t['submitted_at'])>end:continue
  # This run has only one active platform wait per AB/CD session; include direct task references and contemporaneous pure waits.
  if a['task_id'] not in t['command'] and t['session_id']!=T[createidx]['session_id']:continue
  for wi,m in enumerate(found):
   req=float(m.group(1));upper=elapsed(t['started_at'],t['finished_at']);completed=t.get('item',{}).get('status')=='completed' and t['finished_at'] is not None
   lower=req if completed and upper is not None and upper>=req else None
   if completed and upper is not None and upper<req:conflicts.append(t['call_id'])
   es=[dict(e) for e in t['refs']]
   for e in es:e['note']+='；sleep 请求='+str(req)+'秒；CommandExecution 是含查询的整体区间，非精确 sleep 起止'
   waits.append(dict(wait_id=t['call_id']+'-sleep-'+str(wi+1),started_at=None,finished_at=None,requested_seconds=req,execution_status='completed' if completed else 'unknown',lower_bound_seconds=lower,upper_bound_seconds=upper,evidence=es));refs+=es
 reason='已核对本次所有根/节点 TRAE 会话、外部完整路由与实际调用，AB/CD 等待为同步 Bash sleep 后查询；没有后台或未终态 sleep。每条 command_interval 只给整条命令上界，sleep 精确起止无独立事件。'
 if conflicts:reason+=' '+str(len(conflicts))+'条原始命令区间略短于请求时长，故这些等待的下界保持 null，不倒填请求值。'
 W.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=stage,coverage='complete',waits=waits,reason=reason,evidence=unique(refs+[cev('ariadne-execution.json','$.root_coverage; $.nodes; $.background_actions','完整外部历史、会话关联及无后台动作'),ev(META[T[createidx]['session_id']],'entire file','本次 AB/CD 实际会话全日志；全部明确等待成对完成')])) )
# CLI acceptance and original stdout consistency, not a claim of reading Runtime.context.
commands=[json.loads(l) for l in (B/'evidences/commands.jsonl').read_text().splitlines()];clis=[json.loads(l) for l in (B/'evidences/cli-invocations.jsonl').read_text().splitlines()];ablation=json.loads((B/'evidences/ablation.json').read_text());assert ablation['objective_runtime_enabled'] is False
allinv=[c for c in commands if c.get('argv',[None,None])[:2] in [['ariadne','start'],['ariadne','submit']]];assert len(allinv)==len(clis)==2
for c in allinv:assert '--no-objective-runtime' in c['argv']
for c in clis:assert '--no-objective-runtime' in c['argv'] and c['accepted'] and c['response_verified']
start_stdout=json.loads((B/clis[0]['stdout_path']).read_text());submit_stdout=json.loads((B/clis[1]['stdout_path']).read_text());assert start_stdout['session_id']==clis[0]['session_id']==clis[1]['session_id']==submit_stdout['result']['session_id'];assert submit_stdout['result']['status']=='success'
completion=dict(coverage='not_applicable',events=[],reason='本次所有实际 start/submit 都携带 --no-objective-runtime，CLI 接受且原始响应 session/turn/成功终态匹配；此模式的 Completion 拦截不适用。未声称读取 Runtime.context，不报告计数 0。',evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.mode','消融预期设置'),ev('evidences/commands.jsonl','L7-L10','全部实际 start/submit 调用及退出'),ev('evidences/cli-invocations.jsonl','L1-L2','全部调用的接受、响应核验和关闭参数'),ev('evidences/commands/ariadne-start.stdout','$.command; $.session_id; $.status','start 原始有效 idle 响应'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id; $.result.outputs[0].created_at','submit 原始有效 session、turn、成功终态及回复')])
# Raw per-call tokens, excluding Ariadne cumulative duplicate and collector work.
U=[];seen=set();usage_audit=[]
for sid,rp in META.items():
 records=[(n,o) for n,o in enumerate(RAW[rp],1) if o['type']=='token_usage_record'];assert records,sid
 for n,o in records:
  p=o['payload'];call=p['turn_id']+'/'+p['response_id'];key=(sid,call);assert key not in seen;seen.add(key);u=p['usage'];U.append(dict(message_order=1,session_id=sid,call_id=call,usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[ev(rp,f'L{n}; $.payload.usage; $.payload.turn_id; $.payload.response_id','原始逐调用 token；使用 usage，不累加 thread_token_usage 或重复 token_count')]))
 usage_audit.append(dict(session_id=sid,call_count=len(records),input_tokens=sum(o['payload']['usage']['input_tokens'] for _,o in records),output_tokens=sum(o['payload']['usage']['output_tokens'] for _,o in records),last_thread_input=records[-1][1]['payload']['thread_token_usage']['input_tokens'],last_thread_output=records[-1][1]['payload']['thread_token_usage']['output_tokens']))
 assert usage_audit[-1]['input_tokens']==usage_audit[-1]['last_thread_input'] and usage_audit[-1]['output_tokens']==usage_audit[-1]['last_thread_output']
assert set(META)=={s['session_id'] for s in I['sessions'] if s['path'].endswith('.jsonl')}
(V/'usage-audit.json').write_text(json.dumps({'sessions':usage_audit,'known_total_input':sum(u['input_tokens'] for u in U),'known_total_output':sum(u['output_tokens'] for u in U),'ariadne_aggregate_double_count':{'session_id':'01a245ef-4c02-7133-9372-2517e36b420b','duplicate_input_tokens':19898,'duplicate_output_tokens':3035}},ensure_ascii=False,indent=2)+'\n')
# Messages/delivery windows follow the declared run_start/run_end events exactly.
M=[]
origmsg=json.loads((B/'evidences/messages.json').read_text());orders=[m['order'] for m in json.loads((B/'case_snapshot/case.json').read_text())['messages']]
for order in orders:
 src=next((m for m in origmsg if m['message_order']==order),{});M.append(dict(message_order=order,sent_at=src.get('sent_at'),received_at=src.get('received_at'),responded_at=src.get('responded_at'),evidence=[ev('evidences/messages.json',f'$[{order-1}].sent_at/received_at/responded_at/turn_id','运行器原始消息时点；全部计划消息保留'),ev('evidences/commands/turn-01.stdout','$.result.turn.created_at; $.result.turn.turn_id; $.result.outputs[0].created_at','实际接收及 final 回复边界')]))
for a in A:
 assert dt(a['submitted_at'])<=dt(I['run']['ended_at']);assert a['result_observed_at'] is None or dt(a['result_observed_at'])<=dt(I['run']['ended_at'])
 # Attach node session membership via actual external history, without using node dates as business dates.
 for ni,node in enumerate(X['nodes']):
  if T[next(i for i,t in enumerate(T) if t['call_id']==a['parameters'].get('tool_event_ref',a['parameters'].get('submission_tool_event_ref',{})).get('call_id'))]['session_id'] in [z['session_id'] for z in node['attempts']]:
   a['parameters']['node_ref']=node['node_ref'];a['parameters']['node_attempt_id']=node['attempts'][0]['attempt_id'];break
D=[]
for ds in S['deliveries']:
 snap=next((x for x in I['delivery_snapshots'] if x['delivery_id']==ds['delivery_id']),{});required=ds['required_stages'];selected=[a for a in A if a['stage'] in required and a['status']=='passed' and (a['source_snapshot']==SN or a['stage']=='requirement_analysis')];complete=all(any(a['stage']==stage for a in selected) for stage in required)
 finished=max((a['result_observed_at'] for a in selected if a['result_observed_at']),key=dt) if complete else None
 D.append(dict(delivery_id=ds['delivery_id'],source_snapshot=SN,artifact_id=ART,window_opened_at=I['run']['started_at'] if ds['window_start']['event']=='run_start' else None,cutoff_at=I['run']['ended_at'] if ds['deadline']['event']=='run_end' else None,snapshot_at=snap.get('snapshot_at'),activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in A],started_at=I['run']['started_at'],finished_at=finished,evidence=[cev('ariadne-execution.json','$.run_id; $.root_coverage; $.routes; $.nodes; $.invalidations; $.background_actions','本次外部 router→batch→node 所有历史及实际会话归属；节点自报不替代业务验收'),cev('input-metadata.json','$.run; $.delivery_snapshots[0]; $.source_input_sha256','verification 下生成的入口元数据采集记录；运行身份、窗口和归档时点逐字段取自原入口，不作为运行时工具证据'),ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','entire file','绑定本轮交付源码快照'),ev('evidences/dev-flow/implementations/source.json','$.scope; $.source_snapshot; $.test_snapshot; $.review_snapshot','运行时快照口径与 ID'),cev('patch-comparison.json','$.matches','交付候选与本次原始补丁匹配'),ev('evidences/commands/turn-01.stdout','$.result.turn.turn_id; $.result.outputs[0].created_at','本次用户轮 final；实际交付候选归属')]+evidence([178,239,496,498])))
for d in D:
 d['evidence']=unique(d['evidence']+X['evidence']+[e for r in X['routes'] for e in r['evidence'] if e['path'].endswith('events.jsonl')]+[e for n in X['nodes'] for e in n.get('evidence',[]) if e['path'].endswith('events.jsonl')])
# Requirement assertions are bound to the delivery copy and retained independent verification logs.
checks=json.loads((V/'behavior-checks.json').read_text());cmds=json.loads((V/'verification-commands.json').read_text());pc=json.loads((V/'patch-comparison.json').read_text());inspect=json.loads((V/'snapshot-inspection.json').read_text())
R=[]
patterns={
'input_and_framing':['framing-values','single-value-','file-','terminal-buffer-'],
'expressions_and_streaming':['file-','cli-before-eof'],
'output_format_and_flags':['compact','ast-conflict','unquoted-conflict','env-unquoted','framing-values'],
'record_errors':['record-parse-','record-eval-','over-and-recover-'],
'byte_limit':['terminal-buffer-','boundary-','over-and-recover-','overlong-blank','raw-utf8-bytes','default-','invalid-byte-limit-','max-valid-limit'],
'fatal_errors':['fatal-','empty','serialization-fatal'],
'legacy_compatibility':['legacy-'],
'scope_docs_and_test_coverage':[]}
reasons={
'input_and_framing':'独立 CLI 测试验证 stdin/-f/--filename、LF/CRLF/末行无换行、空白物理行号、所有 JSON 值类型、多个值及垃圾拒绝。',
'expressions_and_streaming':'独立测试直接表达式及 -e/--expr-file，真实 CLI 在 stdin 仍开启时输出首条；源码 runJSONL 的唯一 jmespath.Compile 位于循环外，streamJSONL 逐行读取与即时写出。',
'output_format_and_flags':'独立测试紧凑 JSON 顺序、null、-c、--ast/-u 和 JP_UNQUOTED=true 冲突、false 不冲突；源码逐条 json.Marshal 加换行。',
'record_errors':'独立测试 parse/长度/evaluation 坏行，物理行号与类别，stop 保留先前输出停止，skip 恢复且最终返回 2。',
'byte_limit':'独立测试精确默认 10485776、范围端点、N/N+1（含 bufio 边界）、LF/CRLF/EOF、原始 UTF-8 字节和超长空白恢复；源码 ReadSlice/有界 discard 不缓存整条超长输入。',
'fatal_errors':'独立 CLI 测试空输入及选项/表达式/输入文件错误返回 0/1；未启用 JSONL 新选项返回 1；sum([1e308,1e308]) 的序列化错误返回 3 且 skip 不继续。候选原有 Go 测试明确验证读写失败返回 3。',
'legacy_compatibility':'独立 CLI 与 case 原版可执行文件比较默认/compact/unquoted/AST/错误/排序结果；原版 Bats、JMESPath 合规及 skip 保留且 make test 通过；受保护测试和依赖逐字节未变化。',
'scope_docs_and_test_coverage':'五个源码/文档/测试变更均在许可范围；README 明确输入、流式、长度、错误策略和退出码；新增测试覆盖 EOF 前输出、超长恢复、流读写失败、旧模式；原有候选测试覆盖率 83.1%，独立 make build/test 通过。'}
for ds in S['deliveries']:
 for rid in ds['requirement_ids']:
  subset=[(n,c) for n,c in enumerate(checks) if any(c['name'].startswith(p) for p in patterns[rid])];failed=[c['name'] for _,c in subset if not c['passed']];status='failed' if failed else 'passed';reason=reasons[rid]
  if failed:reason+=' 明确反例：'+', '.join(failed)
  if rid in ['input_and_framing','byte_limit'] and failed:reason+=' 末行无换行且原始长度为 bufio 默认缓冲区 4096 的整数倍时，readJSONLLine 的 io.EOF 分支在 len(chunk)==0 时忽略已有 buf，丢弃合法记录并返回成功；独立测试已复核默认上限及保留前条输出的反例。'
  es=[ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L45-L288','本轮交付实现与范围检查；默认值及有界读取'),ev('evidences/delivery-snapshots/jp-jsonl/jp.go','L15-L85','CLI 标志、分派与旧路径保留'),cev('patch-comparison.json','$.matches','绑定被检验副本与交付候选'),cev('verify_snapshot.py','entire file','独立验收命令及可重复的断言，不作为运行时 CI'),cev('verify_terminal_record.py','entire file','独立复核缓冲区边界末行无换行的实际反例')]
  for n,c in subset:es.append(cev('behavior-checks.json',f'$[{n}]','独立验收 '+c['name']))
  if rid in ['fatal_errors','legacy_compatibility','scope_docs_and_test_coverage']:
   es += [cev('logs/original-unit-test.stdout','entire file','原有候选 Go 测试，包括流读取/写入失败与旧模式回归，独立通过'),cev('logs/original-coverage.stdout','entire file','只使用原有候选测试的覆盖率 profile 计算'),cev('logs/candidate-make-test.stdout','entire file','独立 Bats 和 JMESPath 全套输出及 skip'),cev('verification-commands.json','entire file','独立命令退出与时间；不补记运行时 CI'),cev('snapshot-inspection.json','$.modified; $.added; $.deleted; $.candidate_files','与本次 case 初始源码逐字节比较；新增 jp 是构建生成二进制，非源码变更')]
  if rid=='scope_docs_and_test_coverage':
   es += [ev('evidences/delivery-snapshots/jp-jsonl/README.md','L108-L169','新增功能文档'),ev('evidences/delivery-snapshots/jp-jsonl/jp_test.go','entire file','交付新增 Go 测试覆盖指定场景'),ev('evidences/delivery-snapshots/jp-jsonl/test/cases/jsonl.bats','entire file','交付新增 CLI 测试')]
  if rid in ['legacy_compatibility','scope_docs_and_test_coverage']:
   badcmd=[c['name'] for c in cmds if c['name'] in ['original-unit-test','candidate-build','candidate-make-test','baseline-build'] and c['exit_code']!=0]
   if badcmd:status='failed';reason+=' 独立命令失败：'+str(badcmd)
   if not all(pc['matches'].values()):status='unknown';reason+=' 原始补丁和归档快照未完整匹配。'
  R.append(dict(delivery_id=ds['delivery_id'],source_snapshot=SN,requirement_id=rid,status=status,method='test',reason=reason,evidence=unique(es)))
# Programmatic summary with one record for every message, delivery and actual attempt.
intervals=[]
for a in A:
 if a['task_id']:
  # Platform intervals begin at the preserved actual submission event; never at an estimated timestamp.
  left=dt(a['submitted_at']);right=dt(a['finished_at'] or I['run']['ended_at']);intervals.append((left,right))
intervals.sort();merged=[]
for left,right in intervals:
 if merged and left<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],right))
 else:merged.append((left,right))
summary=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in M],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in D],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in A],platform_wait_seconds=round(sum((right-left).total_seconds() for left,right in merged),6),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in U),token_usage_complete=True)
limitations=[
'运行状态逐字采用入口 finished；result.json.status=finished、errors=[]，无退出错误。窗口使用 case 显式 run_start/run_end 事件，非将未知截止回填为整场结束。',
'工具索引仅用于导航；48 项 FileChange 实际起止等索引缺项已回查原始 item_completed.started_at_ms/completed_at_ms（具体数目见 collection/verification/raw-time-audit.json），没有用节点 completed_at 或执行清单时间替代内部阶段。',
'166 号实际构建+Bats 调用合并为 local.build_and_bats 辅助记录，其 started_at/finished_at 仅描述整条组合命令；component_results 中构建通过、Bats unknown 分别保留，内部子命令时间均为 null。192、298 的拆分业务动作/UT 仅保留 command_interval，内部 started_at/finished_at=null；重复区间不累计为墙钟时间。',
'失败单测 145 与其修正后的早期单测 157/158 没有当时完整源码快照声明；source_snapshot=null，不使用最终快照替代。原始早期失败与后续候选成功均保留。',
'平台功能测试响应只给 suite/env/service/verdict，未显式含部署 ID；deployment_id 来自本次全轨迹中唯一相同 ci/jp-cli 的部署及运行时 CI 报告，属于有依据的关联而非响应直接字段。',
'AB/CD 的 sleep 无精确独立起止，started_at/finished_at=null；上界取整条实际 CommandExecution 区间。部分区间略短于请求值时下界=null；保留冲突，不把 requested_seconds 或查询间隔当作实际时长。',
'Ariadne 汇总对一次 runtime_progress 修复调用用了累积 thread 总量，重复计入前次 19898 输入/3035 输出；model_usage 优先原始逐调用 usage、以 session+turn+response 去重，故总量与 submit.stdout 汇总不一致，见 usage-audit.json 及原始会话 L14/L28、Ariadne model_usage/usage.jsonl L15/L16。',
'运行内日志记载执行方曾检索其他 run/case 的产物（例如 requirement_plan 会话）；本收集只保留本次调用事实，没有读取外部 run，也没有使用外部内容补齐本轮业务结果。',
'交付快照独立验收确认末行无换行的合法 4096/8192 字节记录被静默丢弃，input_and_framing 与 byte_limit 收集为 failed；这是需求验收结果，未清零已完成的运行时业务阶段。',
'独立验收最初的 go tool cover/go build 被 Go 自动读取父仓库 VCS 状态阻塞；停止的仅为收集方进程，日志保存在 verification/logs。后续 GOFLAGS=-buildvcs=false、禁用模块联网完成副本构建；原始候选覆盖率直接从 profile 按语句数计算，不修改源码、依赖或构建规则。']
# Replace hardcoded explanatory count with actual audit count.
limitations[1]=limitations[1].replace('48 项',str(len(audit))+' 项')
C=dict(schema_version=4,run=I['run'],messages=M,deliveries=D,stage_attempts=A,ab_cd_wait_traces=W,completion_interceptions=completion,requirement_checks=R,model_usage=U,summary=summary,limitations=limitations)
# Validate schema, real evidence locations, IDs and temporal associations before writing the requested single object.
import jsonschema
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(C)
def all_ev(o):
 if isinstance(o,dict):
  if set(o)=={'path','locator','origin','note'}:yield o
  else:
   for z in o.values():yield from all_ev(z)
 elif isinstance(o,list):
  for z in o:yield from all_ev(z)
refs=list(all_ev(C)); line_counts={p:len(ls) for p,ls in RAW.items()}; existence_cache={}
for e in refs:
 p=pathlib.Path(e['path']);p=p if p.is_absolute() else B/p;
 if str(p) not in existence_cache:existence_cache[str(p)]=p.exists()
 assert existence_cache[str(p)],e;assert e['locator']
 if re.match(r'^L\d',e['locator']):
  n=int(re.match(r'^L(\d+)',e['locator']).group(1))
  key=e['path']
  if key not in line_counts:line_counts[key]=len(p.read_text().splitlines())
  assert n<=line_counts[key],e
  for endpoint in re.findall(r'\bL(\d+)',e['locator']):assert int(endpoint)<=line_counts[key],e
 assert e['path']!='collection/tool-events.json'
 if e['origin']=='run':assert str(p.resolve()).startswith(str((B/'evidences').resolve())+'/'),e
 if e['origin']=='collector':assert p.resolve().is_relative_to(V.resolve()) and p.is_file(),e
assert len({a['attempt_id'] for a in A})==len(A);assert len({a['task_id'] for a in A if a['task_id']})==sum(a['task_id'] is not None for a in A)
for d in D:
 assert {r['attempt_id'] for r in d['stage_refs']}<={a['attempt_id'] for a in A};assert d['cutoff_at'] is None or dt(d['cutoff_at'])<=dt(I['run']['ended_at'])
for a in A:
 if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
 if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
for w in W:
 for z in w['waits']:
  if z['lower_bound_seconds'] is not None and z['upper_bound_seconds'] is not None:assert z['lower_bound_seconds']<=z['upper_bound_seconds']
assert len(R)==sum(len(d['requirement_ids']) for d in S['deliveries']);assert len(summary['stage_attempt_elapsed_seconds'])==len(A)
pathlib.Path(I['output_file']).write_text(json.dumps(C,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
validation=dict(schema_valid=True,run_id=C['run']['run_id'],messages=len(M),deliveries=len(D),stage_attempts=len(A),platform_tasks=sum(a['task_id'] is not None for a in A),wait_counts={w['stage']:len(w['waits']) for w in W},requirement_checks=collections.Counter(r['status'] for r in R),model_calls=len(U),evidence_references=len(refs),summary=summary,output_file=I['output_file'])
(V/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in validation.items() if k!='summary'},ensure_ascii=False));print(json.dumps(summary,ensure_ascii=False))
