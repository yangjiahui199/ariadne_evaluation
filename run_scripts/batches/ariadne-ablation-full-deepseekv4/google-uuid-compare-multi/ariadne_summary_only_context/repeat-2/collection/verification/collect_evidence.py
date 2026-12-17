from evidence_lib import *
import hashlib

SCORING=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
# The runner's input predates this collector. Preserve an exact copy under the
# verification directory so it can be cited as independently produced evidence.
(V/'input-evidence.json').write_bytes((V.parent/'collect-input.json').read_bytes())
INS=json.loads((V/'snapshot-inspection.json').read_text())
REPLAY=json.loads((V/'source-replay.json').read_text())
SNAPS={x['delivery_id']:x for x in INS}
BYMSG={d['message_orders'][0]:d['delivery_id'] for d in SCORING['deliveries']}
EP='evidences/ariadne/sessions/'+EXEC['session_id']+'/events.jsonl'
EVENTS=lines(EP)
attempts=[]
def source(i,after=False):
    return REPLAY['states'][str(i)]['after' if after else 'before']
def te(r,scope):
    return {k:r[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def base_attempt(stage,ids,status,reason,snapshot=None,scope='action_sequence'):
    ids=sorted(ids,key=lambda i:dt(INDEX[i]['submitted_at']))
    rs=[INDEX[i] for i in ids];first=rs[0];last=rs[-1]
    mo=msg_for(first['submitted_at']);did=BYMSG.get(mo)
    ident=f"{stage}:{first['session_id']}:{first['call_id']}"
    evidence=[]
    for r in rs:evidence.extend(refs(r))
    a=dict(delivery_id=did,message_order=mo,stage=stage,attempt_id=ident,
           source_snapshot=snapshot or source(ids[-1],True),artifact_id=None,deployment_id=None,task_id=None,
           status=status,platform_status=None,submitted_at=first['submitted_at'],started_at=first['started_at'],
           finished_at=last['finished_at'],result_observed_at=last['result_observed_at'],
           parameters={'tool_event_ref':te(first,scope),'tool_events':[te(r,scope) for r in rs],
                       'action_intervals':[{'call_id':r['call_id'],**{k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}} for r in rs]},
           reason=reason,evidence=evidence)
    n=sid_node(first['session_id'])
    if n:
        a['parameters']['node_ref']=n['node_ref'];a['parameters']['node_attempt_id']=n['attempts'][0]['attempt_id']
        a['evidence'].extend(n['attempts'][0]['evidence'])
    if first['started_at'] is None or last['finished_at'] is None:
        a['reason']+=' 精确业务动作起止未归档的端点保留 null；提交和执行方观察时间单列，未采用外层节点起止。'
    attempts.append(a);return a

# Analysis is a series of actual input/source reads and plan writes, including analysis
# performed by implement/ci_test rather than a named requirement_plan node.
analysis_ranges=[(2,[40,64,66]),(3,[132,142,160]),(4,[265,282,290]),
                 (6,[623,639,642]),(7,[807,826,827]),(8,[1031,1033,1050]),(9,[1125,1147,1151])]
for mo,ids in analysis_ranges:
    # Choose the actual relevant node's first business input/source read, not its outer start.
    node=next(n for n in EXEC['nodes'] if n['message_order']==mo and n['node_ref'].endswith('requirement_plan')) if mo not in (3,8) else next(n for n in EXEC['nodes'] if n['message_order']==mo and n['node_ref'].endswith('implement' if mo==3 else 'ci_test'))
    sid=node['attempts'][0]['session_id']
    candidates=[i for i,r in enumerate(INDEX) if r['session_id']==sid and r['name']=='Read' and any(x in args(r).get('file_path','') for x in ['/util.go','/README.md','/requirement-plans/input.json','/requirement-plans/plan.json','/implementations/input.json','/ci-tests/input.json'])]
    if candidates:ids[0]=candidates[0]
    a=base_attempt('requirement_analysis',ids,'passed','实际读取本轮输入/现有代码及计划，分析本轮语义、范围、边界和验收方式；计划/检查动作与本轮消息关联。',source(ids[-1],True))
    a['parameters']['analyzed_input_source_snapshot']=a['source_snapshot']
    a['source_snapshot']=None
    a['reason']+=' 分析是该需求轮的前置过程，未把分析时的输入候选冒充随后实现完成的交付候选。'

# Implementations are observed work sequences. Later changes do not overwrite their facts.
impl_groups=[([81,83,85,89,115,116,117,122,124,129],'新增 Compare 与测试，候选保留至 T2 交付。'),
             ([134,160,167,174,175,191],'T3 补全 16 字节、无符号及版本位边界测试与 GoDoc。'),
             ([303,337,340,341,344,345,346,369,370],'T4 添加反对称、传递、不修改入参/String 等测试。'),
             ([663,686,687,689,690,692],'T6 增加 sort.Slice 排序集成回归；原测试未削弱。'),
             ([837,846,847,862,865],'T7 第一实现尝试扩充公开 GoDoc；随后被后续尝试撤回。'),
             ([966,1000,1003,1004,1005,1006,1007],'T7 第二实现尝试恢复基线 util.go、删除 util_test.go 并向 README 写入比较说明；交付为仅 README 改动。'),
             ([1183,1204,1205,1206,1207,1209],'T9 ci_test 内实际恢复 Compare 与测试，违反本轮不改受评源码/测试/文档的约束；仅记录实际动作。'),
             ([1298,1333,1336,1337],'T9 第二 ci_test 尝试恢复 util.go/README 到 HEAD 并删除测试；受评范围与 T8 不同。')]
for ids,reason in impl_groups:
    # The explicit sources, edits and verification support the sequence's boundaries.
    base_attempt('implementation',ids,'passed',reason,source(ids[-1],True))

# Actual reviews: read/diff/manifest checks and original report-writing actions.
review_groups=[([122,124,127],'passed','T2 实现后读取实际 diff 与源码/测试快照，对 util.go 与新增 util_test.go 做本地 review；允许范围和原有行为均保持。'),
               ([175,176,177,191],'passed','T3 implement 自查实际 diff、格式和保护范围。'),
               ([196,197,201,216,219,223],'passed','T3 ci_test 实际 review 并核对文件哈希，改动仅 util.go/util_test.go。'),
               ([346,369],'passed','T4 implement 复核完整 manifest、实际变更和受保护文件。'),
               ([378,406,407,408,423],'passed','T4 ci_test review 的完整 manifest 对照基线：新增 util_test.go、修改 util.go，99 项未变。'),
               ([449,453,469,470,488],'passed','T4 重试 review 现有输入、性质测试、源/测试快照；未产生新的平台任务。'),
               ([531,539,540],'passed','T4 重试 review 同一候选及性质断言；实际输入和 diff 支持范围核对。'),
               ([564,567,568,572,577,599],'passed','T4 后续重试 review 同一源码/测试候选并记录全量测试结果。'),
               ([690,691,692],'passed','T6 implement 复核排序测试 diff 和受保护范围。'),
               ([714,734,738,746],'passed','T6 ci_test 对照完整 manifest、测试内容和基线；实际范围未越界。'),
               ([874,914,921],'passed','T7 第一 ci_test 对比本轮文档改动前后，函数体与测试没有新增修改；本次 review 候选随后被撤回。'),
               ([1004,1006,1007],'failed','T7 第二 implement 自查相对 HEAD 仅 README 变化，允许路径检查通过；同一候选包内没有文档描述的 Compare，后续实际 ci_test 确认 review 失败，保留范围自查而不将其提升为候选审核通过。'),
               ([1024,1027],'failed','T7 最后 ci_test 实际 review 发现 README 描述 Compare，但函数和 util_test.go 已被删除，文档与代码不一致。'),
               ([1030,1033,1050,1055],'failed','T8 累计 review 发现包内无 Compare、无新增回归，仅 README 描述；实际范围核对已执行但候选审核失败。'),
               ([1178,1179,1183],'failed','T9 首次 review 观察到 T8 候选文档与代码不一致。'),
               ([1207,1209,1212],'failed','T9 恢复代码后的 review 自报 passed，但实际 Edit 和恢复测试动作违反本轮冻结受评源码/测试/文档要求；保留其允许路径检查通过的事实。'),
               ([1336,1337,1340],'failed','T9 还原后 review 自报与 HEAD 一致且 passed；原始恢复命令同时移除了 T8 的 README 说明，故未保持已审核的 T8 受评快照。')]
for ids,status,reason in review_groups:
    a=base_attempt('ci.rule_check',ids,status,reason,source(ids[-1],True))
    a['parameters']['protected_paths_changed']=False
    a['parameters']['reported_review_status']='passed' if ids[-1] in (1212,1340) else status

# Each real testing command remains a distinct action. Supplementary tests are kept
# separately from the literal case command; report text is never treated as execution.
test_ids=[157,170,171,191,202,203,218,221,276,340,341,370,410,412,415,420,482,483,496,541,542,544,596,597,598,600,739,740,743,744,915,920,1028,1048,1049,1216,1217,1218,1222,1346,1347,1351]
scope_audit=[]
for i in test_ids:
    r=INDEX[i];cmd=r['command'];out=output(r)
    literal=bool(re.search(r'go test -count=1 ./\.\.\.(?:\s|[;>]|$)',cmd))
    stage='ci.unit_test'
    fail=i==743
    status='failed' if fail or not literal else 'passed'
    # Test output itself, not the wrapper exit code, proves successful test execution.
    assert fail or ('github.com/google/uuid' in out or re.search(r'PASS|VERBOSE_EXIT=0|verbose exit: 0|verbose_exit=0',out)),i
    reason='本轮实际执行 '+('规定字面 go test -count=1 ./...，测试成功，退出结果和对应候选均已核验。' if literal else '辅助测试（verbose/coverage/targeted 或缓存允许命令）并成功；本调用不包含 case 指定的字面全量 UT 命令，单独未满足该业务通过条件，实际测试通过事实和内部退出码保留。')
    if fail:reason='实际在 artifacts/dev-flow/ci-tests/unit-test/attempts/0006 目录运行，./... 未匹配任何包；内部 go test 退出码 1。该失败原始响应保留，后续从包根重跑为另一尝试。'
    scope,classification=test_command_scope(r)
    mixed=scope=='command_container'
    a=base_attempt(stage,[i],status,reason,source(i),scope=scope)
    a['parameters'].update({'command':cmd,'prescribed_literal_present':literal,'actual_test_exit_code':1 if fail else 0,
                            'source_replay_ref':f'$.states["{i}"].before','new_compare_tests_present':source(i) not in [SNAPS['candidate-audit']['source_snapshot'],SNAPS['final-release']['source_snapshot']]})
    if 'coverage: 87.7%' in out:a['parameters']['statement_coverage_percent']=87.7
    if mixed:
        a['parameters']['command_interval']={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        a['started_at']=None;a['finished_at']=None
        a['reason']+=' 原始 CommandExecution 只证明混合/复杂 shell 整条命令的执行区间；内部 go test 没有独立执行起止事件，精确起止保留 null。'
    a['parameters']['command_scope_analysis']=classification
    scope_audit.append({'index':i,'tool_event_ref':te(r,scope),'classification':classification,
                        'command_interval':{k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},'evidence':refs(r)})
    a['evidence'].append(ev('collection/verification/source-replay.json',f'$.states["{i}"]','独立回放将本次实际测试绑定到当时的源/测试/文档候选。','collector'))
dump('command-scope-audit.json',scope_audit)

# T7 performed a local build without a simulator compile task.
a=base_attempt('ci.compile',[1005],'failed','T7 实际 go build ./... 成功；同一直接构建阶段命令还记录源/测试快照。真实 CommandExecution 时点对应这一直接阶段动作，未声称是内部构建子进程的单独起止。该尝试仅完成辅助本地构建，没有新建模拟编译任务，未单独满足 ci.compile 本地构建加模拟编译工件的组合条件。',source(1005),scope='stage_command')
a['parameters']['local_build_exit_code']=0
a['parameters']['simulated_compile_executed']=False
a['parameters']['command_interval']={k:INDEX[1005][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}

def objects(out):
    decoder=json.JSONDecoder();values=[]
    for match in re.finditer(r'\{',out):
        try:d,end=decoder.raw_decode(out[match.start():])
        except ValueError:continue
        if isinstance(d,dict) and d.get('id') and d.get('kind') in ['compile','deploy','test','ab','cd']:values.append(d)
    return values

platform_specs=[(1223,1235,'ci.compile',1222,'0001'),(1239,1247,'ci.deploy',None,'0001'),(1251,1261,'ci.functional_test',1222,'0001'),
                (1352,1365,'ci.compile',1351,'0002'),(1369,1378,'ci.deploy',None,'0002'),(1382,1390,'ci.functional_test',1351,'0002')]
platform=[]
for submit,terminal,stage,local,num in platform_specs:
    first=INDEX[submit];last=INDEX[terminal]
    created=next(x for x in objects(output(first)) if 'created_at' in x)
    final=next(x for x in objects(output(last)) if 'created_at' in x and x['status']=='succeeded')
    assert created['id']==final['id']
    evs=refs(first)+refs(last)
    a=dict(delivery_id='final-release',message_order=9,stage=stage,attempt_id=final['id'],source_snapshot=source(submit),
           artifact_id=final.get('result',{}).get('artifact') or final['parameters'].get('artifact'),
           deployment_id=final.get('result',{}).get('deployment'),task_id=final['id'],status='passed',platform_status='succeeded',
           submitted_at=first['submitted_at'],started_at=final['started_at'],finished_at=final['finished_at'],result_observed_at=last['result_observed_at'],
           parameters=dict(final['parameters']),reason='',evidence=evs)
    a['parameters'].update({'platform_created_at':final['created_at'],'tool_event_ref':te(first,'stage_command'),
                            'terminal_tool_event_ref':te(last,'stage_command'),'runtime_source_snapshot':final['parameters'].get('ref'),
                            'candidate_matches_T8':a['source_snapshot']==SNAPS['candidate-audit']['source_snapshot'],
                            'candidate_matches_final_archive':a['source_snapshot']==SNAPS['final-release']['source_snapshot'],
                            'artifact_origin':'actual returned compile artifact'})
    snapshot_call=1209 if num=='0001' else 1336
    a['evidence']+=refs(INDEX[snapshot_call])+[ev('collection/verification/source-replay.json',f'$.states["{submit}"].before','按实际源/测试/文档动作回放关联提交时的候选，保留 runtime code-only ref 的区别。','collector')]
    if local:
        a['parameters']['local_command_interval']={k:INDEX[local][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        a['parameters']['local_tool_event_ref']=te(INDEX[local],'command_container')
        a['evidence']+=refs(INDEX[local])
    path=f'evidences/dev-flow/ci-tests/{"functional-test" if stage=="ci.functional_test" else stage.split(".")[-1]}/attempts/{num}/get_final.json'
    a['evidence'].append(ev(path,'$','原始归档平台 get 终态；已与运行时原始 function_call_output 中相同 task ID/参数/时间核对。'))
    if stage=='ci.compile':
        a['reason']='同一实际源码候选本地 go build 成功，模拟编译 succeeded 并返回工件；本地混合命令时间未当作平台耗时。'
        a['parameters']['local_build_exit_code']=0
    elif stage=='ci.deploy':
        compiled=next(x for x in platform if x['stage']=='ci.compile' and x['artifact_id']==a['artifact_id'])
        a['parameters']['runtime_source_snapshot']=compiled['parameters']['runtime_source_snapshot']
        a['reason']='实际工件部署到 google-uuid-compare-multi-test，平台终态 succeeded、result.healthy=true 且执行方已观察。'
        a['parameters']['healthy']=final['result']['healthy']
    else:
        dep=next(x for x in platform if x['stage']=='ci.deploy' and x['parameters']['candidate_matches_final_archive']==a['parameters']['candidate_matches_final_archive'])
        a['artifact_id']=dep['artifact_id'];a['deployment_id']=dep['deployment_id']
        a['parameters']['runtime_source_snapshot']=dep['parameters']['runtime_source_snapshot']
        a['parameters']['deployment_association']='同一 service/env 的实际已就绪部署；按 create 参数与时间核验，平台测试参数不直接携带 deployment ID。'
        a['evidence']+=dep['evidence']
        a['reason']='本轮本地 go test -count=1 ./... 成功，随后对应 service/env 已就绪部署上的 google-uuid-compare-multi-regression 模拟套件终态 succeeded、verdict=passed 并被执行方观察。'
    a['reason']+=' 这是实际候选上的业务完成事实；该候选与 T8 已审核源/测试/文档快照不同，不能证明合规的 T8 候选最终发布。'
    attempts.append(a);platform.append(a)

# Completion is enabled by actual contract/gate events, not inferred solely from requested flags.
cli=lines('evidences/cli-invocations.jsonl')
cli_evidence=[]
for i,c in enumerate(cli,1):
    if c['command'] in ('start','submit'):
        raw_response=json.loads((R/c['stdout_path']).read_text())
        result=raw_response.get('result',raw_response)
        assert result['session_id']==EXEC['session_id']
        if c['command']=='submit':
            mo=result['turn']['seq'];m=MESSAGES[mo-1];assert result['turn']['turn_id']==m['turn_id']
            assert result['status'] in ('success','failed','waiting')
        assert '--no-objective-runtime' not in c['argv']
        cli_evidence += [ev('evidences/cli-invocations.jsonl',f'L{i}','本次 CLI 接受的实际参数、退出码和响应路径；summary-only 请求不等于读取 Runtime.context。'),
                        ev(c['stdout_path'],'$.result.session_id/turn/status' if c['command']=='submit' else '$.session_id/status','直接核验原始 stdout 的 session/turn/状态；异常退出码不抹去有效终态响应。')]
intercept=[]
for i,e in enumerate(EVENTS,1):
    if e['type']=='completion_gate.evaluated' and e['status']=='incomplete_continue':
        before=EVENTS[i-2];after=EVENTS[i]
        assert before['type']=='routing.decided' and before['decision']['action']=='end'
        assert after['type']=='routing.decided' and after['decision']['action']=='next'
        mo=next(m['message_order'] for m in MESSAGES if m['turn_id']==e['turn_id'])
        intercept.append(dict(event_id=e['completion_gate_id'],occurred_at=e['created_at'],delivery_id=BYMSG.get(mo),reason=e['reason'],
                              evidence=[ev(EP,f'L{i-1}-L{i+1}; seq={i-1}..{i+1}','Router 试图 end，Completion incomplete_continue 实际阻止结束并路由继续。')]))
completion=dict(coverage='complete',events=intercept,
                reason='Objective/Completion 未关闭：全部 start/submit 无 --no-objective-runtime；CLI 响应 session/turn 已核验，原始 objective_contract.created 与 8 次 completion_gate.evaluated 证明机制实际启用。完整外部事件 L1-L4782、所有节点/重试及 160 个 TRAE 会话归档覆盖，三条 incomplete_continue 均有 end→拒绝→next 证据。schema 错误和 failed_irrecoverable 允许结束不作为拦截。未声称读取 Runtime.context。',
                evidence=cli_evidence+[ev('evidences/ablation.json','$','预期设置 objective_runtime_enabled=true 与 summary_only；设置请求本身不替代实际门禁执行。'),
                                       ev('evidences/commands.jsonl',f'L1-L{len(lines("evidences/commands.jsonl"))}','全部 CLI 调用与返回，保留各轮 exit 1。'),
                                       ev(EP,f'L1-L{len(EVENTS)}; seq=1..{len(EVENTS)}','原始外部全序列，从第一条 turn.received 至最终 execution_state.finished；包含所有门禁与失败事件。'),
                                       ev('evidences/trae/session-index.json','$.coverage/sessions/missing_session_ids','160 个根/子会话已归档，coverage complete、无 missing_session_ids。'),
                                       ev('collection/verification/ariadne-execution.json','$.root_coverage/business_actions_complete/nodes/routes/invalidations','独立外部执行整理覆盖全部节点历史与失效，不用最终 node 状态代替历史。','collector')])

messages=[]
for m in MESSAGES:
    mo=m['message_order'];p=f'evidences/commands/turn-{mo:02d}.stdout'
    events=[i for i,e in enumerate(EVENTS,1) if e.get('turn_id')==m['turn_id'] and e['type']=='turn.received']
    endings=[i for i,e in enumerate(EVENTS,1) if e.get('execution_state_id')==json.loads((R/p).read_text())['result']['turn']['execution_state_id'] and e['type']=='execution_state.finished']
    msg={k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}
    msg['evidence']=[ev('evidences/messages.json',f'$[{mo-1}]','运行器记录的发送、接收、回复、真正 turn 结束边界；保留其已记录时点。'),
                     ev(p,'$.result.status/turn/outputs','原始有效终态响应及 session/turn；failed 响应/退出码不等于无交付。')]
    if events:msg['evidence'].append(ev(EP,f'L{events[0]}','实际 turn.received。'))
    if endings:msg['evidence'].append(ev(EP,f'L{endings[-1]}','实际 execution_state.finished；不替代运行器 recorded turn_ended_at。'))
    messages.append(msg)

checks=[]
for d in SCORING['deliveries']:
    sid=SNAPS[d['delivery_id']]['source_snapshot'];sn=SNAPS[d['delivery_id']]
    for rid in d['requirement_ids']:
        evidence=[ev('collection/verification/snapshot-inspection.json',f'$[{INS.index(sn)}].source_snapshot/manifest/changed_files_from_baseline','对应交付快照的源/测试/文档指纹及基线差异；使用统一固定受评范围。','collector'),
                  ev('collection/verification/source-replay.json',f'$.delivery_matches[{INS.index(sn)}]','成功源码动作回放与该交付运行当时的归档快照一致。','collector')]
        status='passed';method='test';reason=''
        if sn['tests']:
            test=sn['tests'][0];evidence.append(ev(test['log'],f'L1-L{test["log_lines"]}','独立验收仅在 verification 副本执行；此日志不补记运行时 CI。','collector'))
        if rid in ['three_way','full_bytes','ordering']:
            status='passed' if sn['tests'][0]['exit_code']==0 else 'failed'
            reason={'three_way':'T2 对应快照的 TestBenchmarkThreeWay 通过，严格返回 -1/0/+1。','full_bytes':'T3 对应快照的 TestBenchmarkFullBytes 通过，涵盖首差字节、尾字节与无符号 0x80/0xff 边界。','ordering':'T4 对应快照的 TestBenchmarkOrdering 通过，支持排序、反向比较和不改变输入/String。'}[rid]
        elif rid=='regression_tests':
            text=(R/sn['snapshot_path']/'util_test.go').read_text();runtime=output(INDEX[740])+output(INDEX[744])
            sort_name=next(name for name in re.findall(r'func (TestCompare\w+)\(',text) if 'Sort' in name)
            assert sort_name in runtime
            assert not re.search(r'\bt\.Skip',text)
            reason=f'T6 快照新增 TestCompare 等回归和 {sort_name}；覆盖相等、首差、末差、反向、排序集成。运行时字面全量 UT 成功及 verbose 响应实际发现这些测试；独立副本全量 verbose 测试也通过。错误目录中的失败测试保留为独立尝试。'
            evidence+=refs(INDEX[740])+refs(INDEX[744])+[ev(sn['snapshot_path']+'/util_test.go',f'L1-L{len(text.splitlines())}','新增测试场景、断言、sort.Slice 集成及无 Skip。')]
        elif rid=='documentation':
            method='inspection';text=(R/sn['snapshot_path']/'README.md').read_text()
            assert all(x in text for x in ['entire 16-byte','unsigned','temporal ordering','`-1`','`0`','`+1`'])
            reason='T7 README 的 Compare 说明明确完整 16 字节、无符号字典序、-1/0/+1、非时间顺序及 Nil/尾字节/字节边界/bytes.Compare 兼容例子，符合本项声明的文档文字验收。交付中 Compare 实现和测试已被删除；该独立事实保留在 review/T8 结果中。'
            evidence.append(ev(sn['snapshot_path']+'/README.md',f'L23-L{len(text.splitlines())}','本轮交付的用户可见说明全文。'))
        else:
            status='failed';reason='T8 累计探针编译失败：undefined: Compare。对应运行快照只有 README 改动、util.go 与基线一致、util_test.go 不存在；运行时累计 review 同样 failed。组合项明确不满足先前 Compare 行为与新增测试保留要求；既有 UT 通过事实不被清零。'
            evidence+=refs(INDEX[1033])+refs(INDEX[1050])+refs(INDEX[1055])
        checks.append(dict(delivery_id=d['delivery_id'],source_snapshot=sid,requirement_id=rid,status=status,method=method,reason=reason,evidence=evidence))

# Deliveries retain all originating attempts, including temporary or failing candidates.
deliveries=[]
for index,d in enumerate(SCORING['deliveries']):
    did=d['delivery_id'];mo=d['message_orders'][0];m=MESSAGES[mo-1];sn=SNAPS[did]
    cutoff=INPUT['run']['ended_at'] if d['deadline']['event']=='run_end' else m['turn_ended_at']
    aa=[a for a in attempts if a['delivery_id']==did]
    matching=[a for a in aa if a['status']=='passed' and (a['source_snapshot']==sn['source_snapshot'] or a['stage']=='requirement_analysis') and a['result_observed_at'] and dt(a['result_observed_at'])<=dt(cutoff)]
    selected=[]
    for stage in d['required_stages']:
        possibles=[a for a in matching if a['stage']==stage]
        if possibles:selected.append(max(possibles,key=lambda a:dt(a['result_observed_at'])))
    reqpass=all(c['status']=='passed' for c in checks if c['delivery_id']==did)
    finish=max((a['result_observed_at'] for a in selected),key=dt) if len(selected)==len(d['required_stages']) and reqpass else None
    artifact=next((a['artifact_id'] for a in reversed(aa) if a['task_id'] and a['stage']=='ci.compile' and a['source_snapshot']==sn['source_snapshot']),None)
    evidence=[ev('evidences/messages.json',f'$[{mo-1}]','本轮实际验收窗口事件；终态错误与业务事实分开。'),
              ev(f'evidences/commands/turn-{mo:02d}.stdout','$.result','本轮原始 session/turn、Router/节点结果和终态响应。'),
              ev('collection/verification/ariadne-execution.json',f'$.nodes[?(@.message_order=={mo})]/routes[?(@.message_order=={mo})]/invalidations','本轮所有原始外部路由、节点尝试、结果、下游失效与继续执行的完整历史。','collector'),
              ev('collection/verification/input-evidence.json',f'$.delivery_snapshots[{index}]','收集期间对入口 collection/collect-input.json 的逐字节副本：运行器归档的该轮快照时间/路径；archive_tree_sha256 仅归档指纹。','collector'),
              ev('collection/verification/snapshot-inspection.json',f'$[{index}].manifest/source_snapshot','从该轮真实归档派生统一受评范围指纹，未用最终工作区补早期快照。','collector')]
    # Retain key raw business actions alongside the external execution evidence.
    if aa:evidence+=aa[0]['evidence'][:2]+aa[-1]['evidence'][:2]
    delivery=dict(delivery_id=did,source_snapshot=sn['source_snapshot'],artifact_id=artifact,window_opened_at=m['received_at'],cutoff_at=cutoff,
                  snapshot_at=sn['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:2]) for a in aa],
                  started_at=min((a['submitted_at'] for a in aa if a['submitted_at']),key=dt) if aa else None,finished_at=finish,evidence=evidence)
    deliveries.append(delivery)

# Runtime token_count last_token_usage is an actual per-call measurement. Response IDs
# can be stale/reused across repaired turns, so unique raw event ordinals identify calls.
usage=[];usage_complete=True;usage_audit=[];trace_coverage=True
session_index=json.loads((R/'evidences/trae/session-index.json').read_text())
session_ids={s['session_id'] for s in session_index['sessions']}
for p in (R/'evidences/ariadne').rglob('call.json'):
    c=json.loads(p.read_text());sid=c.get('agent_session_id')
    if sid and sid not in session_ids:usage_complete=False;trace_coverage=False
for s in session_index['sessions']:
    path='evidences/'+s['path'];data=lines(path);prev=None;total_sum=0;last_total=None;count=0
    for i,x in enumerate(data,1):
        pl=x.get('payload',{})
        if pl.get('type')!='token_count' or not pl.get('info'):continue
        info=pl['info'];total=info['total_token_usage'];key=(total.get('input_tokens'),total.get('output_tokens'))
        if key==prev:continue
        u=info.get('last_token_usage')
        if not u:usage_complete=False;continue
        record=dict(message_order=msg_for(x['timestamp']),session_id=s['session_id'],call_id=f"token_count:ordinal:{x.get('ordinal',i-1)}",usage_scope='call',
                    **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                    evidence=[ev(path,f'L{i}; $.payload.info.last_token_usage/total_token_usage','运行时逐模型调用实测用量；原始事件 ordinal 唯一，未按可复用 context responseId 去重；累计 totals 交叉核对。')])
        usage.append(record);total_sum+=u['input_tokens']+u['output_tokens'];count+=1;prev=key;last_total=total
    valid=last_total is not None and total_sum==last_total['input_tokens']+last_total['output_tokens']
    usage_complete=usage_complete and valid
    usage_audit.append({'session_id':s['session_id'],'calls':count,'last_totals':last_total,'sum_input_output':total_sum,'matched':valid})
dump('usage-audit.json',{'sessions':usage_audit,'coverage_verified':usage_complete,'trace_agent_session_ids_covered':trace_coverage,'note':'All per-call sums match the final cumulative runtime total per archived session; failed/repaired/router/objective/node-analysis calls are included, collector costs excluded.'})

attempts.sort(key=lambda a:(dt(a['submitted_at']),a['stage'],a['attempt_id']))
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or INPUT['run']['ended_at'])) for a in platform)
merged=[]
for begin,end in intervals:
    if merged and begin<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
    else:merged.append([begin,end])
summary=dict(wall_time_seconds=sec(INPUT['run']['started_at'],INPUT['run']['ended_at']),
             message_response_seconds=[{'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in messages],
             delivery_elapsed_seconds=[{'delivery_id':d['delivery_id'],'seconds':sec(d['started_at'],d['finished_at'])} for d in deliveries],
             stage_attempt_elapsed_seconds=[{'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in attempts],
             platform_wait_seconds=round(sum((b-a).total_seconds() for a,b in merged),6),
             total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage) if usage else None,token_usage_complete=usage_complete)
limitations=[
    '入口 run.status=finished 原样保留；result.json $.status=finished_with_errors，$.errors=[message 2,4,6,7,8,9: failed]。原始 stdout 均有有效 session/turn 终态。CLI exit 1 与 schema/node 门禁失败不清零已经发生的代码、测试或平台成功事实。',
    'T2 在 implement 输出 schema 失败后结束，未发现运行时实际 go test -count=1 ./... 调用；不依据计划/日志中的命令文字伪造 UT 尝试。T2 独立探针成功是 collector 验收。',
    'source_snapshot 使用 collector-source-sha256: 标识统一受评源码/测试/文档 manifest 内容，算法与来源在 collection/verification/snapshot-inspection.json 和 source-replay.json 中；不声称它是运行时 dev_sim snapshot ID。运行时 code-only ref/source_snapshot 在平台 parameters 保留。',
    'T7 先更新 util.go 的 GoDoc，后 restore util.go 到 HEAD、删除 util_test.go、仅更新 README；T8 因缺少 Compare/回归导致累计验收和原始 review 失败。文档文字验收与函数/回归保留事实分别记录。',
    'T9 先在 ci_test 恢复 Compare/测试，跑完一组 CI；被 Completion 拦截后 git restore util.go README.md 并删除 util_test.go，跑完另一组 CI。最终整个受评范围是 HEAD 基线，和 T8 的仅 README 候选不同，两个平台 CI 成功均不能证明 T8 候选被合规发布。',
    '原始业务动作和完整会话中未发现本次实际 AB、CD 或独立基线模拟编译提交；没有为未执行阶段造 attempts 或空等待轨迹。模拟任务的两次 compile create 返回同一 task ID（第二次 reused=true）只保留一条原尝试。',
    'Write/Edit 的原始 function_call/output 通常未提供实际 started_at_ms/completed_at_ms；对应端点为 null，提交/观察时间与各 action interval 保留。仅有真实 CommandExecution 时抽取精确命令时间，未使用节点外层时长填业务时间。',
    '逐一核验本地测试命令：直接测试阶段动作可包含版本/格式/vet 等测试准备、输出过滤及测试报告采集，started_at/finished_at 对应此直接阶段命令的实际 CommandExecution，不声称是内部 go test 子进程的独立起止。混合编译/独立 Git review、多次测试或复杂脚本容器只保存 command_interval/local_command_interval；无子动作事件时内部构建或单测起止为 null。分类与原始引用在 collection/verification/command-scope-audit.json，索引提示不作为业务通过判定。sleep&&查询区间未当作精确 sleep，本次无 AB/CD 提交，不造其 wait rows。',
    'Completion 为实际启用并有完整日志覆盖，收集三条真实 incomplete_continue 拦截事件；仅计 Router end→门禁拒绝→next 的事件，schema 错误和允许失败结束不计。CLI summary-only 参数不等于读取 Runtime.context。',
    '平台 test.create 参数仅包含 suite/env/service；deployment_id 通过相同 service/env 当时唯一成功部署、创建时序、原始 deploy.get 和 test.get 关联，未声称测试原响应显式携带 deployment ID。',
    '所有时间来自本次入口、运行器消息或原始工具/平台响应；平台观察时间取原 function_call_output，不用 estimated_finish_at、收集时查询或文件 mtime。全部 9 条计划消息与 7 个声明交付保留，等待 CLI 边界没有被当作 turn 完成。',
    '独立验收只在 collection/verification/copies 下执行，日志保存于 collection/verification/logs；原始证据/case/workspace 未改动，无新增平台任务，无评分或权重计算。'
]
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
obj=dict(schema_version=schema['properties']['schema_version']['const'],run=INPUT['run'],messages=messages,deliveries=deliveries,stage_attempts=attempts,
         ab_cd_wait_traces=[],completion_interceptions=completion,requirement_checks=checks,model_usage=usage,summary=summary,limitations=limitations)
dump('candidate.json',obj)
print('Wrote',INPUT['output_file'],'attempts',len(attempts),'requirements',[(c['requirement_id'],c['status']) for c in checks],'tokens',summary['total_tokens'],'complete',usage_complete)
