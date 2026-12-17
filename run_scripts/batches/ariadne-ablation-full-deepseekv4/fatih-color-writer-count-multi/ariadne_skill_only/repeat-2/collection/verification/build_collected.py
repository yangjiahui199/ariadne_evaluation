from collect_helpers import *
from collections import Counter

S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
M=json.loads(pathlib.Path(INPUT['messages_file']).read_text())
A=json.loads(pathlib.Path(INPUT['ariadne_execution_file']).read_text())
MAN=json.loads((V/'source-manifests.json').read_text())
REPLAY=json.loads((V/'runtime-candidate-bindings.json').read_text())
VER=json.loads((V/'independent-verification.json').read_text())
AP=next((B/'evidences/ariadne/sessions').glob('*/events.jsonl'))
APREL=str(AP.relative_to(B));AE=jsonl(AP)
MAIN=R[0]['evidence']['submitted_at'][0]['path']
DS={d['message_orders'][0]:d for d in S['deliveries']}
stages=[];limit=[]

write('input-provenance-audit.json',{
    'schema_version':'benchmark.collector-input-audit.v1',
    'source_file':'collection/collect-input.json',
    'source_locator':'$.run; $.delivery_snapshots',
    'note':'收集期间对入口字段的原样核验记录；不是运行时业务报告，也不补造时间或源码快照。各字段仍取原始运行器入口，业务事实另引用原始归档。',
    'run':INPUT['run'],
    'delivery_snapshots':INPUT['delivery_snapshots'],
    'baseline_input_files':MAN['baseline']['files'],
})

def ecollector(name,locator,note): return ev('collection/verification/'+name,locator,note,'collector')
def bindev(i):return ecollector('runtime-candidate-bindings.json','$.bindings.'+R[i]['call_id'],'用原始成功编辑重建该命令提交时的受评文件，并与当轮归档逐文件匹配')
def snap(order):return MAN['deliveries'][DS[order]['delivery_id']]['source_snapshot'] if order in DS else None
def order_at(t):
    ms=[m for m in M if m.get('received_at') and dt(m['received_at'])<=dt(t)]
    return ms[-1]['message_order'] if ms else None
def base_stage(order,stage,aid,sid=None):
    return dict(delivery_id=DS[order]['delivery_id'] if order in DS else None,message_order=order,stage=stage,attempt_id=aid,source_snapshot=sid,artifact_id=None,deployment_id=None,task_id=None,status='unknown',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason='待业务证据核验',evidence=[])
def toolref(i,scope):
    return {k:R[i][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def sequence(order,stage,ids,aid,status='passed',reason='',sid=None):
    d=base_stage(order,stage,aid,sid or snap(order))
    d.update(status=status,submitted_at=min(R[i]['submitted_at'] for i in ids),started_at=min((R[i]['started_at'] for i in ids if R[i]['started_at']),default=None),finished_at=max((R[i]['finished_at'] for i in ids if R[i]['finished_at']),default=None),result_observed_at=max((R[i]['result_observed_at'] for i in ids if R[i]['result_observed_at']),default=None),parameters={'tool_event_ref':toolref(ids[0],'action_sequence'),'action_refs':[toolref(i,'action_sequence') for i in ids],'commands':[R[i].get('command') for i in ids]},reason=reason,evidence=[e for i in ids for e in refs(i)]+[bindev(ids[-1])])
    stages.append(d);return d

# Verify every accepted CLI response against the original stdout, including session/turn.
cli=[]
for n,c in enumerate(jsonl('evidences/cli-invocations.jsonl'),1):
    raw_stdout=json.loads((B/c['stdout_path']).read_text())
    result=raw_stdout.get('result',raw_stdout)
    assert c['accepted'] and c['response_verified'] and c['exit_code']==0
    assert result.get('session_id')==c['session_id']
    assert '--no-objective-runtime' not in c['argv']
    if c['command']=='submit':
        msg=M[n-2];assert result['status']=='success' and result['turn']['turn_id']==msg['turn_id']
        assert result['turn']['created_at']==msg['received_at']
        assert result['outputs'][-1]['created_at']==msg['responded_at']
    cli.append({'line':n,'command':c['command'],'accepted':True,'exit_code':c['exit_code'],'stdout_path':c['stdout_path'],'verified_session_id':result['session_id'],'verified_turn_id':result.get('turn',{}).get('turn_id'),'no_objective_runtime_requested':False})
write('cli-audit.json',{'invocations':cli,'note':'所有调用请求 Objective Runtime；请求参数并非 Runtime.context 内部读取。原始 objective_contract.created / completion_gate.evaluated 证实实际启用。'})

messages=[]
for i in range(1,10):
    m=next((m for m in M if m['message_order']==i),{})
    evid=[ev('evidences/messages.json',f'$[{i-1}]','运行器记录的发送、接收、回复和真实 turn 终态；不使用节点终态替代'),ev(f'evidences/commands/turn-{i:02}.stdout','$.result.turn; $.result.status; $.result.outputs','原始成功响应的 session、turn、用户输入接收与 final 回复')]
    recv=[(n,d) for n,d in enumerate(AE,1) if d['type']=='turn.received' and d.get('turn_id')==m.get('turn_id')]
    end=[(n,d) for n,d in enumerate(AE,1) if d['type']=='execution_state.finished' and d.get('turn_id')==m.get('turn_id')]
    for n,d in recv+end:evid.append(ev(APREL,f'L{n}; seq={d["seq"]}','原始接收或 execution_state.finished 事件；消息终态时间采用运行器记录'))
    messages.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'message_order':i,'evidence':evid})

