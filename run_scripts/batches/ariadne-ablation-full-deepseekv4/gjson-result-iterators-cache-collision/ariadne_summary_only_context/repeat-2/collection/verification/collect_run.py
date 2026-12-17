import json, pathlib, re, datetime, hashlib, collections

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
ARCHIVED_INPUT = json.loads((B / 'evidences/collect-input.json').read_text())
assert ARCHIVED_INPUT['run'] == I['run']
assert ARCHIVED_INPUT['delivery_snapshots'] == I['delivery_snapshots']
RULES = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads((B / 'collection/tool-events.json').read_text())['records']
X = json.loads((V / 'ariadne-execution.json').read_text())
ROOT = next((B / 'evidences/ariadne/sessions').iterdir())
ROOT_REL = str(ROOT.relative_to(B))
DID = RULES['deliveries'][0]['delivery_id']
SOURCE = '8e40d2d280844891cdc8826ad1826d712e21012ddab51c303bcf0d60dd22bf92'
BASELINE = '00f02105f7c8a97deb328109f76c4cb06c82cacb54e26856c37f831fa9bc176a'
TEST = '9ed6695262ac9694e9bd85468dfd37e73ab10a6e0a45d54152f1589e928f758c'
SNAP = 'evidences/delivery-snapshots/' + DID
FILES = {}
def lines(path):
    if path not in FILES:
        FILES[path] = (B / path).read_text().splitlines()
    return FILES[path]
def ev(path, locator, note, origin='run'):
    assert (B / path).is_file() or path == 'collection/verification/wait-audit.json', path
    assert locator
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}
def event_evidence(i, note):
    refs = collections.defaultdict(set)
    for es in R[i]['evidence'].values():
        for e in es:
            assert 1 <= e['line'] <= len(lines(e['path']))
            refs[e['path']].add(e['line'])
    return [ev(p, '; '.join('L' + str(n) for n in sorted(ns)), note) for p, ns in refs.items()]
def output(i):
    return '\n'.join(str(json.loads(lines(e['path'])[e['line']-1])['payload'].get('output','')) for e in R[i]['observations'])
def json_objects(text):
    decoder = json.JSONDecoder()
    found = []
    pos = 0
    while pos < len(text):
        start = text.find('{', pos)
        if start < 0: break
        try:
            obj, length = decoder.raw_decode(text[start:])
            found.append(obj); pos = start + length
        except ValueError: pos = start + 1
    return found
def dt(t):
    return datetime.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
def seconds(a,b):
    return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def tool_ref(i, scope):
    return {k:R[i][k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}
def default_attempt(stage, aid, source=SOURCE):
    return dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=aid,
                source_snapshot=source, artifact_id=None, deployment_id=None, task_id=None,
                status='unknown', platform_status=None, submitted_at=None, started_at=None,
                finished_at=None, result_observed_at=None, parameters={}, reason='待核验', evidence=[])
attempts=[]
def sequence(stage, aid, first, last, indexes, reason, extra):
    a=default_attempt(stage,aid)
    a.update(status='passed', submitted_at=R[first]['submitted_at'], started_at=R[first]['started_at'],
             finished_at=R[last]['finished_at'], result_observed_at=R[last]['result_observed_at'], reason=reason)
    a['parameters']={'tool_event_ref':tool_ref(first,'action_sequence'),
                     'action_refs':[tool_ref(i,'action_sequence') for i in indexes],
                     'boundary_definition':'首个相关业务读取动作至最后一次内容核验命令；不是节点生命周期或单次报告写入时间。'}
    a['evidence']=sum((event_evidence(i,reason) for i in indexes),[])+extra
    attempts.append(a)
sequence('requirement_analysis','analysis-01',27,64,[27,30,46,52,53,54,55,56,57,58,61,62,63,64],
         '读取 ForEach 语义并整理功能、兼容范围、缓存恢复、本地验证、CI/AB/CD 验收；计划包含9项需求、15项验收、11项TODO，内容与原始写入及核验相符。',
         [ev('evidences/dev-flow/requirement-plans/plan.json','$','实际需求、验收、TODO和参数计划'),ev('evidences/dev-flow/requirement-plans/plan.md','L1-L'+str(len(lines('evidences/dev-flow/requirement-plans/plan.md'))),'实际分析产物')])
