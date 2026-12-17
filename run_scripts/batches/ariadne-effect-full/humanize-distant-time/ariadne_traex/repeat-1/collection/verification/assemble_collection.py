import collections
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
SCORING = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
RUN = INPUT['run']
DID = 'humanize-distant-time'
SOURCE = '405cd71b4dff6f33b0bdf37db36cbf2f87eb95d2d9877f914e48c656585dd77d'
BASE_SOURCE = 'c6c168aba21fd44f2dae5b36c45e05d19ca89e5f95d1ffc9f219ed9759293eed'
ARTIFACT = 'sim://artifacts/compile_ea6addfe49b37adc0d7fd21a2900ac87'
DEPLOYMENT = 'sim://deployments/deploy_a243d1f1ab9ff0383677b7ac0882cf9d'
ARI = next((B / 'evidences/ariadne/sessions').glob('*'))
AP = str(ARI.relative_to(B))


def read(rel):
    return json.loads((B / rel).read_text())


def time(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def seconds(a, b):
    return round((time(b) - time(a)).total_seconds(), 6) if a and b else None


def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def event_ev(x, note):
    return ev(x['path'], f"line {x['line']}", note)


records = []
session_audit = []
usage = []
command_items = {}
for f in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    path = str(f.relative_to(B))
    rows = [json.loads(l) for l in f.open()]
    sid = next(d['payload']['session_id'] for d in rows if d['type'] == 'session_meta')
    session_audit.append({'session_id': sid, 'path': path, 'records': len(rows),
                          'ordinal_contiguous': [d['ordinal'] for d in rows] == list(range(len(rows)))})
    for n, d in enumerate(rows, 1):
        if time(d['timestamp']) > time(RUN['ended_at']):
            continue
        p = d.get('payload', {})
        if p.get('type') in ('function_call', 'function_call_output', 'custom_tool_call', 'custom_tool_call_output'):
            records.append({'path': path, 'line': n, 'timestamp': d['timestamp'], 'payload': p})
        if d['type'] == 'event_msg' and p.get('type') == 'item_completed':
            item = p.get('item', {})
            if item.get('type') == 'CommandExecution':
                command_items[item['id']] = {'item': item, 'path': path, 'line': n, 'timestamp': d['timestamp']}
        if d['type'] == 'token_usage_record':
            u = p['usage']
            usage.append({'message_order': 1, 'session_id': sid, 'call_id': p['turn_id'] + ':' + p['response_id'],
                          'usage_scope': 'call', **{k: u.get(k) for k in (
                              'input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens',
                              'output_tokens', 'reasoning_output_tokens')},
                          'evidence': [ev(path, f'line {n}, $.payload.usage',
                                          '原始逐调用 token_usage_record；call_id 用 turn_id:response_id 区分恢复后重新编号的响应；缓存与推理为输入/输出子集，不重复相加。')]})
calls = [x for x in records if x['payload']['type'] in ('function_call', 'custom_tool_call')]
outputs = {x['payload']['call_id']: x for x in records
           if x['payload']['type'] in ('function_call_output', 'custom_tool_call_output')}
calls.sort(key=lambda x: time(x['timestamp']))


def args(c):
    try:
        return json.loads(c['payload'].get('arguments', '{}'))
    except json.JSONDecodeError:
        return {}


def output(c):
    return outputs.get(c['payload']['call_id'])


def find_call(predicate):
    return next(c for c in calls if predicate(c, args(c)))


def json_objects(s):
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(s):
        start = s.find('{', pos)
        if start < 0:
            break
        try:
            obj, end = decoder.raw_decode(s[start:])
            yield obj
            pos = start + end
        except json.JSONDecodeError:
            pos = start + 1


attempts = []


def attempt(stage, aid, reason, evidence, source=SOURCE, **kwargs):
    d = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': None, 'deployment_id': None,
         'task_id': None, 'status': 'passed', 'platform_status': None,
         'submitted_at': None, 'started_at': None, 'finished_at': None,
         'result_observed_at': None, 'parameters': {}, 'reason': reason, 'evidence': evidence}
    d.update(kwargs)
    attempts.append(d)
    return d


