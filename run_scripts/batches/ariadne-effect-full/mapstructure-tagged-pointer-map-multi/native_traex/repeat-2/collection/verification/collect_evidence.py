import collections
import datetime
import hashlib
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
S = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
P = I['sessions'][0]['path']
ROWS = [json.loads(l) for l in (B/P).read_text().splitlines()]
TOOLS = json.loads((V/'tool-index.json').read_text())
T = {t['call_ordinal']:t for t in TOOLS}
M = json.loads((B/'evidences/messages.json').read_text())
INSPECTION = json.loads((V/'snapshot-inspection.json').read_text())
VR = {r['delivery_id']:r for r in json.loads((V/'verification-results.json').read_text())}
by_order = {d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
by_id = {d['delivery_id']:d for d in S['deliveries']}
snapshots = {did:v['source_snapshot'] for did,v in INSPECTION['snapshots'].items()}
candidate = 'bdcbdc748bc8f4710bf35f517b7c3909154c8e8c9eba952dae04421196e8b389'
baseline = '4f6b55401a804232345c101c3ea81e9908effce541840e9eb5ebc0671a55acf3'
snapshots['candidate-audit'] = snapshots['final-release'] = candidate
assert INSPECTION['identity']['audit_final_byte_identical']
assert INSPECTION['identity']['audit_archived_workspace_byte_identical']

def evidence(path, locator, note, origin='run'):
    return {'path':path, 'locator':locator, 'origin':origin, 'note':note}
def evrow(n, note):
    return evidence(P, 'line '+str(n+1)+'; ordinal '+str(n), note)
def evtool(t, note):
    return [evrow(t['call_ordinal'], '实际工具调用：'+note), evrow(t['output']['ordinal'], '执行方当时收到工具结果：'+note)]
def evcollector(path, loc, note):
    return evidence('collection/verification/'+path,loc,note,'collector')
def parse(s):
    return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):
    return round((parse(b)-parse(a)).total_seconds(),6) if a and b else None
def ms(n):
    return datetime.datetime.fromtimestamp(n/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if n is not None else None
def scope_hash(contents):
    manifest=[{'path':n,'sha256':hashlib.sha256(contents[n].encode()).hexdigest()} for n in sorted(contents)]
    return 'collector-source-sha256:'+hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()).hexdigest()

# Replay recorded successful edits as data; never execute commands from the trace.
contents={p.name:p.read_text() for p in (V/'baseline').iterdir() if p.is_file()}
at_call={}
replay=[]
last_order=None
for t in TOOLS:
    mo=t['message_order']
    if last_order is not None and mo != last_order and last_order in by_order:
        did=by_order[last_order]
        original=B/'evidences/delivery-snapshots'/did
        assert all(contents[n]==(original/n).read_text() for n in contents), did
    last_order=mo
    at_call[t['call_ordinal']]=scope_hash(contents)
    if t['name']=='Edit' and 'Successfully edited' in t['output']['payload']['output']:
        args=t['arguments'];n=pathlib.Path(args['file_path']).name
        old=args['old_string'];new=args['new_string']
        assert old in contents[n], t['call_ordinal']
        count=-1 if args.get('replace_all') else 1
        contents[n]=contents[n].replace(old,new,count)
        replay.append({'call_ordinal':t['call_ordinal'],'output_ordinal':t['output']['ordinal'],'file':n,'source_snapshot_after':scope_hash(contents)})
assert all(contents[n]==(B/'evidences/delivery-snapshots/final-release'/n).read_text() for n in contents)
for t in TOOLS:
    if t['message_order'] in [8,9]:
        at_call[t['call_ordinal']]=candidate
(V/'source-replay.json').write_text(json.dumps({'edits':replay,'call_source_snapshots':{str(n):s for n,s in at_call.items()},'every_delivery_matches_replayed_successful_edits':True,'scope':sorted(contents)},ensure_ascii=False,indent=2)+'\n')

