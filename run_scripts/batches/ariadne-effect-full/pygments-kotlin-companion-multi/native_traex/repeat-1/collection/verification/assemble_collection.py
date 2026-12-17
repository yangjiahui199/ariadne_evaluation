import json, pathlib, re, datetime, collections, hashlib, ast

HERE=pathlib.Path(__file__).resolve().parent
RUN=HERE.parent.parent
inp=json.loads((RUN/'collection/collect-input.json').read_text())
schema=json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
rules=json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
ver=json.loads((HERE/'snapshot-verification.json').read_text())
tools=json.loads((HERE/'tool-index.json').read_text())
byline={x['line']:x for x in tools}
session=next((RUN/'evidences/trae/sessions').rglob('*.jsonl'))
sp=session.relative_to(RUN).as_posix()
rows=[json.loads(l) for l in session.read_text().splitlines()]
messages=json.loads((RUN/'evidences/messages.json').read_text())
events={}
turn_of={};turn=0;turn_ids={};reasonings=collections.defaultdict(list)
for n,r in enumerate(rows,1):
    p=r['payload']
    if r['type']=='turn_context':turn=p['logical_turn'];turn_ids[p['turn_id']]=turn
    turn_of[n]=turn
    if r['type']=='event_msg' and p.get('type')=='item_completed':
        it=p.get('item',{})
        events[it.get('id')]=(n,p)
    if r['type']=='response_item' and p.get('type')=='reasoning':reasonings[turn].append(n)

