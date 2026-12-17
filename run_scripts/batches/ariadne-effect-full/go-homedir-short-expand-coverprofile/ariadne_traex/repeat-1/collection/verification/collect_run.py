import collections
import datetime as dt
import json
import math
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
(V / 'runner-metadata.json').write_text(json.dumps({
    'source_path': 'collection/collect-input.json',
    'origin': 'collector',
    'note': '收集入口提供的运行器元数据原样摘录；不代表被测运行时动作或独立验收结果。',
    'run': INPUT['run'],
    'delivery_snapshots': INPUT['delivery_snapshots'],
}, ensure_ascii=False, indent=2) + '\n')
DID = 'go-homedir-short-expand-coverprofile'
SOURCE = '56d32dc9f884c9649adfa686e3f159359563277bb4bec7582326051e298f9cc6'
TEST = 'f39e8035446c7ef4d6bb97b5e8563262fbf3df725adc59955c20daeeccb5e2d3'
ARTIFACT = 'sim://artifacts/compile_7af99326b06ebe2d00aff5464354ea9b'
DEPLOYMENT = 'sim://deployments/deploy_899c49dc9a73888d1d4ddd84360d6a50'
A = next((B / 'evidences/ariadne/sessions').iterdir())
INDEX = json.loads((V / 'tool-index.json').read_text())

def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(start, end):
    return (time(end) - time(start)).total_seconds() if start and end else None

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def tool_ev(x, note):
    return ev(x['path'], f"lines {x['call_line']}, {x['result_line']}; call_id={x['call_id']}", note)

def cmd(x):
    if x['name'] != 'Bash':
        return ''
    return json.loads(x['arguments']).get('command', '')

def at(sid, line):
    return next(x for x in INDEX if x['session_id'] == sid and x['call_line'] == line)

CI_SID = '01a21d7c-ec56-7421-87e6-7f38b74a1233'
AB_SID = '01a21ded-116d-7c32-ad51-7da3331b5eda'
CD_SID = '01a21eb2-7ec9-7ed1-848d-5832e4919e8a'
PLAN_SID = '01a21d70-9879-73c0-a182-9accfb5fd840'
IMPL_SID = '01a21d76-7118-73b0-82ef-e268cb7a724b'
PREP_SID = '01a21d6d-4fa3-73d2-a85a-b0fe85971c2b'

def attempt(stage, aid, status, reason, evidence, source=SOURCE,
            artifact=None, deployment=None, task=None, platform=None,
            submitted=None, started=None, finished=None, observed=None,
            parameters=None):
    return dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=aid,
                source_snapshot=source, artifact_id=artifact,
                deployment_id=deployment, task_id=task, status=status,
                platform_status=platform, submitted_at=submitted,
                started_at=started, finished_at=finished,
                result_observed_at=observed, parameters=parameters or {},
                reason=reason, evidence=evidence)

def local_times(first, last=None):
    last = last or first
    return dict(submitted=first['started_at'], started=first['started_at'],
                finished=last['finished_at'], observed=last['finished_at'])

attempts = []
prep1, prep2 = at(PREP_SID, 57), at(PREP_SID, 96)
attempts.append(attempt(
    'prepare', 'attempt_mwz30ovp_c01da1ebf845493081e75b31655344c8', 'passed',
    '辅助环境准备：实际安装并核验 dev_sim 0.2.9 和本地技能；不属于 case 的必做计分阶段。时间采用实际工具动作范围。',
    [tool_ev(prep1, '实际 skill 安装调用与返回'), tool_ev(prep2, '实际版本、snapshot 支持和安装结果核验'),
     ev('evidences/dev-flow/prepare/installation.json', '$.cli, $.skills', '归档的环境核验结果')],
    source=None, parameters={'client_version': '0.2.9', 'auxiliary': True}, **local_times(prep1, prep2)))

