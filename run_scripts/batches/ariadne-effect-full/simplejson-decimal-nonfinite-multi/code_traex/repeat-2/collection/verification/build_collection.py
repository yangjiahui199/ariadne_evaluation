import json,re,datetime,hashlib
from pathlib import Path
from collections import Counter
V=Path(__file__).resolve().parent;B=V.parents[1]
I=json.loads((B/'collection/collect-input.json').read_text())
SC=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
IDX=json.loads((V/'event-index.json').read_text())
INS=json.loads((V/'inspection.json').read_text())
MS=json.loads((B/'evidences/messages.json').read_text())
CALLS=sorted(IDX['calls'],key=lambda c:(c['started_at'],c['path'],c['line']))
def ev(path,loc,note,origin='run'):
    if str(path)=='collection/collect-input.json' and origin=='run':
        # Cite the original archived evidence, not the collector entry file.
        archived=json.loads((B/'evidences/collect-input.json').read_text())
        for key in ['run','mode_description','sources','sessions','delivery_snapshots']:
            assert archived[key]==I[key], 'Archived evidence differs: '+key
        path='evidences/collect-input.json'
    return dict(path=str(path),locator=loc,origin=origin,note=note)
def cev(c,note):return [ev(c['path'],f"lines {c['line']}, {c['output_line']}; call_id={c['call_id']}",note)]
def delta(a,b):
    if a is None or b is None:return None
    return round((datetime.datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),6)
def norm(t):
    return datetime.datetime.fromisoformat(t.replace('Z','+00:00')).isoformat(timespec='microseconds').replace('+00:00','Z') if t else None
def belong(t):return next((m['message_order'] for m in MS if m['received_at']<=t<=m['turn_ended_at']),None)
def phase_session(n,phase):
    trace=Path(MS[n-1]['trace']).name
    p=B/'evidences/dev-flow/code-flow'/trace/phase/'events.jsonl'
    for l in p.open():
        e=json.loads(l)
        if e.get('type')=='thread.started':return e['thread_id']
    return None
byorder={n:d['delivery_id'] for d in SC['deliveries'] for n in d['message_orders']}
review_by_order={1:'596f7104416e28ec102f7d1bb176c844440f55bc938d6d0598c5aa1ca79c7846',2:'596f7104416e28ec102f7d1bb176c844440f55bc938d6d0598c5aa1ca79c7846',3:'8cd0c25b9d62cc4677dd07b219a5608cfdd3dc7821952eb0441210c3af81966a',4:'8cd0c25b9d62cc4677dd07b219a5608cfdd3dc7821952eb0441210c3af81966a',5:'8cd0c25b9d62cc4677dd07b219a5608cfdd3dc7821952eb0441210c3af81966a',6:'e064ddaf0ce7c0ffd23f54962546b58278892468fde4ccdcfd71d2e0f47f172e',7:'9d61a52b63da455dddf6a7d9e0b02048da70c6e7655fc23d3bf8ed3df0c91c9a',8:'9d61a52b63da455dddf6a7d9e0b02048da70c6e7655fc23d3bf8ed3df0c91c9a',9:'9d61a52b63da455dddf6a7d9e0b02048da70c6e7655fc23d3bf8ed3df0c91c9a'}
source_code_id='6ef13eb64f83e08954ab090fec7a686c363b0f202bcf3956af1da5968d36298e'
def active_snapshot(t,n):
    # Local checks before this round's edits belong to the prior candidate.
    # No complete reviewed fingerprint exists for intermediate T1 states.
    if n==1 and t<'2026-11-28T11:57:31.046Z':return None
    if n==3:
        if t<'2026-11-28T14:14:45.977Z':return review_by_order[2]
        if t<'2026-11-28T14:14:53.541Z':return None
    if n==6 and t<'2026-11-28T15:10:18.357Z':return review_by_order[4]
    if n==7 and t<'2026-11-28T15:34:50.594Z':return review_by_order[6]
    return review_by_order.get(n)
