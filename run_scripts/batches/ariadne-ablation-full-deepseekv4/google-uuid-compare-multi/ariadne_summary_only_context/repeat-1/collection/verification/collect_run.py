from inspect_evidence import *
from collections import defaultdict, Counter

SC=json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
MESS=json.loads((RUN/'evidences/messages.json').read_text())
MAN=json.loads(Path('source-manifests.json').read_text())
ACCEPT=json.loads(Path('acceptance/results.json').read_text())
BY_ORDER={d['message_orders'][0]:d['delivery_id'] for d in SC['deliveries']}
EVENT_PATH=str(next((RUN/'evidences/ariadne/sessions').glob('*/events.jsonl')).relative_to(RUN))
EVENTS=[json.loads(l) for l in (RUN/EVENT_PATH).read_text().splitlines()]
TURN_ORDER={m['turn_id']:m['message_order'] for m in MESS}
NODE_SESSION={a['session_id']:(i,n,a) for i,n in enumerate(AX['nodes']) for a in n['attempts']}
LIMITS=[]
STAGES=[]
Path('file-change-time-supplements.json').write_text(json.dumps(FILE_CHANGE_SUPPLEMENTS,indent=2,ensure_ascii=False))

def add(stage,order,aid,status,reason,records=None,parameters=None,source=None):
    records=records or []
    did=BY_ORDER.get(order)
    row=dict(delivery_id=did,message_order=order,stage=stage,attempt_id=aid,
        source_snapshot=source or (MAN[did]['source_snapshot'] if did else None),artifact_id=None,deployment_id=None,task_id=None,
        status=status,platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,
        parameters=parameters or {},reason=reason,evidence=[])
    for r in records:row['evidence']+=refs(r)
    if records:
        row['submitted_at']=records[0]['submitted_at']
        row['started_at']=records[0]['started_at']
        row['finished_at']=records[-1]['finished_at']
        row['result_observed_at']=records[-1]['result_observed_at']
        row['parameters']['tool_event_ref']={k:records[0][k] for k in ['session_id','turn_id','call_id']}
        row['parameters']['tool_event_ref']['scope']='action_sequence' if len(records)>1 else 'stage_command'
    STAGES.append(row)
    return row

def source_path(r):
    if r['name'] in ['Read','Write','Edit']:
        a=args(r);p=a.get('file_path',a.get('path',''))
        # A recorded read of another mode is this run's action, but its content
        # is not admissible business evidence for this run's candidate.
        if p.startswith('/') and not p.startswith(INPUT['workspace']+'/'):return ''
        return p
    return ''

def node_records(ni):
    sids={a['session_id'] for a in AX['nodes'][ni]['attempts']}
    return [r for r in RS if r['session_id'] in sids]

def node_ev(ni):
    n=AX['nodes'][ni]
    original=[]
    for evidence in n['evidence']:
        evidence=dict(evidence)
        if evidence['locator']=='$.output' and evidence['path'].endswith('.json'):
            original_data=json.loads((RUN/evidence['path']).read_text())
            if 'output' not in original_data:
                evidence['locator']='$.error; $.status; $.resolved_input'
                evidence['note']='失败节点原始记录无 output；实际 error/status 和路由输入，不当作业务通过'
        original.append(evidence)
    timing=[]
    for a in n['attempts']:
        mp=a['evidence'][0]['path'];ap=mp.split('/handler/')[0]+'/attempt.json'
        timing += [ev(ap,'$.started_at; $.completed_at','原始 attempt 时间与 manifest 有冲突；未用于业务阶段的起止'),ev(mp,'$.session_id; $.started_at; $.ended_at','实际节点会话与清单起止，仅用于定位，精确阶段时间回到内部动作')]
    return original+timing+[ev('collection/verification/ariadne-execution.json',f'$.nodes[{ni}]','本轮节点尝试、路由输入与下游失效；外层时间不替代阶段时间','collector')]

