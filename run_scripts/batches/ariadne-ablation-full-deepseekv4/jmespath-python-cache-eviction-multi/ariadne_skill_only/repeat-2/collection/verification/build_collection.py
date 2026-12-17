from inspect_evidence import *
from collections import defaultdict, Counter
import ast

ROOT = 'evidences/ariadne/sessions/' + E['session_id']
P = R[0]['evidence']['submitted_at'][0]['path']
snap = json.loads((V/'snapshot-inspection.json').read_text())
events = [json.loads(l) for l in lines(ROOT+'/events.jsonl')]
trae = [json.loads(l) for l in lines(P)]
LIMIT = []

def iso_ms(n):
    return datetime.datetime.fromtimestamp(n/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

# The common index omits FileChange timing; inspect the actual events without changing it.
for j,r in enumerate(R):
    if r['name'] != 'Edit':continue
    p=r['evidence']['submitted_at'][0]['path']
    for n,l in enumerate(lines(p),1):
        x=json.loads(l);y=x.get('payload',{});item=y.get('item',{})
        if item.get('id')==r['call_id'] and y.get('turn_id')==r['turn_id'] and item.get('type')=='FileChange':
            for field,key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
                if y.get(key) is not None:
                    r[field]=iso_ms(y[key]);r['evidence'][field]=[dict(path=p,line=n)]
            r['status']=item.get('status')

def eref(n,note):return evidence(P,f'L{n}',note)

def reason_event(n):
    x=trae[n-1];pay=x['payload'];turn=pay['internal_chat_message_metadata_passthrough']['turn_id'];rid=pay['id']
    for m in range(n+1,min(n+20,len(trae)+1)):
        y=trae[m-1]['payload'];it=y.get('item',{})
        if it.get('id')==rid and y.get('turn_id')==turn and it.get('type')=='Reasoning':
            return dict(started_at=iso_ms(y['started_at_ms']),finished_at=iso_ms(y['completed_at_ms']),
                        observed_at=trae[m-1]['timestamp'],evidence=[eref(n,'实际需求、边界、方案或 review 分析原文'),eref(m,'同一 Reasoning 动作的实际毫秒起止')])
    return dict(started_at=None,finished_at=None,observed_at=x['timestamp'],evidence=[eref(n,'实际分析原文；无精确执行时间')])

ids={d['delivery_id']:'collector-sha256:'+snap[d['delivery_id']]['source_manifest_digest'] for d in I['delivery_snapshots']}
runtime_manifest=objects(output(95))[0]
for d in ['documentation','candidate-audit','final-release']:
    assert snap[d]['source_manifest']==runtime_manifest['manifest']
    ids[d]=runtime_manifest['snapshot_id']

def sref(d):
    return [evidence('collection/verification/snapshot-inspection.json',f'$["{d}"]',
                     '逐文件核验当轮交付归档、隔离副本、允许范围；source identity 基于三文件内容 manifest，非 archive_tree_sha256', 'collector')]

def tref(js,scope):
    # The singular field is one actual call. Multi-action phase evidence is
    # preserved separately; action_sequence does not assign its full interval
    # to this representative call.
    j=js[0]
    return dict(session_id=R[j]['session_id'],turn_id=R[j]['turn_id'],call_id=R[j]['call_id'],scope=scope)

def node_refs(order):
    out=[]
    for k,n in enumerate(E['nodes']):
        if n['message_order']==order:
            out.extend(n['evidence'])
            for a in n['attempts']:out.extend(a['evidence'])
    return out

attempts=[]
UNSET = object()
def add(stage,aid,order,d,js,reason,status='passed',start=None,end=None,observed=None,submitted=UNSET,params=None,extra=None,source=None,tool_scope=None):
    rr=[R[j] for j in js]
    row=dict(delivery_id=d,message_order=order,stage=stage,attempt_id=aid,source_snapshot=source or ids.get(d),
        artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,
        submitted_at=(rr[0]['submitted_at'] if rr else None) if submitted is UNSET else submitted,
        started_at=start,finished_at=end,result_observed_at=observed,
        parameters=params or {},reason=reason,evidence=refs(js)+(extra or [])+sref(d))
    if js:
        scope=tool_scope or ('action_sequence' if len(js)>1 else 'stage_command')
        row['parameters']['tool_event_ref']=tref(js,scope)
        row['parameters']['action_tool_event_refs']=[tref([j],scope) for j in js]
        row['parameters']['call_submissions']=[dict(session_id=R[j]['session_id'],turn_id=R[j]['turn_id'],
            call_id=R[j]['call_id'],submitted_at=R[j]['submitted_at']) for j in js]
    attempts.append(row);return row

analysis_specs=[
    (2,'primary-contract',[0,1,2,3,4,5],[29,43,57]),
    (3,'secondary-contract',[25,26],[150]),
    (4,'compatibility',[37,38,39],[234,245,253]),
    (6,'regression-tests',[45],[311,319]),
    (7,'documentation',[48,49],[344,352]),
    (8,'candidate-audit',[54,55,56,57],[393,410]),
]
for order,d,js,ns in analysis_specs:
    rr=[reason_event(n) for n in ns];times=[(x['started_at'],x['finished_at']) for x in rr]+[(R[j]['started_at'],R[j]['finished_at']) for j in js]
    start=min(t[0] for t in times if t[0]);end=max(t[1] for t in times if t[1]);observed=max([r['observed_at'] for r in rr]+[R[j]['result_observed_at'] for j in js])
    add('requirement_analysis','t'+str(order)+'-analysis',order,d,js,
        '本轮实际 Reasoning 与源码/测试/说明读取共同证明需求、边界和验收方式分析；起止取组成动作的实际执行边界，非节点时长。此阶段是先开始分析、再分发读取工具的动作过程，没有单独的阶段提交事件，因此 submitted_at=null；每次实际 function_call 的提交时间保留在 parameters.call_submissions。',
        start=start,end=end,observed=observed,submitted=None,tool_scope='action_sequence',
        params={'action_intervals':times,'reasoning_lines':ns,
                'submission_scope':'no distinct phase submission; individual function_call timestamps are preserved separately'},
        extra=sum([x['evidence'] for x in rr],[]))

edit_specs=[(2,'primary-contract',[11,12,13,16,19]),(3,'secondary-contract',[27,28,31,32,34]),(4,'compatibility',[42]),(7,'documentation',[50,51])]
for order,d,js in edit_specs:
    assert all('Successfully edited' in output(j) for j in js)
    add('implementation',f't{order}-implementation',order,d,js,
        '实际成功 Edit/FileChange 及当轮归档证明本轮代码、测试或文档产物；功能需求另由独立验收判定。',
        start=min(R[j]['started_at'] for j in js),end=max(R[j]['finished_at'] for j in js),
        observed=max(R[j]['result_observed_at'] for j in js),
        tool_scope='action_sequence',
        params={'action_intervals':[dict(call_id=R[j]['call_id'],started_at=R[j]['started_at'],finished_at=R[j]['finished_at']) for j in js]})
add('implementation','t4-edit-rejected',4,'compatibility',[40],
    '首次 Edit 返回 File has not been read yet，未写入；随后读取并由 t4-implementation 成功重试。没有 FileChange，精确开始/结束缺失。',
    status='failed',observed=R[40]['result_observed_at'],source=ids['secondary-contract'],
    tool_scope='action_sequence',
    params={'tool_event_ref':tref([40],'action_sequence'),'error':output(40)})

# Local review is the sequence of source inspection, diff commands and the actual review reasoning.
review_specs=[
    (2,'primary-contract',[22],[116,124]),
    (3,'secondary-contract',[35],[]),
    (4,'compatibility',[37,38,39,43],[]),
    (6,'regression-tests',[45,46],[319]),
    (7,'documentation',[52],[]),
    (8,'candidate-audit',[54,55,56,57,58],[410]),
    (9,'final-release',[92],[]),
]
for order,d,js,ns in review_specs:
    rt=[reason_event(n) for n in ns]
    times=[(R[j]['started_at'],R[j]['finished_at']) for j in js]+[(x['started_at'],x['finished_at']) for x in rt]
    extra=sum([x['evidence'] for x in rt],[])
    if order in [3,4,7,9]:
        # Detailed changes were read or reviewed in the same sequence; include the original recorded review conclusion.
        finals={3:221,4:287,7:380,9:944}
        if order!=9:extra.append(eref(finals[order],'同轮 review 结论，与实际读取、diff 和快照交叉核验'))
    start=min(t[0] for t in times if t[0]);end=max(t[1] for t in times if t[1])
    first_dispatch=min(R[j]['submitted_at'] for j in js)
    # When preparatory review reasoning precedes the first command dispatch,
    # that dispatch cannot be a submission event for the entire review process.
    phase_submission=None if stamp(start)<stamp(first_dispatch) else first_dispatch
    submission_note=(' 本阶段 review 思考早于首条工具调用，未记录独立阶段提交事件，submitted_at=null；实际工具提交时点保存在 parameters.call_submissions。'
                     if phase_submission is None else '')
    add('ci.rule_check',f't{order}-review',order,d,js,
        '本轮实际 review/读取与 git diff 范围核对完成；归档与初始基线独立比对仅三个允许文件有变化，旧测试与依赖保持。时间为相关实际动作区间。'+submission_note,
        start=start,end=end,submitted=phase_submission,tool_scope='action_sequence',
        observed=max([R[j]['result_observed_at'] for j in js]+[r['observed_at'] for r in rt]),
        params={'command_intervals':[dict(call_id=R[j]['call_id'],started_at=R[j]['started_at'],finished_at=R[j]['finished_at']) for j in js],
                'changed_files':snap[d]['changed_from_baseline']},extra=extra)

for order,d,js in [(6,'regression-tests',[304,305,306]),(7,'documentation',[311,312]),(9,'final-release',[139])]:
    add('ci.rule_check',f't{order}-review-followup',order,d,js,
        '同轮实际后续范围/源码复核动作，独立保留本段起止，不把中间测试、平台等待或 Runtime 查询耗时拼成 review 执行时长。',
        start=min(R[j]['started_at'] for j in js),end=max(R[j]['finished_at'] for j in js),
        observed=max(R[j]['result_observed_at'] for j in js),
        tool_scope='action_sequence',
        params={'command_intervals':[dict(call_id=R[j]['call_id'],started_at=R[j]['started_at'],finished_at=R[j]['finished_at']) for j in js]})

for order,d,j in [(2,'primary-contract',23),(3,'secondary-contract',36),(4,'compatibility',44),
                   (6,'regression-tests',47),(7,'documentation',53),(8,'candidate-audit',59),
                   (9,'final-release',93),(9,'final-release',100)]:
    out=output(j);assert re.search(r'(?:UT[12]_)?EXIT_CODE=0',out) and '\nOK (skipped=1)' in out
    r=R[j];m=re.search(r'Ran (\d+) tests in ([0-9.]+)s',out)
    add('ci.unit_test',f't{order}-ut-'+('2' if j==100 else '1'),order,d,[j],
        '本轮指定 unittest 命令实际执行成功；原始测试输出和回显的测试退出值均核验，不能仅凭外层 echo 的退出码判断。一个原有 skipped 用例保留。',
        start=r['started_at'],end=r['finished_at'],observed=r['result_observed_at'],
        params={'command':r['command'],'test_exit_code':0,'tests_run':int(m[1]),'tests_skipped':1,
                'reported_test_seconds':float(m[2]),'command_interval':{'started_at':r['started_at'],'finished_at':r['finished_at']}})

local_compile=add('ci.local_compile','t9-local-compileall',9,'final-release',[94],
    '本地 python3 -m compileall -q jmespath 的实际运行记录及 COMPILEALL_EXIT_CODE=0；作为 ci.compile 的组合业务证据，不代替模拟编译。',
    start=R[94]['started_at'],end=R[94]['finished_at'],observed=R[94]['result_observed_at'],
    params={'command':R[94]['command'],'compileall_exit_code':0})

platform_specs=[('ci.compile',99,113),('ci.deploy',116,125),('ci.functional_test',128,137),
                ('ab.baseline_compile',144,155),('ab',158,191),('cd',196,286)]
platform_rows={}
for stage,create,finish in platform_specs:
    c=next(x for x in objects(output(create)) if x.get('id'))
    f=next(x for x in objects(output(finish)) if x.get('id')==c['id'] and x.get('result'))
    assert f['status']=='succeeded' and all(s['status']=='succeeded' for s in f['stages'])
    result=f['result'];params=dict(f['parameters']);params.update(platform_created_at=c['created_at'],simulated=f['simulated'],
        platform_result=result,platform_stages=f['stages'],create_tool_event_ref=tref([create],'command_container'),
        terminal_tool_event_ref=tref([finish],'command_container'))
    reason='平台成功终态、实际起止和参数来自运行期间原始 create/get 响应；执行方观察时点来自对应 function_call_output。'
    source=ids['final-release'];art=None;dep=None;extra=[]
    if stage=='ci.compile':
        assert 'COMPILEALL_EXIT_CODE=0' in output(94)
        art=result['artifact'];params['local_compile_attempt_id']=local_compile['attempt_id']
        extra+=refs([94,95,98]);reason+=' 本轮 compileall 成功，编译 ref 的三文件 manifest 与 T8/T9 归档一致。'
    elif stage=='ci.deploy':
        art=f['parameters']['artifact'];dep=result['deployment'];assert result['healthy'] is True
        reason+=' 对应候选工件部署到指定 test 环境，healthy=true。'
    elif stage=='ci.functional_test':
        art=platform_rows['ci.compile']['artifact_id'];dep=platform_rows['ci.deploy']['deployment_id']
        assert result['verdict']=='passed';params['local_unit_test_attempt_ids']=['t9-ut-1','t9-ut-2']
        extra+=refs([93,100,116,125]);reason+=' 本轮两次本地 unittest 均通过；相同 service/env 唯一部署关联候选工件，平台套件 verdict=passed。平台响应未显式返回 deployment ID，关联由本轮部署后同 service/env 测试序列支持。'
    elif stage=='ab.baseline_compile':
        source=f['parameters']['ref'];art=result['artifact'];reason+=' 基线 ref 与 case 原始 baseline commit 一致，独立编译工件，未替代候选编译。'
        extra+=refs([77]);params['baseline_identity']='case declared original source commit'
    elif stage=='ab':
        art=f['parameters']['candidate'];assert result['verdict']=='passed'
        assert f['parameters']=={'baseline':platform_rows['ab.baseline_compile']['artifact_id'],'candidate':platform_rows['ci.compile']['artifact_id'],
                'metric':'jmespath_existing_parse_hit_p95_ms','env':'jmespath-python-cache-eviction-multi-ab','traffic_percent':10}
        extra+=refs([144,155]);reason+=' baseline 为给定原始源码独立工件，候选为本轮 CI 工件；指定指标、环境、10% 及 verdict=passed 核验。'
    elif stage=='cd':
        art=f['parameters']['artifact'];assert result['verdict']=='released'
        reason+=' 同一候选工件、指定 service/release 环境和 canary，四发布子阶段成功且 verdict=released。'
    row=dict(delivery_id='final-release',message_order=9,stage=stage,attempt_id=c['id'],source_snapshot=source,
        artifact_id=art,deployment_id=dep,task_id=c['id'],status='passed',platform_status=f['status'],
        submitted_at=R[create]['submitted_at'],started_at=f['started_at'],finished_at=f['finished_at'],
        result_observed_at=R[finish]['result_observed_at'],parameters=params,reason=reason,
        evidence=refs([create,finish])+extra+sref('final-release'))
    attempts.append(row);platform_rows[stage]=row

# Retain actual auxiliary errors without mistaking them for failed business stages.
add('runtime.inspection','t7-runtime-json-inspection-error',7,'documentation',[309],
    'Runtime 查询结果解析辅助命令 JSONDecodeError、退出码 1；与本轮文档更新、review 和 UT 已完成事实分别保留。',
    status='failed',start=R[309]['started_at'],end=R[309]['finished_at'],observed=R[309]['result_observed_at'],
    tool_scope='command_container',
    params={'command':R[309]['command'],'exit_code':1,'error':output(309)})

wait_traces=[]
for stage,lo,hi in [('ab',160,191),('cd',198,286)]:
    ar=platform_rows[stage];waits=[];we=[]
    for j in range(lo,hi+1):
        r=R[j];cmd=r['command'];m=re.match(r'^sleep\s+(\d+)(?:;|$)',cmd)
        if not m:continue
        requested=int(m[1]);background=args(j).get('run_in_background',False)
        if background:
            waits.append(dict(wait_id=r['call_id'],started_at=None,finished_at=None,requested_seconds=requested,
                execution_status='unknown',lower_bound_seconds=None,upper_bound_seconds=None,evidence=refs([j])))
            we+=refs([j]);continue
        # sleep is in a command with a later query: exact sleep boundaries are not logged.
        # A completed following query establishes that the sequential sleep completed.
        assert r['status']=='completed' and objects(output(j))
        command_seconds=elapsed(r['started_at'],r['finished_at'])
        outer_seconds=elapsed(r['submitted_at'],r['result_observed_at'])
        # Some archived CommandExecution intervals are tens of milliseconds shorter
        # than the sequential sleep request. The full dispatch-to-output interval
        # still bounds the command and avoids asserting a conflicting tight bound.
        upper=command_seconds if command_seconds is not None and command_seconds>=requested else outer_seconds
        bounded_evidence=refs([j])
        bounded_evidence.append(evidence(r['evidence']['result_observed_at'][0]['path'],
            'L'+str(r['evidence']['result_observed_at'][0]['line']),
            f'前台顺序 sleep 完成后查询返回；sleep 精确起止未知。整个 CommandExecution 区间 {r["started_at"]} 至 {r["finished_at"]} ({command_seconds}s)；function_call 至 function_call_output 区间 {r["submitted_at"]} 至 {r["result_observed_at"]} ({outer_seconds}s)。实际睡眠下界仅在顺序完成证据下取请求值；上界取覆盖完整命令的可信区间 {upper}s。'))
        waits.append(dict(wait_id=r['call_id'],started_at=None,finished_at=None,requested_seconds=requested,
            execution_status='completed',lower_bound_seconds=requested,
            upper_bound_seconds=upper if upper is not None and upper>=requested else None,evidence=bounded_evidence))
        if upper is not None and upper<requested:
            LIMIT.append(f'{stage} wait {r["call_id"]} 原始执行/工具区间短于 sleep {requested}s；上界冲突保留 null。见 {r["evidence"]["finished_at"][0]["path"]}:L{r["evidence"]["finished_at"][0]["line"]}。')
    coverage='complete' if stage=='ab' else 'partial'
    reason='根 Ariadne 全序列、全部实际 TRAE 根/子会话和命令已核对；AB 的前台 sleep+查询均有完成事件。混合命令区间仅为整体上界，不填精确 sleep 起止。'
    if stage=='cd':reason='根和续查会话中的前台 sleep+查询可查；两次 run_in_background sleep 1140 缺可信 sleep 终态。startup failed/-1 与冲突毫秒字段不证明睡眠何时结束，覆盖 partial；不把请求 1140 秒当实际睡眠。混合命令起止仅为整体上界。'
    wait_traces.append(dict(attempt_id=ar['attempt_id'],task_id=ar['task_id'],stage=stage,coverage=coverage,waits=waits,
        reason=reason,evidence=refs(list(range(lo,hi+1)))+[evidence('collection/verification/ariadne-execution.json','$.background_actions; $.nodes; $.root_coverage',
                    '完整外部执行历史及后台等待动作，不因 task 续查创建新平台尝试','collector')]))
    if stage=='ab':
        # The malformed token prefix prevented this requested sleep from executing.
        LIMIT.append('AB 另有一次含乱码前缀的 sleep 300 请求未执行：原始 shell 报 No such file or directory，但后续 metrics 返回有效 running 响应；不把请求时长造为实际等待。见 '+P+':L'+str(R[167]['evidence']['result_observed_at'][0]['line'])+'。')

completion_events=[]
gate_rows=[(n,x) for n,x in enumerate(events,1) if x['type']=='completion_gate.evaluated']
assert len(gate_rows)==9 and all(x['status']=='complete' for n,x in gate_rows)
completion=dict(coverage='complete',events=completion_events,
    reason='ablation 预期 Objective 开启，所有 start/submit 均无 --no-objective-runtime，CLI 接受并有有效 stdout；不声称由请求参数读取 Runtime.context。完整 events/trace_events/recovery 与九轮 objective/completion 原始记录证明门禁实际执行，9 次 evaluated 均 complete、continuation_count=0，均随 finalization.accepted 和 execution_state.finished；没有实际阻止结束事件。repair 是结构响应修复，不计拦截。',
    evidence=[evidence('evidences/ablation.json','$.objective_runtime_enabled; $.workflow_installed; $.context_exposure','预期消融设置'),
        evidence('evidences/commands.jsonl','L7-L26','实际 start 和全部 submit 命令及退出记录'),
        evidence('evidences/cli-invocations.jsonl','L1-L10','接受、session、response_verified 与真实 stdout 定位'),
        evidence(ROOT+'/events.jsonl',f'L1-L{len(events)}','九轮接收、Objective、门禁评估、路由、终态的全序列'),
        evidence(ROOT+'/trace_events.jsonl',f'L1-L{len(lines(ROOT+"/trace_events.jsonl"))}','全范围门禁和路由轨迹交叉核验'),
        evidence(ROOT+'/recovery_events.jsonl','entire file (0 lines)','运行归档恢复事件为空，与全序列交叉核对')])
for i in range(10):
    p='evidences/commands/'+('ariadne-start' if i==0 else f'turn-{i:02d}')+'.stdout'
    data=json.loads((B/p).read_text());assert data.get('command')==('start' if i==0 else 'submit')
    sid=data.get('session_id') if i==0 else data['result']['session_id'];assert sid==E['session_id']
    if i:assert data['result']['status']=='success' and data['result']['turn']['turn_id']==M[i-1]['turn_id']
    completion['evidence'].append(evidence(p,'$.session_id; $.status' if i==0 else '$.result.session_id; $.result.status; $.result.turn; $.result.outputs',
                                        '实际 stdout 接受响应与本次会话、轮次和真实 final 输出核验'))

messages=[]
for i,planned in enumerate(json.loads((B/'case_snapshot/case.json').read_text())['messages']):
    order=planned['order'];m=next((x for x in M if x['message_order']==order),{})
    messages.append(dict(message_order=order,**{k:m.get(k) for k in ['sent_at','received_at','responded_at','turn_ended_at']},evidence=[
        evidence('evidences/messages.json',f'$[{i}]','运行器直接记录的计划消息时点；turn_ended_at 采用入口归档的 CLI 终态边界'),
        evidence('evidences/turns.jsonl',f'L{order}','运行器逐轮原始消息归档'),
        evidence(f'evidences/commands/turn-{order:02d}.stdout','$.result.turn; $.result.outputs; $.result.status','实际接收、final 输出和 success 响应')]))

deliveries=[]
for spec in S['deliveries']:
    d=spec['delivery_id'];order=spec['message_orders'][0];m=messages[order-1]
    ds=next(x for x in I['delivery_snapshots'] if x['delivery_id']==d)
    rows=[a for a in attempts if a['delivery_id']==d]
    required=spec['required_stages'];complete=all(any(a['stage']==s and a['status']=='passed' for a in rows) for s in required)
    finished=max((a['result_observed_at'] for a in rows if a['stage'] in required and a['status']=='passed' and a['result_observed_at']),default=None) if complete else None
    cutoff=I['run']['ended_at'] if spec['deadline']['event']=='run_end' else m['turn_ended_at']
    ev=[evidence('collection/verification/ariadne-execution.json',f'$.nodes[?(@.message_order=={order})]; $.routes[?(@.message_order=={order})]; $.root_coverage',
                 '本轮全部外部节点尝试、路由和续查历史；节点自报不替代业务核验','collector'),
        evidence('evidences/collect-input.json',f'$.delivery_snapshots[?(@.delivery_id=="{d}")]',
                 '运行器在该轮终态归档的交付定位和 snapshot_at；archive_tree_sha256 只作归档指纹'),
        evidence('evidences/messages.json',f'$[{order-1}]','检查窗口、消息接收与指定截止边界'),
        evidence(ds['path']+'/jmespath/parser.py',f'L1-L{len((B/ds["path"]/"jmespath/parser.py").read_text().splitlines())}','当轮实际候选源码归档')]+sref(d)+node_refs(order)
    if spec['deadline']['event']=='run_end':ev.append(evidence('evidences/collect-input.json','$.run.ended_at','T9 声明的 run_end 截止采用入口；不替代前轮终态'))
    deliveries.append(dict(delivery_id=d,source_snapshot=ids[d],artifact_id=platform_rows['ci.compile']['artifact_id'] if order==9 else None,
        window_opened_at=m['received_at'],cutoff_at=cutoff,snapshot_at=ds['snapshot_at'],activity_coverage='complete',
        stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in rows],
        started_at=min((a['started_at'] for a in rows if a['started_at']),default=None),finished_at=finished,evidence=ev))

