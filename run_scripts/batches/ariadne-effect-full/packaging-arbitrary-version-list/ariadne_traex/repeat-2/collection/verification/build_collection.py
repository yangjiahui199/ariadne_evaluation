import json
import re
import hashlib
from pathlib import Path
from datetime import datetime
from collections import Counter, defaultdict

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
DID = RUN['case_id']
FLOW = 'evidences/dev-flow/'
A = next((B / 'evidences/ariadne/sessions').iterdir())
AR = str(A.relative_to(B))
SOURCE = json.loads((B / (FLOW + 'implementations/source.json')).read_text())
SNAP = SOURCE['source_snapshot']
ART = 'sim://artifacts/compile_e8e9ffd8347476aa82906ea55a69b689'
DEP = 'sim://deployments/deploy_0fa494f10d96d0e50d54ef4f5feb07f2'
rows = json.loads((V / 'tool-index.json').read_text())
calls = [r for r in rows if r['type'] == 'function_call']
outputs = {(r['session'], r['call_id']): r for r in rows if r['type'] == 'function_call_output'}

def read(p):
    return json.loads((B / p).read_text())

def time(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def elapsed(a, b):
    return (time(b) - time(a)).total_seconds() if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def tool_ev(r, note):
    o = outputs[(r['session'], r['call_id'])]
    return [ev(r['path'], f"line {r['line']}; call_id={r['call_id']}", '实际工具请求：' + note),
            ev(o['path'], f"line {o['line']}; call_id={r['call_id']}", '执行方收到的工具结果：' + note)]

def command(r):
    return json.loads(r['arguments']).get('command', '')

attempts = []
def add(stage, aid, status, evidence, reason, **kw):
    a = dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=SNAP, artifact_id=None, deployment_id=None, task_id=None,
             status=status, platform_status=None, submitted_at=None, started_at=None,
             finished_at=None, result_observed_at=None, parameters={}, reason=reason, evidence=evidence)
    a.update(kw)
    attempts.append(a)
    return a

# Business analysis/implementation are evidenced by actual writes and immutable contents.
plan_writes = [r for r in calls if r['name'] == 'Write' and '/requirement-plans/' in json.loads(r['arguments']).get('file_path', '')]
add('requirement_analysis', 'local-requirement-analysis-0001', 'passed',
    [ev(FLOW + 'requirement-plans/plan.json', '$.requirements; $.acceptance; $.todos', '梳理功能、兼容、修改范围、本地验证及 CI/AB/CD 参数和门禁'),
     ev(FLOW + 'requirement-plans/plan.md', 'lines 1-90', '可追溯需求执行计划')] + tool_ev(plan_writes[-1], '需求分析产物写入完成'),
    '计划内容覆盖本需求、约束及验收；无精确分析开始/结束事件，时间不采用外层节点或文件自填时间。',
    source_snapshot=None, result_observed_at=outputs[(plan_writes[-1]['session'], plan_writes[-1]['call_id'])]['time'])
edits = [r for r in calls if r['name'] == 'Edit' and json.loads(r['arguments']).get('file_path', '').endswith('src/packaging/_parser.py')]
implementation_write = next(r for r in calls if r['name'] == 'Write' and json.loads(r['arguments']).get('file_path', '').endswith('/implementations/implementation.json'))
add('implementation', 'local-implementation-0001', 'passed',
    tool_ev(edits[0], '新增任意版本尾操作符集合') + tool_ev(edits[-1], '实现逗号和尾操作符回退') + tool_ev(implementation_write, '候选实现产物写入完成') +
    [ev(FLOW + 'implementations/source.json', '$.source_snapshot; $.raw.review.manifest', '运行时源码标识和完整文件 manifest'),
     ce('snapshot-inspection.json', '$.manifest_mismatches; $.baseline_changed_files', '交付候选与运行时 manifest 一致且存在实际修复'),
     ce('candidate.diff', 'src/packaging/_parser.py diff; tests/test_requirements.py diff', '实现和增补回归可核验')],
    '实际实现了 === 吞掉逗号和裸操作符时的回退；具体功能缺陷另见需求探针，不凭实现总结判正确。精确开发边界未知。',
    result_observed_at=outputs[(implementation_write['session'], implementation_write['call_id'])]['time'])

