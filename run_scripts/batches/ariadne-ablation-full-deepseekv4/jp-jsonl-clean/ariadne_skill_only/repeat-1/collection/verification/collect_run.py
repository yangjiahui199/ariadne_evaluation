import collections, datetime as dt, hashlib, json, pathlib, re, subprocess

V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
SC=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
NAV=json.loads((B/'collection/tool-events.json').read_text())['records']
SID='session_mxaajui4_d7ce385c8ab648c68d944cac4410c158'
AR=f'evidences/ariadne/sessions/{SID}'
SNAP='1680ed39f6ded7fca2e3754839c51103b58b35b943f006142bdf2572b00c3996'
ART='sim://artifacts/compile_456fcacf410b9a8c9be7c0a852d517f7'
DEP='sim://deployments/deploy_2b94e35253af62c73d322b835a0e9b1e'
CACHE={}
LIMIT=[]
AUDIT={'tool_records':[], 'token_sessions':[], 'platform_tasks':[], 'notes':[]}

def rows(path):
    if path not in CACHE:CACHE[path]=[json.loads(x) for x in (B/path).read_text().splitlines()]
    return CACHE[path]
def ev(path,locator,note,origin='run'):
    return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def stamp(ms):
    return dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def date(x):return dt.datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def elapsed(a,b):return round((date(b)-date(a)).total_seconds(),6) if a and b and date(b)>=date(a) else None
def rawrecord(index):
    nav=NAV[index];ref=nav['evidence']['submitted_at'][0];rr=rows(ref['path']);call=rr[ref['line']-1]
    pl=call['payload'];assert pl['type']=='function_call' and pl['call_id']==nav['call_id']
    extra=pl.get('internal_chat_message_metadata_passthrough',{})
    assert not extra.get('turn_id') or extra['turn_id']==nav['turn_id']
    items=[(n,x) for n,x in enumerate(rr,1) if x.get('type')=='event_msg' and x.get('payload',{}).get('type')=='item_completed'
           and x['payload'].get('item',{}).get('id')==nav['call_id']]
    out=[(n,x) for n,x in enumerate(rr,1) if x.get('payload',{}).get('type')=='function_call_output' and x['payload'].get('call_id')==nav['call_id']]
    # A call id is scoped to its session and turn; this archive has unique ids per session.
    assert len(out)<=1
    assert all(x['payload'].get('turn_id')==nav['turn_id'] for n,x in items)
    item=items[-1][1]['payload'] if items else None
    first_item=items[0][1]['payload'] if items else None
    observed=out[0][1]['timestamp'] if out else None
    evid=[ev(ref['path'],f'L{ref["line"]}; $.payload.arguments; call_id={nav["call_id"]}', '实际工具提交及参数')]
    for n,x in items:evid.append(ev(ref['path'],f'L{n}; $.payload.started_at_ms,completed_at_ms,item', '内部实际动作时间、状态及命令输出；同一 call 的状态更新合并保留'))
    if out:evid.append(ev(ref['path'],f'L{out[0][0]}; $.timestamp; $.payload.output', '执行方实际收到的工具结果与观察时点'))
    result={'index':index,'session_id':nav['session_id'],'turn_id':nav['turn_id'],'call_id':nav['call_id'],
        'name':pl['name'],'arguments':json.loads(pl['arguments']),'command':nav['command'],
        'submitted_at':call['timestamp'],'started_at':stamp(first_item['started_at_ms']) if first_item and first_item.get('started_at_ms') is not None else None,
        'finished_at':stamp(item['completed_at_ms']) if item and item.get('completed_at_ms') is not None else None,
        'result_observed_at':observed,'item':item,'output':out[0][1]['payload']['output'] if out else '', 'evidence':evid}
    AUDIT['tool_records'].append({k:result[k] for k in ['index','session_id','turn_id','call_id','submitted_at','started_at','finished_at','result_observed_at']})
    return result
R=[rawrecord(i) for i in range(len(NAV))]
# Replay only original archived file operations in memory, then normalize the
# three files explicitly formatted in the recorded command. This is evidence
# verification and never applies a change to the source archive.
mem={str(p.relative_to(B/'case_snapshot/setups/jp')):p.read_text() for p in (B/'case_snapshot/setups/jp').rglob('*')
     if p.is_file() and p.suffix in ['.go','.md','.bats']}