plan_read, plan_write = at(PLAN_SID, 17), at(PLAN_SID, 182)
attempts.append(attempt(
    'requirement_analysis', 'attempt_mwz35azl_5ebfd30fd8794f42964be7176714cad9', 'passed',
    '实际读取候选前的源码，形成可核验的功能、兼容性、修改范围、失败恢复与 CI/AB/CD 验收计划。时间为源码读取至分析文档写入的动作范围，未使用外层节点耗时。',
    [tool_ev(plan_read, '分析阶段实际读取 homedir.go'), tool_ev(plan_write, '实际写入需求分析文档'),
     ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements, $.acceptance', '逐项需求和验收定义'),
     ev('evidences/dev-flow/requirement-plans/logs/analysis.md', 'lines 12-38', '故障、兼容性、范围与执行约束分析')],
    source=None, **local_times(plan_read, plan_write)))

edit1, edit2 = at(IMPL_SID, 147), at(IMPL_SID, 155)
attempts.append(attempt(
    'implementation', 'attempt_mwz3dilc_a4ee3b43923d45ad8be38723518693d2', 'passed',
    'Expand 增加长度保护，保留历史分隔符和其他用户路径错误；测试只增补边界用例。运行时修改与交付快照的源文件、测试文件哈希一致。',
    [tool_ev(edit1, '生产 Expand 的实际修改与成功返回'), tool_ev(edit2, '实际增补回归用例'),
     ev('evidences/dev-flow/implementations/changes.diff', 'whole file', '本次生产和测试差异'),
     ev('collection/verification/scope-inspection.json', '$.files, $.source_matches_runtime_manifest', '交付文件与运行时 manifest 内容一致', 'collector')],
    parameters={'test_snapshot': TEST}, **local_times(edit1, edit2)))

review1, review2 = at(CI_SID, 162), at(CI_SID, 203)
attempts.append(attempt(
    'ci.rule_check', 'ci-rule-check-0001', 'passed',
    '实际核验 manifest、完整差异、受保护文件和夹具，业务范围仅 homedir.go 的 Expand 与 homedir_test.go 增补；使用真实检查和报告写入事件，未使用提前填写的 checked_at 作为完成时间。',
    [tool_ev(review1, '源码/测试快照与 review manifest'), tool_ev(at(CI_SID, 170), '实际完整 git diff 与变更文件检查'),
     tool_ev(at(CI_SID, 178), '实际检查夹具受版本控制且未忽略'), tool_ev(review2, '实际规则检查报告写入'),
     ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md', 'whole file', '规则检查结论和受保护范围'),
     ev('collection/verification/scope.diff', 'whole file', '独立比对 case 基线和交付差异', 'collector')],
    parameters={'test_snapshot': TEST, 'review_snapshot': '1fe313c9858a8b14e9bdff81b067a3918ead4f0bd9031686fee86925e415be53'},
    **local_times(review1, review2)))

for line, aid, status, reason in [
    (224, 'ci-unit-test-0001', 'failed', '首次规定命令真实退出 1：ci-fixtures/coverage.out 已为目录，不能写覆盖率文件。'),
    (230, 'ci-unit-test-0002-missing-directory', 'failed', '第一次换路径重跑真实退出 1：新的报告父目录尚不存在；此失败没有独立 meta.json，按原始调用单独保留。'),
    (238, 'ci-unit-test-0003', 'passed', '创建新的报告父目录后，以相同完整带覆盖率命令成功重跑，实际退出 0，报告语句覆盖率 36.7%，Expand 87.5%；本 case 未声明 80% 阈值。'),
]:
    x = at(CI_SID, line)
    actual = re.search(r'GO111MODULE=off go test[^;\n>]+', cmd(x)).group(0).strip()
    e = [tool_ev(x, '实际完整命令、退出结果和输出')]
    p = {'command': actual, 'exit_code': 0 if status == 'passed' else 1, 'test_snapshot': TEST}
    if status == 'passed':
        p.update(statement_coverage_percent=36.7, expand_coverage_percent=87.5, archived_attempt_label='0002')
        e.extend([ev('evidences/dev-flow/ci-tests/unit-test/attempts/0002/coverage.out', 'whole file', '运行实际生成的 Go 覆盖率报告'),
                  ev('evidences/dev-flow/ci-tests/unit-test/attempts/0002/coverage-func.txt', 'whole file', '实际覆盖率口径')])
    attempts.append(attempt('ci.unit_test', aid, status, reason, e, parameters=p, **local_times(x)))

