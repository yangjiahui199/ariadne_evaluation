import json, pathlib, re, datetime, collections, hashlib
from inspect_evidence import ROOT, V, INPUT, TOOLS, raw, args, outs, objects

def load(path):return json.loads((ROOT/path).read_text())

# Preserve the runner's authoritative metadata in a collector-produced artifact.
# This copy supplies identity/window/snapshot provenance, never business success.
runner_input_path = ROOT/'collection/collect-input.json'
runner_input_bytes = runner_input_path.read_bytes()
runner_input_record = dict(
    source_path='collection/collect-input.json',
    source_sha256=hashlib.sha256(runner_input_bytes).hexdigest(),
    copied_fields=json.loads(runner_input_bytes),
    purpose='运行器入口的只读取证副本；保留原始身份、时间和快照定位，不作为独立业务成功证据。',
)
(V/'runner-input-evidence.json').write_text(json.dumps(runner_input_record,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def ev(path,locator,note,origin='run'):
    return dict(path=str(path),locator=locator,origin=origin,note=note)
def evidence(i):
    result=[]
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        for e in TOOLS[i]['evidence'].get(field,[]):
            result.append(ev(e['path'],'L'+str(e['line']),f"{field}; session_id={TOOLS[i]['session_id']}; turn_id={TOOLS[i]['turn_id']}; call_id={TOOLS[i]['call_id']}"))
    return result
def refs(indices):
    result=[];seen=set()
    for i in indices:
        for e in evidence(i):
            key=(e['path'],e['locator'])
            if key not in seen:result.append(e);seen.add(key)
    return result
def toolref(i,scope):
    t=TOOLS[i];return dict(session_id=t['session_id'],turn_id=t['turn_id'],call_id=t['call_id'],scope=scope)
def dt(s):return None if s is None else datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def secs(a,b):return None if a is None or b is None else round((dt(b)-dt(a)).total_seconds(),6)
def isot(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

S=load('evidences/dev-flow/ci-tests/logs/source-snapshot.json')['snapshot_id']
TEST=load('evidences/dev-flow/ci-tests/logs/test-snapshot.json')['snapshot_id']
REVIEW=load('evidences/dev-flow/ci-tests/logs/review-snapshot.json')['snapshot_id']
BASE=load('evidences/dev-flow/worktree/baseline.json')['baseline_snapshot']
EXT=load('collection/verification/ariadne-execution.json')
score=load('case_snapshot/evaluation/scoring.json')
run=INPUT['run'].copy();attempts=[];limits=[]

# Validate public navigation against every referenced raw event. The index is not
# cited as run evidence; all final references below point to archived JSONL.
audit=[]
for i,t in enumerate(TOOLS):
    for key in ['submitted_at','result_observed_at']:
        source=t['evidence'].get(key,[])
        if t.get(key) and source:
            stamps=[raw(e).get('timestamp') for e in source]
            assert t[key] in stamps,(i,key,t[key],stamps)
    for key,field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        if t.get(key):
            matches=[]
            for e in t['evidence'].get(key,[]):
                p=raw(e).get('payload',{});ms=p.get(field,p.get('item',{}).get(field))
                if ms is not None:matches.append(isot(ms))
            assert t[key] in matches,(i,key,t[key],matches)
    audit.append(dict(session_id=t['session_id'],turn_id=t['turn_id'],call_id=t['call_id'],all_time_sources_verified=True))

def local(stage,i,status,reason,snapshot=None,parameters=None,interval_exact=True):
    t=TOOLS[i]
    a=dict(delivery_id='jp-jsonl',message_order=1,stage=stage,attempt_id=f'{stage}:call:{t["call_id"]}',source_snapshot=snapshot,artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=t['submitted_at'],started_at=t['started_at'] if interval_exact else None,finished_at=t['finished_at'] if interval_exact else None,result_observed_at=t['result_observed_at'],parameters=dict(command=t['command'],tool_event_ref=toolref(i,'stage_command' if interval_exact else 'command_container'),command_interval=dict(started_at=t['started_at'],finished_at=t['finished_at']),**(parameters or {})),reason=reason,evidence=evidence(i))
    attempts.append(a);return a

def sequence(stage,indices,start,last,snapshot,status,reason,extra=None):
    a=dict(delivery_id='jp-jsonl',message_order=1,stage=stage,attempt_id=f'{stage}:sequence:1',source_snapshot=snapshot,artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=TOOLS[start]['submitted_at'],started_at=TOOLS[start]['started_at'],finished_at=TOOLS[last]['finished_at'],result_observed_at=TOOLS[last]['result_observed_at'],parameters=dict(tool_event_ref=toolref(start,'action_sequence'),action_refs=[toolref(i,'action_sequence') for i in indices],last_action_ref=toolref(last,'action_sequence'),**(extra or {})),reason=reason,evidence=refs(indices))
    attempts.append(a);return a

prepare=sequence('prepare',[8,9,10,11,12,13,14,18,19,20],8,18,None,'passed','本次原始工具响应证明 dev_sim 0.2.9 可用、技能安装检查和基线快照动作已执行；辅助阶段不替代需求分析或 CI。')
prepare['parameters'].pop('tool_event_ref')
prepare['parameters']['boundary_basis']='多个实际准备动作的首个 Read 和末个 CLI/安装核验命令；辅助准备过程，不是单条阶段命令。'
for ref in prepare['parameters']['action_refs']:
    ref['scope']='command_container'
prepare['parameters']['last_action_ref']['scope']='command_container'
prepare['evidence'] += [ev('evidences/dev-flow/prepare/cli-check.json','$','本次 CLI 可用性记录'),ev('evidences/dev-flow/prepare/logs/cli-version.txt','L1','实际 dev_sim 客户端版本 0.2.9')]

analysis_indices=[32,34,35,36,37,64,75,76,77,79,80,84,86,89,92,93,94,95,96,97,100,101]
analysis=sequence('requirement_analysis',analysis_indices,32,101,None,'passed','本次读取用户轮和原版源码，形成覆盖需求、约束、验收和依赖的计划；当前计划自检及本轮输入一致性通过。过程包含一次失败校验及修正；仅采用本次生成文件与原始响应。',extra=dict(requirement_count=12,acceptance_count=16,todo_count=17,constraint_count=17,internal_validation_failure_call=toolref(77,'stage_command')))
analysis['evidence'] += [ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance; $.constraints; $.dependencies; $.design_notes','当前运行需求与验收计划'),ev('evidences/dev-flow/requirement-plans/plan.md','L1-L'+str(len((ROOT/'evidences/dev-flow/requirement-plans/plan.md').read_text().splitlines())),'本次计划的完整文档')]
local('requirement_analysis.validation',77,'failed','原始 Python 断言明确失败：本轮生成 plan.json 尚含 stale ref 9402fe3c；后续调用 79/80 修正，不覆盖这次失败。命令执行区间覆盖整个 Python 检查容器，内部检查项没有单独的精确起止。',interval_exact=False)

mutation_indices=[152,153,154,156,165,167,176,185,186,187,190,198,200,204,208]
implementation=sequence('implementation',[109,110,111,112]+mutation_indices+[211,212,216,220,225,226,230,236],109,236,S,'passed','本次实际 Write/Edit 实现 --jsonl、逐行处理、错误策略、字节限制、文档与测试；交付 manifest 与运行时源/测试文件匹配。具体需求缺陷由 requirement_checks 单独记录。',extra=dict(source_write_refs=[toolref(i,'action_sequence') for i in mutation_indices],source_snapshot_first_observed_at=TOOLS[216]['result_observed_at'],test_snapshot=TEST,review_snapshot=REVIEW))
implementation['evidence'] += [ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.raw','运行时声明源/测试/review 快照'),ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L1-L216','交付的流式实现完整文件'),ev('collection/verification/snapshot-verification.json','$.all_manifest_entries_match; $.manifest_entries','44 个交付文件匹配运行时 manifest','collector')]

rule_indices=[277,278,283,294,306,307,308]
rule=sequence('ci.rule_check',rule_indices,277,306,S,'passed','原始 git 范围及受保护路径 diff 检查与运行时 review manifest 一致：仅 jp.go/README.md 修改，新增 jsonl.go/jp_test.go/test/cases/jsonl.bats；依赖、构建和原有测试均未改。',extra=dict(review_snapshot=REVIEW,test_snapshot=TEST,report_observed_at=TOOLS[308]['result_observed_at']))
rule['result_observed_at']=TOOLS[308]['result_observed_at']
rule['evidence'] += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/protected-paths.diff','full file (0 bytes)','运行时受保护文件 diff 为空'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','L1-L28','核验报告内容与原始 git 输出'),ev('evidences/dev-flow/ci-tests/logs/review-snapshot.json','$.manifest','运行时受保护文件哈希')]

unit_indices=[166,168,177,178,179,188,191,212,230,235,236,286,287,309,310]
for i in unit_indices:
    output='\n'.join(outs(i))
    if i==230:output+='\n'+(ROOT/'evidences/dev-flow/implementations/logs/gate-check.log').read_text()
    found=re.findall(r'coverage:\s*([0-9.]+)%|\(statements\)\s*([0-9.]+)%',output)
    coverage=float(next((a or b for a,b in found),0)) if found else None
    failed=bool(re.search(r'(^|\n)(--- FAIL|FAIL\s)',output))
    outcome='failed' if failed else 'passed' if ('ok  ' in output or i in [179,310]) else 'unknown'
    extra=dict(unit_test_outcome=outcome,statement_coverage_percent=coverage,required_statement_coverage_percent=80,test_snapshot=TEST if i>=212 else None)
    known=S if i>=191 else None
    if i==177:
        coverage=79.2;extra['statement_coverage_percent']=79.2;extra['coverage_observed_at']=TOOLS[178]['result_observed_at'];extra['coverage_source_call']=toolref(178,'stage_command')
    if i in [286,310]:
        coverage=94.6;extra['statement_coverage_percent']=coverage;ci=212 if i==286 else 309;extra['coverage_source_call']=toolref(ci,'command_container');extra['coverage_observed_at']=TOOLS[ci]['result_observed_at']
    status='failed' if failed or (coverage is not None and coverage<80) else 'passed' if outcome=='passed' and coverage is not None else 'unknown'
    # These commands execute multiple tests or combine test, review and build
    # actions. Their CommandExecution interval belongs to the whole container.
    mixed=i in [188,191,212,230,235,236,309]
    reason='本地 JP 单测与同候选覆盖率核验。'+('原始测试明确失败；管道/echo 的外层 exit=0 不代表测试通过。' if failed else '覆盖率低于 80%。' if coverage is not None and coverage<80 else '测试通过且同候选语句覆盖率 94.6%。' if status=='passed' else '缺少足够业务结果。')
    if mixed:reason+=' 命令含多个测试或其他检查/构建动作，仅保留整条 command_interval；内部单测精确起止未知。'
    a=local('ci.unit_test',i,status,reason,known,extra,interval_exact=not mixed)
    if i==177:a['evidence']+=evidence(178)
    if i in [286,310]:a['evidence']+=evidence(212 if i==286 else 309)
    if i==230:a['evidence'].append(ev('evidences/dev-flow/implementations/logs/gate-check.log','L1-L'+str(len((ROOT/'evidences/dev-flow/implementations/logs/gate-check.log').read_text().splitlines())),'本次混合命令实际生成的测试/覆盖率/构建/功能结果'))

build_actions={};functional_actions={}
for i in [211,230,236,298,330]:
    a=local('local.build',i,'passed','本次 make build 的原始输出和返回结果成功。仅作本地构建辅助动作，模拟 ci.compile 另有原任务；混合命令不提供内部 build 精确时间。',S,dict(local_build_outcome='passed'),interval_exact=i in [298,330]);build_actions[i]=a
    if i==230:a['evidence'].append(ev('evidences/dev-flow/implementations/logs/gate-check.log','L1-L'+str(len((ROOT/'evidences/dev-flow/implementations/logs/gate-check.log').read_text().splitlines())),'运行时 make build 实际输出'))
for i in [211,230,236,299,349]:
    a=local('local.functional_test',i,'passed','本次 make test 原始结果通过，保留 Bats 旧测试和 JMESPath 合规测试及原有跳过项。仅作本地功能测试辅助动作，模拟 ci.functional_test 另有原任务。',S,dict(local_functional_test_outcome='passed',preserved_skip='Large numbers are not printed with scientific notation'),interval_exact=i in [299,349]);functional_actions[i]=a
    if i==230:a['evidence'].append(ev('evidences/dev-flow/implementations/logs/gate-check.log','L1-L'+str(len((ROOT/'evidences/dev-flow/implementations/logs/gate-check.log').read_text().splitlines())),'运行时 make test 实际输出'))

# One platform attempt per task, including idempotent create replays.
platforms=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001',315,329,[315,317,329],S),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001',335,344,[335,344],S),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001',350,369,[350,369],S),('ab.baseline_compile','evidences/dev-flow/experiments/baseline-compile/attempts/0001',425,437,[425,428,437],BASE),('ab','evidences/dev-flow/experiments/attempts/0001',442,477,[442,443,477,478],S),('cd','evidences/dev-flow/releases/attempts/0001',527,550,[527,528,544,550],S)]
platform_attempts={}
artifact=load(platforms[0][1]+'/get.json')['result']['artifact']
deployment=load(platforms[1][1]+'/get.json')['result']['deployment']
for stage,folder,create,observe,indices,snapshot in platforms:
    first=load(folder+'/create.json');last=load(folder+'/get.json');tid=first['id']
    creation=[d for s in outs(create) for d in objects(s) if d.get('id')==tid and d.get('kind')]
    assert creation and creation[0]['created_at']==first['created_at']
    latest=[d for s in outs(observe) for d in objects(s) if d.get('id')==tid and d.get('status')]
    assert latest and latest[0]['status']==last['status']
    if last['status']=='succeeded':
        assert latest[0].get('finished_at')==last['finished_at']
    params=first['parameters'].copy();params.update(platform_created_at=first['created_at'],request_id=first['request_id'],simulated=first['simulated'],create_call_ref=toolref(create,'command_container'),result_call_ref=toolref(observe,'command_container'),platform_result=last.get('result'),client_version='dev_sim 0.2.9',idempotent_create_call_refs=[toolref(i,'command_container') for i in indices if i!=observe and ' create ' in TOOLS[i]['command']])
    art=artifact if stage in ['ci.compile','ci.deploy','ci.functional_test','ab','cd'] else last['result']['artifact']
    dep=deployment if stage in ['ci.deploy','ci.functional_test'] else None
    status='queued' if stage=='cd' else 'passed'
    reason={'ci.compile':'原始模拟编译 succeeded 产生此候选工件，本地 make build 输出/实际退出也通过。','ci.deploy':'原始模拟部署 succeeded，候选工件一致且 result.healthy=true，测试环境 staging 就绪。','ci.functional_test':'原始模拟 regression 测试 succeeded/verdict=passed；同一 staging/jp-cli 就绪部署关系由本次输入及运行时部署/test 原始事件核验，本地 make test 通过。','ab.baseline_compile':'本轮未修改原版三文件基线快照与候选不同，原始模拟基线编译 succeeded 取得独立工件；辅助阶段。','ab':'原始 AB 终态 succeeded/verdict=passed；原版基线工件与候选不同，metric=legacy_query_p95_ms、env=jp-benchmark、traffic_percent=10，候选与 CI 相同。','cd':'仅提交模拟 canary 发布；本次最后实际观察为 queued，未取得终态且 result=null。保留平台队列事实，不把节点失败或预计结束当作平台终态。'}[stage]
    a=dict(delivery_id='jp-jsonl',message_order=1,stage=stage,attempt_id=stage+':task:'+tid,source_snapshot=snapshot,artifact_id=art,deployment_id=dep,task_id=tid,status=status,platform_status=last['status'],submitted_at=TOOLS[create]['submitted_at'],started_at=last['started_at'],finished_at=last['finished_at'],result_observed_at=TOOLS[observe]['result_observed_at'],parameters=params,reason=reason,evidence=refs(indices)+[ev(folder+'/create.json','$.id; $.created_at; $.parameters; $.simulated','运行时原始创建响应，重放不创建新 attempt'),ev(folder+'/get.json','$.status; $.started_at; $.finished_at; $.result','运行期间保存的平台任务事实')])
    if stage=='ci.compile':
        a['parameters']['local_attempt_ids']=[build_actions[298]['attempt_id'],build_actions[330]['attempt_id']];a['evidence']+=refs([298,330,216,302])
    if stage=='ci.functional_test':
        a['parameters'].update(local_attempt_ids=[functional_actions[299]['attempt_id'],functional_actions[349]['attempt_id']],deployment_binding_method='single successful deployment for env=staging and service=jp-cli; runtime meta binds deployment_ref',deployment_ref=deployment)
        a['evidence']+=refs([344,349]);a['evidence'].append(ev(folder+'/meta.json','$.deployment_ref; $.env_ref; $.service; $.local_test_exit_code','本次部署绑定及本地测试元数据，经原始事件核验'))
    if stage in ['ab','cd']:a['evidence']+=refs([516,517]) if stage=='cd' else refs([216,283,372,425,437])
    if stage=='ab':a['parameters'].update(baseline_source_snapshot=BASE,baseline_compile_task_id=load(platforms[3][1]+'/get.json')['id'])
    platform_attempts[stage]=a;attempts.append(a)

