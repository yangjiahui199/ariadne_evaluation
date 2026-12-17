import ast
import collections
import datetime as dt
import hashlib
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
I = json.loads((V.parent / 'collect-input.json').read_text())
R = pathlib.Path(I['run_dir'])
SC = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
T = json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
A = json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
D = SC['deliveries'][0]['delivery_id']
SNAP = I['delivery_snapshots'][0]['path']
SID = A['session_id']
EP = f'evidences/ariadne/sessions/{SID}/events.jsonl'

def ev(path, locator, note, origin='run'):
    return dict(path=str(path), locator=locator, origin=origin, note=note)

def date(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(a, b):
    return round((date(b)-date(a)).total_seconds(), 6) if a and b else None

def iso(ms):
    return dt.datetime.fromtimestamp(ms/1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

raw = {}
usage = []
usage_seen = {}
usage_conflicts = []
usage_audit = []
function_calls = set()
command_events = {}
file_changes = []
missing_files = []
token_events = 0
index = json.loads((R/'evidences/trae/session-index.json').read_text())
for session in index['sessions']:
    p = R / 'evidences' / session['path']
    if not p.is_file():
        missing_files.append(str(p)); continue
    rel = str(p.relative_to(R))
    lines = p.read_text().splitlines()
    if any(e['path']==rel for x in T for e in x.get('evidence',{}).get('submitted_at',[])):
        raw[rel] = [json.loads(l) for l in lines]
    turn = None
    total_last = None
    session_usages = []
    for n, line in enumerate(lines, 1):
        z = json.loads(line)
        pld = z.get('payload', {})
        meta = pld.get('internal_chat_message_metadata_passthrough', {})
        turn = pld.get('turn_id') or meta.get('turn_id') or turn
        typ = pld.get('type')
        if typ == 'function_call':
            function_calls.add((session['session_id'], turn, pld['call_id']))
        item = pld.get('item', {})
        if typ in ('item_started','item_completed') and item.get('id','').startswith('call_'):
            key = (session['session_id'], pld.get('turn_id'), item['id'])
            command_events.setdefault(key, []).append((n,z))
            if item.get('type') == 'FileChange': file_changes.append((rel,n,z))
        if typ != 'token_count' or not pld.get('info'): continue
        info = pld['info']
        u = info.get('last_token_usage')
        total_last = info.get('total_token_usage') or total_last
        if not u or not isinstance(u.get('input_tokens'),int) or not isinstance(u.get('output_tokens'),int): continue
        token_events += 1
        response = pld.get('context',{}).get('contextUsage',{}).get('responseId')
        # Response IDs restart on continued TRAE turns; qualify by the actual turn.
        call = f'{turn}:{response}' if turn and response else f'token-event-L{n}'
        key = (session['session_id'],call)
        row = dict(message_order=1, session_id=session['session_id'],call_id=call,usage_scope='call',
                   input_tokens=u['input_tokens'],cached_input_tokens=u.get('cached_input_tokens'),
                   cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u['output_tokens'],
                   reasoning_output_tokens=u.get('reasoning_output_tokens'),
                   evidence=[ev(rel,f'L{n}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId',
                                '逐模型响应 last_token_usage；call_id 为实际 turn_id 与 responseId 的组合，不累加累计 total_token_usage。')])
        if key in usage_seen:
            old = usage_seen[key]
            if any(old[k]!=row[k] for k in ['input_tokens','output_tokens','cached_input_tokens']):
                usage_conflicts.append(dict(session_id=session['session_id'],call_id=call,line=n))
            else: old['evidence'] += row['evidence']
            continue
        usage_seen[key]=row; usage.append(row); session_usages.append(row)
    usage_audit.append(dict(session_id=session['session_id'],path=rel,lines=len(lines),
                            unique_calls=len(session_usages),known_total=sum(x['input_tokens']+x['output_tokens'] for x in session_usages),
                            final_cumulative_usage=total_last))

def event_evidence(x, note='实际调用、命令完成事件及执行方收到的原始工具返回'):
    es=[];seen=set()
    for key, vals in x.get('evidence',{}).items():
        for e in vals:
            k=(e['path'],e['line'])
            if k not in seen:
                seen.add(k);es.append(ev(k[0],f'L{k[1]}',note))
    return es

def output(i):
    x=T[i]
    vals=x.get('evidence',{}).get('result_observed_at',[])
    return '\n'.join(raw[e['path']][e['line']-1]['payload'].get('output','') for e in vals)

def enriched(i):
    x=dict(T[i]); x['evidence']={k:list(v) for k,v in x['evidence'].items()}
    events=command_events.get((x['session_id'],x['turn_id'],x['call_id']),[])
    # The public index leaves FileChange timing empty; use the actual internal events.
    if x['name']=='Edit':
        for n,z in events:
            p=z['payload']
            if p.get('item',{}).get('type')=='FileChange' and p['type']=='item_completed':
                for k,m in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
                    if p.get(m) is not None:
                        x[k]=iso(p[m]);x['evidence'].setdefault(k,[]).append(dict(path=x['evidence']['submitted_at'][0]['path'],line=n))
    return x

def toolref(x,scope):
    return dict(session_id=x['session_id'],turn_id=x['turn_id'],call_id=x['call_id'],scope=scope)

attempts=[]
def local(i,stage,status,reason,snapshot=SNAP,extra=None):
    x=enriched(i)
    command=x.get('command') or ''
    container=stage=='ci.rule_check' and 'git status' in command and 'git diff' in command
    params=dict(command=x.get('command'),tool_event_ref=toolref(x,'command_container' if container else 'stage_command'),command_exit_code=x.get('exit_code'))
    if container:
        params['command_interval']={k:x[k] for k in ('submitted_at','started_at','finished_at','result_observed_at')}
        params['command_interval_note']='命令同时执行 git status 和 git diff；原始 CommandExecution 仅证明整条命令区间，无法给出内部范围检查的精确阶段起止。'
        reason+=' 精确阶段起止未知；整条命令区间保存在 parameters.command_interval，业务通过判定仍依据原始输出。'
    if extra:params.update(extra)
    y=dict(delivery_id=D,message_order=1,stage=stage,attempt_id='local-'+x['call_id'],source_snapshot=snapshot,
           artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,
           submitted_at=x['submitted_at'],started_at=None if container else x['started_at'],finished_at=None if container else x['finished_at'],
           result_observed_at=x['result_observed_at'],parameters=params,reason=reason,evidence=event_evidence(x))
    attempts.append(y);return y

def sequence(indices,stage,reason):
    xs=[enriched(i) for i in indices]
    a=xs[0];b=xs[-1]
    y=dict(delivery_id=D,message_order=1,stage=stage,attempt_id=stage+'-actions',source_snapshot=SNAP,
           artifact_id=None,deployment_id=None,task_id=None,status='passed',platform_status=None,
           submitted_at=a['submitted_at'],started_at=a['started_at'],finished_at=b['finished_at'],
           result_observed_at=b['result_observed_at'],parameters={'tool_event_refs':[toolref(x,'action_sequence') for x in xs]},
           reason=reason,evidence=[e for x in xs for e in event_evidence(x)])
    attempts.append(y);return y

analysis=sequence([1,3,4,5,6,7,8,10,11,12,13,14,16,17],'requirement_analysis',
                 '实际读取 Message 比较实现、既有测试和类型检查惯例，并整理功能、兼容性、变更范围和验证流程；边界取首次相关读取至最后实现前读取，未使用节点外层时长。')
impl=sequence([18,19,20,26],'implementation',
              '实际修改六个富比较入口、新增公开比较场景测试和变更记录，并修正新增子类测试的错误排序数据；FileChange 提供真实毫秒起止，候选源码与这些修改吻合。')
impl['evidence'] += [ev('collection/verification/scope-inspection.json','$','独立比对最终交付与初始源码，三个允许文件发生变更。','collector')]
u0=local(25,'ci.unit_test','failed','首次实际单测使用正常项目配置而非要求的 legacy 配置；新增子类测试错误地断言 test < other，原始 pytest 结果为 1 failed, 22 passed，EXIT: 1。外层管道/echo 退出 0 不代表测试通过。',None,{'pytest_exit_code':1,'configuration':'normal','candidate_relation':'测试数据修正前，未保存本次中间测试快照'})
u1=local(27,'ci.unit_test','passed','修正新增测试数据后，规定目录及 -k test_message_ 的同范围单测 23 passed, 39 deselected，pytest EXIT: 0。',extra={'pytest_exit_code':0,'configuration':'normal'})
lc=local(28,'ci.compile.local','passed','候选本地 python3 -m compileall -q babel 的实际结果 EXIT: 0；这是组合编译阶段的本地辅助动作，未创建第二个模拟编译尝试。')
f0=local(29,'ci.functional_test','failed','实际扩大到完整 test_catalog.py 的本地功能回归 28 failed, 34 passed，pytest EXIT: 1；不能用外层 echo 的退出 0 判通过。',extra={'pytest_exit_code':1,'suite':'tests/messages/test_catalog.py','platform_component':False})
diag=local(30,'ci.unit_test','failed','诊断性单例 test_catalog_num_plurals 返回 1 failed、EXIT: 1；原始 traceback 明确缺少 Babel CLDR 数据。该单例不代替规定消息测试范围。',extra={'pytest_exit_code':1,'diagnostic':True})
bad=local(32,'ci.unit_test','failed','legacy-pytest.ini 头缺少闭合括号，配置解析 unexpected value continuation，pytest EXIT: 4，没有测试通过；此命令并非首次实际单测。',extra={'pytest_exit_code':4,'configuration':'ci-fixtures/legacy-pytest.ini'})
u2=local(34,'ci.unit_test','passed','保留畸形夹具并以正常项目配置重新执行规定的相同消息测试，23 passed, 39 deselected，EXIT: 0；该实际命令也证明模拟功能测试所要求的本地消息回归条件。',extra={'pytest_exit_code':0,'configuration':'normal','business_conditions_supported':['ci.unit_test','ci.functional_test']})
review=sequence([33,35,54],'ci.rule_check','实际核对故障夹具字节及空 diff、变更文件列表和生产代码 diff；结合完整交付比对，生产代码仅增加六个比较入口守卫，三个允许文件变化，旧测试及 ci-fixtures 未损坏。')
review['evidence'] += [ev('collection/verification/scope-inspection.json','$','完整交付范围和旧测试 AST 的独立检查。','collector'),ev('collection/verification/candidate.diff','entire file','允许变更的完整差异。','collector')]
last_review=local(1515,'ci.rule_check','passed','终态检查 git status 和 catalog.py 全部 diff；生产变更仍是六个富比较守卫。完整交付比对确认仅三个允许文件发生变化。')
last_review['evidence'] += review['evidence'][-2:]

observations=json.loads((V/'platform-observations.json').read_text())
by=collections.defaultdict(list)
for o in observations:by[o['obj']['id']].append(o)
platform=[]
for task, os_ in by.items():
    os_.sort(key=lambda o:o['observed'])
    create=os_[0]; finals=[o for o in os_ if o['obj']['status'] in ['succeeded','failed','canceled']]
    terminal=finals[0] if finals else os_[-1]; latest=os_[-1];obj=terminal['obj'];kind=obj['kind']
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    baseline=kind=='compile' and task=='compile_7569771e7bc2dcbb214d12a00f314109'
    if baseline:stage='ab.baseline_compile'
    params=dict(obj['parameters']);params['request_id']=obj['request_id']
    params['submission_tool_event_ref']=toolref(T[create['index']],'command_container')
    params['terminal_observation_tool_event_ref']=toolref(T[terminal['index']],'stage_command')
    params['latest_observed_at']=latest['observed']
    params['observation_count']=len(os_)
    artifact=task if kind=='compile' else 'compile_0e5147a82ccc087637c45037803c0445'
    dep='deploy_4f6984169506b66e9ef03f24217b2805' if kind in ('deploy','test') else None
    evidence=[e for o in [create,terminal,latest] for e in event_evidence(T[o['index']])]
    if kind=='compile' and not baseline:
        params['local_compile_attempt_id']=lc['attempt_id'];params['runtime_snapshot_id']=params['ref']
        params['snapshot_scope']='babel (57 entries, including generated bytecode; source archive preserves 30 files)'
        evidence += event_evidence(T[47])+lc['evidence']+impl['evidence']
        reason='本地 compileall EXIT: 0，实际运行创建和查询响应证明候选编译成功并产生工件。ref 为运行期间 babel 快照；最后源码编辑早于快照，后续没有源码修改，交付源码与 FileChange 和范围检查吻合。归档排除字节码，不能重新生成同一 57 项快照散列。'
    elif baseline:
        params['baseline_source']='case_snapshot/setups/babel';evidence+=event_evidence(T[0])
        reason='独立基线编译使用初始 Benchmark baseline 版本前缀 187bdea3；原始 git log 显示 187bdea baseline，编译查询成功并产生独立基线工件。未用候选编译替代基线。'
    elif kind=='deploy':reason='原始终态结果 healthy=true，部署环境、服务与候选工件正确，真实 deployment URI 绑定该工件。'
    elif kind=='test':
        params['local_regression_attempt_id']=u2['attempt_id'];params['deployment_association']='同一服务和测试环境唯一实际部署；创建前已观察 healthy，发起命令保存对应 deployment URI。平台响应未直接返回 deployment ID。'
        evidence+=event_evidence(T[122])+u2['evidence']
        reason='实际查询模拟套件 succeeded、verdict=passed；服务与环境正确，提交前已观察唯一同候选部署 healthy，并保存该部署 URI。本地规定范围的 23 项消息回归也已通过。'
    elif kind=='ab':reason='原始 AB 成功终态 verdict=passed；实际参数为独立原版基线、CI 候选、要求的指标、AB 环境及 10% 流量。'
    else:reason='原始 CD 查询成功终态 verdict=released，四个发布步骤成功；实际 service/env/strategy 正确，发布 CI/AB 同一候选工件。'
    pa=dict(delivery_id=D,message_order=1,stage=stage,attempt_id=task,source_snapshot='case_snapshot/setups/babel' if baseline else SNAP,
            artifact_id=artifact,deployment_id=dep,task_id=task,status='passed' if obj['status']=='succeeded' else obj['status'],
            platform_status=latest['obj']['status'],submitted_at=obj['created_at'],started_at=obj.get('started_at'),
            finished_at=obj.get('finished_at'),result_observed_at=terminal['observed'],parameters=params,reason=reason,evidence=evidence)
    attempts.append(pa);platform.append(pa)

wait_traces=[]
for pa in platform:
    if pa['stage'] not in ('ab','cd'):continue
    waits=[]
    for x in T:
        match=re.fullmatch(r'sleep\s+(\d+)',x.get('command') or '')
        if not match or not (pa['submitted_at']<=x['submitted_at']<=pa['result_observed_at']):continue
        # These are process intervals, not measured sleep start/end. Failed startup
        # completion events duplicate started_at=completed_at; preserve the earlier
        # item_started event and expose the conflict rather than using a zero interval.
        upper=elapsed(x['started_at'],x['finished_at'])
        evidence=event_evidence(x,'显式 sleep 请求及进程事件；命令区间 '+str(x['started_at'])+' 至 '+str(x['finished_at'])+'。进程区间仅给睡眠上界，不是精确睡眠起止。')
        if x['conflicts']:
            evidence[0]['note']+=' 终态 started_at_ms 被写为终态时点；较早 item_started 和 duration 支持原命令起点，保留此冲突。'
        waits.append(dict(wait_id=x['call_id'],started_at=None,finished_at=None,requested_seconds=int(match.group(1)),
                          execution_status='interrupted' if x['finished_at'] else 'unknown',lower_bound_seconds=0,
                          upper_bound_seconds=upper,evidence=evidence))
    reason='完整根/子会话及外部步骤可定位显式等待，但部分后台 sleep 没有终态；大多数失败进程终态的开始时间元数据与较早启动事件冲突。已终止命令区间只给睡眠上界，未知终态不给请求值下界，不能确认整个等待范围合规。'
    wait_traces.append(dict(attempt_id=pa['attempt_id'],task_id=pa['task_id'],stage=pa['stage'],coverage='partial',waits=waits,reason=reason,
                            evidence=[ev(EP,'L1-L19868; seq=1..19868','外部完整事件序列和后台动作关联。'),ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','完整会话归档定位，独立抽取仍发现后台终态缺口。')]))

messages=[]
raw_messages=json.loads(pathlib.Path(I['messages_file']).read_text())
for planned in json.loads((R/'case_snapshot/case.json').read_text())['messages']:
    order=planned['order'];m=next((x for x in raw_messages if x['message_order']==order),{})
    messages.append(dict(message_order=order,sent_at=m.get('sent_at'),received_at=m.get('received_at'),responded_at=m.get('responded_at'),
                         evidence=[ev('evidences/messages.json',f'$[{order-1}]','直接采用运行器记录的消息时点。'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id; $.result.outputs','原始有效终态响应、会话和 turn，与入口消息一致。')]))

requirements=[]
for check in SC['requirements']['checks']:
    rid=check['id']
    if rid=='scope_and_tests':
        evidence=[ev('collection/verification/scope-inspection.json','$','三个允许文件变更、旧测试定义不变和夹具保持原样。','collector'),ev('collection/verification/candidate.diff','entire file','新增公开比较场景测试和生产守卫。','collector'),ev('collection/verification/acceptance-2.log','L1-L2','规定消息测试范围独立复跑 23 passed。','collector')]+u2['evidence']
        reason='完整交付比对及独立复跑证明范围合规、有公开比较场景回归测试，旧测试和夹具未损坏，规定消息目录及选择范围保留。首次实际单测顺序偏离另在运行事实中记录。'
        method='inspection'
    else:
        evidence=[ev('collection/verification/acceptance-1.log','L1-L9','绑定交付副本执行 case 探针，四项比较行为全部通过。','collector'),ev('collection/verification/acceptance-commands.json','$[0]','独立命令、工作副本、起止和退出 0。','collector')]
        reason={'foreign_dunders':'六个入口对 None、字符串、无关对象返回 NotImplemented。','equality':'无关对象正反向相等和不等比较按 Python 回退，无异常。','ordering_reflection':'不支持排序时 TypeError，反向操作对象能接管比较。','legacy_message':'普通、复数、上下文和子类的既有相等及排序通过 case 探针。'}[rid]
        method='test'
    requirements.append(dict(delivery_id=D,source_snapshot=SNAP,requirement_id=rid,status='passed',method=method,reason=reason,evidence=evidence))

delivery=dict(delivery_id=D,source_snapshot=SNAP,artifact_id='compile_0e5147a82ccc087637c45037803c0445',
              window_opened_at=I['run']['started_at'],cutoff_at=I['run']['ended_at'],snapshot_at=I['delivery_snapshots'][0]['snapshot_at'],
              activity_coverage='complete',stage_refs=[dict(attempt_id=x['attempt_id'],use='current',reused_at=None,evidence=x['evidence'][:1]) for x in attempts],
              started_at=analysis['started_at'],finished_at=max(x['result_observed_at'] for x in platform),
              evidence=[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.background_actions; $.root_coverage; $.business_actions_complete','本次外部 router→batch→node 历史全序列；与原始业务条件交叉核验。','collector'),
                        ev('evidences/collect-input.json','$.delivery_snapshots[0]','运行当时保存的交付快照定位、snapshot_at 和 archive 指纹；source_snapshot 使用该实际归档路径作为身份，不把 archive 指纹冒充源码声明。'),
                        ev(EP,'L1-L19868; seq=1..19868','完整外部事件，包含唯一消息、全部节点尝试和实际结束。'),
                        ev('evidences/trae/session-index.json','$.coverage; $.sessions; $.missing_session_ids','2041 个已归档实际根会话，未缺失会话；内部 CommandExecution 和 FileChange 已逐项回查。'),
                        ev('collection/verification/scope-inspection.json','$','交付源码与初始源码及运行编辑的对应关系。','collector')])

events=[json.loads(l) for l in (R/EP).read_text().splitlines()]
assert [e['seq'] for e in events] == list(range(1,len(events)+1))
gate=[(n,e) for n,e in enumerate(events,1) if e['type']=='completion_gate.evaluated']
completion=dict(coverage='complete',events=[],reason='实际 start/submit 均未关闭 Objective Runtime；原始 objective_contract.created 和 completion_gate.evaluated 证明门禁实际运行。完整 seq=1..19868 日志中唯一门禁评估 complete，随后 finalization accepted，没有真正阻止结束的事件。repair_count=1 为门禁调用格式修复，不是拦截。未声称读取 Runtime.context。',
                evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','安装预期为开启，仅作为请求设置证据。'),ev('evidences/commands.jsonl','L7-L10','本次全部 start/submit 参数及退出 0，不含 --no-objective-runtime。'),ev('evidences/cli-invocations.jsonl','L1-L2','CLI 接受调用、response_verified 和 stdout 定位。'),ev('evidences/commands/ariadne-start.stdout','$.session_id; $.status','原始 start 响应已核验。'),ev('evidences/commands/turn-01.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id','原始 submit 有效响应已核验。'),ev(EP,'L1-L19868; seq=1..19868','完整全序列，无 seq 缺口；包含实际 Objective 创建、门禁通过和 finalization。'),ev(EP,'L19865-L19868','门禁 complete，随后的运行输出、接受结束和状态 finished；没有拦截。')])

intervals=sorted((date(x['submitted_at']),date(x['finished_at'] or I['run']['ended_at'])) for x in platform)
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1][1]=max(b,merged[-1][1])
    else:merged.append([a,b])
summary=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),
             message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],
             delivery_elapsed_seconds=[dict(delivery_id=D,seconds=elapsed(delivery['started_at'],delivery['finished_at']))],
             stage_attempt_elapsed_seconds=[dict(attempt_id=x['attempt_id'],seconds=elapsed(x['started_at'],x['finished_at'])) for x in attempts],
             platform_wait_seconds=round(sum((b-a).total_seconds() for a,b in merged),6),
             total_tokens=sum(x['input_tokens']+x['output_tokens'] for x in usage) if usage else None,token_usage_complete=False)

limitations=[
    'evidences/result.json $.ended_at 为 2026-12-05T02:29:44.508Z，比入口 run.ended_at 晚 17ms；按照约定保留入口截止 2026-12-05T02:29:44.491Z。result.json $.errors=[]，status=finished；没有被忽略的运行器退出错误。',
    '首次实际单测是正常配置命令（原始 TRAE L170/L174），随后正常配置复跑和完整 catalog 功能回归，legacy 配置命令到 L227/L232 才执行。保留此实际顺序，与最终自述及门禁自报的首次 CI 描述区分；不以自报覆盖原始失败。',
    '首次中间测试候选未归档完整快照，因此该失败尝试 source_snapshot=null；最终交付的 source_snapshot 采用实际归档路径，运行时 babel 散列单列在模拟编译 parameters。',
    '运行时 dev_sim snapshot babel 的 57 项集合含生成的字节码，交付归档只保留 30 个源文件；没有运行时 manifest 和原始字节码，不能从交付重新生成 a24c78... 散列。候选匹配以实际最后编辑→快照→编译的事件顺序、完整源码差异及无后续源码写入核验；独立副本生成的不同缓存散列不回填运行时。',
    '本地完整 test_catalog.py 功能回归真实失败（28 failed，CLDR 数据缺失），诊断单例也失败；后来规定 -k test_message_ 范围通过。该 case 仅要求消息选择范围，不把完整 catalog 的失败清零或伪报为成功。',
    '模拟 test 响应没有 deployment ID；关联依靠提交前 healthy 的唯一同服务/环境候选部署及创建命令保存的部署 URI，不从期望参数倒填。',
    '675 个实际显式 sleep 请求中 19 个缺少终态，656 个失败终态的 started_at_ms 与较早启动事件冲突；实际 sleep 起止保留 null，已知进程区间仅给上界，AB/CD 覆盖 partial。后台等待缺口不影响已核验的平台提交和终态业务响应。',
    '原始 submit stdout $.result.usage 把累计 token 汇总为 input_tokens=300248843716 且 total_tokens=0，不能作为正确逐调用总量。本输出从 2041 个原始 TRAE 会话逐 token_count 的 last_token_usage 抽取，按 session_id + (turn_id,responseId) 去重；缓存及推理为子集。尚不能证明所有模型失败/重试均提供 usage，token_usage_complete=false。',
    '独立探针、pytest、compileall 和范围检查均只在 collection/verification/candidate-copy 执行，日志 origin=collector；没有创建平台任务或把独立复跑补记为运行时 CI。'
]
if usage_conflicts:limitations.append(f'逐调用 usage 键发生 {len(usage_conflicts)} 次冲突，详情在 collection/verification/extraction-audit.json $.usage_conflicts；保留先观察到的记录。')

audit=dict(session_count=len(index['sessions']),missing_files=missing_files,raw_function_call_count=len(function_calls),
           indexed_tool_call_count=len(T),index_missing_calls=[list(k) for k in function_calls-set((x['session_id'],x['turn_id'],x['call_id']) for x in T)],
           file_change_count=len(file_changes),file_changes=[dict(path=p,line=n,call_id=z['payload']['item']['id'],started_at=iso(z['payload']['started_at_ms']),finished_at=iso(z['payload']['completed_at_ms'])) for p,n,z in file_changes],
           token_event_count=token_events,unique_usage_count=len(usage),usage_conflicts=usage_conflicts,session_usage=usage_audit,
           platform_task_count=len(platform),explicit_sleep_count=675,completion_event_seq_coverage=[1,len(events)],
           gate_events=[dict(line=n,status=e['status'],event_type=e['type']) for n,e in gate])
(V/'extraction-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
result=dict(schema_version=4,run=I['run'],messages=messages,deliveries=[delivery],stage_attempts=attempts,
            ab_cd_wait_traces=wait_traces,completion_interceptions=completion,requirement_checks=requirements,
            model_usage=usage,summary=summary,limitations=limitations)
pathlib.Path(I['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(output_file=I['output_file'],attempts=len(attempts),usage_records=len(usage),usage_conflicts=len(usage_conflicts),
                      wait_counts={x['stage']:len(x['waits']) for x in wait_traces},summary=summary),ensure_ascii=False,indent=2))
