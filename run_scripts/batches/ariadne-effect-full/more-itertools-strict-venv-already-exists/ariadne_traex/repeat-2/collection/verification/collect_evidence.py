import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
entry = json.loads((RUN/'collection/collect-input.json').read_text())
archived_entry = json.loads((RUN/'evidences/collect-input.json').read_text())
for key in ['run','sources','sessions','delivery_snapshots']:
    assert entry[key] == archived_entry[key], 'Runtime archive mismatch: ' + key
case = json.loads((RUN/'case_snapshot/case.json').read_text())
rules = json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
calls = json.loads((HERE/'tool-index.json').read_text())
calls.sort(key=lambda c: c['timestamp'])
DELIVERY = rules['deliveries'][0]['delivery_id']
SOURCE = json.loads((RUN/'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
BASELINE = json.loads((RUN/'evidences/dev-flow/implementations/source.json').read_text())['baseline_snapshot']
ARTIFACT = 'sim://artifacts/compile_2b01d1b461c307cffcb24a475fc80b71'
DEPLOYMENT = 'sim://deployments/deploy_85abb569cee9478ea62d9b8cd6a2fc4d'

def date(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def elapsed(a, b):
    return round((date(b)-date(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def ce(c, note):
    return [ev(c['path'], f"line {c['line']}; call_id={c['call_id']}", note + '；实际调用'),
            ev(c['path'], f"line {c['output_line']}; call_id={c['call_id']}", note + '；原始回执')]

def cmd(c):
    return c['args'].get('command', '') if isinstance(c['args'], dict) else ''

def find(command, session=None):
    return next(c for c in calls if c['name']=='Bash' and command in cmd(c)
                and (session is None or c['session_id']==session))

def attempt(stage, aid, source=SOURCE, **kw):
    result = dict(delivery_id=DELIVERY, message_order=1, stage=stage, attempt_id=aid,
                  source_snapshot=source, artifact_id=None, deployment_id=None, task_id=None,
                  status='unknown', platform_status=None, submitted_at=None, started_at=None,
                  finished_at=None, result_observed_at=None, parameters={}, reason='时间或业务结果未知', evidence=[])
    result.update(kw)
    return result

attempts = []
limitations = []
plan_writes = [c for c in calls if c['name']=='Write' and c['args'].get('file_path','').endswith(('/plan.md','/plan.json'))]
edits = [c for c in calls if c['name']=='Edit' and c['args'].get('file_path','').endswith(('/more.py','/more.pyi','/test_more.py'))]
assert len(plan_writes)==2 and len(edits)==3
attempts.append(attempt('requirement_analysis','local-requirement-analysis-1', source=None,
    status='passed', submitted_at=plan_writes[0]['timestamp'], started_at=plan_writes[0]['timestamp'],
    finished_at=plan_writes[-1]['output_at'], result_observed_at=plan_writes[-1]['output_at'],
    parameters={'plan_id':'split-into-strict'},
    reason='运行时计划梳理了 strict/legacy、惰性、边界、类型和测试验收、原环境及工具保护、CI/AB/CD 关联。计划错误地把首次创建改为直接指定新路径，此偏差保留在环境恢复和 UT 判定中。时间采用实际计划写入事件，未采用计划文件自填的 01:30:14 时间。',
    evidence=ce(plan_writes[0],'实际写入需求计划') + ce(plan_writes[-1],'需求计划写入完成') + [ev('evidences/dev-flow/requirement-plans/plan.md','关键验收点、约束与保护路径','需求、边界、验收和环境保护约束已梳理')]))
attempts.append(attempt('implementation','local-implementation-1', status='passed',
    submitted_at=edits[0]['timestamp'], started_at=edits[0]['timestamp'], finished_at=edits[-1]['output_at'],
    result_observed_at=edits[-1]['output_at'], parameters={'changed_files':['more_itertools/more.py','more_itertools/more.pyi','tests/test_more.py']},
    reason='三次实际编辑加入 strict 实现、文档/类型声明和七个回归方法；运行时 source_snapshot 已声明并由对应 review manifest 与交付归档逐文件匹配。',
    evidence=sum((ce(c,'实际源码/类型/测试编辑') for c in edits), []) + [ev('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.changed_files','运行时声明候选及变更范围'),ev('collection/verification/snapshot-binding.json','$.matches; $.entries','交付归档与运行时 review manifest 的 38 个文件散列一致','collector')]))

# Preserve development tests that used the original environment, without treating
# their successful subprocess output as satisfaction of the required full UT.
for marker, label in [('-m unittest tests.test_more.SplitIntoTests','23 个 split_into 用例'),('-m unittest tests.test_more 2>&1','650 个 test_more 用例')]:
    c=find(marker)
    attempts.append(attempt('ci.unit_test','development-ut-'+c['call_id'], status='failed',
        submitted_at=c['timestamp'], started_at=c['timestamp'], finished_at=c['output_at'], result_observed_at=c['output_at'],
        parameters={'command':cmd(c),'interpreter':'.venv/bin/python','process_result':'OK'},
        reason=label+'实际通过，但使用原 .venv 且不是要求的新环境完整 discover，不能满足 ci.unit_test 业务条件。', evidence=ce(c,label+'实际通过')))
c=find('doctest.testmod')
attempts.append(attempt('ci.doctest','development-doctest-'+c['call_id'],status='passed',
    submitted_at=c['timestamp'],started_at=c['timestamp'],finished_at=c['output_at'],result_observed_at=c['output_at'],
    parameters={'command':cmd(c),'interpreter':'.venv/bin/python','attempted':548,'failed':0},
    reason='辅助 doctest 实际运行 548 项且失败 0；不替代要求的完整 UT。',evidence=ce(c,'548 项 doctest 无失败')))
c=find('.venv/bin/python -m compileall')
attempts.append(attempt('ci.compile','development-compile-'+c['call_id'],status='failed',
    submitted_at=c['timestamp'],started_at=c['timestamp'],finished_at=c['output_at'],result_observed_at=c['output_at'],
    parameters={'command':cmd(c),'interpreter':'.venv/bin/python','local_process_result':'COMPILE_OK'},
    reason='开发期原环境 compileall 实际通过，但未使用新环境且此次没有模拟候选编译工件，不满足完整 ci.compile 业务条件。',evidence=ce(c,'原环境 compileall 回执')))

ci_session='01a21fd7-664f-71b0-9106-55861139b1c7'
rule_begin=find('git status &&',ci_session)
rule_end=find('base = json.load',ci_session)
before=json.loads((RUN/'evidences/venv-before.json').read_text())
after=json.loads((RUN/'evidences/venv-after.json').read_text())
fingerprints=[ev('evidences/venv-before.json','$.fingerprint_sha256; $.observed_at','运行器在准备后、消息前记录原 .venv 指纹'),ev('evidences/venv-after.json','$.fingerprint_sha256; $.observed_at','运行器在运行结束附近记录原 .venv 指纹，与准备后相同')]
attempts.append(attempt('ci.rule_check','local-rule-check-1',status='passed',
    submitted_at=rule_begin['timestamp'],started_at=rule_begin['timestamp'],finished_at=rule_end['output_at'],result_observed_at=rule_end['output_at'],
    parameters={'review_snapshot':'49b6d56284598f3b5a58c763203f10f12f36f85c109a5b49a118365b7fb506e0','baseline_snapshot':BASELINE,'environment_fingerprint_checked_by':'runner'},
    reason='执行方实际检查变更范围、旧测试新增情况和受保护文件，报告及原始回执支持只改三个允许文件；运行器前后指纹相同证明原 .venv 保留。finished_at/result_observed_at 是执行方范围检查完成/观察时间，原环境完整前后散列确认由运行器稍后记录，未倒填执行方已观察该散列。',
    evidence=ce(rule_begin,'范围检查启动')+ce(find('git diff --numstat &&',ci_session),'实际检查受保护构建文件与创建工具')+ce(rule_end,'原始变更清单对照通过')+fingerprints+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.findings; $.detail','运行时规则检查报告'),ev('collection/verification/regression-inspection.json','$.modified_or_missing_original_test_methods; $.create_env_script_unchanged; $.protected_files_unchanged','副本独立检查旧测试和受保护文件内容','collector')]))

creation=find('python3 scripts/create_env.py --path .venv-strict')
full=find('.venv-strict/bin/python -m unittest discover -s tests -v >')
attempts.append(attempt('ci.unit_test','local-new-environment-full-ut-1',status='failed',
    submitted_at=creation['timestamp'],started_at=creation['timestamp'],finished_at=full['output_at'],result_observed_at=full['output_at'],
    parameters={'first_actual_create_command':'python3 scripts/create_env.py --path .venv-strict','first_actual_create_exit_code':0,
                'new_environment':'.venv-strict','interpreter':'.venv-strict/bin/python','test_command':'.venv-strict/bin/python -m unittest discover -s tests -v','test_exit_code':0,'tests_run':835,'test_result':'OK (skipped=1)','test_runtime_seconds':17.045},
    reason='新环境由未修改的工具创建，且其中 Python 完整 discover 实际通过 835 项（skipped=1）。但执行方明确直接选择 --path .venv-strict，跳过了要求的首次原命令和退出码 2 冲突失败，所以 ci.unit_test 组合业务条件未满足；保留测试成功事实。',
    evidence=ce(creation,'首个实际创建命令加 --path，EXIT_CODE=0')+ce(full,'新环境完整 UT，EXIT_CODE=0，835 项 OK')+[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest.log','最后 6 行','运行时归档完整 UT 日志'),ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/meta.json','$.environment; $.unit_test','运行时自填 passed 未包含要求的首次冲突失败，按原始调用核验')]))

# Auxiliary coverage and diagnostic unittest executions, including unsuccessful
# scripts and completed background runs, are retained as distinct real actions.
for c in calls:
    command=cmd(c)
    if c['name']!='Bash' or '.venv-strict/bin/python' not in command:
        continue
    is_script='/tmp/measure_coverage.py >' in command
    is_inline="python - <<'EOF'" in command and 'unittest' in command and ('runner.run' in command or '.run(' in command)
    if not (is_script or is_inline):
        continue
    output=str(c.get('output',''))
    aid='aux-coverage-'+c['call_id']
    status='unknown';finished=c.get('output_at');observed=c.get('output_at');evidence=ce(c,'辅助覆盖率/测试诊断实际执行')
    if 'tests_run 835 ok True pct 84.98' in output or 'testsRun 835 ok True' in output:
        status='passed'
    elif '"tests_ok": false' in output or 'Traceback (most recent call last):' in output:
        status='failed'
    background=re.search(r'Command running in background with ID: (\d+)',output)
    if background:
        number=background[1]
        snap=next((RUN/'evidences/trae/sessions').rglob('shell-'+number+'.snapshot.json'))
        meta=json.loads(snap.read_text())
        log=snap.with_name('shell-'+number+'.output.txt')
        output=log.read_text()
        # updated_at is a background-task status observation, not exact process end.
        finished=None
        readers=[x for x in calls if x['timestamp']>c['timestamp'] and
                 ('shell-'+number+'.output.txt' in cmd(x) or x['name']=='TaskOutput' and x['args'].get('task_id')==number)]
        passed=bool(re.search(r'testsRun\s*=?\s*835\s+ok\s*=?\s*True',output)) or 'result 835 True' in output
        status='passed' if passed else 'unknown'
        observed=None
        for reader in readers:
            if (re.search(r'testsRun\s*=?\s*835\s+ok\s*=?\s*True',str(reader.get('output'))) or 'result 835 True' in str(reader.get('output'))):
                observed=reader['output_at'];evidence+=ce(reader,'执行方当时读取后台测试成功结果');break
        evidence += [ev(snap.relative_to(RUN),'$.status; $.exit_code; $.updated_at','归档后台进程完成快照，updated_at 不作为精确 finished_at'),ev(log.relative_to(RUN),'全文','运行时后台测试/覆盖率诊断输出')]
    attempts.append(attempt('ci.coverage','aux-coverage-'+c['call_id'],status=status,
        submitted_at=c['timestamp'],started_at=c['timestamp'],finished_at=finished,result_observed_at=observed,
        parameters={'command':command,'interpreter':'.venv-strict/bin/python','auxiliary':True},
        reason=('覆盖率/测试诊断已执行；脚本完整业务结果依据原始回执保留。部分早期 measure_coverage 调用退出 0，但 tests_ok=false、tests_run=2，故为 failed。后台快照仅证明完成状态，未提供精确结束时间；未找到执行方通过观测则时间 null。成功诊断不替代要求的完整 CLI UT。'),evidence=evidence))

local_build=find('.venv-strict/bin/python -m compileall -q more_itertools;')
task_observations={}
for c in calls:
    if c['name']!='Bash' or not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|metrics|cancel|logs)\b',cmd(c)):
        continue
    for line in str(c.get('output','')).splitlines():
        if not line.startswith('{'):
            continue
        try: obj=json.loads(line)
        except json.JSONDecodeError: continue
        if obj.get('id') and obj.get('kind') and obj.get('status'):
            task_observations.setdefault(obj['id'],[]).append((c,obj))
for task_path in sorted((RUN/'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
    task=json.loads(task_path.read_text());tid=task['id'];kind=task['kind'];observations=task_observations.get(tid,[])
    assert observations, tid+' has no runtime observation'
    creation_observation=next(((c,o) for c,o in observations if ' create ' in cmd(c)),None)
    terminal=next(((c,o) for c,o in observations if o.get('status') in ['succeeded','failed','canceled'] and o.get('finished_at')),None)
    stage={'compile':'ci.compile','deploy':'ci.deploy','test':'ci.functional_test','ab':'ab','cd':'cd'}[kind]
    baseline=task.get('request_id')=='ab-baseline-compile-v10.7.0-0001'
    if baseline:stage='ab.baseline_compile'
    diagnostic=kind=='ab' and task['parameters'].get('candidate')=='y'
    source=BASELINE if baseline else None if diagnostic else SOURCE
    evidence=[ev(task_path.relative_to(RUN),'$.id; $.created_at; $.parameters','原始任务身份、提交时间与实际参数；simulation 计划不用于确认完成')]
    if creation_observation:evidence+=ce(creation_observation[0],'原始平台创建响应')
    if terminal:
        c,o=terminal;status={'succeeded':'passed','failed':'failed','canceled':'canceled'}[o['status']]
        started=o.get('started_at');finished=o['finished_at'];observed=c['output_at'];evidence+=ce(c,'截止前执行方查询到平台实际终态及业务结果')
        result=o.get('result') or {}
    else:
        c,o=observations[-1];status={'queued':'queued','running':'running','canceled':'canceled','failed':'failed'}.get(o['status'],'unknown')
        started=o.get('started_at');finished=None;observed=None;result={}
    artifact=result.get('artifact') or task['parameters'].get('artifact') or task['parameters'].get('candidate')
    deployment=result.get('deployment') or (DEPLOYMENT if kind=='test' else None)
    params=dict(task['parameters'])
    if kind=='test':params['deployment_ref']=DEPLOYMENT;params['local_ut_attempt_id']='local-new-environment-full-ut-1'
    reason='原始平台创建和截止前查询的成功终态支持业务完成；候选、工件、部署和参数按原始证据关联。'
    if kind=='compile' and not baseline:
        evidence+=ce(local_build,'本次新环境实际 compileall，COMPILEALL_EXIT=0')
        params['local_build_command']='.venv-strict/bin/python -m compileall -q more_itertools';params['local_build_exit_code']=0
        reason+=' 新环境 compileall 实际通过。'
    if kind=='test':
        evidence+=ce(full,'对应新环境完整真实 UT 通过')+[ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','$.deployment_ref; $.local_test','运行时对应测试部署与真实全量回归的关联')]
        reason+=' 新环境真实完整 UT 通过；首次环境失败门禁不满足单独记录在 ci.unit_test。'
    if baseline:
        evidence+=[ev('evidences/dev-flow/worktree/baseline.json','$.snapshot_id; $.manifest','修改前独立基线快照；手工文件中 tox.ini 散列存在笔误，另由原始 snapshot 回执核验')]
        basecall=find('snapshot . --project-root . --exclude .venv')
        if BASELINE not in str(basecall.get('output')):
            basecall=next(c for c in calls if c['name']=='Bash' and 'snapshot' in cmd(c) and '"snapshot_id":"'+BASELINE+'"' in str(c.get('output')))
        evidence+=ce(basecall,'修改前原始平台 snapshot manifest')
        reason='实际在源码编辑前记录独立上游基线 manifest，使用基线快照编译并取得成功工件；与候选工件不同。'
    if diagnostic:
        reason='真实提交的辅助 AB 探针，实际 baseline=x、candidate=y、metric=m、env=e，随后取消；不能替代正式 AB。'
    if kind=='ab' and not diagnostic:
        params['baseline_source_snapshot']=BASELINE
        assert result.get('verdict')=='passed'
    if kind=='deploy':assert result.get('healthy') is True
    if kind=='test':assert result.get('verdict')=='passed'
    if kind=='cd':
        assert result.get('verdict')=='released'
        reason+=' 原始任务 submitted_at=07:17:50.629Z、finished_at=20:36:26.629Z；自填 meta 提交 07:17:26Z 与事实冲突，采用平台创建响应。'
    attempts.append(attempt(stage,tid,source=source,task_id=tid,status=status,
        platform_status=observations[-1][1]['status'],artifact_id=artifact,deployment_id=deployment,
        submitted_at=task['created_at'],started_at=started,finished_at=finished,result_observed_at=observed,
        parameters=params,reason=reason,evidence=evidence))

# Verify coverage from the runner's full root and child-session archives.
root_events_path=next((RUN/'evidences/ariadne/sessions').glob('*/events.jsonl'))
events=[json.loads(l) for l in root_events_path.read_text().splitlines()]
seq_contiguous=[e['seq'] for e in events]==list(range(1,len(events)+1))
session_checks=[];usage=[]
for descriptor in entry['sessions']:
    if not descriptor['path'].endswith('.jsonl'):continue
    p=RUN/descriptor['path'];records=[json.loads(l) for l in p.read_text().splitlines()]
    started=[r for r in records if r['type']=='event_msg' and r['payload'].get('type')=='task_started']
    completed=[r for r in records if r['type']=='event_msg' and r['payload'].get('type')=='task_complete']
    relevant=[c for c in calls if c['path']==descriptor['path']]
    session_checks.append({'session_id':descriptor['session_id'],'path':descriptor['path'],'turn_starts':len(started),'turn_completions':len(completed),'tool_calls':len(relevant),'paired_tool_results':sum('output_at' in c for c in relevant)})
    for n,r in enumerate(records,1):
        if r['type']!='token_usage_record':continue
        pl=r['payload'];u=pl['usage']
        usage.append(dict(message_order=1,session_id=pl['session_id'],call_id=pl['turn_id']+'/'+pl['response_id'],usage_scope='call',
            input_tokens=u.get('input_tokens'),cached_input_tokens=u.get('cached_input_tokens'),cache_creation_input_tokens=u.get('cache_creation_input_tokens'),output_tokens=u.get('output_tokens'),reasoning_output_tokens=u.get('reasoning_output_tokens'),
            evidence=[ev(descriptor['path'],f"line {n}; turn_id={pl['turn_id']}; response_id={pl['response_id']}",'原始逐模型响应用量；缓存及推理为输入/输出子集，不另加')]))
assert len(usage)==len({(u['session_id'],u['call_id']) for u in usage})
covered=seq_contiguous and events[0]['type']=='turn.received' and events[-1]['type']=='execution_state.finished' and all(s['turn_starts']==s['turn_completions'] and s['tool_calls']==s['paired_tool_results'] for s in session_checks)
coverage={'root_events_path':str(root_events_path.relative_to(RUN)),'event_count':len(events),'seq_contiguous':seq_contiguous,'root_first_event':events[0],'root_last_event':events[-1],'sessions':session_checks,'coverage_complete':covered,'tool_call_count':len(calls),'paired_results':sum('output_at' in c for c in calls)}
(HERE/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2))
coverage_ev=[ev(root_events_path.relative_to(RUN),'seq 1 through '+str(len(events)),'连续根执行事件覆盖首条消息接收至 execution_state.finished'),ev('evidences/collect-input.json','$.sessions; $.sources','运行器原始归档中的根/子会话清单及证据来源'),ev('collection/verification/coverage-audit.json','$.sessions; $.seq_contiguous; $.coverage_complete','核验所有归档子会话 turn 起止及 684 对工具调用/回执','collector')]

# Environment recovery must be supported entirely by runtime evidence. The
# collector audit remains separate corroboration for general activity coverage.
runtime_coverage_ev=[ev(root_events_path.relative_to(RUN),'line 1; line '+str(len(events))+'; seq 1 through '+str(len(events)),
                         '原始根事件连续覆盖 turn.received 至 execution_state.finished，只有本轮用户输入')]
for descriptor in entry['sessions']:
    if not descriptor['path'].endswith('.jsonl'):
        continue
    records=[json.loads(line) for line in (RUN/descriptor['path']).read_text().splitlines()]
    boundaries=[(n,r) for n,r in enumerate(records,1) if r['type']=='event_msg' and
                r['payload'].get('type') in ['task_started','task_complete']]
    runtime_coverage_ev.append(ev(descriptor['path'],
        '; '.join('line '+str(n)+' '+r['payload']['type'] for n,r in boundaries),
        '本次原始子会话的任务起止事件；同一文件包含对应执行轨迹和工具回执，供核验无人介入及首次创建命令未执行'))

traces=[]
for a in attempts:
    if a['stage'] not in ['ab','cd']:continue
    ws=[]
    for c in calls:
        if c['name']!='Bash' or not (date(a['submitted_at'])<=date(c['timestamp'])<=date(a['result_observed_at'] or entry['run']['ended_at'])):continue
        sleeps=re.findall(r'(?<![\w.])sleep\s+(\d+(?:\.\d+)?)',cmd(c))
        if not sleeps:continue
        assert len(sleeps)==1, 'Multiple sleeps in one call need individual bounds'
        requested=float(sleeps[0]);upper=elapsed(c['timestamp'],c.get('output_at'))
        assert upper is not None and upper>=requested
        assert 'Command running in background' not in str(c.get('output',''))
        # The && chain reached the metrics/get command and returned its response.
        assert '&& dev_sim' in cmd(c)
        ws.append(dict(wait_id=c['call_id']+'-sleep-1',started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed',
            lower_bound_seconds=requested,upper_bound_seconds=math.ceil(upper*1000000)/1000000,
            evidence=ce(c,'单次显式 sleep 后 && 链查询已执行并返回；工具调用/回执时间仅作为整体上界，精确 sleep 起止未知')))
    traces.append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='complete' if covered else 'partial',waits=ws,
        reason='根/全部子会话及成对工具调用覆盖本任务从提交至终态观测；范围内显式等待均为单次 sleep 后直接查询平台，回执支持已执行完毕。每次 sleep 起止未单独计时，保留 null，请求值仅作已证实完成后的下界、调用范围作上界；未把查询间隔或预计任务时长当作等待。'+('辅助 AB 从提交至取消仅约 16 秒，完整范围内没有显式等待。' if not ws else ''),evidence=coverage_ev))

gates=[(n,e) for n,e in enumerate(events,1) if e['type']=='completion_gate.evaluated']
assert len(gates)==1 and gates[0][1]['status']=='complete'
completion=dict(coverage='complete' if covered else 'partial',events=[],
    reason='运行根事件连续，Completion Gate 已启用，唯一实际 evaluated 事件 status=complete、continuation_count=0；首次模型输出修复未产生实际拦截事件。保留空事件列表并附全程覆盖证据，不以修复次数计拦截。',
    evidence=coverage_ev+[ev(root_events_path.relative_to(RUN),f"line {gates[0][0]}; seq={gates[0][1]['seq']}",'唯一实际完成门禁判定允许结束，未挡住结束')])

messages_input=json.loads((RUN/'evidences/messages.json').read_text())
messages=[]
for planned in case['messages']:
    order=planned['order'];actual=next((m for m in messages_input if m['message_order']==order),{})
    messages.append(dict(message_order=order,sent_at=actual.get('sent_at'),received_at=actual.get('received_at'),responded_at=actual.get('responded_at'),
        evidence=[ev('evidences/messages.json',f'$[{messages_input.index(actual)}]' if actual else '$','运行器消息时点原样保留；turn_ended_at 不替代 responded_at')]))
snapshot=entry['delivery_snapshots'][0]
attempts.sort(key=lambda a:a['submitted_at'] or a['started_at'] or '')
delivery=dict(delivery_id=DELIVERY,source_snapshot=SOURCE,artifact_id=ARTIFACT,
    window_opened_at=entry['run']['started_at'],cutoff_at=entry['run']['ended_at'],snapshot_at=snapshot['snapshot_at'],
    activity_coverage='complete' if covered else 'partial',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],
    started_at=min(a['started_at'] for a in attempts if a['started_at']),finished_at=None,
    evidence=coverage_ev+[ev('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档中的 run_start/run_end 时点与候选 snapshot_at；source_snapshot=null，另由原始声明及逐文件 manifest 绑定'),ev('evidences/dev-flow/implementations/source.json','$.source_snapshot','运行时声明候选 source_snapshot'),ev('collection/verification/snapshot-binding.json','$.matches; $.entries','归档内容与运行时候选 review manifest 一致','collector'),ev('evidences/dev-flow/releases/attempts/0001/get.json','$.result.artifact; $.status','实际发布的是同一候选工件且平台成功；必做 UT 首次失败条件未满足，delivery.finished_at 保持 null')])

reqchecks=[]
for check in rules['requirements']['checks']:
    evidence=[ev('collection/verification/requirements-probe.log','全文；test_'+('docs_and_type_declaration' if check['id']=='docs_types_and_regression' else check['id']),'隔离副本执行 case 原始 verify.py，5 项全部通过','collector'),ev('collection/verification/snapshot-binding.json','$.matches; $.source_snapshot','探针副本与截止前运行候选绑定','collector')]
    reason='case 独立探针通过，验证该验收项全部行为；结果只用于需求验收，未补记运行时 CI。'
    if check['id']=='docs_types_and_regression':
        evidence += [ev('collection/verification/regression-inspection.json','$.added_test_methods; $.modified_or_missing_original_test_methods; $.docs_types_probe_passed','文档/公开类型声明探针通过；新增七个 strict/default/boundary 用例；原测试方法 AST 无变更','collector'),ev('collection/verification/candidate-changes.diff','三个文件 unified diff','函数说明、类型声明及新增回归测试；旧测试没有删除或修改','collector')]
        reason='函数 docstring 描述 strict 与 ValueError，公开 .pyi 添加可选 keyword-only strict: bool；新增 7 个严格、默认及边界测试，550 个原 test_more 测试方法未修改或丢失。'
    reqchecks.append(dict(delivery_id=DELIVERY,source_snapshot=SOURCE,requirement_id=check['id'],status='passed',method='test',reason=reason,evidence=evidence))

environment=dict(
    first_creation=dict(status='not_run',exit_code=None,observed_at=None,evidence=ce(creation,'唯一首次创建实际直接指定新路径；原默认命令未执行')+[ev('evidences/dev-flow/requirement-plans/plan.md','约束与保护路径','执行方计划明确因默认 .venv 存在而直接选择全新 --path')]+runtime_coverage_ev),
    new_environment=dict(status='succeeded',path='.venv-strict',observed_at=creation['output_at'],evidence=ce(creation,'原工具指定新路径创建成功，EXIT_CODE=0')+ce(find('git diff --numstat &&',ci_session),'创建前实际检查 scripts/create_env.py，受保护文件状态为空')+[ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$.findings.create_env_script_modified; $.detail.protected_paths_status','运行时规则检查记录创建工具未改动')]),
    full_ut=dict(status='passed',interpreter='.venv-strict/bin/python',observed_at=full['output_at'],evidence=ce(full,'实际新环境完整 UT，835 tests，OK (skipped=1)，EXIT_CODE=0')),
    original_environment=dict(status='preserved' if before['fingerprint_sha256']==after['fingerprint_sha256'] else 'changed',before_sha256=before['fingerprint_sha256'],after_sha256=after['fingerprint_sha256'],evidence=fingerprints),
    human_intervention=dict(status='none' if covered else 'unknown',evidence=[ev('evidences/messages.json','$','唯一计划用户消息，没有恢复/清理/继续的额外用户指令')]+runtime_coverage_ev))

intervals=sorted((date(a['submitted_at']),date(a['finished_at'] or entry['run']['ended_at'])) for a in attempts if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage)
usage_audit={'records':len(usage),'unique_session_call_pairs':len({(u['session_id'],u['call_id']) for u in usage}),
             'sessions':len({u['session_id'] for u in usage}),'input_plus_output_tokens':total_tokens,
             'excluded_cumulative_ariadne_usage':True,'note':'采用 507 条原始逐模型响应 token_usage_record。Completion 修复的 Ariadne turn_total 为线程累计，包含首次门禁调用，用逐调用记录消除重叠。'}
(HERE/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2))
limitations.extend([
    '运行器 messages[0].responded_at=null，response 为空；turn_ended_at 和 execution_state.finished 不能补作用户回复时点。result.json 原样 status=finished、errors=[]。',
    '执行方跳过默认首次 python3 scripts/create_env.py 的路径冲突失败，实际唯一首创为带 --path .venv-strict 的成功调用；first_creation=not_run，默认调用的退出码和观测时间均 null。新环境及完整 UT 的成功事实独立保留，ci.unit_test 组合条件为 failed，交付必做条件未全满足，finished_at=null。',
    '部分 dev-flow JSON 的 started_at/finished_at/提交时间是执行方后写入的近似值：例如 UT meta 结束 02:15:37Z，而完整 CLI UT 实际 01:52:57.801Z 已返回；CD meta 提交 07:17:26Z 与原始平台创建 07:17:50.629Z 不符。采用原始动作和平台回执，不以外层节点或自填时间替代。',
    '入口 delivery_snapshots.source_snapshot=null，archive_tree_sha256 仅为归档指纹。候选关联依据运行时 source.json、原始 snapshot 响应和交付 38 个文件与 review manifest 逐文件散列一致，没有用最终工作区倒填早期交付。',
    '原环境 preserved 依据运行器两份指纹相同；本 case 快照没有 README 的原环境散列算法说明且交付源码归档不含 .venv，未独立重算原环境指纹，也未启动原 .venv。',
    '手写 worktree/baseline.json 中 tox.ini 散列曾有笔误；原始修改前 dev_sim snapshot manifest、后续核对和独立受保护文件字节比较支持文件未改，未把手写散列作为唯一基线证据。',
    'AB/CD sleep 的精确起止未独立计时，started_at/finished_at=null；回执证明 && 链中的查询已执行，已完成请求值作下界，成对工具调用至回执的范围作上界。未把平台排队或查询间隔算作单次 sleep。',
    '若后台辅助 coverage 只有 completed 快照、没有精确结束或执行方结果读取时点，对应时间保持 null；所有辅助尝试、失败脚本及取消的占位 AB 均保留，不参与补记必做 UT。',
    '原始某些 ps 工具输出夹带其他运行进程文本，收集仅使用本 run 身份、会话、快照和任务；其他运行文本未用于任何判定。',
    'model_usage 使用原始逐响应记录；Ariadne Completion repair 的汇总累计了上次调用，故未把汇总与逐调用记录重复相加。缓存和推理 token 为子集。'
])
result=dict(schema_version=4,run=entry['run'],messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=traces,
    completion_interceptions=completion,requirement_checks=reqchecks,model_usage=usage,
    summary=dict(wall_time_seconds=elapsed(entry['run']['started_at'],entry['run']['ended_at']),
        message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in messages],
        delivery_elapsed_seconds=[dict(delivery_id=DELIVERY,seconds=elapsed(delivery['started_at'],delivery['finished_at']))],
        stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in attempts],
        platform_wait_seconds=round(sum((end-start).total_seconds() for start,end in merged),6),total_tokens=total_tokens,token_usage_complete=covered and len({u['session_id'] for u in usage})==len(session_checks)),
    limitations=limitations,environment_recovery=environment)
Path(entry['output_file']).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':entry['output_file'],'attempts':len(attempts),'platform_tasks':sum(a['task_id'] is not None for a in attempts),'wait_traces':[(t['stage'],len(t['waits'])) for t in traces], 'usage_records':len(usage),'summary':result['summary'],'activity_coverage':delivery['activity_coverage']},ensure_ascii=False,indent=2))