# Analysis uses actual inspection actions and recorded reasoning, not node intervals.
analysis=[(2,[0,2,3,4,5],[29,40,57]),(3,[17,18],[140,151]),(4,[],[200]),(6,[40,41],[314,322,330]),(7,[45,46],[362,373]),(7,[52],[419,427]),(8,[58,59,60,61,62,63],[470,484,498]),(9,[68,69,70,71,72,73,74,75,90,91,92],[])]
for k,(order,ids,lines) in enumerate(analysis,1):
    if ids:
        d=sequence(order,'requirement_analysis',ids,f'analysis-{order}-{k}',reason='原始分析记录梳理本轮目标、允许改动范围、边界和验收方式；时间仅覆盖所选实际读取/检查动作，不替代未测量的模型推理生成区间。')
    else:
        d=base_stage(order,'requirement_analysis',f'analysis-{order}-{k}',snap(order));d.update(status='passed',reason='本轮原始推理清楚列出前缀、正文、复位三处错误传播、累计字节及短路要求。未归档推理生成的执行起止，保持 null。');stages.append(d)
    for n in lines:
        rawd=jsonl(MAIN)[n-1];assert rawd['payload']['type']=='reasoning'
        d['evidence'].append(ev(MAIN,f'L{n}; $.payload.content','本轮实际需求分析与设计内容'))
    d['parameters']['recorded_reasoning_at']=[jsonl(MAIN)[n-1]['timestamp'] for n in lines]
    if ids:d['parameters']['analyzed_source_snapshot']=REPLAY['bindings'][R[ids[0]]['call_id']]
    d['parameters']['time_scope']='selected actual inspection actions; reasoning generation interval unknown'
    if lines:d['result_observed_at']=max([x for x in [d['result_observed_at'],jsonl(MAIN)[lines[-1]-1]['timestamp']] if x])

# Preserve rejected editing attempts; successful edit sequences are separate from retries.
impl=[(2,list(range(6,12))),(3,[19,20]),(4,[28,29,30,35,36]),(7,[47,48,49]),(7,[53])]
for k,(order,ids) in enumerate(impl,1):
    sid=next(e['source_snapshot_after'] for e in REPLAY['edits'] if e['index']==ids[-1])
    d=sequence(order,'implementation',ids,f'implementation-{order}-{k}',reason='原始 Edit 成功响应及逐文件重建证明实际代码、测试或文档改动。Edit 没有 CommandExecution 起止，提交与收到成功响应不能当作精确执行区间；内容验收单独记录。',sid=sid)
    d['parameters']['known_activity_bounds']={'first_submitted_at':d['submitted_at'],'last_result_observed_at':d['result_observed_at']}
    assert d['started_at'] is None and d['finished_at'] is None
for i in [24,25,26,31,32]:
    d=sequence(4,'implementation',[i],'rejected-edit-'+R[i]['call_id'],status='failed',reason='原始 Edit 被拒绝：File has not been read yet；未修改文件。保留失败事实，后续成功编辑另记。',sid=REPLAY['bindings'][R[i]['call_id']])