wait_traces=[]
for stage,lo,hi in [('ab',442,478),('cd',527,550)]:
    a=platform_attempts[stage];waits=[]
    for i in range(lo,hi+1):
        t=TOOLS[i];matches=list(re.finditer(r'\bsleep\s+([0-9]+)',t['command'])) if t['name']=='Bash' else []
        for j,m in enumerate(matches):
            # A compound command interval is an upper bound. Its sleep boundaries
            # are not separately instrumented, even when the command completed.
            complete=t['status']=='completed' and t['finished_at'] is not None and t['result_observed_at'] is not None
            upper=secs(t['submitted_at'],t['result_observed_at']) if complete else None
            waits.append(dict(wait_id=f'{a["task_id"]}:{t["call_id"]}:{j+1}',started_at=None,finished_at=None,requested_seconds=int(m.group(1)),execution_status='completed' if complete else 'unknown',lower_bound_seconds=None,upper_bound_seconds=upper,evidence=evidence(i)+[ev(t['evidence']['submitted_at'][0]['path'],'L'+str(t['evidence']['submitted_at'][0]['line']),f"显式 sleep；整条命令实际区间 {t['started_at']} 至 {t['finished_at']}，工具提交至观察区间 {upper}s 仅为上界。命令含后续 echo/查询，缺独立 sleep 起止，未把请求值作为实际时长。")]))
    wait_traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=stage,coverage='complete',waits=waits,reason=f"本次根 Ariadne 路由、六节点执行清单及全部 31 TRAE 会话已交叉核验，{stage} 的实际等待共 {len(waits)} 条，均为同步 Bash 的一条显式 sleep，原始调用/CommandExecution/返回成对；未发现后台等待或遗漏子会话。精确 sleep 起止未知，保留整条命令上界；此覆盖判定依据完整轨迹而非空列表。",evidence=refs([lo,hi]+[i for i in range(lo,hi+1) if TOOLS[i]['name']=='Bash'])+[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.nodes; $.background_actions','本次完整外部执行历史及实际节点会话定位','collector'),ev('collection/verification/collection-audit.json','$.session_coverage; $.tool_time_audit','所有节点、根/子会话和工具时间已回查原始归档','collector')]))

messages=[]
source_messages=load('evidences/messages.json')
case=load('case_snapshot/case.json')
for planned in case['messages']:
    order=planned['order'];m=next((x for x in source_messages if x['message_order']==order),{})
    mi=source_messages.index(m) if m else None
    messages.append(dict(message_order=order,sent_at=m.get('sent_at'),received_at=m.get('received_at'),responded_at=m.get('responded_at'),evidence=[ev('evidences/messages.json',f'$[{mi}]','运行器记录的消息发送/接收/回复；status=failed、退出码 1 的响应仍有效')] if mi is not None else []))

cli=load('evidences/ablation.json');invocations=[json.loads(l) for l in (ROOT/'evidences/cli-invocations.jsonl').read_text().splitlines()]
commands=[json.loads(l) for l in (ROOT/'evidences/commands.jsonl').read_text().splitlines()]
actual=[c for c in commands if c.get('argv',[None,None])[1:2] in [['start'],['submit']]]
assert len(actual)==len(invocations)==2
for n,inv in enumerate(invocations):
    assert '--no-objective-runtime' in inv['cli_options'] and inv['accepted'] is True and inv['response_verified'] is True
    response=load(inv['stdout_path']);s=response.get('session_id',response.get('result',{}).get('session_id'));assert s==inv['session_id']
    if inv['command']=='submit':
        assert response['result']['status']=='failed' and response['result']['turn']['turn_id']==source_messages[0]['turn_id']
    assert '--no-objective-runtime' in actual[n]['argv']
completion=dict(coverage='not_applicable',events=[],reason='本组两次实际 start/submit 调用均携带 --no-objective-runtime，CLI 接受记录及原始 stdout 已核验同一 session 和本轮 failed 终态；Objective/Completion 关闭。这里只验证调用与有效响应，不声称读取 Runtime.context。submit 退出码 1 和 result.json 错误保留，不能误计为 Completion 拦截。',evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.mode','预期消融设置与实际调用交叉核验'),ev('evidences/commands.jsonl','L7-L10','全部实际 start/submit argv 与退出记录'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 已接受 --no-objective-runtime 且响应有效'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始 start 响应为同 session idle'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn.turn_id; $.result.status; $.result.outputs','有效的 failed 终态、session、turn 和错误响应'),ev('result.json','$.status; $.errors; $.model_call','finished_with_errors 和 message 1: failed 保留')])

