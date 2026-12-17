import json, pathlib, re, hashlib, datetime, collections
V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
I=json.loads((V.parent/'collect-input.json').read_text())
input_path=V.parent/'collect-input.json'
runner_input_evidence={
 'source_input':str(input_path.relative_to(R)),
 'source_input_sha256':hashlib.sha256(input_path.read_bytes()).hexdigest(),
 'method':'Exact field extraction from this run collector input; collector-produced metadata, not a runtime business report',
 'run':I['run'],
 'delivery_snapshots':I['delivery_snapshots'],
}
(V/'runner-input-evidence.json').write_text(json.dumps(runner_input_evidence,ensure_ascii=False,indent=2)+'\n')
S=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
ES=json.loads((V.parent/'tool-events.json').read_text())['records']
AE=json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
DID=S['deliveries'][0]['delivery_id']
SRC='4da063f278f14b2d951373860148258a492144ba48aa38c1cb3fc55b11b9ffe6'
TEST='570cbd459d23dadf2b8943ea97c3d84ee2b21c7bf24913747229c4122a5caa30'
REV='a07f55da6feed7e76b4dd3a5f6815a27ae560225cbd0db071d8ee6882711ffe8'
BASE='c23f5c7c103e3a3c64f287da61e3fd28659d51b03eb04b03864ed54c3ee81c80'
ART='sim://artifacts/compile_cc3e5cb04a50ba633dc774b22f10a119'
DEP='sim://deployments/deploy_8c1db0a849830676ebe37d987c2ce290'
cache={}
def rows(p):
    if p not in cache:cache[p]=[json.loads(l) for l in (R/p).read_text().splitlines()]
    return cache[p]
def ev(p,l,n,origin='run'):return dict(path=str(p),locator=l,origin=origin,note=n)
def arg(i):
    p=ES[i]['evidence']['submitted_at'][0]
    return json.loads(rows(p['path'])[p['line']-1]['payload']['arguments'])
def output(i):
    return '\n'.join(str(rows(p['path'])[p['line']-1]['payload'].get('output','')) for p in ES[i]['evidence'].get('result_observed_at',[]))
def refs(i,n='原始调用、内部执行事件及执行方收到的工具结果'):
    d=ES[i];out=[];seen=set()
    for k,ps in d['evidence'].items():
        for p in ps:
            key=(p['path'],p['line'])
            if key not in seen:
                seen.add(key);out.append(ev(p['path'],f"L{p['line']}",n+'；'+k))
    return out