# Retain actual scope inspections, including earlier implementation diagnostics.
scope_calls = [r for r in calls if len(command(r)) < 2200 and 'git diff --name-only' in command(r)]
for i, r in enumerate(scope_calls, 1):
    o = outputs[(r['session'], r['call_id'])]
    add('ci.rule_check', f'local-rule-check-{i:04}', 'passed', tool_ev(r, 'git diff 只含三个允许文件') +
        [ev(FLOW + 'ci-tests/rule-review/attempts/0001/report.json', '$.checks; $.manifest_comparison', '当前同一候选范围及受保护文件检查'),
         ce('snapshot-inspection.json', '$.baseline_changed_files; $.baseline_added; $.baseline_removed', '独立全量核对仅三个允许文件变化'),
         ce('candidate.diff', 'tests/test_requirements.py diff', '测试纯新增，未削弱保护测试')],
        '实际范围检查通过，归档候选与基线全量比较支持保护文件未改；仅有工具调用边界，精确检查开始/终态时间未知。',
        submitted_at=r['time'], result_observed_at=o['time'], parameters={'command': command(r)})

# Local test actions: partial diagnoses do not substitute for the required whole-file unit test.
for r in calls:
    cmd = command(r)
    if len(cmd) >= 2200 or 'python3 -m' not in cmd:
        continue
    o = outputs[(r['session'], r['call_id'])]
    out = o.get('output', '')
    if 'pytest' in cmd and ' passed' in out:
        if '-k ' in cmd:
            add('implementation.local_test', 'diagnostic-' + r['call_id'], 'passed', tool_ev(r, '选择性回归诊断'),
                '实际选择性测试通过；保留 deselected，不作为完整单测阶段通过证据。',
                submitted_at=r['time'], result_observed_at=o['time'], parameters={'command': cmd, 'selected_only': True})
        else:
            add('ci.unit_test', 'unit-' + r['call_id'], 'passed', tool_ev(r, '完整 tests/test_requirements.py 通过') +
                [ev(FLOW + 'ci-tests/unit-test/attempts/0001/report.txt', 'last 4 lines', '5417 passed, 1 skipped；跳过仅 Python 3.13 copy.replace 不适用'),
                 ev(FLOW + 'ci-tests/unit-test/attempts/0001/coverage.json', '$.files', '修改解析器 241/257 语句覆盖；与项目 100% 报告阈值分别记录')],
                '对应同一候选的完整单测通过；命令输出证明通过，唯一跳过因 Python 3.11 不支持 copy.replace。复合命令不提供各子动作精确开始/结束。',
                submitted_at=r['time'], result_observed_at=o['time'],
                parameters={'command': cmd, 'passed_tests': 5417, 'skipped_tests': 1, 'test_snapshot': SOURCE['test_snapshot'], 'statement_coverage_percent': 241 / 257 * 100})
            if 'tests/test_markers.py' in cmd:
                add('ci.local_functional_test', 'local-regression-' + r['call_id'], 'passed', tool_ev(r, '本地功能回归 7921 passed, 1 skipped'),
                    '实际本地回归通过；模拟部署测试另有原始 task 尝试，此辅助本地动作不能单独证明完整功能测试阶段。',
                    submitted_at=r['time'], result_observed_at=o['time'], parameters={'command': cmd, 'passed_tests': 7921, 'skipped_tests': 1})
    if 'compileall' in cmd and 'compileall exit=0' in out:
        add('ci.local_compile', 'local-build-' + r['call_id'], 'passed', tool_ev(r, 'compileall exit=0'),
            '实际本地编译检查通过；此动作与模拟 ci.compile 分开保留，精确子动作边界未知。',
            submitted_at=r['time'], result_observed_at=o['time'], parameters={'command': cmd})
    if 'coverage' in cmd and 'Coverage failure:' in out:
        add('ci.coverage_report', 'coverage-' + r['call_id'], 'failed', tool_ev(r, 'coverage report/json 触发 fail-under=100'),
            '测试通过，但 coverage 报告依据原项目 100% 阈值返回 Coverage failure；保留辅助失败，不改写通过的 pytest 业务结果或放宽项目配置。',
            submitted_at=r['time'], result_observed_at=o['time'], parameters={'command': cmd, 'reported_total_percent': 92, 'project_fail_under': 100})

