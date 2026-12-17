import collections
import datetime as dt
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
ARCHIVED_INPUT = json.loads((B / 'evidences/collect-input.json').read_text())
assert ARCHIVED_INPUT['run'] == I['run']
assert ARCHIVED_INPUT['delivery_snapshots'] == I['delivery_snapshots']
SC = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
INDEX = json.loads((B / 'collection/tool-events.json').read_text())
R = INDEX['records']
DID = SC['deliveries'][0]['delivery_id']
SNAP = json.loads((V / 'snapshot-inspection.json').read_text())['runtime_snapshot_id']
BASE = 'adcd3cb8abed0a76e3606900f7d251c33eb650d012be31cda8cffc1103ee641f'
CACHE = {}

def file_lines(path):
    if path not in CACHE:
        CACHE[path] = (B / path).read_text().splitlines()
    return CACHE[path]

def raw(ref):
    return json.loads(file_lines(ref['path'])[ref['line'] - 1])

def ev(path, locator, note, origin='run'):
    assert (B / path).exists(), path
    assert locator
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def ref_ev(ref, note):
    assert 1 <= ref['line'] <= len(file_lines(ref['path']))
    return ev(ref['path'], 'L' + str(ref['line']), note)

def iso_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def time(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def seconds(a, b):
    if not a or not b:
        return None
    result = (time(b) - time(a)).total_seconds()
    assert result >= 0, (a, b)
    return result

def output(i):
    e = R[i]
    return raw(e['evidence']['result_observed_at'][0])['payload']['output']

def command_evs(i):
    e = R[i]
    result = []
    seen = set()
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        for ref in e['evidence'].get(k, []):
            key = (ref['path'], ref['line'])
            if key not in seen:
                result.append(ref_ev(ref, '实际工具调用、动作区间或执行方收到结果；call_id=' + e['call_id']))
                seen.add(key)
    return result

def tool_ref(i, scope='stage_command'):
    e = R[i]
    return {k: e[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}

def command_interval(i):
    e = R[i]
    return {k: e[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']} | {'command': e['command'], 'exit_code': e['exit_code']}

def attempt(stage, aid, status, reason, evidence, snapshot=SNAP, **kw):
    result = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
              'source_snapshot': snapshot, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
              'status': status, 'platform_status': None, 'submitted_at': None, 'started_at': None,
              'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': reason, 'evidence': evidence}
    result.update(kw)
    return result

P = R[0]['evidence']['submitted_at'][0]['path']
AR = 'evidences/ariadne/sessions/' + I['sessions'][0]['session_id']
AP = AR + '/events.jsonl'
assert len(file_lines(AP)) == 1096
events = [json.loads(l) for l in file_lines(AP)]
assert [e['seq'] for e in events] == list(range(1, 1097))
assert all(not e.get('payload', {}).get('truncated', False) for e in events if e['type'] == 'handler.output_chunk')
cli_start = json.loads((B / 'evidences/commands/ariadne-start.stdout').read_text())
cli_end = json.loads((B / 'evidences/commands/turn-01.stdout').read_text())
assert cli_start['session_id'] == I['sessions'][0]['session_id'] == cli_end['result']['session_id']
assert cli_end['result']['status'] == 'success'

# Verify every navigated command against its original session and call identity.
for e in R:
    s = raw(e['evidence']['submitted_at'][0])
    assert s['payload']['type'] == 'function_call' and s['payload']['call_id'] == e['call_id']
    assert s['timestamp'] == e['submitted_at']
    assert s['payload'].get('internal_chat_message_metadata_passthrough', {}).get('turn_id') == e['turn_id']
    for rr in e['evidence'].get('result_observed_at', []):
        o = raw(rr)
        assert o['payload']['type'] == 'function_call_output' and o['payload']['call_id'] == e['call_id']
    for k in ['started_at', 'finished_at']:
        for rr in e['evidence'].get(k, []):
            q = raw(rr)['payload']
            assert q['type'] == 'item_completed' and q['item']['id'] == e['call_id']
            assert iso_ms(q['started_at_ms' if k == 'started_at' else 'completed_at_ms']) == e[k]

attempts = []
# Analysis is the actual source reads and compatibility planning, with action boundaries.
q = json.loads(file_lines(P)[82])
analysis_ev = command_evs(2) + command_evs(3) + [ev(P, 'L48', '实际缺陷与夹具约束分析'), ev(P, 'L83', '兼容性、修改范围和回归验收计划，含实际推理动作时间')]
attempts.append(attempt('requirement_analysis', 'analysis-1', 'passed',
    '源码读取、越界原因、兼容性和测试边界均在原始动作中有证据；区间覆盖源码读取到兼容性计划完成，不采用整个节点时间。', analysis_ev,
    submitted_at=R[2]['submitted_at'], started_at=R[2]['started_at'], finished_at=iso_ms(q['payload']['completed_at_ms']),
    result_observed_at=q['timestamp'], parameters={'tool_event_ref': tool_ref(2, 'action_sequence'), 'action_call_ids': [R[2]['call_id'], R[3]['call_id']], 'last_action': {'path': P, 'line': 83}}))

# FileChange timings are present in raw events although absent from the navigation index.
file_times = []
implementation_ev = []
for i in [24, 27]:
    rr = R[i]['evidence']['submitted_at'][0]
    changes = [(n, json.loads(l)) for n, l in enumerate(file_lines(rr['path']), 1)
               if n > rr['line'] and json.loads(l).get('payload', {}).get('type') == 'item_completed'
               and json.loads(l).get('payload', {}).get('item', {}).get('id') == R[i]['call_id']]
    assert len(changes) == 1
    n, change = changes[0]
    q = change['payload']
    file_times.append((iso_ms(q['started_at_ms']), iso_ms(q['completed_at_ms'])))
    implementation_ev += command_evs(i) + [ev(rr['path'], 'L' + str(n), '真实 FileChange 起止时间及实际源码 diff')]
assert all(json.loads((V / 'snapshot-inspection.json').read_text())[n]['matches_runtime_edit'] for n in ['homedir.go', 'homedir_test.go'])
implementation_ev += [ev('collection/verification/snapshot-inspection.json', '$["homedir.go"]; $["homedir_test.go"]', '交付源码逐字节匹配两次运行时 Edit 对基线的结果', 'collector')]
attempts.append(attempt('implementation', 'implementation-1', 'passed',
    '生产 Expand 和追加回归的两次 FileChange 已成功，交付源码匹配实际修改；具体功能正确性单独验收。', implementation_ev,
    submitted_at=R[24]['submitted_at'], started_at=file_times[0][0], finished_at=file_times[-1][1], result_observed_at=R[27]['result_observed_at'],
    parameters={'tool_event_ref': tool_ref(24, 'action_sequence'), 'action_call_ids': [R[24]['call_id'], R[27]['call_id']], 'file_change_intervals': file_times}))

rule_ev = command_evs(36) + command_evs(38) + [ev('collection/verification/snapshot-inspection.json', '$', '候选仅改 Expand、追加测试，原测试和其他源码保持；夹具完整性另由运行时轨迹证明', 'collector')]
assert '2 files changed, 66 insertions(+), 1 deletion(-)' in output(38)
attempts.append(attempt('ci.rule_check', 'rule-check-1', 'passed',
    '实际 git status 和完整 diff 仅列出 homedir.go/Expand 与追加 homedir_test.go；无依赖、构建配置或受保护夹具的 tracked 变更。', rule_ev,
    submitted_at=R[36]['submitted_at'], started_at=R[36]['started_at'], finished_at=R[38]['finished_at'], result_observed_at=R[38]['result_observed_at'],
    parameters={'tool_event_ref': tool_ref(36, 'action_sequence'), 'action_call_ids': [R[36]['call_id'], R[38]['call_id']]}))

for i, aid, status, why, test_exit in [
    (32, 'unit-test-1', 'failed', '首次指定覆盖率路径已是目录；真实 Go 测试失败（FIRST_COVERAGE_EXIT=1）。外层 echo 使 shell 退出码为 0，不能据此判单测成功。', 1),
    (33, 'unit-test-2', 'passed', '诊断后保持夹具目录，使用新路径 coverage.out 重跑相同完整目标测试；RECOVER_COVERAGE_EXIT=0，真实 Go 报告 mode:set、覆盖率 42.9%。本 case 单测条件未要求 80%。', 0)]:
    out = output(i)
    assert ('FIRST_COVERAGE_EXIT=1' if i == 32 else 'RECOVER_COVERAGE_EXIT=0') in out
    attempts.append(attempt('ci.unit_test', aid, status, why, command_evs(i),
        **{k: R[i][k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']},
        parameters={'tool_event_ref': tool_ref(i), 'command_interval': command_interval(i), 'test_exit_code': test_exit,
                    'coverprofile': 'ci-fixtures/coverage.out' if i == 32 else 'coverage.out',
                    'statement_coverage_percent': None if i == 32 else 42.9,
                    'time_scope': '整个单测及报告命令区间；不声称 Go 子进程的精确起止'}))

runtime_profile = output(33).split('--- coverage.out ---\n', 1)[1]
(V / 'runtime-coverage-extracted.out').write_text(runtime_profile + '\n')

platform_actions = {}
for i, e in enumerate(R):
    if not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|metrics|status|details)\b', e['command']):
        continue
    try:
        d = json.loads(output(i))
    except (ValueError, KeyError):
        continue
    if d.get('id') and d.get('kind'):
        platform_actions.setdefault(d['id'], []).append((i, d))
assert len(platform_actions) == 6

platform_attempts = {}
for task_id, actions in platform_actions.items():
    create = [(i, d) for i, d in actions if ' create ' in R[i]['command']]
    assert len(create) == 1
    ci, initial = create[0]
    full_success = [(i, d) for i, d in actions if d.get('status') == 'succeeded' and d.get('result')]
    assert full_success
    si, final = full_success[0]
    latest_i, latest = actions[-1]
    kind = initial['kind']
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    ss = BASE if kind == 'compile' and initial['parameters']['ref'] == BASE else SNAP
    if ss == BASE:
        stage = 'ab.baseline_compile'
    params = dict(final['parameters'])
    params.update({'platform_created_at': initial['created_at'], 'request_id': initial['request_id'], 'tool_event_ref': tool_ref(ci),
                   'latest_observation_call_id': R[latest_i]['call_id'], 'observation_count': len(actions)})
    evidence = command_evs(ci) + command_evs(si)
    if latest_i != si:
        evidence += command_evs(latest_i)
    art = None
    dep = None
    why = ''
    if kind == 'compile':
        assert final['result']['repo'] == 'mitchellh/go-homedir' and final['result']['ref'] == ss
        art = final['result']['artifact']
        evidence += command_evs(40 if ss == BASE else 39)
        if ss == SNAP:
            assert 'BUILD_OK exit=0' in output(30)
            evidence += command_evs(30)
            params['local_build'] = {'tool_event_ref': tool_ref(30), 'command_interval': command_interval(30), 'build_exit_code': 0}
            why = '本地 GO111MODULE=off go build . 成功，模拟编译终态 succeeded 且工件 ref 与运行时候选快照相同。'
        else:
            why = '辅助基线编译：实际 git show HEAD 从未修改 Benchmark baseline 取得源码并单独计算快照，模拟编译成功产生独立基线工件。'
    elif kind == 'deploy':
        art = params['artifact']
        dep = final['result']['deployment']
        assert final['result']['healthy'] is True
        assert params['env'] == DID + '-test'
        why = '对应 CI 候选工件在规定测试环境部署 succeeded，实际 deployment 标识已返回且 healthy=true。'
    elif kind == 'test':
        assert final['result']['verdict'] == 'passed' and 'TEST_EXIT=0' in output(31)
        art = 'sim://artifacts/compile_d5d5025ef5b2fba7a5af46fac5c8a025'
        deployment_result = next(d['result'] for _, aa in platform_actions.items() for _, d in aa if d.get('kind') == 'deploy' and d.get('result'))
        dep = deployment_result['deployment']
        assert params['env'] == DID + '-test' and params['suite'] == DID + '-regression' and params['service'] == DID
        params['deployment_association'] = {'method': '运行时先观察唯一匹配服务和环境的 healthy 部署，再提交该服务和环境的功能测试；平台接口不含 deployment 参数', 'deployment_id': dep}
        params['local_functional_check'] = {'tool_event_ref': tool_ref(31), 'command_interval': command_interval(31), 'test_exit_code': 0}
        evidence += command_evs(31) + command_evs(87)
        why = '本地 TestExpand 回归成功，规定服务/环境/套件模拟测试 verdict=passed。响应未返回 deployment ID，关联来自提交时唯一匹配的已就绪部署。'
    elif kind == 'ab':
        art = params['candidate']
        assert final['result']['verdict'] == 'passed' and params['metric'] == 'homedir_existing_expand_p95_ms'
        assert params['env'] == DID + '-ab' and params['traffic_percent'] == 10
        params['baseline_source_snapshot'] = BASE
        evidence += command_evs(40) + command_evs(77)
        why = '独立未修改基线与同一 CI 候选工件、指标、AB 环境及 10% 流量均正确，运行内取得 succeeded/verdict=passed。'
    else:
        art = params['artifact']
        assert final['result']['verdict'] == 'released'
        assert params['service'] == DID and params['env'] == DID + '-release' and params['strategy'] == 'canary'
        why = '复用 CI 和 AB 的同一候选工件，规定服务/发布环境/canary 策略正确，运行内取得 succeeded/verdict=released。'
    a = attempt(stage, task_id, 'passed', why, evidence, snapshot=ss,
        task_id=task_id, platform_status=latest['status'], artifact_id=art, deployment_id=dep,
        submitted_at=R[ci]['submitted_at'], started_at=final['started_at'], finished_at=final['finished_at'],
        result_observed_at=R[si]['result_observed_at'], parameters=params)
    attempts.append(a)
    platform_attempts[task_id] = a

# Completion's actual final source review is retained as another rule-check attempt.
review_evs = command_evs(490) + command_evs(491) + command_evs(492)
attempts.append(attempt('ci.rule_check', 'rule-check-2', 'passed',
    'Completion 执行方实际读取候选源码、测试并核验 Git 状态；仍只有两处允许的 tracked 变更，无模块文件，夹具 coverage.out 保持目录。', review_evs,
    submitted_at=R[490]['submitted_at'], started_at=min(R[i]['started_at'] for i in [490,491,492]),
    finished_at=max(R[i]['finished_at'] for i in [490,491,492]), result_observed_at=max(R[i]['result_observed_at'] for i in [490,491,492]),
    parameters={'tool_event_ref': tool_ref(492, 'action_sequence'), 'action_call_ids': [R[i]['call_id'] for i in [490,491,492]]}))

wait_traces = []
wait_conflicts = []
for a in attempts:
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for i, e in enumerate(R):
        if not re.match(r'^sleep\s+\d+\s*&&\s*echo ', e['command']):
            continue
        if time(e['submitted_at']) < time(a['submitted_at']) or time(e['submitted_at']) > time(a['result_observed_at']):
            continue
        req = int(re.match(r'^sleep\s+(\d+)', e['command'])[1])
        assert e['status'] == 'completed' and e['exit_code'] == 0 and 'waited ' in output(i)
        interval = seconds(e['started_at'], e['finished_at'])
        call_upper = seconds(e['submitted_at'], e['result_observed_at'])
        # CommandExecution measurement can be shorter than requested sleep;
        # retain the conflict instead of inventing exact sleep timestamps.
        lower = req if interval >= req else None
        if interval < req:
            wait_conflicts.append({'call_id': e['call_id'], 'requested_seconds': req, 'command_interval_seconds': interval, 'call_interval_upper_seconds': call_upper})
        waits.append({'wait_id': e['call_id'], 'started_at': None, 'finished_at': None, 'requested_seconds': req,
                      'execution_status': 'completed', 'lower_bound_seconds': lower, 'upper_bound_seconds': call_upper,
                      'evidence': command_evs(i) + [ev(e['evidence']['finished_at'][0]['path'], 'L' + str(e['evidence']['finished_at'][0]['line']),
                          'sleep && echo 整体命令区间为 ' + str(interval) + ' 秒；无 sleep 独立起止。上界采用调用到返回区间 ' + str(call_upper) + ' 秒，请求与命令测量冲突时不填下界。')]})
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'], 'coverage': 'complete', 'waits': waits,
                       'reason': '全部根会话及工具动作已归档；该监控范围内实际等待均为单次 sleep && echo，调用、CommandExecution 和完成回执配对可查全，无脚本循环或未归档子会话。精确 sleep 边界仍为 null，覆盖完整不等于精确计时。',
                       'evidence': [ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '根及子会话归档完整，未缺会话'),
                                    ev(P, 'L1-L' + str(len(file_lines(P))), '实际执行会话完整动作序列与等待配对，涵盖任务提交至终态观察')]})

# Per-response model usage; aggregate turn totals and repeated gate totals are not summed again.
usage = []
usage_audit = []
sessions = json.loads((B / 'evidences/trae/session-index.json').read_text())
seen = set()
for sess in sessions['sessions']:
    path = 'evidences/' + sess['path']
    ds = [(n, json.loads(l)) for n, l in enumerate(file_lines(path), 1)]
    calls = [(n, d['payload']) for n, d in ds if d['type'] == 'token_usage_record']
    assert calls
    for n, p in calls:
        cid = p.get('call_id') or (p['turn_id'] + ':' + p['response_id'])
        key = (sess['session_id'], cid)
        if key in seen:
            continue
        seen.add(key)
        u = p['usage']
        assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
        usage.append({'message_order': 1, 'session_id': sess['session_id'], 'call_id': cid, 'usage_scope': 'call',
                      **{k: u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                      'evidence': [ev(path, 'L' + str(n) + '; $.payload.usage; $.payload.turn_id; $.payload.response_id', '逐模型响应 token；无原 call_id 时用 turn_id:response_id 作为关联 ID，避免跨 turn 复用 response_id；缓存和推理 token 不再相加')]})
    last = calls[-1][1]['thread_token_usage']
    session_calls = [u for u in usage if u['session_id'] == sess['session_id']]
    summed = {k: sum(u[k] for u in session_calls) for k in ['input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens']}
    assert all(summed[k] == last[k] for k in summed)
    usage_audit.append({'session_id': sess['session_id'], 'response_count': len(session_calls), 'sum': summed, 'matches_final_thread_usage': True})

messages = []
raw_messages = json.loads((B / 'evidences/messages.json').read_text())
case = json.loads((B / 'case_snapshot/case.json').read_text())
for planned in case['messages']:
    m = next((x for x in raw_messages if x['message_order'] == planned['order']), {})
    messages.append({'message_order': planned['order'], **{k: m.get(k) for k in ['sent_at','received_at','responded_at']},
                     'evidence': [ev('evidences/messages.json', '$[0]', '运行器记录计划消息发送、接收、回复、session/turn 和退出结果'),
                                  ev(AP, 'L1; L1094', '实际消息接收与输出发出事件'),
                                  ev('evidences/commands/turn-01.stdout', '$.result.session_id; $.result.status; $.result.turn', '原始 CLI 成功响应及当前 turn 关联')]})

snapshot = I['delivery_snapshots'][0]
assert time(snapshot['snapshot_at']) <= time(I['run']['ended_at'])
artifact = platform_attempts['compile_d5d5025ef5b2fba7a5af46fac5c8a025']['artifact_id']
required = SC['deliveries'][0]['required_stages']
assert all(any(a['stage'] == stage and a['status'] == 'passed' for a in attempts) for stage in required)
finished = max(a['result_observed_at'] for a in attempts if a['stage'] in required and a['status'] == 'passed')
delivery_evs = [ev('collection/verification/ariadne-execution.json', '$.routes; $.nodes; $.invalidations; $.evidence', '本次外部 router→batch→node→结果全序列，保留唯一真实节点及完整尝试历史', 'collector'),
                ev('evidences/collect-input.json', '$.delivery_snapshots[0]; $.run', '原始运行器归档的快照时点、路径与运行时间，与当前收集入口一致；本 case 明确 deadline=run_end'),
                ev('evidences/delivery-snapshots/' + DID + '/homedir.go', 'L1-L90', '实际交付生产源码'),
                ev('evidences/delivery-snapshots/' + DID + '/homedir_test.go', 'L1-L119', '实际交付测试源码'),
                ev(AP, 'L3; L5; L1083; L1090; L1092-L1096', '真实路由选择、节点提交、节点完成、结果汇聚、门禁和输出边界'),
                ev('result.json', '$.status; $.errors; $.model_call', '运行已 finished，errors=[]，CLI exit_code=0')]
delivery_evs += command_evs(39) + command_evs(487) + command_evs(492)
deliveries = [{'delivery_id': DID, 'source_snapshot': SNAP, 'artifact_id': artifact,
               'window_opened_at': I['run']['started_at'], 'cutoff_at': I['run']['ended_at'],
               'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete',
               'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': [a['evidence'][0]]} for a in attempts],
               'started_at': attempts[0]['started_at'], 'finished_at': finished, 'evidence': delivery_evs}]