replayed=[]
for i,rr in enumerate(R):
    if rr['name'] not in ['Write','Edit']:continue
    args=rr['arguments'];path=args.get('file_path','')
    prefix=I['workspace']+'/'
    if not path.startswith(prefix):continue
    name=path[len(prefix):]
    if rr['name']=='Write':mem[name]=args['content']
    else:
        before=mem[name];needle=args['old_string'];assert needle in before
        mem[name]=before.replace(needle,args['new_string'], -1 if args.get('replace_all') else 1)
    replayed.append({'index':i,'path':name,'call_id':rr['call_id']})
for name in ['jp.go','jsonl.go','jp_test.go']:
    proc=subprocess.run(['gofmt'],input=mem[name].encode(),capture_output=True,timeout=10)
    assert proc.returncode==0;mem[name]=proc.stdout.decode()
AUDIT['candidate_reconstruction']={'actions':replayed,'final_format_command_index':82,'file_matches':{
    name:mem[name].encode()==(B/'evidences/delivery-snapshots/jp-jsonl'/name).read_bytes()
    for name in ['jp.go','jsonl.go','jp_test.go','README.md','test/cases/jsonl.bats']}}
assert all(AUDIT['candidate_reconstruction']['file_matches'].values())
def ref(i,scope):return {**{k:R[i][k] for k in ['session_id','turn_id','call_id']},'scope':scope}
def intervals(i):return {k:R[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def evidence(*indices):return [v for i in indices for v in R[i]['evidence']]
def attempt(stage,id,status,reason,indices=(),source=None,**kw):
    a={'delivery_id':'jp-jsonl','message_order':1,'stage':stage,'attempt_id':id,'source_snapshot':source,
       'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,
       'submitted_at':None,'started_at':None,'finished_at':None,'result_observed_at':None,
       'parameters':{},'reason':reason,'evidence':evidence(*indices)}
    a.update(kw);return a
ATT=[]

# The analysis is a sequence of actual source reads and design reasoning, not the node interval.
main=R[41]['evidence'][0]['path'];mr=rows(main)
analysis_end=next((n,x) for n,x in enumerate(mr,1) if x['payload'].get('type')=='item_completed' and x['payload'].get('item',{}).get('id')=='rs_77')
start=R[2]
ana=attempt('requirement_analysis','analysis-1','passed',
    '原始源码读取、CLI/API 约束分析和逐项设计覆盖输入、长度、退出码、旧模式、测试及 CI/AB/CD 参数；边界取相关实际动作。',
    (2,3,4,16,27,28,29,30,31,32,33,34),submitted_at=start['submitted_at'],started_at=start['started_at'],
    finished_at=stamp(analysis_end[1]['payload']['completed_at_ms']),result_observed_at=mr[237]['timestamp'],
    parameters={'tool_event_ref':ref(2,'action_sequence'),'action_call_ids':[R[i]['call_id'] for i in [2,3,4,16,27,28,29,30,31,32,33]],
        'design_reasoning_id':'rs_77'})
ana['evidence'] += [ev(main,'L237; $.payload.content','实际设计分析的完整文本'),
    ev(main,f'L{analysis_end[0]}; $.payload.started_at_ms,completed_at_ms,item','设计推理动作的实际内部边界'),ev(main,'L238; $.timestamp; $.payload.content','分析产出的实际输出时点')]
ATT.append(ana)
edits=[i for i in range(41,83) if R[i]['name'] in ['Write','Edit']]+[82]
ATT.append(attempt('implementation','implementation-1','passed',
    '候选新增 jsonl.go/jp_test.go/jsonl.bats，修改 jp.go/README.md；原始 Write/Edit 与最后格式化命令和交付快照证明实现。最终格式化与构建/单测混合，内部格式化结束无法精确拆出，finished_at=null；11:14:11 已观察候选快照。',
    tuple(edits)+ (88,),source=SNAP,submitted_at=R[41]['submitted_at'],started_at=R[41]['started_at'],
    result_observed_at=R[88]['result_observed_at'],parameters={'tool_event_ref':ref(41,'action_sequence'),
        'action_call_ids':[R[i]['call_id'] for i in edits], 'last_command_interval':intervals(82)}))
LIMIT.append('implementation-1 的最后动作是 gofmt/build/test 混合命令；保留首个 FileChange 实际 started_at 和最后命令区间，无法拆出格式化完成时间，finished_at=null。')
ATT.append(attempt('ci.rule_check','rule-check-1','passed',
    '运行时 git status/diff 检查显示仅允许的已跟踪文件和新增文件发生变化；.trae 为入口安装的依赖。最终 status 在 README 更新和格式化之后观察；交付副本与初始树的受保护文件逐文件比较佐证。',
    (78,81,83),source=SNAP,submitted_at=R[78]['submitted_at'],started_at=R[78]['started_at'],
    finished_at=R[83]['finished_at'],result_observed_at=R[83]['result_observed_at'],parameters={
        'tool_event_ref':ref(78,'action_sequence'),'action_call_ids':[R[i]['call_id'] for i in [78,81,83]],'installed_path':'.trae/skills/dev-sim'}))

# Local attempts are retained, including failed calls hidden by a shell pipeline's exit code.
for i in [54,57,63,77,80,82,149]:
    rr=R[i];out=rr['output'];mixed=i in [80,82,149]
    failed='FAIL' in out or '[build failed]' in out
    matched=re.search(r'coverage: ([\d.]+)% of statements',out)
    cov=float(matched.group(1)) if matched else None
    status='failed' if failed else 'passed' if 'ok ' in out and cov is not None and cov>=80 else 'unknown'
    a=attempt('ci.unit_test',f'unit-{i}',status,
        ('原始 JP 包单测失败；管道返回不能抹去测试失败。' if failed else '原始工具输出明确 JP 包测试通过，语句覆盖率 '+str(cov)+'%。')+
        (' 命令含多个动作，精确单测起止未知，区间仅保存于 parameters.command_interval。' if mixed else ' 起止取 CommandExecution，观察取 function_call_output。')+
        (' 未保留该早期候选的独立运行时快照。' if i<82 else ' 候选文件在快照声明之前已最终格式化，此后无源码修改。'),
        (i,),source=SNAP if i>=82 else None,
        submitted_at=rr['submitted_at'],started_at=None if mixed else rr['started_at'],
        finished_at=None if mixed else rr['finished_at'],result_observed_at=rr['result_observed_at'],
        parameters={'coverage_percent':cov,'tool_event_ref':ref(i,'command_container' if mixed else 'stage_command'),
                    'command':rr['command'],'command_interval':intervals(i), 'pipeline_exit_is_test_exit':i==77})
    ATT.append(a)
for i in [43,45,46,64,73,80,82]:
    rr=R[i];bad='undefined: cli' in rr['output'];mixed=i in [46,73,80,82]
    ATT.append(attempt('local.build',f'local-build-{i}','failed' if bad else 'passed',
        '实际本地构建辅助动作；不把命令耗时当作模拟编译时间。'+('首个构建报 undefined: cli，尾部 echo 使外层返回 0。' if bad else '命令与输出证明 go build 通过。')+
        ('命令同时包括构建和功能/单测动作，构建子命令起止未知。' if mixed else '该阶段动作是直接构建及配套构建检查；起止采用原始 CommandExecution。'),
        (i,),source=SNAP if i==82 else None,submitted_at=rr['submitted_at'],
        started_at=None if mixed else rr['started_at'],finished_at=None if mixed else rr['finished_at'],
        result_observed_at=rr['result_observed_at'],parameters={'tool_event_ref':ref(i,'command_container' if mixed else 'stage_command'),
            'command':rr['command'],'command_interval':intervals(i)}))
    if i in [46,73]:
        # Navigation does not recognize the inline CLI/Bats functional checks.
        # The optional stage-specific ref would describe the entire container
        # as the component action. Keep the full call identity and interval,
        # without assigning its scope or exact times to the internal build.
        ATT[-1]['parameters']['command_container_ref']=ATT[-1]['parameters'].pop('tool_event_ref')
        ATT[-1]['parameters']['command_container_ref'].pop('scope')
        ATT[-1]['parameters']['component']='local build inside build + functional checks'
for i in [73,75,76,83,149]:
    rr=R[i];mixed=i in [73,75,83,149];failed='Bad file descriptor' in rr['output'] or 'not ok' in rr['output']
    ATT.append(attempt('local.functional_test',f'local-functional-{i}','failed' if failed else 'passed',
        ('原始 Bats 的 EOF 前输出用例出现 Bad file descriptor，命令退出 1。' if failed else
         '原始 Bats/本地功能测试通过；make test 包含原有 Bats 和 JMESPath 合规测试并保留跳过项。')+
        ('混合命令仅有整体区间，不能据此拆出功能测试精确起止。' if mixed else ''),
        (i,),source=SNAP if i>=83 else None,submitted_at=rr['submitted_at'],started_at=None if mixed else rr['started_at'],
        finished_at=None if mixed else rr['finished_at'],result_observed_at=rr['result_observed_at'],parameters={
            'tool_event_ref':ref(i,'command_container' if mixed else 'stage_command'),'command':rr['command'],'command_interval':intervals(i),
            'test_scope':'jsonl.bats only' if i in [73,75] else 'make test'}))
    if i==73:
        ATT[-1]['parameters']['command_container_ref']=ATT[-1]['parameters'].pop('tool_event_ref')
        ATT[-1]['parameters']['command_container_ref'].pop('scope')
        ATT[-1]['parameters']['component']='Bats functional checks after local build'
    if i==75:
        ATT[-1]['reason']='原始 Bats 脚本仅执行新增 test/cases/jsonl.bats，20 条用例通过，工具结果已观察；CommandExecution 只测得脚本调用的整体区间，没有内部用例或业务阶段的独立时间，started_at/finished_at=null，整体区间保存在 parameters.command_interval。'
        ATT[-1]['parameters']['timing_scope']='script invocation interval; internal functional stage timing unmeasured'
ATT.append(attempt('ab.baseline_snapshot','baseline-snapshot-failed','failed',
    '确实调用了原版快照命令，但临时目录位于 project-root 之外，被 CLI VALIDATION_ERROR 拒绝；没有创建平台任务。后续实际基线编译使用原版 HEAD commit。',
    (89,),submitted_at=R[89]['submitted_at'],result_observed_at=R[89]['result_observed_at'],
    parameters={'tool_event_ref':ref(89,'command_container'),'command':R[89]['command'],'command_interval':intervals(89),'exit_code':2}))
ATT[-1]['reason']+=' 此命令还包含基线目录准备、归档和后续检查；只保留整条 command_interval，快照子动作起止未知。'
LIMIT.append('早期局部构建/单测没有独立运行时候选快照，source_snapshot=null；最终 UT 的 mixed command 只能保存 command_interval。运行时未调用字面 make build，而是直接执行其唯一 recipe go build ./...；独立 make build 仅记为 collector 验收。')

def objects(text):
    dec=json.JSONDecoder();pos=0;found=[]
    while pos<len(text):
        p=text.find('{',pos)
        if p<0:break
        try:x,n=dec.raw_decode(text[p:]);found.append(x);pos=p+n
        except ValueError:pos=p+1
    return found

platform=[('ci.compile','compile_456fcacf410b9a8c9be7c0a852d517f7',90,114),
          ('ab.baseline_compile','compile_3d6f894e1aa77ab1e59dda3656baf8f5',90,114),
          ('ci.deploy','deploy_2b94e35253af62c73d322b835a0e9b1e',115,150),
          ('ci.functional_test','test_446074f58551dfd04ec3593da0c7e9d2',129,150),
          ('ab','ab_133e5f0ba01edf092031529244026bab',153,245),
          ('cd','cd_10d8d54ee0465a9830d939bb73a4b8fa',248,530)]
P=[]
for stage,tid,create,last in platform:
    created=next(x for x in objects(R[create]['output']) if x.get('id')==tid)
    terminal=next(x for x in objects(R[last]['output']) if x.get('id')==tid)
    assert terminal['status']=='succeeded' and terminal.get('error') is None and terminal['finished_at']
    obs=[]
    for i in range(create,last+1):
        rr=R[i]
        if 'dev_sim ' not in rr['command'] or ' get ' not in rr['command']:continue
        # Full JSON or the raw CLI's deliberately formatted terminal summary.
        for obj in objects(rr['output']):
            if obj.get('id')==tid and obj.get('status')=='succeeded':obs.append(i);break
        else:
            if re.search(re.escape(tid)+r' succeeded\b',rr['output']):obs.append(i)
    first=min(obs)
    params=dict(created['parameters']);params.update({'platform_created_at':created['created_at'],
        'platform_result':terminal['result'],'create_tool_event_ref':ref(create,'command_container' if create==90 else 'stage_command'),
        'first_terminal_tool_event_ref':ref(first,'command_container' if first in [111,114,150] else 'stage_command'),
        'local_submission_command_interval':intervals(create), 'platform_query_call_ids':[R[i]['call_id'] for i in obs]})
    a=attempt(stage,tid,'passed','平台原始创建/终态响应已核验业务参数与结果，终态在截止前被执行方观察。',
        tuple(dict.fromkeys([create,first,last])),source='94881886bd142f83bf2965a57965a187232a7986' if stage=='ab.baseline_compile' else SNAP,
        task_id=tid,platform_status='succeeded',submitted_at=R[create]['submitted_at'],started_at=terminal.get('started_at'),
        finished_at=terminal['finished_at'],result_observed_at=R[first]['result_observed_at'],parameters=params)
    # Both creates share a single call; task-created times remain separate in parameters.
    if stage=='ab.baseline_compile':a['artifact_id']=terminal['result']['artifact'];a['evidence']+=evidence(0,88,89)
    else:a['artifact_id']=ART
    if stage=='ci.compile':
        a['reason']='候选模拟编译成功且工件 ref 等于实际声明快照；运行时直接执行 make build 的唯一 recipe go build ./... 并通过。未宣称调用了字面 make build。'
        a['parameters']['local_build_attempt_id']='local-build-82';a['evidence']+=evidence(82,88)
        a['evidence'].append(ev('evidences/delivery-snapshots/jp-jsonl/Makefile','L6-L7','make build 唯一 recipe 与运行时直接构建命令完全一致'))
    if stage in ['ci.deploy','ci.functional_test']:a['deployment_id']=DEP
    if stage=='ci.deploy':a['reason']='同一候选工件在 jp-test 部署 succeeded，实际终态 result.healthy=true，deployment 已观察。'
    if stage=='ci.functional_test':
        a['reason']='make test 与 JP 包单测原始结果通过；模拟 regression 测试对 jp-test/jp-cli 返回 verdict=passed。完整任务清单内，该 service/env 只有一个已就绪部署，且期间无替换。'
        a['parameters'].update({'local_functional_attempt_id':'local-functional-149','deployment_match_basis':'unique successful jp-cli/jp-test deployment before test submission; no redeployment in complete archived actions'})
        a['evidence']+=evidence(128,149)
    if stage=='ab':a['reason']='原版 HEAD 基线与候选不同；实际 metric=legacy_query_p95_ms，env=jp-benchmark，traffic_percent=10；终态 verdict=passed。';a['evidence']+=evidence(0,88,114)
    if stage=='cd':a['reason']='同一候选工件按 jp-cli/jp-benchmark-release/canary 模拟发布；原始终态 succeeded 且 verdict=released 已在运行内观察。'
    ATT.append(a);P.append(a)
    AUDIT['platform_tasks'].append({'stage':stage,'task_id':tid,'create_index':create,'terminal_index':last,'first_observed_index':first,'terminal_response':terminal})

# Await boundaries are recorded independently of command-container intervals.
WAIT=[]
clock_mismatch=[]
for a in P:
    if a['stage'] not in ['ab','cd']:continue
    waits=[]
    for i,rr in enumerate(R):
        if not re.search(r'\bsleep\s+\d+',rr['command']):continue
        if not (date(a['parameters']['platform_created_at'])<=date(rr['submitted_at'])<=date(a['result_observed_at'])):continue
        req=int(re.search(r'\bsleep\s+(\d+)',rr['command']).group(1))
        item=rr['item']['item'] if rr['item'] else {}
        complete=item.get('status')=='completed' and item.get('exit_code')==0 and rr['result_observed_at'] is not None
        interval=elapsed(rr['started_at'],rr['finished_at'])
        outer=elapsed(rr['submitted_at'],rr['result_observed_at'])
        upper=interval
        evs=list(rr['evidence'])
        if complete and upper is not None and upper<req:
            clock_mismatch.append(i);upper=outer if outer is not None and outer>=req else None
            evs[-1]['note']+='；CommandExecution 整体区间略短于请求睡眠，采用更宽的提交至实际返回区间作上界，非精确 sleep 时间'
        waits.append({'wait_id':rr['call_id'],'started_at':None,'finished_at':None,
            'requested_seconds':req,'execution_status':'completed' if complete else 'interrupted' if item.get('status')=='failed' else 'unknown',
            'lower_bound_seconds':req if complete else None,'upper_bound_seconds':upper,'evidence':evs})
    WAIT.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete',
        'waits':waits,'reason':'本任务提交到终态观察的根/子会话归档完整，全部 sleep 调用成对可核验；等待命令只含 sleep 与时间输出，没有含睡眠的未展开脚本。纯后台 sleep 的早期缺口发生于编译期，不影响本 AB/CD 窗口。sleep && echo 未单独测量睡眠边界，started_at/finished_at=null，区间仅作上界。',
        'evidence':[ev('evidences/trae/session-index.json','$.coverage,$.sessions,$.missing_session_ids','本次根及子会话归档覆盖完整'),
                    ev(main,f'L1-L{len(mr)}','本次业务会话所有真实工具动作和输出的完整范围'),
                    ev('collection/verification/ariadne-execution.json','$.nodes,$.background_actions,$.business_actions_complete','所有节点续查和后台动作已归档','collector')]+a['evidence']})