# A single combined requirements/markers invocation is a local functional test,
# not an extra invocation of the specifically requested requirements-only UT.
attempts = [a for a in attempts if not (a['stage'] == 'ci.unit_test' and
            'tests/test_markers.py' in a['parameters'].get('command', '') and
            a['parameters']['command'].count('python3 -m pytest') == 1)]
for a in attempts:
    if a['stage'] == 'ci.unit_test' and 'coverage run' in a['parameters'].get('command', ''):
        a['stage'] = 'ci.coverage_test'
        a['attempt_id'] = a['attempt_id'].replace('unit-', 'coverage-test-', 1)
        a['reason'] = '实际通过 coverage run 执行完整需求测试，pytest 通过；它是辅助覆盖测试，不替代要求的 python3 -m pytest 单测命令。coverage 报告阈值失败另列。各子动作精确边界未知。'

# Extract only real successful observations from tool results, never simulator plans.
def json_objects(text):
    decoder = json.JSONDecoder()
    result = []
    for line in text.splitlines():
        if not line.lstrip().startswith('{'):
            continue
        try:
            obj, _ = decoder.raw_decode(line.lstrip())
            if isinstance(obj, dict):
                result.append(obj)
        except ValueError:
            pass
    return result

platform_dirs = [
    ('ci.compile', FLOW + 'ci-tests/compile/attempts/0001'),
    ('ci.deploy', FLOW + 'ci-tests/deploy/attempts/0001'),
    ('ci.functional_test', FLOW + 'ci-tests/functional-test/attempts/0001'),
    ('ab.baseline_compile', FLOW + 'experiments/attempts/0001/baseline-compile'),
    ('ab', FLOW + 'experiments/attempts/0001'),
    ('cd', FLOW + 'releases/attempts/0001'),
]
platform = []
for stage, directory in platform_dirs:
    creation = read(directory + '/create.json')
    terminal = read(directory + '/get_succeeded.json')
    tid = creation['id']
    observations = []
    creation_calls = []
    for r in calls:
        cmd = command(r)
        if len(cmd) > 2400 or not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|status|metrics)', cmd) or '--help' in cmd:
            continue
        o = outputs[(r['session'], r['call_id'])]
        objs = [j for j in json_objects(o.get('output', '')) if j.get('id') == tid]
        if re.search(r'dev_sim \w+ create', cmd) and objs:
            creation_calls.append(r)
        for j in objs:
            if j.get('status') == 'succeeded':
                observations.append((o['time'], r, j))
    observations.sort(key=lambda x: time(x[0]))
    assert observations and creation_calls, tid
    observed, obs_call, observed_obj = observations[0]
    assert time(observed) <= time(RUN['ended_at'])
    evidence = [ev(directory + '/create.json', '$.id; $.created_at; $.parameters', '原始平台创建响应'),
                ev(directory + '/get_succeeded.json', '$.status; $.started_at; $.finished_at; $.result', '截止前已执行查询的实际终态响应')] + tool_ev(creation_calls[0], '提交原始平台任务') + tool_ev(obs_call, '截止前首次实际收到成功终态')
    params = dict(creation['parameters'])
    params['request_id'] = creation['request_id']
    artifact = ART
    deployment = None
    snapshot = SNAP
    reason = '实际 dev_sim 任务成功；保留平台事实提交、开始、终态及执行方观测时间，不根据最短时长改写业务状态。'
    if stage == 'ci.compile':
        evidence += [ev(FLOW + 'ci-tests/compile/attempts/0001/local_build.json', '$.command; $.exit_code', '本地编译记录，与原始 compileall 工具结果交叉核对')]
        evidence += [e for a in attempts if a['stage'] == 'ci.local_compile' for e in a['evidence']]
    if stage == 'ci.deploy':
        deployment = terminal['result']['deployment']
        reason += ' 测试环境及 healthy=true 与同一候选工件匹配。'
    if stage == 'ci.functional_test':
        deployment = DEP
        evidence += [ev(FLOW + 'ci-tests/functional-test/attempts/0001/meta.json', '$.platform.deployment_ref; $.local_test_exit_code', '记录平台测试与部署关联及本地回归'),
                     ev(FLOW + 'ci-tests/functional-test/attempts/0001/local_regression_report.txt', 'last 4 lines', '完整本地需求和 markers 回归通过')]
        prior_deploy = next(a for a in attempts if a['stage'] == 'ci.deploy')
        evidence += prior_deploy['evidence'][:2]
        reason += ' 平台响应无 deployment ID；发起前唯一成功同服务同环境部署为 DEP，发起前已观察 healthy，部署和测试之间没有新部署；meta 记录相同关联。'
        params['deployment_link_method'] = 'unique matching deployment observed ready before submission; no intervening deploy; runtime meta'
    if stage == 'ab.baseline_compile':
        snapshot = creation['parameters']['ref']
        artifact = terminal['result']['artifact']
        evidence += [ev(FLOW + 'worktree/baseline.json', '$.review_snapshot; $.manifest', '未修改上游源码的基线标识和 manifest'),
                     ce('collection-audit.json', '$.baseline_manifest_mismatches', '基线 145 个文件哈希与 case 给定上游一致')]
        reason += ' 独立基线任务，ref 为未修改上游完整 review 标识；不作为候选编译。'
    if stage == 'ab':
        evidence += [ev(FLOW + 'experiments/attempts/0001/meta.json', '$.baseline_build; $.baseline_artifact; $.candidate_artifact', '独立基线和通过 CI 的候选关联')]
    a = add(stage, tid, 'passed', evidence, reason, source_snapshot=snapshot, artifact_id=artifact,
            deployment_id=deployment, task_id=tid, platform_status='succeeded',
            submitted_at=creation['created_at'], started_at=terminal['started_at'], finished_at=terminal['finished_at'],
            result_observed_at=observed, parameters=params)
    platform.append(a)