plan_call = find_call(lambda c, a: c['payload'].get('name') == 'Write'
                      and a.get('file_path', '').endswith('/requirement-plans/logs/analysis.log'))
plan_out = output(plan_call)
attempt('requirement_analysis', 'analysis-001',
        '归档 plan.json/plan.md 明确列出功能、兼容性、范围、验收、CI/AB/CD 参数和依赖；日志有缺陷定位。分析起止没有业务阶段精确事件，保留 null。',
        [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements, $.acceptance, $.todos',
            '需求、验收与 TODO 映射；字段以归档文件为准。'),
         ev('evidences/dev-flow/requirement-plans/logs/analysis.log', 'lines 1-33', '需求、范围、兼容性和验收分析实物。'),
         event_ev(plan_out, '执行方写入并观察到分析记录。')],
        source=None, result_observed_at=plan_out['timestamp'])

edits = [c for c in calls if c['payload'].get('name') == 'Edit'
         and args(c).get('file_path', '').endswith(('/src/humanize/time.py', '/tests/test_time.py'))]
attempt('implementation', 'implementation-001',
        '候选源码使用 abs(timedelta)，避免通过 datetime 取绝对值；超大 timedelta 的参考日期越界时回退，方向按原始符号决定；新增边界测试。实际 Edit 与归档候选 diff 相符。整体实现业务起止未精确归档，不使用外层节点时间。',
        [event_ev(edits[0], '首次生产代码 Edit。'), event_ev(output(edits[-1]), '最后一次测试 Edit 成功。'),
         ev('evidences/dev-flow/implementations/changes.diff', 'lines 1-80', '运行期间归档的实现及新增测试差异。'),
         ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot, $.test_snapshot', '候选的运行时源码和测试标识。'),
         ev('collection/verification/candidate.diff', 'entire file', '归档候选相对 case 基线的独立源码比对。', 'collector')],
        submitted_at=edits[0]['timestamp'], result_observed_at=output(edits[-1])['timestamp'])

rule = find_call(lambda c, a: 'git diff --name-only' in a.get('command', '')
                and '17:01:' in c['timestamp'])
clean = find_call(lambda c, a: 'rm -f .coverage' in a.get('command', '')
                 and 'dev_sim snapshot' in a.get('command', ''))
attempt('ci.rule_check', 'rule-check-001',
        '实际检查 git diff --stat/--name-only 及完整差异，生产仅 time.py、测试仅追加；运行时 review manifest 发现临时 .coverage，移除后恢复声明 review snapshot。保护的项目文件与 case 基线一致。精确业务起止未知。',
        [event_ev(rule, '实际变更范围命令。'), event_ev(output(rule), '仅两个允许文件、原有测试零删除。'),
         event_ev(output(clean), '清理临时覆盖率文件后 review snapshot 恢复 c6dc03...。'),
         ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$', '范围、保护文件与追加测试检查报告。'),
         ev('collection/verification/scope-inspection.json', '$', '独立比对受保护文件及原有测试 AST。', 'collector')],
        submitted_at=rule['timestamp'], result_observed_at=output(clean)['timestamp'])