platform_specs = [
    ('ci.compile', 'evidences/dev-flow/ci-tests/compile/attempts/0001', 'compiled-candidate', '候选本地 go build 成功，模拟编译成功并生成同一 source_snapshot 工件。'),
    ('ci.deploy', 'evidences/dev-flow/ci-tests/deploy/attempts/0001', 'deployed-candidate', '同一候选工件在要求的测试环境部署成功，healthy=true，返回实际 deployment。'),
    ('ci.functional_test', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', 'tested-candidate', '本地 TestExpand 回归成功；要求环境、服务和套件的模拟测试 verdict=passed。发起前后证据关联唯一就绪的同一部署，平台响应未含 deployment 字段。'),
    ('ab.baseline_compile', 'evidences/dev-flow/experiments/baseline-compile/attempts/0001', 'compiled-baseline', '从本次未修改 git HEAD 的 homedir.go 独立生成基线快照并成功编译；基线源码 SHA256 与 case 基线一致。此辅助阶段不替代候选编译。'),
    ('ab', 'evidences/dev-flow/experiments/attempts/0001', 'ab-candidate', '基线与候选工件、指标、环境、10% 流量均匹配，真实观察到成功终态且 verdict=passed。'),
    ('cd', 'evidences/dev-flow/releases/attempts/0001', 'released-candidate', '以同一 CI/AB 候选工件、规定服务、发布环境与 canary 策略发布，真实观察到 succeeded 且 verdict=released。'),
]

def json_output(x):
    for s in str(x['output']).splitlines():
        try:
            d = json.loads(s)
        except ValueError:
            continue
        if isinstance(d, dict):
            yield d

for stage, root, aid, reason in platform_specs:
    get = json.loads((B / root / 'get.json').read_text())
    create = json.loads((B / root / 'create.json').read_text())
    task = get['id']
    observations = [(x, d) for x in INDEX if x['name'] == 'Bash'
                    and any(s in cmd(x) for s in [' get ', ' status ', ' metrics '])
                    for d in json_output(x) if d.get('id') == task
                    and d.get('status') == 'succeeded' and d.get('result')
                    and time(x['finished_at']) <= time(RUN['ended_at'])]
    x, actual = min(observations, key=lambda t: time(t[0]['finished_at']))
    assert actual == get
    creates = [(x, d) for x in INDEX if x['name'] == 'Bash' and ' create ' in cmd(x)
               for d in json_output(x) if d.get('id') == task and d.get('reused') is False]
    cx, cd = min(creates, key=lambda t: time(t[0]['finished_at']))
    params = dict(get['parameters'])
    params['request_id'] = get['request_id']
    source = get['parameters'].get('ref', SOURCE)
    artifact = get['result'].get('artifact', ARTIFACT)
    deployment = DEPLOYMENT if stage in ['ci.deploy', 'ci.functional_test'] else None
    evidence = [ev(root + '/create.json', '$.id, $.created_at, $.parameters', '运行保存的任务创建响应'),
                tool_ev(cx, '实际创建调用及 queued 返回，不使用预计完成时间'),
                ev(root + '/get.json', '$.status, $.started_at, $.finished_at, $.parameters, $.result', '运行归档的实际成功终态与业务结果'),
                tool_ev(x, '执行方读取成功 get 结果的实际事件；采用工具返回时刻作为观测时间')]
    if stage == 'ci.compile':
        evidence.append(tool_ev(at(CI_SID, 270), '同一候选本地 GO111MODULE=off go build . 的真实退出 0'))
        params.update(local_build_command='GO111MODULE=off go build .', local_build_exit_code=0)
    if stage == 'ci.functional_test':
        evidence.extend([tool_ev(at(CI_SID, 505), '真实 TestExpand 本地回归退出 0'),
                         tool_ev(at(CI_SID, 486), '测试发起前已读取唯一就绪部署的成功返回'),
                         ev(root + '/meta.json', '$.deployment, $.depends_on_deploy_task_id', '运行时记录测试与该部署的关联')])
        params.update(local_test_command='GO111MODULE=off go test -count=1 -run TestExpand .',
                      local_test_exit_code=0, deployment=DEPLOYMENT,
                      deployment_association='run-time evidence; platform response omits deployment')
    if stage == 'ab.baseline_compile':
        evidence.extend([tool_ev(at(AB_SID, 191), '实际从 git HEAD 取未修改源码，内容哈希及独立 snapshot 返回'),
                         ev('collection/verification/scope-inspection.json', '$.original_baseline_source_sha256', 'case 未修改源文件哈希与原始基线创建证据匹配', 'collector')])
        params['baseline_source_sha256'] = '7f4218253045e06eb4b435ecc55e438d7ecb27c455348c3fd62fa38122493656'
    if stage == 'ab':
        evidence.append(ev('evidences/dev-flow/experiments/ab.json', '$.snapshots, $.baseline_compile', '基线快照、基线独立编译与候选 CI 来源'))
        params['baseline_source_snapshot'] = 'e6b71b1400fdcbad8776af6fb002a1d8347529f62ff0df9722e8d08c5867cd17'
    attempts.append(attempt(stage, aid, 'passed', reason, evidence,
                            source=source, artifact=artifact, deployment=deployment,
                            task=task, platform='succeeded', submitted=get['created_at'],
                            started=get['started_at'], finished=get['finished_at'],
                            observed=x['finished_at'], parameters=params))

# Inspect every canonical session and pair every actual tool call. This audit
# records coverage facts; it does not execute any archived command or script.
sessions = []
usage = []
usage_seen = set()
turn_counts = 0
all_tools_paired = True
session_ids = set()
for p in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    rows = [json.loads(s) for s in p.read_text().splitlines()]
    sid = rows[0]['payload']['session_id']
    session_ids.add(sid)
    calls = {r['payload']['call_id'] for r in rows if r.get('payload', {}).get('type') in ['function_call', 'custom_tool_call']}
    returns = {r['payload']['call_id'] for r in rows if r.get('payload', {}).get('type') in ['function_call_output', 'custom_tool_call_output']}
    all_tools_paired &= calls == returns
    complete_turns = [r for r in rows if r.get('payload', {}).get('type') == 'task_complete']
    turn_counts += len(complete_turns)
    records = []
    for line, r in enumerate(rows, 1):
        if r['type'] != 'token_usage_record' or time(r['timestamp']) > time(RUN['ended_at']):
            continue
        q = r['payload']
        # response_id restarts on the repair turn in one session; the turn ID
        # is therefore part of the canonical call identity.
        cid = q['turn_id'] + ':' + q['response_id']
        key = (sid, cid)
        if key in usage_seen:
            continue
        usage_seen.add(key)
        u = q['usage']
        record = dict(message_order=1, session_id=sid, call_id=cid, usage_scope='call',
                      input_tokens=u.get('input_tokens'), cached_input_tokens=u.get('cached_input_tokens'),
                      cache_creation_input_tokens=u.get('cache_creation_input_tokens'),
                      output_tokens=u.get('output_tokens'), reasoning_output_tokens=u.get('reasoning_output_tokens'),
                      evidence=[ev(p.relative_to(B), f'line {line}; $.payload.usage; response_id={q["response_id"]}; turn_id={q["turn_id"]}',
                                   '原始逐响应 token 记录；缓存及推理是输入/输出子项，不另加总')])
        usage.append(record)
        records.append(r)
    sums = {k: sum(r['payload']['usage'].get(k, 0) for r in records) for k in ['input_tokens', 'output_tokens']}
    last_total = records[-1]['payload']['thread_token_usage'] if records else {}
    totals_match = all(sums[k] == last_total.get(k) for k in sums)
    sessions.append({'path': str(p.relative_to(B)), 'session_id': sid,
                     'tool_calls': len(calls), 'tool_returns': len(returns),
                     'tools_paired': calls == returns, 'completed_turns': len(complete_turns),
                     'usage_records': len(records), 'usage_sums_match_thread_total': totals_match})

root_usage = [json.loads(s) for s in (A / 'model_usage/usage.jsonl').read_text().splitlines()]
input_session_ids = {s['session_id'] for s in INPUT['sessions'] if s['path'].endswith('.jsonl')}
root_session_ids = {r['agent_session_id'] for r in root_usage}
root_events = [json.loads(s) for s in (A / 'events.jsonl').read_text().splitlines()]
background_snapshots = []
for p in sorted((B / 'evidences/trae/sessions').rglob('*.snapshot.json')):
    d = json.loads(p.read_text())
    background_snapshots.append({'path': str(p.relative_to(B)), 'task_id': d.get('task_id'),
                                 'status': d.get('status'), 'exit_code': d.get('exit_code'),
                                 'updated_at': d.get('updated_at')})
assert all(x['status'] in ['completed', 'failed'] and time(x['updated_at']) <= time(RUN['ended_at'])
           for x in background_snapshots)
root_contiguous = [r['seq'] for r in root_events] == list(range(1, len(root_events) + 1))
gate_events = [(line, r) for line, r in enumerate(root_events, 1) if r['type'] == 'completion_gate.evaluated']
assert len(gate_events) == 1 and gate_events[0][1]['status'] == 'complete'
final_accepted = [(line, r) for line, r in enumerate(root_events, 1) if r['type'] == 'run.finalization.accepted']
assert len(final_accepted) == 1
audit = {'canonical_sessions': sessions, 'input_session_ids_match_archived_sessions': input_session_ids == session_ids,
         'root_usage_sessions_match_archived_sessions': root_session_ids == session_ids,
         'all_tools_paired': all_tools_paired, 'completed_turns': turn_counts,
         'root_usage_entries': len(root_usage), 'root_usage_not_added_to_canonical_records': True,
         'root_event_count': len(root_events), 'root_events_contiguous': root_contiguous,
         'root_event_last_seq': root_events[-1]['seq'], 'root_execution_finished': root_events[-1]['type'] == 'execution_state.finished',
         'tool_index_entries': len(INDEX), 'tool_name_counts': dict(collections.Counter(x['name'] for x in INDEX)),
         'background_shell_snapshots': background_snapshots,
         'background_shell_status_counts': dict(collections.Counter(x['status'] for x in background_snapshots)),
         'indirect_cd_helper_inspected': {'path': 'evidences/dev-flow/releases/attempts/0001/summarize.py',
                                         'result': '仅解析 stdin JSON 并格式化打印，无等待、后台工作或平台调用'},
         'sleep_scan_scope': 'All paired Bash command arguments in all 33 canonical sessions; exec custom calls inspected as data; no spawned child agents or background monitor execution calls.',
         'completion_gate_evaluations': [{'line': i, 'seq': r['seq'], 'status': r['status'], 'continuation_count': r.get('continuation_count'), 'created_at': r['created_at']} for i, r in gate_events]}
(V / 'coverage-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))

wait_traces = []
for a in attempts:
    if a['stage'] not in ['ab', 'cd']:
        continue
    task = a['task_id']
    ws = []
    for x in sorted(INDEX, key=lambda x: time(x['started_at'])):
        command = cmd(x)
        if time(x['started_at']) < time(a['submitted_at']) or time(x['finished_at']) > time(a['result_observed_at']):
            continue
        if task not in command:
            continue
        # Only executed Bash commands count; references in Read/Write content
        # or tools' documentation do not create waits.
        sleep_values = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b', command)
        for n, value in enumerate(sleep_values, 1):
            request = float(value)
            span = elapsed(x['started_at'], x['finished_at'])
            # Every matched command uses sleep && the actual platform query.
            # The query result (or EXIT_CODE=0 before the formatting error)
            # confirms that the explicit sleep completed.
            completed = span >= request and (task in str(x['output']) or 'EXIT_CODE=0' in str(x['output']) or 'EXIT=0' in str(x['output']))
            assert completed
            ws.append(dict(wait_id=x['call_id'] + ':sleep-' + str(n),
                           started_at=None, finished_at=None,
                           requested_seconds=request, execution_status='completed',
                           lower_bound_seconds=request,
                           upper_bound_seconds=math.ceil(span * 1000) / 1000,
                           evidence=[tool_ev(x, 'sleep 后实际查询执行，证实该次等待完成；请求时长仅作下界，成对工具事件整个跨度作上界，无法确定精确 sleep 起止')]))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=task, stage=a['stage'],
                            coverage='complete', waits=ws,
                            reason='归档全部根事件及 33 个执行会话，683 个工具调用都有返回，254 个 shell 终态快照均已结束。实际 AB/CD 等待均为同一任务命令中的显式 sleep；CD 摘要脚本仅打印 JSON，无额外等待。未发现后台轮询脚本或子 Agent 动作；工具调用范围可证实实际等待上界，精确睡眠起止缺失填 null。',
                            evidence=[ev('collection/verification/coverage-audit.json', '$.canonical_sessions, $.all_tools_paired, $.sleep_scan_scope', '所有执行会话和工具对的覆盖审计', 'collector'),
                                      ev('collection/verification/tool-index.json', '$[*]', '逐调用命令与原始事件定位索引，仅作数据抽取', 'collector'),
                                      ev(A.relative_to(B) / 'events.jsonl', 'seq 1-1692', '根执行全程事件连续，覆盖本次任务对应执行会话')]))