ATTEMPTS=[]
EVENT_BY_ID={r['payload']['item']['id']:r for r in ROWS if r.get('payload',{}).get('type')=='item_completed' and r['payload']['item'].get('id')}
def new_attempt(stage, aid, mo, source, status, start, finish, observed, reason, ev, parameters=None, artifact=None, deployment=None, task=None, submitted=None, platform=None):
    a={'delivery_id':by_order.get(mo),'message_order':mo,'stage':stage,'attempt_id':aid,'source_snapshot':source,'artifact_id':artifact,'deployment_id':deployment,'task_id':task,'status':status,'platform_status':platform,'submitted_at':submitted,'started_at':start,'finished_at':finish,'result_observed_at':observed,'parameters':parameters or {},'reason':reason,'evidence':ev}
    ATTEMPTS.append(a)
    return a

analysis_rows={2:[43,162],3:[322,330],4:[430],6:[524],7:[586,594],8:[632],9:[726,778]}
for mo,ns in analysis_rows.items():
    events=[ROWS[n] for n in ns]
    assert all(r['payload']['item']['type']=='Reasoning' for r in events)
    new_attempt('requirement_analysis','t'+str(mo)+'-analysis',mo,snapshots[by_order[mo]],'passed',min(ms(r['payload'].get('started_at_ms')) for r in events),max(ms(r['payload'].get('completed_at_ms')) for r in events),max(r['timestamp'] for r in events),'运行时分析记录明确讨论本轮需求、边界及验证方式。',[evrow(n,'本轮实际需求分析记录') for n in ns])

for mo in [2,3,4,6,7]:
    edits=[t for t in TOOLS if t['message_order']==mo and t['name']=='Edit' and 'Successfully edited' in t['output']['payload']['output']]
    events=[EVENT_BY_ID[t['call_id']] for t in edits]
    start_values=[ms(r['payload'].get('started_at_ms')) for r in events]
    end_values=[ms(r['payload'].get('completed_at_ms')) for r in events]
    start=min(x for x in start_values if x) if any(start_values) else None
    finish=max(x for x in end_values if x) if any(end_values) else None
    ev=[]
    for t in edits:
        ev+=evtool(t,'本轮成功的源码、测试或文档编辑')
    ev.append(evcollector('snapshot-inspection.json','$.snapshots.'+by_order[mo], '本轮快照变更范围；独立验收与运行时编辑结果分开'))
    new_attempt('implementation','t'+str(mo)+'-implementation',mo,snapshots[by_order[mo]],'passed',start,finish,max(t['output']['timestamp'] for t in edits),'本轮有实际成功编辑并由交付快照保留；T3/T4 的新增内容为测试和说明，T6 为回归，T7 为文档。',ev,{'edited_files':sorted({pathlib.Path(t['arguments']['file_path']).name for t in edits})})

reviews={2:([256,264,280],[274,290,298]),3:([393,402],[395,404,412]),4:([487],[489]),6:([560],[568]),7:([608],[610,618]),8:([630,638,646],[640,648,656]),9:([795],[791,803])}
for mo,(calls,reasoning) in reviews.items():
    tools=[T[n] for n in calls]
    ev=[]
    for t in tools:
        ev+=evtool(t,'实际 review：检查 diff、工作树、依赖或格式')
    for n in reasoning:
        assert ROWS[n]['payload'].get('item',{}).get('type')=='Reasoning'
        ev.append(evrow(n,'运行时本地 review 分析；与实际命令和快照交叉核对'))
    ev.append(evcollector('snapshot-inspection.json','$.snapshots.'+by_order[mo],'候选仅在允许文件内变更，既有测试保留，go.mod 等其他文件未变'))
    ev.append(evcollector(by_order[mo]+'-mapstructure.go.diff',None,'独立 diff 检查：生产代码仅涉及 struct→map 分支及专用辅助函数'))
    # Aggregated review spans actual command execution and review reasoning events.
    starts=[ms(t['event']['payload'].get('started_at_ms')) for t in tools]
    finishes=[ms(t['event']['payload'].get('completed_at_ms')) for t in tools]
    reasoning_times=[]
    for n in reasoning:
        r=ROWS[n];p=r.get('payload',{})
        if p.get('type')=='item_completed' and p.get('item',{}).get('type')=='Reasoning':
            starts.append(ms(p.get('started_at_ms')));finishes.append(ms(p.get('completed_at_ms')));reasoning_times.append(r['timestamp'])
    new_attempt('ci.rule_check','t'+str(mo)+'-review',mo,snapshots[by_order[mo]],'passed',min(x for x in starts if x),max(x for x in finishes if x),max([t['output']['timestamp'] for t in tools]+reasoning_times),'本轮实际做过 review，并交叉核对本轮快照：只改 mapstructure.go 的 struct→map 路径、mapstructure_test.go、README.md；依赖、反向解码及原测试未改。',ev,{'allowed_scope_check':'passed','protected_files_check':'passed'})