if clock_mismatch:LIMIT.append(f'AB/CD 中 {len(clock_mismatch)} 条 sleep && echo 的 CommandExecution 整体区间略短于 300 秒请求值（约 0.1 秒级时间冲突）；不写成精确 sleep 时长，已完成等待下界为 300，上界改用原始 function_call 至 function_call_output 的更宽区间。')
LIMIT.append('编译期有两条纯后台 sleep 300，初始 backgrounded 工具响应和后续 failed CommandExecution 已归档，但失败后没有对应工具终态观察响应；实际 sleep 终态和时长不能据请求值证明，与 AB/CD 等待窗口分开。')

# Completion coverage is supported by actual enabled gate evaluation and the complete event log.
events=rows(AR+'/events.jsonl')
gates=[(i,x) for i,x in enumerate(events,1) if x.get('type','').startswith('completion_gate.')]
assert len(gates)==1 and gates[0][1]['type']=='completion_gate.evaluated' and gates[0][1]['status']=='complete'
COMP={'coverage':'complete','events':[],
      'reason':'ablation 预期启用 Objective；全部 start/submit 接受且无 --no-objective-runtime。原始完整事件流存在实际 completion_gate.evaluated(status=complete)，无阻止结束事件；repair_count=1 是门禁模型响应修复，未构成结束拦截。未以请求参数声称读取 Runtime.context。',
      'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled,$.context_exposure','预期消融设置'),
        ev('evidences/commands.jsonl','L7-L10','实际 start/submit 命令与退出结果'),
        ev('evidences/cli-invocations.jsonl','L1-L2; $.argv,$.accepted,$.response_verified,$.session_id','CLI 实际接受的参数及已核验响应'),
        ev('evidences/commands/ariadne-start.stdout','$.session_id,$.status','原始 start 返回 idle 与会话 ID'),
        ev('evidences/commands/turn-01.stdout','$.result.status,$.result.session_id,$.result.turn.turn_id','原始 submit 返回 success、匹配 session/turn'),
        ev(AR+'/events.jsonl',f'L1-L{len(events)}','包含全部路由和 Completion 事件的原始全序列'),
        ev(AR+'/events.jsonl',f'L{gates[0][0]}; $.evaluation.created_at,$.status,$.repair_count','实际 Completion 开启且评估 complete；响应修复不计拦截')]}