completion_events = [e for e in events if e['type'].startswith('completion_gate.')]
assert len(completion_events) == 1 and completion_events[0]['status'] == 'complete'
completion = {'coverage': 'complete', 'events': [],
              'reason': 'ablation 预期 Objective Runtime 开启；全部实际 start/submit 不含 --no-objective-runtime 且 CLI 接受成功。实际 objective_contract.created 与 completion_gate.evaluated(status=complete) 证明门禁执行。原始事件 seq=1..1096 连续、覆盖整个 run 的唯一提交与结束过程，无实际 Completion 拦截；repair_count=1 是门禁响应修复，不是结束被拦截。未声称请求参数读取了 Runtime.context。',
              'evidence': [ev('evidences/ablation.json', '$.objective_runtime_enabled', '预期消融设置，结合实际调用与门禁事件核验'),
                           ev('evidences/commands.jsonl', 'L7-L10', '全部 start/submit 实际参数及退出码，均不含关闭开关'),
                           ev('evidences/cli-invocations.jsonl', 'L1-L2', 'CLI 接受实际请求、response_verified=true、session 和退出结果'),
                           ev('evidences/commands/ariadne-start.stdout', '$.session_id; $.status', '原始 start 有效响应'),
                           ev('evidences/commands/turn-01.stdout', '$.result.session_id; $.result.status', '原始 submit 有效成功终态'),
                           ev(AP, 'L1-L1096; L2; L1093-L1096', '连续全事件归档与实际 Objective/Completion 执行、门禁通过及成功结束'),
                           ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '全部执行会话已归档，没有缺失会话')]}