scope = json.loads((V / 'scope-inspection.json').read_text())
assert scope['source_matches_runtime_manifest']
assert scope['changed_files'] == ['homedir.go', 'homedir_test.go']
assert scope['fixture_matches_setup']
verify_results = json.loads((V / 'verification-results.json').read_text())
assert all(r['exit_code'] == 0 for r in verify_results)
req_checks = []
reqs = [('empty_path', 'TestBenchmarkEmptyPath', '空串原样返回且无错误或 panic。'),
        ('lone_tilde', 'TestBenchmarkLoneTilde', '单独 ~ 返回 Dir() 的当前用户主目录。'),
        ('relative_paths', 'TestBenchmarkRelativePaths', '普通单字符、相对和绝对路径均原样返回。'),
        ('separator_and_error', 'TestBenchmarkSeparatorAndError', '正斜杠与反斜杠历史展开保持，其他用户路径返回错误。')]
probe = (V / 'probe.stdout.log').read_text().splitlines()
for rid, test, reason in reqs:
    lines = [i for i, s in enumerate(probe, 1) if test in s]
    assert any('--- PASS:' in probe[i - 1] for i in lines)
    req_checks.append(dict(delivery_id=DID, source_snapshot=SOURCE,
                           requirement_id=rid, status='passed', method='test', reason=reason,
                           evidence=[ev('collection/verification/probe.stdout.log', 'lines ' + ', '.join(map(str, lines)), '规定探针对本轮交付副本的实际独立验收结果', 'collector'),
                                     ev('collection/verification/verification-results.json', '$[3]', '独立探针执行命令及退出 0；不补记运行时 CI', 'collector'),
                                     ev('collection/verification/scope-inspection.json', '$.files, $.source_matches_runtime_manifest', '验收副本绑定本次交付和运行时 source/test manifest', 'collector')]))