def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
def iso_ms(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def ev(path,locator,note,origin='run'):return dict(path=path,locator=locator,origin=origin,note=note)
def se(line,note):return ev(sp,'line '+str(line),note)
def ve(loc,note):return ev('collection/verification/snapshot-verification.json',loc,note,'collector')
def te(x,note):
    return [se(x['line'],'实际工具调用：'+note),se(x['output_line'],'当时返回的工具结果：'+note)]
def bounds(x):
    pair=events.get(x['call_id'])
    if pair:
        p=pair[1]
        return iso_ms(p['started_at_ms']) if p.get('started_at_ms') is not None else None,iso_ms(p['completed_at_ms']) if p.get('completed_at_ms') is not None else None
    return None,None

order_delivery={d['message_orders'][0]:d['delivery_id'] for d in rules['deliveries']}
snapshot={d:ver['snapshots'][d]['snapshot_id'] for d in ver['snapshots']}
attempts=[]
def local(stage,xs,reason,status='passed',source='current',params=None,aid=None):
    xs=[byline[x] if isinstance(x,int) else x for x in xs]
    t=xs[0]['turn'];d=order_delivery.get(t)
    start=bounds(xs[0])[0];end=bounds(xs[-1])[1]
    evidence=[]
    for x in xs:evidence+=te(x,stage)
    if source=='current':
        source=snapshot.get(d)
        if d:evidence.append(ve('$.snapshots.'+d,'独立归档指纹将本轮候选绑定到工具执行后的交付快照。'))
    a=dict(delivery_id=d,message_order=t,stage=stage,attempt_id=aid or 'local-'+xs[0]['call_id'],source_snapshot=source,artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=xs[0]['timestamp'],started_at=start,finished_at=end,result_observed_at=xs[-1]['output_at'],parameters=params or {},reason=reason,evidence=evidence)
    attempts.append(a);return a

# Analysis text is emitted in the actual run but has no paired business start/end.
for t in [2,3,4,6,7,8,9]:
    n=reasonings[t][0];d=order_delivery[t]
    attempts.append(dict(delivery_id=d,message_order=t,stage='requirement_analysis',attempt_id='analysis-T'+str(t),source_snapshot=snapshot[d],artifact_id=None,deployment_id=None,task_id=None,status='passed',platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=rows[n-1]['timestamp'],parameters={'scope':'本轮需求、边界和验收分析'},reason='实际 reasoning 明确梳理本轮要求、允许范围、边界和验收；没有成对的分析起止事件，精确业务时间为 null。',evidence=[se(n,'本轮实际需求分析内容'),ve('$.snapshots.'+d,'对应本轮的候选归档')]))

# File changes within a turn are one implementation attempt, with rejected edits preserved.
impl={2:[357,373,380,393,399,448],3:[595,600,606,613],4:[688],6:[759],7:[817]}
for t,lines in impl.items():
    d=order_delivery[t]
    local('implementation',lines,'本轮实际完成相关代码、测试或文档改动；交付快照及逐项独立验收支持本轮实现。'+('包含 Kotlin fixture golden 更新。' if t==3 else ''),params={'changed_from_previous':ver['comparisons'][d]['changed_from_previous']},aid='implementation-T'+str(t))
for n,t in [(581,3),(674,4)]:
    prev={3:'primary-contract',4:'secondary-contract'}[t]
    local('implementation',[n],'Edit 因未先读取文件被工具拒绝，没有完成此次改动；随后重试实际成功。失败工具没有业务起止事件。',status='failed',source=snapshot[prev],params={'purpose':'编辑重试','error':'File has not been read yet. Read it first before writing to it.'},aid='rejected-edit-'+str(n))

review={2:[424,480],3:[644],4:[681,710],6:[751,759,791],7:[831],8:[850,858,866,867,877],9:[1208]}
for t,lines in review.items():
    d=order_delivery[t]
    a=local('ci.rule_check',lines,'本轮实际读取并 review 候选差异和允许范围；独立比较确认仅五个允许文件变化，jvm.py 仅 Kotlin class 状态新增左花括号退出规则，原有测试未削弱。',params={'allowed_scope':ver['comparisons'][d]['changed_from_baseline']},aid='review-T'+str(t))
    a['evidence'].append(ev(ver['comparisons'][d]['diff_path'],'完整 diff','独立检查源码变更范围及受保护内容','collector'))
    a['evidence'].append(ev('collection/verification/source-inspection.json','$.source_inspections.'+d,'AST 核对原有测试定义未变；共享 jvm.py 除预期 Kotlin 修复外内容完全一致','collector'))
local('ci.rule_check',[551],'本轮计划检查 fixture 与 git diff 的命令因 xxd 不存在以 127 退出；&& 后面的 git diff 未执行。后续用 Python 检查并完成实际 review。',status='failed',source=None,params={'exit_code':127,'purpose':'fixture 换行检查辅助命令'},aid='review-helper-failed-551')

# Keep every actual pytest invocation, including goldens, auxiliary fixture tests and negative control.
unit_lines=[408,456,464,613,627,635,694,702,767,775,783,823,885,893,1216,1228,2654]
for n in unit_lines:
    x=byline[n];c=x['args']['command'];out=x['output'];negative=n==775
    exit_matches=re.findall(r'(?:EXIT_CODE|FIXTURE_EXIT_CODE|UT1_EXIT|UT2_EXIT|FINAL_UT_EXIT|exit)=(\d+)',out,re.I)
    exit_code=int(exit_matches[-1]) if exit_matches else (1 if negative else 0 if 'passed in' in out else None)
    purpose='baseline negative control' if negative else ('fixture golden 更新' if '--update-goldens' in c else 'Kotlin fixture 一致性' if 'examplefiles/' in c else '本轮指定 UT')
    reason=('临时移除修复进行反例验证，4 failed、2 passed、5 deselected，pytest exit=1；命令随后恢复修复。该失败属于临时候选，不属于最终交付源码。' if negative else '实际运行 '+purpose+'，pytest 报告通过。'+('命令经过 tail 管道，其 echo 的 $? 是末端管道状态；业务通过由 pytest 的 passed 输出确认。' if '--update-goldens' in c else '输出明确保存 pytest 退出码 0。'))
    a=local('ci.unit_test',[n],reason,status='failed' if negative else 'passed',source=None if negative else 'current',params={'command':c,'exit_code':exit_code,'purpose':purpose,'output':out},aid='pytest-'+x['call_id'])
    # Early T2 golden/test is an intermediate source before the final test-file correction.
    if n==408:a['source_snapshot']=None;a['reason']+=' 此执行后又修改回归文件，执行时完整中间源码未归档，source_snapshot=null。'

# Preserve local compileall as evidence of the composite simulated compile stage below.
build=byline[1223]
platform_map={'t9-compile-candidate':('ci.compile',1272,1370),'t9-compile-baseline':('ab.baseline_compile',1272,1340),'t9-deploy-test':('ci.deploy',1380,1434),'t9-test-regression':('ci.functional_test',1444,1499),'t9-ab':('ab',1508,1688),'t9-cd':('cd',1698,2628)}
recovery=[]
candidate_artifact='sim://artifacts/compile_4616511dedcb158d88002259ffd16452'
deployment='sim://deployments/deploy_4ea195397cedb0df3699c09114ed64c8'
for taskpath in sorted((RUN/'evidences/dev-sim-data/tasks').rglob('task.json')):
    task=json.loads(taskpath.read_text());stage,creation,terminal=platform_map[task['request_id']]
    create=byline[creation];get=byline[terminal]
    # Timestamp recovery uses persisted task data AND observed succeeded get AND the archived 0.2.9 projection source.
    # Planned timestamps alone are never used as evidence of terminal business completion.
    status='passed' if 'status: succeeded' in get['output'] else 'unknown'
    start=task['simulation']['starts_at'] if status=='passed' else None
    finish=task['simulation']['finishes_at'] if status=='passed' else None
    source=ver['baseline']['snapshot_id'] if stage=='ab.baseline_compile' else snapshot['final-release']
    artifact=('sim://artifacts/'+task['id']) if task['kind']=='compile' else candidate_artifact
    dep=deployment if stage in ['ci.deploy','ci.functional_test'] else None
    extra={}
    reason='运行中观察到对应任务 succeeded 及业务结果；参数和候选关联由创建请求、归档源码及输出交叉确认。'
    evidence=te(create,'创建 '+task['id'])+te(get,'成功观测 '+task['id'])+[ev(taskpath.relative_to(RUN).as_posix(),'$.created_at, $.parameters, $.simulation','平台持久化事实；计划结果本身不作为完成证据'),se(1096,'运行当时读取的 dev_sim 0.2.9 engine.js：projectTask 按终态输出 persisted starts_at/finishes_at'),se(954,'运行实际使用的 CLI 版本 0.2.9'),ve('$.snapshots.final-release','T8/T9 源码与候选 ref 一致')]
    if stage=='ci.compile':
        evidence+=te(build,'本轮本地 compileall exit=0')
        extra={'local_compileall':build['args']['command'],'local_compileall_exit_code':0,'local_compileall_observed_at':build['output_at']}
        reason+=' 本轮本地 compileall 成功，候选模拟编译产生绑定工件。'
    if stage=='ab.baseline_compile':
        evidence+=te(byline[1254],'原始 git archive HEAD 独立基线')+[ve('$.baseline','原始 case 源码复算匹配基线 ref')]
        reason+=' 辅助基线编译来自原始源码，独立于候选编译。'
    if stage=='ci.functional_test':
        evidence+=te(byline[1228],'本轮实际本地功能回归 pytest exit=0')
        reason+=' 本轮本地 pytest 通过，测试 service/env 与唯一成功部署匹配，suite verdict=passed。'
    if stage=='cd':evidence+=te(byline[2670],'截止前 list 直接保留实际 started_at 和 finished_at')
    reason+=' 除 CD 另有 list 直接时间字段外，完整 get JSON 未归档；起止时间由已观察成功的任务数据结合运行时归档的 0.2.9 projectTask 语义恢复，不以预计时间或收集时查询补记终态。'
    a=dict(delivery_id='final-release',message_order=9,stage=stage,attempt_id=task['id'],source_snapshot=source,artifact_id=artifact,deployment_id=dep,task_id=task['id'],status=status,platform_status='succeeded' if status=='passed' else 'unknown',submitted_at=task['created_at'],started_at=start,finished_at=finish,result_observed_at=get['output_at'],parameters={**task['parameters'],**extra},reason=reason,evidence=evidence)
    attempts.append(a)
    recovery.append(dict(task_id=task['id'],created_at=a['submitted_at'],started_at=start,finished_at=finish,observed_at=get['output_at'],terminal_output_line=get['output_line'],method='persisted task + observed succeeded + archived 0.2.9 projectTask semantics',raw_evidence=evidence))
(HERE/'platform-time-recovery.json').write_text(json.dumps({'origin':'collector','tasks':recovery},ensure_ascii=False,indent=2))

wait_traces=[]
wait_audit=[]
for stage,lo,hi in [('ab',1508,1698),('cd',1698,2637)]:
    a=next(a for a in attempts if a['stage']==stage)
    ww=[]
    for x in tools:
        if not lo<x['line']<hi or x['name']!='Bash':continue
        c=x['args']['command'];sleeps=re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)',c)
        if not sleeps:continue
        assert len(sleeps)==1 and c.startswith('sleep ')
        requested=float(sleeps[0]);pair=events.get(x['call_id']);p=pair[1] if pair else None
        completed=bool(p and p.get('item',{}).get('status')=='completed' and 'status:' in x['output'])
        # The Bash envelope is an upper bound for the single first sleep, never an exact sleep interval.
        upper=elapsed(x['timestamp'],x['output_at'])
        evidence=te(x,'一个显式 sleep 后查询对应 '+stage+' task；工具调用整体范围仅作为上界')
        if pair:evidence.append(se(pair[0],'CommandExecution completed，保留实际执行起止 envelope 和查询输出'))
        w=dict(wait_id='wait-'+x['call_id'],started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if completed else 'unknown',lower_bound_seconds=requested if completed and upper>=requested else None,upper_bound_seconds=upper,evidence=evidence)
        ww.append(w)
        wait_audit.append(dict(wait_id=w['wait_id'],task_id=a['task_id'],call_at=x['timestamp'],output_at=x['output_at'],command_started_at=bounds(x)[0],command_finished_at=bounds(x)[1],command_execution_event_line=pair[0] if pair else None,requested_seconds=requested,envelope_seconds=upper))
    relevant=[x for x in tools if lo<x['line']<hi]
    coverage='complete' if all(x['call_id'] in events for x in relevant if x['name']=='Bash') else 'partial'
    wait_traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=stage,coverage=coverage,waits=ww,reason='session-index 证明根/子会话归档完整；本范围内全部工具调用及 Bash 执行结果成对，平台监控只含单个前置 sleep 与即时 CLI/Python 查询，未启动后台等待脚本。逐个 sleep 的精确起止未记录，started_at/finished_at=null；完成命令后的查询输出支持已执行请求，调用首尾作实际睡眠上界，不把工具 duration 或查询间隔当精确 sleep。',evidence=[ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','会话覆盖完整，无遗漏子会话'),se(lo,'等待覆盖起点：任务提交'),se(hi-5 if stage=='cd' else 1692,'终态观测及覆盖终点'),ev('collection/verification/wait-audit.json','$.waits','逐个工具执行边界的独立整理','collector')]))
(HERE/'wait-audit.json').write_text(json.dumps({'origin':'collector','waits':wait_audit,'scope':'Only run evidence; each tool envelope bounds one explicit sleep, not a measured sleep duration.'},ensure_ascii=False,indent=2))

checks=[]
req_reasons={'primary-contract':'匿名 companion 左花括号为 Punctuation，fun 未被误识别成 Name.Class。','secondary-contract':'同一源文件中 Before/After 均为 Name.Class，重组 token 与输入完全一致。','compatibility':'命名 companion Factory 与普通 class Outer 的类名分类保持正确。','regression-tests':'新增 test_kotlin_companion_object_state 在同一源文件覆盖匿名、命名及其后 class；保留原有五个测试和六个 Kotlin 回归。运行时 T6 指定 pytest 已执行 11 项，独立逐项发现和执行也通过，负对照验证移除修复后新用例失败。','documentation':'CHANGES 明确记录匿名 companion 的左花括号结束期待类名状态；以 Named 保持类名作为兼容例子，未声称修改命名 companion 或其它 JVM 语言。T7 相对上一轮仅修改 CHANGES。','candidate-audit':'全部三项功能探针通过；本轮实际逐项 review 累计改动并重新运行 UT，测试断言未削弱，源码仅允许的五个文件变化，T8 未新增改动。'}
for d in rules['deliveries']:
    did=d['delivery_id']
    for rid in d['requirement_ids']:
        evidence=[ve('$.snapshots.'+did,'按实际交付快照绑定源码'),ev(ver['comparisons'][did]['diff_path'],'完整 diff','本轮实际候选的独立源检查','collector')]
        if did in ver['verification']:
            vr=ver['verification'][did];evidence.append(ev(vr['log'],'完整日志及 exit_code','独立验收，不能补记运行时 CI','collector'))
        if did=='regression-tests':
            evidence+=te(byline[759],'T6 新增回归实际编辑')+te(byline[783],'T6 指定 pytest 11 passed，exit=0')+te(byline[775],'新回归未修复源码反例失败')+[ev('collection/verification/logs/regression-tests-discovery.log','逐项 PASSED 与 exit_code','新回归实际被独立发现与执行','collector')]
        if did=='compatibility':
            evidence+=te(byline[694],'本轮命名 companion、普通类和嵌套标点回归实际通过')
        if did=='documentation':evidence.append(ev('evidences/delivery-snapshots/documentation/CHANGES','lines 38-42','交付中的具体用户说明'))
        if did=='candidate-audit':
            evidence+=te(byline[850],'本轮实际累计差异 review')+te(byline[858],'本轮完整测试内容 review')+te(byline[877],'本轮说明、源码和断言边界核对')+te(byline[885],'本轮真实 UT')
            evidence.append(ev('collection/verification/source-inspection.json','$.source_inspections.candidate-audit','原有测试定义保留且 Kotlin 以外的 JVM 规则完整未变，T8 相对 T7 无源码变化','collector'))
        passed=did=='documentation' or ver['verification'][did]['exit_code']==0
        checks.append(dict(delivery_id=did,source_snapshot=snapshot[did],requirement_id=rid,status='passed' if passed else 'failed',method='inspection' if did=='documentation' else 'test',reason=req_reasons[did],evidence=evidence))

deliveries=[]
for i,d in enumerate(rules['deliveries']):
    did=d['delivery_id'];t=d['message_orders'][0];msg=messages[t-1];s=next(s for s in inp['delivery_snapshots'] if s['delivery_id']==did)
    aa=[a for a in attempts if a['delivery_id']==did]
    required=[]
    for stage in d['required_stages']:
        valid=[a for a in aa if a['stage']==stage and a['status']=='passed' and a['source_snapshot']==snapshot[did]]
        if stage=='ci.unit_test':valid=[a for a in valid if a['parameters'].get('purpose')=='本轮指定 UT']
        required.append(min((a['result_observed_at'] for a in valid if a['result_observed_at']),default=None))
    finished=max(required) if all(required) else None
    evidence=[ev('evidences/messages.json','$['+str(t-1)+']','运行器记录的接收、结束与截止事件'),ev('evidences/collect-input.json','$.delivery_snapshots['+str(i)+']','实际交付归档位置、snapshot_at 与 archived_at'),ve('$.snapshots.'+did,'对实际归档的候选重新计算 source_snapshot；归档树指纹不是源码指纹'),ev('evidences/trae/session-index.json','$.coverage, $.missing_session_ids','根会话及所有关联会话覆盖完整'),ev(ver['comparisons'][did]['diff_path'],'完整 diff','独立核对本轮变更和受保护源码','collector')]
    if did=='final-release':evidence+=te(byline[1246],'本轮运行时 source_snapshot 计算')+te(byline[2646],'发布完成后仍一致')+[ve('$.source_equality_t8_t9','T8/T9 使用同一源码范围且指纹一致')]
    deliveries.append(dict(delivery_id=did,source_snapshot=snapshot[did],artifact_id=candidate_artifact if did=='final-release' else None,window_opened_at=msg['received_at'],cutoff_at=inp['run']['ended_at'] if did=='final-release' else msg['turn_ended_at'],snapshot_at=s['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:2]) for a in aa],started_at=msg['received_at'],finished_at=finished,evidence=evidence))

usage=[]
seen=set()
for n,r in enumerate(rows,1):
    if r['type']!='token_usage_record':continue
    p=r['payload'];sid=p['session_id'];call=p['turn_id']+':'+p['response_id'];key=(sid,call)
    assert key not in seen;seen.add(key)
    u=p['usage']
    usage.append(dict(message_order=turn_ids.get(p['turn_id']),session_id=sid,call_id=call,usage_scope='call',input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),evidence=[se(n,'逐调用 usage；response_id 在 turn 内有效，使用 turn_id:response_id 保持唯一；缓存和 reasoning 是输入/输出子集')]))
total=sum(u['input_tokens']+u['output_tokens'] for u in usage)
assert total==next(r['payload']['thread_token_usage']['total_tokens'] for r in reversed(rows) if r['type']=='token_usage_record')
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or inp['run']['ended_at'])) for a in attempts if a['task_id'])
union=[]
for start,end in intervals:
    if union and start<=union[-1][1]:union[-1]=(union[-1][0],max(end,union[-1][1]))
    else:union.append((start,end))
