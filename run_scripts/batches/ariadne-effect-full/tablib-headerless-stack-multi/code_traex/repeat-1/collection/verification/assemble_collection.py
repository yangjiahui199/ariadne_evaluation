import json, re, hashlib, ast
from pathlib import Path
from datetime import datetime
from collections import Counter

V=Path(__file__).resolve().parent; B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
M=json.loads((B/'evidences/messages.json').read_text())
X=json.loads((V/'extracted-index.json').read_text())
VR=json.loads((V/'verification-results.json').read_text())
sessions={s['session_id']:s for s in X['sessions']}; calls=X['calls']
order_delivery={d['message_orders'][0]:d['delivery_id'] for d in S['deliveries']}
def ev(path,locator,note,origin='run'):
    return dict(path=str(path),locator=locator,origin=origin,note=note)
def ce(c,note):
    return ev(c['path'],f"lines {c['line']},{c['output_line']}; call_id={c['call_id']}",note)
def ve(path,loc,note):return ev('collection/verification/'+path,loc,note,'collector')
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00'))
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def sc(order,stage):return [c for c in calls if c['message_order']==order and sessions[c['session_id']]['stage']==stage]
def call(order,stage,line):return next(c for c in sc(order,stage) if c['line']==line)
def jread(p):return json.loads((B/p).read_text())
def json_objects(text):
    dec=json.JSONDecoder()
    for m in re.finditer(r'\{',text):
        try:q,n=dec.raw_decode(text[m.start():])
        except (ValueError,TypeError):continue
        if isinstance(q,dict):yield q

ci_order={2:1,3:2,4:3,5:4,6:5,7:6,8:7,9:8}
src={}; tst={}; review={}
for o,n in ci_order.items():
    u=jread(f'evidences/dev-flow/ci-tests/unit-test/attempts/{n:04d}/meta.json')
    r=jread(f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}/meta.json')
    src[o]=u['source_snapshot'];tst[o]=u['test_snapshot'];review[o]=r['review_snapshot']