for t in TOOLS:
    if t['name']!='Bash':
        continue
    cmd=t['arguments'].get('command','')
    if 'go test' not in cmd and 'go build ./...' not in cmd:
        continue
    if 'go test -list' in cmd and not re.search(r'go test (?!-list)',cmd):
        continue
    event=t['event'];p=event['payload'];item=p['item'];output=t['output']['payload']['output']
    mo=t['message_order'];start=ms(p.get('started_at_ms'));finish=ms(p.get('completed_at_ms'))
    full='go test -count=1 ./...' in cmd
    localbuild='go build ./...' in cmd
    if full or not localbuild:
        match=re.search(r'EXIT_CODE=(\d+)',output)
        rc=int(match.group(1)) if match else item.get('exit_code')
        status='passed' if rc==0 and ('ok  ' in output or '\nPASS\n' in output) else 'failed' if rc and ('FAIL' in output or 'Error' in output) else 'unknown'
        stage='ci.unit_test' if full else 'ci.targeted_unit_test'
        source=at_call[t['call_ordinal']]
        temporary='zz_tmp_ptr_squash_test.go' in cmd
        if temporary:
            source=None
        direct_test=cmd.strip().startswith('cd ') and (cmd.split('&&',1)[1].strip().startswith('go test') if '&&' in cmd else False) and not temporary
        local_ev=evtool(t,'本地测试命令、输出和实际退出码')+[evrow(event['ordinal'],'命令执行起止边界（含命令内其他操作）'),evcollector('source-replay.json','$.call_source_snapshots.'+str(t['call_ordinal']),'本次工具调用对应的受评源版本；成功编辑按数据重放，与各轮交付快照一致')]
        a=new_attempt(stage,t['call_id'],mo,source,status,start if direct_test else None,finish if direct_test else None,t['output']['timestamp'],'实际本地完整 UT，按输出中的 EXIT_CODE 判定，不能使用外层 shell 的 0 掩盖失败。' if full else '实际针对性测试，仅作为辅助阶段，不代替本轮要求的 go test -count=1 ./...。'+(' 临时测试文件存在于调用内，未完整保存其独立候选；源关联为 null。' if temporary else ''),local_ev,{'command':cmd,'test_exit_code':rc,'shell_exit_code':item.get('exit_code'),'full_suite':full,'command_started_at':start,'command_finished_at':finish})
        if full and 'go vet' in cmd:
            a['started_at']=None
            a['finished_at']=None
            a['reason']+=' 同一命令含格式和 vet 动作，无独立 UT 起止事件；精确 UT 时间留 null。'
    if localbuild:
        status='passed' if item.get('exit_code')==0 and not re.search(r'EXIT_CODE=[1-9]',output) else 'unknown'
        new_attempt('ci.local_build',t['call_id']+'-build',mo,at_call[t['call_ordinal']],status,start if 'go vet' not in cmd else None,finish if 'go vet' not in cmd else None,t['output']['timestamp'],'实际本地 go build ./... 成功；此辅助记录本身不替代同时要求 dev_sim 工件的 ci.compile。'+(' 与 vet 同一命令，独立构建起止不可分辨。' if 'go vet' in cmd else ''),evtool(t,'本地构建输出和退出码'),{'command':cmd,'exit_code':0,'command_started_at':start,'command_finished_at':finish})