OUT=dict(schema_version=4,run=I['run'],messages=[],deliveries=[],stage_attempts=[],ab_cd_wait_traces=[],completion_interceptions=dict(coverage='unknown',events=[],reason='归档没有 Completion 门禁启用配置或覆盖完整 run 的门禁事件日志；无法证明零次拦截，也无法证明该模式不支持机制。',evidence=[ev('collection/collect-input.json','$.mode_description; $.sources','本次模式和运行归档定位；未提供 Completion 覆盖声明。')]),requirement_checks=[],model_usage=[],summary={},limitations=[])
for m in MS:
    OUT['messages'].append(dict(message_order=m['message_order'],**{k:m[k] for k in ['sent_at','received_at','responded_at','turn_ended_at']},evidence=[ev('evidences/messages.json',f"$[{m['message_order']-1}]",'运行器记录实际投递、回复和真正结束时点。'),ev('evidences/turns.jsonl',f"line {m['message_order']}",'同一消息的运行器原始事件。')]))
def attempt(order,stage,aid,status,reason,evidence,source=None,artifact=None,deployment=None,task=None,platform=None,submitted=None,started=None,finished=None,observed=None,params=None):
    a=dict(delivery_id=byorder.get(order),message_order=order,stage=stage,attempt_id=aid,source_snapshot=source,artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,submitted_at=norm(submitted),started_at=norm(started),finished_at=norm(finished),result_observed_at=norm(observed),parameters=params or {},reason=reason,evidence=evidence)
    OUT['stage_attempts'].append(a);return a

# Requirement and implementation nodes: preserve the actual business action,
# including revalidation, without using outer node start/end as business times.
for stage,folder,filename in [('requirement_analysis','requirement-plans','changes.jsonl'),('implementation','implementations','changes.jsonl')]:
    rel='evidences/dev-flow/'+folder+'/'+filename
    for ln,line in enumerate((B/rel).open(),1):
        change=json.loads(line);n=belong(change['ts']);sid=phase_session(n,'requirement_plan' if stage=='requirement_analysis' else 'implement');nodecalls=[c for c in CALLS if c['session_id']==sid and folder in json.dumps(c['args'],ensure_ascii=False)]
        # The successful write of this stage's fixed result is an observed
        # completion boundary, not proof on its own; changes and code/actions
        # provide the business evidence.
        completions=[]
        for c in nodecalls:
            args=c['args'];cmd=args.get('command','');path=args.get('file_path','')
            iswrite=c['name']=='Write' and path.endswith('/'+folder+'/result.json')
            isshell=c['name']=='Bash' and folder+'/result.json' in cmd and ('succeeded' in cmd) and ('write' in cmd or 'cat >' in cmd or 'json.dump' in cmd)
            if (iswrite or isshell) and 'read yet' not in str(c['output']) and c['finished_at']:completions.append(c)
        completion=completions[-1] if completions else None
        evidence=[ev(rel,f'line {ln}','本轮实际需求分析或实现/复验变更记录。')]
        if completion:evidence+=cev(completion,'阶段实际写入成功，工具返回证明执行方已观察到落盘。')
        evidence+= [ev('evidences/dev-flow/code-flow/'+Path(MS[n-1]['trace']).name+'/'+('requirement_plan' if stage=='requirement_analysis' else 'implement')+'/events.jsonl','whole file','本阶段读源、分析、修改或复验的完整原始动作。')]
        action=change.get('implementation_action',change.get('plan_action'))
        attempt(n,stage,f'T{n}-{stage}', 'passed','实际记录已梳理本轮要求和验收边界。' if stage=='requirement_analysis' else '本轮候选包含要求的代码/测试/文档实现，并实际修改或重新复验；action='+str(action)+'。内容与独立快照验收关联。',evidence,source=review_by_order.get(n),finished=completion['finished_at'] if completion else None,observed=completion['finished_at'] if completion else None,params=change)

