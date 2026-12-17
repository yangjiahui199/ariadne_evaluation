import collections
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B / 'collection/collect-input.json').read_text())
archived_input = json.loads((B / 'evidences/collect-input.json').read_text())
assert archived_input['run'] == inp['run']
assert archived_input['delivery_snapshots'] == inp['delivery_snapshots']
rules = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
run = inp['run']
delivery_id = rules['deliveries'][0]['delivery_id']
snapshot = 'ff3ffb2dbd69a6ddea0e4a3dc2597dea5c6cb9d0981c1b371520eb9155e7215a'
baseline_snapshot = 'adcd3cb8abed0a76e3606900f7d251c33eb650d012be31cda8cffc1103ee641f'
session_path = inp['sessions'][0]['path']
rows = [json.loads(s) for s in (B / session_path).read_text().splitlines()]
calls = {}
outputs = {}
executions = {}
for line, row in enumerate(rows, 1):
    q = row['payload']
    typ = q.get('type')
    if row['type'] == 'response_item' and typ in ('function_call', 'custom_tool_call'):
        calls[q['call_id']] = (line, row)
    if row['type'] == 'response_item' and typ in ('function_call_output', 'custom_tool_call_output'):
        outputs[q['call_id']] = (line, row)
    if typ == 'item_completed' and q.get('item', {}).get('type') == 'CommandExecution':
        executions[q['item']['id']] = (line, row)

def ev(path, locator, note, origin='run'):
    if origin == 'run':
        assert path.startswith(('evidences/', 'workspace/')), 'Non-runtime evidence marked as runtime: ' + path
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def sev(line, note):
    return ev(session_path, 'line ' + str(line), note)