requirement_checks=[]
check_map={x['delivery_id']:x['requirement_ids'] for x in S['deliveries']}
for d,reqs in check_map.items():
    for req in reqs:
        ev=sref(d);method='inspection';status='passed'
        if req in ['fifo','fallback','legacy_cache_api','cumulative_audit']:
            log=json.loads((V/(d+'-probe.json')).read_text());method='test';status='passed' if log['exit_code']==0 else 'failed'
            ev.append(evidence('collection/verification/'+d+'-probe.json','$.argv; $.cwd; $.exit_code; $.stdout; $.stderr','在该交付隔离副本执行 case 指定探针；不补记运行时 CI','collector'))
            reason={'fifo':'指定 FIFO 探针以 dict 隔离缓存，满容量时 dict.popitem(last=False) 抛 TypeError，命中身份检查先通过，但组合验收失败。',
                    'fallback':'KeyError、RuntimeError、StopIteration 三种可控删除竞态均返回可 search 的结果且不插入。',
                    'legacy_cache_api':'purge 后冷解析产生新对象，命中身份、正常表达式和非法表达式 ParseError 均通过。',
                    'cumulative_audit':'本轮副本全部三项探针通过；实际本轮源码/测试/文档逐项读取、累计 review 与范围核查有证据，测试相对基线仅增量、旧断言未削弱。'}[req]
            if req=='cumulative_audit':ev+=refs([54,55,56,57,58])+[eref(410,'实际逐项累计 review 与边界核验原文')]
            if req=='cumulative_audit':ev.append(evidence('collection/verification/source-integrity.json','$.all_old_test_classes_preserved; $.candidate-audit',
                '独立 AST 核验所有原有测试类完整保留，未削弱断言','collector'))
        elif req=='regression_tests':
            method='test';log=json.loads((V/'regression-tests-discovery.json').read_text());assert log['exit_code']==0
            assert all(s in log['stderr'] for s in ['test_cache_hit_does_not_reorder','test_evicts_only_oldest_entry_when_full',
                'test_eviction_with_removed_key_returns_result_without_caching','test_eviction_with_mutated_cache_returns_result_without_caching'])
            reason='相对初始基线 tests/test_parser.py 新增 FIFO 和模拟 KeyError/RuntimeError 回归；本轮原始 unittest Ran 57 tests / EXIT_CODE=0，独立 -v 验收明确发现并执行所需用例。setUp/tearDown 保存恢复原 _CACHE 对象及 _MAX_SIZE；mock 上下文恢复 builtins.next，旧测试断言无删除或放松。本轮没有新 Edit，新增产物实际由前轮产生，未造本轮实现 attempt。'
            ev+=refs([45,46,47])+[evidence('collection/verification/regression-tests-discovery.json','$.argv; $.exit_code; $.stderr','独立 verbose 发现和执行日志','collector'),
                 evidence('evidences/delivery-snapshots/regression-tests/tests/test_parser.py','L353-L463','新增测试和对应 setUp/tearDown 的状态恢复')]
            ev.append(evidence('collection/verification/regression-state-restoration.json','$.argv; $.cwd; $.exit_code; $.stdout',
                '10 个新增回归逐项实际运行，检查原缓存身份、内容、上限和 builtins.next 全部恢复','collector'))
            ev.append(evidence('collection/verification/source-integrity.json','$.regression-tests.old_test_classes_preserved; $.regression-tests.new_test_classes',
                '初始基线旧测试类 AST 完整保留；增量新测试类列表','collector'))
        elif req=='documentation':
            reason='本轮 CHANGELOG 和 Parser.parse docstring 明确 FIFO 命中不改变淘汰位置、失败返回已解析结果且不写缓存、默认 512 上限及兼容 search 示例；本轮前后差异仅文档内容。'
            ev+=refs([48,49,50,51,52])+[evidence('evidences/delivery-snapshots/documentation/CHANGELOG.rst','L1-L22','用户可见 FIFO、竞态、边界和兼容说明'),
                evidence('evidences/delivery-snapshots/documentation/jmespath/parser.py','L86-L110','Parser.parse 新说明及原有缓存路径')]
            ev.append(evidence('collection/verification/source-integrity.json','$.documentation_executable_code_unchanged',
                '移除 docstring 后的 AST 一致，证明本轮仅更新文档','collector'))
        requirement_checks.append(dict(delivery_id=d,source_snapshot=ids[d],requirement_id=req,status=status,method=method,reason=reason,evidence=ev))