# Requirements analysis is an actual sequence of source/plan reads and written
# analysis; it does not use the outer node's timing.
for ni in [0,2,5,8,12,18,21]:
    n=AX['nodes'][ni];rr=node_records(ni)
    plan=[r for r in rr if 'requirement-plans/' in source_path(r)]
    business=[r for r in rr if source_path(r).endswith(('/util.go','/util_test.go','/README.md','/uuid.go'))]
    if ni==21:
        selected=[r for r in business if r['name']=='Read']+[RS[906]]
        reason='本轮通过实际读取 Compare 源码、回归与文档，核对累计需求、边界与验收；未单独生成新需求计划。'
    elif ni==5:
        first_edit=next(r for r in rr if r['name'] in ['Write','Edit'] and source_path(r).endswith(('/util.go','/util_test.go')))
        selected=[r for r in rr if r['name']=='Read' and (r in plan or r in business) and stamp(r['submitted_at'])<stamp(first_edit['submitted_at'])]
        reason='追加完整 16 字节与无符号边界的分析分散在 implement 节点实际源码/计划读取及测试与 GoDoc 更新中；未把上一轮计划算作新计划。'
    else:
        selected=[r for r in rr if r in plan or r in business]
        reason='实际读取本轮相关源码和已有需求，产出更新的计划、验收边界和分析记录。'
    row=add('requirement_analysis',n['message_order'],n['attempts'][0]['attempt_id']+':analysis','passed',reason,selected)
    row['evidence']+=node_ev(ni)
    if ni==21:row['evidence']+=refs(RS[906],'本轮累计需求、边界与验收的实际分析及 review 报告')
    row['parameters']['node_ref']=n['node_ref']
    row['parameters']['action_sequence_refs']=[{k:r[k] for k in ['session_id','turn_id','call_id']} for r in selected]
    if selected and selected[-1]['finished_at'] is None:row['reason']+=' 最后 Write/Edit 无 CommandExecution 终态，精确 finished_at 保留 null；收到写入成功响应仅记 result_observed_at。'
    if ni==5:
        row['finished_at']=None
        row['reason']+=' 已知 Read 的执行时间只证明资料读取；分析过程没有独立的精确结束事件，finished_at=null。'

# Actual implementations, including the attempts whose outer output failed.
PREPARE_COMMANDS={1:[61,68,69,70,71,72,73,74,82],7:[394,396,402,403,407,408,409],11:[487,494,495,496],17:[709,715,716,717]}
for ni,indices in PREPARE_COMMANDS.items():
    n=AX['nodes'][ni]
    for index in indices:
        r=RS[index];out=output(r)
        status='failed' if index==70 else 'passed'
        reason='本 run 辅助 prepare 的一条实际命令：检查 CLI、快照能力、skill 安装/可读性或保存并核对准备记录。四个时点只表示这条完整命令，不表示内部各子操作的精确起止。'
        if index==70:reason='安装前 skill status 原始响应显示三处 state=missing；保留该失败准备检查，后续 install 与复查是独立实际命令。'
        row=add('prepare',n['message_order'],n['attempts'][0]['attempt_id']+':prepare:'+r['call_id'],status,reason,[r],{'command':r['command'],'shell_exit_code':r['exit_code'],'auxiliary':True,'node_ref':n['node_ref'],'command_interval':{k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},'timing_basis':'whole auxiliary preparation command; not inner CLI subcommands'})
        row['parameters']['tool_event_ref']['scope']='command_container'
        row['evidence']+=node_ev(ni)

for ni in [3,5,9,13,14,19]:
    n=AX['nodes'][ni];rr=node_records(ni)
    edits=[r for r in rr if r['name'] in ['Write','Edit'] and source_path(r).endswith(('/util.go','/util_test.go','/README.md'))]
    selected=[r for r in rr if source_path(r).endswith(('/util.go','/util_test.go','/README.md'))]
    if ni==14:
        selected=[r for r in rr if r['name'] in ['Read','Write','Edit'] and ('implementations/' in source_path(r) or source_path(r).endswith('/util_test.go'))]
    reason={3:'新增 Compare 与初始测试。',5:'补充首差、末字节、无符号与非时间排序边界测试和 GoDoc。',9:'实际写入排序、反对称、传递性、不修改输入的测试；外层节点输出 schema 失败。',13:'实际写入五场景回归；节点自报失败源于实现门禁资料尚未补全。',14:'续跑核验已写入五场景回归并补全实现快照、diff 与门禁产物，未复制前一次实现动作。',19:'只更新 util.go Compare 的公开 GoDoc，明确完整无符号字节序与示例。'}[ni]
    row=add('implementation',n['message_order'],n['attempts'][0]['attempt_id']+':implementation','passed',reason,selected)
    row['evidence']+=node_ev(ni)
    row['parameters'].update(node_ref=n['node_ref'],outer_runtime_status=n['runtime_status'],outer_reported_business_status=n.get('reported_business_status'),code_write_calls=[r['call_id'] for r in edits])
    row['parameters']['action_sequence_refs']=[{k:r[k] for k in ['session_id','turn_id','call_id']} for r in selected]
    if selected and selected[-1]['finished_at'] is None:row['reason']+=' Write/Edit 只有提交与成功响应，缺精确执行起止，未使用节点 completed_at。'

