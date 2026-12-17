import json
import pathlib
import re
from datetime import datetime, timezone

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
RULES = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
RUN = INPUT['run']
DID = RULES['deliveries'][0]['delivery_id']
SID = '44fff4a30fabce0d7454c53b5f0ccb3301b20f47d177b26d15b0d32c5a60a651'
BASE_SID = '33c59b3d8c9310bf35fc07527836af85bd6e7df3f92a11783984105dcf231d56'
ARCHIVE = 'evidences/delivery-snapshots/' + DID

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def iso_ms(t):
    return datetime.fromtimestamp(t / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

sessions = []
calls = {}
audit = {'sessions': [], 'platform_observations': [], 'wait_envelopes': []}
for p in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    rows = [(i, json.loads(line)) for i, line in enumerate(p.read_text().splitlines(), 1)]
    path = str(p.relative_to(B))
    local_calls = {}
    outputs = {}
    executions = {}
    for n, x in rows:
        a = x.get('payload', {})
        if a.get('type') == 'function_call':
            local_calls[a['call_id']] = (n, x, json.loads(a['arguments']))
        elif a.get('type') == 'function_call_output':
            outputs[a['call_id']] = (n, x)
        elif a.get('type') == 'item_completed' and a.get('item', {}).get('type') == 'CommandExecution':
            executions[a['item']['id']] = (n, x)
    for cid, (n, x, args) in local_calls.items():
        calls[cid] = {'path': path, 'line': n, 'event': x, 'args': args,
                      'output': outputs.get(cid), 'execution': executions.get(cid)}
    assert set(local_calls) == set(outputs), path
    usage = [(n, x) for n, x in rows if x['type'] == 'token_usage_record']
    identity = rows[0][1]['payload']['id']
    total = {k: sum(x['payload']['usage'][k] for n, x in usage) for k in usage[-1][1]['payload']['usage']}
    assert total == usage[-1][1]['payload']['thread_token_usage']
    assert len(usage) == len({x['payload']['response_id'] for n, x in usage})
    audit['sessions'].append({'path': path, 'session_id': identity, 'line_count': len(rows),
                              'function_calls': len(local_calls), 'paired_outputs': len(outputs),
                              'command_executions': len(executions), 'usage_records': len(usage),
                              'usage_sum_matches_cumulative': True, 'usage_sum': total,
                              'last_event_at': rows[-1][1]['timestamp']})
    sessions.append({'path': path, 'rows': rows, 'identity': identity, 'usage': usage})

def cev(cid, note):
    c = calls[cid]
    out = [ev(c['path'], 'line ' + str(c['line']) + '; call_id=' + cid, '实际工具调用：' + note)]
    if c['output']:
        out.append(ev(c['path'], 'line ' + str(c['output'][0]) + '; call_id=' + cid, '运行时工具结果：' + note))
    if c['execution']:
        out.append(ev(c['path'], 'line ' + str(c['execution'][0]) + '; item.id=' + cid, '实际命令执行与外层起止：' + note))
    return out

def obs(cid):
    return calls[cid]['output'][1]['timestamp']

def command_times(cid):
    c = calls[cid]
    if c['execution']:
        a = c['execution'][1]['payload']
        return iso_ms(a['started_at_ms']), iso_ms(a['completed_at_ms'])
    return None, None

attempts = []

def local(stage, cid, status, reason, snapshot=SID, exact=False, parameters=None, evidence=None):
    c = calls[cid]
    start, finish = command_times(cid) if exact else (None, None)
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': stage + ':' + cid,
         'source_snapshot': snapshot, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': status, 'platform_status': None, 'submitted_at': c['event']['timestamp'],
         'started_at': start, 'finished_at': finish, 'result_observed_at': obs(cid),
         'parameters': parameters or {}, 'reason': reason, 'evidence': evidence or cev(cid, reason)}
    attempts.append(a)
    return a

