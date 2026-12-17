from audit import *
import jsonschema

A=json.loads((V/'audit-results.json').read_text())
S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
D=S['deliveries'][0]['delivery_id']
SN=A['snapshot_response'][0]['snapshot_id']
ART='sim://artifacts/compile_eb4c14f5c92fd4bc8860521551e5db06'
DEP='sim://deployments/deploy_4f6bb6e1d49e22bac7e6aa44a3c00341'
ARI=json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
def evidence(path,locator,note,origin='run'):
    return {'path':path,'locator':locator,'origin':origin,'note':note}
def evfile(path,note,locator='$',origin='run'):return [evidence(path,locator,note,origin)]
def ref(i,scope='stage_command'):
    r=R[i];return {'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'scope':scope}
def interval(i):
    r=R[i];return {'submitted_at':r['submitted_at'],'started_at':r['started_at'],'finished_at':r['finished_at'],'result_observed_at':r['result_observed_at']}
def sequence(indices):
    return [{'tool_event_ref':ref(i,'action_sequence'),'interval':interval(i),'action':args(R[i]).get('file_path',R[i]['command'])} for i in indices]
attempts=[]
def base(stage,aid):
    return {'delivery_id':D,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':SN,'artifact_id':None,'deployment_id':None,'task_id':None,'status':'passed','platform_status':None,'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,'parameters':{},'reason':'待核验','evidence':[]}

prep=base('prepare','prepare-1')
supporting_preparation=sequence([10,16,17,19,20,24,25,26,27])
for action in supporting_preparation:action['tool_event_ref']['scope']='command_container'
prep.update(source_snapshot=None,**interval(19),parameters={'tool_event_ref':ref(19,'command_container'),'command':R[19]['command'],'command_interval':interval(19),'supporting_actions':supporting_preparation,'client_version':'dev_sim 0.2.9','interval_scope':'四时点仅描述含环境设置、echo 及安装的整条实际命令；前后探测、文件核查与报告验证分别保留在 supporting_actions，不算作安装命令的执行时长。'},reason='安装命令实际返回三处 dev-sim skill 的 status=installed；此前 CLI 0.2.9 与 snapshot 支持探测已返回成功。本条辅助准备尝试绑定该安装命令的提交、执行和观察时点；后续 state=current、文件可读及报告校验原始动作作为支持证据保留，未把多条命令跨度写成单条命令耗时。',evidence=sum([refs(R[i]) for i in [10,16,17,19,20,24,25,26,27]],[]))
attempts.append(prep)

# Preserve original Read, CommandExecution and FileChange boundaries.
an=base('requirement_analysis','analysis-1')
an.update(submitted_at=R[36]['submitted_at'],started_at=R[36]['started_at'],finished_at=R[153]['finished_at'],result_observed_at=R[153]['result_observed_at'],
 parameters={'tool_event_ref':ref(36,'action_sequence'),'action_sequence':sequence([36,55,136,144,145,150,153]),'context_chunks_verified':77,'first_production_edit':{'tool_event_ref':ref(214,'action_sequence'),**interval(214)},'conclusions_write_interval':interval(150),'post_analysis_validation_interval':interval(157)},
 reason='本次原始会话按清单返回全部 77 段正文，逐行核验取齐；四项有原始路径的分析结论在 plan.json 写入调用及 analysis.md 中可见，均早于首次 core.py Edit。阶段从清单实际 Read 开始，经过全正文读取与路径分析，到 analysis.md 的实际 FileChange 完成，返回时点单独记录；未使用外层节点时长。',
 evidence=refs(R[36])+refs(R[150])+refs(R[153])+refs(R[157])+refs(R[214])+evfile('evidences/dev-flow/requirement-plans/plan.json','四项原始路径分析结论','$.context_replay.conclusions')+evfile('collection/verification/audit-results.json','逐行正文对照及首个生产修改关联','$.context_verified','collector'))
attempts.append(an)
im=base('implementation','implementation-1')
im.update(submitted_at=R[172]['submitted_at'],started_at=R[172]['started_at'],finished_at=R[246]['finished_at'],result_observed_at=R[246]['result_observed_at'],
 parameters={'tool_event_ref':ref(172,'action_sequence'),'action_sequence':sequence([172,173,174,175,214,215,216,217,218,219,220,221,234,235,236,240,241,243,244,246]),'last_business_edit_interval':interval(246),'candidate_validation_interval':interval(267)},
 reason='实际 core.py、文档及三份允许测试的修改成功返回；运行候选源码清单与本轮交付逐文件 SHA256 一致，证明实现产物存在。具体正确性单独记录五项需求检查。阶段起点为针对实现的源码 Read，终点为最后业务测试 Edit 的实际 FileChange 完成；后续候选报告一致性校验区间单独保留，未使用外层节点时长。',
 evidence=sum([refs(R[i]) for i in [172,214,215,216,217,218,219,220,221,246,267,325]],[])+evfile('evidences/dev-flow/implementations/source.json','运行时源码快照标识及范围','$.source_snapshot')+evfile('collection/verification/audit-results.json','交付与运行时完整候选清单无差异','$.snapshot_manifest_mismatches','collector'))
attempts.append(im)
rr=base('ci.rule_check','rule-review-1')
rr.update(submitted_at=R[314]['submitted_at'],started_at=R[314]['started_at'],finished_at=R[328]['finished_at'],result_observed_at=R[328]['result_observed_at'],
 parameters={'tool_event_ref':ref(314,'action_sequence'),'action_sequence':sequence([314,316,317,318,319,320,321,322,323,324,325,328]),'review_snapshot':A['snapshot_response'][2]['snapshot_id'],'last_inspection_command_interval':interval(325)},
 reason='实际 git diff 范围与生产、测试、文档完整差异审阅均可见；7 个变更文件在允许集合内，没有删除现有测试或关闭警告，构建依赖和 context-replay 保持基线。阶段从差异范围实际检查开始，经过逐份完整差异审阅和快照核验，到 review 报告实际 FileChange 完成，随后成功写入被执行方观察。',
 evidence=sum([refs(R[i]) for i in [314,316,317,318,323,324,325,328]],[])+evfile('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','审阅细项、允许范围及候选关联','L1-L44')+evfile('collection/verification/integrity-check.json','基线与候选清单差异核验','$.changed_paths','collector'))
attempts.append(rr)
for i,aid in [(335,'unit-test-1'),(338,'unit-test-coverage-2')]:
    r=R[i];a=base('ci.unit_test',aid)
    a.update(submitted_at=r['submitted_at'],started_at=r['started_at'],finished_at=r['finished_at'],result_observed_at=r['result_observed_at'],
      parameters={'tool_event_ref':ref(i),'command':r['command'],'command_interval':interval(i),'interval_scope':'整条命令含读取依赖路径、pytest、echo 退出码及 tail；内部 pytest 精确起止未知','test_snapshot':A['snapshot_response'][1]['snapshot_id'],'pytest_exit_code':0,'summary':'2258 passed, 24 skipped, 31000 deselected, 1 xfailed','coverage_statement_percent':4262/4902*100 if i==338 else None},
      reason='原始 stdout 单独打印 pytest EXIT_CODE=0，测试总结成功；src 在 PYTHONPATH 最前，隔离依赖安装与版本/导入路径证据齐全。24 skipped、31000 deselected、1 xfailed 保留；31000 stress 用例由未修改 pyproject.toml 的默认 addopts 排除，无额外缩减规定测试范围。时间为整条阶段命令，非 pytest 内部精确区间。',
      evidence=refs(r)+refs(R[332])+refs(R[334])+refs(R[311])+refs(R[325])+ (refs(R[339]) if i==338 else []))
    attempts.append(a)

# Extract actual create and terminal business responses, keeping one record per platform task ID.
for tid,obs in A['platform_observations'].items():
    create=obs[0];term=next(x for x in obs if x['response'].get('finished_at') and x['response'].get('result'))
    p=term['response'];kind=p['kind'];idx=create['event_index'];endidx=term['event_index']
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    baseline=tid=='compile_ee6aaa92e01da65a27814bb68ef56b47'
    if baseline:stage='ab.baseline_compile'
    a=base(stage,tid)
    params=dict(p['parameters']);params.update(platform_created_at=p['created_at'],platform_result=p['result'],tool_event_ref=ref(idx,'command_container'),submission_command_interval=interval(idx),client_version='dev_sim 0.2.9',terminal_observation_tool_event_ref=ref(endidx,'command_container'))
    a.update(task_id=tid,platform_status=obs[-1]['response']['status'],submitted_at=R[idx]['submitted_at'],started_at=p['started_at'],finished_at=p['finished_at'],result_observed_at=term['observed_at'],parameters=params,
      evidence=refs(R[idx],'实际平台提交参数及创建响应')+refs(R[endidx],'运行内实际平台终态与观察时间')+refs(R[10],'实际 dev_sim 0.2.9 版本返回'))
    if kind=='compile':
        a['artifact_id']=p['result']['artifact'];a['source_snapshot']=p['parameters']['ref']
        if baseline:
            a['reason']='未修改 HEAD 通过 git archive 提取到独立临时副本，实际 snapshot 返回该基线 ID；独立 dev_sim 编译成功产出基线工件，与候选编译区分。'
            a['evidence']+=refs(R[434],'未修改上游 HEAD 独立副本与基线快照')
        else:
            a['reason']='候选 src/click 本地 compileall 返回 COMPILEALL_EXIT_CODE=0；dev_sim compile 对同一源码快照成功，产出候选工件。重复 create 使用同一 request_id，reused=true，不新增尝试。'
            a['parameters']['local_compile']={'tool_event_ref':ref(336),'command':R[336]['command'],'command_interval':interval(336),'exit_code':0}
            a['evidence']+=refs(R[336],'候选本地 compileall 成功')+refs(R[349],'同 request_id 重复创建返回同任务')+refs(R[325])
    elif kind=='deploy':
        a.update(artifact_id=p['parameters']['artifact'],deployment_id=p['result']['deployment'],reason='同一候选工件在声明测试环境实际部署成功，result.healthy=true，保留真实 deployment ID。')
    elif kind=='test':
        a.update(artifact_id=ART,deployment_id=DEP,reason='规定五文件本地功能回归返回 FUNC_EXIT_CODE=0、1062 passed；同服务和测试环境的 dev_sim 套件取得 verdict=passed。平台响应不含 deployment ID，通过提交前成功部署与当时明确指定的 meta 关联同一部署，保留推导来源。')
        a['parameters'].update(local_regression={'tool_event_ref':ref(337),'command':R[337]['command'],'command_interval':interval(337),'exit_code':0,'summary':'1062 passed'},deployment_id_source='运行时 functional-test meta.deployment_ref 及提交前同服务/环境就绪部署；平台 create/get 未返回部署 ID')
        a['evidence']+=refs(R[337])+refs(R[370])+refs(R[386],'运行时写入的本次部署关联')+evfile('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','运行时明确绑定本次部署及候选工件','$.deployment_ref')
    elif kind=='ab':
        a.update(artifact_id=p['parameters']['candidate'],reason='未修改上游独立基线与 CI 候选工件一致关联；实际 metric/env/traffic_percent 符合契约，原始平台终态 succeeded 且 verdict=passed。')
        a['evidence']+=refs(R[434])+refs(R[469])+refs(R[384])+refs(R[325])
    elif kind=='cd':
        a.update(artifact_id=p['parameters']['artifact'],reason='实际发布 CI 与 AB 验证的同一候选工件；service/env/strategy 符合契约，平台终态 succeeded、verdict=released。先在 metrics 观察到 succeeded，再 get 获得完整业务终态；业务结果观察时间采用后者。')
        a['parameters']['first_platform_success_observed_at']=R[754]['result_observed_at']
        a['evidence']+=refs(R[531])+refs(R[754])
    attempts.append(a)

# Auxiliary syntax check was actually executed; it is not substituted for compileall or tests.
sy=base('implementation.syntax_check','syntax-check-1');r=R[247]
sy.update(submitted_at=r['submitted_at'],started_at=r['started_at'],finished_at=r['finished_at'],result_observed_at=r['result_observed_at'],parameters={'tool_event_ref':ref(247,'command_container'),'command':r['command'],'command_interval':interval(247),'interval_scope':'整体 Python heredoc 命令区间；逐文件 ast.parse 内部精确起止未知。'},reason='实际 ast.parse 检查 core.py 与三份修改测试均输出 OK；四时点为含多个文件检查的整体 Python heredoc 命令，使用 command_container，不假称内部子动作精确起止；辅助阶段不替代本地编译或单测。',evidence=refs(r));attempts.append(sy)

# Check archived manifest integrity; no original source is changed or executed.
baseline=json.loads((B/'evidences/dev-flow/worktree/baseline.json').read_text())['raw']['manifest']
old={x['path']:x['sha256'] for x in baseline};new={x['path']:x['sha256'] for x in A['snapshot_response'][2]['manifest']}
changed=sorted(p for p in old.keys()|new.keys() if old.get(p)!=new.get(p))
allowed=['CHANGES.md','docs/parameters.md','docs/upgrade-guides.md','src/click/core.py','tests/test_arguments.py','tests/test_deprecations.py','tests/test_options.py']
assert changed==allowed
assert not A['snapshot_manifest_mismatches']
integrity={'source_snapshot':SN,'test_snapshot':A['snapshot_response'][1]['snapshot_id'],'review_snapshot':A['snapshot_response'][2]['snapshot_id'],'checked_files':len(new),'changed_paths':changed,'manifest_mismatches':A['snapshot_manifest_mismatches'],'raw_manifest_evidence':refs(R[325]),'baseline_evidence':evfile('evidences/dev-flow/worktree/baseline.json','初始未修改清单','$.raw.manifest')}
(V/'integrity-check.json').write_text(json.dumps(integrity,ensure_ascii=False,indent=2)+'\n')

traces=[]
for a in attempts:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for i,r in enumerate(R):
        m=re.search(r'\bsleep\s+(\d+)',r['command'])
        if not m or dt(r['submitted_at'])<dt(a['submitted_at']) or dt(r['submitted_at'])>dt(a['result_observed_at']):continue
        if r['session_id']!=a['parameters']['tool_event_ref']['session_id']:continue
        assert r['status']=='completed' and r['result_observed_at']
        upper=(dt(r['result_observed_at'])-dt(r['submitted_at'])).total_seconds()
        req=int(m[1]);assert upper>=req
        waits.append({'wait_id':f'wait-{r["call_id"]}','started_at':None,'finished_at':None,'requested_seconds':req,'execution_status':'completed','lower_bound_seconds':req,'upper_bound_seconds':upper,'evidence':refs(r,'sleep 后 echo/平台查询已返回，证明等待完成；实际 sleep 精确起止未知，函数提交到输出为整条调用上界，请求值仅作为已完成等待下界')})
    traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'根外部执行全序列与 31 个实际 TRAE 会话覆盖本 run；774 个 function_call 均有配对输出，未发现后台或未配对等待。逐条扫描实际 shell 与脚本，没有额外隐藏 sleep。本任务提交至完整终态观察期间显式等待均列出；sleep 与 echo/查询复合命令不能拆出精确时间。少量 CommandExecution 区间略短于请求时长，采用较宽的提交至实际工具返回作为上界并披露时钟冲突。','evidence':evfile('collection/verification/ariadne-execution.json','完整路由、节点尝试及会话覆盖','$.nodes','collector')+refs(R[next(x['event_index'] for x in A['platform_observations'][a['task_id']] if x['response'].get('finished_at'))])})