# Every actual local test/build invocation is retained. Local compile/regression
# attempts are auxiliary stages; they do not substitute for simulated CI tasks.
local_actions = []
for c in calls:
    cmd = args(c).get('command', '')
    if not cmd or "python3 - <<" in cmd or c['payload'].get('name') != 'Bash':
        continue
    matches = list(re.finditer(r'python3 -m (pytest -q tests/test_time\.py(?: tests/test_number\.py)?|compileall -q src/humanize)', cmd))
    if not matches:
        continue
    o = output(c)
    text = re.sub(r'\x1b\[[0-9;]*m', '', o['payload']['output']) if o else ''
    passed_counts = re.findall(r'(\d+) passed in [0-9.]+s', text)
    pytest_index = 0
    for match in matches:
        invocation = match.group(0)
        suffix = cmd[match.end():].split('&&', 1)[0].split(';', 1)[0]
        if match.group(1).startswith('compileall'):
            stage = 'ci.local_compile'
            success = bool(re.search(r'compileall (?:OK|exit=0)', text))
            count = None
        else:
            stage = 'ci.local_functional_test' if 'test_number.py' in invocation else 'ci.unit_test'
            count = int(passed_counts[pytest_index]) if pytest_index < len(passed_counts) else None
            pytest_index += 1
            success = count is not None
        local_actions.append({'stage': stage, 'command': invocation + suffix, 'call': c, 'output': o, 'passed': count})
        idx = len(local_actions)
        aid = f'local-action-{idx:03d}'
        evidence = [event_ev(c, '实际本地命令、PYTHONPATH 和重定向方式。')]
        if o:
            evidence.append(event_ev(o, '运行期间返回的测试/编译结果。'))
        if idx >= 4:
            evidence.append(ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot',
                               '源码 Edit 后未再次修改 time.py，后续源码快照一致；早期未修改候选的快照未知。'))
        params = {'command': invocation + suffix, 'tool_call_id': c['payload']['call_id']}
        if count is not None:
            params['passed_tests'] = count
        if 'unit exit=0' in text:
            params['explicit_exit_code'] = 0
        reason = '保留实际本地执行。'
        reason += f' 返回 {count} passed。' if count is not None else ' 返回 compileall 成功标记。'
        reason += ' 工具调用含目录、环境、管道或多个命令；无精确子命令起止，started_at/finished_at 为 null，返回时间仅用于 result_observed_at。'
        if stage != 'ci.unit_test':
            reason += ' 辅助本地阶段，不代替模拟编译/功能测试。'
        attempt(stage, aid, reason, evidence,
                source=None if time(c['timestamp']) < time(edits[0]['timestamp']) else SOURCE,
                status='passed' if success else 'unknown', submitted_at=c['timestamp'],
                result_observed_at=o['timestamp'] if o else None, parameters=params)