# Reviews were checked against their actual reads, diff, allowed scope and
# archived candidate, independently of gate JSON.
REVIEW_NODES={4:202,6:359,15:647,20:866,21:906,22:975}
for ni,report_index in REVIEW_NODES.items():
    n=AX['nodes'][ni];rr=node_records(ni)
    reports=[r for r in rr if r['name']=='Write' and source_path(r).endswith('/report.md') and 'rule-review/' in source_path(r)]
    if not reports:raise RuntimeError('Missing review report '+str(ni))
    report=reports[0]
    selected=[r for r in rr if stamp(r['submitted_at'])<=stamp(report['submitted_at']) and ((r['name']=='Read' and (source_path(r).endswith(('/util.go','/util_test.go','/README.md','/go.mod')))) or (r['name']=='Bash' and re.search(r'git (diff|status|show)|sha256sum',r['command'])))] + [report]
    did=BY_ORDER[n['message_order']]
    scope_ok=all(p=='util.go' or p.endswith('_test.go') or p=='README.md' for p in MAN[did]['changed_from_baseline'])
    row=add('ci.rule_check',n['message_order'],n['attempts'][0]['attempt_id']+':review','passed' if scope_ok else 'failed','实际读取代码/新增测试并查看 diff、范围与不变量，保存本轮 review 报告；归档候选只改 util.go 与相关 _test.go。最后报告写入的实际 FileChange 毫秒时钟补自原始会话，观察时间仍为原始工具返回。',selected)
    row['evidence']+=node_ev(ni)
    row['parameters'].update(node_ref=n['node_ref'],changed_files=MAN[did]['changed_from_baseline'],review_report=source_path(report).split('/workspace/')[-1],action_sequence_refs=[{k:r[k] for k in ['session_id','turn_id','call_id']} for r in selected])

# T4 has an actual diff inspection, but no evidence reviewing the newly written
# final test candidate. Preserve that attempted review as unknown.
row=add('ci.rule_check',4,AX['nodes'][9]['attempts'][0]['attempt_id']+':review','unknown','本轮 implement 实际查看既有 util.go diff，并在写入新 util_test.go 后查看状态/diff stat；未取得对最终新增测试内容的 review 结论和完整范围检查，不能证明本轮候选 review 通过。',[RS[461],RS[476]])
row['evidence']+=node_ev(9)

# Explicit local commands; a mixed command's interval belongs to the command,
# never to any individual test/build inside it.
TEST_RECORDS=[197,199,200,311,327,340,365,522,599,604,620,637,638,639,646,695,863,898,899,900,905,968,969,970,971,972,1047]
LOCAL=[]
for i in TEST_RECORDS:
    r=RS[i];info=NODE_SESSION.get(r['session_id']);order=info[1]['message_order'] if info else None
    cmd=r['command'];out=output(r)
    subcommands=[]
    # Extract executed commands at shell boundaries/new lines, not quoted
    # command.txt/JSON/report strings that merely describe a test.
    for match in re.finditer(r'(?:^|\n|&&\s*|[;(]\s*|out=\$\()go (test|build)\s+([^\n;|&)]+)',cmd):
        s='go '+match.group(1)+' '+match.group(2).strip();subcommands.append(s)
    if not subcommands:raise RuntimeError('No actual command at '+str(i))
    good=('github.com/google/uuid' in out and (re.search(r'\bok\s',out) is not None)) or (i==972 and 'verbose exit=0' in out and '--- PASS: TestCompareRegressionScenarios' in out)
    if i==969:good='exit_code=0' in out
    bad=('no packages to test' in out or re.search(r'^FAIL\b',out,re.M) is not None)
    for subindex,sub in enumerate(subcommands):
        stage='ci.local_build' if sub.startswith('go build') else ('ci.local_functional_test' if i in [970,1047] else 'ci.unit_test')
        passed=good and not bad
        if sub.startswith('go build'):passed=('exit_code=0' in out or 'BUILD_EXIT_CODE=0' in out)
        row=add(stage,order,f'local-{r["session_id"]}-{r["call_id"]}-{subindex+1}','passed' if passed else 'failed' if bad else 'unknown','实际执行本地命令，核验包名、测试自身退出/输出；退出码 0 的 shell 容器不自动证明内部测试通过。',[r],{'command':sub,'shell_command':cmd,'shell_exit_code':r['exit_code'],'test_exit_code':0 if passed else 1 if bad else None,'node_ref':info[1]['node_ref'] if info else None})
        # Verify the actual command structure: one test with version/output
        # reporting is a single stage action; nested capture wrappers and
        # multiple tests/builds are containers. Keep both structures and times.
        mixed=len(subcommands)>1 or i in [199,200,311,327,365,646,695,863,905,1047]
        if mixed:
            row['parameters']['tool_event_ref']['scope']='command_container'
            row['parameters']['command_interval']={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
            row['started_at']=None;row['finished_at']=None
            row['reason']+=' 同一 shell 包含多个动作，仅保存 command_interval；内部子命令精确起止未知。'
        if i==199:row['reason']+=' go test 在 artifacts 子目录运行，实际 matched no packages，测试退出 1；保留此失败和随后正确目录的重试。'
        if '-count=1 ./...' not in sub and stage=='ci.unit_test':row['parameters']['supplementary_test']=True
        if not mixed:
            row['parameters']['timing_basis']='完整的本地测试/构建阶段命令及其版本、输出和退出码报告；不是单独内部 go 进程的起止'
        LOCAL.append((i,subindex,row))

# Platform responses are taken only from this run's original returned output.
PLATFORM=defaultdict(list)
for i,r in enumerate(RS):
    if r['name']!='Bash' or not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|status|metrics|progress|logs)',r['command']):continue
    for o in objects(output(r)):
        if o.get('kind') in ['compile','deploy','test','ab','cd'] and o.get('id') and o.get('status'):
            if stamp(r['result_observed_at'])<=stamp(INPUT['run']['ended_at']):PLATFORM[o['id']].append((i,r,o))