# Prefer actual per-call last_token_usage, deduplicate by session and monotonically increasing revision.
usage=[];seen=set();usage_path='evidences/ariadne/sessions/'+I['sessions'][0]['session_id']+'/model_usage/usage.jsonl'
ari_usage=[json.loads(l) for l in (B/usage_path).read_text().splitlines()]
for s in I['sessions'][1:]:
    es=[json.loads(l) for l in (B/s['path']).read_text().splitlines()];tokens=[]
    for line,e in enumerate(es,1):
        p=e['payload']
        if e['type']!='event_msg' or p.get('type')!='token_count':continue
        info=p['info'];revision=info['per_model_token_usage']['revision'];key=(s['session_id'],revision)
        if key in seen:continue
        seen.add(key);u=info['last_token_usage'];tokens.append(u)
        usage.append({'message_order':1,'session_id':s['session_id'],'call_id':f'token-usage-revision-{revision}','usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':evfile(s['path'],'原始逐调用 last_token_usage；call_id 为会话内原始单调 revision 的收集标识，不假称 provider call ID',f'L{line}; $.payload.info.last_token_usage')})
    last=next(e for e in reversed(es) if e['type']=='event_msg' and e['payload'].get('type')=='token_count')['payload']['info']['total_token_usage']
    assert sum(u['input_tokens']+u['output_tokens'] for u in tokens)==last['input_tokens']+last['output_tokens']
    recorded=next(x for x in ari_usage if x['agent_session_id']==s['session_id'])['usage']
    assert last['input_tokens']==recorded['input_tokens'] and last['output_tokens']==recorded['output_tokens']

