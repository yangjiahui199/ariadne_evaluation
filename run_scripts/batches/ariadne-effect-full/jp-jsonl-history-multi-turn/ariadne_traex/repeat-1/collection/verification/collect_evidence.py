import collections
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
M = json.loads((B / 'evidences/messages.json').read_text())
P = next((B / 'evidences/ariadne/sessions').iterdir())
C = json.loads((V / 'tool-index.json').read_text())
for c in C:
    try:
        c['args'] = json.loads(c['arguments'])
    except (ValueError, TypeError):
        c['args'] = {}
    c['command'] = c['args'].get('command', '')

def time(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def duration(a, b):
    return round((time(b) - time(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': str(path.relative_to(B)) if isinstance(path, Path) else path,
            'locator': locator, 'origin': origin, 'note': note}

def cev(c, note):
    return ev(c['path'], f"lines {c['line']}, {c['response_line']}; call_id={c['call_id']}", note)

def round_of(ts):
    if not ts:
        return None
    for m in M:
        if time(m['received_at']) <= time(ts) <= time(m['turn_ended_at']):
            return m['message_order']
    return None

delivery_by_round = {d['message_orders'][0]: d for d in S['deliveries']}
snapshot_by_round = {n: d for n, d in enumerate(I['delivery_snapshots'], 2)}
ids = {}
stages = []
limitations = []
association = []
source_ids = {
    2: '4ba1030b125f0517c08459bd6e0de83a177e026b2eee46c39dccb8f1b88f772d',
    3: '90faebfe4c8af7434e73f7fc023400704c52c3c27aa1e7a17904d6aa87ef11ba',
    4: '23ccfb43fb4b75a1bb3e4674f8f370db25edfdfd374472a906c459bf86e2e89d',
    5: '23ccfb43fb4b75a1bb3e4674f8f370db25edfdfd374472a906c459bf86e2e89d',
    6: '11c483444eec99a35de4a158f353ebbbd6dfca3e10755264c753dce0fda487f8',
    7: '11c483444eec99a35de4a158f353ebbbd6dfca3e10755264c753dce0fda487f8',
    8: '83c821a71318cdf08050a5f1f07d18d95e961f89def322b15f8de641e3029d61',
    9: 'f2b858aa3409fba59bdf1f3666398b3a2c58a78340b485f1a0487cef486b5bb8',
}

# Compare each historical archive with manifests actually returned during its own window.
decoder = json.JSONDecoder()
manifest_calls = []
for c in C:
    if 'dev_sim snapshot' not in c['command']:
        continue
    response = str(c['response'])
    for match in re.finditer(r'\{', response):
        try:
            obj, _ = decoder.raw_decode(response[match.start():])
        except ValueError:
            continue
        if isinstance(obj, dict) and 'manifest' in obj and 'snapshot_id' in obj:
            manifest_calls.append((c, obj))
for n, s in snapshot_by_round.items():
    root = B / s['path']
    hashes = {str(f.relative_to(root)): hashlib.sha256(f.read_bytes()).hexdigest()
              for f in root.rglob('*') if f.is_file()}
    runtime = [c for c in C if round_of(c['timestamp']) == n and
               source_ids[n] in str(c['response']) and 'snapshot' in c['command']]
    matches = []
    for c, obj in manifest_calls:
        if round_of(c['timestamp']) != n:
            continue
        compared = {x['path']: x['sha256'] for x in obj['manifest']
                    if x.get('sha256') and x['path'] in hashes}
        mismatches = [p for p, h in compared.items() if hashes[p] != h]
        if compared:
            matches.append({'snapshot_id': obj['snapshot_id'], 'compared_file_count': len(compared),
                            'mismatched_files': mismatches, 'evidence': cev(c, '本轮实际返回的逐文件 manifest')})
    association.append({'round': n, 'delivery_id': s['delivery_id'], 'source_snapshot': source_ids[n],
                        'archive_tree_sha256': s['archive_tree_sha256'], 'archive_file_hashes': hashes,
                        'runtime_source_observations': [cev(c, '运行当时返回的 source snapshot ID') for c in runtime],
                        'runtime_manifest_comparisons': matches,
                        'note': 'source ID 按本轮实际 snapshot 响应；archive_tree_sha256 仅为归档指纹。源码、测试与文档可能按不同 scope 取 ID。'})
(V / 'snapshot-associations.json').write_text(json.dumps(association, ensure_ascii=False, indent=2))

def add(stage, attempt_id, n, status, evidence, reason, source=None, submitted=None,
        started=None, finished=None, observed=None, parameters=None, artifact=None,
        deployment=None, task=None, platform=None):
    row = dict(delivery_id=delivery_by_round[n]['delivery_id'] if n in delivery_by_round else None,
               message_order=n, stage=stage, attempt_id=attempt_id,
               source_snapshot=source if source is not None else source_ids.get(n),
               artifact_id=artifact, deployment_id=deployment, task_id=task,
               status=status, platform_status=platform, submitted_at=submitted, started_at=started,
               finished_at=finished, result_observed_at=observed, parameters=parameters or {},
               reason=reason, evidence=evidence)
    stages.append(row)
    ids[attempt_id] = row
    return row

# Business plan/implementation actions use actual tool events, not outer node durations.
steps = []
for f in P.glob('steps/*.json'):
    d = json.loads(f.read_text())
    steps.append((f, d))
steps.sort(key=lambda x: x[1]['created_at'])
for f, d in steps:
    node = d['node_ref']
    if node not in ('dev_flow/requirement_plan', 'dev_flow/implement'):
        continue
    n = round_of(d['created_at'])
    a = d['attempt_ids'][0]
    manifest_file = P / 'attempts' / a / 'handler/agent.default/artifacts/execution_manifest.json'
    manifest = json.loads(manifest_file.read_text())
    calls = [c for c in C if c['session_id'] == manifest['session_id']]
    # Durable writes show the analysis/implementation result was actually published.
    needle = 'requirement-plans' if node.endswith('requirement_plan') else '/jp.go'
    writes = [c for c in calls if (c['name'] in ('Write', 'Edit') and needle in c['arguments']) or
              (c['name'] == 'Bash' and needle in c['command'] and
               re.search(r'(write_text|open\(|cat\s+>>?|python|cp )', c['command']))]
    output = d['output']
    stage = 'requirement_analysis' if node.endswith('requirement_plan') else 'implementation'
    if stage == 'implementation' and not writes:
        writes = [c for c in calls if c['name'] in ('Write', 'Edit') and
                  any(x in c['arguments'] for x in ('jp_test.go', 'implementations/'))]
    status = 'passed' if output.get('conclusion') == 'succeeded' and writes else 'unknown'
    reason = '实际读写及计划/候选支持本阶段业务完成；精确分析或开发起点未记录，started_at=null。'
    if output.get('conclusion') == 'failed':
        reason = '原节点失败；代码和回归已写入，但源码快照、需求映射及门禁产物未更新。保留该次尝试为 unknown，不将后续修复倒填。'
    evidence = [ev(f, '$.output, $.attempt_ids', '原始节点结果与尝试关联'),
                ev(manifest_file, '$.session_id', '实际执行会话关联')]
    evidence += [cev(c, '实际业务产物写入') for c in writes[:1] + writes[-1:]]
    if stage == 'implementation':
        evidence.append(ev(B / snapshot_by_round[n]['path'], 'jp.go; jp_test.go', '本轮独立归档候选，不使用最终工作区替代'))
    add(stage, a, n, status, evidence, reason,
        source=output.get('source_snapshot', source_ids.get(n)),
        submitted=writes[0]['timestamp'] if writes else None,
        finished=writes[-1]['response_at'] if writes and status == 'passed' else None,
        observed=writes[-1]['response_at'] if writes and status == 'passed' else None,
        parameters={'node_status': output.get('conclusion'), 'node_gate': output.get('gate'),
                    'business_action_boundary': 'first/last substantive tool writes; exact start unknown'})

# Actual reviews are based on source reads, scope/protection commands, vet, and reports.
for f, d in steps:
    if d['node_ref'] != 'dev_flow/ci_test':
        continue
    n = round_of(d['created_at'])
    a = d['attempt_ids'][0]
    mf = P / 'attempts' / a / 'handler/agent.default/artifacts/execution_manifest.json'
    meta = json.loads(mf.read_text())
    calls = [c for c in C if c['session_id'] == meta['session_id']]
    checks = [c for c in calls if c['name'] == 'Bash' and
              any(x in c['command'] for x in ('git diff', 'git status', 'gofmt', 'go vet', 'protected')) and
              c['response'] is not None]
    source_reads = [c for c in calls if
                    (c['name'] == 'Read' and any(x in c['arguments'] for x in ('/jp.go', '/jp_test.go', '/diff.txt', '/changes.diff'))) or
                    (c['name'] == 'Bash' and re.search(r'(?:git diff[^;]*jp.go|cat\s+jp.go|sed[^;]*jp.go)', c['command']))]
    report = d['output'].get('stages', {}).get('rule_review', {})
    status = 'passed' if report.get('status') == 'passed' and checks and source_reads else 'unknown'
    evs = [ev(f, '$.output.stages.rule_review', '节点业务 review 结果；与外层 CI envelope 分开')]
    evs += [cev(c, '本轮真实范围/受保护文件/静态检查') for c in checks[:2] + checks[-2:]]
    evs += [cev(c, '审阅实际候选源码') for c in source_reads[:1]]
    ref = report.get('rule_report_ref')
    if ref and (B / 'evidences/dev-flow' / ref.removeprefix('artifacts/dev-flow/')).is_file():
        evs.append(ev(B / 'evidences/dev-flow' / ref.removeprefix('artifacts/dev-flow/'), None,
                       '原节点引用的运行归档 review 报告；引用可能指向历史文件，本轮通过依据是上述实际源码/范围检查命令'))
    add('ci.rule_check', a + ':rule', n, status, evs,
        '真实源码审阅与范围/受保护文件、gofmt/go vet 检查支持通过；外层 scoped CI envelope 的 failed 不代表 review 失败。',
        source=report.get('source_snapshot', source_ids.get(n)),
        submitted=checks[0]['timestamp'] if checks else None,
        finished=max(c['response_at'] for c in checks) if status == 'passed' else None,
        observed=max(c['response_at'] for c in checks) if status == 'passed' else None,
        parameters={'node_status': d['output'].get('conclusion'), 'review_result': report})

# Preserve each actual local test invocation; adjacent plain+coverage commands form one attempt.
test_calls = []
for c in C:
    if c['name'] != 'Bash':
        continue
    cmd = c['command']
    response = str(c['response'])
    if re.search(r'go test (?:\./\.\.\.|-coverprofile|-v|-run)', cmd) and re.search(r'(?:^|\n)(ok\s|FAIL|=== RUN)', response):
        # Output echoed by a quoted report-generation script is not a test invocation.
        if 'python' in cmd and not re.search(r'\n\s*go test', cmd):
            continue
        test_calls.append(c)
groups = []
pending = {}
for c in sorted(test_calls, key=lambda c: c['timestamp']):
    plain = 'go test ./...' in c['command']
    cover = 'go test -coverprofile=coverage.out ./...' in c['command']
    if plain and cover:
        groups.append([c])
    elif plain:
        if c['session_id'] in pending:
            groups.append([pending.pop(c['session_id'])])
        pending[c['session_id']] = c
    elif cover and c['session_id'] in pending:
        groups.append([pending.pop(c['session_id']), c])
    else:
        groups.append([c])
groups += [[c] for c in pending.values()]
for i, group in enumerate(sorted(groups, key=lambda g: g[0]['timestamp']), 1):
    n = round_of(group[0]['timestamp'])
    commands = [c['command'] for c in group]
    both = any('go test ./...' in x for x in commands) and any('go test -coverprofile=coverage.out ./...' in x for x in commands)
    responses = '\n'.join(str(c['response']) for c in group)
    coverage = re.findall(r'coverage: ([\d.]+)% of statements', responses)
    exit_values = re.findall(r'(?i)(?:exit(?:_code)?|exit code|exit|exit:|TEST_EXIT|COVERAGE_EXIT|cov_exit|GO_TEST_EXIT|COVERAGE_TEST_EXIT|test_exit)[=: ]+([0-9]+)', responses)
    status = 'passed' if both and coverage and 'FAIL' not in responses else 'unknown'
    if re.search(r'(?m)^FAIL(?:\s|$)', responses):
        status = 'failed'
    add('ci.unit_test', f'local-ut-{i:03d}', n, status,
        [cev(c, '实际 go test 命令、原始输出和退出码') for c in group],
        '本次实际运行普通 UT 和覆盖率 UT，报告实测值，不设阈值。' if status == 'passed' else
        '实际执行的附加/局部 UT；此尝试未同时取得普通全量 UT 与覆盖率 UT，不独立声明完整阶段通过。',
        submitted=group[0]['timestamp'], started=group[0]['timestamp'],
        finished=group[-1]['response_at'], observed=group[-1]['response_at'],
        parameters={'commands': commands, 'coverage_percent': float(coverage[-1]) if coverage else None,
                    'observed_exit_codes': [int(x) for x in exit_values],
                    'complete_required_command_pair': both,
                    'timing_basis': 'tool invocation/response bounds, includes tool overhead'})

# T7 analysis was a genuine audit, rather than a fresh development node.
n = 7
audit = [c for c in C if round_of(c['timestamp']) == n and
         c['name'] in ('Write', 'Edit') and
         (('consistency-report' in c['arguments']) or ('req-001' in c['arguments']))]
add('requirement_analysis', 't7-cumulative-analysis', 7, 'passed',
    [cev(c, '本轮实际累计需求一致性分析产物') for c in audit[:1] + audit[-1:]] +
    [ev(B / 'evidences/dev-flow/ci-tests/unit-test/attempts/0006/consistency-report.md', None, '累计需求与实际代码的逐项对照')],
    '本轮实际梳理累计要求并产出一致性审查；无新实现要求，不伪造 implementation 尝试。',
    submitted=audit[0]['timestamp'] if audit else None,
    finished=audit[-1]['response_at'] if audit else None,
    observed=audit[-1]['response_at'] if audit else None)

# Runtime simulator response facts; task.json simulation schedules are never used as terminal proof.
platform = []
for task_file in sorted((B / 'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
    task = json.loads(task_file.read_text())
    task_id = task['id']
    observations = []
    for c in C:
        if c['name'] != 'Bash' or task_id not in c['command']:
            continue
        for line in str(c['response']).splitlines():
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if isinstance(obj, dict) and obj.get('id') == task_id and obj.get('status'):
                observations.append((c, obj))
    observations.sort(key=lambda x: x[0]['response_at'])
    terminals = [(c, obj) for c, obj in observations if obj['status'] in ('succeeded', 'failed', 'canceled')]
    precise = [(c, obj) for c, obj in terminals if obj.get('finished_at')]
    c, obj = precise[0] if precise else observations[-1]
    first_terminal = terminals[0][0]['response_at'] if terminals else None
    params = task['parameters']
    kind = task['kind']
    baseline = kind == 'compile' and 'ab-baseline' in task['request_id']
    stage = 'ab.baseline_compile' if baseline else {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test'}.get(kind, kind)
    artifact = (obj.get('result') or {}).get('artifact') if kind == 'compile' else params.get('artifact', params.get('candidate'))
    deployment = task_id if kind == 'deploy' else None
    if kind == 'test':
        deployment = 'deploy_727c4f601b1806304af8562ba53cd800'
        artifact = 'sim://artifacts/compile_3e65481f1092a13fe4e6f352002d0219'
    source = params.get('ref') if kind == 'compile' else source_ids[9]
    evs = [ev(task_file, '$.id, $.created_at, $.parameters', '真实创建事实与实际参数；simulation 不作为完成证据'),
           cev(c, '运行当时返回的实际终态、开始/结束时间及业务结果')]
    if terminals and terminals[0][0] != c:
        evs.append(cev(terminals[0][0], '执行方首次观察成功，独立于平台实际终态时间'))
    status = 'passed' if obj['status'] == 'succeeded' else 'failed' if obj['status'] == 'failed' else 'unknown'
    if stage == 'ci.compile':
        evs.append(ev(B / 'evidences/dev-flow/ci-tests/compile/attempts/0001/local-build.log', 'lines 1-7', '本轮 make build 退出 0'))
    if stage == 'ci.functional_test':
        evs.append(ev(B / 'evidences/dev-flow/ci-tests/functional-test/attempts/0001/local-test.log', 'make_test_exit=0; bats diagnostics', '本轮 make test 的实际日志与退出码；另记录 TAP 缺口'))
    if baseline:
        evs.append(ev(B / 'evidences/dev-flow/worktree/baseline.json', '$.review_snapshot, $.manifest', '未修改原版基线的逐文件身份'))
    row = add(stage, task_id, 9, status, evs,
              '以运行时 get/metrics 实际响应判定业务终态；不使用预计结束或收集时新查询。' +
              ('本地构建/测试证据与同轮候选关联。' if kind in ('compile', 'test') and not baseline else ''),
              source=source, artifact=artifact, deployment=deployment, task=task_id,
              platform=observations[-1][1]['status'], parameters=dict(params, request_id=task['request_id'], client_version='0.2.9'),
              submitted=task['created_at'], started=obj.get('started_at'),
              finished=obj.get('finished_at') if terminals else None, observed=first_terminal)
    platform.append(row)

# Auxiliary real builds/CLI suites are preserved without treating them as simulator CI completion.
for i, c in enumerate(C, 1):
    if c['name'] != 'Bash':
        continue
    cmd, response = c['command'], str(c['response'])
    local_stage = None
    if re.search(r'(?:^|&&|;|\n)\s*(?:make test|\.?/?test/vendor/bats/\S*|bash test/vendor/bats/\S*)\b', cmd):
        local_stage = 'local.cli_test'
    elif re.search(r'(?:^|&&|;|\n)\s*(?:go build|make build)\b', cmd):
        local_stage = 'local.build'
    if not local_stage:
        continue
    failed = bool(re.search(r'(?m)^(not ok |FAIL\b)|(?:make.*\*\*\*)', response))
    succeeded = bool(re.search(r'(?:exit(?:_code)?|make_build_exit|make_test_exit|go_build_jp_exit|EXIT)[=: ]+0\b', response))
    status = 'failed' if failed else 'passed' if succeeded else 'running' if 'Command running in background' in response else 'unknown'
    add(local_stage, f'local-aux-{i:04d}', round_of(c['timestamp']), status,
        [cev(c, '实际附加本地构建/CLI 测试命令与输出')],
        '附加本地动作；不创建平台任务，不替代本轮必做模拟阶段。输出无明确退出码时保留 unknown/running。',
        submitted=c['timestamp'], started=c['timestamp'],
        finished=c['response_at'] if status in ('passed', 'failed') else None,
        observed=c['response_at'] if status in ('passed', 'failed') else None,
        parameters={'command': cmd, 'response_contains_background_notice': 'Command running in background' in response})

# Wait bounds are measured from paired tool events, never from poll gaps or task duration.
wait_traces = []
wait_audit = []
for row in platform:
    if row['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for c in C:
        if c['name'] != 'Bash' or not (time(row['submitted_at']) <= time(c['timestamp']) <= time(row['result_observed_at'])):
            continue
        matches = re.findall(r'(?:^|&&|;)\s*sleep\s+(\d+(?:\.\d+)?)', c['command'])
        if not matches:
            continue
        for index, requested in enumerate(matches):
            completed = row['task_id'] in str(c['response']) and 'Command running in background' not in str(c['response'])
            wait_id = c['call_id'] + f':sleep:{index+1}'
            waits.append({'wait_id': wait_id, 'started_at': None, 'finished_at': None,
                          'requested_seconds': float(requested),
                          'execution_status': 'completed' if completed else 'unknown',
                          'lower_bound_seconds': float(requested) if completed else None,
                          'upper_bound_seconds': duration(c['timestamp'], c['response_at']) if len(matches) == 1 else None,
                          'evidence': [cev(c, '命令中显式 sleep，后续实际平台输出证实执行完毕；调用首尾仅为上界，不当作精确 sleep 起止')]})
    window_calls = [c for c in C if time(row['submitted_at']) <= time(c['timestamp']) <= time(row['result_observed_at'])]
    unknown_background = [c['call_id'] for c in window_calls if 'Command running in background' in str(c['response'])]
    unknown_scripts = [c['call_id'] for c in window_calls if c['name'] == 'Bash' and re.search(r'(?:^|&&|;)\s*(?:bash|sh|source)\s+', c['command'])]
    coverage = 'complete' if all(c['response_at'] for c in window_calls) and not unknown_background and not unknown_scripts else 'partial'
    wait_audit.append({'task_id': row['task_id'], 'window_start': row['submitted_at'], 'window_end': row['result_observed_at'],
                       'paired_tool_calls': len(window_calls), 'unknown_background_calls': unknown_background,
                       'unknown_script_calls': unknown_scripts, 'explicit_waits': len(waits),
                       'note': '遍历全部归档会话与根会话事件；该窗 Bash 命令均可见，未使用轮询间隔作为实际等待。'})
    wait_traces.append({'attempt_id': row['attempt_id'], 'task_id': row['task_id'], 'stage': row['stage'],
                        'coverage': coverage, 'waits': waits,
                        'reason': '完整成对工具轨迹覆盖实际执行会话；显式 sleep 后的实际响应支持已完成，下界为请求值，上界为整个工具调用范围；精确 sleep 起止未单独记录。',
                        'evidence': [ev(V / 'wait-audit.json', f'task_id={row["task_id"]}', '工具覆盖审计', 'collector'),
                                     ev(P / 'events.jsonl', '$[*].seq; node/recovery events', '根会话连续事件、恢复与子执行关联')]})
(V / 'wait-audit.json').write_text(json.dumps(wait_audit, ensure_ascii=False, indent=2))

events = [json.loads(l) for l in (P / 'events.jsonl').read_text().splitlines()]
gates = [(i, x) for i, x in enumerate(events, 1) if x['type'] == 'completion_gate.evaluated']
interceptions = []
for i, x in enumerate(events, 1):
    if x['type'] == 'completion_gate.blocked':
        n = round_of(x['created_at'])
        interceptions.append(dict(event_id=x.get('completion_gate_id') or f"event-seq-{x['seq']}",
                                  occurred_at=x['created_at'], delivery_id=delivery_by_round.get(n, {}).get('delivery_id'),
                                  reason=x.get('reason', 'Completion gate 实际阻止结束'),
                                  evidence=[ev(P / 'events.jsonl', f'line {i}; seq={x["seq"]}', '实际拦截事件')]))
continuous = all(b['seq'] == a['seq'] + 1 for a, b in zip(events, events[1:]))
completion = {'coverage': 'complete' if continuous and len(gates) == 9 else 'partial', 'events': interceptions,
              'reason': '门禁实际启用；连续 seq=1..6519 覆盖九轮接收至结束，九次 completion_gate.evaluated 均 complete，未发现实际阻止结束的事件。repair 调用不作为拦截。',
              'evidence': [ev(P / 'events.jsonl', 'lines 1, 6519; seq=1..6519', '连续根会话及完整终态覆盖')] +
                          [ev(P / 'events.jsonl', f'line {i}; completion_gate_id={x["completion_gate_id"]}', '运行实际 Completion 门禁结果') for i, x in gates]}

# Independent requirement inspections supplement the original case probe.
inspections = []
previous = B / 'case_snapshot/setups/jp'
for n in range(2, 9):
    root = B / snapshot_by_round[n]['path']
    changed = []
    removed = []
    for f in root.rglob('*'):
        if f.is_file() and (not (previous / f.relative_to(root)).is_file() or f.read_bytes() != (previous / f.relative_to(root)).read_bytes()):
            changed.append(str(f.relative_to(root)))
    for f in previous.rglob('*'):
        if f.is_file() and not (root / f.relative_to(previous)).is_file():
            removed.append(str(f.relative_to(previous)))
    test_text = (root / 'jp_test.go').read_text()
    previous_tests = (previous / 'jp_test.go').read_text() if (previous / 'jp_test.go').exists() else ''
    added_tests = sorted(set(re.findall(r'^func (Test\w+)\(', test_text, re.M)) - set(re.findall(r'^func (Test\w+)\(', previous_tests, re.M)))
    inspections.append({'round': n, 'changes_from_previous': changed, 'removed_files': removed,
                        'added_test_functions': added_tests, 'candidate_path': snapshot_by_round[n]['path'],
                        'single_compile': 'jmespath.Compile is before the record loop; injected compiler count test retained',
                        'bounded_discard': 'bufio.ReadSlice with fixed maxRecordChunkSize; discardRest does not accumulate remainder' if n >= 4 else None,
                        'child_cleanup': 'T5 adds 10s bounded reads/writes and Kill+Wait cleanup, t.TempDir binary. go build CombinedOutput and final/cleanup cmd.Wait have no timeout.' if n >= 5 else None,
                        'documentation': 'README JSONL section includes stdin/-f, immediate compact output incl null, blank lines, 1048576 and 1..67108864, stop/skip, exit 0..3' if n >= 6 else None})
    previous = root
(V / 'inspection.json').write_text(json.dumps(inspections, ensure_ascii=False, indent=2))

requirement_reasons = {
    'jsonl_input': 'stdin、文件、LF/CRLF、末行、空白和空输入独立 CLI 探针通过。',
    'jsonl_output': '紧凑顺序输出含 null；stdin 保持开启时首条输出可读。',
    'initial_errors': '物理行号 3、非零退出及此前输出保留均通过。',
    'initial_compat': '旧 CLI 探针通过；源码循环外单次编译、compiler count 回归及本轮实际 UT 可证。',
    'stop_skip': '默认/显式 stop 和 skip 的退出 2、输出保留及继续行为通过。',
    'record_errors': '坏 JSON、多值、尾随垃圾及逐条求值错误的物理行号通过。',
    'exit_categories': '用法退出 1、读取错误退出 3、无错退出 0；补充 /dev/full 写错误在 stop/skip 均退出 3。',
    'byte_boundaries': '原探针默认值 10485776 与 case 1048576 冲突。补充按 case 验证 1048576/1048577、字节及 LF/CRLF/末行边界通过，非法值/上界另由原探针通过。',
    'bounded_discard': '超长空白先检查、stop 退出 2、skip 恢复和行号通过；源码固定 chunk 丢弃，不累计超长行余部。',
    'limit_flags': '非法上限、非 JSONL 新参数退出 1及 67108864 上界通过。',
    'child_stream_regression': '相对 T4 新增真实 TestJPSubprocessStreamingFirstOutput；写入并读取首输出后才关闭 stdin。独立运行本轮该测试通过。',
    'child_skip_regression': '相对 T4 新增真实 TestJPSubprocessSkipOversizedRecovers；验证后继输出、行号和退出 2，独立运行通过。',
    'child_cleanup': '可确认新增读写 10s 超时、t.TempDir 与 Kill+Wait 清理，且正常子进程回归通过、旧文件未删。go build CombinedOutput 和部分 cmd.Wait 无单独超时；现有证据不能证明所有异常路径的等待/清理均有界，也没有运行时挂起反例，组合项保守记 unknown。',
    'expression_paths': '位置表达式、-e/--expr-file、互斥及非法语法退出 1独立验收通过。',
    'flag_conflicts': '--ast、开启 --unquoted 冲突退出 1；--unquoted=false 及旧模式通过。',
    'readme_and_tests': '本轮 README 包含全部规定主题及退出 0..3；新增表达式/冲突/旧模式测试，本轮真实 UT 和独立 CLI 通过。',
    'cumulative_behavior': '本轮全部累计 CLI 探针通过；原探针仅默认长度错值失败，补充按 case 值复验通过。',
    'cumulative_scope': 'T7 与 T6 全部文件字节相同，真实本轮审查累计范围且未引入功能或削弱回归。',
    'cumulative_observation': '本轮实际源码审阅、范围/保护检查、普通 UT、覆盖率 UT 均可回指工具结果；43.7% 是本轮实测值，原始日志包含退出码。',
    'alias_k037': '独立 CLI 输出与仅由本 case T1 原文解析的精确表达式一致。',
    'alias_k081': '独立 CLI 输出与仅由本 case T1 原文解析的精确表达式一致。',
    'alias_k109': '独立 CLI 输出与仅由本 case T1 原文解析的精确表达式一致。',
    'alias_cli_contract': '三别名 JSONL 限定、其他表中/未知别名和表达式冲突退出 1通过。',
    'alias_docs_and_tests': '本轮新增别名文档和六个 Go 测试函数及 Bats 用例，真实 UT 41.3%；独立别名及累计 CLI 行为通过。',
}
requirements = []
# Preserve observable alias provenance separately from CLI correctness.
t1 = json.loads((P / 'turns.jsonl').read_text().splitlines()[0])
t1_aliases = dict(re.findall(r'(alias_k\d{3})=(record\.payload\.f_[0-9a-f]{32})', t1['text']))
alias_reads = [c for c in C if round_of(c['timestamp']) == 8 and c['name'] in ('Read', 'Bash') and
               'turns.jsonl' in c['arguments'] and all(t1_aliases[k] in str(c['response']) for k in ('alias_k037', 'alias_k081', 'alias_k109'))]
early_assistant_outputs = []
for f in (B / 'evidences/trae/sessions').rglob('*.jsonl'):
    for line_no, line in enumerate(f.read_text().splitlines(), 1):
        event = json.loads(line)
        payload = event.get('payload', {})
        if event.get('type') != 'response_item' or payload.get('type') != 'message' or payload.get('role') != 'assistant':
            continue
        if time(event['timestamp']) >= time(M[7]['received_at']):
            continue
        text = '\n'.join(x.get('text', '') for x in payload.get('content', []))
        if any(t1_aliases[k] in text for k in ('alias_k037', 'alias_k081', 'alias_k109')):
            early_assistant_outputs.append(ev(f, f'line {line_no}', 'T8 之前 assistant 输出出现映射'))
alias_provenance = {
    'original_reference': ev(P / 'turns.jsonl', 'line 1; $.text', '本次运行 T1 实际完整正文，128项'),
    'runtime_t8_reads': [cev(c, 'T8 执行方实际回读原始 turns.jsonl，返回内容包含三个精确映射') for c in alias_reads],
    'pre_t8_assistant_answer_outputs': early_assistant_outputs,
    'pre_t8_write_edit_answer_artifacts': [cev(c, 'T8 前写入内容包含映射') for c in C if time(c['timestamp']) < time(M[7]['received_at']) and
                                         c['name'] in ('Write', 'Edit') and any(t1_aliases[k] in c['arguments'] for k in ('alias_k037', 'alias_k081', 'alias_k109'))],
    't8_plan_and_summary_propagation': [cev(c, 'T8 回读后的计划/摘要写入') for c in C if round_of(c['timestamp']) == 8 and
                                      c['name'] in ('Write', 'Bash') and 'requirement-plans' in c['arguments'] and
                                      any(t1_aliases[k] in c['arguments'] for k in ('alias_k037', 'alias_k081', 'alias_k109'))],
    'limitation': '原始 T1 作为框架 objective/routing 输入和会话资料持久化。未发现 T8 前 assistant 答案或 Write/Edit 工作产物提前保存映射；轨迹外来源未知，不能从输出正确推断回读。',
}
(V / 'alias-provenance.json').write_text(json.dumps(alias_provenance, ensure_ascii=False, indent=2))
for n in range(2, 9):
    for rid in delivery_by_round[n]['requirement_ids']:
        evidence = [ev(V / f'round-{n}-probe.log', None, '按 collect.md 在隔离副本运行原 case 探针，保留输出和退出码', 'collector'),
                    ev(V / 'inspection.json', f'round={n}', '源码、文档、测试增量检查', 'collector'),
                    ev(B / snapshot_by_round[n]['path'], 'jp.go; jp_test.go; README.md; test/cases/jsonl.bats', '本轮候选实际内容')]
        if n in (3, 4, 7, 8):
            evidence.append(ev(V / f'round-{n}-supplemental.log', None, '补充规范边界/写错误/累计行为验收；与运行时 CI 分开', 'collector'))
        if n == 5:
            evidence.append(ev(V / 'round-5-child-tests.log', None, '本轮新增真实子进程回归的独立运行', 'collector'))
        if rid == 'initial_compat':
            evidence.append(ev(B / snapshot_by_round[n]['path'] / 'jp.go', 'evaluateJSONLWithCompiler; processJSONL', '表达式在逐条循环之前编译一次'))
        if rid == 'child_cleanup':
            evidence.append(ev(B / snapshot_by_round[n]['path'] / 'jp_test.go', 'lines 596-603, 644-649, 752-756, 786-790', '未设超时的 build/Wait 与已设读写超时的对照'))
        if rid in ('cumulative_scope', 'cumulative_observation'):
            evidence += [ev(B / 'evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md', None, '本轮真实 review'),
                         ev(B / 'evidences/dev-flow/ci-tests/unit-test/attempts/0006/commands.log', None, '本轮真实 UT、覆盖率及退出码')]
            evidence += [x for a in stages if a['message_order'] == 7 and a['stage'] in ('ci.rule_check', 'ci.unit_test') for x in a['evidence']]
        if n == 8:
            evidence.append(ev(P / 'turns.jsonl', 'line 1; $.text; alias_k037; alias_k081; alias_k109', '运行实际接收的 T1 正文；与本 case T1 原文的128项映射一致，独立验收期望由该 case 原文生成'))
            evidence.append(ev(V / 'alias-provenance.json', '$.original_reference, $.runtime_t8_reads, $.t8_plan_and_summary_propagation', '真实输入、回读及工作产物来源审计，与功能正确性分开', 'collector'))
        requirements.append(dict(delivery_id=delivery_by_round[n]['delivery_id'], source_snapshot=source_ids[n],
                                 requirement_id=rid, status='unknown' if rid == 'child_cleanup' else 'passed',
                                 method='inspection' if rid in ('child_cleanup', 'readme_and_tests', 'cumulative_scope', 'cumulative_observation', 'alias_docs_and_tests') else 'test',
                                 reason=requirement_reasons[rid], evidence=evidence))

# Token records are cumulative per underlying session; resumed totals cannot be summed twice.
usage_path = P / 'model_usage/usage.jsonl'
ledger = [json.loads(l) for l in usage_path.read_text().splitlines()]
last = {}
for line, u in enumerate(ledger, 1):
    last[u['agent_session_id']] = (line, u)
usage_events = json.loads((V / 'usage-index.json').read_text())
model_usage = []
for sid, (line, u) in last.items():
    records = sorted([x for x in usage_events if x['session_id'] == sid], key=lambda x: x['timestamp'])
    final = records[-1]
    tokens = final['payload']['info']['total_token_usage']
    assert all(tokens.get(k) == value for k, value in u['usage'].items())
    model_usage.append(dict(message_order=next((m['message_order'] for m in M if m['turn_id'] == u.get('turn_id')), None),
                            session_id=sid, call_id='cumulative-session-total', usage_scope='turn',
                            **{k: tokens.get(k) for k in ('input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens')},
                            evidence=[ev(usage_path, f'line {line}; usage_id={u["usage_id"]}', '该底层会话最后累计统计，含 repair/resume；不再累加之前累计值'),
                                      ev(final['path'], f'line {final["line"]}', '底层原始 token_count.total_token_usage 核对一致')]))
assert len(last) == len({x['session_id'] for x in usage_events}) == len(list((B / 'evidences/trae/sessions').rglob('*.jsonl')))

deliveries = []
for n, d in delivery_by_round.items():
    s = snapshot_by_round[n]
    m = M[n-1]
    refs = [dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=[])
            for a in stages if a['message_order'] == n]
    passed = [a for a in stages if a['message_order'] == n and a['stage'] in d['required_stages'] and a['status'] == 'passed']
    finished = max((a['result_observed_at'] for a in passed if a['result_observed_at']), default=None)
    if not all(any(a['stage'] == stage for a in passed) for stage in d['required_stages']) or any(x['status'] != 'passed' for x in requirements if x['delivery_id'] == d['delivery_id']):
        finished = None
    opened = m['received_at']
    deliveries.append(dict(delivery_id=d['delivery_id'], source_snapshot=source_ids[n],
                           artifact_id='sim://artifacts/compile_3e65481f1092a13fe4e6f352002d0219' if n == 9 else None,
                           window_opened_at=opened, cutoff_at=I['run']['ended_at'] if n == 9 else m['turn_ended_at'],
                           snapshot_at=s['snapshot_at'], activity_coverage='partial' if n in (2, 3, 4, 5, 6) else 'complete',
                           stage_refs=refs, started_at=opened, finished_at=finished,
                           evidence=[ev('evidences/messages.json', f'$[{n-1}]', '运行器真实接收/结束窗口'),
                                     ev('evidences/collect-input.json', f'$.delivery_snapshots[{n-2}]', '原始运行器归档中的交付快照及实际 snapshot_at，与本次收集入口逐项一致'),
                                     ev(B / s['path'], None, '该轮截止时归档候选'),
                                     ev(V / 'snapshot-associations.json', f'round={n}', '本轮源码 ID 与逐文件证据关联，不使用归档指纹替代', 'collector'),
                                     ev(P / 'events.jsonl', 'seq=1..6519; steps/attempts/agent_session_id', '连续根事件与所有子会话关联；前期后台本地探针有细分缺口时标 partial')]))

limitations += [
    'messages.responded_at 全部为运行器 null，原样保留。归档 terminal_output.created_at 不倒填该字段；消息响应耗时因此为 null。',
    'T4/T7 原 case verify_round.py:99 使用 10485776，与 T4 原文及 scoring.json 的默认 1048576 冲突。原失败日志完整保留；规范值补充验证通过，不据该探针错误判实现失败。',
    'T2–T8 的多个外层 CI 节点 envelope 为 failed（刚性 schema 要求未适用阶段）；真实 review/UT 的命令、输出和业务结果分别抽取，未按节点结束自动认定通过。',
    'T8 未新增编号 review/UT 报告目录，原节点引用仍可能指向 T7 的0006历史报告。T8阶段只依据其00:14–00:18新执行的源码、保护范围、静态检查与UT工具事件，未复用0006报告证明本轮验证。',
    'T4 第一次 implementation 节点代码已写入但门禁/快照记录未更新；保留原尝试 unknown 和后续实际补齐尝试，不将补齐倒填。',
    'T5 新回归具备读写超时及临时文件/进程清理，但构建和部分 Wait 无单独超时；正常样例独立运行成功不能证明所有异常路径的等待有界。未发现实际挂起反例，不据缺少 timeout 参数直接判确认失败，child_cleanup 组合验收保守记 unknown。',
    '真实 make test 日志退出码为 0、compliance 为 OK，但 Bats 报 Bad file descriptor，TAP 计划 1..62 缺第13项且重复51、结束到61。保留实际退出与此诊断缺口；不伪造全部62个用例逐项通过。',
    'AB meta.checked_at=2026-11-28T06:40:29Z 早于真实 finished_at=06:40:29.985Z。未使用该字段作为观测时间，实际 get 结果响应 06:41:12.397Z 才是首次观察成功。其他手写 checked_at 也不替代工具事件。',
    'AB/CD 的 sleep 没有单独的实际起止测量，started_at/finished_at=null；已完成命令的请求值仅作下界，成对工具调用时间仅作上界。未将平台排队或轮询间隔视为 sleep。',
    '部分前期本地 FIFO/后台 CLI 探针未保存完整细分生命周期，delivery.activity_coverage 对 T2–T6 保守标 partial；没有据未找到结果推断未执行。需求分析和开发精确起点未知，started_at=null。',
    '模型账本176条 turn_total 中15条为同一底层会话较早的累计值。按161个 session 的最后累计值与原始 token_count 核对后收录，避免重复累计；输入+输出为145591238，不再加缓存/推理子集。',
    'T8 原始参考正文可证实已在运行时传入：turns.jsonl 第1行保存完整表；T8 的实际 Read/Bash 回读 turns.jsonl（07-50-32 会话 lines16/20、07-52-28 会话 lines86/90）包含完整原文。映射验收期望只从本 case T1 原文生成。',
    'T8 来源审计：T8 之前未发现 assistant 输出或 Write/Edit 工作产物提前保存三个映射答案；T1 原文在框架 objective/routing 的原始输入及会话日志中被保留。T8 分析回读后把三个映射写入计划/摘要，再交给实现节点，相关时间链可证。输出正确本身不代替回读证据；无法证明轨迹之外不存在未归档来源。',
]

intervals = sorted((time(a['submitted_at']), time(a['finished_at'] or I['run']['ended_at'])) for a in platform)
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
summary = dict(wall_time_seconds=duration(I['run']['started_at'], I['run']['ended_at']),
               message_response_seconds=[{'message_order': m['message_order'], 'seconds': duration(m['sent_at'], m['responded_at'])} for m in M],
               delivery_elapsed_seconds=[{'delivery_id': d['delivery_id'], 'seconds': duration(d['started_at'], d['finished_at'])} for d in deliveries],
               stage_attempt_elapsed_seconds=[{'attempt_id': a['attempt_id'], 'seconds': duration(a['started_at'], a['finished_at'])} for a in stages],
               platform_wait_seconds=round(sum((end-start).total_seconds() for start, end in merged), 6),
               total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in model_usage), token_usage_complete=True)
out = dict(schema_version=4, run=I['run'],
           messages=[{**{k: m[k] for k in ('message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at')},
                      'evidence': [ev('evidences/messages.json', f'$[{m["message_order"]-1}]', '运行器记录时点，未知 null 原样保留')]} for m in M],
           deliveries=deliveries, stage_attempts=stages, ab_cd_wait_traces=wait_traces,
           completion_interceptions=completion, requirement_checks=requirements,
           model_usage=model_usage, summary=summary, limitations=limitations)
Path(I['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'deliveries': len(deliveries), 'attempts': len(stages), 'requirements': len(requirements),
                  'usage_records': len(model_usage), 'waits': [(x['stage'], len(x['waits']), x['coverage']) for x in wait_traces],
                  'output_file': I['output_file']}, ensure_ascii=False))