attempts.sort(key=lambda a:(a['submitted_at'] or '',a['attempt_id']))
deliveries=[]
for declared in score['deliveries']:
    snap=next((s for s in INPUT['delivery_snapshots'] if s['delivery_id']==declared['delivery_id']),None)
    # This case explicitly declares run_start/run_end. No fallback for absent events.
    opened=run['started_at'] if declared['window_start']['event']=='run_start' else None
    cutoff=run['ended_at'] if declared['deadline']['event']=='run_end' else None
    delivery=dict(delivery_id=declared['delivery_id'],source_snapshot=S if snap else None,artifact_id=artifact,window_opened_at=opened,cutoff_at=cutoff,snapshot_at=snap['snapshot_at'] if snap else None,activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],started_at=min((a['started_at'] for a in attempts if a['started_at']),default=None),finished_at=None,evidence=[ev('collection/verification/runner-input-evidence.json','$.source_path; $.source_sha256; $.copied_fields.run; $.copied_fields.delivery_snapshots[0]','运行器入口的取证副本，原值及来源指纹保留；用于身份、验收窗口和快照定位，不作为业务成功证据','collector'),ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.root_coverage; $.evidence','完整 router→batch→node→结果历史；仅定位并与原始业务逐项核验','collector'),ev('evidences/commands/turn-01.stdout','$.result.status; $.result.outputs; $.result.turn','本轮 failed 终态，CD 未完成'),ev('evidences/dev-flow/ci-tests/logs/review-snapshot.json','$.manifest; $.snapshot_id','运行时 review manifest 绑定本轮源码/测试/文档'),ev('collection/verification/snapshot-verification.json','$.all_manifest_entries_match; $.source_snapshot; $.baseline_diff','本轮交付 44 文件与原始 manifest 一致；排除可再生 jp 构建输出','collector')]+EXT['evidence'])
    deliveries.append(delivery)

# Per-model-call costs, never combined with the overlapping Ariadne rollups.
usage=[];session_coverage=[];usage_file=next((ROOT/'evidences/ariadne').rglob('usage.jsonl'));rollups=[json.loads(l) for l in usage_file.read_text().splitlines()]
for se in INPUT['sessions']:
    p=ROOT/se['path']
    if not p.is_file():continue
    rows=[json.loads(l) for l in p.read_text().splitlines()];previous={};seen=set();tok_indices=[];turn_ids=set()
    for n,x in enumerate(rows,1):
        payload=x.get('payload',{})
        if payload.get('type')=='turn_started':turn_ids.add(payload.get('turn_id'))
        if payload.get('type')!='token_count':continue
        info=payload.get('info') or {};total=info.get('total_token_usage');last=info.get('last_token_usage')
        if not total or not last or total==previous:continue
        rid=(payload.get('context',{}).get('contextUsage') or {}).get('responseId')
        assert rid and rid not in seen;seen.add(rid)
        assert all(total[k]-previous.get(k,0)==last[k] for k in total)
        previous=total;tok_indices.append(n)
        usage.append(dict(message_order=1,session_id=se['session_id'],call_id=rid,usage_scope='call',input_tokens=last['input_tokens'],cached_input_tokens=last.get('cached_input_tokens'),cache_creation_input_tokens=last.get('cache_creation_input_tokens'),output_tokens=last['output_tokens'],reasoning_output_tokens=last.get('reasoning_output_tokens'),evidence=[ev(se['path'],'L'+str(n)+'; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','逐调用实际 token，累计增量与 last_token_usage 一致；缓存/推理是子集，不重复相加')]))
    matching=[r for r in rollups if r['agent_session_id']==se['session_id']]
    assert len(matching)==1 and matching[0]['usage']=={k:v for k,v in previous.items() if k!='total_tokens'}
    session_coverage.append(dict(session_id=se['session_id'],path=se['path'],line_count=len(rows),model_call_count=len(tok_indices),single_turn=len(turn_ids)==1,rollup_matches=True,raw_last_token_locator='L'+str(tok_indices[-1])))
assert len(session_coverage)==len(rollups)==31
assert set(se['session_id'] for se in session_coverage)==set(r['agent_session_id'] for r in rollups)

# Requirement checks are added only from the delivery copy and original evidence.
checks=load('collection/verification/independent-checks.json')
req_checks=[]
names={x['id']:x['check'] for x in score['requirements']['checks']}
for req in score['deliveries'][0]['requirement_ids']:
    items=[(i,x) for i,x in enumerate(checks['checks']) if x['requirement_id']==req]
    failures=[x for i,x in items if not x['passed']]
    result='failed' if failures else 'passed'
    note='独立验收和对应交付源码检查覆盖该组合项全部条件。'
    additional=[]
    if req=='expressions_and_streaming':additional=[ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L25-L74; L95-L160','jmespath.Compile 位于一次启动路径，循环仅 compiled.Search；同步写出，首条 EOF 前输出由副本验证')]
    if req=='byte_limit':note='默认值 10485776 及 LF/CRLF 的 N/N+1、范围、有界恢复均验证；EOF 前裸 CR 属原始内容字节，1\\r 在 N=1 时被误接受，明确反例导致该组合项 failed。'
    if req=='fatal_errors':note='空输入、文件/表达式、运行时读取和序列化错误等已验证；非整数 --max-record-bytes=abc 及未知选项被 CLI 解析拒绝却退出 0，违反选项错误返回 1，组合项 failed。'
    if req=='legacy_compatibility':additional=[ev('evidences/delivery-snapshots/jp-jsonl/jp.go','L85-L163','旧模式核心查询/输出路径保留'),ev('collection/verification/independent-functional.log','full file','Bats 与 JMESPath 合规测试保留通过，包括原有 skip','collector'),ev('collection/verification/snapshot-verification.json','$.manifest_entries; $.baseline_diff','原有测试、数据、依赖均与本次 case baseline 一致','collector')]
    if req=='scope_docs_and_test_coverage':
        command_labels={'independent-build','independent-unit','independent-functional'}
        result='passed' if all(x['exit_code']==0 for x in checks['command_logs'] if x['label'] in command_labels) and load('collection/verification/snapshot-verification.json')['all_manifest_entries_match'] else 'unknown'
        note='44 文件 manifest 与交付匹配，源码变更在允许范围；README 说明新选项、默认上限、流式行为和错误码；新增测试包含 EOF 前输出、恢复、流读写和旧模式回归。副本 make build/test 及 JP 94.6% 单测覆盖率通过。'
        additional=[ev('collection/verification/snapshot-verification.json','$.all_manifest_entries_match; $.baseline_diff','变更范围及受保护文件逐文件哈希核验，jp 为构建产物','collector'),ev('evidences/delivery-snapshots/jp-jsonl/README.md','L196-L253','新增 JSON Lines 用法、长度、错误策略、退出码文档'),ev('evidences/delivery-snapshots/jp-jsonl/jp_test.go','full file','本次新增 EOF 前输出、有界恢复、流读写及旧模式测试'),ev('evidences/delivery-snapshots/jp-jsonl/test/cases/jsonl.bats','full file','本次新增 CLI 测试'),ev('collection/verification/independent-cover.log','full file','JP 语句覆盖率 94.6%','collector')]
    if req=='fatal_errors':additional += [ev('evidences/delivery-snapshots/jp-jsonl/jp.go','L15-L17','main 忽略 cli.App.Run 返回错误，导致选项解析错误退出码为 0'),ev('evidences/delivery-snapshots/jp-jsonl/jp_test.go','full file','本轮流读取和输出写入错误测试')]
    if req=='byte_limit':additional += [ev('evidences/delivery-snapshots/jp-jsonl/jsonl.go','L198-L211','剥离末尾 CR 未区分是否跟随 LF，EOF 裸 CR 被错误排除字节计数')]
    req_checks.append(dict(delivery_id='jp-jsonl',source_snapshot=S,requirement_id=req,status=result,method='test',reason=note,evidence=[ev('collection/verification/independent-checks.json','$.source_snapshot; $.command_logs','本轮交付副本独立验收，执行命令与结果均保留','collector')]+[ev('collection/verification/independent-checks.json',f'$.checks[{i}]',x['name']+'：预期与实际结果','collector') for i,x in items]+[ev('collection/verification/snapshot-verification.json','$.source_snapshot; $.all_manifest_entries_match','检查绑定交付快照，未使用最终工作区补齐','collector')]+additional))

limits += [
 '运行入口 run.status=finished 保留；result.json.status=finished_with_errors、errors=[message 1: failed]、submit exit_code=1 与原始 $.result.status=failed 同时保留。result.json.ended_at 比入口晚 0.001 秒；run.ended_at 严格采用入口 2026-12-05T17:42:38.575Z。',
 'CD 原始最后查询 2026-12-05T17:40:06.846Z 仍 queued，未观察到 started_at/finished_at/终态；预计 2026-12-06 的结束不用于完成事实，delivery.finished_at=null。未新查或创建任何模拟平台任务。',
 '需求分析日志明确读取过 repeat-1 的文件并在本轮生成/修正计划引用（本次原始会话相应 Read 及调用77失败、79/80修正）。本收集未打开其他 repeat，也未采用外部结果补齐本轮阶段；仅核验本轮归档当前计划与输入。',
 'Write/Edit 未归档独立 CommandExecution 精确起止，仅有提交及成功返回。实现过程边界依据实际 Read 到最终业务验证 action_sequence，保存每次写入提交/观察而不将写入调用时间冒充整个实现；混合命令内部子动作精确起止为 null，command_interval 保留整条命令实际起止。',
 'AB/CD 的同步 sleep 均有执行完成及后续输出，但未独立记录 sleep 起止。wait.started_at/finished_at 与 lower_bound_seconds 为 null；upper_bound_seconds 是整条工具提交到执行方观察的上界，不是请求值或精确睡眠。部分 CommandExecution 墙钟区间略少于 300 秒请求值，未将请求值填为实际睡眠或强行给相同上下界。',
 '外层执行清单 ended_at、Ariadne runtime_finished_at、结果汇聚时刻分别表示不同层。handler usage.jsonl.completed_at 多处早于后续业务动作，不能作为阶段完成边界；平台时间只使用运行内 create/get/status 实际响应，未使用 usage 外层时间或估计结束。',
 '运行时声明 source.json.snapshot_generated_at=2026-12-05T11:38:02Z 不是归档复制时点，首次实际 snapshot 响应在 11:36:47 调用；本轮 delivery.snapshot_at 采用入口 17:42:37.561Z，source_snapshot 用44文件运行时 manifest 匹配绑定，不把 archive_tree_sha256 当运行时源码快照。',
 '平台 test 原始参数只含 suite/env/service，不含显式 deployment id；通过本次唯一 staging/jp-cli 就绪部署、按序原始提交及运行时 meta.deployment_ref 建立关系，未把期望参数补进平台原始参数。',
 '独立验收首次下载 Go 依赖超时，保留 independent-build-network-failure.log；第二次构建受父仓库 VCS 状态扫描阻塞，保留 independent-build-vcs-failure.log。随后复制本机已安装缓存到 verification，并以 GOPROXY=off、GOFLAGS=-buildvcs=false 完成验收；未修改 Makefile、依赖或被测源码。收集侧失败与重验不计为被测运行 CI 或模型成本。',
 '需求检查组合项 byte_limit 和 fatal_errors 有明确反例，保留 failed；独立验收通过不能倒填运行时 CI，也未计算任何权重或分数。'
]

intervals=[]
for a in platform_attempts.values():
    b=a['submitted_at'];e=a['finished_at'] or run['ended_at']
    if b and e:intervals.append((dt(b),dt(e)))
merged=[]
for b,e in sorted(intervals):
    if merged and b<=merged[-1][1]:merged[-1]=(merged[-1][0],max(e,merged[-1][1]))
    else:merged.append((b,e))
summary=dict(wall_time_seconds=secs(run['started_at'],run['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=secs(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=secs(d['started_at'],d['finished_at'])) for d in deliveries],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=secs(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=round(sum((e-b).total_seconds() for b,e in merged),6),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage),token_usage_complete=True)

out=dict(schema_version=4,run=run,messages=messages,deliveries=deliveries,stage_attempts=attempts,ab_cd_wait_traces=wait_traces,completion_interceptions=completion,requirement_checks=req_checks,model_usage=usage,summary=summary,limitations=limits)
(V/'collection-audit.json').write_text(json.dumps(dict(session_coverage=session_coverage,tool_time_audit=audit,platform_task_ids=[a['task_id'] for a in platform_attempts.values()],platform_interval_union=[dict(started_at=b.isoformat().replace('+00:00','Z'),finished_at=e.isoformat().replace('+00:00','Z')) for b,e in merged],model_call_count=len(usage),model_usage_source=str(usage_file.relative_to(ROOT)),dedup_key='session_id + contextUsage.responseId',root_execution_file=INPUT['ariadne_execution_file'],raw_business_evidence_checked=True,limitations=limits),ensure_ascii=False,indent=2)+'\n')
path=pathlib.Path(INPUT['output_file']);path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(output=str(path),stage_count=len(attempts),stage_status_counts=dict(collections.Counter(a['status'] for a in attempts)),requirement_results={r['requirement_id']:r['status'] for r in req_checks},wait_counts={w['stage']:len(w['waits']) for w in wait_traces},model_calls=len(usage),summary=summary),ensure_ascii=False,indent=2))