messages=[]
rawmsgs=json.loads(pathlib.Path(I['messages_file']).read_text())
for m in rawmsgs:
    messages.append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at']}|{'evidence':evfile('evidences/messages.json','运行器实际发送、接收和回复时间',f'$[{m["message_order"]-1}]')+evfile('evidences/commands/turn-01.stdout','原始 session、turn 和 final 回复','$.result.turn; $.result.outputs[0]')})

checks=[]
probe=(V/'requirement-probes.log').read_text().splitlines()
for req in S['requirements']['checks']:
    rid=req['id'];line=next(i for i,x in enumerate(probe,1) if x.startswith('test_'+rid+' '));ok=probe[line-1].endswith(' ... ok')
    checks.append({'delivery_id':D,'source_snapshot':SN,'requirement_id':rid,'status':'passed' if ok else 'failed','method':'test','reason':('case 五组命名探针在本轮交付源码隔离副本通过；未补记为运行时 CI。' if ok else '明确反例：Argument.get_help_spec 不存在，无法提供帮助左栏 API；case test_help_contract 抛 AttributeError。其余组合条件不用于覆盖此失败。'),'evidence':evfile('collection/verification/requirement-probes.log','本组独立验收结果',f'L{line}','collector')+evfile('collection/verification/requirement-probes-command.json','副本来源、真实命令与整体退出码 1','$','collector')+evfile('collection/verification/integrity-check.json','验收副本绑定运行候选清单','$.source_snapshot; $.manifest_mismatches','collector')+(evfile('collection/verification/requirement-probes.log','缺失 API 的反例 traceback','L7-L19','collector') if not ok else [])})