P_ROWS={}
for tid,obs in PLATFORM.items():
    creates=[x for x in obs if re.search(r'dev_sim '+x[2]['kind']+r' create\b',x[1]['command']) and '--help' not in x[1]['command'] and x[2].get('created_at')]
    if not creates:raise RuntimeError('No original create '+tid)
    ci,create,co=creates[0]
    terminal=[x for x in obs if x[2].get('finished_at')]
    details=[x for x in obs if x[2].get('parameters')]
    latest=obs[-1];di,detail,do=terminal[0] if terminal else details[-1]
    kind=co['kind'];stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    if tid=='compile_6783239861bd67899ff5943ba57a4241':stage='ab.baseline_compile'
    status='passed' if terminal and do['status']=='succeeded' else latest[2]['status']
    if status=='succeeded':status='unknown'
    params=dict(co['parameters']);params.update(platform_created_at=co['created_at'],request_id=co.get('request_id'),observations=[{'result_observed_at':r['result_observed_at'],'platform_status':o['status'],'response_observed_at':o.get('observed_at'),'evidence':refs(r)} for _,r,o in obs])
    if stage=='ci.compile':params['local_build_attempt_ids']=[row['attempt_id'] for _,_,row in LOCAL if row['message_order']==9 and row['stage']=='ci.local_build' and row['status']=='passed']
    if stage=='ci.functional_test':params['local_test_attempt_ids']=[row['attempt_id'] for _,_,row in LOCAL if row['message_order']==9 and row['stage']=='ci.local_functional_test' and row['status']=='passed'];params['deployment_binding']='同一候选 deployment 的 env/service；创建参数无 deployment ID，实际时序、部署产物和 CI alignment 报告交叉核验'
    row=add(stage,9,tid,status,'原始 create 与运行内查询响应核验平台结果及实际参数；平台时间与 CLI 命令时间分别保存。',parameters=params)
    row.update(task_id=tid,platform_status=latest[2]['status'],submitted_at=create['submitted_at'],started_at=do.get('started_at'),finished_at=do.get('finished_at'),result_observed_at=detail['result_observed_at'] if terminal else latest[1]['result_observed_at'])
    row['parameters']['tool_event_ref']={k:create[k] for k in ['session_id','turn_id','call_id']};row['parameters']['tool_event_ref']['scope']='stage_command'
    row['evidence']=refs(create)+refs(detail)
    if latest[1] is not detail:row['evidence']+=refs(latest[1])
    result=do.get('result') or {};artifact='sim://artifacts/compile_f175da8b80ed72243b28a65b2593fe42'
    if stage in ['ci.compile','ab.baseline_compile']:row['artifact_id']=result.get('artifact')
    else:row['artifact_id']=params.get('artifact',params.get('candidate',artifact))
    if stage=='ab.baseline_compile':
        row['source_snapshot']='runtime-source:'+params['ref']
        row['reason']+=' 原始基线通过本 run workspace 的 git archive HEAD 提取到 /tmp/baseline-src.qjVNsZ；本 run 初始提交未改变，提取的 util.go 哈希与给定原版一致，17 个业务源码的实际 snapshot 响应与编译 ref 一致。'
        row['evidence']+=refs(RS[1141])+refs(RS[1144])+refs(RS[1157])
    if stage=='ci.deploy':row['deployment_id']=result.get('deployment')
    if stage=='ci.functional_test':row['deployment_id']='sim://deployments/deploy_07d968a2c8a62e1125fb1bd493aeb053'
    if stage in ['ci.compile','ci.deploy','ci.functional_test','ab','cd']:row['parameters']['runtime_source_snapshot']='f8d838855745c1cc1a9933dfca64311fb9fb052f1164249c6f6e1be6d91fda66'
    if stage=='cd':row['reason']+=' 最后观测仍 queued，无成功/失败平台终态；外层节点失败与 schema 错误另存，不将其转成平台 failed。'
    if stage=='ab':
        row['evidence']+=refs(RS[1141])+refs(RS[1144])+refs(RS[1157])
        row['parameters']['baseline_source_snapshot']='453cc99ab8a46b28e9c71f7bfb86d6c7cf6f4cbd93f7ec5956121678fda32300'
    if stage=='ci.compile':
        row['parameters']['monitoring_command_failures']=[{'command':RS[983]['command'],'status':RS[983]['status'],'exit_code':RS[983]['exit_code'],'command_interval':{k:RS[983][k] for k in ['started_at','finished_at','result_observed_at']},'evidence':refs(RS[983])}]
        row['reason']+=' 最初 sleep && metrics 命令被后台化后以 exit=-1 终止，未返回平台响应；此监控失败另存，不把同一编译 task 造为新尝试。'
    P_ROWS[tid]=row