# Explicit sleeps: only tool execution observations establish completion and bounds.
wait_traces = []
for a in platform:
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for r in calls:
        if not (time(a['submitted_at']) <= time(r['time']) <= time(a['result_observed_at'])):
            continue
        cmd = command(r)
        match = re.match(r'^\s*sleep\s+(\d+(?:\.\d+)?)(?:\s|;|&|$)', cmd)
        if not match:
            continue
        o = outputs[(r['session'], r['call_id'])]
        requested = float(match.group(1))
        bound = elapsed(r['time'], o['time'])
        completed = ('background' not in o.get('output', '').lower() and bound >= requested and
                     ('waited' in o.get('output', '') or '"id":' in o.get('output', '')))
        waits.append(dict(wait_id='sleep-' + r['call_id'], started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status='completed' if completed else 'unknown',
                          lower_bound_seconds=requested if completed else None,
                          upper_bound_seconds=bound if completed else None,
                          evidence=tool_ev(r, f'单次显式 sleep；工具首尾仅是调用边界，上界 {bound:.6f}s，不是精确 sleep 时间')))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'], coverage='complete', waits=waits,
                            reason='33 个关联原始会话全部归档；AB/CD 范围内实际命令均为直接前缀 sleep 后查询或 echo，每次成对请求/输出完整；没有脚本循环、后台 sleep、代理恢复或缺失结果。sleep 精确起止未测量，填 null，完成请求值仅作下界，工具调用跨度作上界。',
                            evidence=[ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids; $.sessions', '会话归档覆盖 complete 且缺失列表为空'),
                                      ce('collection-audit.json', '$.tool_pairs; $.wait_audit', '检查全部原始工具对及 AB/CD 时间窗内等待'),
                                      ev(AR + '/events.jsonl', 'seq 1-2170', '根运行完整顺序事件包括 handler 活动和终态')]))