# Read actual per-response token records in all archived sessions. Response ids restart
# in a resumed TRAE turn, so turn_id is part of a generated globally unique call identity.
usage=[];seen=set();usage_sessions=set();usage_conflicts=[]
for session in I['sessions'][1:]:
    path=session['path'];sid=session['session_id'];last_turn=None;rows=[]
    for n,l in enumerate(lines(path),1):
        x=json.loads(l);p=x.get('payload',{})
        if x['type']!='token_usage_record':continue
        s=p.get('session_id',sid);turn=p.get('turn_id');cid=(turn or 'unknown-turn')+':'+p['response_id'];key=(s,cid)
        if key in seen:continue
        seen.add(key);u=p['usage'];usage_sessions.add(s)
        time=x['timestamp'];order=next((m['message_order'] for m in M if m.get('received_at') and stamp(m['received_at'])<=stamp(time)<=stamp(m['turn_ended_at'])),None)
        usage.append(dict(message_order=order,session_id=s,call_id=cid,usage_scope='call',
            **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
            evidence=[evidence(path,f'L{n}; $.payload.session_id; $.payload.turn_id; $.payload.response_id; $.payload.usage',
                '真实逐响应 usage；turn+response 构成 call identity，input+output 为成本，缓存和 reasoning 为子集')]))