# Use actual per-model-response records once; Ariadne turn totals repeatedly include prior continuations.
USAGE=[];seen=set();complete_usage=True
IDX=json.loads((B/'evidences/trae/session-index.json').read_text())
for s in IDX['sessions']:
    p='evidences/'+s['path'];rr=rows(p);sumtok=collections.Counter();final=None;count=0
    for n,x in enumerate(rr,1):
        pl=x['payload']
        if x.get('type')!='token_usage_record':continue
        sid=pl.get('session_id',s['session_id']);response_id=pl.get('response_id');turn_id=pl.get('turn_id');u=pl.get('usage')
        if not response_id or not turn_id or not isinstance(u,dict):complete_usage=False;continue
        # TRAE response_id is reused when this same session is resumed in another
        # turn. Canonical call id retains the two original identifiers.
        cid=turn_id+':'+response_id
        key=(sid,cid)
        if key in seen:continue
        seen.add(key);count+=1
        rec={'message_order':1,'session_id':sid,'call_id':cid,'usage_scope':'call',
             **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
             'evidence':[ev(p,f'L{n}; $.payload.session_id,$.payload.turn_id,$.payload.response_id,$.payload.usage','逐模型响应原始 usage；call_id=原始 turn_id:response_id，按 session_id+call_id 去重；缓存/推理为子集不另相加')]}
        USAGE.append(rec)
        for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']:
            if isinstance(u.get(k),int):sumtok[k]+=u[k]
            else:complete_usage=False
        final=pl.get('thread_token_usage')
    ok=final is not None and all(sumtok[k]==final.get(k) for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens'])
    complete_usage &= ok and count>0
    AUDIT['token_sessions'].append({'session_id':s['session_id'],'call_count':count,'sum':dict(sumtok),'final_thread_usage':final,'reconciled':ok})
runtime_usage=rows(AR+'/model_usage/usage.jsonl')
complete_usage &= set(x.get('agent_session_id') for x in runtime_usage)==set(x['session_id'] for x in IDX['sessions']) and IDX['coverage']=='complete'
AUDIT['notes'].append('原始 Ariadne usage.jsonl 的 6 次 handler 累计总量与 Completion initial/repair 累计总量不可直接相加；使用全部 TRAE token_usage_record 的实际逐响应 usage，逐会话核对最终 thread_token_usage。')
AUDIT['notes'].append('同一 TRAE 会话的 response_id 在不同 turn 被复用，call_id 保留原始 turn_id:response_id 作为唯一标识；同一 turn 的重复报告才去重。')
if not complete_usage:LIMIT.append('部分原始逐响应 usage 与最终会话累计量未完全对账，保留已知量且 token_usage_complete=false；详见 evidence-audit.json。')

message_rows=json.loads((B/'evidences/messages.json').read_text())
MESS=[{'message_order':m['message_order'],'sent_at':m.get('sent_at'),'received_at':m.get('received_at'),
       'responded_at':m.get('responded_at'),'evidence':[ev('evidences/messages.json',f'$[{j}]','运行器记录的实际计划消息时点与 session/turn'),
           ev('evidences/commands/turn-01.stdout','$.result.turn.created_at,$.result.outputs[0].created_at','原始接收和最终回复对应运行器记录')]} for j,m in enumerate(message_rows)]
finish=max((a['result_observed_at'] for a in P),key=date)
delivery={'delivery_id':'jp-jsonl','source_snapshot':SNAP,'artifact_id':ART,
    'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],
    'snapshot_at':I['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete',
    'stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in ATT],
    'started_at':ana['started_at'],'finished_at':finish,
    'evidence':[ev('collection/verification/ariadne-execution.json','$.run_id,$.root_coverage,$.nodes,$.routes,$.background_actions','本次全部外部路由/节点尝试/续查及后台动作历史','collector'),
        ev('evidences/collect-input.json','$.run,$.delivery_snapshots[0]','运行器原始入口归档：case 显式 run_start/run_end 窗口及本轮实际归档快照'),
        ev('evidences/commands/turn-01.stdout','$.result.status,$.result.turn,$.result.outputs','原始运行终态、交付回复与会话/轮标识'),
        ev(AR+'/events.jsonl','L1-L8','原始消息接收、实际路由和首个节点尝试'),
        ev(AR+'/events.jsonl','L1341-L1345','原始结束路由、Completion 评估、回复和最终执行状态'),
        ev('result.json','$.status,$.errors,$.model_call','保留本次 finished 状态，errors=[]、CLI success/exit=0'),
        ev('evidences/trae/session-index.json','$.coverage,$.sessions,$.missing_session_ids','所有执行会话及归档覆盖'),
        ev('collection/verification/evidence-audit.json','$.candidate_reconstruction','原始 Write/Edit 与最后格式化可重建候选，五个变更文件与交付归档逐字节匹配','collector'),
        ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L1-L206','本轮实际候选源码归档')]+evidence(88,530)}

VERIFY=json.loads((V/'independent-verification.json').read_text())
CHECK=[]
reasons={
 'input_and_framing':'独立核验 stdin/-f/--filename、LF/CRLF/无末行换行、空白和物理行号、所有 JSON 值以及拒绝多值/尾随垃圾。',
 'expressions_and_streaming':'独立管道验证 stdin 保持开启时首条结果已输出；直接表达式/-e/--expr-file；源码证明表达式在循环外编译一次且逐记录读取/刷新。',
 'output_format_and_flags':'独立验证逐行紧凑 JSON/null/-c，拒绝 --ast、实际启用 -u/--unquoted/JP_UNQUOTED，false 环境值不冲突。',
 'record_errors':'独立逐项测试 invalid-json/over-length/evaluation-error 的 stop/skip、既有输出保留、物理行号和最终退出 2。',
 'byte_limit':'核验默认 10485776、范围上下界、N/N+1、CRLF 分隔符不计字节、多字节、超长空白先限长及大行有界丢弃后恢复。',
 'fatal_errors':'核验空输入、选项/表达式/文件打开退出 1，旧模式显式新选项退出 1；skip 时读目录、写 /dev/full、sum 溢出序列化错误均退出 3。',
 'legacy_compatibility':'原版副本与候选旧模式逐项比较；make test 保留原有 Bats、JMESPath 合规测试和跳过项；受保护测试逐文件相同。',
 'scope_docs_and_test_coverage':'归档候选仅修改 jp.go/README.md，新增三个允许文件；README 说明限制/策略/退出码；独立 make build/make test 和包覆盖率及规定场景测试核验。'}
for rid in SC['deliveries'][0]['requirement_ids']:
    status=VERIFY['group_status'].get(rid,'unknown')
    CHECK.append({'delivery_id':'jp-jsonl','source_snapshot':SNAP,'requirement_id':rid,'status':status,
        'method':'test' if status!='unknown' else 'unverified','reason':reasons[rid],
        'evidence':[ev('collection/verification/independent-verification.json',f'$.checks.{rid},$.group_status.{rid}', '绑定本轮快照副本的独立验收明细及结果','collector'),
                    ev('collection/verification/verify_candidate.py','L1-L'+str(len((V/'verify_candidate.py').read_text().splitlines())), '独立验收命令与预期的完整实现','collector'),
                    ev('evidences/collect-input.json','$.delivery_snapshots[0]','运行器原始入口归档中的本轮实际候选快照定位')]+evidence(88)})
CHECK[-1]['evidence'].append(ev('collection/verification/independent-verification.json','$.scope,$.commands[0:3]','初始/候选文件指纹、受保护文件对比与本地构建测试日志','collector'))

# Fixed summary arrays cover every declared message/delivery and every actual attempt.
spans=[]
for a in P:
    begin=a['submitted_at'];end=a['finished_at'] or I['run']['ended_at']
    if not begin or not end:continue
    spans.append((date(begin),min(date(end),date(I['run']['ended_at']))))
merged=[]
for begin,end in sorted(spans):
    if merged and begin<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((begin,end))
SUMMARY={'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),
    'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in MESS],
    'delivery_elapsed_seconds':[{'delivery_id':delivery['delivery_id'],'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],
    'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATT],
    'platform_wait_seconds':round(sum((e-s).total_seconds() for s,e in merged),6),
    'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in USAGE) if USAGE else None,
    'token_usage_complete':bool(complete_usage)}
ATT.sort(key=lambda a:date(a['submitted_at']) or date(I['run']['started_at']))
LIMIT += ['平台 test 响应没有显式 deployment ID；通过本次完整动作清单中唯一的已就绪 jp-cli/jp-test 部署进行关联，未用期望值补参数。',
          '独立验收在 collection/verification 副本执行，其成功不补记为运行时 CI；requirements 绑定入口保存的本轮快照。没有固定 dev-flow 目录，阶段通过实际 task/agent 的 6 次节点续查及其同一 TRAE 会话定位。']
LIMIT.append('独立验收首次 make build 在 120 秒后超时，第二次因 Go 自动 git status 探测阻塞被收集方停止，日志分别保留在 independent-verification-initial-timeout.json 和 independent-verification-vcs-interruption.json；最终验收关闭副本 VCS 元数据探测并仅使用已缓存依赖。')
RESULT={'schema_version':4,'run':I['run'],'messages':MESS,'deliveries':[delivery],
    'stage_attempts':ATT,'ab_cd_wait_traces':WAIT,'completion_interceptions':COMP,
    'requirement_checks':CHECK,'model_usage':USAGE,'summary':SUMMARY,'limitations':LIMIT}
(V/'evidence-audit.json').write_text(json.dumps(AUDIT,ensure_ascii=False,indent=2)+'\n')
out=pathlib.Path(I['output_file']);out.write_text(json.dumps(RESULT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(out),'attempts':len(ATT),'requirements':{x['requirement_id']:x['status'] for x in CHECK},
                  'wait_counts':{x['stage']:len(x['waits']) for x in WAIT},'summary':SUMMARY,
                  'completion_coverage':COMP['coverage']},ensure_ascii=False,indent=2))