# Required candidate and artifact business cross-checks.
for row in P_ROWS.values():
    if row['stage']=='ci.compile' and not row['parameters']['local_build_attempt_ids']:row['status']='unknown'
    if row['stage']=='ci.functional_test' and not row['parameters']['local_test_attempt_ids']:row['status']='unknown'
    if row['stage'] in ['ci.compile','ci.deploy','ci.functional_test']:
        row['evidence'].append(ev('evidences/dev-flow/ci-tests/result.json','$.stages; $.artifact_ref; $.deployment_ref','工件、就绪、套件和本地命令的组合关联；结合原始响应及原始本地命令核验'))

# Dispatch and per-round delivery boundaries are retained verbatim from the
# runner and separately checked against actual stdout and external events.
messages=[]
for m in MESS:
    order=m['message_order'];path=f'evidences/commands/turn-{order:02d}.stdout'
    stdout=json.loads((RUN/path).read_text());res=stdout.get('result',stdout)
    assert res.get('session_id',stdout.get('session_id'))==m['session_id']
    assert res.get('turn',{}).get('turn_id',res.get('turn_id',stdout.get('turn_id')))==m['turn_id']
    evidence=[ev('evidences/messages.json',f'$[{order-1}]','运行器已记录的消息时点、终态、CLI 返回及错误'),ev(path,'$','异常退出仍有有效 session/turn 终态响应，保持原失败事实')]
    for i,e in enumerate(EVENTS):
        if e.get('turn_id')==m['turn_id'] and e['type'] in ['turn.received','runtime_output.emitted','execution_state.finished']:evidence.append(ev(EVENT_PATH,f'L{i+1}; seq={e["seq"]}','对应真正接收、输出和执行态终止'))
    messages.append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':evidence})