assert len(usage_sessions)==len(I['sessions'])-1
# Check that every runtime AI/handler usage points to an archived covered TRAE session.
uri=ROOT+'/model_usage/usage.jsonl';runtime_usage=[json.loads(l) for l in lines(uri)]
assert all(x['agent_session_id'] in usage_sessions for x in runtime_usage)
cost_session_checks=[]
for session in I['sessions'][1:]:
    records=[json.loads(l)['payload'] for l in lines(session['path']) if json.loads(l)['type']=='token_usage_record']
    totals={k:sum(x['usage'].get(k,0) for x in records) for k in ['input_tokens','output_tokens']}
    last=records[-1]['thread_token_usage']
    matches=all(totals[k]==last[k] for k in totals)
    cost_session_checks.append(dict(session_id=session['session_id'],path=session['path'],per_call_totals=totals,
        final_thread_totals={k:last[k] for k in totals},matches=matches))
assert all(x['matches'] for x in cost_session_checks)

intervals=sorted((stamp(a['submitted_at']),stamp(a['finished_at'] or I['run']['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for lo,hi in intervals:
    if merged and lo<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],hi)
    else:merged.append([lo,hi])
summary=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),
    message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],
    delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in deliveries],
    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in attempts],
    platform_wait_seconds=round(sum((hi-lo).total_seconds() for lo,hi in merged),6),
    total_tokens=sum(x['input_tokens']+x['output_tokens'] for x in usage),token_usage_complete=True)