summary=dict(wall_time_seconds=elapsed(inp['run']['started_at'],inp['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in deliveries],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in attempts],platform_wait_seconds=sum((b-a).total_seconds() for a,b in union),total_tokens=total,token_usage_complete=True)
limitations=[
    '原始 collect-input 的 delivery source_snapshot 均为 null，archive_tree_sha256 仅是归档指纹；按实际分轮归档复算源码指纹后绑定。T8/T9 与运行时 ref 一致；早期复算指纹属于 collector 证据，未冒充运行时已声明指纹。',
    '需求分析只有实际输出内容，没有成对的业务开始/终态时间；精确 submitted_at/started_at/finished_at 为 null。拒绝的 Edit 同样没有业务起止事件。',
    'T2 golden 更新后仍修改测试文件，完整中间源码没有归档，该辅助 pytest 的 source_snapshot=null。T6 负对照临时移除修复后的完整中间源码未归档，失败尝试 source_snapshot=null，未绑定最终交付。',
    '原始 /tmp/pygments_devsim_evidence 中完整 get JSON 和 manifest 未独立归档；使用运行原有会话内创建响应、当时成功观测、持久化 task 数据及当时读取的 dev_sim 0.2.9 engine.js 交叉恢复平台起止时间。没有使用预计成功或收集时平台查询证明完成。CD 另有截止前 list 的 started_at/finished_at 直接字段。',
    'AB/CD 的单个 sleep 没有精确独立起止测量；wait started_at/finished_at=null，请求值仅在已完成执行且后续查询有证据时作下界，工具调用首尾仅作上界。CommandExecution.duration 是整体工具度量且部分小于请求约不足一秒，未当作精确 sleep 时长；原始执行 envelope 保存于 wait-audit.json。',
    '未归档 Completion 门禁启用配置或完整门禁日志；没有发现可证明实际拦截的事件，coverage=unknown，events=[] 不能解释为拦截次数 0。',
    '独立探针、源码比较及回归发现日志为 collector 证据，仅支持需求验收；未作为被测运行时 CI、平台阶段或模型成本。',
    '各 stage 的参数与状态仅记录业务事实；不在收集阶段判断最短时长、等待是否合规、顺序门禁分或任何权重。'
]
out=dict(schema_version=4,run=inp['run'],messages=[dict(message_order=m['message_order'],sent_at=m['sent_at'],received_at=m['received_at'],responded_at=m['responded_at'],turn_ended_at=m['turn_ended_at'],evidence=[ev('evidences/messages.json','$['+str(i)+']','直接采用运行器的消息时点和真正 turn.completed 结束事件')]) for i,m in enumerate(messages)],deliveries=deliveries,stage_attempts=sorted(attempts,key=lambda a:(a['message_order'] or 0,a['submitted_at'] or a['result_observed_at'] or '',a['attempt_id'])),ab_cd_wait_traces=wait_traces,completion_interceptions=dict(coverage='unknown',events=[],reason='只有会话与消息归档，未找到门禁启用或覆盖整个 run 的 Completion 日志；不能由空事件推断零拦截。',evidence=[ev('evidences/trae/session-index.json','$.sessions, $.coverage','会话覆盖证明不等于 Completion 门禁日志覆盖')]),requirement_checks=checks,model_usage=usage,summary=summary,limitations=limitations)

target=pathlib.Path(inp['output_file'])
target.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(target),'messages':len(out['messages']),'deliveries':len(deliveries),'attempts':len(attempts),'requirement_checks':len(checks),'model_calls':len(usage),'waits':{w['stage']:len(w['waits']) for w in wait_traces},'summary':summary},ensure_ascii=False,indent=2))