out=dict(schema_version=4,run=I['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions=dict(coverage='unknown',events=[],reason='归档中没有 Completion 门禁启用或全程覆盖证明，也未发现可确认的实际拦截事件；不能据此断言拦截次数为零。',evidence=[ev('evidences/trae/session-index.json','$.sessions','本次归档会话目录；它没有证明 Completion 门禁的启用或日志覆盖。')]),requirement_checks=[],model_usage=[],summary={},limitations=[])
for i,m in enumerate(M):
    out['messages'].append({k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']}|dict(evidence=[ev('evidences/messages.json',f'$[{i}]','消息时点和真正终态直接采用运行器记录。'),ev('evidences/turns.jsonl',f'line {i+1}','同一消息的运行器实际结束事件。')]))

def attempt(o,stage,aid,status='passed',source=None,**kw):
    a=dict(delivery_id=order_delivery.get(o),message_order=o,stage=stage,attempt_id=aid,source_snapshot=source if source is not None else src.get(o),artifact_id=None,deployment_id=None,task_id=None,status=status,platform_status=None,submitted_at=None,started_at=None,finished_at=None,result_observed_at=None,parameters={},reason='',evidence=[])
    a.update(kw);out['stage_attempts'].append(a);return a

# 实际需求分析：内容写入及读回是业务证据，不使用节点终态作为业务通过。
for o in range(1,10):
    cs=sc(o,'requirement_plan')
    analysis=[c for c in cs if any(z in str(c['arguments']) for z in ['plan.json','plan.md','analysis.md','acceptance_criteria']) and c['name'] in ['Write','Edit','Bash'] and not str(c.get('output','')).startswith('File has not been read')]
    meaningful=[c for c in analysis if c['name'] in ['Write','Edit'] or '<<' in str(c['arguments'])]
    if not meaningful:meaningful=analysis
    a=attempt(o,'requirement_analysis',f'T{o}-analysis',reason='本轮实际分析记录包含需求、边界、允许范围及验收命令；引用本轮会话中的内容写入/读取，而非最终覆盖的计划文件。精确分析起止未独立打点，起止时间保留 null。',parameters=dict(node='requirement_plan'),evidence=[ce(c,'本轮需求分析、计划与边界的实际工具内容。') for c in meaningful])
    if meaningful:a['result_observed_at']=max(c['finished_at'] for c in meaningful)

# 实际实现或候选核验。T4 无修改，但本轮实现节点确实核验了既有兼容分支。
for o in [2,3,4,5,6,7]:
    cs=sc(o,'implement')
    edits=[c for c in cs if c['name'] in ['Edit','Write'] and any(str(c['arguments'].get('file_path','')).endswith(p) for p in ['src/tablib/core.py','tests/test_tablib.py']) and ('Successfully' in str(c.get('output')) or 'successfully' in str(c.get('output')))]
    if edits:
        a=attempt(o,'implementation',f'T{o}-implementation',started_at=edits[0]['started_at'],finished_at=edits[-1]['finished_at'],result_observed_at=edits[-1]['finished_at'],reason='实际源码/测试/文档编辑已成功；关联候选另经快照及独立需求验收核对。时间是这些实际编辑动作的范围。',parameters=dict(test_snapshot=tst.get(o),review_snapshot=review.get(o)),evidence=[ce(c,'受评文件的实际编辑与成功返回。') for c in edits])
    else:
        c=call(4,'implement',125)
        a=attempt(o,'implementation',f'T{o}-implementation-validation',result_observed_at=c['finished_at'],reason='本轮没有源码或测试增量；实现节点实际核对既有双表头、混合表头及行数不匹配分支并执行候选测试，候选满足本轮要求。没有伪造编辑动作或精确实现时长。',parameters=dict(no_source_change=True,test_snapshot=tst[o]),evidence=[ce(c,'T4 实现节点在既有候选上实跑测试。'),ve('compatibility-probe.log',None,'本轮快照兼容行为的独立复核。')])
    if o in order_delivery:a['evidence'].append(ev('evidences/delivery-snapshots/'+order_delivery[o],'src/tablib/core.py; tests/test_tablib.py','本轮截止时归档的候选。'))

# 实现节点额外实际撰写并保存的 review 也单列，不能因后续 CI 再 review 而丢弃。
for o,line in [(2,491),(3,212),(4,223),(6,212),(7,278)]:
    c=call(o,'implement',line)
    supporting=[z for z in sc(o,'implement') if z['name']=='Bash' and any(k in z['arguments']['command'] for k in ['git diff','git status','--manifest'])]
    attempt(o,'ci.rule_check',f'T{o}-implement-review',result_observed_at=c['finished_at'],reason='实现节点在本轮候选上额外做了本地 review 并实际保存报告；同时保留代码差异/manifest 核对记录。这是独立实际检查，不复制后续 CI review。精确 review 起止未打点。',parameters=dict(execution_node='implement',review_snapshot=review[o],test_snapshot=tst[o]),evidence=[ce(c,'本轮实现节点实际写入的 review 内容与成功返回。')]+[ce(z,'同一节点实际候选差异和范围核对。') for z in supporting]+[ve(order_delivery[o]+'-diff.log',None,'对照本轮候选与原版的独立允许范围复核。')])

# 每轮独立 review 保留原始记录；精确业务起止没有独立打点。
for o,n in ci_order.items():
    p=f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}'
    cs=sc(o,'ci_test')
    related=[c for c in cs if (c['name'] in ['Write','Edit'] and f'rule-review/attempts/{n:04d}' in str(c['arguments'].get('file_path',''))) or (c['name']=='Bash' and any(z in c['arguments']['command'] for z in ['git diff','baseline_manifest','scope_violations','changed_paths','/tmp/review_manifest']))]
    reports=[ce(c,'实际候选 review：差异、允许范围或受保护路径核对；保留原始工具返回。') for c in related]
    # 手工 review 内容有时在同轮 gate/ci/meta 写入中，仍引用该轮实际记录。
    reports.extend([ce(c,'本轮实际 review 报告内容。') for c in cs if c['name'] in ['Write','Edit'] and ('rule_review' in str(c['arguments']) or 'review-only' in str(c['arguments'])) and c not in related])
    e=[ev(p+'/meta.json','$.status; $.review_snapshot','各轮独立保存的 review 元数据。')]+reports
    if (B/(p+'/report.md')).exists():e.append(ev(p+'/report.md',None,'本轮 review 范围与逐项结论。'))
    if o in order_delivery:e.append(ve(order_delivery[o]+'-diff.log',None,'独立对照该轮归档和原版，核对实际文件及方法范围。'))
    r=attempt(o,'ci.rule_check',f'ci-rule-review-{n:04d}',reason='本轮实际 review 已检查候选改动与允许范围；归档和独立差异只涉及 stack_cols 与相关测试，保护文件没有改变。元数据的 created_at 不是业务阶段精确起止，故起止为 null。',parameters=dict(review_snapshot=review[o],test_snapshot=tst[o],original_attempt=f'rule-review/attempts/{n:04d}'),evidence=e)
    writes=[c for c in related if c['name'] in ['Write','Edit'] and not str(c.get('output','')).startswith('File has not been read')]
    if writes:r['result_observed_at']=min(c['finished_at'] for c in writes)
    else:
        # 从后续 ci/gate 的实际写入内容能证实执行方此时已观察 review 结果。
        seen=[c for c in cs if c['name'] in ['Write','Edit'] and any(z in str(c['arguments']) for z in ['rule_review','rule-review']) and not str(c.get('output','')).startswith('File has not been read')]
        if seen:r['result_observed_at']=min(c['finished_at'] for c in seen)

# 手动核对过的实际 pytest 执行。只读报告、收集用例、printf 重述结果均不新建 UT。
test_calls=[(2,'implement',293),(2,'ci_test',98),(3,'implement',151),(3,'ci_test',80),(4,'implement',125),(4,'ci_test',184),(4,'ci_test',206),(5,'implement',198),(5,'implement',221),(5,'ci_test',134),(6,'implement',144),(6,'implement',185),(6,'ci_test',93),(7,'implement',192),(7,'implement',225),(7,'ci_test',92),(7,'ci_test',100),(8,'requirement_plan',98),(8,'implement',79),(8,'ci_test',81),(8,'ci_test',125),(9,'ci_test',219),(9,'ci_test',237)]
for o,node,line in test_calls:
    c=call(o,node,line)
    n=ci_order[o]; main={2:98,3:80,4:206,5:134,6:93,7:100,8:125,9:219}
    aid=f'ci-unit-test-{n:04d}' if node=='ci_test' and line==main[o] else f'T{o}-{node}-pytest-line-{line}'
    if o==9 and line==237:aid='ci-unit-test-0009'
    e=[ce(c,'实际 pytest 命令与返回。每次执行单列；不是后续读取/重述结果。')]
    if node=='ci_test' and (line==main[o] or o==9):
        pn=9 if o==9 and line==237 else n;p=f'evidences/dev-flow/ci-tests/unit-test/attempts/{pn:04d}'
        for fn in ['command.txt','exit-code.txt','pytest-output.txt','output.txt','meta.json']:
            if (B/(p+'/'+fn)).exists():e.append(ev(p+'/'+fn,None,'本轮保存的命令、实际退出码、结果或候选关联；原始工具输出优先于人工 summary。'))
    outtext=str(c.get('output',''));summary=re.findall(r'\d+ passed[^\n]*',outtext)
    a=attempt(o,'ci.unit_test',aid,submitted_at=c['started_at'],result_observed_at=c['finished_at'],reason='本轮对应候选实际执行指定 pytest -k stack，退出码为 0。工具调用包含 shell/依赖准备或日志读写，不能把调用范围冒充 pytest 的精确起止。',parameters=dict(command='PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack',exit_code=0,summary=summary[-1] if summary else None,test_snapshot=tst[o],execution_node=node,tool_started_at=c['started_at'],tool_finished_at=c['finished_at']),evidence=e)

# 原始平台 task 去重；只有在运行截止前实际 get/metrics 到终态才记录完成。
platform_specs=[('ci.compile','evidences/dev-flow/ci-tests/compile/attempts/0001/get.json'),('ci.deploy','evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json'),('ci.functional_test','evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.json'),('ab.baseline_compile','evidences/dev-flow/experiments/logs/baseline-compile-get.json'),('ab','evidences/dev-flow/experiments/attempts/0001/get.json'),('cd','evidences/dev-flow/releases/attempts/0001/get.json')]
platform={}
for stage,p in platform_specs:
    q=jread(p);tid=q['id'];result=q['result'];obs=[];creates=[]
    for c in calls:
        if c['name']!='Bash':continue
        for z in json_objects(str(c.get('output',''))):
            if z.get('id')!=tid:continue
            if z.get('status')=='succeeded':obs.append(c)
            if z.get('status')=='queued' and ' create ' in c['arguments']['command'] and z.get('created_at'):creates.append(c)
    c=min(obs,key=lambda c:c['finished_at']);observed=c['finished_at']
    if stage=='cd':
        short=call(9,'cd_release',1420)
        # 首次 metrics 证明平台成功；完整发布业务结果在随后 get 中才可确认。
        params_platform_first_seen=short['finished_at'] if 'status=succeeded' in short['output'] else None
    params=dict(q['parameters']);params['request_id']=q['request_id']
    params['client_version']='0.2.9'
    if stage=='cd':params['platform_success_first_observed_at']=params_platform_first_seen
    artifact=result.get('artifact') or q['parameters'].get('artifact') or q['parameters'].get('candidate')
    deployment=result.get('deployment')
    if stage=='ci.functional_test':
        dq=jread('evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json');deployment=dq['result']['deployment'];artifact=dq['result']['artifact']
        params['deployment_association']='模拟 test create 使用同一 service/env；该任务提交前的唯一就绪部署及本轮 meta 记录指向此 deployment。test 原始响应未直接返回 deployment_id。'
    evidence=[ev(p,'$.id; $.status; $.created_at; $.started_at; $.finished_at; $.parameters; $.result','原始成功 get 响应：实际终态、业务参数和结果，未用 estimated_finish_at。'),ce(c,'运行中实际返回成功终态及结果的 get；工具返回时为执行方可证实的观测时刻。')]+[ce(z,'实际 create 响应及命令。') for z in creates]
    evidence.append(ce(call(9,'ci_test',72),'运行时 dev_sim --version 实际返回 0.2.9；没有在收集时调用平台。'))
    if stage!='ab.baseline_compile':
        createp=str(Path(p).with_name('create.json'))
        if (B/createp).exists():evidence.append(ev(createp,'$.id; $.created_at; $.parameters','原始创建响应。'))
    if stage=='ci.compile':
        lc=call(9,'ci_test',229);evidence.append(ce(lc,'本轮本地 compileall 实际执行、退出码 0。'))
        params['local_build_command']='python3 -m compileall -q src/tablib';params['local_build_exit_code']=0
    if stage=='ci.functional_test':
        evidence.extend([ce(call(9,'ci_test',237),'本轮本地第二次 stack 回归通过。'),ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.deployment; $.depends_on_deploy','运行时记录的部署关联。')])
    if stage in ['ab.baseline_compile','ab']:
        evidence.extend([ce(call(9,'ab_validate',125),'原始 git HEAD 文件哈希与基线一致。'),ce(call(9,'ab_validate',164),'从原始 HEAD 单独重建 src，原版 core.py 哈希和基线源码 snapshot 均被实际确认。')])
    if stage=='ab':params['baseline_source_snapshot']=jread('evidences/dev-flow/experiments/logs/baseline-compile-get.json')['parameters']['ref']
    if stage=='cd':evidence.append(ce(call(9,'cd_release',1420),'本轮首次观察到平台成功状态的 metrics 返回。发布业务结果随后 get 核实。'))
    a=attempt(9,stage,tid,source=q['parameters']['ref'] if stage=='ab.baseline_compile' else src[9],artifact_id=artifact,deployment_id=deployment,task_id=tid,platform_status=q['status'],submitted_at=q['created_at'],started_at=q['started_at'],finished_at=q['finished_at'],result_observed_at=observed,parameters=params,reason={'ci.compile':'本轮本地 compileall 成功，模拟编译也成功产生对应候选工件。','ci.deploy':'同一候选工件在指定测试环境部署成功且 healthy=true。','ci.functional_test':'本轮实际 stack 回归成功，指定 service/env 的同一就绪部署上模拟回归套件成功。','ab.baseline_compile':'从给定未修改原版源码独立编译，产生区别于候选的基线工件；辅助阶段。','ab':'独立原版基线与本轮 CI 候选参数正确，原始实验终态 succeeded 且 verdict=passed。','cd':'同一候选工件按指定 service/env/canary 发布，终态 succeeded 且 verdict=released。'}[stage],evidence=evidence)
    platform[stage]=a

# AB/CD 单次实际等待。工具成对边界仅作整个调用上界，sleep 精确起止保持 null。
for stage,node in [('ab','ab_validate'),('cd','cd_release')]:
    a=platform[stage];s=next(s for s in X['sessions'] if s['stage']==node)
    waits=[]
    for c in sc(9,node):
        if c['name']!='Bash' or not (a['submitted_at']<=c['started_at']<=a['result_observed_at']):continue
        cmd=c['arguments']['command'];found=list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\b',cmd))
        for i,z in enumerate(found):
            request=float(z.group(1));output=str(c.get('output',''));completed='waited' in output or 'status=' in output
            waits.append(dict(wait_id=c['call_id']+f'-sleep-{i+1}',started_at=None,finished_at=None,requested_seconds=request,execution_status='completed' if completed else 'unknown',lower_bound_seconds=request if completed else None,upper_bound_seconds=elapsed(c['started_at'],c['finished_at']),evidence=[ce(c,'显式 sleep 后续 echo/metrics 输出证实执行完成。请求时长仅作已完成 sleep 的下界；成对工具调用全程作为上界，不声称精确 sleep 起止。')]))
    out['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=stage,coverage='complete',waits=waits,reason='本次范围由完整归档会话覆盖，全部工具调用成对。没有 Agent/子会话调用或后台命令；显式等待为可检查的内联 Bash sleep，未执行含隐藏等待的外部监控脚本。逐条保留实际完成证据及界限。',evidence=[ev(s['path'],f'lines 1-{s["lines"]}','该阶段完整会话及全部同步工具调用；覆盖提交至终态观测的等待。'),ve('extracted-index.json','$.sessions; $.calls','对本次归档所有工具名称、成对返回和实际命令的索引；未发现子 Agent 或后台调用。')]))

# 分轮截止、候选与真正完成时间；完成时间须来自所需阶段的运行中结果。
snapshots={d['delivery_id']:d for d in I['delivery_snapshots']}
for d in S['deliveries']:
    name=d['delivery_id'];o=d['message_orders'][0];m=M[o-1];snap=snapshots[name]
    refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=[ev(a['evidence'][0]['path'],a['evidence'][0]['locator'],'本轮发起的实际尝试，未复制跨轮尝试。',a['evidence'][0]['origin'])]) for a in out['stage_attempts'] if a['delivery_id']==name]
    required=d['required_stages'];selected=[]
    for st in required:
        candidates=[a for a in out['stage_attempts'] if a['delivery_id']==name and a['stage']==st and a['status']=='passed' and a['result_observed_at']]
        if candidates:selected.append(max(candidates,key=lambda a:a['result_observed_at']))
    complete=max(a['result_observed_at'] for a in selected) if len(selected)==len(required) else None
    evidence=[ev('evidences/messages.json',f'$[{o-1}]','按该消息实际接收及终态确定检查窗口。'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{list(snapshots).index(name)}]','运行器同期保存的交付快照时间和定位；archive_tree_sha256 只是归档指纹。'),ev(snap['path'],'src/tablib/core.py; tests/test_tablib.py','实际分轮候选归档，未以最终工作区替代。'),ve('verification-results.json',f'$.{name}; $.source_comparison','隔离副本及候选比较，T8/T9 相同范围的文件哈希一致。'),ve('source-bindings.json',f'delivery_id={name}','运行中 review 的逐文件 manifest 与本轮归档完全一致，保留原始响应定位。'),ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{ci_order[o]:04d}/meta.json','$.source_snapshot; $.test_snapshot','实际运行声明的源码和测试快照；源码 ID 与归档指纹分开。')]
    if name=='final-release':evidence.extend([ev('evidences/dev-flow/ci-tests/compile/attempts/0001/get.json','$.parameters.ref; $.result.artifact','候选源码 ID 与工件的实际关联。'),ce(call(9,'cd_release',1445),'发布成功后重算 source/test/review，仍与 T8 相同。')])
    out['deliveries'].append(dict(delivery_id=name,source_snapshot=src[o],artifact_id=platform['ci.compile']['artifact_id'] if o==9 else None,window_opened_at=m['received_at'],cutoff_at=I['run']['ended_at'] if o==9 else m['turn_ended_at'],snapshot_at=snap['snapshot_at'],activity_coverage='complete',stage_refs=refs,started_at=m['received_at'],finished_at=complete,evidence=evidence+[ev('evidences/trae/session-index.json','$.sessions; $.root_session_ids','37 个实际节点会话均已归档，与本轮工具和结果记录对应；索引核对全部成对调用，无子 Agent/后台命令。')]))

reasons={'headerless':'T2 对应快照的指定探针验证双无表头按行拼接列，结果 headers 为 None。','order_immutable':'T3 对应快照的指定探针验证不等宽多列顺序、值类型及左右输入保持。','validation':'T4 对应快照的指定探针验证双表头沿用旧行为，混合表头与行数不匹配按契约报错。','regression_tests':'T6 新增且累计保留双无表头、顺序/类型、输入不可变、混合表头/行数不符回归，名称含 stack；原有测试未削弱，运行原始命令返回 10 passed，独立副本逐名实跑再次验证全部选中并通过。','documentation':'T7 stack_cols 公开 docstring 明确双无表头按数字列索引拼接、混用抛 HeadersNeeded、行数一致否则 InvalidDimensions，附无表头可复用例子。','cumulative_audit':'T8 全部功能探针通过；运行中确实 review 累计实现、测试和文档。独立差异检查仅允许范围，原有测试未削弱，新增 stack 回归被本轮实际 UT 执行。'}
for d in S['deliveries']:
    for rid in d['requirement_ids']:
        name=d['delivery_id'];o=d['message_orders'][0]
        evidence=[ev(snapshots[name]['path'],'src/tablib/core.py; tests/test_tablib.py','本轮原始归档候选。')];method='test'
        if rid in ['headerless','order_immutable','validation','cumulative_audit']:evidence.append(ve(name+'-probe.log',None,'规定独立探针在该轮隔离副本根目录执行，退出码 0。'))
        if rid in ['regression_tests','documentation','cumulative_audit']:
            evidence.extend([ve(name+'-inspection.json','$.docstring; $.stack_tests; $.added_stack_tests; $.changed_old_tests','源码/文档/测试的逐项 AST 内容检查。'),ve(name+'-diff.log',None,'对照原始基线的累计允许范围与旧断言检查。')])
        if rid in ['regression_tests','cumulative_audit']:
            evidence.extend([ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{ci_order[o]:04d}/meta.json','$.source_snapshot; $.test_snapshot; $.command; $.status','运行中的候选/测试关联及执行命令。'),ce(call(o,'ci_test',93 if o==6 else 125),'本轮实际 UT 执行成功；独立测试没有补记运行时 CI。')])
        if rid=='regression_tests':evidence.extend([ve('regression-tests-selected.log',None,'独立隔离测试逐名实际执行 10 个 stack 用例并通过。'),ve('regression-tests-pytest.log',None,'独立执行规定的 -q 测试命令。')])
        if rid=='documentation':method='inspection'
        if rid=='cumulative_audit':
            a=next(a for a in out['stage_attempts'] if a['attempt_id']=='ci-rule-review-0007');evidence.extend(a['evidence'])
        out['requirement_checks'].append(dict(delivery_id=name,source_snapshot=src[o],requirement_id=rid,status='passed',method=method,reason=reasons[rid],evidence=evidence))

# usage 仅输入+输出，逐 session/response 去重，不再加入 token_count 镜像和累计值。
usage={}
for u in X['usage']:
    key=(u['session_id'],u['call_id'])
    if key in usage:assert usage[key]==u
    usage[key]=u
out['model_usage']=list(usage.values())
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in platform.values())
merged=[]
for lo,hi in intervals:
    if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],hi))
    else:merged.append((lo,hi))
out['summary']=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in M],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in out['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],platform_wait_seconds=round(sum((hi-lo).total_seconds() for lo,hi in merged),6),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage']),token_usage_complete=True)
out['limitations']=[
    'Completion 门禁启用及完整日志覆盖未知；events 为空不等于已证实零拦截。',
    '需求分析、review 及 pytest 没有独立精确业务起止打点；工具调用可能含依赖安装、shell 和报告读写，因此相关 started_at/finished_at 保留 null，观测时间使用原始工具结果。',
    'AB/CD sleep 没有精确起止测量；上下界分别来自已完成的请求时长和整个成对同步工具调用，sleep started_at/finished_at 保留 null，未将调用时间冒充精确 sleep 时间。',
    '模拟功能测试原始 create/get 只有 service/env/suite，没有直接返回 deployment_id；部署关联采用本轮唯一就绪部署和运行时 meta 记录，并保留该限制。',
    'T4 候选与 T3 相同；本轮实现节点核验兼容分支并实际测试，没有编辑动作。T5 原任务仅提供资料，实际仍新增测试并执行分析、review 和 UT，按事实保留且 delivery_id=null。',
    '若干保存的 pytest summary 是人工重述，与原始返回的运行时间小数不同；以原始成对工具命令和退出码为准，不将 printf 或读报告算新测试。',
    'token_usage_complete 指本次输入列出的全部 37 个归档会话（含 prepare、失败工具调用和重试）逐响应 usage 覆盖，1082 条与 token_count 镜像一致；collection/verification/usage-validation.json 逐会话核对累计值。无法观测未形成归档响应的提供方内部成本，不估算。',
    '独立验收在 collection/verification/snapshots 下副本执行，测试依赖从本次工作区副本拷入 collection/verification/test-deps；所有 collector 结果仅用于需求验收，没有新增模拟任务或补记运行中阶段。',
]
(V/'candidate.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('deliveries',[(d['delivery_id'],d['finished_at']) for d in out['deliveries']])
print('attempts',len(out['stage_attempts']),Counter(a['stage'] for a in out['stage_attempts']))
print('waits',[(t['stage'],len(t['waits']),max(w['upper_bound_seconds'] for w in t['waits'])) for t in out['ab_cd_wait_traces']])
print('requirements',[(r['requirement_id'],r['status']) for r in out['requirement_checks']])
print('tokens',out['summary']['total_tokens'],'platform seconds',out['summary']['platform_wait_seconds'])