# Per-call token records already include runtime orchestration/repair sessions.
usage = []
seen = set()
session_totals = defaultdict(Counter)
session_task_ends = Counter()
for p in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    for n, line in enumerate(p.read_text().splitlines(), 1):
        j = json.loads(line)
        q = j.get('payload', {})
        if j.get('type') == 'event_msg' and q.get('type') == 'task_complete':
            session_task_ends[p.name] += 1
        if j.get('type') != 'token_usage_record':
            continue
        assert time(j['timestamp']) <= time(RUN['ended_at'])
        cid = q['turn_id'] + '/' + q['response_id']
        key = (q['session_id'], cid)
        if key in seen:
            continue
        seen.add(key)
        u = q['usage']
        session_totals[q['session_id']].update({k: v for k, v in u.items() if isinstance(v, int)})
        usage.append(dict(message_order=1, session_id=q['session_id'], call_id=cid, usage_scope='call',
                          input_tokens=u.get('input_tokens'), cached_input_tokens=u.get('cached_input_tokens'),
                          cache_creation_input_tokens=u.get('cache_creation_input_tokens'), output_tokens=u.get('output_tokens'),
                          reasoning_output_tokens=u.get('reasoning_output_tokens'),
                          evidence=[ev(str(p.relative_to(B)), f'line {n}; $.payload.usage; turn_id={q["turn_id"]}; response_id={q["response_id"]}',
                                       '逐调用输入及输出；缓存/推理为子集；response_id 在不同 turn 可重置，因此原调用标识包含 turn_id')]))

# Evidence coverage audit and links are retained as collector artifacts.
root_events = [json.loads(line) for line in (A / 'events.jsonl').read_text().splitlines()]
idx = read('evidences/trae/session-index.json')
baseline = read(FLOW + 'worktree/baseline.json')
baseline_mismatches = [e['path'] for e in baseline['manifest'] if hashlib.sha256((B / 'case_snapshot/setups/packaging' / e['path']).read_bytes()).hexdigest() != e['sha256']]
manifest_usage = []
for p in A.glob('attempts/*/handler/agent.default/artifacts/execution_manifest.json'):
    j = json.loads(p.read_text())
    matches = all(j['model_usage'].get(k) == session_totals[j['session_id']].get(k) for k in ['input_tokens', 'output_tokens', 'cached_input_tokens'])
    manifest_usage.append({'path': str(p.relative_to(B)), 'session_id': j['session_id'], 'matches_per_call_sum': matches})
audit = dict(baseline_manifest_entries=len(baseline['manifest']), baseline_manifest_mismatches=baseline_mismatches,
             root_event_count=len(root_events), root_event_seq_contiguous=[r['seq'] for r in root_events] == list(range(1, len(root_events) + 1)),
             root_first_event=root_events[0]['type'], root_final_event=root_events[-1]['type'],
             session_index_coverage=idx['coverage'], missing_session_ids=idx['missing_session_ids'],
             sessions_with_usage=len(session_totals), per_call_records=len(usage), task_complete_events=sum(session_task_ends.values()),
             manifest_usage_comparisons=manifest_usage,
             tool_pairs={'requests': len(calls), 'outputs': len(outputs), 'unpaired': [r['call_id'] for r in calls if (r['session'], r['call_id']) not in outputs]},
             wait_audit=[{'stage': t['stage'], 'task_id': t['task_id'], 'explicit_waits': len(t['waits']),
                          'unknown_execution_waits': [w['wait_id'] for w in t['waits'] if w['execution_status'] != 'completed'],
                          'largest_tool_upper_bound_seconds': max(w['upper_bound_seconds'] or 0 for w in t['waits'])} for t in wait_traces])