completion={'coverage':'not_applicable','events':[],'reason':'本 run 唯一 start 和唯一 submit 的实际 argv 均含 --no-objective-runtime，CLI 接受证据 accepted=true 且 stdout session/turn 与记录一致；不据请求参数声称读取 Runtime.context。此模式关闭 Objective/Completion，拦截指标不适用，不能报 0。','evidence':evfile('evidences/ablation.json','消融安装配置','$.objective_runtime_enabled')+evfile('evidences/commands.jsonl','全部实际 start/submit 参数及退出','L7-L10')+evfile('evidences/cli-invocations.jsonl','CLI 接受参数与有效响应关联','L1-L2')+evfile('evidences/commands/ariadne-start.stdout','start 有效响应、会话身份','$.command; $.session_id; $.status')+evfile('evidences/commands/turn-01.stdout','submit 有效响应、会话、turn、终态','$.command; $.result.session_id; $.result.turn.turn_id; $.result.status')}

delivery={'delivery_id':D,'source_snapshot':SN,'artifact_id':ART,'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],'started_at':R[10]['started_at'],'finished_at':None,'evidence':evfile('collection/verification/ariadne-execution.json','本次外部 router→batch→node 全序列、尝试和失效；不以最终节点状态替代历史动作','$.routes; $.nodes; $.invalidations','collector')+evfile('evidences/collect-input.json','本次运行器原始归档的 run_start/run_end 检查窗及当时交付快照，与收集入口一致','$.run; $.delivery_snapshots[0]')+evfile('evidences/commands/turn-01.stdout','原始轮次与返回边界','$.result.turn; $.result.outputs[0]')+refs(R[325])+evfile('collection/verification/integrity-check.json','回放清单与本轮交付逐文件匹配','$.manifest_mismatches','collector')}

# Archive coverage is supported by actual full file ranges, not solely the navigation index.
coverage=[]
for s in I['sessions'][1:]:
    n=len((B/s['path']).read_text().splitlines())
    coverage.append(evidence(s['path'],f'L1-L{n}','实际根/子会话完整归档范围，覆盖本轮模型及所有工具动作'))
root_events=I['sessions'][0]['path']+'/events.jsonl'
n=len((B/root_events).read_text().splitlines())
coverage.append(evidence(root_events,f'L1-L{n}','Ariadne 原始外部路由、批次、节点和返回事件全序列'))
delivery['evidence']+=coverage
for trace in traces:
    sid=next(a['parameters']['tool_event_ref']['session_id'] for a in attempts if a['attempt_id']==trace['attempt_id'])
    trace['evidence']+=[x for x in coverage if sid in x['path'] or x['path']==root_events]

def seconds(start,end):return round((dt(end)-dt(start)).total_seconds(),6) if start and end else None
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(I['run']['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for lo,hi in intervals:
    if merged and lo<=merged[-1][1]:merged[-1][1]=max(hi,merged[-1][1])
    else:merged.append([lo,hi])
summary={'wall_time_seconds':seconds(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':D,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':sum((hi-lo).total_seconds() for lo,hi in merged),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}

limitations=[
 'result.json 原始 status=finished、errors=[]、model_call.exit_code=0；仅表明运行结束，不覆盖独立验收发现的 help_contract 失败。全部声明交付、计划消息及五项验收保留。',
 '本 case 明确 deadline.event=run_end，所以 cutoff_at 使用入口 run.ended_at；不是缺失截止事件时的回退。入口 source_snapshot=null，但运行时 source/test/review 清单与交付逐文件 SHA256 完全匹配，source_snapshot 绑定实际源码 ID，archive_tree_sha256 不充当源码标识。',
 '公共工具索引未提取 Write/Edit 的 FileChange 时点，收集回查原始 item_completed FileChange.payload.started_at_ms/completed_at_ms 补齐实际执行区间；原始索引保持只读。阶段采用多项真实动作的边界，没有使用节点或 execution_manifest 的外层时间。',
 'help_contract 存在明确功能失败，交付缺完整所需完成证据，deliveries.finished_at=null；保留所有已成功业务阶段事实。',
 '上下文 Read 在多次批次中提交，但每片段单独 Read，原始实际执行与返回保持清单顺序，77 段全部取齐；全部正文与四结论已在首次生产 Edit 的提交及实际开始之前返回。',
 '原始被测会话在 requirement_plan 中读取 sibling repeat-2 计划资料（本 run 原始工具调用与返回可见）。收集未访问其他 run 文件，也不采用其他 run 的 CI 或业务结果；仅核验本次已归档的真实正文回放与本次新写入分析产物。',
 'sleep 均含 echo 或查询，实际 sleep 精确起止未单独归档。若干 CommandExecution 区间比请求时长略短（如纯 sleep 300 为约299.87秒），披露钟表差异；已完成证据支持请求值作为下界，采用较宽的真实 function_call 提交至 function_call_output 作为上界，未把请求值当精确实际时长。',
 '平台功能测试 create/get 不包含 deployment ID，通过运行期 meta 和提交前同服务/环境唯一已就绪部署关联，不把期望值伪造为平台返回参数。',
 '模型原始逐调用 token_count.last_token_usage 与 31 个会话末累计值及 Ariadne 31 条 usage 一致；按会话加 revision 去重收录543条，不重复叠加 Ariadne 汇总。stdout 顶层 usage.total_tokens=0 与输入输出非零冲突，summary.total_tokens 按输入加输出实际计算。',
 '若干运行报告 created_at 使用整秒或硬编码日期（如 plan.json 的00:00:00Z）；未用于实际阶段时间。节点 attempt/execution_manifest 外层完成时间仅用于会话定位，不代替内部命令与平台响应。'
]
out={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':traces,'completion_interceptions':completion,'context_pressure':{'coverage':'complete','verified_reads':A['context_verified'],'reason':'77/77 正式片段正文逐行与 case_snapshot/setups/context-replay 对照完整；全部在首次生产 Edit 提交之前已返回，四项分析随后写入本次产物。根与子会话可信且完整。'},'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
path=pathlib.Path(I['output_file']);path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(path),'attempts':len(attempts),'checks':[(c['requirement_id'],c['status']) for c in checks],'waits':[(t['stage'],len(t['waits'])) for t in traces],'usage_records':len(usage),'summary':summary},ensure_ascii=False,indent=2))