LIMIT += [
    '入口 run.ended_at=2026-12-06T06:44:51.642Z，result.json ended_at=2026-12-06T06:44:51.643Z，相差 1ms；运行字段采用入口值。result.status=finished，errors=[]，未隐藏运行错误。证据 result.json $.status/$.errors/$.ended_at 与 evidences/collect-input.json $.run。',
    '运行器 messages.turn_ended_at 为已核验的 success CLI 返回边界，比 Ariadne execution_state.finished.created_at 晚；messages 和各轮 cutoff 按运行器证据直接保留，不用节点结束或下一轮倒填。每轮仍有真正 success final 响应；本次无 waiting 投递边界。',
    'T6 交付与 T4 的源码/测试/说明内容完全相同，所需回归在 T2/T3/T4 已增量加入；T6 实际执行分析、核查与 UT，没有本轮成功 Edit/FileChange，因此没有 T6 implementation attempt，deliveries.finished_at=null 保留该必做阶段未有完成事实。',
    '早期交付 source_snapshot 入口为空：收集器以当轮归档三文件 manifest 生成 collector-sha256 identity，完整逐文件对应和来源见 collection/verification/snapshot-inspection.json。T7/T8/T9 三文件均匹配运行期间原始 a06d0492... manifest；同源使用原始 a06d... identity，但不倒填原始 snapshot 观测时间。归档树指纹未用作源码 identity。',
    'ci.functional_test 的原始平台响应只给 service/env，未显式给 deployment/artifact；本轮先部署健康、后提交同 service/env 唯一套件，关联引用实际 deploy 终态与序列。未把当前平台状态查询作为补证。',
    '两次后台 sleep1140 的 startup CommandExecution 失败/-1 与 index started_at 冲突（payload.started_at_ms/completed_at_ms 同一终止时点，duration 为 9.574s/6.240s），且没有 function_call_output/sleep 完成证据；其实际 sleep 起止和上下界未知，CD 等待覆盖 partial。原始 '+P+':L1304-L1318、L1400-L1414。',
    '前台 sleep+查询的部分 CommandExecution 区间比请求睡眠短几十毫秒；未将其填成精确 sleep 起止。对应 function_call 提交至 function_call_output 观察的更宽区间覆盖整个等待及查询，且与已完成 sleep 下界不冲突，作为上界；每条 wait.evidence.note 同时保留两种区间及引用。',
    '公共工具索引未抽取 Edit 的 FileChange 起止；已回查实际 FileChange payload 的 started_at_ms/completed_at_ms 补齐成功实现动作，索引只导航且未修改。被拒绝 Edit 无 FileChange，保留 null；所有最终 evidence 指向原始 JSONL，不将索引标为 origin=run。',
    'Ariadne handler_execute usage 13 条重复累计同一 TRAE 持续 session 的历史总量；其 started/completed 也早于对应内部业务动作，仅作外层定位。成本改用 67 个实际 TRAE 会话共 358 条 token_usage_record，按 session+turn+response 去重，覆盖全部原始运行 AI 调用/节点/续查；不叠加运行器累计 usage 或 CLI 的 total_tokens=0。覆盖审计见 collection/verification/collection-audit.json $.usage。',
    '分析及部分 review 是 Reasoning 与实际工具动作组成的 action_sequence，准备性 Reasoning 发生在首个 function_call 之前；首个工具分发不能充当整个过程的提交时点。这些过程没有独立的阶段提交事件，阶段 submitted_at 保留 null；每次工具的真实 function_call timestamp 仍记录在 parameters.call_submissions，实际阶段起止仍回指 Reasoning/CommandExecution 的 item_completed 毫秒事件，不改写为后来的分发时点。',
    '单测报告的 Ran ... in 秒数与 CommandExecution 包装命令区间偶有差异；保留原始 CommandExecution 精确起止及 parameters.reported_test_seconds，不用测试自述耗时回算时点。',
    '独立验收仅执行 collection/verification/copies 内副本，原始证据和 case_snapshot 只读；独立探针结果不补记为运行时 CI。原始 archive 内容哈希校验未变化，见 collection/verification/snapshot-inspection.json $.original_archives_unchanged。',
]