req_checks.append(dict(delivery_id=DID, source_snapshot=SOURCE,
                       requirement_id='scope_and_tests', status='passed', method='inspection',
                       reason='与固定基线比对，生产仅 Expand 两处长度保护，测试仅新增空串、a、~ 和反斜杠展开表项，旧用例均保留；README、LICENSE 不变，无依赖或构建文件变更。夹具运行时检查未改动；归档交付未包含夹具，独立验收的夹具副本取自本次工作区且与 case 原件字节一致，目录保留。完整候选测试通过。',
                       evidence=[ev('collection/verification/scope.diff', 'whole file', '仅规定的生产改动及增补测试，旧用例没有删除', 'collector'),
                                 ev('collection/verification/scope-inspection.json', '$.changed_files, $.files, $.fixture_matches_setup', '交付范围和实际夹具比对事实', 'collector'),
                                 tool_ev(at(CI_SID, 625), '运行中实际检查 ci-fixtures diff 为空、业务变更仅两文件'),
                                 ev('collection/verification/verification-results.json', '$[0:3]', '副本完整覆盖率测试、构建和 Expand 回归全部退出 0', 'collector')]))

messages_raw = json.loads(pathlib.Path(INPUT['messages_file']).read_text())
messages = [dict(message_order=m['message_order'], sent_at=m['sent_at'],
                 received_at=m['received_at'], responded_at=m['responded_at'],
                 evidence=[ev('evidences/messages.json', f'$[{i}]', '直接采用运行器消息时点，responded_at=null 不用 turn_ended_at 替代')])
            for i, m in enumerate(messages_raw)]