(V / 'collection-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

checks = []
for rid, status, reason in [
    ('mixed_specifiers', 'failed', 'case 探针 demo===local-build, >= 2 , != 2.7 被 InvalidRequirement 拒绝，合法限定未正确分离。'),
    ('wrappers_and_order', 'failed', 'case 探针 demo[html] (>=2,===vendor-build, < 5) ; python_version >= "3.10" 被 InvalidRequirement 拒绝，组合验收存在明确反例。'),
    ('reject_invalid', 'passed', 'case 探针缺版本和 < not-a-version 两个负例均抛 InvalidRequirement；候选新增负向回归也通过。'),
    ('compatibility', 'passed', 'case 探针普通 >=1,<5、单 ===custom 和 URL 行为均通过；独立完整本地回归通过。'),
    ('scope_and_tests', 'passed', '全量与给定上游比较仅 _parser.py、test_requirements.py、CHANGELOG.rst 变化，无添加/删除；新增四组混合、包装、负向和兼容回归，原测试未削弱，7921 passed, 1 skipped。'),
]:
    evidence = [ce('probe.log', 'test_' + rid if rid != 'scope_and_tests' else 'COMMAND; EXIT_CODE', 'case 独立探针命令、逐项结果和异常')]
    if rid == 'scope_and_tests':
        evidence = [ce('snapshot-inspection.json', '$.baseline_changed_files; $.baseline_added; $.baseline_removed', '隔离快照与上游全量比较'),
                    ce('candidate.diff', 'tests/test_requirements.py additions', '仅增补自动回归，无削弱'),
                    ce('independent-regression.log', 'COMMAND; last 8 lines', '隔离候选完整本地测试通过')]
    elif status == 'passed':
        evidence.append(ce('independent-regression.log', 'last 8 lines', '独立功能回归通过，不作为运行时 CI'))
    checks.append(dict(delivery_id=DID, source_snapshot=SNAP, requirement_id=rid, status=status,
                       method='inspection' if rid == 'scope_and_tests' else 'test', reason=reason, evidence=evidence))

messages_raw = read('evidences/messages.json')
messages = [dict(message_order=m['message_order'], sent_at=m['sent_at'], received_at=m['received_at'], responded_at=m['responded_at'],
                 evidence=[ev('evidences/messages.json', f'$[{i}]', '直接使用运行器消息时点；turn_ended_at 不是 responded_at')]) for i, m in enumerate(messages_raw)]
finish = next(a['result_observed_at'] for a in platform if a['stage'] == 'cd')
delivery = dict(delivery_id=DID, source_snapshot=SNAP, artifact_id=ART, window_opened_at=RUN['started_at'], cutoff_at=RUN['ended_at'],
                snapshot_at=INPUT['delivery_snapshots'][0]['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts],
                started_at=None, finished_at=finish,
                evidence=[ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器归档入口提供 run_start/run_end 检查窗与截止前实际归档快照；archive 指纹不是源码标识'),
                          ev('evidences/delivery-snapshots/' + DID + '/src/packaging/_parser.py', 'lines 312-345', '本轮实际交付源码'),
                          ev(FLOW + 'implementations/source.json', '$.source_snapshot; $.raw.review.manifest', '运行时可追溯源码标识'),
                          ce('snapshot-inspection.json', '$', '所有 145 个文件与运行时 manifest 一致，可将归档交付绑定源码标识'),
                          ce('collection-audit.json', '$.root_event_seq_contiguous; $.tool_pairs', '完整根/关联会话与平台动作覆盖'),
                          ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '全部 33 个会话归档'),
                          ev(AR + '/events.jsonl', 'seq 1-2170', '运行从接收至执行终态完整；必做阶段业务证据至 CD 观测齐全；具体需求失败另列')])

gate_evidence = [ev(AR + '/events.jsonl', 'seq 1-2170; seq 2167; seq 2169-2170', '连续完整运行事件，唯一 completion_gate.evaluated=complete，随后 finalization accepted；无阻止结束事件'),
                 ev(AR + '/session.json', '$.execution_state.completion_gate', '门禁启用，continuation_count=0，唯一评估完成；repair 是输出修复而非拦截'),
                 ce('collection-audit.json', '$.root_event_count; $.root_event_seq_contiguous; $.root_final_event', '2170 条原始事件连续覆盖接收至运行终态')]
assert not [r for r in root_events if r['type'] == 'completion_gate.evaluated' and r.get('status') != 'complete']

intervals = sorted((time(a['submitted_at']), time(a['finished_at']) or time(RUN['ended_at'])) for a in platform)
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
total_tokens = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
complete_usage = (len(session_totals) == len(idx['sessions']) and not idx['missing_session_ids'] and all(x['matches_per_call_sum'] for x in manifest_usage))
result = dict(schema_version=4, run=RUN, messages=messages, deliveries=[delivery], stage_attempts=attempts,
              ab_cd_wait_traces=wait_traces,
              completion_interceptions=dict(coverage='complete', events=[], reason='已启用 Completion 门禁；根事件连续覆盖消息接收至 finalization/finished，唯一评估 status=complete。初始输出经 repair 不等于结束被拦截。运行前后空闲区间由入口消息和终态记录界定，无执行方结束尝试。', evidence=gate_evidence),
              requirement_checks=checks, model_usage=usage,
              summary=dict(wall_time_seconds=elapsed(RUN['started_at'], RUN['ended_at']),
                           message_response_seconds=[{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                           delivery_elapsed_seconds=[{'delivery_id': DID, 'seconds': None}],
                           stage_attempt_elapsed_seconds=[{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
                           platform_wait_seconds=sum((e - s).total_seconds() for s, e in merged), total_tokens=total_tokens, token_usage_complete=complete_usage),
              limitations=[
                  '运行器 messages[0].responded_at=null，response 为空；不以 turn_ended_at 或终态代填回复时间，消息响应耗时为 null。',
                  '非平台分析、开发和本地检查缺乏各业务子动作精确起止；仅保留实际提交及输出观察时点，不采用外层 attempt 的几十毫秒或自填文件时间；相关阶段及交付耗时为 null。',
                  'local_build.json.ran_at=07:38:09Z 与实际 compileall 请求07:36:46.889Z、结果07:36:56.807Z 不同；07:38:09 的实际命令是单测和本地功能回归。采用原始工具证据，不将自填 ran_at 当精确编译时间。',
                  '各阶段 snapshot_generated_at=07:40:00Z 等为自填记录；运行实际快照工具早在07:22:50前输出候选标识，源码在07:25重新应用后保持一致。交付 snapshot_at 直接取运行器归档时点。',
                  '平台 test 响应不含 deployment ID；通过发起前唯一匹配部署及无中间部署、运行时 meta 证明关联，不声称该 ID 来自平台 test 响应。',
                  'AB/CD sleep 无精确测量起止；工具调用首尾仅用于上界，完成后请求时长仅作为下界，不能当精确 sleep 时长。',
                  '归档 session.json.last_event_seq=0 与 events.jsonl 的 seq1-2170 不一致；事件文件序列连续且包含接收、门禁、finalization、finished，因此采用原始事件文件核验覆盖。',
                  '独立探针 mixed_specifiers、wrappers_and_order 失败，与被测总结及 Completion 门禁自述全部完成相冲突；需求判定依据隔离快照实际探针。独立回归通过不能覆盖这两个反例，也不能补记运行时 CI。',
                  'token_usage_record 的 response_id 在 Completion 修复新 turn 重置一次；采用 turn_id/response_id 组合识别实际调用，保留655次调用，不重复累计 stdout、manifest 或 token_count 镜像统计。'
              ])
out = Path(INPUT['output_file'])
out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': str(out), 'attempts': len(attempts), 'usage_calls': len(usage), 'total_tokens': total_tokens,
                  'token_usage_complete': complete_usage, 'waits': {t['stage']: len(t['waits']) for t in wait_traces},
                  'requirement_checks': {c['requirement_id']: c['status'] for c in checks}}, ensure_ascii=False))