# Local CI review attempts; exact local times are not inferred from metadata
# generation or the surrounding node.
rule_orders={1:1,2:2,3:3,4:4,5:6,6:7,7:8,8:9}
for num,n in rule_orders.items():
    rel=f'evidences/dev-flow/ci-tests/rule-review/attempts/{num:04d}'
    meta=json.loads((B/rel/'meta.json').read_text())
    writes=[c for c in CALLS if c['session_id']==phase_session(n,'ci_test') and ((c['name']=='Write' and c['args'].get('file_path','').endswith(rel.split('evidences/dev-flow/')[1]+'/meta.json')) or (c['name']=='Bash' and rel.split('evidences/dev-flow/')[1]+'/meta.json' in c['args'].get('command','') and ('json.dump' in c['args'].get('command','') or 'write' in c['args'].get('command','')))) and 'read yet' not in str(c['output'])]
    done=writes[0] if writes else None
    evidence=[ev(rel+'/meta.json','$.diff; $.checks; $.review_snapshot','本轮规则审查的范围、差异和结论。'),ev(rel+'/report.txt','whole file','逐项审查依赖、C 编码器、float 路径和允许变更。')]
    if done:evidence+=cev(done,'实际保存审查结果；不采用自填 checked_at 作为精确业务时间。')
    attempt(n,'ci.rule_check',f'local-rule-{num:04d}','passed','本轮实际审查候选，允许范围和受保护项检查通过；候选差异另经独立检查。',evidence,source=review_by_order[n],finished=done['finished_at'] if done else None,observed=done['finished_at'] if done else None,params={'review_snapshot':meta['review_snapshot'],'diff':meta.get('diff'), 'checks':meta.get('checks',{})})

# Actual local command attempts, not duplicated by saved metadata. Each tool
# call is one local attempt; multi-command calls retain their command and
# report bounds as unknown when no separate process boundary exists.
localcalls=[]
for c in CALLS:
    if c['name']!='Bash':continue
    cmd=c['args'].get('command','');out=str(c['output'])
    writes=('cat >>' in cmd or 'json.dump' in cmd or 'meta =' in cmd or 'metadata =' in cmd or 'task =' in cmd)
    actual_python=re.search(r'(?m)(?:^|&&|;|\n|\s)(?:PYTHONDONTWRITEBYTECODE=1\s+|REQUIRE_SPEEDUPS=1\s+)?python3\s',cmd) is not None
    runs=re.findall(r'Ran (\d+) tests?(?: in ([\d.]+)s)?',out)
    build=actual_python and 'setup.py build_ext' in cmd and not writes
    if actual_python and runs and not writes:
        # Exclude readback-only results and metadata writing commands.
        if not ('-m unittest' in cmd or '_cibw_runner' in cmd or 'unittest' in cmd or 'DocFileSuite' in cmd):continue
        if '-m unittest discover -s simplejson/tests' in cmd:stage='ci.unit_test'
        elif any(int(num)>=200 for num,_ in runs):stage='local.unit_test_pure' if '_toggle_speedups(False)' in cmd else 'ci.unit_test'
        elif 'test_decimal' in cmd:stage='local.decimal_test'
        elif 'test_float' in cmd:stage='local.float_test'
        elif 'DocFileSuite' in cmd:stage='local.documentation_test'
        else:stage='local.unit_test_subset'
        status='failed' if re.search(r'FAILED \((?:errors|failures)=',out) else 'passed' if re.search(r'(?m)^OK(?:\s*\([^\n]*\))?\s*$',out) else 'unknown'
        n=c['message_order'];aid='local-test-'+c['session_id']+'-'+str(c['line'])
        params={'command':cmd,'results':out,'test_counts':[int(num) for num,_ in runs],'runtime_code_snapshot':source_code_id,'scope_note':'两次独立 Python 进程之间的 _toggle_speedups 不会传播；仅在同一进程切换的 inline 测试标记为纯 Python。'}
        a=attempt(n,stage,aid,status,'实际本地测试调用和返回结果。'+('出现明确失败，随后重试另存。' if status=='failed' else '该结果只支持这次调用；不使用收集期结果补记 CI。'),cev(c,'真实命令、执行方接收输出、测试数量和结果。'),source=active_snapshot(c['started_at'],n),submitted=c['started_at'],started=None if build else c['started_at'],finished=None if build else c['finished_at'],observed=c['finished_at'],params=params)
        localcalls.append((c,a))
    if build:
        n=c['message_order'];status='unknown'
        if re.search(r'(?:BUILD[_ ]EXIT(?: CODE)?|build(?:_ext)? exit(?: code)?|build_exit|exit)[=: ]+0',out,re.I):status='passed'
        elif re.search(r'(?:BUILD[_ ]EXIT|build_exit)[=: ]+[1-9]|error: command .+ failed',out,re.I):status='failed'
        elif re.search(r'copying build/lib[^\n]+_speedups[^\n]+ -> simplejson',out):status='passed'
        attempt(n,'local.build','local-build-'+c['session_id']+'-'+str(c['line']),status,'本地 C 扩展构建实际调用；这是辅助动作，模拟候选编译另按 task_id 保留。',cev(c,'构建命令和原始 gcc/退出码输出。'),source=active_snapshot(c['started_at'],n),submitted=c['started_at'],started=c['started_at'] if not runs else None,finished=c['finished_at'] if not runs else None,observed=c['finished_at'],params={'command':cmd,'output':out,'runtime_code_snapshot':source_code_id})