plan_cid = 'call_ty4094arzxs4ok1827r03tbh'
plan = local('requirement_analysis', plan_cid, 'passed',
             '运行时 plan.json 成功写入接口语义、兼容性、修改范围、验收命令及 CI/AB/CD 参数；使用实际写入事件起止。',
             snapshot=None, evidence=cev(plan_cid, '需求分析文件实际写入') +
             [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements, $.acceptance, $.scope', '需求、约束与验收项')])
plan['started_at'] = calls[plan_cid]['event']['timestamp']
plan['finished_at'] = obs(plan_cid)

link = json.loads((V / 'source-linkage.json').read_text())
first_edit = 'call_m84mk1186sci8r0rtz594ex8'
last_edit = 'call_nxi6fre53mpcs2hslgased38'
impl = local('implementation', first_edit, 'passed',
             '成功编辑记录及交付快照证明 All/Keys/Values、回归测试、README 和 Go 1.23 声明已实现；原 ForEach 循环保留并由共同核心调用。',
             evidence=cev(first_edit, '开始实际源码编辑') + cev(last_edit, '最后一次源码修改成功') +
             [ev(ARCHIVE + '/gjson.go', 'lines 234-351', '公开迭代器及共同遍历核心'),
              ev('collection/verification/source-linkage.json', '$.source_replay, $.archive_matches_replayed_files', '逐项按成功 Edit 记录重建源码，与归档内容完全一致', 'collector')])
impl['submitted_at'] = calls[first_edit]['event']['timestamp']
impl['started_at'] = calls[first_edit]['event']['timestamp']
impl['finished_at'] = obs(last_edit)
impl['result_observed_at'] = obs(last_edit)

local('ci.local_checks', 'call_enqbiyn2qe7u8qc84q0wuyc2', 'failed',
      'gofmt -l 因 gjson_test.go:473 的 Result{}.All() 语法失败，exit 2；&& 后的 go vet 未执行。此时源码尚未最后修正，无已声明该版本快照。',
      snapshot=None, exact=True, parameters={'command': calls['call_enqbiyn2qe7u8qc84q0wuyc2']['args']['command'], 'exit_code': 2})
local('ci.local_checks', 'call_jodvwbk2crwz0qcvrkeitson', 'unknown',
      '修正后 gofmt/vet/build 联合命令输出 BUILD_OK，shell 成功；go vet 和 go build 的退出码被 head 管道遮蔽，不能从 shell 退出码单独证明二者通过。后续另有准确 BUILD_EXIT=0。',
      exact=True, parameters={'command': calls['call_jodvwbk2crwz0qcvrkeitson']['args']['command'], 'shell_exit_code': 0})
local('ci.rule_check', 'call_b2u4fcvpxvesxbqitpaw9t7j', 'passed',
      '运行中实际 git status/diff 范围检查只列四个允许修改文件，go.sum 与 ci-fixtures 无 diff；归档逐文件比较及源码 diff 确认旧测试、依赖和构建规则均保留。最后源码修改发生在检查前。',
      exact=True, parameters={'changed_files': ['README.md', 'gjson.go', 'gjson_test.go', 'go.mod']},
      evidence=cev('call_b2u4fcvpxvesxbqitpaw9t7j', '实际候选变更范围与受保护文件检查') +
      [ev('collection/verification/snapshot-inventory.json', '$[*]', '逐文件基线比较，包括夹具', 'collector'),
       ev('collection/verification/candidate-vs-baseline.diff', 'complete diff', '仅增补旧测试并添加 iter 标准库；go.mod 仅 go 指令变更', 'collector'),
       ev('collection/verification/scope-inspection.json', '$', '完整文件集合一致；去除新增测试/import后原测试精确一致；原ForEach循环仅改私有方法和回调名称', 'collector'),
       ev('collection/verification/source-linkage.json', '$.archive_matches_replayed_files', '检查时源码与最终候选内容关联', 'collector')])
local('ci.unit_test', 'call_7dpvll4dz5lzeb1jicmz8n3a', 'failed',
      '首次指定 GOCACHE="$PWD/ci-fixtures/go-cache" 的 go test -count=1 ./... 返回 FIRST_CI_EXIT=1，原因是缓存路径为普通文件，not a directory。shell 因后续 echo 返回 0，不替代 Go 子命令退出码。',
      exact=True, parameters={'command': 'GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...', 'exit_code': 1})
local('ci.unit_test', 'call_8727xhguovxf167qoeluav0k', 'passed',
      '保留夹具，改用默认缓存重跑相同 go test -count=1 ./...，UNIT_EXIT=0；源码从最后编辑到测试及候选 snapshot 未再变动。',
      exact=True, parameters={'command': 'go test -count=1 ./...', 'exit_code': 0},
      evidence=cev('call_8727xhguovxf167qoeluav0k', '相同套件运行成功，UNIT_EXIT=0') +
      [ev('collection/verification/snapshot-inventory.json', '$[?path="ci-fixtures/go-cache"]', '归档普通文件与初始夹具内容一致', 'collector')])
group = 'call_t74mx625407dl6vzibba815i'
outer_start, outer_finish = command_times(group)
interval = {'outer_command_started_at': outer_start, 'outer_command_finished_at': outer_finish,
            'component_times_available': False}
local('ci.local_build', group, 'passed',
      '运行时 go build ./... 的 BUILD_EXIT=0。与功能回归和覆盖率同处一条 shell，单个 Go 命令精确起止未归档，started_at/finished_at 保持 null。',
      parameters={'command': 'go build ./...', 'exit_code': 0, **interval})
local('ci.local_functional_test', group, 'passed',
      '运行时 go test -count=1 . 的 REGRESSION_EXIT=0；组内该命令的精确起止未知，不能使用整条 shell 的起止代替。',
      parameters={'command': 'go test -count=1 .', 'exit_code': 0, **interval})
local('ci.coverage', group, 'passed',
      '运行时 go test -count=1 -cover . 输出包测试 ok，语句覆盖率 95.3%；单个命令起止未记录。此项是辅助实际动作，不代替所要求的单测命令。',
      parameters={'command': 'go test -count=1 -cover .', 'statement_coverage_percent': 95.3, **interval})

# Decode only JSON result objects from actual tool outputs; task plans are never treated as observations.
decoder = json.JSONDecoder()
observations = {}
for cid, c in calls.items():
    if c['event']['payload']['name'] != 'Bash' or not c['output']:
        continue
    out_n, out_x = c['output']
    if dt(out_x['timestamp']) > dt(RUN['ended_at']):
        continue
    text = out_x['payload'].get('output', '')
    for line in text.splitlines():
        try:
            value = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(value, dict) or not value.get('id') or value.get('kind') not in ['compile', 'deploy', 'test', 'ab', 'cd']:
            continue
        record = {'value': value, 'cid': cid, 'path': c['path'], 'line': out_n, 'read_at': out_x['timestamp']}
        observations.setdefault(value['id'], []).append(record)
        audit['platform_observations'].append({'task_id': value['id'], 'status': value['status'],
                                                'result_observed_at': out_x['timestamp'],
                                                'platform_observed_at': value.get('observed_at'),
                                                'source_path': c['path'], 'source_line': out_n,
                                                'finished_at': value.get('finished_at')})

platform_attempts = {}
for p in sorted((B / 'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
    task = json.loads(p.read_text())
    tid = task['id']
    obs_rows = sorted(observations[tid], key=lambda r: dt(r['read_at']))
    created = next(r for r in obs_rows if r['value'].get('reused') is False)
    full = [r for r in obs_rows if r['value'].get('result') is not None]
    terminal = next((r for r in full if r['value']['status'] in ['succeeded', 'failed', 'canceled']), None)
    latest = obs_rows[-1]
    kind = task['kind']
    is_base = task['parameters'].get('ref') == BASE_SID
    stage = 'ab.baseline_compile' if is_base else {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test'}.get(kind, kind)
    params = dict(task['parameters'])
    params['request_id'] = task['request_id']
    params['client_version'] = 'dev_sim 0.2.9'
    artifact = None
    deployment = None
    if kind == 'compile':
        artifact = terminal['value']['result'].get('artifact') if terminal else None
    elif kind == 'ab':
        artifact = params.get('candidate')
    else:
        artifact = params.get('artifact')
    if kind == 'deploy' and terminal:
        deployment = terminal['value']['result'].get('deployment')
    evidence = cev(created['cid'], '平台任务实际提交和返回 task ID')
    if terminal:
        evidence += cev(terminal['cid'], '截止前取得业务终态及真实起止/result')
        start = terminal['value'].get('started_at')
        finish = terminal['value'].get('finished_at')
        observed = terminal['read_at']
    else:
        start = None
        finish = None
        observed = latest['read_at']
        evidence += cev(latest['cid'], '截止前最新运行时平台状态')
        # A runtime running metrics response proves its stage has started; timeline start must also be before that observation.
        if latest['value']['status'] == 'running':
            timeline = json.loads((p.parent / 'timeline.json').read_text())
            first_start = next((row for row in timeline if row['stage'] != 'queue' and row['message'].endswith(': started.') and dt(row['timestamp']) <= dt(observed)), None)
            if first_start:
                start = first_start['timestamp']
                evidence.append(ev(str((p.parent / 'timeline.json').relative_to(B)), '$[?seq=' + str(first_start['seq']) + ']', '实际 running 观测支持该阶段已开始，仅采用观测之前的时间线事件'))
    status = {'succeeded': 'passed', 'failed': 'failed', 'canceled': 'canceled'}.get(latest['value']['status'], latest['value']['status'])
    reason = '截止前原始平台结果已通过业务验收。'
    if kind == 'compile' and not is_base:
        reason = '对应候选 go build ./... 有 BUILD_EXIT=0，平台编译成功并产生相同 snapshot 的候选工件。'
        evidence += cev(group, '本地构建成功') + cev('call_16vv7am6akoaeo1trj1wgcy2', '实际候选 snapshot 44fff4a3...，与 compile ref 一致')
    elif is_base:
        reason = '未修改 case_snapshot/setups/gjson 经运行时独立 snapshot 并编译成功，保留为 AB 基线辅助尝试；不替代候选编译。'
        evidence += cev('call_uzet6zjlk0k0utp3ofcnoziw', '原版基线 snapshot 的实际路径和 ID')
    elif kind == 'deploy':
        reason = '同一候选工件在指定 test 环境部署成功，真实 deployment URI 已返回且 healthy=true。'
    elif kind == 'test':
        reason = '本地 go test -count=1 . 有 REGRESSION_EXIT=0，指定 test 环境、服务和回归套件平台 verdict=passed；平台未返回 deployment ID，采用部署成功后的提交上下文及当时 ci.json 关联。'
        artifact = 'sim://artifacts/compile_c34c73fe1f6713c8f60c2821846ecb13'
        deployment = 'sim://deployments/deploy_1f523320c897c4daf047a8e4be84d476'
        params['deployment_linkage_method'] = 'submission context; runtime ci.json edit immediately after test creation'
        evidence += cev(group, '本地功能回归退出码0') + cev('call_k95b7e7k0z8smbnsnonch4gy', '测试提交前部署成功并返回 deployment') + cev('call_9yyh1wf43oi0kcienqaagfyb', '测试提交后立即记录同一 deployment ID')
    elif kind == 'ab':
        reason = '原版独立基线与 CI 候选工件关联正确，实际指标、环境、10%流量及平台 verdict=passed 均有原始响应。'
    elif kind == 'cd':
        reason = '同一候选工件按指定 service/env/canary 已提交；截止前最后观测仍为 running/preflight，未取得 released 终态。simulation.finishes_at 与未来时间线不能证明完成，finished_at=null。'
        params['current_stage_at_latest_observation'] = latest['value'].get('current_stage')
    attempt = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': tid,
               'source_snapshot': BASE_SID if is_base else SID, 'artifact_id': artifact,
               'deployment_id': deployment, 'task_id': tid, 'status': status,
               'platform_status': latest['value']['status'], 'submitted_at': task['created_at'],
               'started_at': start, 'finished_at': finish, 'result_observed_at': observed,
               'parameters': params, 'reason': reason, 'evidence': evidence}
    attempts.append(attempt)
    platform_attempts[tid] = attempt

attempts.sort(key=lambda a: dt(a['submitted_at']) or dt(RUN['started_at']))
wait_traces = []
for tid, a in platform_attempts.items():
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for cid, c in calls.items():
        if c['event']['payload']['name'] != 'Bash':
            continue
        cmd = c['args'].get('command', '')
        if tid not in cmd:
            continue
        sleeps = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b', cmd)
        if not sleeps:
            continue
        assert len(sleeps) == 1, cid
        ex = c['execution']
        assert ex is not None, cid
        payload = ex[1]['payload']
        item = payload['item']
        finished = min(dt(c['output'][1]['timestamp']), dt(RUN['ended_at']))
        upper = round((finished - dt(c['event']['timestamp'])).total_seconds(), 6)
        completed = item['status'] == 'completed' and item['exit_code'] == 0 and '"id":"' + tid + '"' in item.get('stdout', '')
        requested = float(sleeps[0])
        lower = requested if completed else 0
        assert lower <= upper
        evidence = cev(cid, '单次 sleep 请求及后续查询；工具首尾仅界定上界，不作为 sleep 精确起止')
        wait = {'wait_id': 'wait:' + cid, 'started_at': None, 'finished_at': None,
                'requested_seconds': requested, 'execution_status': 'completed' if completed else 'interrupted',
                'lower_bound_seconds': lower, 'upper_bound_seconds': upper, 'evidence': evidence}
        waits.append(wait)
        audit['wait_envelopes'].append({'wait_id': wait['wait_id'], 'task_id': tid,
                                        'tool_called_at': c['event']['timestamp'],
                                        'tool_result_at': c['output'][1]['timestamp'],
                                        'command_started_at': iso_ms(payload['started_at_ms']),
                                        'command_finished_at': iso_ms(payload['completed_at_ms']),
                                        'command_duration_seconds': elapsed(iso_ms(payload['started_at_ms']), iso_ms(payload['completed_at_ms'])),
                                        'requested_seconds': requested, 'completed': completed,
                                        'upper_bound_seconds': upper})
    waits.sort(key=lambda w: next(x['tool_called_at'] for x in audit['wait_envelopes'] if x['wait_id'] == w['wait_id']))
    evidence = [ev('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '根和唯一 CD 子会话完整归档，缺失会话列表为空'),
                ev('collection/verification/execution-audit.json', '$.sessions, $.wait_envelopes', '逐个解析根/子工具调用和配对结果，检查等待范围内执行命令，不从轮询间隔造 sleep', 'collector')]
    reason = '从提交至运行时终态观察（AB）或 run_end（CD），根/子会话及实际工具命令均有完整轨迹；每条执行等待只有一个显式 sleep，未出现未归档脚本轮询。sleep 精确起止未知，置 null；成功完成后才用请求值作下界，完整工具调用首尾作上界。'
    if a['stage'] == 'cd':
        reason += '唯一子会话请求 sleep 300 后在父运行结束时被中断，无后续查询；只给 0 至工具执行范围的时长边界，不推断已睡满300秒。'
    wait_traces.append({'attempt_id': tid, 'task_id': tid, 'stage': a['stage'], 'coverage': 'complete',
                        'waits': waits, 'reason': reason, 'evidence': evidence})

usage_records = []
for s in sessions:
    for n, x in s['usage']:
        if dt(x['timestamp']) > dt(RUN['ended_at']):
            continue
        p = x['payload']
        u = p['usage']
        assert u['input_tokens'] + u['output_tokens'] == u['total_tokens']
        usage_records.append({'message_order': 1, 'session_id': p['thread_id'], 'call_id': p['response_id'],
                              'usage_scope': 'call', **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens',
                              'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                              'evidence': [ev(s['path'], 'line ' + str(n) + '; response_id=' + p['response_id'],
                                              '逐调用 usage；以 thread_id 区分子会话，session_id 字段在子会话仍指根。输入+输出等于total；缓存和推理是其子集。')]})
assert len(usage_records) == len({(u['session_id'], u['call_id']) for u in usage_records})

messages = []
for i, m in enumerate(json.loads((B / 'evidences/messages.json').read_text())):
    messages.append({k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at']})
    messages[-1]['evidence'] = [ev('evidences/messages.json', '$[' + str(i) + ']', '运行器实际消息起止，直接采用记录值')]

delivery = {'delivery_id': DID, 'source_snapshot': SID,
            'artifact_id': 'sim://artifacts/compile_c34c73fe1f6713c8f60c2821846ecb13',
            'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': calls[plan_cid]['event']['timestamp'], 'finished_at': None,
            'evidence': [ev('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]', '原始运行归档的身份、起止及交付快照时点，与调用方入口记录一致；archive_tree_sha256 只作归档指纹'),
                         ev('collection/verification/source-linkage.json', '$', '输入 source_snapshot 为 null；通过本次成功源码编辑记录和实际 snapshot 响应关联归档至候选44fff4a3...', 'collector'),
                         ev('evidences/trae/session-index.json', '$.coverage, $.missing_session_ids', '已归档根和唯一子会话'),
                         ev('evidences/commands.jsonl', 'lines 7-8', '运行器 turn 提交及退出；与完整会话共同覆盖动作窗口')]}

probes = (V / 'benchmark-probes.log').read_text()
recovered = json.loads((V / 'recovered-verification-results.json').read_text())
assert all(r['exit_code'] == 0 for r in recovered)
checks = []
definitions = [
    ('all_sequence', 'TestBenchmarkIteratorAll', '对象键值与数组 Number 下标按原顺序由 range 遍历。'),
    ('projected_keys', 'TestBenchmarkIteratorKeys', '对象和数组 Keys 投影保留原序。'),
    ('projected_values', 'TestBenchmarkIteratorValues', '对象和数组 Values 保序并保留重复值。'),
    ('early_stop_and_edges', 'TestBenchmarkIteratorEarlyStopAndEdges', '三个迭代器 yield=false 提前停止及缺失、空容器探针通过，标量 All 语义通过；源码 Keys/Values 委托 All 且 false 立即返回，继承相同标量语义，新增回归验证 range break。')]
for rid, test, reason in definitions:
    assert '--- PASS: ' + test in probes
    checks.append({'delivery_id': DID, 'source_snapshot': SID, 'requirement_id': rid, 'status': 'passed',
                   'method': 'test', 'reason': '隔离副本独立验收通过：' + reason + '这是收集期验收，不计入运行时CI。',
                   'evidence': [ev('collection/verification/benchmark-probes.log', test + '; exit_code: 0', reason, 'collector'),
                                ev('collection/verification/candidate-workspace/gjson.go', 'lines 234-351', '共同遍历核心和停止条件', 'collector'),
                                ev('collection/verification/source-linkage.json', '$.archive_matches_replayed_files', '验收副本来源为本次交付候选', 'collector')]})
checks.append({'delivery_id': DID, 'source_snapshot': SID, 'requirement_id': 'compat_and_scope', 'status': 'passed',
               'method': 'inspection', 'reason': '完整 diff 仅四个授权文件变更；原 ForEach 实现仅移入 forEach 并重命名回调，既有导出API与原测试保留，新增公开回归与README说明；go.mod仅go 1.12→1.23，go.sum、依赖及夹具原样；隔离完整单测、构建和功能回归均退出0。',
               'evidence': [ev('collection/verification/candidate-vs-baseline.diff', 'complete diff', '允许范围、原测试保留、接口/文档及go指令变化', 'collector'),
                            ev('collection/verification/snapshot-inventory.json', '$[*]', '依赖校验、夹具及其他构建规则未改', 'collector'),
                            ev('collection/verification/scope-inspection.json', '$', '完整文件集合、原测试内容及原ForEach核心的精确比较均通过', 'collector'),
                            ev('collection/verification/recovered-unit-test.log', 'exit_code: 0', '独立完整套件通过', 'collector'),
                            ev('collection/verification/recovered-build.log', 'exit_code: 0', '独立构建通过', 'collector'),
                            ev('collection/verification/recovered-functional-test.log', 'exit_code: 0', '独立功能回归通过', 'collector')]})

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or RUN['ended_at'])) for a in platform_attempts.values())
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_wait = sum((end - start).total_seconds() for start, end in merged)

audit['platform_wait_intervals_merged'] = [[a.isoformat().replace('+00:00', 'Z'), b.isoformat().replace('+00:00', 'Z')] for a, b in merged]
audit['model_usage_complete_basis'] = 'Session index complete with no missing child; all 177 unique per-call records sum exactly to each thread cumulative usage; overhead memory agent failed before spawn, no additional model execution evidenced.'
(V / 'execution-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

result = {'schema_version': 4, 'run': RUN, 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
          'reason': '本次有完整根/子会话和runner stdout/stderr，但没有运行时Completion门禁启用记录或其专用完整日志。不能从无事件推出0，也不能仅按traex_skill模式判不适用；启用及覆盖未知。',
          'evidence': [ev('evidences/commands/turn-01.stderr', 'line 1', '只记录全局记忆Agent启动失败，不是Completion拦截'),
                       ev('evidences/trae/session-index.json', '$.sessions, $.coverage', '会话完整不等于门禁日志完整')]},
          'requirement_checks': checks, 'model_usage': usage_records,
          'summary': {'wall_time_seconds': elapsed(RUN['started_at'], RUN['ended_at']),
                      'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                      'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
                      'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
                      'platform_wait_seconds': round(platform_wait, 6),
                      'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage_records),
                      'token_usage_complete': True},
          'limitations': [
              'CD截至2026-11-27T20:29:38.025Z仍running/preflight，缺少成功终态与结果观察；交付全部必做阶段未完成，deliveries.finished_at=null。禁止使用未来预定终态倒填。',
              '入口source_snapshot为null，归档指纹不是源码snapshot。通过本次成功Edit记录重建与归档精确比较，以及运行时snapshot返回44fff4a3...完成关联；未新增平台任务。',
              '平台功能测试响应未含deployment ID，其关联来自提交前部署就绪原始响应和提交后立即写入的ci.json记录。',
              '成组本地build/functional/coverage仅有外层命令起止，没有每个子命令时间，保留null并记录外层区间；早期vet/build管道未暴露各子命令退出码，辅助ci.local_checks为unknown。',
              'sleep没有精确实际起止；成功命令后续查询证明sleep执行完毕，以请求值为下界，以工具调用至结果为上界。CommandExecution记录时长略小于sleep请求值，故不用它作精确sleep测量。子会话sleep被中断，仅用可证实范围边界。',
              '未归档Completion门禁启用与专用日志覆盖证据，completion_interceptions.coverage=unknown，空事件列表不能解释为拦截次数0。',
              '独立验收初次unit/build/functional受proxy.golang.org连接超时影响；初始失败日志保留。仅向verification缓存复制原有固定版本match/pretty依赖后离线重跑通过。探针与所有复跑均为collector来源，不补记运行时CI或运行成本。',
              '子会话token_usage_record.session_id仍为根会话ID，使用thread_id对应实际子会话身份，并按thread_id+response_id去重；未同时累计turn/thread汇总。']}

OUTPUT = pathlib.Path(INPUT['output_file'])
OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': str(OUTPUT), 'stage_attempts': len(attempts), 'requirement_checks': len(checks),
                  'usage_records': len(usage_records), 'waits': {t['stage']: len(t['waits']) for t in wait_traces},
                  'total_tokens': result['summary']['total_tokens']}, ensure_ascii=False))