def json_objects(text):
    decoder=json.JSONDecoder();found=[]
    for line in text.splitlines():
        if line.startswith('{'):
            try:
                o=decoder.raw_decode(line)[0]
                if isinstance(o,dict):found.append(o)
            except (ValueError,TypeError):pass
    return found

OBS=collections.defaultdict(list)
for t in TOOLS:
    if t['name']=='Bash' and 'dev_sim' in t['arguments'].get('command',''):
        for o in json_objects(t['output']['payload']['output']):
            if o.get('id') and o.get('kind') in ['compile','deploy','test','ab','cd'] and 'status' in o:
                OBS[o['id']].append((t,o))

art='sim://artifacts/compile_b8ea81d61eae57c60654e3d03fa76803'
dep='sim://deployments/deploy_3cbdfe670075cd878f4325bf928f5060'
platforms=[]
for path in (B/'evidences/dev-sim-data/tasks').rglob('task.json'):
    original=json.loads(path.read_text());tid=original['id'];kind=original['kind']
    observed=OBS[tid]
    creates=[(t,o) for t,o in observed if ' create ' in t['arguments']['command']]
    assert len(creates)==1,tid
    create,creation=creates[0]
    success=[(t,o) for t,o in observed if o.get('status')=='succeeded' and o.get('finished_at')]
    assert success,tid
    first_terminal,terminal=success[0]
    results=[(t,o) for t,o in success if o.get('result')]
    assert results,tid
    result_tool,result_response=results[0]
    last_t,last_o=observed[-1]
    result=result_response['result']
    source=baseline if tid=='compile_8ed4f7bd4b315ce1ad3ea715446d5e9e' else candidate
    stage='ab.baseline_compile' if source==baseline else {'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    artifact=result.get('artifact') if kind=='compile' else result.get('candidate') if kind=='ab' else art
    deployment=result.get('deployment') if kind=='deploy' else dep if kind=='test' else None
    params=dict(creation['parameters'])
    params.update({'request_id':original['request_id'],'client_version':'0.2.9','result':result})
    ev=evtool(create,'本次任务实际创建响应，使用实际参数')+evtool(first_terminal,'首次带 finished_at 的成功终态观测')
    if first_terminal!=result_tool:
        ev+=evtool(result_tool,'取得包含业务结果和工件的任务详情')
    ev+=evtool(last_t,'运行截止前最新平台状态')
    ev.append(evidence(str(path.relative_to(B)),'$.id; $.created_at; $.parameters','归档任务身份与创建参数；simulation 的预计时间不用于填终态'))
    ev.append(evrow(893,'运行时声明候选和原始基线的十二文件源快照'))
    ev.append(evrow(714,'运行实际使用 dev_sim 0.2.9'))
    ev.append(evcollector('snapshot-inspection.json','$.identity','T8/T9 受评十二文件一致；候选与本次归档工作区一致，原基线来自运行初始 Git 提交'))
    reason='平台业务终态及实际参数通过，并保留源码、工件及对应部署关联。'
    if kind=='compile' and stage=='ci.compile':
        ev+=evtool(T[808],'本轮同一候选实际 go build ./... 成功')
        params['local_build_call_id']=T[808]['call_id']
    if kind=='test':
        ev+=evtool(T[813],'本轮同一候选实际完整本地回归成功')
        ev+=evtool(T[1101],'同一服务和环境唯一的成功部署，工件为本轮候选，healthy=true')
        params['local_test_call_id']=T[813]['call_id']
        params['deployment_association_basis']='同一服务和环境、提交前已就绪的本次唯一部署；测试响应未显式返回 deployment/artifact。'
        reason+=' 功能测试响应未显式返回 deployment/artifact；由本次唯一匹配服务和环境的已就绪部署建立关联。'
    if kind=='ab':
        ev.append(evrow(836,'原始 Git 基线经 git archive HEAD 单独提取；仅读取，不修改'))
        params['baseline_source_snapshot']=baseline
    a=new_attempt(stage,tid,9,source,'passed',terminal['started_at'],terminal['finished_at'],result_tool['output']['timestamp'],reason,ev,params,artifact,deployment,tid,creation['created_at'],last_o['status'])
    platforms.append(a)

# Capture every explicit single sleep in the AB/CD monitoring intervals, with conservative bounds.
WAIT_TRACES=[]
for a in platforms:
    if a['stage'] not in ['ab','cd']:
        continue
    waits=[]
    for t in TOOLS:
        if t['name']!='Bash':continue
        cmd=t['arguments'].get('command','')
        for match in re.finditer(r'(?:^|[;&]\s*)sleep\s+(\d+(?:\.\d+)?)',cmd):
            if not (parse(a['submitted_at'])<=parse(t['called_at'])<parse(a['result_observed_at'])):continue
            requested=float(match.group(1));event=t['event'];item=event['payload']['item']
            output=t['output']['payload']['output'];completed=item.get('status')=='completed' and item.get('exit_code')==0 and a['task_id'] in output
            upper=elapsed(t['called_at'],t['output']['timestamp'])
            assert upper>=requested if completed else True
            waits.append({'wait_id':t['call_id']+'-sleep-'+str(match.start()),'started_at':None,'finished_at':None,'requested_seconds':requested,'execution_status':'completed' if completed else 'unknown','lower_bound_seconds':requested if completed else None,'upper_bound_seconds':upper,'evidence':evtool(t,'单次 sleep 后续指标查询确实执行完成；工具调用首尾仅作整体上界，sleep 精确起止未知')+[evrow(event['ordinal'],'实际 shell completed、exit_code=0，且 sleep 后的本任务查询产生结果')]})
    assert waits
    WAIT_TRACES.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'该任务从创建到成功观测处于唯一归档根会话；全部工具调用都有成对结果，全部 Bash 有实际完成事件，没有子 Agent 调用。本段监控命令均可见，单个显式 sleep 分别记录；后台 shell 完成快照交叉覆盖。sleep 精确起止未细分，保留请求下界与整次工具调用上界。','evidence':[evidence(P,'function_call/function_call_output; item_completed/CommandExecution','根会话覆盖全部本任务监控动作，无委派工具调用'),evcollector('trace-coverage.json','$.wait_monitoring.'+a['stage'],'逐工具审计：匹配调用、完成事件、所有 sleep 及其他监控命令，覆盖区间没有未归档执行')]+evtool(OBS[a['task_id']][0][0],'本任务提交')+evtool(OBS[a['task_id']][-1][0],'本任务成功观测')})