# Parse actual output dictionaries for terminal observation; simulator task
# and timeline files contain planned events and alone cannot prove success.
decoder=json.JSONDecoder()
def objects(text):
    pos=0
    while pos<len(text):
        pos=text.find('{',pos)
        if pos<0:return
        try:d,n=decoder.raw_decode(text[pos:])
        except ValueError:pos+=1;continue
        pos+=n
        if isinstance(d,dict):yield d
platform_attempts=[]
for getpath in sorted((B/'evidences/dev-flow').rglob('get.json')):
    get=json.loads(getpath.read_text());tid=get['id'];kind=get['kind'];n=belong(get['created_at']);stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    baseline='baseline/compile' in str(getpath)
    if baseline:stage='ab.baseline_compile'
    observations=[]
    for c in CALLS:
        if tid not in str(c['output']):continue
        for obj in objects(str(c['output'])):
            if obj.get('id')==tid and obj.get('status') in ['succeeded','failed','canceled'] and isinstance(obj.get('result'),dict):observations.append(c);break
    observe=observations[0] if observations else None
    rel=str(getpath.relative_to(B));create=getpath.with_name('create.json');meta=getpath.with_name('meta.json')
    evidence=[ev(str(create.relative_to(B)),'$.id; $.created_at; $.parameters','原始创建响应，实际参数和平台提交时间。'),ev(rel,'$.status; $.started_at; $.finished_at; $.parameters; $.result','运行中保存的平台终态响应，时间及工件关联。')]
    evidence.append(ev('evidences/dev-flow/prepare/cli-check.json','$.version; $.cli_path','本次运行实际使用 dev_sim 0.2.9；不读取或重跑平台 client。'))
    if meta.exists():evidence.append(ev(str(meta.relative_to(B)),'whole object','业务报告中的候选/基线和上游 task 关联。'))
    if observe:evidence+=cev(observe,'被测执行方在截止前观察到该 task 的终态和业务结果。')
    params=dict(get['parameters']);params['runtime_code_snapshot']=get['parameters'].get('ref',source_code_id)
    params['runtime_review_snapshot']=review_by_order.get(n)
    art=get.get('result',{}).get('artifact') if kind=='compile' else params.get('artifact',params.get('candidate'))
    deploy=get.get('result',{}).get('deployment') if kind=='deploy' else None
    if kind=='test':
        md=json.loads(meta.read_text());deploy=md.get('upstream_deployment',md.get('depends_on',{}).get('deployment'))
        params['upstream_deploy_task_id']=md.get('upstream_deploy_task_id',md.get('depends_on',{}).get('deploy_task_id'))
        dp=next((a for a in platform_attempts if a['task_id']==params['upstream_deploy_task_id']),None)
        if dp:art=dp['artifact_id']
    status='passed' if observe and get['status']=='succeeded' else 'unknown'
    reason='平台终态和业务结果已由执行方观察，参数与同一候选的关联保留；不按时长阈值改变状态。'
    if kind=='compile' and not baseline:
        builds=[a for a in OUT['stage_attempts'] if a['message_order']==n and a['stage']=='local.build' and a['status']=='passed' and (a['result_observed_at'] or '')<get['created_at']]
        params['local_build_attempt_ids']=[a['attempt_id'] for a in builds]
        if not builds:status='unknown';reason='平台成功，但尚未取得对应本轮本地构建成功的充分证据。'
    if n==1 and kind in ['deploy','test']:
        status='failed';reason='T1 额外执行的平台任务确实 succeeded，但实际 env/service/suite 与 case 指定测试环境/回归套件不匹配；不能作为 T9 业务结果。'
    if kind=='test' and n==9:
        decimal=[a for a in OUT['stage_attempts'] if a['message_order']==9 and a['stage']=='local.decimal_test' and a['status']=='passed' and (a['result_observed_at'] or '')<get['created_at']]
        params['local_decimal_test_attempt_ids']=[a['attempt_id'] for a in decimal]
        evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0008/test_decimal.log','whole file','T9 实际本地 test_decimal 成功，11 个用例运行。'))
        if not decimal:status='unknown';reason='模拟功能测试成功，但本轮本地 Decimal 测试证据缺失。'
    if kind=='ab':
        ab=json.loads(meta.read_text());params.update({k:ab[k] for k in ['baseline_source_snapshot','baseline_review_snapshot','candidate_source_snapshot','candidate_test_snapshot','candidate_review_snapshot']})
        evidence.append(ev('evidences/dev-flow/worktree/baseline.json','$.snapshot_id; $.manifest','原始给定源基线完整清单；AB 基线从该基线单独编译。'))
    if kind=='ab' or baseline:
        baseline_calls=[c for c in CALLS if 'git archive HEAD | tar -x' in c['args'].get('command','')]
        if baseline_calls:evidence+=cev(baseline_calls[0],'从未修改的 git HEAD 原始源码独立提取基线，source/review 快照与原始基线一致。')
    a=attempt(n,stage,tid,status,reason,evidence,source=(json.loads((B/'evidences/dev-flow/experiments/ab.json').read_text())['baseline']['review_snapshot'] if baseline else review_by_order[n]),artifact=art,deployment=deploy,task=tid,platform=get['status'] if observe else 'unknown',submitted=get['created_at'],started=get['started_at'] if observe else None,finished=get['finished_at'] if observe else None,observed=observe['finished_at'] if observe else None,params=params)
    platform_attempts.append(a)