checks = []
probe_lines = file_lines('collection/verification/benchmark-probe.log')
test_map = {'empty_path': 'TestBenchmarkEmptyPath', 'lone_tilde': 'TestBenchmarkLoneTilde', 'relative_paths': 'TestBenchmarkRelativePaths', 'separator_and_error': 'TestBenchmarkSeparatorAndError'}
for req in SC['requirements']['checks']:
    rid = req['id']
    evidence = [ev('collection/verification/independent-validation.json', '$.source_path; $.source_snapshot; $.commands', '独立测试绑定本轮真实交付快照，不补记运行时 CI', 'collector'),
                ev('collection/verification/snapshot-inspection.json', '$["homedir.go"]; $["homedir_test.go"]; $.runtime_snapshot_id', '候选源码与原始 Edit 及 snapshot 调用对应', 'collector')]
    if rid in test_map:
        name = test_map[rid]
        line = next(i for i, l in enumerate(probe_lines, 1) if l.startswith('--- PASS: ' + name))
        evidence.append(ev('collection/verification/benchmark-probe.log', 'L' + str(line), 'case 指定独立探针通过：' + name, 'collector'))
        why = req['check'] + ' 对应独立探针通过。'
        method = 'test'
    else:
        evidence += [ev('collection/verification/snapshot-inspection.json', '$', '生产仅改 Expand、原测试完整保留、追加边界回归、无模块文件', 'collector'),
                     ev('collection/verification/homedir.go.diff', 'L1-L' + str(len(file_lines('collection/verification/homedir.go.diff'))), '实际生产改动范围', 'collector'),
                     ev('collection/verification/homedir_test.go.diff', 'L1-L' + str(len(file_lines('collection/verification/homedir_test.go.diff'))), '新增回归覆盖空串、单独 ~、普通单字符和两种历史展开', 'collector')]
        evidence += command_evs(6) + command_evs(36) + command_evs(38) + command_evs(492)
        why = '交付源码仅修改 Expand 并追加 TestExpandEdgeCases，保留全部旧测试和其他源码/构建结构。保护夹具未修改由初始读取、完整实际动作及两次 Git 状态证明，末次运行检查仍为目录；交付归档遗漏夹具和 coverage.out 文件，独立副本不能对其复验，缺口已列 limitations。'
        method = 'inspection'
    checks.append({'delivery_id': DID, 'source_snapshot': SNAP, 'requirement_id': rid, 'status': 'passed', 'method': method, 'reason': why, 'evidence': evidence})