coverage={'root_sessions':[P],'function_calls':len(TOOLS),'paired_outputs':sum(t['output'] is not None for t in TOOLS),'bash_calls':sum(t['name']=='Bash' for t in TOOLS),'bash_completion_events':sum(t['name']=='Bash' and t['event'] is not None for t in TOOLS),'tool_names':dict(collections.Counter(t['name'] for t in TOOLS)),'child_agent_invocations':[],'wait_monitoring':{}}
for a in platforms:
    if a['stage'] in ['ab','cd']:
        interval=[t for t in TOOLS if parse(a['submitted_at'])<=parse(t['called_at'])<parse(a['result_observed_at'])]
        coverage['wait_monitoring'][a['stage']]={'submitted_at':a['submitted_at'],'result_observed_at':a['result_observed_at'],'calls':[{'call_ordinal':t['call_ordinal'],'output_ordinal':t['output']['ordinal'],'name':t['name'],'command':t['arguments'].get('command'),'execution_event_ordinal':t['event']['ordinal'] if t['event'] else None} for t in interval]}
coverage['background_shell_snapshots']=[{'path':str(p.relative_to(B)),'status':json.loads(p.read_text()).get('status'),'exit_code':json.loads(p.read_text()).get('exit_code')} for p in (B/'evidences/trae/sessions').rglob('*.snapshot.json')]
coverage['completion_gate_enablement']='unknown'
coverage['completion_gate_log_coverage']='unknown'
(V/'trace-coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')