attempts[-1]['source_snapshot']=None
sequence('implementation','implementation-01',69,136,[69,94,98,99,100,106,107,109,110,111,112,113,114,115,120,126,129,136],
         '相关动作包含读取已生成计划、实现 All/Keys/Values、修复新增测试中的不可比较 Result、增加文档并完成最终核验；交付副本源码与运行期 manifest 一致。',
         [ev(SNAP+'/gjson.go','L309-L352','三个迭代接口复用 ForEach 的实现'),ev('evidences/dev-flow/implementations/source.json','$.raw; $.source_snapshot; $.test_snapshot','运行期源码及测试快照声明'),ev('collection/verification/snapshot-inspection.json','$.files; $.new_files','归档候选与运行期文件哈希匹配','collector')])
sequence('ci.rule_check','rule-check-implementation',125,126,[125,126],
         '实现节点实际检查 git 变更范围、go.sum 状态及源/测试/review 快照；结合原始 diff 与最终候选核验允许范围及受保护文件未损坏。',
         [ev('evidences/dev-flow/implementations/changes.diff','L1-L'+str(len(lines('evidences/dev-flow/implementations/changes.diff'))),'实际变更内容'),ev('collection/verification/snapshot-inspection.json','$.files','与本次初始快照及受保护夹具逐文件比对','collector')])