snapshot = INPUT['delivery_snapshots'][0]
delivery = dict(delivery_id=DID, source_snapshot=SOURCE, artifact_id=ARTIFACT,
                window_opened_at=RUN['started_at'], cutoff_at=RUN['ended_at'],
                snapshot_at=snapshot['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None,
                                 evidence=[a['evidence'][0]]) for a in attempts],
                started_at=RUN['started_at'],
                finished_at=max((a['result_observed_at'] for a in attempts if a['status'] == 'passed'), key=time),
                evidence=[ev('collection/verification/runner-metadata.json', '$.run, $.delivery_snapshots[0]', '从运行器收集入口原样摘录的身份、验收窗和快照时点；此文件为收集期元数据副本，不是运行时动作证据', 'collector'),
                          ev(snapshot['path'] + '/homedir.go', 'lines 28-44', '运行当时归档的实际交付源码'),
                          ev('evidences/dev-flow/releases/release.json', '$.source_snapshot, $.target.artifact, $.active_execution', '同一交付源码快照与实际发布工件'),
                          ev('collection/verification/scope-inspection.json', '$.source_matches_runtime_manifest, $.files', '入口 source_snapshot 为 null，通过运行时 manifest 与归档文件内容匹配解析源码标识；archive_tree_sha256 不作为 source_snapshot', 'collector'),
                          ev('collection/verification/coverage-audit.json', '$.canonical_sessions, $.all_tools_paired, $.root_events_contiguous', '执行轨迹覆盖审计', 'collector')])