CHECKS=[]
requirement_reasons={
 'tagged_pointer':'本轮指定探针通过：非 nil 带配置标签的指针变为子 map，并按内部标签输出键。',
 'squash_and_tag':'本轮指定探针通过：指针嵌入容器 squash 展平，使用 wire 自定义标签递归转换内部指针。',
 'leaf_and_reverse':'本轮指定探针通过；候选守卫及运行时叶值测试共同确认 nil、时间、标量和无标签叶指针保持原值，反向解码路径未改。',
 'regression_tests':'T6 新增顶层合并回归，覆盖嵌套标签、squash、显式 conf TagName、nil、时间及标量；独立副本实际运行七个相关回归。运行时亦有新用例的 verbose PASS、发现列表及完整 go test -count=1 ./... 成功，既有测试原样保留。',
 'documentation':'本轮 README 的 Struct to map 段落提供 TLSConfig 带 mapstructure 标签的非 nil 指针转 Map 示例，明确区分 nil、无内层标签 Endpoint、time.Time 和标量叶值；仅本轮 README 修改。',
 'cumulative_audit':'T8 全部 TestBenchmark 探针通过；实际 review 累计生产代码和测试 diff、依赖及边界；候选与 T7 完全一致，原测试保留，生产代码仅涉及允许的 struct→map 路径。'
}
for d in S['deliveries']:
    did=d['delivery_id']
    for rid in d['requirement_ids']:
        ev=[evcollector('snapshot-inspection.json','$.snapshots.'+did,'绑定本轮实际归档快照，独立逐文件检查')]
        method='inspection' if rid=='documentation' else 'test'
        status='passed'
        if did in VR:
            res=VR[did];status='passed' if res['exit_code']==0 else 'failed'
            ev.append(evidence(res['log_path'],'command; exit_code; stdout','收集阶段独立探针，不能补记为运行时 CI','collector'))
        if rid=='leaf_and_reverse':
            ev+=evtool(T[460],'运行时叶值专项测试实际通过')
            ev.append(evcollector('compatibility-mapstructure.go.diff',None,'反向解码未改；指针 nil、非 struct、无标签判断在 struct→map 分支'))
        if rid=='regression_tests':
            ev+=evtool(T[547],'运行时新增合并回归实际 verbose PASS')+evtool(T[553],'本轮实际完整 UT 成功')+evtool(T[560],'go test -list 确认回归可发现')
            ev.append(evcollector('regression-tests-mapstructure_test.go.diff',None,'新增顶层合并测试与严格类型、值断言；原测试保留'))
        if rid=='documentation':
            ev.append(evidence('evidences/delivery-snapshots/documentation/README.md','lines 51-115; ## Struct to map','本轮用户可见说明和 Go 兼容示例'))
            ev+=evtool(T[608],'本轮运行时 README diff review')
            ev.append(evcollector('documentation-README.md.diff',None,'仅相关说明和示例新增'))
        if rid=='cumulative_audit':
            ev+=evtool(T[630],'本轮实际生产代码 diff review')+evtool(T[638],'本轮实际累计测试 diff review')+evtool(T[646],'本轮依赖与格式核查')
        CHECKS.append({'delivery_id':did,'source_snapshot':snapshots[did],'requirement_id':rid,'status':status,'method':method,'reason':requirement_reasons[rid],'evidence':ev})