attempts.sort(key=lambda a:(a['submitted_at'] or '9999',a['attempt_id']))
result=dict(schema_version=4,run=I['run'],messages=messages,deliveries=deliveries,stage_attempts=attempts,
    ab_cd_wait_traces=wait_traces,completion_interceptions=completion,requirement_checks=requirement_checks,
    model_usage=usage,summary=summary,limitations=LIMIT)
audit=dict(run_result=dict(status=json.loads((B/'result.json').read_text())['status'],errors=json.loads((B/'result.json').read_text())['errors']),
    usage=dict(archived_sessions=len(I['sessions'])-1,covered_sessions=len(usage_sessions),per_call_records=len(usage),
        runtime_usage_rows=len(runtime_usage),runtime_rows_all_sessions_covered=True,totals={k:sum(x[k] or 0 for x in usage) for k in ['input_tokens','cached_input_tokens','output_tokens','reasoning_output_tokens']},
        cumulative_runtime_usage_not_added=True,per_session_consistency=cost_session_checks),
    platform_intervals=[[lo.isoformat().replace('+00:00','Z'),hi.isoformat().replace('+00:00','Z')] for lo,hi in merged],
    stage_counts=dict(Counter(a['stage'] for a in attempts)),messages=len(messages),deliveries=len(deliveries),requirements=len(requirement_checks),
    completion=dict(evaluations=[dict(line=n,status=x['status'],turn_id=x['turn_id'],created_at=x['created_at']) for n,x in gate_rows]),
    original_archives_unchanged=snap['original_archives_unchanged'])
(V/'collection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
pathlib.Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':I['output_file'],'attempts':len(attempts),'requirements':[(r['requirement_id'],r['status']) for r in requirement_checks],
    'summary':{k:v for k,v in summary.items() if not isinstance(v,list)},'waits':[(t['stage'],t['coverage'],len(t['waits'])) for t in wait_traces]},ensure_ascii=False,indent=2))