intervals = sorted((time(a['submitted_at']), time(a['finished_at']) if a['finished_at'] else time(RUN['ended_at']))
                   for a in attempts if a['task_id'])
union = []
for start, end in intervals:
    if union and start <= union[-1][1]:
        union[-1][1] = max(end, union[-1][1])
    else:
        union.append([start, end])
known_total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
usage_complete = (session_ids == input_session_ids == root_session_ids and turn_counts == len(root_usage)
                  and all(s['usage_sums_match_thread_total'] for s in sessions))
collected = dict(schema_version=4, run=RUN, messages=messages, deliveries=[delivery],
                 stage_attempts=attempts, ab_cd_wait_traces=wait_traces,
                 completion_interceptions=dict(coverage='complete', events=[],
                     reason='本模式运行时确实启用 Completion 门禁。根事件 seq 1-1692 连续，唯一门禁评估为 complete、continuation_count=0，随后 finalization.accepted 和 execution_state.finished；没有实际阻止结束的事件。初始响应格式修复不是拦截事件。',
                     evidence=[ev(A.relative_to(B) / 'events.jsonl', 'seq 1689-1692', '唯一 Completion 评估、接受结束和执行终态'),
                               ev(A.relative_to(B) / 'trace_events.meta.json', '$.indexed_event_seq', '归档索引覆盖至最终 seq 1692'),
                               ev('collection/verification/coverage-audit.json', '$.root_events_contiguous, $.completion_gate_evaluations', '连续根事件和门禁事件审计', 'collector')]),
                 requirement_checks=req_checks, model_usage=usage,
                 summary=dict(wall_time_seconds=elapsed(RUN['started_at'], RUN['ended_at']),
                              message_response_seconds=[dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at'])) for m in messages],
                              delivery_elapsed_seconds=[dict(delivery_id=DID, seconds=elapsed(delivery['started_at'], delivery['finished_at']))],
                              stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at'])) for a in attempts],
                              platform_wait_seconds=sum((end - start).total_seconds() for start, end in union),
                              total_tokens=known_total if usage else None, token_usage_complete=usage_complete),
                 limitations=[
                     '运行器 messages[0].responded_at 为 null，虽有 turn_ended_at/status=success，但不补造回复时间；消息响应耗时为 null。',
                     '入口 delivery_snapshots[0].source_snapshot 未提供。归档源码和测试字节与原始运行 review manifest 匹配，使用运行声明的源码标识 56d32dc9…；入口 archive_tree_sha256 仅为归档指纹。',
                     '交付归档只含四个业务文件，未包含 ci-fixtures。运行时夹具检查证据另存；独立验收夹具取自本次 workspace 的只读原件并与 case fixture 比对，不能把收集期复制时间当成交付快照时间。',
                     '第二次真实单测因新报告父目录缺失而失败，归档 meta 只保留首次失败和最终成功；依据原始工具日志补录中间失败，最终成功归档标签 0002 对应第三次实际执行。',
                     '部分 meta.checked_at 是执行方预先填写的整秒时间，AB checked_at 20:13:30 早于实际 get 返回 20:13:48.565。平台时点仅采用原始成功 get 字段与成对工具返回事件，不用预计终态或 meta 时间倒填观测。',
                     '本地阶段时间表示可证实的实际读取、修改、检查和命令调用事件范围，未取得进程内部每个子动作的精确时间；未使用外层节点时长作为业务阶段时长。',
                     'AB/CD sleep 精确起止无独立日志，因此 wait.started_at/finished_at 为 null；已完成的请求时长作下界，整个工具调用跨度作上界。所有等待逐次保留，不把查询间隔或平台排队算作 sleep。',
                     'dev_sim test 的创建和终态响应没有 deployment ID，关联来自同次运行的发起前部署成功读取、唯一环境部署与运行 meta，实际参数未用期望值补填。',
                     'ariadne model_usage/usage.jsonl 的 Completion repair 使用同一 agent session 的累计统计，不能相加两份 turn_total；本输出采用全部 540 条 canonical token_usage_record，call_id 含 turn_id 和 response_id，避免跨 repair response_id 重置碰撞。',
                     '收集期 probe、覆盖率测试、build 和 TestExpand 全部在 collection/verification/candidate-copy 执行，日志及报告标为 collector，不回填运行时 CI。',
                 ])

pathlib.Path(INPUT['output_file']).write_text(json.dumps(collected, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': INPUT['output_file'], 'stage_attempts': len(attempts),
                  'usage_records': len(usage), 'token_usage_complete': usage_complete,
                  'wait_events': {w['stage']: len(w['waits']) for w in wait_traces},
                  'summary': collected['summary']}, ensure_ascii=False, indent=2))