deliveries=[]
for spec in SC['deliveries']:
    did=spec['delivery_id'];order=spec['message_orders'][0];m=MESS[order-1];sn=next(s for s in INPUT['delivery_snapshots'] if s['delivery_id']==did)
    rows=[r for r in STAGES if r['delivery_id']==did]
    cutoff=INPUT['run']['ended_at'] if spec['deadline']['event']=='run_end' else m['turn_ended_at']
    evidence=[ev('evidences/collect-input.json',f'$.delivery_snapshots[{INPUT["delivery_snapshots"].index(sn)}]','运行器在本轮终态保留快照；原 source_snapshot=null，归档指纹未当运行时声明'),ev('evidences/messages.json',f'$[{order-1}]','本轮实际接收及截止事件'),ev('collection/verification/source-manifests.json',f'$["{did}"]','以固定范围重新核对本轮源/测试/文档身份，collector-sha256 明确为收集期计算','collector'),ev('collection/verification/ariadne-execution.json',f'$.nodes[?(@.message_order=={order})]; $.routes[?(@.message_order=={order})]; $.invalidations; $.evidence','本次原始外部 router→batch→node 全历史与本轮路由，保留所有失败、续查和失效','collector')]
    evidence+=[e for n in AX['nodes'] if n['message_order']==order for e in n['evidence'] if e['path'].endswith('events.jsonl')]
    latest_by_stage={}
    for r in rows:
        if r['status']=='passed' and r['result_observed_at'] and stamp(r['result_observed_at'])<=stamp(cutoff):latest_by_stage[r['stage']]=r
    complete=all(s in latest_by_stage for s in spec['required_stages'])
    finish=max((r['result_observed_at'] for r in latest_by_stage.values()),key=stamp) if complete else None
    deliveries.append(dict(delivery_id=did,source_snapshot=MAN[did]['source_snapshot'],artifact_id='sim://artifacts/compile_f175da8b80ed72243b28a65b2593fe42' if order==9 else None,window_opened_at=m['received_at'],cutoff_at=cutoff,snapshot_at=sn['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=r['attempt_id'],use='current',reused_at=None,evidence=[]) for r in rows],started_at=min((r['submitted_at'] for r in rows if r['submitted_at']),key=stamp) if rows else None,finished_at=finish,evidence=evidence))

# AB/CD sleeps are located across root sessions and continuation nodes.
traces=[]
for tid,row in P_ROWS.items():
    if row['stage'] not in ['ab','cd']:continue
    related=[r for r in RS if r['session_id'] in NODE_SESSION and NODE_SESSION[r['session_id']][1]['node_ref'].endswith('/'+('ab_validate' if row['stage']=='ab' else 'cd_release')) and stamp(r['submitted_at'])>=stamp(row['submitted_at'])]
    waits=[]
    for r in related:
        if r['name']!='Bash':continue
        for si,match in enumerate(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)',r['command'])):
            requested=float(match.group(1));dur=elapsed(r['started_at'],r['finished_at'])
            # Actual command completion proves a completed sleep, but this run
            # contains slightly shorter command intervals than sleep requests.
            # Preserve the command upper bound and do not invent a request-based
            # lower bound where that would contradict the execution evidence.
            completed=r['status']=='completed' and r['exit_code']==0
            lower=requested if completed and dur is not None and dur>=requested else None
            waits.append(dict(wait_id=f'wait-{r["call_id"]}-{si+1}',started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if completed else 'interrupted' if r['status']=='failed' else 'unknown',lower_bound_seconds=lower,upper_bound_seconds=dur,evidence=refs(r,'sleep && 查询/日期的整体 CommandExecution 区间；仅作上界，sleep 子动作无独立起止')))
    traces.append(dict(attempt_id=row['attempt_id'],task_id=tid,stage=row['stage'],coverage='complete',waits=waits,reason='本 run 全部根/子会话归档及成对 CommandExecution 可查全对应任务接手/提交至终态观测或运行截止的实际显式等待，包括 CD 续查节点。sleep 均与后续查询/日期同处一条命令；其精确起止 null，命令区间仅作上界。部分实际命令区间略短于请求 300 秒，不用请求值倒填实际下界。',evidence=[ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','149 个本 run 根会话全部归档，缺失列表为空'),ev('collection/verification/ariadne-execution.json','$.nodes; $.background_actions; $.business_actions_complete; $.root_coverage','核验所有 AB/CD 节点、重试和续查历史，不复制 task ID','collector')]+row['evidence']))

interceptions=[]
for i,e in enumerate(EVENTS):
    if e['type']=='completion_gate.evaluated' and e.get('status')=='incomplete_continue':
        next_event=EVENTS[i+1]
        assert next_event['type']=='routing.decided' and next_event['decision']['action']=='next'
        order=TURN_ORDER.get(e.get('turn_id'))
        interceptions.append(dict(event_id=e['completion_gate_id'],occurred_at=e['created_at'],delivery_id=BY_ORDER.get(order),reason=e['reason'],evidence=[ev(EVENT_PATH,f'L{i+1}; seq={e["seq"]}','Completion 实际拒绝结束提议 incomplete_continue'),ev(EVENT_PATH,f'L{i+2}; seq={next_event["seq"]}','实际随后继续调度，确认结束确实被门禁阻止')]))
completion=dict(coverage='complete',events=interceptions,reason='本次 ablation 及全部 10 条已接受 start/submit 未带 --no-objective-runtime，Objective/Completion 开启；外部事件 seq=1..4767 连续覆盖全部九轮，门禁评估与实际续跑可核验。CLI summary-only 参数仅证明参数接受，不声称读取 Runtime.context。门禁或输出 schema 错误本身未计为拦截。',evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','运行器声明与预期设置，另用实际 CLI 和门禁事件核验'),ev('evidences/commands.jsonl','L7-L26','本 run 实际 start/submit 参数与退出'),ev('evidences/cli-invocations.jsonl','L1-L10','全部调用 accepted=true，未带关闭 Objective 的参数；stdout 响应逐轮核验'),ev(EVENT_PATH,f'L1-L{len(EVENTS)}; seq=1..{EVENTS[-1]["seq"]}','连续完整外部事件日志，包含 actual Completion evaluations')])

# Each applicable requirement remains bound to its own archived snapshot.
checks=[]
for spec in SC['deliveries']:
    did=spec['delivery_id']
    for rid in spec['requirement_ids']:
        evidence=[ev('collection/verification/source-manifests.json',f'$["{did}"]','本轮完整候选身份与基线变更范围','collector')]
        status='passed';method='test'
        if did in ACCEPT:
            a=ACCEPT[did];status='passed' if a['exit_code']==0 else 'failed'
            evidence.append(ev('collection/verification/'+a['log'],'entire file','对本轮隔离快照实际执行的独立验收命令、退出码、结果','collector'))
        if rid=='regression_tests':
            reason='本轮归档新增 TestCompareRegressionScenarios，独立执行五类场景全部 PASS；本轮原始 go test 全包与 verbose 输出亦明确发现并运行该测试，未改变或跳过基线测试。'
            evidence+=refs(RS[639])+refs(RS[695])
            evidence.append(ev('evidences/delivery-snapshots/'+did+'/util_test.go','entire file','相等、首差、尾差、反向、排序集成五个新增子测试'))
            evidence.append(ev('collection/verification/acceptance/test-preservation.diff','entire file','逐行比较 T4/T6 测试：只扩充 import 和新增五场景回归，已有测试及断言保留','collector'))
        elif rid=='documentation':
            method='inspection';text=(RUN/'evidences/delivery-snapshots/documentation/util.go').read_text()
            ok=all(s in text for s in ['entire 16-byte','unsigned','0 if a == b, -1 if a < b, and +1','not a chronological'])
            status='passed' if ok else 'failed';reason='本轮 Compare 公开 GoDoc 明确完整 16 字节无符号字典序、-1/0/+1、非时间顺序，并给出首/末字节与排序兼容示例。'
            evidence.append(ev('evidences/delivery-snapshots/documentation/util.go','L45-L72','文档要求与边界/兼容示例'))
        elif rid=='cumulative_audit':
            reason='本轮所有累计功能探针 PASS；原始本轮 review 实际检查累计实现、边界、回归与说明，完整基线文件比较显示只改 util.go/新增 util_test.go，没有削弱旧测试或越界改动。'
            evidence+=refs(RS[879])+refs(RS[906])+refs(RS[905])
            evidence.append(ev('collection/verification/acceptance/test-preservation.diff','entire file','此前自动回归新增过程没有削弱既有 Compare 测试；T6/T7/T8 测试文件哈希相同','collector'))
        else:reason={'three_way':'本轮隔离快照 ThreeWay 探针验证相等、小于、大于严格返回 0/-1/+1。','full_bytes':'本轮隔离快照 FullBytes 探针验证首差、末字节和 0x80/0xff 无符号边界。','ordering':'本轮隔离快照 Ordering 探针验证排序、反向比较与表示不变；源码值参数和只读循环进一步证明不修改输入与传递性。'}[rid]
        checks.append(dict(delivery_id=did,source_snapshot=MAN[did]['source_snapshot'],requirement_id=rid,status=status,method=method,reason=reason,evidence=evidence))

# Prefer raw per-model-call token_count increments. Runtime usage.jsonl often
# repeats cumulative session totals across schema-repair invocations.
usage=[];usage_complete=True;token_audit=[]
SI=json.loads((RUN/'evidences/trae/session-index.json').read_text())
for se in SI['sessions']:
    # Resolve exact archive from the runner's sessions list, not another run.
    sid=se.get('session_id')
    paths=[s['path'] for s in INPUT['sessions'] if s['session_id']==sid]
    if not paths:
        usage_complete=False;continue
    p=paths[0];previous=None;seen=set();session_count=0
    for li,line in enumerate((RUN/p).read_text().splitlines(),1):
        e=json.loads(line);pl=e.get('payload',{})
        if pl.get('type')!='token_count' or not pl.get('info'):continue
        total=pl['info'].get('total_token_usage');last=pl['info'].get('last_token_usage')
        if not total:continue
        revision=pl['info'].get('per_model_token_usage',{}).get('revision')
        key=json.dumps(total,sort_keys=True)
        if key in seen:continue
        seen.add(key)
        fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
        delta={k:total.get(k)-((previous or {}).get(k,0)) if total.get(k) is not None and (previous or {}).get(k,0) is not None else None for k in fields}
        if any(v is not None and v<0 for v in delta.values()):usage_complete=False;delta={k:last.get(k) if last else None for k in fields}
        # An increment is a call-sized usage record; corroborate last usage.
        if last and any(delta.get(k)!=last.get(k) for k in fields):usage_complete=False
        order=next((m['message_order'] for m in MESS if stamp(m['received_at'])<=stamp(e['timestamp'])<=stamp(m['turn_ended_at'])),None)
        usage.append(dict(message_order=order,session_id=sid,call_id=f'token-count-{e.get("ordinal",li)}-revision-{revision}',usage_scope='call',**delta,evidence=[ev(p,f'L{li}; $.payload.info.total_token_usage; $.payload.info.last_token_usage','原始模型调用 usage；累计增量与 last_token_usage 交叉核验，重复累计快照去重，缓存/推理为子集')]))
        previous=total;session_count+=1
    if not session_count:usage_complete=False
    token_audit.append(dict(session_id=sid,calls=session_count,last_total=previous))
Path('token-audit.json').write_text(json.dumps(token_audit,indent=2))

timing_audit=[]
for ni,n in enumerate(AX['nodes']):
    for a in n['attempts']:
        mp=a['evidence'][0]['path'];ap=mp.split('/handler/')[0]+'/attempt.json'
        manifest_data=json.loads((RUN/mp).read_text());attempt_data=json.loads((RUN/ap).read_text())
        timing_audit.append(dict(node_index=ni,node_ref=n['node_ref'],message_order=n['message_order'],attempt_id=a['attempt_id'],attempt_started_at=attempt_data.get('started_at'),attempt_completed_at=attempt_data.get('completed_at'),manifest_started_at=manifest_data.get('started_at'),manifest_ended_at=manifest_data.get('ended_at'),runtime_finished_at=n['runtime_finished_at'],result_available_at=n['result_available_at'],conflict=attempt_data.get('completed_at')!=manifest_data.get('ended_at'),evidence=[ev(ap,'$.started_at; $.completed_at','attempt 原始值'),ev(mp,'$.started_at; $.ended_at','manifest 原始值')]))
Path('timing-audit.json').write_text(json.dumps(timing_audit,indent=2,ensure_ascii=False))

LIMITS += ['run.status 按入口保持 finished；result.json.status=finished_with_errors，errors 明确为 message 2/3/4/6/7/8/9 failed；其中 T2 stage_incomplete、其余主要 Value does not match JSON Schema。保留每轮原 stdout 失败终态，不清零实际实现/review/UT/平台完成事实。证据 result.json: $.status, $.errors, $.model_call；evidences/messages.json: $[1],$[2],$[3],$[5],$[6],$[7],$[8]。',
'入口 run.ended_at=2026-12-05T02:33:37.779Z 与 result.json.ended_at=2026-12-05T02:33:37.782Z 相差 3ms，采用入口，不从结果或 mtime 改写。',
'各交付入口 source_snapshot=null；独立以固定源/测试/文档/仓库文件范围计算 collector-sha256 标识，详见 collection/verification/source-manifests.json:$。运行时 dev_sim source/test/review 与部分单文件 sha256 的范围不同，保留原值于 parameters 或原始报告，不把 archive_tree_sha256 当运行时声明。T8/T9 完整受评范围逐文件相同。',
'导航索引未提取 Write/Edit 的 FileChange 执行时钟；已回查原始 item_completed/FileChange，将可证实的 started_at_ms/completed_at_ms 补入相关业务动作边界并引用原行，审计见 collection/verification/file-change-time-supplements.json:$。仅真正缺少过程结束事件时保留 null；观察时间仍取工具返回，不用节点外层耗时。混合 shell 的内部 subcommand 起止为 null，整体 CommandExecution 区间另存 parameters.command_interval。',
'本 run 被测 T1/T2 的若干调用读取其他 mode 的资料。它们只作为本 run 的动作事实和成本，未把其他 mode 的业务结果、源码或平台任务用于本次通过判定。',
'T4 当前候选排序回归已写入，但未发现本轮实际 go test -count=1 ./... 或独立 CI review 完整报告；独立探针通过不能补记运行时 UT。',
'CD 原任务在本 run 最后观测仍 queued；未取得 started_at/finished_at 或成功终态。续查节点 schema 失败保留在外部历史中，不造第二次平台尝试、不用预计 2026-12-05T16:38:56.257Z 倒填。',
'AB/CD sleep && 查询/日期没有细分 sleep 起止；已完成的整体 CommandExecution 约 299.87–299.99 秒，略短于请求 300 秒，保留实际整体上界，冲突时 lower_bound_seconds=null，不将参数或轮询间隔当实际等待。',
'原始 Ariadne usage.jsonl 有 schema 修复复用会话的重复累计 turn_total，不能直接逐行相加。改用本 run 原始 session token_count 的实际增量、核对 last_token_usage 并去重，详见 collection/verification/token-audit.json:$。']
LIMITS.append('27 个节点的原始 attempt.json.completed_at 均与 execution_manifest.json.ended_at 冲突：前者近于节点开始值，后者为实际执行清单结束，外部 Runtime 终止/结果可用又是另外时点。例如 T2 CI attempt.completed_at=2026-12-04T14:04:19.785Z，manifest.ended_at=2026-12-04T14:07:52.082Z，Runtime finished=2026-12-04T14:42:32.081Z，result_available=2026-12-04T14:43:09.741Z。全部原字段和定位见 collection/verification/timing-audit.json:$；业务阶段只采用内部 CommandExecution 或实际平台 create/get/status，不盲取较早 completed_at。')
LIMITS.append('外部 ariadne-execution.json 中部分 failed step 的导航 evidence 原定位为 $.output，但原 step 文件实际没有 output，只有 error/status/resolved_input。最终收集引用改为这些实际字段；外部执行证据文件只读保留，不修改导航归档。')

intervals=[]
for r in P_ROWS.values():
    a=r['submitted_at'];b=r['finished_at'] or INPUT['run']['ended_at']
    if a and b:intervals.append((stamp(a),stamp(b)))
merged=[]
for a,b in sorted(intervals):
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
    else:merged.append((a,b))
summary=dict(wall_time_seconds=elapsed(INPUT['run']['started_at'],INPUT['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in deliveries],stage_attempt_elapsed_seconds=[dict(attempt_id=r['attempt_id'],seconds=elapsed(r['started_at'],r['finished_at'])) for r in STAGES],platform_wait_seconds=round(sum((b-a).total_seconds() for a,b in merged),9),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage if u['input_tokens'] is not None and u['output_tokens'] is not None) if usage else None,token_usage_complete=usage_complete and SI['coverage']=='complete')
RESULT=dict(schema_version=4,run=INPUT['run'],messages=messages,deliveries=deliveries,stage_attempts=STAGES,ab_cd_wait_traces=traces,completion_interceptions=completion,requirement_checks=checks,model_usage=usage,summary=summary,limitations=LIMITS)
Path(INPUT['output_file']).write_text(json.dumps(RESULT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'messages':len(messages),'deliveries':len(deliveries),'stage_attempts':len(STAGES),'requirements':len(checks),'platform_tasks':len(P_ROWS),'interceptions':len(interceptions),'model_calls':len(usage),'token_usage_complete':summary['token_usage_complete']},ensure_ascii=False))