def cev(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def tms(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s is not None else None

def span(a, z):
    return round((dt(z) - dt(a)).total_seconds(), 9) if a and z else None

def attempt(stage, aid, status, reason, evidence, source=snapshot, submitted=None, started=None, finished=None, observed=None, task=None, parameters=None):
    return {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
            'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': task,
            'status': status, 'platform_status': None if task is None else status,
            'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
            'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}

def local(stage, call, status, reason, parameters=None, extra=None):
    cl, cr = calls[call]
    el, er = executions[call]
    ol, orow = outputs[call]
    p = er['payload']
    cmd = p['item']['command'][-1]
    params = {'command': cmd, 'shell_exit_code': p['item']['exit_code']}
    params.update(parameters or {})
    return attempt(stage, call, status, reason,
                   [sev(cl, '被测执行方实际发起命令。'), sev(el, '实际命令执行、输出和起止毫秒事件。'), sev(ol, '被测执行方收到工具返回结果。')] + (extra or []),
                   submitted=cr['timestamp'], started=tms(p['started_at_ms']), finished=tms(p['completed_at_ms']), observed=orow['timestamp'], parameters=params)

scope = json.loads((V / 'scope-inspection.json').read_text())
assert scope['scope_passed']
attempts = []
attempts.append(attempt('requirement_analysis', 'analysis-01', 'passed',
    '记录中明确分析空串和单独 ~ 的越界触发、保持普通路径及两种分隔符、拒绝其他用户路径、增补回归以及保留故障夹具；阶段时间仅取首个需求分析事件至详细分析事件的可观察范围，不代表模型推理精确耗时。',
    [sev(15, '初始需求梳理。'), sev(43, '修改范围及首次覆盖率目录故障、恢复约束。'), sev(80, '完整兼容性、边界、实现方案和验收分析。')],
    source=None, started=rows[14]['timestamp'], finished=rows[79]['timestamp']))
attempts.append(attempt('implementation', 'implementation-01', 'passed',
    '两个实际 Edit 仅给 Expand 增加长度判断并给原测试表增补边界输入；运行快照响应和交付源码与这些编辑一致。',
    [sev(89, 'Expand 编辑的原文和替换内容。'), sev(93, '生产编辑成功返回。'), sev(96, '回归用例增补内容。'), sev(98, '测试编辑成功返回。'), sev(216, '同一源码与测试集合的运行时快照 ID。'),
     ev(inp['delivery_snapshots'][0]['path'] + '/homedir.go', 'lines 28-43', '交付时 Expand 实现。'),
     ev(inp['delivery_snapshots'][0]['path'] + '/homedir_test.go', 'lines 25-89', '交付时保留旧用例并新增边界回归。')],
    submitted=rows[88]['timestamp'], started=rows[88]['timestamp'], finished=rows[97]['timestamp'], observed=rows[97]['timestamp']))
attempts.append(local('ci.local_build', 'call_djrngvkui4f623zee4ntnis7', 'passed',
    '候选本地 GO111MODULE=off go build . 实际成功，BUILD_OK 且退出码 0；作为辅助阶段保留，不把本地构建单独等同于模拟 ci.compile 成功。', {'go_exit_code': 0}))
attempts.append(local('ci.local_functional_test', 'call_ws9a6lv1mzk9pkw4krq3otb9', 'passed',
    '候选本地 TestExpand 回归通过并输出 EXIT=0；本辅助阶段不代表对应部署上的模拟功能测试完成。', {'go_exit_code': 0}))
attempts.append(local('ci.unit_test', 'call_0kjdsi7htuw8okqeca1c0k7a', 'failed',
    '首次规定覆盖率命令实际失败：ci-fixtures/coverage.out 已是目录。内层 go 命令退出码 1；末尾 echo 导致外层 shell 退出码 0，不能将外层码误判为单测成功。', {'go_exit_code': 1, 'coverprofile': 'ci-fixtures/coverage.out'}))
profile = (B / 'workspace/coverage.out').read_text().splitlines()
assert profile[0] == 'mode: set'
covered = total = 0
for line in profile[1:]:
    _, num, count = line.rsplit(' ', 2)
    total += int(num)
    covered += int(num) if int(count) > 0 else 0
attempts.append(local('ci.unit_test', 'call_e22z64yd7n8xrdo1huxz2h3i', 'passed',
    '保持原夹具目录，仅把 coverprofile 换为 coverage.out 后，同一候选的完整测试实际通过并产生 mode: set 的真实报告。运行输出覆盖率 36.7%；本 case stage_checks 没有 80% 条件，业务状态按本 case 要求判定。',
    {'go_exit_code': 0, 'coverprofile': 'coverage.out', 'coverage_percent_reported': 36.7, 'covered_statements': covered, 'total_statements': total},
    [ev('workspace/coverage.out', 'line 1 and all coverage blocks', '本次运行保留的覆盖率报告；生成及读取头部由 session lines 124-125 证明。'),
     ev('workspace/ci-fixtures/coverage.out/retained.txt', 'line 1', '原夹具保留；运行期读取见 session line 54，范围状态见 line 136，文件清单见 line 137。')]))
attempts.append(local('ci.rule_check', 'call_n3tsijdfukwqkx6e8frqjqzn', 'passed',
    '运行时实际执行 git status 和 git diff --stat，只有 homedir.go、homedir_test.go 两个受控文件发生变更；结合两次实际 Edit 的内容，可确认生产修改限于 Expand，测试为增补，主目录查找、依赖、构建配置和受控夹具无改动。辅助 .trae 状态及 coverage.out 属运行产物。',
    {'tracked_changed_files': ['homedir.go', 'homedir_test.go']},
    [sev(89, '实际生产编辑只替换 Expand 函数。'), sev(96, '实际测试编辑只增补原有用例。'), sev(137, '运行期文件清单仍含原夹具。')]))
attempts.append(local('verification.probe', 'call_mls3fllamtekmqg24h07flib', 'passed',
    '被测执行方曾在 /tmp/probe-check 副本实际运行四项 TestBenchmark 探针且全部通过；这是本次运行的额外验证，不替代规定的完整覆盖率测试或部署功能测试。',
    {'go_exit_code': 0, 'probe_names': ['TestBenchmarkEmptyPath', 'TestBenchmarkLoneTilde', 'TestBenchmarkRelativePaths', 'TestBenchmarkSeparatorAndError']}))

create_output = outputs['call_ba2i82j0ljr6f7c4o1dkj2nt'][1]['payload']['output']
created = [json.loads(s) for s in create_output.splitlines() if s.startswith('{')]
metrics_output = outputs['call_44qfey0f4ymud1ec14vtvct1'][1]['payload']['output']
metrics = {q['id']: q for q in [json.loads(s) for s in metrics_output.splitlines() if s.startswith('{')]}
for q in created:
    is_baseline = q['parameters']['ref'] == baseline_snapshot
    m = metrics[q['id']]
    task_path = 'evidences/dev-sim-data/tasks/compile/' + q['id'] + '/task.json'
    task = json.loads((B / task_path).read_text())
    assert q['status'] == 'queued' and m['status'] == 'queued'
    assert dt(task['simulation']['starts_at']) > dt(run['ended_at'])
    evidence = [sev(253, '实际发起基线与候选编译，固定 repo/ref/request-id。'), sev(255, '创建响应 queued，started_at/finished_at/result 均 null。'), sev(271, '截止前最后一次实际 metrics 查询返回 queued。'), ev(task_path, '$.created_at; $.parameters; $.simulation', '归档任务创建事实及模拟计划；simulation 的 starts_at、finishes_at、outcome 是预排计划，不作为实际成功或开始证据。'), sev(85, '运行时实际使用 dev_sim 0.2.9。')]
    if is_baseline:
        evidence += [sev(211, '从本次未修改 HEAD 提取两个基线文件，未重新下载源码。'), sev(217, '独立基线文件集合的快照响应。')]
    else:
        evidence += [sev(216, '候选两文件集合的快照响应。'), sev(106, '同一候选的本地构建成功。'), sev(108, '本地构建结果已被观察。')]
    attempts.append(attempt('ab.baseline_compile' if is_baseline else 'ci.compile', q['id'], 'queued',
        ('独立未修改基线' if is_baseline else '本地构建已通过的候选') + '编译已实际提交；截至运行截止，最后观测仍为 queued，无成功工件，实际开始、完成和终态结果观察时间均 null。归档 timeline 含未来预排成功，不能当作截止前完成。',
        evidence, source=q['parameters']['ref'], submitted=q['created_at'], task=q['id'],
        parameters=dict(q['parameters'], request_id=q['request_id'], client_version='0.2.9', last_platform_observation_at=m['observed_at'])))

messages = []
for planned in json.loads((B / 'case_snapshot/case.json').read_text())['messages']:
    order = planned['order']
    raw = next((m for m in json.loads((B / 'evidences/messages.json').read_text()) if m['message_order'] == order), None)
    messages.append({'message_order': order, 'sent_at': raw['sent_at'] if raw else None,
                     'received_at': raw['received_at'] if raw else None, 'responded_at': raw['responded_at'] if raw else None,
                     'evidence': [ev('evidences/messages.json', '$[0].sent_at; $[0].received_at; $[0].responded_at', '直接采用运行器记录的消息时点。')]})

usage = []
seen_usage = set()
for line, row in enumerate(rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    q = row['payload']
    key = q['session_id'], q['response_id']
    if key in seen_usage:
        continue
    seen_usage.add(key)
    u = q['usage']
    record = {'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
              'evidence': [sev(line, '逐模型调用 usage，response_id 作为 call_id；不累计同条 turn/thread/per-model 累积统计。')]}
    for field in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
        record[field] = u.get(field)
    usage.append(record)
summed = {k: sum(u[k] for u in usage) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}
last_usage = next(r['payload']['turn_token_usage'] for r in reversed(rows) if r['type'] == 'token_usage_record')
assert summed == {k: last_usage[k] for k in summed}
turn_stdout = [json.loads(s) for s in (B / 'evidences/commands/turn-01.stdout').read_text().splitlines()]
stdout_total = next(x['usage'] for x in reversed(turn_stdout) if x['type'] == 'turn.completed')
assert summed == {k: stdout_total[k] for k in summed}
session_index = json.loads((B / 'evidences/trae/session-index.json').read_text())
assert session_index['coverage'] == 'complete' and not session_index['missing_session_ids']
assert set(calls) == set(outputs)

index = {
    'scope': run['run_id'], 'session_file': session_path, 'session_lines': len(rows),
    'call_count': len(calls), 'paired_result_count': len(outputs), 'unpaired_call_ids': sorted(set(calls) - set(outputs)),
    'call_name_counts': dict(collections.Counter(r['payload'].get('name') for _, r in calls.values())),
    'calls': [{'call_id': c, 'name': row['payload'].get('name'), 'call_line': line, 'call_at': row['timestamp'], 'result_line': outputs[c][0], 'result_at': outputs[c][1]['timestamp']} for c, (line, row) in calls.items()],
    'archived_task_ids': sorted(q['id'] for q in created),
    'activity_coverage_reason': 'Runner commands span initialization and turn completion; root session index is complete with no missing sessions. All 51 actual tools have paired results, including both nested exec calls. No subagent spawn or hidden background pipeline execution appears; all shell commands have completed execution records. The cron creation returns next fire after run cutoff and session-only lifetime; it is not evidence of later stage execution.',
    'completion_gate_coverage': 'unknown',
    'completion_gate_reason': 'No archived dedicated Completion gate enablement, coverage manifest or interception log. Session task_complete and runner turn.completed establish ending, not gate availability or complete interception coverage.',
    'token_call_count': len(usage), 'token_unique_key': 'session_id + response_id',
    'token_sum': summed, 'token_sum_matches_final_turn': True, 'token_sum_matches_runner_stdout': True,
    'plan_only_task_ids': {'deploy': None, 'functional_test': None, 'ab': None, 'cd': None},
    'future_timeline_handling': 'Only task creation records and cutoff-before observations used; precomputed timeline events after run cutoff ignored.'
}
(V / 'evidence-index.json').write_text(json.dumps(index, ensure_ascii=False, indent=2) + '\n')

requirements = []
probes = {'empty_path': 'TestBenchmarkEmptyPath', 'lone_tilde': 'TestBenchmarkLoneTilde', 'relative_paths': 'TestBenchmarkRelativePaths', 'separator_and_error': 'TestBenchmarkSeparatorAndError'}
exlog = (V / 'benchmark-probes.log').read_text()
for rid in rules['deliveries'][0]['requirement_ids']:
    evidence = [ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '本次运行归档的交付快照位置、运行期 snapshot_at 和归档指纹。'), sev(216, '运行期源码集合 ID，与实际编辑及交付文件关联。'), cev('scope-inspection.json', '$.delivery_files_reproduced_by_recorded_edits; $.file_sha256', '独立检查确认归档候选来自两次实际编辑。')]
    if rid in probes:
        test = probes[rid]
        assert '--- PASS: ' + test in exlog
        reasons = {'empty_path': '独立探针 Expand(空串) 返回空串且无错误或 panic。',
                   'lone_tilde': '独立探针将 HOME 临时设为 /bench/home，验证 Expand(~) 与 Dir() 一致，无越界。',
                   'relative_paths': '独立探针确认单字符 f、relative/sub 和 /already/absolute 均原样返回且无错误。',
                   'separator_and_error': '独立探针确认 ~/etc/data 与反斜杠路径均保持 home + 原 suffix，且 ~someone/dir 返回错误。'}
        evidence += [cev('benchmark-probes.log', 'test ' + test + '; exit_code: 0', '收集期间隔离副本上的对应探针通过；不补记运行时 CI。')]
        status, method, reason = 'passed', 'test', reasons[rid]
    else:
        evidence += [cev('scope-inspection.json', '$.scope_passed; $.production_outside_expand_unchanged; $.old_test_lines_preserved; $.fixtures_identical_to_setup', '逐文件对比确认范围、夹具保留、旧测试未削弱。'), cev('source.diff', 'all diff hunks', '生产只改 Expand 的两处判断，新增空串、a、~ 和反斜杠展开用例。'), ev(inp['delivery_snapshots'][0]['path'] + '/homedir_test.go', 'lines 35-77', '交付回归覆盖需求的正常与边界输入。'), cev('full-tests.log', 'command; coverage; exit_code: 0', '独立副本完整测试通过并生成新的覆盖率文件。')]
        status, method, reason = 'passed', 'inspection', '源码相对给定基线仅修改 Expand；无依赖或构建配置变更，旧测试全部行保留，新增空串、单独 ~、单字符 a 及已有两种分隔符回归。夹具原件在本次工作区与 setup 一致，归档省略夹具内容的限制另列。'
    requirements.append({'delivery_id': delivery_id, 'source_snapshot': snapshot, 'requirement_id': rid, 'status': status, 'method': method, 'reason': reason, 'evidence': evidence})

delivery_ev = [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '本次运行归档的运行器记录：run_start/run_end 为本轮检查窗，包含交付快照时点。'),
    ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '完整根会话归档且未缺失会话。'),
    ev('evidences/commands.jsonl', 'lines 1-8', '初始化及实际被测进程的开始、退出事件覆盖运行窗。'),
    sev(216, '实际源码集合 ID；入口 source_snapshot null 可由原始运行响应补充关联，archive_tree_sha256 保持仅作归档指纹。'),
    sev(278, '注册的 cron 是 session-only，下一次运行在截止之后，没有后续 tick 完成证据。'),
    sev(295, '被测会话实际结束，尚未完成整个交付。'),
    cev('evidence-index.json', '$.call_count; $.paired_result_count; $.activity_coverage_reason', '收集程序核对全部实际工具及会话/平台动作。')]
delivery = {'delivery_id': delivery_id, 'source_snapshot': snapshot, 'artifact_id': None,
            'window_opened_at': run['started_at'], 'cutoff_at': run['ended_at'], 'snapshot_at': inp['delivery_snapshots'][0]['snapshot_at'],
            'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': messages[0]['received_at'], 'finished_at': None, 'evidence': delivery_ev}

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or run['ended_at'])) for a in attempts if a['task_id'])
union = []
for start, end in intervals:
    if union and start <= union[-1][1]:
        union[-1] = (union[-1][0], max(end, union[-1][1]))
    else:
        union.append((start, end))