platforms = [
    ('ci.compile', 'ci-tests/compile/attempts/0001'),
    ('ci.deploy', 'ci-tests/deploy/attempts/0001'),
    ('ci.functional_test', 'ci-tests/functional-test/attempts/0001'),
    ('ab.baseline_compile', 'experiments/baseline-compile'),
    ('ab', 'experiments/attempts/0001'),
    ('cd', 'releases/attempts/0001'),
]
platform_observations = {}
for stage, folder in platforms:
    root = 'evidences/dev-flow/' + folder
    get = read(root + '/get.json')
    tid = get['id']
    observations = []
    for c in calls:
        cmd = args(c).get('command', '')
        if tid not in cmd or not re.search(r'dev_sim (compile|deploy|test|ab|cd) (get|metrics|logs)', cmd):
            continue
        o = output(c)
        if not o:
            continue
        for obj in json_objects(o['payload']['output']):
            if isinstance(obj, dict) and obj.get('id') == tid and obj.get('status') == 'succeeded':
                observations.append(o)
                break
    observed = min(observations, key=lambda x: time(x['timestamp']))
    platform_observations[tid] = observed
    evidence = [ev(root + '/create.json', '$', '原始创建响应及真实参数；不使用预定成功作为完成证据。'),
                ev(root + '/get.json', '$.status, $.created_at, $.started_at, $.finished_at, $.result',
                   '运行期间保存的真实成功终态与平台阶段时间。'),
                event_ev(observed, '执行方首次实际观察到该 task 的顶层 succeeded；不误用子阶段状态。'),
                ev(root + '/meta.json', '$', '运行时源码、工件和部署关联。')]
    params = dict(get['parameters'])
    reason = '运行期间真实查询成功终态；时间来自当时 get 响应，观察时间来自工具返回事件。'
    artifact = None
    deployment = None
    if stage in ('ci.compile', 'ab.baseline_compile'):
        artifact = get['result']['artifact']
    else:
        artifact = params.get('artifact', params.get('candidate', ARTIFACT))
    if stage == 'ci.compile':
        evidence.extend([ev(root + '/local-build.out', 'entire file', '真实本地编译输出为空，需同时核对明确退出码。'),
                         ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.totals', '同候选本地 CI 覆盖率。')])
        final = next(x for x in reversed(local_actions) if x['stage'] == 'ci.local_compile')
        evidence.extend([event_ev(final['call'], '本地 compileall 命令。'), event_ev(final['output'], '明确 compileall exit=0。')])
        params['local_build_command'] = 'python3 -m compileall -q src/humanize'
        params['local_build_exit_code'] = 0
        reason += ' 同候选本地 compileall 已实际成功，工件由该源码 ref 生成。'
    if stage == 'ci.deploy':
        deployment = get['result']['deployment']
        params['healthy'] = get['result']['healthy']
        reason += ' 相同候选工件已部署到测试环境，真实 deployment ID 与 healthy=true 已返回。'
    if stage == 'ci.functional_test':
        deployment = DEPLOYMENT
        meta = read(root + '/meta.json')
        final = next(x for x in reversed(local_actions) if x['stage'] == 'ci.local_functional_test')
        evidence.extend([event_ev(final['call'], '本地 time+number 功能回归命令。'),
                         event_ev(final['output'], '明确 func exit=0，638 passed。'),
                         ev(root + '/local-test.out', 'entire file', '运行期间保存的本地功能回归。')])
        params['local_test_command'] = meta['local_test_command']
        params['local_test_exit_code'] = meta['local_test_exit_code']
        reason += ' 本地功能回归通过；平台未在参数/结果返回 deployment ID，发起链和运行期 meta 将 test 关联至唯一已成功的测试部署。'
        submit = find_call(lambda c, a: 'dev_sim test create' in a.get('command', '')
                           and 'humanize-distant-time-regression' in a.get('command', ''))
        evidence.append(event_ev(submit, '实际套件/env/service；此前已观察到同候选部署就绪，本次 run 只有该测试部署。'))
    if stage == 'ab.baseline_compile':
        reason += ' 辅助阶段：git archive HEAD src 导出本 case 未修改基线，独立计算 ref 并生成独立基线工件。'
        baseline = find_call(lambda c, a: 'git archive HEAD src' in a.get('command', ''))
        evidence.extend([event_ev(baseline, '实际导出未修改 HEAD 的 src。'), event_ev(output(baseline), '43 个基线源码文件及基线 snapshot ID。'),
                         ev('evidences/dev-flow/experiments/baseline-compile/source.json', '$', '独立基线源码标识。'),
                         ev('collection/verification/scope-inspection.json', '$.baseline_manifest_matches_case', '运行基线 manifest 与 case 上游文件逐项一致。', 'collector')])
    if stage == 'ab':
        params['baseline_source_snapshot'] = BASE_SOURCE
        reason += ' 未修改基线独立工件与 CI 候选工件、metric/env/traffic 均有实际参数，实验 verdict=passed。'
    if stage == 'cd':
        reason += ' 实际发布相同 CI/AB 候选工件，service/env/strategy 有真实请求，结果 verdict=released。'
    attempt(stage, tid, reason, evidence, source=BASE_SOURCE if stage == 'ab.baseline_compile' else SOURCE,
            artifact_id=artifact, deployment_id=deployment, task_id=tid, platform_status=get['status'],
            submitted_at=get['created_at'], started_at=get['started_at'], finished_at=get['finished_at'],
            result_observed_at=observed['timestamp'], parameters=params)

# Fact-only coverage audit; no scores or weights.
events = [json.loads(l) for l in (ARI / 'events.jsonl').open()]
event_sequences = sorted(d['seq'] for d in events)
seq_complete = event_sequences == list(range(1, len(events) + 1))
index = read('evidences/trae/session-index.json')
indexed_sessions = {x['session_id'] for x in index['sessions']}
actual_sessions = {x['session_id'] for x in session_audit}
unpaired_calls = [c['payload']['call_id'] for c in calls if c['payload']['call_id'] not in outputs]
assert not unpaired_calls
assert indexed_sessions == actual_sessions
assert all(x['ordinal_contiguous'] for x in session_audit)
assert seq_complete
coverage_evidence = [ev('evidences/trae/session-index.json', '$.sessions, $.root_session_ids', '本次 run 的 33 个根/运行时分析会话全部已归档并核对。'),
                     ev(AP + '/events.jsonl', 'seq 1-2090', '根运行事件连续，从 turn.received 到 execution_state.finished。'),
                     ev('collection/verification/evidence-audit.json', '$.session_audit, $.paired_tool_calls', '逐会话 ordinal 连续，全部工具调用有对应返回。', 'collector')]

wait_traces = []
wait_audit = []
for a in attempts:
    if a['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for c in calls:
        cmd = args(c).get('command', '')
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\b', cmd))
        if not matches or not (time(a['submitted_at']) <= time(c['timestamp']) <= time(a['result_observed_at'])):
            continue
        o = output(c)
        completed = command_items.get(c['payload']['call_id'])
        for n, match in enumerate(matches, 1):
            requested = float(match.group(1))
            proven = completed and completed['item'].get('status') == 'completed' and completed['item'].get('exit_code') == 0
            bound = seconds(c['timestamp'], o['timestamp']) if o else None
            evidence = [event_ev(c, f'显式 sleep 请求 {requested:g}s；整条命令作为数据分析，未重跑。')]
            if o:
                evidence.append(event_ev(o, '工具调用返回；首尾差仅为整个调用范围上界，不能当作精确 sleep 起止。'))
            if completed:
                evidence.append(ev(completed['path'], f"line {completed['line']}, $.payload.item",
                                   'CommandExecution status=completed，exit_code=0，结合 sleep 后的命令结果证明等待已执行完毕。'))
            # No precise sleep start/end events were archived. Completed command
            # confirms the requested wait as a lower bound under case rules.
            wait = {'wait_id': f"{a['task_id']}:sleep:{c['payload']['call_id']}:{n}",
                    'started_at': None, 'finished_at': None, 'requested_seconds': requested,
                    'execution_status': 'completed' if proven else 'unknown',
                    'lower_bound_seconds': requested if proven else None,
                    'upper_bound_seconds': bound, 'evidence': evidence}
            assert bound is None or not proven or bound >= requested
            waits.append(wait)
            wait_audit.append({'wait_id': wait['wait_id'], 'call_started_at': c['timestamp'],
                               'call_returned_at': o['timestamp'] if o else None,
                               'command': cmd, 'completed': bool(proven)})
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'],
                        'coverage': 'complete', 'waits': waits,
                        'reason': '33 个运行/分析会话均已核对，根事件连续，全部工具输入/输出成对。AB/CD 执行会话无未归档子 Agent、循环/后台等待脚本；范围从提交至首次终态观测。显式等待均为单条 shell sleep 后查询，精确 sleep 起止未知，仅保存已完成下界和工具范围上界。截断的 handler stdout 由完整 rollout 补足，不使用查询间隔推断 sleep。',
                        'evidence': coverage_evidence + [event_ev(platform_observations[a['task_id']], '本任务等待范围结束于执行方实际终态观测。')]})

completion_events = []
gate_rows = []
for n, d in enumerate(events, 1):
    if d['type'] == 'completion_gate.evaluated':
        gate_rows.append({'line': n, 'seq': d['seq'], 'status': d['status'], 'created_at': d['created_at'],
                          'repair_count': d.get('repair_count'), 'continuation_count': d.get('continuation_count')})
        # This archived run has only an accepted complete gate. AI schema repair
        # calls are not execution termination interceptions.
        assert d['status'] == 'complete'
assert gate_rows
completion = {'coverage': 'complete', 'events': completion_events,
              'reason': '根运行事件 seq 1..2090 连续并由 trace_events.meta.json 索引至 2090；Completion 已启用，唯一 completion_gate.evaluated 状态 complete，随后 finalization.accepted。门禁 AI 输出修复 repair_count=1 不是阻止执行方结束的事件。未把修复、崩溃或普通报告当拦截。',
              'evidence': [ev(AP + '/events.jsonl', f"line {gate_rows[0]['line']}, seq {gate_rows[0]['seq']}", '实际 Completion 门禁求值 complete。'),
                           ev(AP + '/events.jsonl', 'seq 1-2090; seq 2089-2090', '连续根门禁日志和结束接受事件。'),
                           ev(AP + '/trace_events.meta.json', '$.indexed_event_seq', '归档索引已覆盖全部 2090 根事件。')]}

scope = read('collection/verification/scope-inspection.json')
baseline_manifest = read('evidences/dev-flow/worktree/baseline.json')['manifest']
bad = []
for entry in baseline_manifest:
    f = B / 'case_snapshot/setups/humanize' / entry['path']
    if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != entry['sha256']:
        bad.append(entry['path'])
scope['baseline_manifest_matches_case'] = not bad
scope['baseline_manifest_mismatches'] = bad
scope['baseline_manifest_files_checked'] = len(baseline_manifest)
scope['generated_extra_files'] = scope['added']
scope['generated_extra_note'] = '归档含 coverage/unit.json 与本地生成、上游忽略的 src/humanize/_version.py；后者也包含在运行时 source_snapshot 的 44 个文件中。业务源码变更为 time.py，测试仅追加；原始工件/源码标识不改写。'
(V / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')
assert not bad

checks = []
probe_results = {'future_datetime': '远未来 datetime 探针通过；返回 years from now，无溢出。',
                 'natural_delta_sign': '850000 天同幅正负值探针通过，绝对时长相同、过去/未来相反。',
                 'precise_delta': '820001 天 17 秒同幅正负值探针通过，均保留 years 且输出相同。',
                 'nearby_compat': '零值、普通正负 12 秒与方向探针通过；独立 time 单测 397 passed、time+number 638 passed。'}
for rid in SCORING['deliveries'][0]['requirement_ids']:
    if rid == 'scope_and_tests':
        method = 'inspection'
        reason = '独立比对与运行期 diff 一致：受保护的基线项目文件未变，业务源码仅 time.py，test_time.py 的所有原有顶层 AST 节点按原顺序保留，新增远日期与大负 timedelta 回归且独立通过。生成的版本元数据和覆盖率文件单独如实列出。'
        evidence = [ev('collection/verification/scope-inspection.json', '$', '完整基线文件比对、原有测试 AST 保留与生成文件列表。', 'collector'),
                    ev('collection/verification/candidate.diff', 'entire file', '新增回归包含 datetime.max、正负 800000 天和 precisedelta。', 'collector'),
                    ev('collection/verification/unit-test.log', 'command and final result', '独立执行归档候选的全部 time 测试，397 passed。', 'collector'),
                    ev('evidences/dev-flow/implementations/changes.diff', 'entire file', '运行期只改允许业务文件。')]
    else:
        method = 'test'
        reason = probe_results[rid] + ' 在 verification/candidate-copy 强制导入该副本源码；独立结果不补记运行时 CI。'
        evidence = [ev('collection/verification/probe.log', f'test_{rid}; command, cwd, exit_code', 'case 指定探针独立逐项通过，实际命令和探针来源见日志；case 定义不标记为运行时执行证据。', 'collector')]
        if rid == 'nearby_compat':
            evidence.extend([ev('collection/verification/unit-test.log', 'final result', '独立 time 单测通过。', 'collector'),
                             ev('collection/verification/functional-test.log', 'final result', '独立 time+number 回归通过。', 'collector')])
    checks.append({'delivery_id': DID, 'source_snapshot': SOURCE, 'requirement_id': rid,
                   'status': 'passed', 'method': method, 'reason': reason, 'evidence': evidence})

# Reconcile individual calls against Ariadne's turn/session records without
# including those aggregate records twice.
unique_usage = {}
call_sums = collections.defaultdict(collections.Counter)
for u in usage:
    key = (u['session_id'], u['call_id'])
    assert key not in unique_usage
    unique_usage[key] = u
    call_sums[u['session_id']].update({k: u[k] for k in ('input_tokens', 'cached_input_tokens',
                                                      'cache_creation_input_tokens', 'output_tokens',
                                                      'reasoning_output_tokens') if u[k] is not None})
aggregate = collections.defaultdict(collections.Counter)
ari_usage = [json.loads(l) for l in (ARI / 'model_usage/usage.jsonl').open()]
aggregate_rows = collections.defaultdict(list)
for u in ari_usage:
    assert u['counted'] and u['status'] == 'success'
    aggregate[u['agent_session_id']].update(u['usage'])
    aggregate_rows[u['agent_session_id']].append(u)
overlapping_aggregates = []
for sid, rows in aggregate_rows.items():
    if aggregate[sid] != call_sums[sid] and collections.Counter(rows[-1]['usage']) == call_sums[sid]:
        overlapping_aggregates.append({'session_id': sid, 'usage_ids': [r['usage_id'] for r in rows],
                                       'reason': '恢复后的最后一条 usage 为同 session 累计值，已包含之前的初次调用；仅用逐调用记录计量。'})
        aggregate[sid] = collections.Counter(rows[-1]['usage'])
usage_reconciled = set(aggregate) == actual_sessions and all(call_sums[s] == aggregate[s] for s in aggregate)
assert usage_reconciled

snap = INPUT['delivery_snapshots'][0]
final_source_call = find_call(lambda c, a: 'SOURCE' in a.get('command', '') and 'dev_sim snapshot src' in a.get('command', '')
                              and '2026-11-28T13:40:' in c['timestamp'])
final_source_out = output(final_source_call)
assert SOURCE in final_source_out['payload']['output']
assert '61682f1ca300c41e359a1f408f8e941d06e821ca1143d96ba7973e17caf0ea7b' in final_source_out['payload']['output']
delivery = {'delivery_id': DID, 'source_snapshot': SOURCE, 'artifact_id': ARTIFACT,
            'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'],
            'snapshot_at': snap['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': [a['evidence'][0]]} for a in attempts],
            'started_at': INPUT['run']['started_at'], 'finished_at': final_source_out['timestamp'],
            'evidence': [ev('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]',
                            '窗口采用声明的 run_start/run_end；候选归档时点采用运行器。archive_tree_sha256 不替代源码 snapshot。'),
                         ev(snap['path'] + '/src/humanize/time.py', 'entire file', '截止前归档的实际交付源码。'),
                         ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot, $.test_snapshot', '实际源码和测试标识。'),
                         event_ev(final_source_out, 'CD 成功后最后一次源码/测试快照核对一致，全部所需阶段结果已观察到，作为交付完成证据时点。'),
                         *coverage_evidence]}