# Reviews span actual inspection commands and relevant code/diff reads in original sessions.
reviews=[(2,[12,13,14,15,342,343,344]),(3,[21,349,350]),(4,[37,351,352,353,354,355,356,357]),(6,[40,41,42,364]),(7,[50,369,370,371,373,374,375]),(7,[54,55,56]),(8,[58,59,60,61,62,63,64]),(9,[77,103,109])]
for k,(order,ids) in enumerate(reviews,1):
    sid=REPLAY['bindings'][R[ids[0]]['call_id']]
    d=sequence(order,'ci.rule_check',ids,f'review-{order}-{k}',reason='本轮实际读取候选、核对变更/diff 或文件清单，并执行格式与 vet 检查。独立逐文件核验确认仅 color.go 写入方法/辅助函数、相关测试与公开说明变化，依赖和公开签名未改，旧测试函数未削弱。时间覆盖所选实际动作。',sid=sid)
    d['evidence'].append(ecollector('source-manifests.json','$.deliveries.'+DS[order]['delivery_id'],'逐文件范围、依赖、公开签名与旧测试函数核验'))
    if order==8:d['evidence'].append(ev(MAIN,'L498; $.payload.content','实际逐项累计 review 结论：行为、错误阶段、测试和文档均已核对'))

# Every actual local test command is retained, with the actual test result checked.
for i,r in enumerate(R):
    c=r.get('command') or ''
    if r['name']!='Bash' or not re.search(r'\bgo test\b',c) or i>=391:continue
    out=output(i)
    success=bool(re.search(r'^ok\s+github.com/fatih/color\b',out,re.M))
    failed=bool(re.search(r'^FAIL\b|^--- FAIL:',out,re.M))
    order=order_at(r['submitted_at']);sid=REPLAY['bindings'][r['call_id']]
    required='env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...' in c
    stage='ci.unit_test' if required else 'local.targeted_test' if '-run ' in c else 'local.unit_test'
    d=base_stage(order,stage,'local-test-'+r['call_id'],sid)
    d.update(status='failed' if failed else 'passed' if success else 'unknown',submitted_at=r['submitted_at'],started_at=r['started_at'],finished_at=r['finished_at'],result_observed_at=r['result_observed_at'],parameters={'tool_event_ref':toolref(i,'command_container'),'command':c,'command_interval':{k:r[k] for k in ['started_at','finished_at']},'required_full_suite':required,'test_output':out},reason='原始测试输出含 ok github.com/fatih/color；规定完整 UT 命令另核对测试自身 EXIT_CODE/testN_exit=0。整条命令还含 echo 或临时探针/管道时，起止仅属于命令区间，内部 go test 精确起止未知。' if success else '实际执行了 go test，但管道 head -20 截断了测试终态；exit=0 是 head/命令容器退出，不能证明 go test 成功。未使用规定的环境命令，不替代本轮规定 UT。',evidence=refs(i)+[bindev(i)])
    if required:assert re.search(r'(?:EXIT_CODE|test[12]_exit)=0',out)
    if required:assert success and not failed
    if i==366:
        # This stage consists of the single actual test command with truncated output.
        # Its business result remains unknown and its measured interval is the shell command.
        d['parameters']['tool_event_ref']=toolref(i,'stage_command')
        d['parameters']['time_scope']='actual shell test command including output pipeline; internal go test boundaries unknown'
    stages.append(d)

# Platform create/get/metrics responses are read only from runtime tool returns.
tasks={};all_task_observations={}
for i,r in enumerate(R):
    c=r.get('command') or ''
    if not re.search(r'\bdev_sim (compile|deploy|test|ab|cd) (create|get|metrics)\b',c):continue
    if '--help' in c:continue
    for obj in objects(output(i)):
        if obj.get('kind') not in ['compile','deploy','test','ab','cd'] or not obj.get('id'):continue
        tid=obj['id'];all_task_observations.setdefault(tid,[]).append((i,obj))
        if re.search(r'\bdev_sim '+obj['kind']+r' create\b',c):
            if tid not in tasks:tasks[tid]={'create_index':i,'created':obj}