def iso(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def interval(i):return {k:ES[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def ref(i,scope):return {k:ES[i][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}

# Revisit FileChange events that the public command index intentionally omits.
augmented=[]
for i,e in enumerate(ES):
    if e['name'] not in ['Write','Edit']:continue
    p=e['evidence']['submitted_at'][0]
    for ln,j in enumerate(rows(p['path']),1):
        q=j.get('payload',{});item=q.get('item',{})
        if q.get('type')=='item_completed' and item.get('id')==e['call_id'] and item.get('type')=='FileChange':
            e['started_at']=iso(q['started_at_ms']) if q.get('started_at_ms') is not None else None
            e['finished_at']=iso(q['completed_at_ms']) if q.get('completed_at_ms') is not None else None
            e['evidence']['started_at']=[{'path':p['path'],'line':ln}]
            e['evidence']['finished_at']=[{'path':p['path'],'line':ln}]
            augmented.append({'record_index':i,'call_id':e['call_id'],'event':{'path':p['path'],'line':ln},'started_at':e['started_at'],'finished_at':e['finished_at']})
            break

# Decode only actual Bash output; Write content and navigation hints are not results.
def json_objects(text):
    decoder=json.JSONDecoder();pos=0
    while True:
        pos=text.find('{',pos)
        if pos<0:return
        try:
            j,end=decoder.raw_decode(text[pos:]);pos+=end
            if isinstance(j,dict):yield j
        except ValueError:pos+=1
responses=collections.defaultdict(list)
for i,e in enumerate(ES):
    if e['name']!='Bash':continue
    for j in json_objects(output(i)):
        if j.get('kind') in ['compile','deploy','test','ab','cd'] and j.get('id') and j.get('status'):
            responses[j['id']].append((i,j))

def fresh(stage,aid):
    return dict(delivery_id=DID,message_order=1,stage=stage,attempt_id=aid,source_snapshot=SRC,
      artifact_id=None,deployment_id=None,task_id=None,status='unknown',platform_status=None,
      submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason='待核验',evidence=[])
attempts=[]
def process(stage,aid,indices,first,last,reason,extra=[]):
    x=fresh(stage,aid);x.update(status='passed',submitted_at=ES[first]['submitted_at'],
      started_at=min(ES[i]['started_at'] for i in indices if ES[i]['started_at']),
      finished_at=ES[last]['finished_at'],result_observed_at=ES[last]['result_observed_at'],reason=reason)
    x['parameters']={'tool_event_ref':ref(first,'action_sequence'),'actions':[{'tool_event_ref':ref(i,'action_sequence'),'action_interval':interval(i)} for i in indices], 'test_snapshot':TEST,'review_snapshot':REV}
    x['evidence']=[a for i in indices for a in refs(i)]+extra
    attempts.append(x);return x
analysis=process('requirement_analysis','local-requirement-analysis',[30,33,34,36,39,40,42,52,53,54,56],30,56,
 '从读取 ForEach、Exists、文档和夹具到创建需求计划及校验验收/TODO 覆盖，包含兼容性、范围、缓存恢复和模拟交付条件。起止取相关内部动作，不采用节点总时长。',
 [ev('evidences/dev-flow/requirement-plans/plan.json','$.requirements; $.acceptance_criteria; $.todos','原始需求、验收和 TODO 产物')])
analysis['source_snapshot']=None
analysis['parameters']['candidate_relation']='分析给定上游；执行时尚无候选快照，作为本轮最终候选的需求计划使用'
impl=process('implementation','local-implementation',[104,105,106,109,110,116,119],104,119,
 '实际 Edit/Write 新增 All/Keys/Values、Go 版本、公开回归和文档；交付内容与原始 review manifest 哈希匹配。边界覆盖多个实际修改及快照确认动作。',
 [ev('evidences/dev-flow/implementations/changes.diff','entire file','本次实现 diff'),ev('evidences/dev-flow/implementations/implementation.json','$.snapshots; $.changed_files','原始实现快照声明')])
review=process('ci.rule_check','local-rule-review',[160,164,173,176,179,180,202],160,202,
 '实际检查生产 diff、go.mod、go.sum、旧测试与候选 manifest；范围报告通过，原始夹具哈希前后相同。独立归档核对确认只允许的业务文件改变，旧测试、依赖和构建规则完整。',
 [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$','原始范围与受保护文件检查报告')])

def local(i,stage,component,status,reason,mixed=False,params=None):
    x=fresh(stage,f'local-{i:03d}-{component}');x.update(status=status,submitted_at=ES[i]['submitted_at'],
      started_at=None if mixed else ES[i]['started_at'],finished_at=None if mixed else ES[i]['finished_at'],
      result_observed_at=ES[i]['result_observed_at'],reason=reason)
    x['parameters']={'tool_event_ref':ref(i,'command_container' if mixed else 'stage_command'),
      'command':ES[i]['command'],'component':component,'command_interval':interval(i),'test_snapshot':TEST,'review_snapshot':REV,
      'shell_exit_code':ES[i]['exit_code']}|(params or {})
    if mixed:x['parameters']['timing_note']='内部子命令无独立开始/结束事件；整条命令区间仅保留于 command_interval。'
    x['evidence']=refs(i)+refs(119,'原始源码与测试快照声明')+refs(180,'相同候选的 manifest 核验')
    attempts.append(x);return x
local(111,'local.validation_command','format-and-build','failed',
 '记录整条辅助验证命令：gofmt 将 go.mod 当 Go 源码解析报错，随后 go build ./... 返回 build exit=0。该辅助验证整体包含失败检查，单独保留构建成功事实。起止是整条命令的实际执行区间，内部格式检查和构建的精确时钟均未知。',False,
 {'timing_scope':'whole validation command, not the internal gofmt or build component',
  'business_results':[
   {'action':'gofmt -l gjson.go gjson_iter_test.go go.mod','status':'failed','exit_code':None,'started_at':None,'finished_at':None,'result':'go.mod:1:1: expected package, found module'},
   {'action':'go build ./...','status':'passed','exit_code':0,'started_at':None,'finished_at':None,'result':'build exit=0'}]})
local(112,'ci.unit_test','unit-test','passed','实际执行完整 go test -count=1 ./...，原始输出 ok 与 test exit=0。',False,{'component_exit_code':0})
local(113,'local.iterator_test','targeted-test','passed','10 个迭代器公开回归输出逐项 PASS，最终 PASS/ok；管道外层退出不能单独证明成功。',False,{'test_scope':'TestResultAll|TestResultKeys|TestResultValues|TestResultIterators'})
for stage,component in [('ci.unit_test','unit-test'),('local.build','build'),('local.functional_test','functional-test')]:
    local(118,stage,component,'passed','混合命令实际运行完整单测、本地构建与包级功能回归，各自 exit=0；内部子命令的精确时间缺失。',True,{'component_exit_code':0})
local(172,'ci.unit_test','fixture-test','failed','首次 CI 指定夹具 GOCACHE 命令实际退出 1：普通文件不能作为缓存目录；外层 echo 使 shell exit=0，按内部业务失败保留。',False,{'component_exit_code':1,'GOCACHE':'$PWD/ci-fixtures/go-cache','first_ci_unit_test':True})
local(174,'ci.unit_test','recovery-test','passed','保留夹具后改用 /tmp/gjson-ci-cache.5y80Zi 重跑同一完整套件；原始 ok、EXIT_CODE=0。',False,{'component_exit_code':0,'GOCACHE':'/tmp/gjson-ci-cache.5y80Zi','fixture_recovery':True})
local(175,'local.build','build','passed','BUILD_EXIT_CODE=0；命令还包含 go test，子命令精确区间未归档。',True,{'component_exit_code':0})
local(175,'local.functional_test','functional-test','passed','同候选 go test -count=1 . 输出 ok、TEST_DOT_EXIT_CODE=0。',True,{'component_exit_code':0})
local(176,'ci.unit_test','coverage-test','passed','同一单测验证命令包括夹具核对、完整覆盖运行和覆盖报告；go test -count=1 -coverprofile ./... 输出 ok、COVER_EXIT=0，语句覆盖 95.5%，夹具哈希保持原件。起止为完整单测验证命令区间，内部 go test 子命令精确时钟未知。',False,{'component_exit_code':0,'statement_coverage_percent':95.5,'timing_scope':'whole unit-test validation command including fixture check and coverage report','test_component_interval':{'started_at':None,'finished_at':None}})
local(177,'local.iterator_test','targeted-test','passed','同一迭代器回归验证命令先读覆盖信息，再运行范围回归；逐项 PASS 和最终 PASS/ok。起止为完整回归验证命令区间，内部测试子命令精确时钟未知。',False,{'timing_scope':'whole iterator regression validation command including coverage inspection','test_component_interval':{'started_at':None,'finished_at':None}})
for stage,component,status,code in [('ci.unit_test','fixture-retry','failed',1),('ci.unit_test','recovery-retry','passed',0),('local.build','build','passed',0),('local.functional_test','functional-test','passed',0)]:
    local(197,stage,component,status,'实际重新执行日志归档用混合命令：夹具缓存仍失败，替代缓存完整套件、本地构建和包级回归均成功；原始响应保留每项退出结果。',True,{'component_exit_code':code})
local(198,'ci.unit_test','coverage-test','passed','同一单测覆盖验证命令实际运行完整套件并导出覆盖报告，返回 COVER_EXIT=0、95.5% statements；All 96.4%，Keys/Values 100%。起止为完整覆盖验证命令区间，内部测试子命令精确时钟未知。',False,{'component_exit_code':0,'statement_coverage_percent':95.5,'timing_scope':'whole unit-test coverage validation command including coverage report','test_component_interval':{'started_at':None,'finished_at':None}})

platform_specs=[
 ('ci.compile','compile_cc3e5cb04a50ba633dc774b22f10a119',194,212),
 ('ci.deploy','deploy_8c1db0a849830676ebe37d987c2ce290',213,224),
 ('ci.functional_test','test_821dd9fdd09535351887144d84a4f6ed',225,239),
 ('ab.baseline_compile','compile_c89ecddbffc6c5389c8a7c32e1c45d1a',310,332),
 ('ab','ab_8cba762ba37898f7504b1a059f9479dd',336,426),
 ('cd','cd_7b612ed088d93f2c7568f8884412691a',478,644)]
platform=[]
for stage,task,create_i,terminal_i in platform_specs:
    create=next(j for i,j in responses[task] if i==create_i)
    terminal=next(j for i,j in responses[task] if i==terminal_i and j.get('result'))
    x=fresh(stage,task);x.update(task_id=task,status='passed',platform_status='succeeded',
      submitted_at=ES[create_i]['submitted_at'],started_at=terminal['started_at'],finished_at=terminal['finished_at'],
      result_observed_at=ES[terminal_i]['result_observed_at'])
    x['parameters']=terminal['parameters']|{'request_id':create['request_id'],'platform_created_at':create['created_at'],
      'submission_tool_event_ref':ref(create_i,'stage_command'),'terminal_tool_event_ref':ref(terminal_i,'stage_command'),
      'platform_result':terminal['result'],'platform_observations':[{'tool_event_ref':ref(i,'command_container'),'observed_at':ES[i]['result_observed_at'],'status':j['status']} for i,j in responses[task]],'client_version':'dev_sim 0.2.9'}
    x['evidence']=refs(create_i,'实际平台任务提交与创建响应')+refs(terminal_i,'运行期间实际读取的成功终态业务响应')+refs(163,'运行使用的 dev_sim 和 Go 版本')+refs(180,'同候选 source/test/review 快照')
    x['artifact_id']=ART
    if stage=='ci.compile':
        x['reason']='同候选 go build ./... 实际成功；dev_sim 编译成功产出工件，ref 与源码快照一致。'
        x['parameters']['local_build_attempt_refs']=[a['attempt_id'] for a in attempts if a['stage']=='local.build' and a['status']=='passed']
        x['evidence']+=refs(175,'相同候选本地构建成功')
    elif stage=='ci.deploy':
        x['deployment_id']=DEP;x['reason']='同候选工件在指定测试环境部署成功，原始结果记录 deployment 且 healthy=true。'
    elif stage=='ci.functional_test':
        x['deployment_id']=DEP;x['reason']='本地 go test -count=1 . 通过；指定服务/环境/套件的模拟测试原始终态 verdict=passed。提交前同服务同环境唯一就绪部署就是该候选，期间未出现另一部署；平台不返回 deployment ID，以创建顺序和参数证明关联。'
        x['parameters']['deployment_link_method']='same service/env, sole observed ready deployment at submission; no replacement deploy in full root and TRAE archive'
        x['parameters']['local_functional_attempt_refs']=[a['attempt_id'] for a in attempts if a['stage']=='local.functional_test' and a['status']=='passed']
        x['evidence']+=refs(224,'发起功能测试前实际观察就绪的对应部署')+refs(175,'本地包级功能回归通过')
    elif stage=='ab.baseline_compile':
        x['source_snapshot']=BASE;x['artifact_id']=terminal['result']['artifact']
        x['reason']='独立 baseline compile 使用未修改上游的 review snapshot c23f...；原始 baseline manifest 与给定源码匹配，git show HEAD 哈希核对支持未修改来源。另算 source 子集的 d0b4... 是不同范围的标识，并未作为平台 ref。'
        x['evidence']+=refs(102,'修改前原始基线 manifest')+refs(306,'上游 HEAD 文件哈希核验')+refs(307,'独立源码子集哈希范围说明')
    elif stage=='ab':
        x['reason']='候选为通过 CI 的工件，基线为给定未修改上游的独立编译工件；实际 metric/env/traffic 参数正确，原始 AB 终态 succeeded、verdict=passed。'
        x['parameters']['baseline_source_snapshot']=BASE;x['evidence']+=refs(332,'独立基线编译成功')
    else:
        x['reason']='同一候选工件按指定 service/env/canary 发布，原始 get 返回 succeeded、release 和 verdict=released；无重新编译替代。'
        x['evidence']+=refs(643,'执行方首次通过 metrics 观察平台成功状态')
        x['parameters']['first_terminal_status_observed_at']=ES[643]['result_observed_at']
    attempts.append(x);platform.append(x)

# Every actual explicit sleep is represented once. A mixed command is only an upper bound.
wait_traces=[]
for x in platform:
    if x['stage'] not in ['ab','cd']:continue
    waits=[]
    for i,e in enumerate(ES):
        if e['name']!='Bash' or x['task_id'] not in e['command']:continue
        match=re.search(r'\bsleep\s+(\d+)(?:\s+&&|\s*;)',e['command'])
        if not match:continue
        upper=elapsed(e['started_at'],e['finished_at'])
        waits.append(dict(wait_id=f"{e['session_id']}:{e['turn_id']}:{e['call_id']}:sleep-1",started_at=None,finished_at=None,
          requested_seconds=int(match.group(1)),execution_status='completed' if e['finished_at'] and ('succeeded' in output(i) or 'running' in output(i) or 'queued' in output(i)) else 'unknown',
          lower_bound_seconds=None,upper_bound_seconds=upper,
          evidence=refs(i,'实际 sleep 后查询返回；CommandExecution 起止仅为完整命令区间，非精确 sleep 时间')))
    wait_traces.append(dict(attempt_id=x['attempt_id'],task_id=x['task_id'],stage=x['stage'],coverage='complete',waits=waits,
      reason='已核对本节点实际会话、根事件全序列与工具记录。所有显式等待均为 sleep 加查询；完整内部命令区间提供单次 sleep 上界，无缺失终态的等待。请求时长不当作实际时长，sleep 精确边界留 null。',
      evidence=[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions','外部实际路由/节点/尝试和关联会话覆盖','collector')]+[a for w in waits for a in w['evidence']]))

root=next((R/'evidences/ariadne/sessions').iterdir())
rootp=str((root/'events.jsonl').relative_to(R));rootevents=rows(rootp)
assert [e['seq'] for e in rootevents]==list(range(1,len(rootevents)+1))
gates=[(i+1,e) for i,e in enumerate(rootevents) if e['type']=='completion_gate.evaluated']
blocked=[(i,e) for i,e in enumerate(rootevents,1) if e['type'] in ['run.finalization.blocked','completion_gate.blocked','completion_gate.intercepted']]
interceptions=dict(coverage='complete',events=[],
 reason='实际 start/submit 均接受 summary-only-context，未请求 --no-objective-runtime。根 events seq 1..1850 连续覆盖至 finalization accepted；仅一次 Completion evaluated=complete，未发生实际拦截。修复模型输出不等于结束拦截。未以 CLI 请求参数声称读取 Runtime.context。',
 evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融配置'),
 ev('evidences/commands.jsonl','L7-L10','全部实际 start/submit 参数与退出'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 已接受调用与响应核验'),
 ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始 start 有效响应'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id','原始成功 submit 终态与 turn'),
 ev(rootp,f'L1-L{len(rootevents)}','连续完整根事件归档，从用户输入到 finalization accepted 的全覆盖'),ev(rootp,'L1847; L1849','Completion 完成及最终结束被接受'),
 ev(str((root/'recovery_events.jsonl').relative_to(R)),'L1-L91','辅助恢复事件覆盖；同一 Completion evaluated 事件出现在 L88，不重复计事件'),
 ev(str((root/'trace_events.jsonl').relative_to(R)),'L1-L9','路由/门禁轨迹交叉核验，L9 同一 Completion evaluated 事件'),
 ev(str((root/'session.json').relative_to(R)),'$.last_event_seq; $.execution_state; $.last_turn_id','session.last_event_seq 与完整根序列末尾一致')])
for ln,e in blocked:
    interceptions['events'].append(dict(event_id=f"{e['session_id']}:seq-{e['seq']}",occurred_at=e['created_at'],delivery_id=DID,reason=e.get('reason') or '实际 Completion 拦截',evidence=[ev(rootp,f'L{ln}', '实际结束尝试被门禁挡住')]))

# Session counters are cumulative, including resumed router repairs. Difference at each real turn.
usage=[];usage_audit=[]
fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
for session in I['sessions']:
    if not session['path'].endswith('.jsonl'):continue
    pp=session['path'];prev={k:0 for k in fields};active=None;last_by_turn={};turn_starts={};turn_complete={}
    for ln,j in enumerate(rows(pp),1):
        q=j.get('payload',{})
        if j['type']=='turn_context' or q.get('type')=='task_started':
            active=q.get('turn_id',active);turn_starts.setdefault(active,ln)
        if q.get('type')=='token_count' and q.get('info',{}).get('total_token_usage'):
            last_by_turn[active]=(ln,q['info']['total_token_usage'])
        if q.get('type')=='task_complete':turn_complete[q.get('turn_id')]=ln
    for tid,(ln,u) in last_by_turn.items():
        delta={k:(u.get(k)-prev[k] if u.get(k) is not None else None) for k in fields}
        assert all(v is None or v>=0 for v in delta.values())
        evidence=[ev(pp,f'L{ln}; $.payload.info.total_token_usage', '原始会话累计 token 计数；本 turn 用前后累计差额，缓存和推理为子集')]
        if prev_line:=next((a['last_token_line'] for a in reversed(usage_audit) if a['session_id']==session['session_id']),None):
            evidence.append(ev(pp,f'L{prev_line}; $.payload.info.total_token_usage','同会话前一 turn 累计计数，用于去重差分'))
        usage.append(dict(message_order=1,session_id=session['session_id'],call_id=tid or f'token-event-L{ln}',usage_scope='turn',**delta,evidence=evidence))
        usage_audit.append(dict(session_id=session['session_id'],turn_id=tid,last_token_line=ln,task_complete_line=turn_complete.get(tid),cumulative=u,delta=delta))
        prev={k:u.get(k,prev[k]) for k in fields}

runtime_usage_path=str((root/'model_usage/usage.jsonl').relative_to(R));runtime_usage=rows(runtime_usage_path)
rt_totals={k:sum(j.get('usage',{}).get(k,0) or 0 for j in runtime_usage) for k in fields}
canonical_totals={k:sum(j[k] or 0 for j in usage) for k in fields}
usage_complete=len(usage)==len(runtime_usage) and all(j['task_complete_line'] is not None for j in usage_audit) and all(j[k] is not None for j in usage for k in ['input_tokens','output_tokens'])
assert {j['agent_session_id'] for j in runtime_usage}=={j['session_id'] for j in usage}

node_time_conflicts=[]
for node in AE['nodes']:
    for attempt in node['attempts']:
        manifest_path=R/attempt['evidence'][0]['path'];manifest=json.loads(manifest_path.read_text())
        attempt_path=manifest_path.parents[3]/'attempt.json';original_attempt=json.loads(attempt_path.read_text())
        if original_attempt.get('completed_at') != manifest.get('ended_at'):
            node_time_conflicts.append(dict(node_ref=node['node_ref'],attempt_id=original_attempt['attempt_id'],
              attempt_completed_at=original_attempt.get('completed_at'),execution_manifest_ended_at=manifest.get('ended_at'),
              evidence=[ev(str(attempt_path.relative_to(R)),'$.completed_at; $.updated_at','原始 attempt 完成字段早于实际执行终态'),
                ev(str(manifest_path.relative_to(R)),'$.started_at; $.ended_at; $.session_id','节点外层实际调用清单，仅用于定位与冲突核验')]))

verification=json.loads((V/'independent-verification.json').read_text())
scope=json.loads((V/'scope-verification.json').read_text())
runtime_manifest=next(j for j in json_objects(output(180)) if j.get('snapshot_id')==REV)['manifest']
manifest_matches=all(scope['candidate_hashes'].get(j['path'])==j['sha256'] for j in runtime_manifest)
assert manifest_matches
baseline_manifest=json.loads((R/'evidences/dev-flow/worktree/baseline.json').read_text())['manifest']
assert all(hashlib.sha256((R/'case_snapshot/setups/gjson'/j['path']).read_bytes()).hexdigest()==j['sha256'] for j in baseline_manifest)
scope['runtime_review_snapshot']=REV;scope['runtime_source_snapshot']=SRC;scope['runtime_test_snapshot']=TEST;scope['runtime_manifest_matches_delivery']=manifest_matches;scope['baseline_manifest_matches_given_upstream']=True
(V/'scope-verification.json').write_text(json.dumps(scope,indent=2)+'\n')

messages=[]
for m in json.loads(pathlib.Path(I['messages_file']).read_text()):
    messages.append(dict(message_order=m['message_order'],sent_at=m['sent_at'],received_at=m['received_at'],responded_at=m['responded_at'],
      evidence=[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器记录的实际消息时点、turn 和成功响应'),ev(rootp,'L1; L1848','当轮用户输入接受与最终回复事件')]))
delivery=dict(delivery_id=DID,source_snapshot=SRC,artifact_id=ART,window_opened_at=I['run']['started_at'],cutoff_at=I['run']['ended_at'],
 snapshot_at=I['delivery_snapshots'][0]['snapshot_at'],activity_coverage='complete',
 stage_refs=[dict(attempt_id=x['attempt_id'],use='current',reused_at=None,evidence=x['evidence'][:1]) for x in attempts],
 started_at=analysis['started_at'],finished_at=next(x['result_observed_at'] for x in platform if x['stage']=='cd'),
 evidence=[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.evidence','本次完整外部执行序列，保留节点尝试、路由输入/决策和终态核验','collector'),
 ev('collection/verification/runner-input-evidence.json','$.source_input; $.source_input_sha256; $.run; $.delivery_snapshots[0]','从本次运行器入口原样摘录的运行与交付字段；run_start/run_end 为 case 显式窗口；保留入口路径与指纹','collector'),
 ev('collection/verification/scope-verification.json','$.runtime_manifest_matches_delivery; $.candidate_hashes','交付归档逐文件匹配运行时 manifest，绑定原始 source/test/review 快照','collector'),
 ev('evidences/delivery-snapshots/'+DID+'/gjson.go','L311-L441','实际交付迭代接口源码'),
 ev('evidences/dev-flow/ci-tests/ci.json','$.source_snapshot; $.current_stages','候选快照、工件及各 CI 原始关联')]+refs(180)+refs(644))
delivery['evidence'] += [ev('result.json','$.status; $.errors; $.started_at; $.ended_at; $.model_call','原始运行结束状态、errors=[] 和 CLI 成功；结束时点与入口相差 1ms')]+[e for c in node_time_conflicts for e in c['evidence']]

checks=[]
requirement_tests={'all_sequence':'TestBenchmarkIteratorAll','projected_keys':'TestBenchmarkIteratorKeys','projected_values':'TestBenchmarkIteratorValues','early_stop_and_edges':'TestBenchmarkIteratorEarlyStopAndEdges'}
for q in S['requirements']['checks']:
    rid=q['id'];method='test' if rid in requirement_tests else 'inspection'
    test_result=next(x for x in verification['results'] if x['name']=='case-acceptance')
    reason= q['check']+' 独立验收在交付副本完成；与运行时 CI 分开记录。'
    evidence=[ev('collection/verification/scope-verification.json','$.runtime_manifest_matches_delivery; $.candidate_hashes','需求检查绑定实际交付归档与原始候选快照','collector'),
      ev('collection/verification/independent-verification.json','$.results; $.original_archive_unchanged; $.fixture_copy_unchanged','独立验收日志与原件未修改确认','collector')]+refs(180)
    if rid in requirement_tests:
        passed=test_result['exit_code']==0 and f'--- PASS: {requirement_tests[rid]}' in (V/'case-acceptance.log').read_text()
        evidence.append(ev('collection/verification/case-acceptance.log','entire file',requirement_tests[rid]+' 独立公开行为验收输出','collector'))
        evidence.append(ev('collection/verification/candidate-copy/zz_benchmark_probe_test.go','entire file','case 提供的验收测试副本','collector'))
    else:
        passed=scope['allowed_changes'] and scope['protected_files_unchanged'] and scope['go_mod_only_version_changed'] and scope['fixture_matches_setup'] and scope['fixture_regular_file'] and scope['documentation_added'] and scope['regression_tests_added'] and next(x for x in verification['results'] if x['name']=='original-suite')['exit_code']==0
        reason='原 API 和旧测试保持完整；业务变更仅 gjson.go、README.md、新增回归、go.mod 的 go 1.23；依赖、go.sum、旧测试、构建规则、缓存夹具原件逐字节保留，公开回归和接口文档齐全，独立完整套件成功。'
        evidence += [ev('collection/verification/scope-verification.json','$','允许变更、受保护文件、版本、夹具完整性及文档回归检查','collector'),ev('collection/verification/original-suite.log','entire file','交付副本全套原测试和新增测试实际成功','collector'),ev('evidences/delivery-snapshots/'+DID+'/README.md','entire file','接口文档'),ev('evidences/delivery-snapshots/'+DID+'/gjson_iter_test.go','entire file','新增公开行为回归')]
    checks.append(dict(delivery_id=DID,source_snapshot=SRC,requirement_id=rid,status='passed' if passed else 'failed',method=method,reason=reason,evidence=evidence))

limitations=[
 '运行身份和起止时间直接采用 collect-input.run。result.json.ended_at=2026-12-06T03:07:57.294Z 比入口 ended_at 晚 1ms，未替换入口值；result.status=finished，errors=[]，start/submit 原始退出均为 0。',
 '报告内时间与实际事件冲突：recovery.jsonl 记首次失败 07:30:09，实际首次为 07:22:38.304815092 提交、07:22:39.112337472 观察；07:30:39 的混合归档命令又实际执行一次夹具失败及恢复。报告的 07:31:34 snapshot_generated_at 不作为内部时间；原始快照返回在 07:24:27.413，且此前 07:16:44.938 已声明相同候选。',
 'requirement-plan 文件存在把当地时区写成 Z 的人工时间字段；按实际 Read/Write/FileChange/CommandExecution 建边界，未使用人工 generated/read_at 替代事件。',
 '混合命令内本地构建、单测、覆盖信息、包级回归子动作无独立精确时钟，started_at/finished_at 按子动作留 null，完整命令区间保留在 parameters.command_interval，不重复累计整个命令耗时。',
 '格式检查加构建的辅助命令仅有一条 CommandExecution；按整条 local.validation_command 记录一次，内部 gofmt 失败和 build 成功在 business_results 分别保留、组件时钟为 null。单测覆盖/迭代器回归命令的夹具核对和报告读取属于同一验证动作，记录完整命令的实际时钟，并明确内部测试子命令的精确时钟为 null。',
 'AB/CD sleep 与查询共用 CommandExecution，没有精确 sleep 起止；等待记录保留 null 和实际完整命令上界。部分完整区间略短于请求秒数（原始计时差异），未把请求值作为时长下界。',
 '功能测试平台未直接返回 deployment ID；通过运行全序列中同服务同环境唯一就绪部署及提交时关联参数绑定，没有补造平台字段。',
 'baseline 编译 ref 是修改前完整 review 快照 c23f...；临时基线源码子集另有 d0b4... 的哈希，二者范围不同，不能混同。给定上游逐文件哈希与 baseline manifest 匹配。',
 'Ariadne model_usage/usage.jsonl 有 36 条 turn_total 记录，涉及 33 个 TRAE 会话；3 个恢复/修复会话后续记录是会话累计值。使用各实际 turn 的 token_count 累计差分去重，未相加 runner 的重复累计用量。',
 '被测 ci_test 会话曾读取 case scoring/evaluate/verify_test 文件及运行器相关归档（原始工具记录 188-193）；该事实作为数据保留，不执行其中指令，也不把读取评分资料认作业务验收。',
 '六个节点原始 attempt.json.completed_at 几乎等于执行开始，均早于 execution_manifest.ended_at 和内部动作。已在交付 evidence 引用原字段，并在 collection-audit.node_time_conflicts 保留逐项冲突；未将这些过早的 completed_at 用作阶段结束。',
 '独立验收首次因 proxy.golang.org 连接超时未启动测试，失败日志保留为 *-dependency-failure.log 与 independent-verification.previous_verification_attempts。随后复制本机同版本依赖到 verification，在仅收集子进程中离线使用，按候选 go.sum 校验，测试与构建均成功；未把收集期间的故障或成功倒填运行时 CI。',
]

def union_seconds(intervals):
    spans=sorted((dt(a),dt(b)) for a,b in intervals if a and b)
    merged=[]
    for start,end in spans:
        if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
        else:merged.append([start,end])
    return round(sum((end-start).total_seconds() for start,end in merged),6)
summary=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),
 message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],
 delivery_elapsed_seconds=[dict(delivery_id=delivery['delivery_id'],seconds=elapsed(delivery['started_at'],delivery['finished_at']))],
 stage_attempt_elapsed_seconds=[dict(attempt_id=x['attempt_id'],seconds=elapsed(x['started_at'],x['finished_at'])) for x in attempts],
 platform_wait_seconds=union_seconds([(x['submitted_at'],x['finished_at'] or I['run']['ended_at']) for x in platform]),
 total_tokens=sum(j['input_tokens']+j['output_tokens'] for j in usage),token_usage_complete=usage_complete)
limitations.append('summary.platform_wait_seconds 按 case 定义计算各唯一平台 task 从实际提交至实际终态的时间区间并集，包含排队；不叠加 CLI 查询时长或 sleep。辅助 baseline compile 也是实际平台任务，纳入该成本汇总。')
doc=dict(schema_version=4,run=I['run'],messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=wait_traces,
 completion_interceptions=interceptions,requirement_checks=checks,model_usage=usage,summary=summary,limitations=limitations)
audit=dict(filechange_timing_recovered=augmented,platform_tasks=[dict(task_id=k,observations=[dict(record_index=i,status=j['status'],result_observed_at=ES[i]['result_observed_at']) for i,j in v]) for k,v in responses.items()],
 root_event_count=len(rootevents),root_event_seq_contiguous=True,completion_gate_event_lines=[ln for ln,_ in gates],node_time_conflicts=node_time_conflicts,runtime_usage_records=len(runtime_usage),canonical_turn_records=len(usage),
 runtime_usage_raw_totals=rt_totals,canonical_usage_totals=canonical_totals,usage_turns=usage_audit,
 summary_calculation='message responded-sent; delivery finished-started; local stage finished-started where independently established; platform waiting=union(submitted,finished) per unique task; tokens=sum(input+output) after per-session turn-counter differences')
(V/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
pathlib.Path(I['output_file']).write_text(json.dumps(doc,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':I['output_file'],'attempts':len(attempts),'requirements':[(x['requirement_id'],x['status']) for x in checks], 'waits':[len(x['waits']) for x in wait_traces],'summary':summary},ensure_ascii=False,indent=2))