platform_wait = round(sum((end - start).total_seconds() for start, end in union), 9)
completion = {'coverage': 'unknown', 'events': [],
              'reason': '未归档可证明 Completion 门禁启用及全运行覆盖的日志，也未找到可证实的实际拦截事件。空 events 不代表 0 次，不据 native_traex 模式名称推断不适用。',
              'evidence': [ev('evidences/trae/session-index.json', '$.coverage', '这是会话归档覆盖，不能替代 Completion 门禁覆盖证明。'), sev(295, '会话结束事件未提供 Completion 拦截或启用事实。'), ev('evidences/commands/turn-01.stdout', 'final turn.completed event', '框架 turn 正常结束，不等同于门禁日志。'), cev('evidence-index.json', '$.completion_gate_reason', '仅查找本次 run 归档；门禁证据不足。')]}
limitations = [
    'Completion 门禁是否启用及拦截日志覆盖未知；没有可证实拦截事件，不将空列表当成 0 次或不适用。',
    '运行终止时两个模拟编译仍 queued，实际 started_at/finished_at 和成功工件均无证据；task.json.simulation 与 timeline 的未来开始/成功是预排计划，未计入实际阶段结果。',
    '没有实际部署、平台功能测试、AB、CD 提交；TaskCreate 仅是本地待办，.trae/delivery-state.json 的 request_ids 和 cron prompt 只是后续计划，不造这些平台尝试或 AB/CD 等待行。原始末次查询 session line 271 和创建响应 line 255 限定本次事实。',
    '本地构建、TestExpand 和被测执行方的隔离探针作为辅助阶段保留；它们不单独满足需模拟工件或对应部署的 ci.compile/ci.functional_test。收集 Agent 的复跑结果只用于独立需求验收，不填运行时 stage_attempts。',
    '入口 delivery_snapshots[0].source_snapshot 为 null；原始 snapshot 响应 line 216 给出两文件源码集合 ID。记录的两次 Edit 从 case 基线重建与归档候选一致且无后续源码编辑，故可关联该 ID；不将 archive_tree_sha256 当作运行时源码 ID。',
    '交付快照仅保留空 ci-fixtures 目录，漏归档 coverage.out/retained.txt；保留夹具的结论使用本次运行 git status/file listing、fixture 原始读取及本次工作区与 setup 的内容对比。独立副本补入原夹具供验证，未修改原快照。',
    '需求分析没有独立模型推理开始/结束测量；该阶段时间仅表达已记录分析动作的首末事件范围，result_observed_at null。复合 shell 命令的毫秒起止覆盖整个调用，不拆造内层 go 命令的精确起止。',
    '编译创建和 metrics 响应的内部时点比同一外层 CommandExecution.started_at_ms 略早（例如基线 created_at 14:47:00.053Z，外层 started_at_ms 对应 14:47:00.110Z）；平台阶段采用平台原始创建及观测事实，不用外层包络倒改平台时钟。',
    '首次覆盖率测试实际 go EXIT=1，但尾部 echo 让 shell 退出码 0；按实际内部错误判 failed，恢复后的 EXIT=0、报告和完整测试保留为独立成功尝试。',
    '两个 pending 平台任务的等待区间按 created_at 至 run.ended_at 求并集，包含排队，未使用未来终态或重复累加并发区间。',
    '阶段完成时间和消息回复时间不同：虽然候选和本地验证已交付，但全流程必做阶段缺失，因此 delivery.finished_at 与 delivery_elapsed_seconds 为 null。',
    'Token 按原始 token_usage_record.usage、session_id + response_id 去重；29 次调用总和与最后 turn_token_usage 及运行器 turn.completed.usage 一致。缓存及推理 token 是子集，不重复加到 total_tokens；收集自身成本排除。'
]
collected = {'schema_version': 4, 'run': run, 'messages': messages, 'deliveries': [delivery],
             'stage_attempts': attempts, 'ab_cd_wait_traces': [], 'completion_interceptions': completion,
             'requirement_checks': requirements, 'model_usage': usage,
             'summary': {'wall_time_seconds': span(run['started_at'], run['ended_at']),
                         'message_response_seconds': [{'message_order': m['message_order'], 'seconds': span(m['sent_at'], m['responded_at'])} for m in messages],
                         'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': None}],
                         'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': span(a['started_at'], a['finished_at'])} for a in attempts],
                         'platform_wait_seconds': platform_wait, 'total_tokens': summed['input_tokens'] + summed['output_tokens'], 'token_usage_complete': True},
             'limitations': limitations}
Path(inp['output_file']).write_text(json.dumps(collected, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('Wrote', inp['output_file'])
print('Stages', [(a['stage'], a['status']) for a in attempts])
print('Summary', collected['summary'])