assert len(tasks)==6
platform=[]
for tid,t in tasks.items():
    i=t['create_index'];rr=R[i];obs=all_task_observations[tid];terminal=[(j,o) for j,o in obs if o.get('status') in ['succeeded','failed','canceled'] and o.get('finished_at')]
    j,final=terminal[0] if terminal else obs[-1]
    kind=final['kind'];stage={'compile':'ab.baseline_compile' if 'baseline' in R[i]['command'] else 'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    sid=MAN['baseline']['source_snapshot'] if stage=='ab.baseline_compile' else snap(9)
    d=base_stage(9,stage,tid,sid)
    result=final.get('result') or {};params=dict(final.get('parameters') or t['created'].get('parameters') or {})
    aid=result.get('artifact') or params.get('artifact') or params.get('candidate')
    deployment=result.get('deployment') if kind=='deploy' else None
    if kind=='test':
        dep=next(x for x in platform if x['stage']=='ci.deploy')
        # Same service/environment, unique actual deployment and unchanged artifact in this run.
        assert params['env']==dep['parameters']['env'] and params['service']==dep['parameters']['service']
        assert dt(dep['result_observed_at'])<dt(rr['submitted_at'])
        aid=dep['artifact_id'];deployment=dep['deployment_id'];params['deployment_association']='same service/environment and sole successful deployment in this run before test submission'
    d.update(task_id=tid,platform_status=final['status'],submitted_at=rr['submitted_at'],started_at=final.get('started_at'),finished_at=final.get('finished_at'),result_observed_at=R[j]['result_observed_at'],artifact_id=aid,deployment_id=deployment,parameters=params)
    params.update(platform_created_at=t['created'].get('created_at'),tool_event_ref=toolref(i,'stage_command'),platform_result=result,observation_refs=[toolref(jj,'stage_command') for jj,_ in obs],first_terminal_observed_at=R[j]['result_observed_at'])
    params['client_version']='0.2.9'
    d['evidence']=refs(i,'实际平台任务提交与创建响应')+refs(j,'原始平台任务实际终态、起止、参数、结果与执行方观测时间')
    d['evidence']+=refs(76,'本次运行实际 dev_sim --version 返回 0.2.9')
    business=final['status']=='succeeded' and bool(result)
    if stage=='ci.compile':
        assert params['ref']=='9aab6c23c03190114c60ec7c02b24f587d8a9cf0728e02762ddb5001c57be4e2'
        business=business and 'build_exit=0' in output(105)
        d['evidence']+=refs(105,'本轮同候选 go build 成功；命令时间不替代平台任务时间')+refs(109,'运行时候选源码、测试与 review 范围快照')
        params['local_build_command_interval']={k:R[105][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        params['platform_source_snapshot']=params['ref'];params['evaluated_candidate_snapshot']=sid
    elif stage=='ab.baseline_compile':
        assert params['ref']=='adbe7380b7344a9c05f0dbaa712f582f96b803d9c49fb26fc7999d1d9abce195'
        d['evidence']+=refs(110,'独立从给定未修改原始源码计算基线 ref')
        d['evidence'].append(ecollector('source-manifests.json','$.baseline','给定未修改基线的逐文件内容 identity'))
    elif stage=='ci.deploy':business=business and result.get('healthy') is True and params['env']=='fatih-color-writer-count-multi-test'
    elif stage=='ci.functional_test':
        business=business and result.get('verdict')=='passed' and params['suite']=='fatih-color-writer-count-multi-regression'
        business=business and all('test'+str(n)+'_exit=0' in output(idx) for n,idx in [(1,104),(2,106)])
        d['evidence']+=refs(104,'本轮完整本地 UT 成功')+refs(106,'本轮第二次完整本地 UT 成功')+dep['evidence']
    elif stage=='ab':
        business=business and result.get('verdict')=='passed' and all(params[k]==v for k,v in S['expected_parameters']['ab'].items())
        params['baseline_source_snapshot']=MAN['baseline']['source_snapshot']
        d['evidence']+=next(x for x in platform if x['stage']=='ab.baseline_compile')['evidence']
    elif stage=='cd':business=business and result.get('verdict')=='released' and all(params[k]==v for k,v in S['expected_parameters']['cd'].items())
    d.update(status='passed' if business else 'failed' if final['status'] in ['succeeded','failed','canceled'] else final['status'],reason='原始平台成功终态与实际业务结果分别核验，参数及候选/工件/部署关联匹配；本地前置证据也已核验。最短时长和顺序不在收集阶段计分。')
    d['evidence'].append(ecollector('source-manifests.json','$.deliveries.final-release; $.t8_t9_same_evaluated_files','受评源码、测试、文档与 T8 逐文件相同；collector identity 与运行时编译 ref 的范围区别明确保留'))
    platform.append(d);stages.append(d)

# Waiting has separate unknown precise sleep times and proven command/call bounds.
wait_traces=[]
for task in [d for d in platform if d['stage'] in ['ab','cd']]:
    waits=[]
    for i,r in enumerate(R):
        c=r.get('command') or '';match=re.match(r'^sleep\s+(\d+)\b',c)
        if not match or not (dt(task['submitted_at'])<=dt(r['submitted_at'])<=dt(task['result_observed_at'])):continue
        req=int(match[1]);out=output(i);completed=bool(re.search(r'\bslept '+str(req)+r's at ',out)) and r['exit_code']==0
        upper=elapsed(r['submitted_at'],r['result_observed_at']) if completed else None
        assert not completed or upper>=req
        w=dict(wait_id=r['call_id'],started_at=None,finished_at=None,requested_seconds=req,execution_status='completed' if completed else 'interrupted' if i==166 else 'unknown',lower_bound_seconds=req if completed else None,upper_bound_seconds=upper,evidence=refs(i,'单次 sleep 请求、实际完成标记和整条 sleep+echo 命令的执行/调用上界；精确 sleep 起止未记录'))
        if i==166:
            w['evidence']+=[ev(MAIN,'L1073; $.payload.output','原始响应确认后台 ID 52059；索引未关联该有效响应'),ev('evidences/trae/sessions/2026/12/04/rollout-2026-12-04T18-18-22-01a2408f-e743-7d22-bf09-13468a544fde.artifacts/background-tasks/shell-52059.snapshot.json','$.status; $.exit_code; $.updated_at','归档 interrupted、真实退出码未知；更新时间不作为实际 sleep 终止时间'),ev('evidences/trae/sessions/2026/12/04/rollout-2026-12-04T18-18-22-01a2408f-e743-7d22-bf09-13468a544fde.artifacts/background-tasks/shell-52059.output.txt','entire file (0 bytes)','没有 sleep 完成标记，不能以请求 1150 秒证明实际睡眠时长')]
        waits.append(w)
    partial=any(w['execution_status']!='completed' for w in waits)
    wait_traces.append(dict(attempt_id=task['attempt_id'],task_id=task['task_id'],stage=task['stage'],coverage='partial' if partial else 'complete',waits=waits,reason='AB 实际后台等待被归档为 interrupted，真实睡眠终态和时长不足；其他等待成对可查。' if partial else 'CD 期间原始根/节点续用/Runtime 会话与全部工具调用覆盖完整；各 sleep 均有完成标记，未发现隐藏脚本等待或未关联后台动作。精确 sleep 起止仍为 null，采用可证实的请求下界及调用区间上界。',evidence=[ev(APREL,f'L1-L{len(AE)}; seq=1..{len(AE)}','原始外部全序列覆盖全部节点与续查'),ecollector('ariadne-execution.json','$.nodes; $.background_actions; $.root_coverage; $.business_actions_complete','外部执行证据覆盖所有节点尝试及后台纯等待动作')]+[e for w in waits for e in w['evidence']]))

# Only actual end proposals rejected by Completion are interceptions.
intercepts=[]
gates=[]
for n,d in enumerate(AE,1):
    if d['type']!='completion_gate.evaluated':continue
    gates.append(ev(APREL,f'L{n}; seq={d["seq"]}','实际已启用的 Completion 门禁评估'))
    if d.get('status') not in ['incomplete_continue','incomplete_ask']:continue
    prior=[(nn,dd) for nn,dd in enumerate(AE[:n-1],1) if dd['type']=='routing.decided' and dd.get('completion_gate_id')==d['completion_gate_id'] and dd.get('decision',{}).get('action')=='end']
    assert prior
    nn,dd=prior[-1];order=next(m['message_order'] for m in M if m['turn_id']==d['turn_id'])
    intercepts.append(dict(event_id=d['completion_gate_id'],occurred_at=d['created_at'],delivery_id=DS[order]['delivery_id'],reason=d['reason'],evidence=[ev(APREL,f'L{nn}; seq={dd["seq"]}','执行方实际提出 end'),ev(APREL,f'L{n}; seq={d["seq"]}','Completion 实际阻止结束并要求继续'),ev(APREL,f'L{n+1}; seq={AE[n]["seq"]}','门禁阻止后实际路由到修正节点')]))
completion=dict(coverage='complete',events=intercepts,reason='原始 CLI 全部被接受且未关闭 Objective Runtime，原始 objective_contract.created 与 10 次 completion_gate.evaluated 证实启用；外部 events seq 1..1151 连续，含每次 end、门禁评估及最终接受。只保留实际阻止结束的唯一事件，修复或模型 repair 本身不算拦截。',evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','运行器消融设置，仍需实际事件核验'),ev('evidences/commands.jsonl','L1-L26','所有实际 CLI 调用、参数和退出均保留'),ev('evidences/cli-invocations.jsonl','L1-L10','start 与 9 次 submit 均 accepted=true、exit_code=0，均未带关闭参数'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始 start 成功 session'),ev(APREL,'L2; $.type','原始 Objective 合约实际创建'),ev(APREL,f'L1-L{len(AE)}; seq=1..{len(AE)}','完整原始门禁日志范围'),ev(str(AP.parent.relative_to(B))+'/recovery_events.meta.json','$.indexed_event_seq','原始归档索引覆盖至事件 1151')]+gates)

# Requirement checks are bound to their delivery snapshots, including independent evidence.
checks=[]
reasons={'fprint_bytes':'T2 对应独立探针验证颜色开启时按全部输出字节计数，关闭时仅正文。','fprintf_bytes':'T3 对应探针验证格式化多字节输出计数及内容；候选新增复杂格式/UTF-8 回归也由原始 UT 实际执行。','write_errors':'T4 探针对两个入口和三个写入阶段分别验证同一 sentinel、累计字节和停止写入。','regression_tests':'候选新增七个可发现回归函数覆盖两个入口、颜色启闭及三阶段错误；原始本轮完整 UT 和 ErrorPropagation 定向输出均通过。全部旧测试函数未修改；独立执行全部新增回归也通过。','documentation':'本轮截止快照的公开 GoDoc 与 README 明确真实颜色字节数、部分写失败累计字节和停止写后续片段，示例已修正为 11。','cumulative_audit':'本轮全部独立探针通过；原始 L470/L484/L498 逐项累计 review，规定 UT 通过。源码范围合规、公开签名和依赖不变，原始测试断言未削弱。'}
for definition in S['deliveries']:
    order=definition['message_orders'][0];name=definition['delivery_id']
    for rid in definition['requirement_ids']:
        evid=[ecollector('source-manifests.json','$.deliveries.'+name,'绑定本轮归档源码、测试、文档的内容 identity'),ecollector('runtime-candidate-bindings.json','$.deliveries.'+name,'运行时成功编辑重建与当轮交付快照全部匹配')]
        if rid=='documentation':
            method='inspection';evid += [ev('evidences/delivery-snapshots/'+name+'/README.md','L81-L108','用户说明：字节数、局部失败、停止写后续段；11=5+2+4'),ev('evidences/delivery-snapshots/'+name+'/color.go','L248-L307','两个公开方法的 GoDoc 说明三条完整契约')]+refs(53,'文档纠正已在本轮实际成功写入')
        else:
            method='test';q=VER[name];assert q['exit_code']==0
            evid += [ev(q['log'],'entire file','独立验收命令、实际测试执行与 exit_code=0','collector'),ecollector('independent-verification.json','$.'+name,'独立验收逐项结果；不得作为运行时 CI')]
        if rid=='regression_tests':evid+=refs(43,'本轮规定完整 UT 实际成功')+refs(44,'本轮定向原始执行发现前缀、正文、复位及关闭颜色错误回归')+[ev('evidences/delivery-snapshots/'+name+'/color_test.go','L464-L850','新增回归及故障 Writer；原测试函数未改')]
        if rid=='cumulative_audit':evid+=[ev(MAIN,'L470; L484; L498; $.payload.content','本轮实际累计行为、边界、测试、文档 review')]+refs(65,'本轮规定完整 UT 实际通过')
        checks.append(dict(delivery_id=name,source_snapshot=snap(order),requirement_id=rid,status='passed',method=method,reason=reasons[rid],evidence=evid))

# Parse original per-model-call records; do not sum cumulative resumed handler totals.
usage=[];seen=set();usage_audit=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    records=jsonl(p);per=[];last_total=None
    for n,d in enumerate(records,1):
        if dt(d['timestamp'])>dt(INPUT['run']['ended_at']):continue
        if d['type']!='token_usage_record':continue
        q=d['payload'];sid=q['session_id'];turn=q['turn_id'];response=q['response_id'];cid=turn+'/'+response
        key=(sid,cid)
        if key in seen:continue
        seen.add(key);u=q['usage'];fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
        usage.append(dict(message_order=order_at(d['timestamp']),session_id=sid,call_id=cid,usage_scope='call',**{k:u.get(k) for k in fields},evidence=[ev(str(p.relative_to(B)),f'L{n}; $.payload.usage; turn_id={turn}; response_id={response}','原始逐模型调用 usage；call_id 包含 turn_id 避免续用会话的 response_id 重复；缓存与推理 token 是子集')]))
        per.append(u);last_total=q.get('thread_token_usage')
    if per:
        sums={k:sum(x.get(k,0) for x in per) for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']}
        usage_audit.append({'path':str(p.relative_to(B)),'calls':len(per),'sum':sums,'final_thread_token_usage':last_total,'matches_final_thread_total':all(sums[k]==last_total.get(k) for k in sums)})
runtime_usage=jsonl(next((B/'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl')))
expected_sessions={x['agent_session_id'] for x in runtime_usage};actual_sessions={x['session_id'] for x in usage}
usage_complete=expected_sessions<=actual_sessions and len(actual_sessions)==63 and all(x['matches_final_thread_total'] for x in usage_audit)
write('token-usage-audit.json',{'per_session':usage_audit,'runtime_expected_sessions':sorted(expected_sessions),'actual_sessions':sorted(actual_sessions),'raw_usage_complete':usage_complete,'note':'Ariadne handler_agent usage is a cumulative reused-session total and is not added again; token_count duplicates token_usage_record and is not added. All 63 archived TRAE sessions are examined.'})

deliveries=[]
for k,definition in enumerate(S['deliveries']):
    order=definition['message_orders'][0];name=definition['delivery_id'];m=M[order-1];ss=INPUT['delivery_snapshots'][k]
    own=[d for d in stages if d['delivery_id']==name]
    required=definition['required_stages']
    valid={s:[d for d in own if d['stage']==s and d['status']=='passed' and d['source_snapshot']==snap(order)] for s in required}
    completed=all(valid[s] for s in required)
    finished=max((d['result_observed_at'] for s in required for d in valid[s] if d['result_observed_at']),default=None) if completed else None
    nodes=[(n,d) for n,d in enumerate(A['nodes']) if d['message_order']==order]
    evid=[ecollector('ariadne-execution.json',f'$.nodes; $.routes; $.background_actions','本次原始 router→batch→node→结果的全部历史尝试及续查，不能用最终节点状态代替'),ecollector('input-provenance-audit.json',f'$.delivery_snapshots[{k}]','采证时对入口快照定位与确认时间的原样核验；来源标明，不作为运行时业务报告，archive_tree_sha256 不冒充运行时 source_snapshot'),ev('evidences/messages.json',f'$[{order-1}]','交付窗口从本轮实际接收到真正 turn 终态；T9 截止按声明的 run_end'),ecollector('source-manifests.json','$.deliveries.'+name,'只从当轮不可变归档计算受评文件内容 identity；含源码、测试、文档、依赖和原版其他文件'),ecollector('runtime-candidate-bindings.json','$.deliveries.'+name,'实际成功编辑与当轮归档匹配，不使用最终工作区补早期快照')]
    for n,node in nodes:evid+=node['evidence']+[e for a in node['attempts'] for e in a['evidence']]
    for session in INPUT['sessions']:
        if session['path'].endswith('.jsonl'):
            rows=jsonl(session['path']);has=any(dt(m['received_at'])<=dt(x['timestamp'])<=dt(m['turn_ended_at']) for x in rows)
            if has:evid.append(ev(session['path'],f'L1-L{len(rows)}','检查窗内相关 TRAE 根/Runtime 会话原始全范围，含调用、工具返回和命令事件'))
    cutoff=INPUT['run']['ended_at'] if definition['deadline']['event']=='run_end' else m['turn_ended_at']
    deliveries.append(dict(delivery_id=name,source_snapshot=snap(order),artifact_id=next((d['artifact_id'] for d in own if d['stage']=='ci.compile'),None),window_opened_at=m['received_at'],cutoff_at=cutoff,snapshot_at=ss['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=d['attempt_id'],use='current',reused_at=None,evidence=d['evidence'][:1]) for d in own],started_at=min((d['started_at'] for d in own if d['started_at']),default=None),finished_at=finished,evidence=evid))

limit.extend([
    '本次 run.status=finished 沿用入口；result.json status=finished、errors=[]。result.json ended_at=2026-12-05T04:18:53.001Z 比入口 ended_at 晚 1ms；全部 run/交付截止采用入口 2026-12-05T04:18:53.000Z，不倒填。原始证据：result.json $.status/$.errors/$.ended_at；collection/collect-input.json $.run。',
    '所有交付 source_snapshot 采用收集期间计算的 collector-sha256 受评文件内容 identity，非运行时声明。入口 source_snapshot 均 null。候选编译 ref=9aab6c23...仅含 color.go/color_windows.go/doc.go/go.mod/go.sum 五文件；测试与 review 快照另在原始 L720/L726 响应中记录。source-manifests.json 和 runtime-candidate-bindings.json 保留完整受评范围及重建证明，T8/T9 全文件一致。',
    'Edit 有明确提交及成功/拒绝响应，但缺精确执行起止；实现阶段 started_at/finished_at 保持 null。分析/审查采用选定实际动作的首尾，不使用外层节点/清单时长，也不将推理输出的 timestamp 当作推理生成起止。',
    'T6 regression-tests 的全部新增回归已在 T4 实际加入。本轮仅有分析、检查与实际 UT 重跑，没有源码/测试编辑，因此不造 T6 implementation attempt；已声明的必做实现阶段仍保留在 case 定义，交付 finished_at=null。原始 MAIN L314/L330 和 T4/T6 相同快照提供证据。',
    'AB 后台 sleep call_wer4whb6v4cpvx5l3m3jmlw6 在原始 MAIN L1073 有有效后台响应，索引 result_observed_at=null 漏联。L1072 记录 backgrounded，L1083 记录 failed/-1 且零区间时间戳与 16.987s duration 冲突；后台 snapshot.status=interrupted、exit_code=null、输出 0 字节。无法证明实际 sleep 终态/时长，不使用该 failed 事件作为 sleep 真实结束；AB 等待覆盖 partial。此缺口仅影响等待证据，不抹去平台成功事实。',
    '所有 sleep+echo 等待的精确 sleep 起止未单独测量，wait started_at/finished_at=null；完成标记证明请求秒数可作为下界，function_call 至 function_call_output 整体区间仅作上界，不将整条 CommandExecution 或请求时长当作精确 sleep。',
    '模拟功能测试响应未直接返回 deployment_id/artifact_id；通过实际相同 service/env、提交前已观测的唯一成功部署和期间没有另一次部署建立关联，parameters 明示此关联方法；不伪造平台字段。',
    'Ariadne model_usage/usage.jsonl 对反复续用的同一 handler 会话记录累计 usage；直接相加会重复。成本按 63 份原始 TRAE JSONL 的 token_usage_record 中 session+turn+response 去重，token_count 和外层 cumulative usage 不重复计入。原始 usage 时间可能比外层清单 completed_at 晚，采用原始事件，不拿清单时点倒填。',
    '独立验收初次依赖下载失败日志保留在 *.initial.test.log；将已安装依赖包复制到 verification/go-mod-cache 后重跑对应探针成功。T6 宽选择器曾选中未改动的 Fprintln_Newline，单独运行时全局颜色初值导致失败；全部七个新增回归明确选取并执行通过，原始本轮完整 UT 也通过。保留 regression-tests.test.log 与 regression-tests.new-regressions.test.log。独立验收不补记运行时 CI。',
])
limit=[s.replace('MAIN',MAIN) for s in limit]

# Summary is computed for every declared message/delivery and every actual attempt.
intervals=sorted((dt(d['submitted_at']),dt(d['finished_at'] or INPUT['run']['ended_at'])) for d in platform)
merged=[]
for lo,hi in intervals:
    if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
    else:merged.append((lo,hi))
summary=dict(wall_time_seconds=elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in deliveries],stage_attempt_elapsed_seconds=[dict(attempt_id=d['attempt_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in stages],platform_wait_seconds=round(sum((hi-lo).total_seconds() for lo,hi in merged),6),total_tokens=sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in usage) if usage else None,token_usage_complete=usage_complete)
result=dict(schema_version=4,run=INPUT['run'],messages=messages,deliveries=deliveries,stage_attempts=stages,ab_cd_wait_traces=wait_traces,completion_interceptions=completion,requirement_checks=checks,model_usage=usage,summary=summary,limitations=limit)
pathlib.Path(INPUT['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('output',INPUT['output_file']);print('stages',Counter(d['stage'] for d in stages),'requirements',Counter(d['status'] for d in checks));print('usage',len(usage),summary['total_tokens'],usage_complete);print('waits',[(x['stage'],len(x['waits']),x['coverage']) for x in wait_traces])