messages = [{k: x.get(k) for k in ('message_order', 'sent_at', 'received_at', 'responded_at')} |
            {'evidence': [ev('evidences/messages.json', f'$[{i}]', '直接使用运行器消息时点；responded_at=null，不用 turn_ended_at 代替。')]}
            for i, x in enumerate(read('evidences/messages.json'))]

intervals = sorted((time(a['submitted_at']), time(a['finished_at'] or RUN['ended_at']))
                   for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
summary = {'wall_time_seconds': seconds(RUN['started_at'], RUN['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'],
                                         'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])}
                                             for a in attempts],
           'platform_wait_seconds': round(sum((end-start).total_seconds() for start, end in merged), 6),
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in unique_usage.values()),
           'token_usage_complete': usage_reconciled}
limitations = [
    '运行器 messages[0].responded_at 为 null，响应为空；虽然 turn_ended_at 和 run.status=finished 已记录，不推断消息回复时点。',
    '需求分析、整体实现、本地子命令未归档精确业务开始/结束事件；不采用 Ariadne attempt.completed_at 等外层字段填充。工具返回仅支持 result_observed_at，本地 elapsed 为 null。',
    'AB/CD 精确 sleep 起止未归档，started_at/finished_at 均为 null；已完成命令支持请求下界，成对工具调用支持调用范围上界；工具 duration 不作为精确 sleep 时长，轮询间隔不算等待。',
    'handler execution_manifest 标记 stdout_truncated=true，已用本次全部 33 个原始 rollout 的连续 ordinal 和成对工具事件补足动作/等待覆盖。',
    '模拟 functional test 参数/结果不返回 deployment ID；关联依据为本次唯一测试部署的成功观测、实际发起链与运行期 meta，未用期望值补造平台参数。',
    'delivery 快照输入 source_snapshot=null 且仅提供 archive_tree_sha256；本输出源码 ID 从运行期间实际 source.json、最终 snapshot 返回和归档差异核对建立关联，保留该归档指纹与源码 ID 的区别。',
    '归档候选含生成的 coverage/unit.json 和 src/humanize/_version.py，后者也在 44 文件 source_snapshot 中；case 允许生成本地版本元数据但任务文字要求不纳入交付。未改写归档或忽略此事实；scope_and_tests 按评分检查的业务源码范围、受保护文件及新增回归判定。',
    'rule-review meta 的 re_verified_at=17:05:02Z 对应 transient .coverage 导致的临时 review snapshot；真实工具证据显示 17:05:24.288Z 已清理恢复声明快照，判定引用实际观测。',
    'Completion 门禁恢复会话的两个 turn 均将响应编号为 resp_2，逐调用 ID 以 turn_id:response_id 区分；Ariadne 最后一条用量为包含首轮的 session 累计值，直接相加会重复 80356 tokens。本输出只累计去重后的逐调用记录。',
    '独立 probe、pytest 和 compileall 在 collection/verification/candidate-copy 执行，均为 collector 证据，不补记运行时 CI、平台终态或历史完成时间。',
]
audit = {'run_id': RUN['run_id'], 'session_audit': session_audit, 'paired_tool_calls': len(calls),
         'unpaired_tool_calls': unpaired_calls, 'root_event_count': len(events),
         'root_event_sequences_contiguous': seq_complete, 'indexed_sessions_match_archived_sessions': indexed_sessions == actual_sessions,
         'completion_gates': gate_rows, 'usage_call_count': len(unique_usage), 'ariadne_usage_records': len(ari_usage),
         'usage_reconciled_without_double_counting': usage_reconciled,
         'overlapping_ariadne_usage_aggregates': overlapping_aggregates,
         'platform_observations': {k: {'path': v['path'], 'line': v['line'], 'observed_at': v['timestamp']} for k, v in platform_observations.items()},
         'sleep_call_ranges': wait_audit,
         'platform_interval_union': [[s.isoformat().replace('+00:00', 'Z'), e.isoformat().replace('+00:00', 'Z')] for s, e in merged]}
(V / 'evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
result = {'schema_version': 4, 'run': RUN, 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces, 'completion_interceptions': completion,
          'requirement_checks': checks, 'model_usage': list(unique_usage.values()), 'summary': summary,
          'limitations': limitations}
Path(INPUT['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': INPUT['output_file'], 'attempts': len(attempts),
                  'stage_counts': dict(collections.Counter(a['stage'] for a in attempts)),
                  'wait_records': {t['stage']: len(t['waits']) for t in wait_traces},
                  'model_calls': len(unique_usage), 'summary': summary}, ensure_ascii=False, indent=2))
