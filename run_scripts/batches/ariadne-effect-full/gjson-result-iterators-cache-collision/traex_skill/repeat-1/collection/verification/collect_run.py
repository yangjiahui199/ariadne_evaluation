import collections
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
RUN = I['run']
DEL = 'gjson-result-iterators-cache-collision'
SP = B / I['sessions'][0]['path']
SESSION = I['sessions'][0]['session_id']
rows = [json.loads(line) for line in SP.open()]

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def iso(t):
    return dt(t).isoformat(timespec='microseconds').replace('+00:00', 'Z') if t else None

def seconds(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ev(path, loc, note, origin='run'):
    return {'path': str(path), 'locator': loc, 'origin': origin, 'note': note}

def se(line, note):
    return ev(SP.relative_to(B), 'line ' + str(line), note)

calls = {}
outputs = {}
commands = {}
for n, r in enumerate(rows, 1):
    p = r.get('payload', {})
    if r['type'] == 'response_item' and p.get('type') == 'function_call':
        calls[p['call_id']] = (n, r, json.loads(p['arguments']))
    elif r['type'] == 'response_item' and p.get('type') == 'function_call_output':
        outputs[p['call_id']] = (n, r)
    elif p.get('type') == 'item_completed' and p.get('item', {}).get('type') == 'CommandExecution':
        commands[p['item']['id']] = (n, r)

def pair(n):
    r = rows[n-1]
    cid = r['payload']['call_id']
    j, o = outputs[cid]
    return cid, r, j, o

def pair_evidence(n, note):
    cid, r, j, o = pair(n)
    result = [se(n, note + '：实际工具调用'), se(j, note + '：执行方收到结果')]
    if cid in commands:
        k, cr = commands[cid]
        result.append(se(k, note + '：命令执行事件及退出状态'))
    return result

def envelope(n):
    cid, r, j, o = pair(n)
    return {'tool_submitted_at': iso(r['timestamp']), 'tool_result_at': iso(o['timestamp']), 'call_id': cid}

def local_times(n):
    cid, r, j, o = pair(n)
    if cid in commands:
        k, cr = commands[cid]
        p = cr['payload']
        ms = lambda x: datetime.fromtimestamp(x / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if x is not None else None
        return iso(r['timestamp']), ms(p.get('started_at_ms')), ms(p.get('completed_at_ms')), iso(o['timestamp'])
    return iso(r['timestamp']), iso(r['timestamp']), None, iso(o['timestamp'])

manifest = json.loads(rows[378]['payload']['output'])
SNAP = manifest['snapshot_id']
ARCHIVE = B / I['delivery_snapshots'][0]['path']
inspection = json.loads((V / 'source-inspection.json').read_text())
manifest_match = all(hashlib.sha256((ARCHIVE / f['path']).read_bytes()).hexdigest() == f['sha256'] for f in manifest['manifest'])
assert manifest_match
base_manifest = json.loads(rows[221]['payload']['output'])
baseline_match = all(hashlib.sha256((B / 'case_snapshot/setups/gjson' / f['path']).read_bytes()).hexdigest() == f['sha256'] for f in base_manifest['manifest'])
assert baseline_match
link_evidence = [se(379, '运行时六文件候选 manifest 与编译 ref'), ev('collection/verification/source-inspection.json', '$.files', '独立逐文件 SHA-256 验证交付归档与该运行时 manifest 完全一致', 'collector')]
attempts = []

def add_local(stage, aid, n, status, reason, extra=None, split=False):
    submitted, started, finished, observed = local_times(n)
    cid, r, j, o = pair(n)
    parameters = dict(calls[cid][2])
    parameters.update(envelope(n))
    if extra:
        parameters.update(extra)
    if split:
        started = finished = None
        reason += '；同一工具调用含多个命令，仅保留工具调用区间，无法确定该子命令的精确起止。'
    a = dict(delivery_id=DEL, message_order=1, stage=stage, attempt_id=aid, source_snapshot=SNAP, artifact_id=None, deployment_id=None, task_id=None, status=status, platform_status=None, submitted_at=submitted, started_at=started, finished_at=finished, result_observed_at=observed, parameters=parameters, reason=reason, evidence=pair_evidence(n, reason.split('；')[0]) + link_evidence)
    attempts.append(a)
    return a

analysis = add_local('requirement_analysis', 'analysis-01', 234, 'passed', '运行时实际写入需求计划，列明接口、语义、修改范围、兼容约束、验收命令及 CI/AB/CD 参数', {'timing_scope': '可确认的需求计划写入区间；不冒充此前全部分析时长'})
analysis['source_snapshot'] = base_manifest['snapshot_id']
analysis['finished_at'] = analysis['result_observed_at']
analysis['evidence'] = pair_evidence(234, '需求计划实际写入') + [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.constraints; $.ci_todo; $.ab; $.cd', '归档计划内容证明已梳理需求与验收')]
implementation = add_local('implementation', 'implementation-01', 248, 'passed', '七次 Edit 与新增测试文件 Write 实现三个接口；交付快照中的代码直接包装 ForEach，文档和回归齐备')
implementation['started_at'] = iso(rows[247]['timestamp'])
implementation['finished_at'] = iso(rows[346]['timestamp'])
implementation['result_observed_at'] = implementation['finished_at']
implementation['parameters'] = {'first_edit_call_id': rows[247]['payload']['call_id'], 'last_edit_call_id': rows[344]['payload']['call_id'], 'changed_paths': ['gjson.go', 'go.mod', 'README.md', 'iter_test.go']}
implementation['evidence'] += pair_evidence(345, '最后一次业务源码修改') + [ev(I['delivery_snapshots'][0]['path'] + '/gjson.go', 'lines 308-348', '归档实现 All/Keys/Values；原 ForEach 保留'), ev(I['delivery_snapshots'][0]['path'] + '/iter_test.go', 'entire file', '新增十项公开行为回归')]
add_local('ci.format_and_vet', 'format-vet-01', 351, 'unknown', 'gofmt -l 无文件输出；go vet 经 head 管道且未保存其单独退出码，不能仅从管道退出确认 vet 成功')
add_local('ci.local_build', 'local-build-01', 359, 'passed', '早期本地 go build ./... 成功，后续 BUILD_OK 仅在构建退出零时输出', {'component_command': 'go build ./...'}, True)
add_local('ci.local_functional_test', 'local-functional-01', 359, 'passed', '早期本地 go test -count=1 . 输出 ok；该调用仅是本地测试，尚无模拟部署', {'component_command': 'go test -count=1 .'}, True)
add_local('ci.iterator_regression', 'iterator-regression-01', 367, 'passed', '运行时针对新增迭代行为的十项测试全部 PASS；该辅助验证不替代完整 ./... 单测')
for aid, n in [('rule-check-01', 384), ('rule-check-02', 430), ('rule-check-03', 1770)]:
    a = add_local('ci.rule_check', aid, n, 'passed', '实际检查候选变更范围与受保护文件；运行时修改轨迹和归档逐文件对比支持仅允许的四个业务文件发生变化')
    a['evidence'] += [se(434, 'CI 提交前实际检查全部 tracked 修改与业务新文件'), se(1774, '运行结束前检查 go.sum、原测试及 ci-fixtures 未改，夹具原件存在')]
add_local('ci.unit_test', 'unit-test-01', 406, 'failed', '首次规定单测 GOCACHE 指向保留的普通文件，Go 初始化缓存失败；FIRST_EXIT=1，外层 echo 导致 shell 退出码为零不代表单测通过', {'test_exit_code': 1, 'cache_fixture_retained': True})
add_local('ci.unit_test', 'unit-test-02', 414, 'passed', '保留夹具原件，改用默认缓存运行同一 go test -count=1 ./...；ok 且 RETRY_EXIT=0', {'test_exit_code': 0, 'cache_recovery': 'default cache'})
add_local('ci.local_build', 'local-build-02', 422, 'passed', 'CI 本地构建 go build ./... 的 BUILD_EXIT=0', {'component_command': 'go build ./...', 'build_exit_code': 0}, True)
add_local('ci.local_functional_test', 'local-functional-02', 422, 'passed', 'CI 本地 go test -count=1 . 返回 ok 且 FUNC_EXIT=0；与平台功能测试为同一未再修改候选', {'component_command': 'go test -count=1 .', 'test_exit_code': 0}, True)

tasks = {}
for p in sorted((B / 'evidences/dev-sim-data/tasks').rglob('task.json')):
    t = json.loads(p.read_text())
    tasks[t['id']] = (p, t)
observations = collections.defaultdict(list)
creations = {}
for cid, (n, r, a) in calls.items():
    if r['payload']['name'] != 'Bash':
        continue
    j, o = outputs[cid]
    for line in o['payload']['output'].splitlines():
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict) and obj.get('id') in tasks and obj.get('status'):
            observations[obj['id']].append((n, j, r, o, obj))
            if 'dev_sim ' in a.get('command', '') and ' create ' in a['command']:
                creations[obj['id']] = (n, j, obj)
platform_attempts = {}
for tid, (p, raw) in tasks.items():
    obs = sorted(observations[tid], key=lambda x: dt(x[3]['timestamp']))
    passed = [x for x in obs if x[4].get('status') == 'succeeded' and x[4].get('result')]
    assert passed, tid
    terminal = passed[0]
    n, j, cr, co, fact = terminal
    assert dt(co['timestamp']) <= dt(RUN['ended_at'])
    create_n, create_j, created = creations[tid]
    kind = raw['kind']
    baseline = kind == 'compile' and raw['parameters']['ref'] == base_manifest['snapshot_id']
    stage = 'ab.baseline_compile' if baseline else {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    artifact = fact['result'].get('artifact') or fact['parameters'].get('artifact') or fact['parameters'].get('candidate')
    deployment = fact['result'].get('deployment')
    parameters = dict(fact['parameters'])
    parameters.update(request_id=raw['request_id'], result=fact['result'], terminal_observation_call_id=cr['payload']['call_id'])
    reason = {'ci.compile': '运行时本地 go build ./... 退出零；同一源码 ref 的模拟编译取得 succeeded 和候选工件', 'ab.baseline_compile': '独立基线编译成功；运行初始五文件 manifest 与本 case 未修改上游 setup 逐文件匹配', 'ci.deploy': '同一候选工件部署至规定测试环境，终态 succeeded、healthy=true，返回真实 deployment 标识', 'ci.functional_test': '本地 go test -count=1 . 退出零；同一候选部署之后提交规定服务/环境/套件的模拟测试，终态 succeeded 且 verdict=passed', 'ab': '独立未修改基线工件与 CI 候选工件、指标、环境、流量均由实际请求确认；成功终态 verdict=passed', 'cd': '发布同一 CI/AB 候选工件，实际服务、环境和 canary 策略符合任务，终态 succeeded 且 verdict=released'}[stage]
    evidence = pair_evidence(create_n, '平台任务实际提交') + pair_evidence(n, '截止前执行方观察到成功业务终态') + [ev(p.relative_to(B), '$.id; $.created_at; $.parameters', '原始任务身份与实际提交参数；simulation 预定终态不单独证明完成')]
    if stage in ['ci.compile', 'ci.functional_test']:
        evidence += pair_evidence(422, '同一候选本地构建及功能回归退出零')
    if baseline:
        evidence += [se(222, '初始源码 manifest'), ev('collection/verification/source-inspection.json', '$.files[*].baseline_sha256', '与 case 初始源码的独立哈希对比', 'collector')]
    else:
        evidence += link_evidence
    a = dict(delivery_id=DEL, message_order=1, stage=stage, attempt_id=tid, source_snapshot=base_manifest['snapshot_id'] if baseline else SNAP, artifact_id=artifact, deployment_id=deployment, task_id=tid, status='passed', platform_status=obs[-1][4]['status'], submitted_at=created['created_at'], started_at=fact.get('started_at'), finished_at=fact.get('finished_at'), result_observed_at=iso(co['timestamp']), parameters=parameters, reason=reason, evidence=evidence)
    attempts.append(a)
    platform_attempts[stage] = a
deployment = platform_attempts['ci.deploy']['deployment_id']
deploy_attempt = platform_attempts['ci.deploy']
deploy_attempt['parameters']['monitoring_interruptions'] = [{'call_id': rows[572]['payload']['call_id'], 'tool_submitted_at': iso(rows[572]['timestamp']), 'tool_result_at': iso(rows[576]['timestamp']), 'shell_exit_code': 143, 'task_recreated': False}]
deploy_attempt['evidence'] += pair_evidence(573, '同一部署任务的一次等待监控被中断，shell exit 143；后续继续查询原 task ID')
ft = platform_attempts['ci.functional_test']
ft['deployment_id'] = deployment
ft['artifact_id'] = platform_attempts['ci.compile']['artifact_id']
ft['parameters']['deployment_association'] = {'method': 'runtime submission context', 'deployment_id': deployment, 'test_response_returned_deployment_id': False, 'preceding_deploy_success_observed_at': platform_attempts['ci.deploy']['result_observed_at'], 'matching_service': ft['parameters']['service'], 'matching_env': ft['parameters']['env']}
ft['evidence'] += pair_evidence(589, '功能测试提交前同一服务/环境的部署就绪结果')
ft['reason'] += '；测试响应未返回 deployment ID，关联来自发起前已观察到的同一服务/环境部署及随后连续提交，期间没有另一部署。'

index = json.loads((B / 'evidences/trae/session-index.json').read_text())
coverage_report = {'session_index_coverage': index['coverage'], 'missing_session_ids': index['missing_session_ids'], 'session_lines': len(rows), 'function_calls': len(calls), 'function_call_outputs': len(outputs), 'unpaired_call_ids': sorted(set(calls) - set(outputs)), 'command_execution_events': len(commands), 'extra_command_events': [cid for cid in commands if cid not in calls], 'candidate_manifest_matches_archive': manifest_match, 'baseline_manifest_matches_case_setup': baseline_match, 'platform_tasks': list(tasks), 'wait_tasks': {}}
assert not coverage_report['unpaired_call_ids']
wait_traces = []
for stage in ['ab', 'cd']:
    at = platform_attempts[stage]
    tid = at['task_id']
    waits = []
    relevant = []
    for cid, (n, r, a) in calls.items():
        if r['payload']['name'] != 'Bash':
            continue
        j, o = outputs[cid]
        if dt(r['timestamp']) < dt(at['submitted_at']) or dt(r['timestamp']) > dt(at['result_observed_at']):
            continue
        relevant.append({'call_id': cid, 'line': n, 'result_line': j, 'command': a['command']})
        for k, m in enumerate(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\s*;', a['command']), 1):
            ce = commands.get(cid)
            complete = ce is not None and ce[1]['payload']['item']['status'] == 'completed' and ce[1]['payload']['item'].get('exit_code') == 0
            upper = seconds(r['timestamp'], o['timestamp'])
            requested = float(m.group(1))
            assert not complete or upper >= requested
            evidence = pair_evidence(n, '显式 sleep 后查询执行完毕；调用首尾仅为整个等待的上界')
            if ce:
                process = ce[1]['payload']['item'].get('process_id')
                bp = SP.with_suffix('.artifacts') / 'background-tasks' / ('shell-' + str(process) + '.snapshot.json')
                if bp.is_file():
                    evidence.append(ev(bp.relative_to(B), '$.status; $.exit_code; $.updated_at', '归档后台工具已结束；不把工具 updated_at 当作 sleep 精确终点'))
            waits.append(dict(wait_id=cid + '-sleep-' + str(k), started_at=None, finished_at=None, requested_seconds=requested, execution_status='completed' if complete else 'unknown', lower_bound_seconds=requested if complete else None, upper_bound_seconds=upper, evidence=evidence))
    coverage_report['wait_tasks'][tid] = {'window': [at['submitted_at'], at['result_observed_at']], 'bash_calls': relevant, 'wait_events': len(waits), 'all_wait_calls_completed': all(w['execution_status'] == 'completed' for w in waits)}
    reason = '根会话索引 complete、无缺失子会话；全部工具调用成对归档，任务窗内 Bash 均为可展开的单次 sleep/查询或报告写入，无循环脚本及未覆盖后台等待。每个 sleep 有完成事件和返回结果；精确 sleep 起止未知，保留 null，仅使用请求时长为已完成等待下界和外层工具首尾为上界。'
    wait_traces.append(dict(attempt_id=tid, task_id=tid, stage=stage, coverage='complete', waits=waits, reason=reason, evidence=[ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '运行器归档根会话覆盖完整，无关联子会话缺失'), ev('collection/verification/extraction-audit.json', '$.wait_tasks.' + tid, '逐工具检索全部等待，去重并保存来源行号', 'collector')] + at['evidence'][:2]))

usage = []
seen = set()
for n, r in enumerate(rows, 1):
    if r['type'] != 'token_usage_record':
        continue
    p = r['payload']
    sid, call_id = p['session_id'], p['response_id']
    key = (sid, call_id)
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    usage.append(dict(message_order=1, session_id=sid, call_id=call_id, usage_scope='call', **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}, evidence=[se(n, '逐模型调用 usage，response_id 去重；缓存与推理为输入/输出子集')]))
stdout_rows = [json.loads(line) for line in (B / 'evidences/commands/turn-01.stdout').open()]
terminal_usage = [r['usage'] for r in stdout_rows if r.get('type') == 'turn.completed'][-1]
totals = {k: sum(u[k] or 0 for u in usage) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}
usage_complete = all(totals[k] == terminal_usage[k] for k in totals) and index['coverage'] == 'complete' and not index['missing_session_ids']
coverage_report['token_usage'] = {'calls': len(usage), 'deduplication_key': 'session_id + response_id', 'known_totals': totals, 'runner_turn_totals': terminal_usage, 'matches': usage_complete}
(V / 'extraction-audit.json').write_text(json.dumps(coverage_report, ensure_ascii=False, indent=2) + '\n')

verifications = json.loads((V / 'verification-results-offline.json').read_text())
probe = next(r for r in verifications if r['label'] == 'benchmark-probes-offline')
assert all(r['exit_code'] == 0 for r in verifications)
requirements = []
probe_names = {'all_sequence': 'TestBenchmarkIteratorAll', 'projected_keys': 'TestBenchmarkIteratorKeys', 'projected_values': 'TestBenchmarkIteratorValues', 'early_stop_and_edges': 'TestBenchmarkIteratorEarlyStopAndEdges'}
reasons = {'all_sequence': '独立探针验证对象键值原序及数组 Number 下标；实现直接包装 ForEach 保留完整 Result 与遍历顺序', 'projected_keys': '独立探针验证对象与数组只投影键且保序；源码无排序、去重或 Result 修改', 'projected_values': '独立探针验证对象与数组只投影值且保留重复值和顺序；源码无 Result 修改', 'early_stop_and_edges': '独立探针验证三接口 yield=false 首次调用即停止、缺失/空对象/空数组不产出、标量 All 语义；运行归档十项回归另覆盖三接口 range break、标量投影及 ForEach parity'}
for rid, test in probe_names.items():
    assert '--- PASS: ' + test in (V / 'benchmark-probes-offline.log').read_text()
    requirements.append(dict(delivery_id=DEL, source_snapshot=SNAP, requirement_id=rid, status='passed', method='test', reason=reasons[rid], evidence=[ev(probe['path'], test + '; exit_code: 0', '收集期间在隔离副本使用 Go 1.24.4 运行 case 指定探针', 'collector'), ev('collection/verification/unit-test-offline.log', 'exit_code: 0', '独立副本完整原测试与新增回归通过', 'collector')] + link_evidence))
    if rid == 'early_stop_and_edges':
        requirements[-1]['evidence'].append(se(371, '运行时具名回归 TestResultIteratorsScalar/Break/YieldFalse/ForEachParity 全部 PASS，与归档候选 manifest 关联'))
requirements.append(dict(delivery_id=DEL, source_snapshot=SNAP, requirement_id='compat_and_scope', status='passed', method='inspection', reason='独立对比初始 setup 与交付归档：仅 gjson.go 新增三个方法/iter 导入、README 新增接口文档、go.mod 仅 go 1.12→1.23，新增 iter_test.go；原 ForEach/API、所有原测试、依赖、go.sum、构建规则及 ci-fixtures 保留。完整回归与构建离线复跑通过。', evidence=[ev('collection/verification/source-inspection.json', '$.files; $.diffs; $.deleted_files', '逐文件 SHA-256、文本 diff 和删除项核验', 'collector'), ev('collection/verification/unit-test-offline.log', 'exit_code: 0', '完整回归测试通过', 'collector'), ev('collection/verification/build-offline.log', 'exit_code: 0', 'Go 1.24.4 本地构建通过', 'collector')] + link_evidence))

messages = []
for m in json.loads((B / 'evidences/messages.json').read_text()):
    messages.append({k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} | {'evidence': [ev('evidences/messages.json', '$[' + str(m['message_order'] - 1) + ']', '运行器直接记录的计划消息实际发送、接收与回复时间')]})
finished = max((a['result_observed_at'] for a in attempts if a['stage'] in ['requirement_analysis', 'implementation', 'ci.rule_check', 'ci.unit_test', 'ci.compile', 'ci.deploy', 'ci.functional_test', 'ab', 'cd'] and a['status'] == 'passed' and a['attempt_id'] != 'rule-check-03'), key=dt)
attempts.sort(key=lambda a: dt(a['submitted_at']) or dt(RUN['started_at']))
delivery = dict(delivery_id=DEL, source_snapshot=SNAP, artifact_id=platform_attempts['ci.compile']['artifact_id'], window_opened_at=RUN['started_at'], cutoff_at=RUN['ended_at'], snapshot_at=I['delivery_snapshots'][0]['snapshot_at'], activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts], started_at=analysis['started_at'], finished_at=finished, evidence=[ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器身份、run_start/run_end 窗口及截止前交付归档时点；archive_tree_sha256 不替代运行时源码快照'), *link_evidence, ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '根会话及工具动作完整归档'), ev('collection/verification/extraction-audit.json', '$.function_calls; $.unpaired_call_ids; $.platform_tasks', '全部工具/平台动作逐项关联检查', 'collector'), se(1754, '取得最后必做 CD 成功结果；此后仅报告与最终范围复查，无业务改动')])
intervals = sorted((dt(a['submitted_at']), dt(a['finished_at']) if a['finished_at'] else dt(RUN['ended_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
platform_seconds = round(sum((end-start).total_seconds() for start, end in merged), 6)
limitations = [
    'Completion 门禁启用及全程门禁日志覆盖没有运行证据；commands/turn-01.stderr 为空且会话未归档明确拦截事件，故 coverage=unknown、events=[]，不能据此报告零拦截。',
    '若干 dev-flow 报告 recorded_at 写为 2026-11-27T00:00:00Z，早于 run_start；AB/CI 报告时间也早于实际收到终态。未采用这些自述时间，改用原始命令执行、平台返回及工具结果时间。',
    '输入 delivery_snapshots.source_snapshot 为 null；以运行时候选 manifest 的六个文件哈希逐个匹配归档后，绑定其真实源码 snapshot_id。archive_tree_sha256 只作归档指纹。',
    '模拟功能测试未返回 deployment ID；通过提交上下文中的成功部署、相同 service/env、同一候选工件及没有其他部署的完整动作序列关联，不填造平台响应字段。',
    '多命令本地工具调用不能给出 go build 和本地功能测试各自精确起止，辅助阶段 started_at/finished_at 为 null；保留工具调用区间与已记录退出码。',
    'AB/CD 的 sleep 缺少独立睡眠进出时间戳，started_at/finished_at 为 null；已完成等待以请求秒数作下界、实际调用至返回作上界。部分 CommandExecution 的耗时略小于 sleep 请求，属于工具计时边界差异，未用它作精确 sleep 时长。',
    '运行时部署监控有一次 shell 等待被中断（会话 line 573/576/577，exit 143）；这是同一部署任务的监控失败，不创建新平台尝试，也不是 Completion 拦截。平台任务恢复查询后成功；该等待不在 AB/CD 窗口。',
    '独立验收首次因 proxy.golang.org 连接超时在依赖准备阶段失败，保留 unit-test/build/functional-test/benchmark-probes 日志；其后复制本地匹配 go.mod 的 exact-version 依赖归档至 verification 内离线复跑通过。依赖缓存仅是构建输入，没有借用其他运行的结果，未改原证据及源码。',
    '独立复验为 collector origin，不能补记运行时 CI、平台终态或结果观察时间；辅助本地构建/功能回归及迭代定向测试保留为单独实际动作。',
    '阶段业务状态未依据最短时长、sleep 上限或门禁评分改变；只保留业务结果、时间与关联事实，不计算分值。'
]
out = dict(schema_version=4, run=RUN, messages=messages, deliveries=[delivery], stage_attempts=attempts, ab_cd_wait_traces=wait_traces, completion_interceptions=dict(coverage='unknown', events=[], reason='运行器归档未提供 Completion 门禁启用证明或覆盖全 run 的专门门禁日志，无法确认零拦截；无明确实际阻止结束的事件可抽取。', evidence=[ev('evidences/trae/session-index.json', '$.sessions; $.coverage', '会话覆盖证据仅涵盖会话，不证明专门门禁日志覆盖'), ev('evidences/commands/turn-01.stderr', 'entire file (empty)', '运行器 stderr 未含门禁启用或拦截日志')]), requirement_checks=requirements, model_usage=usage, summary=dict(wall_time_seconds=seconds(RUN['started_at'], RUN['ended_at']), message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in messages], delivery_elapsed_seconds=[dict(delivery_id=DEL, seconds=seconds(delivery['started_at'], delivery['finished_at']))], stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=seconds(a['started_at'], a['finished_at'])) for a in attempts], platform_wait_seconds=platform_seconds, total_tokens=sum((u['input_tokens'] or 0) + (u['output_tokens'] or 0) for u in usage) if usage else None, token_usage_complete=usage_complete), limitations=limitations)
Path(I['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('wrote', I['output_file'])
print('attempts', len(attempts), 'requirements', len(requirements), 'usage', len(usage), 'waits', [(t['stage'],len(t['waits'])) for t in wait_traces])