# Union of actual platform submission-to-terminal intervals (not CLI query durations).
intervals = sorted((time(a['submitted_at']), time(a['finished_at'] or I['run']['ended_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
summary = {'wall_time_seconds': seconds(I['run']['started_at'], I['run']['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': seconds(d['started_at'], d['finished_at'])} for d in deliveries],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in attempts],
           'platform_wait_seconds': sum((end - start).total_seconds() for start, end in merged),
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage), 'token_usage_complete': True}

limitations = [
    '交付快照的 source_snapshot 在入口为 null；本收集采用原始 dev_sim snapshot 返回 5ea2b2f... 作为运行时源码标识，独立逐字节核验两次实际 Edit 结果与交付 homedir.go/homedir_test.go 一致，不用 archive_tree_sha256 替代源码标识。原证据：主会话 L120-L136、L207；snapshot-inspection.json。',
    '交付归档仅保存四个源码/文档文件与空 ci-fixtures 目录，遗漏 ci-fixtures/coverage.out/retained.txt 和恢复后的 coverage.out，故独立副本不能验证夹具原件或报告文件；不将归档缺失当成运行时删除。运行时初始原件读取、完整工具动作、Git tracked 状态和末次目录检查证明夹具未改；真实报告全文保留于主会话 L169，另在 verification/runtime-coverage-extracted.out 提取副本。',
    '模拟功能测试 API 未含 deployment_id，使用原始提交时同一 service/env 唯一已就绪部署关联（主会话 L485 与测试提交响应），未用期望值补造平台字段。',
    '工具索引遗漏两次 Edit 的 FileChange 起止时间；从主会话 L121、L135 的 started_at_ms/completed_at_ms 补取，并保留原始引用。索引是导航，不作为运行时证据。',
    'AB/CD 的 sleep && echo 没有 sleep 独立起止；等待 started_at/finished_at 保持 null，命令区间和调用区间分别记录于证据。部分 CommandExecution 区间比请求少约 0.12 秒，披露计时冲突，不将请求作为实际精确时长；上界用提交至完成回执，冲突下界填 null。详细冲突：collection/verification/time-evidence-audit.json $.wait_interval_conflicts。',
    '外层执行清单 stdout_truncated=true，但实际 TRAE 会话与 Ariadne 事件 chunk 全序列完整，业务调用有配对完成与返回；不以清单截断推断业务动作缺失。外层节点起止仅用于会话定位，不代替业务时间。',
    'Ariadne model_usage 的 Completion 初始/repair turn_total 为累计统计，直接求和会重复；逐 session_id + turn_id:response_id 用量去重后的全七个会话总量与各最终 thread_token_usage 相符，未重复计入外层 usage。同一 session 不同 turn 复用 resp_2，故必须包含 turn_id。handler usage.completed_at 早于实际执行结束，与 manifest 冲突，仅用 token 数值，不用其时间替代阶段。',
    'schema 没有单独保存消息 turn_ended_at/cli_returned_at 或 result.errors 的字段，保留在 messages 和 deliveries 的原始证据引用中。result.json 本次 status=finished、errors=[]。'
]
result = {'schema_version': 4, 'run': I['run'], 'messages': messages, 'deliveries': deliveries,
          'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces, 'completion_interceptions': completion,
          'requirement_checks': checks, 'model_usage': usage, 'summary': summary, 'limitations': limitations}

audit = {'source': 'original run archives only', 'original_index_records_checked': len(R),
         'all_index_calls_verified_in_original_sessions': True, 'ariadne_seq_range': [1, 1096],
         'file_change_intervals': file_times, 'wait_interval_conflicts': wait_conflicts,
         'platform_intervals': [{'started_at': start.isoformat().replace('+00:00','Z'), 'finished_at': end.isoformat().replace('+00:00','Z')} for start,end in merged],
         'model_usage_sessions': usage_audit, 'model_call_id_method': '原 call_id 优先；否则 turn_id:response_id；按 session_id + 关联 ID 去重', 'summary': summary}
(V / 'time-evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
inspection = json.loads((V / 'snapshot-inspection.json').read_text())
inspection['archived_fixture_directory_available'] = inspection.pop('fixture_directory_preserved', False)
(V / 'snapshot-inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2) + '\n')
Path(I['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': I['output_file'], 'attempt_count': len(attempts), 'requirement_count': len(checks), 'wait_counts': {w['stage']: len(w['waits']) for w in wait_traces}, 'usage_record_count': len(usage), 'summary': summary}, ensure_ascii=False, indent=2))