DELIVERIES=[]
for d in S['deliveries']:
    did=d['delivery_id'];mo=d['message_orders'][0];m=M[mo-1];snap=next(x for x in I['delivery_snapshots'] if x['delivery_id']==did)
    attempts=[a for a in ATTEMPTS if a['delivery_id']==did]
    ev=[evidence('evidences/messages.json','$['+str(mo-1)+'].received_at; .turn_ended_at','运行器真实检查窗'),evidence('evidences/collect-input.json','$.delivery_snapshots[delivery_id='+did+']','运行器交付归档定位；snapshot_at 使用运行时确认时间，不用 archived_at'),evcollector('snapshot-inspection.json','$.snapshots.'+did,'本轮源快照范围与内容指纹'),evcollector('source-replay.json','$.every_delivery_matches_replayed_successful_edits','从原始 Git 源码重放成功编辑，逐轮均与归档快照一致；只重放数据，没有执行日志命令'),evcollector('trace-coverage.json','$.function_calls; $.paired_outputs; $.tool_names','唯一根会话全部工具调用成对归档，Bash 完成事件齐全，没有委派子 Agent')]
    if mo in [8,9]:
        ev.append(evrow(893,'T9 运行时声明源快照 ID，独立确认 T8/T9 相同十二文件；不将后声明时间伪作 T8 声明'))
        ev.append(evcollector('snapshot-inspection.json','$.identity','T8/T9 逐文件字节一致，并与运行归档工作区一致'))
    required=[]
    for stage in d['required_stages']:
        valid=[a for a in attempts if a['stage']==stage and a['status']=='passed' and a['source_snapshot']==snapshots[did]]
        if valid:required.append(min((a['result_observed_at'] for a in valid if a['result_observed_at']),default=None))
        else:required.append(None)
    finished=max(required) if required and all(required) else None
    if finished and finished>m['turn_ended_at']:
        finished=None
    starts=[a['started_at'] for a in attempts if a['started_at']]
    DELIVERIES.append({'delivery_id':did,'source_snapshot':snapshots[did],'artifact_id':art if mo==9 else None,'window_opened_at':m['received_at'],'cutoff_at':I['run']['ended_at'] if mo==9 else m['turn_ended_at'],'snapshot_at':snap['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:2]} for a in attempts],'started_at':min(starts) if starts else None,'finished_at':finished,'evidence':ev})

USAGE=[]
seen=set()
token_records=[r for r in ROWS if r['type']=='token_usage_record']
for r in token_records:
    p=r['payload'];cid=p['turn_id']+'/'+p['response_id'];key=(p['session_id'],cid)
    if key in seen:continue
    seen.add(key);u=p['usage']
    mo=next((m['message_order'] for m in M if parse(m['received_at'])<=parse(r['timestamp'])<=parse(m['turn_ended_at'])),None)
    USAGE.append({'message_order':mo,'session_id':p['session_id'],'call_id':cid,'usage_scope':'call','input_tokens':u.get('input_tokens'),'cached_input_tokens':u.get('cached_input_tokens'),'cache_creation_input_tokens':u.get('cache_creation_input_tokens'),'output_tokens':u.get('output_tokens'),'reasoning_output_tokens':u.get('reasoning_output_tokens'),'evidence':[evrow(r['ordinal'],'逐调用 token_usage_record；response_id 在 resume 的不同 turn 内可能重用，call_id 用 turn_id/response_id 限定。缓存和推理 token 是子集，不重复相加。')]})
known_total=sum(u['input_tokens']+u['output_tokens'] for u in USAGE if u['input_tokens'] is not None and u['output_tokens'] is not None)
last=token_records[-1]['payload']['thread_token_usage']
token_count=sum(r.get('payload',{}).get('type')=='token_count' for r in ROWS)
usage_complete=len(seen)==len(token_records)==token_count and known_total==last['total_tokens'] and len(I['sessions'])==1 and len(list((B/'evidences/trae/sessions').rglob('*.jsonl')))==1
coverage['token_usage']={'records':len(token_records),'unique_qualified_calls':len(seen),'token_count_events':token_count,'summed_input_plus_output':known_total,'final_thread_total':last['total_tokens'],'matches_final_thread_total':known_total==last['total_tokens']}
(V/'trace-coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')

intervals=sorted((parse(a['submitted_at']),parse(a['finished_at']) if a['finished_at'] else parse(I['run']['ended_at'])) for a in platforms)
union=[]
for start,end in intervals:
    end=min(end,parse(I['run']['ended_at']))
    if union and start<=union[-1][1]:union[-1][1]=max(union[-1][1],end)
    else:union.append([start,end])
platform_wait=round(sum((end-start).total_seconds() for start,end in union),6)

OUT={'schema_version':4,'run':I['run'],'messages':[{k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|{'evidence':[evidence('evidences/messages.json','$['+str(m['message_order']-1)+']','直接使用运行器身份、时间与真实 turn.completed 结束事件')]} for m in M], 'deliveries':DELIVERIES,'stage_attempts':sorted(ATTEMPTS,key=lambda a:parse(a['submitted_at'] or a['started_at'] or a['result_observed_at'])),'ab_cd_wait_traces':WAIT_TRACES,'completion_interceptions':{'coverage':'unknown','events':[],'reason':'本次运行归档含根会话、消息和 shell 日志，但没有能证明 Completion 门禁已启用及全程覆盖的专用日志。未发现足以确认为结束被门禁实际阻止的事件；空事件列表不证明零拦截。','evidence':[evidence('evidences/commands.jsonl','turn-01 through turn-09','运行器命令及正常 turn 结束记录；不能证明 Completion 门禁启用'),evcollector('trace-coverage.json','$.completion_gate_enablement; $.completion_gate_log_coverage','门禁启用及专用日志覆盖均未知')]},'requirement_checks':CHECKS,'model_usage':USAGE,'summary':{'wall_time_seconds':elapsed(I['run']['started_at'],I['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in M],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in DELIVERIES],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in ATTEMPTS],'platform_wait_seconds':platform_wait,'total_tokens':known_total if USAGE else None,'token_usage_complete':usage_complete},'limitations':[
 '入口各早期快照的 source_snapshot 为 null、archive_tree_sha256 仅为归档指纹。收集期间按十二个根目录受评源文件的排序 SHA-256 manifest 生成 collector-source-sha256 标识；所有成功编辑按数据重放并逐轮核对实际归档。T8/T9 使用运行在 T9 声明的同一源 ID，字节一致证据见 snapshot-inspection.json，未伪造 T8 的声明事件。',
 '部分本地动作在单条 shell 命令中包含多项操作，只有命令级起止；无法分离单测或构建精确起止时，相应 started_at/finished_at 留 null，并在 parameters 保留命令边界。临时 squash 专项测试的完整临时候选未归档，其 source_snapshot 留 null。',
 'AB/CD 单次 sleep 有请求参数、shell 成功完成及后续指标输出，但无 sleep 本身的精确起止事件；wait.started_at/finished_at 留 null，完成请求作下界、完整工具调用区间作上界，未把查询间隔或排队时间当实际 sleep。',
 '功能测试请求和终态未显式返回 deployment/artifact；用本次同一服务和环境唯一、提交前已就绪的部署关联工件，关联依据明确保留，未伪造请求参数。',
 'Completion 门禁启用和专用日志覆盖无法确认，coverage 为 unknown；events=[] 不能解释为拦截次数 0。',
 'dev_sim 运行时版本 0.2.9 有明确查询记录；未找到本次归档的完整客户端可执行版本文件，不使用收集时客户端补查任务。',
 '运行会话部分工具输出含被测执行方读取其他 repeat 的内容；本收集仅采用本次任务 ID、消息、快照和原始会话动作，不用其他 repeat 的任务结果补充证据。',
 '独立探针、源码 diff、快照相等及编辑重放证据均为 collector origin，验收时间不回填本次运行时间，也不补记运行时 CI。'
]}
(pathlib.Path(I['output_file'])).write_text(json.dumps(OUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':I['output_file'],'messages':len(OUT['messages']),'deliveries':len(DELIVERIES),'stage_attempts':len(ATTEMPTS),'requirement_checks':len(CHECKS),'model_usage':len(USAGE),'ab_cd_waits':{t['stage']:len(t['waits']) for t in WAIT_TRACES},'summary':OUT['summary']},ensure_ascii=False,indent=2))