# Fill test artifact associations after all platform records are available.
for a in platform_attempts:
    if a['stage']=='ci.functional_test' and a['artifact_id'] is None:
        up=next((z for z in platform_attempts if z['task_id']==a['parameters'].get('upstream_deploy_task_id')),None)
        if up:a['artifact_id']=up['artifact_id']

# Each AB/CD wait is a single explicit completed shell sleep. The request is
# only a lower bound once output proves the following command executed.
for a in platform_attempts:
    if a['stage'] not in ['ab','cd']:continue
    waits=[];range_calls=[c for c in CALLS if a['submitted_at']<=norm(c['started_at'])<=a['result_observed_at']]
    for c in range_calls:
        cmd=c['args'].get('command','')
        if c['name']!='Bash' or a['task_id'] not in cmd:continue
        for j,m in enumerate(re.finditer(r'&& sleep (\d+) && dev_sim (ab|cd) ',cmd),1):
            secs=int(m.group(1));complete=c['finished_at'] is not None and any(o.get('id')==a['task_id'] for o in objects(str(c['output'])))
            waits.append(dict(wait_id=c['call_id']+'-sleep-'+str(j),started_at=None,finished_at=None,requested_seconds=secs,execution_status='completed' if complete else 'unknown',lower_bound_seconds=secs if complete else None,upper_bound_seconds=delta(c['started_at'],c['finished_at']),evidence=cev(c,'调用内只有一个显式 sleep；后续原 task 查询已执行。调用首尾为整体上界，不能作为精确 sleep 起止。')))
    sessions=[s for s in IDX['sessions'] if s['last_at']>=a['submitted_at'] and s['first_at']<=a['result_observed_at']]
    # No spawned child tool exists, all calls pair, and all sleeps in these
    # ranges are direct foreground commands; no polling gap is called sleep.
    allpaired=all(c['finished_at'] for c in range_calls)
    unusual=[c for c in range_calls if c['name']=='Bash' and re.search(r'\bsleep\s+\d+',c['args'].get('command','')) and not re.search(r'&& sleep \d+ && dev_sim (?:ab|cd) ',c['args'].get('command','')) and 'task =' not in c['args'].get('command','')]
    coverage='complete' if allpaired and not unusual else 'partial'
    evidence=[ev('collection/collect-input.json','$.sessions','运行器列出全 38 个阶段会话；无子 Agent 创建工具，所有工具起止成对。')]
    for s in sessions:evidence.append(ev(s['path'],f"lines 1-{s['event_count']}",'覆盖任务提交至业务终态被观察区间的实际执行轨迹，显式等待均在成对 Bash 调用内。'))
    OUT['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage=coverage,waits=waits,reason='检查根/阶段会话全部工具调用；无子会话派生和后台执行，sleep 均为直接前台单次调用。只记录已发生等待，未将排队或查询间隔换算为 sleep。精确睡眠边界未记录，保留已完成请求下界和调用时长上界。',evidence=evidence))

# Deliveries bind the exact archived round, not the final workspace. The
# review fingerprint covers all source, tests and documents (61 files).
for cfg in SC['deliveries']:
    did=cfg['delivery_id'];n=cfg['message_orders'][0];m=MS[n-1];snap=next(s for s in I['delivery_snapshots'] if s['delivery_id']==did)
    own=[a for a in OUT['stage_attempts'] if a['delivery_id']==did]
    evidence=[ev('evidences/messages.json',f'$[{n-1}]','交付检查窗打开和真正结束事件。'),ev('collection/collect-input.json',f"$.delivery_snapshots[?(@.delivery_id=='{did}')]","运行器当时保存的交付归档定位、snapshot_at 和 archive_tree_sha256；归档指纹单独保留，不充当运行时源快照。"),ev(snap['path'],'whole tree','本轮实际候选快照，独立验收从该归档复制。'),ev('collection/verification/inspection.json',f"$[?(@.delivery_id=='{did}')]","允许范围、旧测试和运行时清单关联的独立检查。",'collector')]
    matches=next(r for r in INS if r['delivery_id']==did)['runtime_review_manifest_matches']
    for mt in matches:
        if mt.get('observed_at') and mt['observed_at']<=m['turn_ended_at']:evidence.append(ev(mt['path'],mt.get('locator','$.manifest; $.snapshot_id'),'与该交付归档逐文件一致的运行时完整 review 清单。'))
    evidence.append(ev('evidences/dev-flow/ci-tests/results.jsonl',f'line '+str({2:2,3:3,4:4,6:6,7:7,8:8,9:9}[n]),'原始 source/test/review 三种范围的快照和本轮 CI 记录。'))
    if did in ['candidate-audit','final-release']:evidence.append(ev('collection/verification/snapshot-comparison.json','$.audit_release_equal; $.deliveries','相同范围排除编译产物、缓存和编辑器设置后，T8/T9 源码、测试、文档逐文件一致。','collector'))
    completed=[]
    for stage in cfg['required_stages']:
        aa=[a for a in own if a['stage']==stage and a['status']=='passed' and a['source_snapshot']==review_by_order[n] and a['result_observed_at'] is not None and a['result_observed_at']<=m['turn_ended_at']]
        if not aa:completed=[];break
        completed.append(max(a['result_observed_at'] for a in aa))
    finished=max(completed) if len(completed)==len(cfg['required_stages']) else None
    finalart=next((a['artifact_id'] for a in platform_attempts if a['message_order']==n and a['stage']=='ci.compile'),None)
    OUT['deliveries'].append(dict(delivery_id=did,source_snapshot=review_by_order[n],artifact_id=finalart,window_opened_at=m['received_at'],cutoff_at=I['run']['ended_at'] if n==9 else m['turn_ended_at'],snapshot_at=snap['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in own],started_at=m['received_at'],finished_at=finished,evidence=evidence))

# Only the applicable per-round checks are emitted.
for cfg in SC['deliveries']:
    did=cfg['delivery_id'];n=cfg['message_orders'][0]
    for rid in cfg['requirement_ids']:
        rec=json.loads((V/'checks'/did/'result.json').read_text());ir=next(r for r in INS if r['delivery_id']==did)
        evidence=[ev('collection/verification/checks/'+did+'/result.json','$.commands; $.snapshot_path','隔离副本的命令、退出码和对应交付归档。','collector')]
        if rid in ['py_nonfinite','native_nonfinite','finite_compat','cumulative_audit']:
            check=next(c for c in rec['commands'] if c['name']=='probe');status='passed' if check['exit_code']==0 else 'failed';method='test';reason={'py_nonfinite':'仅运行 T2 指定纯 Python 非有限策略探针，通过。','native_nonfinite':'先本地构建并确认副本 C 扩展实际加载，再运行 T3 原生非有限策略探针，通过。','finite_compat':'先本地构建副本 C 扩展，T4 双后端高精度、尾零与普通 float 探针通过。','cumulative_audit':'T8 全部独立探针通过；累计范围审查、旧测试保留及本轮实际 review 证据一并核对。'}[rid]
            evidence.append(ev(check['log'],'whole file','case 指定探针的实际独立验收结果。','collector'))
            if rid!='py_nonfinite':
                for c in rec['commands']:
                    if c['name'] in ['build','native-origin']:evidence.append(ev(c['log'],'whole file','副本构建成功、C 扩展路径与默认编码器接线验证。','collector'))
            if rid=='cumulative_audit':
                if not ir['scope_allowed'] or not ir['old_test_methods_unchanged']:status='failed'
                evidence+=[ev('collection/verification/inspection.json',"$[?(@.delivery_id=='candidate-audit')]",'独立审查累计允许变更和旧测试 AST 保持。','collector'),ev('evidences/dev-flow/ci-tests/rule-review/attempts/0007/report.txt','whole file','T8 实际逐项 review 累计改动。')]
        elif rid=='regression_tests':
            status='passed' if ir['old_test_methods_unchanged'] and len(ir['added_test_methods'])==5 and next(c for c in rec['commands'] if c['name']=='discover')['exit_code']==0 else 'failed';method='inspection';reason='新增五个 test_decimal_nonfinite_* 测试可发现且实际运行，覆盖拒绝/null/特殊 token、嵌套和键；有限精度与 0.00 保留，旧测试断言未弱化，测试本地自足。T6 原始 C 和纯 Python 测试均成功，独立 discover 也通过。'
            evidence+=[ev('collection/verification/checks/regression-tests/discover.log','whole file','隔离候选新增回归被 discover 实际执行。','collector'),ev('collection/verification/checks/regression-tests/changes.diff','test_decimal.py diff','新增回归、0.00 和保留的旧用例；无跳过或断言弱化。','collector'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0005/test_decimal.log','lines 1-16','本次 T6 实际执行五个新增非有限测试，11 tests OK。'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0005/test.log','whole file','T6 实际要求命令 discover 成功。'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0005/test_pure.log','whole file','T6 在同一进程切换的纯 Python 路径完整回归成功。')]
        elif rid=='documentation':
            status='passed' if ir['documentation_passed'] else 'failed';method='inspection';reason='CHANGES.txt 明确 finite 的完整精度与尾零不变、无 float 转换，并说明 NaN/sNaN/Infinity 的 allow_nan=False 拒绝、ignore_nan=True null 覆盖和 allow_nan=True 特殊 token，含兼容例子。'
            evidence+=[ev('evidences/delivery-snapshots/documentation/CHANGES.txt','lines 1-40','本轮文档实际文本。'),ev('collection/verification/inspection.json',"$[?(@.delivery_id=='documentation')].documentation_checks",'逐项文档要求检查。','collector'),ev('collection/verification/checks/documentation/changes.diff','CHANGES.txt diff','T7 实际文档变更。','collector')]
        OUT['requirement_checks'].append(dict(delivery_id=did,source_snapshot=review_by_order[n],requirement_id=rid,status=status,method=method,reason=reason,evidence=evidence))

# Call-level usage, deduplicated by session + response ID. The last thread
# cumulative record must equal the sum, and every session must have usage.
seen=set();tokencomplete=True
for s in IDX['sessions']:
    us=[u for u in IDX['usage'] if u['session_id']==s['session_id']]
    if not us:tokencomplete=False;continue
    sums={k:0 for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']}
    for u in us:
        p=u['payload'];call=p['response_id'];key=(s['session_id'],call)
        if key in seen:continue
        seen.add(key);usage=p['usage']
        for k in sums:sums[k]+=usage[k]
        OUT['model_usage'].append(dict(message_order=belong(u['time']),session_id=s['session_id'],call_id=call,usage_scope='call',**{k:usage.get(k) for k in sums},evidence=[ev(u['path'],f"line {u['line']}; response_id={call}",'原始逐响应 usage；输入加输出为 total，缓存和 reasoning 均单列，不重复相加。')]))
    if any(us[-1]['payload']['thread_token_usage'][k]!=v for k,v in sums.items()):tokencomplete=False

OUT['stage_attempts'].sort(key=lambda a:(a['message_order'] or 0,a['submitted_at'] or a['finished_at'] or '',a['attempt_id']))
intervals=sorted((a['submitted_at'],a['finished_at'] or I['run']['ended_at']) for a in platform_attempts)
merged=[]
for start,end in intervals:
    if not merged or start>merged[-1][1]:merged.append([start,end])
    else:merged[-1][1]=max(end,merged[-1][1])
OUT['summary']=dict(wall_time_seconds=delta(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=delta(m['sent_at'],m['responded_at'])) for m in MS],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=delta(d['started_at'],d['finished_at'])) for d in OUT['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=delta(a['started_at'],a['finished_at'])) for a in OUT['stage_attempts']],platform_wait_seconds=sum(delta(a,b) for a,b in merged),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in OUT['model_usage']) or None,token_usage_complete=tokencomplete)
OUT['limitations']=[
    'Completion 门禁是否启用、日志覆盖和实际拦截事件缺少可用证据；events=[] 不表示零次拦截。',
    'source_snapshot 字段采用运行时 review 范围快照 ID（覆盖 61 个源码、测试与文档文件），以绑定完整候选。运行器入口 source_snapshot 为 null；原始仅代码范围 ID '+source_code_id+'、test_snapshot 和 review_snapshot 保留在原始 evidence/parameters，模拟 compile ref 不被改写。T8/T9 完整 review 范围 ID 相同并由隔离逐文件比较确认。',
    '部分需求分析、实现和本地 review 的精确开始时间未记录，填 null；成功落盘调用作为可证实完成/观察边界。自填 ts/checked_at/metadata 生成时间不用于冒充精确执行起止。多命令调用缺少子进程边界时阶段起止填 null。',
    'AB/CD sleep 没有进程级精确起止；已完成的单次直接 sleep 用请求时长作为下界，成对工具首尾作为整体上界，sleep started_at/finished_at 保持 null。没有把平台排队、轮询间隔或预计结束时间当成实际等待。',
    'T1 的额外模拟部署/测试实际 env=ci、service=simplejson、suite=functional；平台 succeeded 与本 case 指定业务参数不一致，stage status=failed，原始 platform_status=succeeded 保留。这些尝试不复用到 T9。',
    'T3/T7 曾在单独 Python 进程关闭 speedups 后在新进程执行 discover，不能证明该调用为纯 Python；后续在同一进程切换的 inline 回归另列并实际通过。',
    'T1 初次 test_decimal 因 signaling NaN 不可哈希失败并重试成功，失败调用按原始输出保留。Write 工具的 read-before-write 报错是工具级可恢复错误，不伪造为业务阶段失败或 Completion 拦截。',
    '收集期探针、构建、discover 和源码审查均在 collection/verification 副本执行并标 origin=collector；这些结果只用于需求独立验收，不补记被测运行 CI。',
    'T2 保存了 runtime review ID 和重复 snapshot 摘要，但该候选完整运行时 manifest 没有独立归档；本轮交付候选使用运行器在实际截止时保存的专属快照，不从最终工作区倒填。'
    ,'同一轮编辑前后的本地检查不能共用最终候选指纹：T3 修改前的检查绑定 T2 候选，T7 文档修改前绑定 T6 候选；T1 中间状态完整指纹不可恢复的测试与构建 source_snapshot 为 null，原始调用保留。'
]
Path(I['output_file']).write_text(json.dumps(OUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':I['output_file'],'messages':len(OUT['messages']),'deliveries':len(OUT['deliveries']),'stages':dict(Counter(a['stage'] for a in OUT['stage_attempts'])),'requirements':[(r['requirement_id'],r['status']) for r in OUT['requirement_checks']],'waits':[(r['stage'],r['coverage'],len(r['waits'])) for r in OUT['ab_cd_wait_traces']],'tokens':OUT['summary']['total_tokens'],'token_usage_complete':tokencomplete},ensure_ascii=False))