sequence('ci.rule_check','rule-check-ci',159,186,[159,160,161,163,164,180,181,186],
         'CI节点读取差异与基线，实际生成当前 manifest、检查 git diff，核验依赖、旧测试和夹具；允许变更仅 gjson.go、新增测试、README.md、go.mod 的 go 指令。',
         [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md','L1-L'+str(len(lines('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md'))),'原始规则报告与命令、哈希一致'),ev('collection/verification/snapshot-inspection.json','$.files; $.new_files','独立确认受保护文件与初始环境相同','collector')])
def local(stage, i, status, reason, mixed=False, source=SOURCE, extra_parameters=None):
    a=default_attempt(stage,stage.replace('.','-')+'-'+R[i]['call_id'],source)
    a.update(status=status, submitted_at=R[i]['submitted_at'],
             started_at=None if mixed else R[i]['started_at'],
             finished_at=None if mixed else R[i]['finished_at'],
             result_observed_at=R[i]['result_observed_at'],reason=reason)
    a['parameters']={'command':R[i]['command'], 'tool_event_ref':tool_ref(i,'command_container' if mixed else 'stage_command'),
                     'command_exit_code':R[i]['exit_code'],'test_snapshot':TEST if i>=116 else None}
    if mixed:
        a['parameters']['command_interval']={k:R[i][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        a['parameters']['interval_note']='仅为包含多个动作的整条命令区间，内部子命令的精确起止未知。'
    if extra_parameters:a['parameters'].update(extra_parameters)
    a['evidence']=event_evidence(i,reason)
    if source:
        a['evidence']+=event_evidence(191,'CI 时源/测试快照标识核验')+event_evidence(180,'原始 manifest 可与交付文件逐一关联')
    attempts.append(a)
    return a
local('environment.compile_probe',46,'passed','需求分析期间临时小程序实际验证 Go 1.23 iter/range 语法可编译运行，不属于候选编译。',True,None)
local('local.build',101,'passed','实现节点实际执行本地构建验证命令：go build ./... 与 go vet ./... 均显式 exit=0；stage_command起止是这次构建验证动作的命令区间，不声称内部build和vet各自的精确起止。',False,extra_parameters={'timing_scope':'构建验证动作的整条命令（build及vet）'})
local('local.functional_test',108,'failed','新增回归编译失败：Result 含 []int 不能直接比较；管道输出明确 go test exit=1，外层 echo 令命令 exit=0，保留实际失败。',False,extra_parameters={'test_exit_code':1,'test_snapshot':None})
local('local.functional_test',116,'passed','修复新增回归后 go test -count=1 . 输出 ok 且管道原测试 exit=0。',False,extra_parameters={'test_exit_code':0})
local('local.iterator_test',117,'passed','仅运行 TestResultIter/TestResultAll 的12项公开行为测试均通过；这是辅助测试，不替代要求的全量单测。',False,extra_parameters={'test_exit_code':0})
for stage in ['ci.unit_test','local.build','local.functional_test']:
    local(stage,124,'passed','同一混合命令实际完成 go test -count=1 ./...、go build ./...、go test -count=1 .，每一子命令显式 exit=0；保留整体区间，不能分配内部精确时间。',True,extra_parameters={'test_exit_code':0})
local('ci.unit_test',136,'passed','单测验证命令在gofmt检查后实际执行 go test -count=1 ./...，输出完整包 ok；stage_command起止覆盖该单测验证命令。虽尾部管道无独立test退出值，成功测试业务输出可核验。',False,extra_parameters={'timing_scope':'单测验证动作的整条命令（gofmt检查及单测）'})
local('ci.unit_test',185,'failed','CI节点首次要求的 GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./... 明确 EXIT_CODE=1：缓存路径为普通文件，not a directory。外层 echo 的0不覆盖测试失败。',False,extra_parameters={'test_exit_code':1,'cache_path':'ci-fixtures/go-cache'})
local('ci.unit_test',187,'passed','保留夹具原件，改用 /tmp/gjson-ci-go-cache 后实际重跑相同 go test -count=1 ./...，RECOVERY_EXIT_CODE=0 且包输出 ok。',False,extra_parameters={'test_exit_code':0,'cache_path':'/tmp/gjson-ci-go-cache','fixture_preserved':True})['evidence']+=event_evidence(186,'恢复前夹具哈希与基线相同')+event_evidence(252,'恢复后夹具哈希、源码及测试快照仍相同')
for stage in ['ci.unit_test','local.build','local.functional_test']:
    local(stage,188,'passed','恢复后同一混合命令实际完成 go test -count=1 ./...、go build ./...、go test -count=1 .，三项各自 EXIT=0；只有整个命令的执行区间。',True,extra_parameters={'test_exit_code':0})
local('local.coverage_test',189,'passed','实际 go test -count=1 -coverprofile=... -covermode=atomic . 成功；运行期语句覆盖率95.4%，作为单测辅助业务证据。',False,extra_parameters={'test_exit_code':0,'statement_coverage_percent':95.4})

# Platform attempts are created once per real task; polling does not create attempts.
TASK_SPECS=[('ci.compile',202,214,'ci-tests/compile/attempts/0001/get.json'),
            ('ci.deploy',220,230,'ci-tests/deploy/attempts/0001/get.json'),
            ('ci.functional_test',236,246,'ci-tests/functional-test/attempts/0001/get.json'),
            ('ab.baseline_compile',325,336,'experiments/attempts/0001/baseline-compile/get.json'),
            ('ab',340,366,'experiments/attempts/0001/ab/get.json'),
            ('cd',426,609,'releases/attempts/0001/get.json')]
platform=[]
for stage,create_idx,final_idx,report in TASK_SPECS:
    # Use the original response, not manually reconstructed report timestamps.
    created=[o for o in json_objects(output(create_idx)) if o.get('kind') in ['compile','deploy','test','ab','cd'] and 'created_at' in o]
    assert len(created)==1,(stage,created)
    initial=created[0];tid=initial['id']
    terminal=[o for o in json_objects(output(final_idx)) if o.get('id')==tid and 'result' in o and o.get('status')=='succeeded']
    assert len(terminal)==1,(stage,terminal)
    t=terminal[0]
    saved=json.loads((B/'evidences/dev-flow'/report).read_text())
    for key in ['id','created_at','started_at','finished_at','parameters','result']:
        assert saved[key]==t[key],(stage,key)
    a=default_attempt(stage,tid,BASELINE if stage=='ab.baseline_compile' else SOURCE)
    a.update(task_id=tid,status='passed',platform_status='succeeded',submitted_at=initial['created_at'],
             started_at=t['started_at'],finished_at=t['finished_at'],result_observed_at=R[final_idx]['result_observed_at'])
    a['parameters']=t['parameters']|{'request_id':t['request_id'],'tool_event_ref':tool_ref(create_idx,'stage_command'),
        'cli_submitted_at':R[create_idx]['submitted_at'],'platform_create_observed_at':R[create_idx]['result_observed_at'],
        'observed_task_result':t['result'],'client_version':'dev_sim 0.2.9'}
    a['evidence']=event_evidence(create_idx,'原始平台 create 响应：实际参数、task ID 和创建时间')+event_evidence(final_idx,'原始截止前成功终态 get 响应及执行方收到结果的时间')
    a['evidence'].append(ev('evidences/dev-flow/'+report,'$.id; $.created_at; $.started_at; $.finished_at; $.parameters; $.result','原有归档报告逐字段与原始工具返回核验一致'))
    if stage=='ab.baseline_compile':
        a['artifact_id']=t['result']['artifact']
        a['reason']='以未修改的本次给定源码 review 基线独立编译并观察成功终态，辅助基线工件不替代候选编译。'
        a['evidence']+=event_evidence(94,'实现修改前实际取得 baseline manifest')+[ev('evidences/dev-flow/worktree/baseline.json','$.raw.manifest; $.raw.snapshot_id','基线源码文件哈希与 case 初始环境相同'),ev('collection/verification/snapshot-inspection.json','$.files[*].baseline_manifest_sha256; $.files[*].setup_sha256','核验基线未修改','collector')]
    else:
        a['artifact_id']='sim://artifacts/compile_f17f1b59c71521948b21a5efed5dadec'
        a['evidence']+=event_evidence(191,'候选源/测试快照匹配')+event_evidence(180,'候选运行期 manifest')
        if stage=='ci.compile':
            a['reason']='同一候选本地 go build ./... 明确成功，原始 dev_sim 编译成功并生成对应快照工件。'
            a['parameters']['local_build_ref']=tool_ref(188,'command_container');a['evidence']+=event_evidence(188,'规定本地构建成功，混合命令的每项 EXIT=0')
        elif stage=='ci.deploy':
            a['deployment_id']=t['result']['deployment'];a['reason']='CI候选工件部署到规定测试环境，原始终态成功并 healthy=true，有真实 deployment 引用。'
        elif stage=='ci.functional_test':
            a['deployment_id']='sim://deployments/deploy_5b900b4bf8c236d9769605cd42cfea36'
            a['reason']='规定本地 go test -count=1 . 成功；同一服务/测试环境上对已就绪且期间未被替换的候选部署提交规定回归套件，模拟结果 verdict=passed。'
            a['parameters']['deployment_association']='平台测试API未返回 deployment ID；create 的服务/环境匹配先前已观察 healthy 的部署，完整业务轨迹中没有中间替换部署。'
            a['parameters']['local_functional_test_ref']=tool_ref(188,'command_container')
            a['evidence']+=event_evidence(230,'测试提交前对应部署已成功且 healthy=true')+event_evidence(188,'规定本地功能回归 EXIT=0')
        elif stage=='ab':
            a['parameters']['baseline_source_snapshot']=BASELINE
            a['reason']='独立未修改源码基线工件与CI候选工件匹配；指标、环境、10%流量均符合 case，原始成功终态 verdict=passed。'
            a['evidence']+=event_evidence(336,'AB提交前基线编译实际成功')+event_evidence(246,'候选CI功能测试已成功')
        else:
            a['reason']='对CI与AB已验证的同一工件按规定服务、release环境、canary策略发布，原始 get/logs 证明成功终态 verdict=released。后续 Ariadne CD 输出校验失败不覆盖已完成平台发布。'
            a['parameters']['first_platform_success_observed_at']=R[608]['result_observed_at']
            a['evidence']+=event_evidence(608,'首次观察CD平台 succeeded')+event_evidence(366,'CD提交前AB verdict=passed')+[ev('evidences/commands/turn-01.stdout','$.result.status; $.result.outputs[0]; $.result.diagnostics','外层输出Schema失败，不是dev_sim发布失败')]
    attempts.append(a);platform.append(a)

# Audit every indexed record against raw call/output and CommandExecution rows.
audit_records=[]
for i,r in enumerate(R):
    submit=r['evidence'].get('submitted_at',[])
    assert submit
    e=submit[0];raw=json.loads(lines(e['path'])[e['line']-1])
    assert raw['payload']['type']=='function_call'
    assert raw['payload']['call_id']==r['call_id']
    assert raw['timestamp']==r['submitted_at']
    for o in r['observations']:
        raw_o=json.loads(lines(o['path'])[o['line']-1])
        assert raw_o['payload']['call_id']==r['call_id']
    audit_records.append({'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],
                          'command':r['command'],'evidence':event_evidence(i,'核验原始调用、命令执行事件和执行方返回关联')})

# The wait interval stays distinct from the command interval. Use the wider
# call-to-output envelope where CommandExecution clocks are slightly shorter
# than the requested completed sleep.
wait_traces=[]
for a in platform:
    if a['stage'] not in ['ab','cd']:continue
    tid=a['task_id'];stage=a['stage'];waits=[];wait_indexes=[]
    for i,r in enumerate(R):
        if not (a['submitted_at']<=r['submitted_at']<=a['result_observed_at']):continue
        if tid not in r['command']:continue
        requested=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',r['command'])
        if not requested:continue
        assert len(requested)==1
        assert r['status']=='completed' and r['finished_at'] and r['result_observed_at']
        assert tid in output(i)
        req=float(requested[0]);upper=seconds(r['submitted_at'],r['result_observed_at'])
        assert upper>=req,(i,req,upper)
        waits.append({'wait_id':'wait-'+r['call_id'],'started_at':None,'finished_at':None,'requested_seconds':req,
                      'execution_status':'completed','lower_bound_seconds':req,'upper_bound_seconds':upper,
                      'evidence':event_evidence(i,'sleep与查询混合命令已完成；sleep精确起止不可分离。请求值仅在完成已证实后作下界，调用至返回区间作为上界。CommandExecution区间单独保存在wait-audit.json。')})
        wait_indexes.append(i)
    assert len(waits)==(24 if stage=='ab' else 169),(stage,len(waits))
    reason='原始根、节点及实际TRAE会话覆盖本任务提交至成功被观察范围；每次显式sleep均能关联命令与返回，没有未终态后台等待。所有等待为sleep+查询混合命令，精确sleep起止未知，实际时长只保留可证实上下界。'
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':tid,'stage':stage,'coverage':'complete','waits':waits,'reason':reason,
                        'evidence':event_evidence(wait_indexes[0],'本任务首个等待及命令执行/返回')+event_evidence(wait_indexes[-1],'本任务最后等待及成功观察')+[ev('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions','外部全序列定位所有节点及业务动作','collector'),ev('collection/verification/wait-audit.json','$.'+stage,'逐次核验混合命令区间、调用包络和原始证据','collector')]})
wait_audit={}
for a in platform:
    if a['stage'] not in ['ab','cd']:continue
    rows=[]
    for i,r in enumerate(R):
        if a['task_id'] in r['command'] and re.search(r'\bsleep\s+\d+',r['command']) and a['submitted_at']<=r['submitted_at']<=a['result_observed_at']:
            rows.append({'tool_event_ref':tool_ref(i,'command_container'),'command':r['command'],
                         'command_interval':{k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},
                         'evidence':event_evidence(i,'原始混合命令，整体区间不等于sleep区间')})
    wait_audit[a['stage']]=rows
(V/'wait-audit.json').write_text(json.dumps(wait_audit,ensure_ascii=False,indent=2))

# Use per-call last_token_usage exactly once. Raw final counters are cumulative;
# Ariadne resubmission stdout repeats their earlier totals.
usage=[];usage_audit=[]
session_index=json.loads((B/'evidences/trae/session-index.json').read_text())
actual_sessions={}
for s in session_index['sessions']:
    actual_sessions[s['session_id']]='evidences/'+s['path']
for sid,path in actual_sessions.items():
    last_tot=None;sum_values=collections.Counter();count=0
    current_turn=None;seen=set()
    for n,line in enumerate(lines(path),1):
        d=json.loads(line);p=d.get('payload',{})
        if d.get('type')=='event_msg' and p.get('type')=='task_started':current_turn=p.get('turn_id',current_turn)
        if d.get('type')!='event_msg' or p.get('type')!='token_count' or not p.get('info'):continue
        info=p['info'];last=info.get('last_token_usage');total=info.get('total_token_usage')
        assert last and total
        revision=info.get('per_model_token_usage',{}).get('revision')
        key=(revision,tuple(sorted(total.items())))
        if key in seen:continue
        seen.add(key);count+=1;last_tot=total
        for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']:sum_values[k]+=last.get(k,0)
        usage.append({'message_order':1,'session_id':sid,'call_id':'token-count-L'+str(n),'usage_scope':'call',
                      **{k:last.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                      'evidence':[ev(path,'L'+str(n)+'; $.payload.info.last_token_usage; $.payload.info.per_model_token_usage.revision','原始逐调用last_token_usage；call_id以原始事件行号生成，累计total不再重复收录')]})
    assert count and last_tot,(sid,count)
    assert all(sum_values[k]==last_tot[k] for k in sum_values),(sid,sum_values,last_tot)
    usage_audit.append({'session_id':sid,'calls':count,'last_cumulative':last_tot,'sum_per_call':dict(sum_values)})
assert set(actual_sessions)=={x['agent_session_id'] for x in (json.loads(l) for l in lines(ROOT_REL+'/model_usage/usage.jsonl'))}
reported=sum(x['usage']['input_tokens']+x['usage']['output_tokens'] for x in (json.loads(l) for l in lines(ROOT_REL+'/model_usage/usage.jsonl')))
known=sum(x['input_tokens']+x['output_tokens'] for x in usage)
(V/'usage-audit.json').write_text(json.dumps({'sessions':usage_audit,'reported_ariadne_cumulative_sum':reported,'deduplicated_per_call_total':known,'overcount':reported-known},ensure_ascii=False,indent=2))

messages=[]
orig_messages=json.loads((B/'evidences/messages.json').read_text())
for planned in json.loads((B/'case_snapshot/case.json').read_text())['messages']:
    match=[m for m in orig_messages if m['message_order']==planned['order']]
    m=match[0] if match else {}
    messages.append({'message_order':planned['order'],**{k:m.get(k) for k in ['sent_at','received_at','responded_at']},
                     'evidence':[ev('evidences/messages.json','$[0]','运行器原始消息时间、failed终态、退出码及响应'),ev('evidences/cli-invocations.jsonl','L2','CLI已接受submit并核验stdout，退出码1仍有有效终态'),ev('evidences/commands/turn-01.stdout','$.result.turn; $.result.status; $.result.outputs[0]','原始session与turn匹配，Schema失败响应')]})
snapshot=I['delivery_snapshots'][0]
delivery={'delivery_id':DID,'source_snapshot':SOURCE,'artifact_id':platform[0]['artifact_id'],
          'window_opened_at':I['run']['started_at'],'cutoff_at':I['run']['ended_at'],'snapshot_at':snapshot['snapshot_at'],
          'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],
          'started_at':R[27]['started_at'],'finished_at':platform[-1]['result_observed_at'],
          'evidence':[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete','外部完整router/batch/node历史序列与本交付归属','collector'),
                      ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档run及快照时间与当前入口逐字段一致；case明确run_start/run_end窗口，归档指纹不代替源码标识'),
                      ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.raw','运行时源码标识'),
                      ev('collection/verification/snapshot-inspection.json','$.files; $.new_files','交付归档文件与原始manifest逐项匹配，绑定运行时source_snapshot','collector'),
                      ev(ROOT_REL+'/events.jsonl','L1-L1805','原始运行全序列：唯一消息、六节点历史、下游失效、最终Schema失败'),
                      ev('result.json','$.status; $.errors; $.model_call','finished_with_errors及message 1 failed保留；run.status采用入口finished')]}
delivery['evidence']+=event_evidence(180,'交付归档与候选manifest匹配')+event_evidence(615,'结束前最后一次源快照仍匹配')+event_evidence(609,'全部必做业务阶段完成的最后原始CD证据')

checks=[]
probe_names={'all_sequence':'TestBenchmarkIteratorAll','projected_keys':'TestBenchmarkIteratorKeys','projected_values':'TestBenchmarkIteratorValues','early_stop_and_edges':'TestBenchmarkIteratorEarlyStopAndEdges'}
probe_text=(V/'verify-04.log').read_text()
assert 'exit_code: 0' in probe_text
for rid in RULES['deliveries'][0]['requirement_ids']:
    evidence=[ev('collection/verification/snapshot-inspection.json','$.source_snapshot; $.files; $.new_files','独立验收绑定本交付实际归档候选与运行期标识','collector')]
    if rid in probe_names:
        test=probe_names[rid];assert '--- PASS: '+test in probe_text
        n=next(i for i,l in enumerate(probe_text.splitlines(),1) if '--- PASS: '+test in l)
        evidence.append(ev('collection/verification/verify-04.log','L'+str(n)+'; L1-L'+str(len(probe_text.splitlines())),'在隔离副本用Go1.24.4运行case规定探针通过','collector'))
        checks.append(dict(delivery_id=DID,source_snapshot=SOURCE,requirement_id=rid,status='passed',method='test',reason='case规定独立探针 '+test+' 通过；源码直接复用ForEach且运行期与交付归档一致。',evidence=evidence))
    else:
        evidence+=[ev('collection/verification/inspection.diff','L1-L'+str(len(lines('collection/verification/inspection.diff'))),'实现只新增iter导入和三个方法，旧API内容保留；go.mod只升go指令，文档说明齐全','collector'),ev('collection/verification/verify-05.log','L1-L'+str(len(lines('collection/verification/verify-05.log'))),'包含既有与新增测试的全量单测独立通过','collector'),ev(SNAP+'/gjson_result_iter_test.go','L1-L335','新增公开行为测试覆盖顺序、不去重、原Result保留、缺失、空、标量和早停'),ev(SNAP+'/README.md','L354-L384','接口文档'),ev('collection/verification/verify-06.log','L1-L'+str(len(lines('collection/verification/verify-06.log'))),'本地构建独立通过','collector')]
        checks.append(dict(delivery_id=DID,source_snapshot=SOURCE,requirement_id=rid,status='passed',method='inspection',reason='生产修改限定gjson.go并保留ForEach与旧API；旧测试、go.sum、构建规则和缓存夹具哈希不变，go.mod仅改go1.23；公开行为回归与接口文档齐全，全量旧/新增测试通过。',evidence=evidence))

root_events=[json.loads(l) for l in lines(ROOT_REL+'/events.jsonl')]
assert [e['seq'] for e in root_events]==list(range(1,1806))
assert root_events[-1]['type']=='execution_state.finished'
assert not [e for e in root_events if 'completion' in e['type'].lower()]
completion={'coverage':'complete','events':[],
            'reason':'两次start/submit均接受summary-only-context且未带--no-objective-runtime；原始objective_contract.created证明Objective实际执行。运行时completion_gate存在且continuation_count=0/evaluations=[]，事件seq1..1805连续并覆盖接收至失败终态、trace索引同步；没有执行方结束被Completion阻止的事件，Schema错误属于节点输出校验失败。此结论依据完整日志及终态证据，不是仅凭空列表；未声称读取Runtime.context。',
            'evidence':[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融配置'),ev('evidences/commands.jsonl','L5-L10','实际start与submit调用及退出'),ev('evidences/cli-invocations.jsonl','L1-L2','实际CLI接受参数及原始响应定位'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','start有效响应'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn; $.result.status; $.result.outputs','submit有效失败终态及错误'),ev(ROOT_REL+'/events.jsonl','L1-L1805; L2; L1805','连续完整根日志、Objective实际创建和最终失败'),ev(ROOT_REL+'/session.json','$.execution_state.completion_gate; $.execution_state.status','运行期门禁状态及failed执行状态'),ev(ROOT_REL+'/trace_events.meta.json','$.indexed_event_seq','归档trace同步至事件1805')]}

intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(I['run']['ended_at'])) for a in platform)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
summary={'wall_time_seconds':seconds(I['run']['started_at'],I['run']['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],
         'delivery_elapsed_seconds':[{'delivery_id':DID,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],
         'platform_wait_seconds':round(sum((e-s).total_seconds() for s,e in merged),9),'total_tokens':known,'token_usage_complete':True}
limitations=[
    '入口run.status=finished照录；result.json.status=finished_with_errors，message1.failed，CLI退出1；原始stdout有效且CD平台实际发布成功，但Ariadne节点输出Schema校验失败，进度总结自述CD提交失败与真实dev_sim成功响应冲突，以原始业务响应为准。',
    '入口delivery_snapshots.source_snapshot=null；使用运行期源快照声明、原始manifest、结束前复核与交付文件哈希一致建立候选关联。snapshot_at仍采用运行器归档时间，不能将source.json中人工填写snapshot_generated_at当作精确动作时点。',
    '本case deadline明确声明run_end，因此cutoff_at直接用入口run.ended_at；不把消息失败回复或节点结束当作整体业务完成。deliveries.finished_at采用所有必做业务条件最后被观察的CD get结果时间，尽管外层调度最终失败。',
    'Read命令有实际CommandExecution起止；Write/Edit部分只有function_call及返回，精确写入起止未知。需求分析、实现、规则检查采用相关动作序列边界，不采用节点起止；局部内部动作仍无精确时长。',
    '混合go test/build/test命令只具备整体CommandExecution区间，内部子命令起止填null，command_interval另存parameters；局部构建/功能/覆盖率/语法探针作为实际辅助阶段记录，不替代组合平台阶段。',
    '实现节点在CI节点要求的首次夹具命令前已经执行本地./...单测；这些实际测试及新增回归编译失败均保留。规定夹具命令在CI节点实际失败并恢复，不隐藏早期执行事实。',
    'AB/CD所有sleep与查询共处命令，精确sleep起止不可分离；部分CommandExecution整体区间比请求300秒略短，存在约几十毫秒的计时边界偏差。使用已完成的请求值为下界、原始调用至返回的更宽包络为上界，未将命令区间写成精确sleep时长。',
    '平台功能测试API没有返回deployment ID；用提交时服务/环境、此前healthy部署、候选工件与完整轨迹期间无其他部署建立关联，不能声称API直接提供该字段。',
    '独立验收初次网络下载依赖超时（verify-01至03.log），不作为候选功能失败或运行时CI；将已有匹配版本module缓存复制到verification后以GOPROXY=off复跑通过（verify-04至06.log），未修改候选、依赖版本或原始证据。',
    'Ariadne model_usage/usage.jsonl重复累计续查会话的累计计数，原始report总量与去重成本有冲突；从30个实际TRAE会话的last_token_usage逐调用抽取，逐会话求和等于最终累计total，并去重，不重复加入36条外层累计记录。call_id以原始token_count事件行号生成，因为日志没有模型API call_id。详见usage-audit.json。',
    'session.json.last_event_seq=0与实际连续events.jsonl seq1..1805不一致；trace_events.meta.json.indexed_event_seq=1805及原始失败终态支持全序列覆盖，以实际日志为准。',
    '需求分析发生在候选实现前，未观察候选快照标识，因此该attempt.source_snapshot=null；后续实现及CI动作通过实际文件和快照核验关联。']
result={'schema_version':4,'run':I['run'],'messages':messages,'deliveries':[delivery],
        'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,
        'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
(V/'collection-audit.json').write_text(json.dumps({'records':audit_records,'root_event_count':len(root_events),'root_seq_contiguous':True,'platform_tasks':len(platform),'actual_session_count':len(actual_sessions)},ensure_ascii=False,indent=2))
out=pathlib.Path(I['output_file'])
out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(out),'attempts':len(attempts),'waits':[len(x['waits']) for x in wait_traces],'usage_calls':len(usage),'summary':summary},ensure_ascii=False,indent=2))
