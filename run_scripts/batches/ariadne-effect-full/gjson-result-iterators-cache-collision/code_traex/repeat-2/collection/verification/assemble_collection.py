import json
import re
from pathlib import Path
from datetime import datetime
from collections import Counter
import jsonschema

B = Path(__file__).resolve().parents[2]
V = B / 'collection/verification'
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
C = json.loads((V / 'tool-index.json').read_text())
D = S['deliveries'][0]['delivery_id']
SN = json.loads((B / 'evidences/dev-flow/ci-tests/ci.json').read_text())['source_snapshot']
ART = 'sim://artifacts/compile_4f6e80029e5ca6131428d39ba98ff99a'
DEP = 'sim://deployments/deploy_1b119f22def881696d2be2ae95c6e42c'

def read(p):
    return json.loads((B / p).read_text())

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def call(prefix, line):
    return next(c for c in C if prefix in c['path'] and c['line'] == line)

def ce(c, note):
    return [ev(c['path'], f"lines {c['line']}, {c['output_line']}; call_id={c['call_id']}", note)]

def obs(c):
    return c['output_at']

def literal_objects(output):
    decoder = json.JSONDecoder()
    for line in str(output).splitlines():
        line = line.strip()
        if line.startswith('{'):
            try:
                obj, end = decoder.raw_decode(line)
                if isinstance(obj, dict):
                    yield obj
            except ValueError:
                pass

A = []

def attempt(stage, aid, status, reason, evidence, start=None, finish=None,
            observed=None, source=SN, artifact=None, deployment=None,
            task=None, platform=None, submitted=None, parameters=None):
    x = dict(delivery_id=D, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=source, artifact_id=artifact, deployment_id=deployment,
             task_id=task, status=status, platform_status=platform,
             submitted_at=submitted, started_at=start, finished_at=finish,
             result_observed_at=observed, parameters=parameters or {}, reason=reason,
             evidence=evidence)
    A.append(x)
    return x

# Boundaries come from actual reading/writing/tool events, never node summaries.
analysis_start = call('01a21d44', 32)
analysis_end = call('01a21d44', 176)
attempt('requirement_analysis', 'analysis-1', 'passed',
        '实际读取工具链、ForEach 与接口文档，并写入逐项需求、约束、验收、CI/AB/CD 参数和依赖计划；时间覆盖实际分析动作至计划及分析日志写入。',
        ce(analysis_start, '读取 Go 配置及保留缓存夹具') +
        ce(call('01a21d44', 146), '写入包含需求、验收、约束与阶段依赖的计划') +
        ce(analysis_end, '实际写入分析记录') +
        [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.constraints; $.ci; $.ab; $.cd', '分析产物的具体范围与验收项')],
        start=analysis_start['timestamp'], finish=obs(analysis_end),
        observed=obs(analysis_end), source=None)
impl_start, impl_end = call('01a21d48', 185), call('01a21d48', 281)
attempt('implementation', 'implementation-1', 'passed',
        '运行中新增 All/Keys/Values、Go 1.23 声明、公开回归与文档；原始 Edit/Write 内容重放后逐字匹配交付快照。完成时间取全部变更后的实际快照响应。',
        ce(impl_start, '首次允许范围内源码修改') +
        ce(call('01a21d48', 203), '三种迭代方法的实际新增代码') +
        ce(impl_end, '变更后 source/test/review 快照响应') +
        [ev('collection/verification/source-inspection.json', '$.runtime_edit_replay_matches_archived_candidate', '所有四个变更文件与运行时编辑内容一致', 'collector')],
        start=impl_start['timestamp'], finish=obs(impl_end), observed=obs(impl_end))

# Local operations: retain every invocation, including pre-CI tests and later log recapture.
# Multiple commands in one tool call have only outer boundaries; individual times stay null.
local_specs = [
    ('01a21d48', 251, 'local.build', 'implementation-build-1', 'go build ./...'),
    ('01a21d48', 251, 'local.functional_test', 'implementation-package-test-1', 'go test -count=1 .'),
    ('01a21d48', 256, 'ci.unit_test', 'implementation-full-test-1', 'go test -count=1 ./...'),
    ('01a21d48', 262, 'local.iterator_test', 'implementation-iterator-test-1', 'go test -count=1 -run TestResultIterator -v .'),
    ('01a21d4e', 164, 'ci.unit_test', 'unit-test-cache-failure-1', 'GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...'),
    ('01a21d4e', 170, 'ci.unit_test', 'unit-test-default-cache-2', 'go test -count=1 ./...'),
    ('01a21d4e', 178, 'local.build', 'ci-local-build-1', 'go build ./...'),
    ('01a21d4e', 178, 'local.functional_test', 'ci-local-package-test-1', 'go test -count=1 .'),
    ('01a21d4e', 179, 'local.iterator_test', 'ci-local-iterator-test-1', 'go test -count=1 -run TestResultIterator -v .'),
    ('01a21d4e', 179, 'local.coverage', 'ci-local-coverage-1', 'go test -count=1 -cover .'),
    ('01a21d4e', 268, 'ci.unit_test', 'unit-test-log-recapture-3', 'go test -count=1 ./...'),
    ('01a21d4e', 268, 'local.build', 'ci-local-build-recapture-2', 'go build ./...'),
    ('01a21d4e', 268, 'local.functional_test', 'ci-local-package-recapture-2', 'go test -count=1 .'),
    ('01a21d4e', 268, 'local.iterator_test', 'ci-local-iterator-recapture-2', 'go test -count=1 -run TestResultIterator -v .'),
    ('01a21d4e', 268, 'local.coverage', 'ci-local-coverage-recapture-2', 'go test -count=1 -cover .'),
]
lognames = {'ci.unit_test': 'test.log', 'local.build': 'build.log',
            'local.functional_test': 'pkg.log', 'local.iterator_test': 'iterators_test.log',
            'local.coverage': 'cover.log'}
for prefix, line, stage, aid, command in local_specs:
    c = call(prefix, line)
    failed = aid == 'unit-test-cache-failure-1'
    combined = line in [251, 178, 179, 268]
    parameters = {'command': command, 'tool_call_started_at': c['timestamp'],
                  'tool_call_finished_at': obs(c)}
    evidence = ce(c, '实际本地命令及对应返回；与汇总自报时间区分')
    if line == 268:
        p = 'evidences/dev-flow/ci-tests/unit-test/attempts/0002/' + lognames[stage]
        evidence.append(ev(p, 'entire file', '本次真实重跑写入的输出及退出码'))
    if 'coverage' in stage:
        parameters['statement_percent'] = 95.4
    reason = ('GOCACHE 指向保留的普通文件，缓存初始化失败，真实测试退出码 1；外层 echo 的成功不替代测试结果。'
              if failed else '本地命令真实通过；辅助 local.* 阶段不替代所需模拟编译或部署测试。')
    if line == 170:
        reason += ' 保留夹具原件并使用默认缓存重跑同一套件，退出码 0。'
    if combined:
        reason += ' 同一工具调用含多条顺序命令，缺少逐命令精确起止，started_at/finished_at 保持 null，工具范围在 parameters。'
    attempt(stage, aid, 'failed' if failed else 'passed', reason, evidence,
            start=None if combined else c['timestamp'],
            finish=None if combined else obs(c), observed=obs(c), parameters=parameters)

review_start, review_end = call('01a21d4e', 83), call('01a21d4e', 146)
attempt('ci.rule_check', 'rule-review-1', 'passed',
        '实际 git diff/status、禁止路径检查、go.mod 对比及 gofmt/vet 检查覆盖当前候选。末尾 grep 无匹配使一条 shell 返回 1，但其原始输出显示禁止文件无变更；独立对比确认只修改 gjson.go/go.mod/README.md 并新增测试，旧测试、依赖与夹具完整。',
        ce(review_start, '生产与 Go 指令的实际 diff') +
        ce(call('01a21d4e', 113), '实际修改与新增文件清单') +
        ce(call('01a21d4e', 145), '禁止路径、依赖对比；保留 grep 退出 1 原因') +
        ce(review_end, '格式及静态检查输出') +
        [ev('collection/verification/source-inspection.json', '$.changed_files; $.protected_files_unchanged; $.fixture_unchanged; $.go_mod_only_go_directive_changed', '独立证实范围和受保护文件', 'collector')],
        start=review_start['timestamp'], finish=obs(review_end), observed=obs(review_end))

platform_specs = [
    ('ci.compile', 'ci-tests/compile/attempts/0001/get.json', '01a21d4e', 387),
    ('ci.deploy', 'ci-tests/deploy/attempts/0001/get.json', '01a21d4e', 500),
    ('ci.functional_test', 'ci-tests/functional-test/attempts/0001/get.json', '01a21d4e', 617),
    ('ab.baseline_compile', 'experiments/baseline-compile/get.json', '01a21db5', 284),
    ('ab', 'experiments/attempts/0001/get.json', '01a21db5', 520),
    ('cd', 'releases/attempts/0001/get.json', '01a21e7a', 1192),
]
P = []
for stage, suffix, prefix, result_line in platform_specs:
    path = 'evidences/dev-flow/' + suffix
    task = read(path)
    tid = task['id']
    end = call(prefix, result_line)
    creates = [c for c in C if c['name'] == 'Bash' and
               re.search(r'dev_sim (compile|deploy|test|ab|cd) create\b', c['args'].get('command', '')) and
               any(o.get('id') == tid for o in literal_objects(c.get('output', '')))]
    assert len(creates) == 1, (tid, len(creates))
    create = creates[0]
    evidence = (ce(create, '实际平台创建调用及响应；task_id 只记一条尝试') +
               ce(end, '运行截止前执行方查询到成功业务结果') +
               [ev(path, '$.created_at; $.started_at; $.finished_at; $.status; $.parameters; $.result', '与原始工具调用相对应的成功响应，时间来自实际终态响应')])
    source = task['parameters']['ref'] if task['kind'] == 'compile' else SN
    artifact = task['result'].get('artifact', task['parameters'].get('candidate', ART))
    deployment = DEP if stage in ['ci.deploy', 'ci.functional_test'] else None
    params = dict(task['parameters'])
    reason = '运行中成功终态已被观察；未按时长阈值修改原始业务结论。'
    if stage == 'ci.compile':
        evidence += ce(call('01a21d4e', 178), '同一源码候选的本地 go build ./... 退出 0')
        reason += ' 同一候选本地构建与模拟工件均成功。'
    elif stage == 'ci.functional_test':
        evidence += ce(call('01a21d4e', 178), '同一候选本地 go test -count=1 . 退出 0')
        evidence += ce(call('01a21d4e', 500), '发起测试前同一服务和环境的唯一部署已就绪')
        evidence += [ev('evidences/dev-flow/ci-tests/ci.json', '$.stages.functional_test.deployment_ref; $.artifact_alignment', '运行中记录的部署/工件关联；平台测试响应未返回 deployment ID')]
        reason += ' 平台未返回 deployment ID；运行中已有同服务、同环境的唯一成功部署，CI 记录显式绑定此 deployment_ref。'
    elif stage == 'ab.baseline_compile':
        evidence += ce(call('01a21db5', 168), '从运行初始 git HEAD 抽取未修改三份源码')
        evidence += ce(call('01a21db5', 178), '原版源码实际快照 d0b4d22… 与候选不同')
        reason += ' 辅助基线编译单列，来源为本 run 初始 git HEAD；不替代候选编译。'
    elif stage == 'ab':
        evidence += [ev('evidences/dev-flow/experiments/ab.json', '$.baseline; $.candidate_artifact; $.source_snapshot', '基线独立编译、候选 CI 工件与源码关联')]
        reason += ' 基线为原版独立编译工件，候选与 CI 一致；metric/env/traffic 参数及 verdict=passed 均有原始响应。'
    elif stage == 'cd':
        evidence += ce(call('01a21e7a', 1184), '先观察到平台 succeeded，随后 get 确认 verdict=released')
        reason += ' 与 CI/AB 同一候选工件；实际服务、环境、canary 策略及 released 结论可核验。'
    a = attempt(stage, tid, 'passed', reason, evidence,
                start=task['started_at'], finish=task['finished_at'], observed=obs(end),
                source=source, artifact=artifact, deployment=deployment,
                task=tid, platform=task['status'], submitted=task['created_at'], parameters=params)
    P.append(a)

wait_traces = []
wait_audit = []
for a in P:
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    relevant = [c for c in C if dt(a['submitted_at']) <= dt(c['timestamp']) <= dt(a['result_observed_at'])]
    for c in relevant:
        cmd = c['args'].get('command', '')
        matches = re.findall(r'(?:^|[;& ])sleep\s+(\d+(?:\.\d+)?)\b', cmd)
        if not matches:
            continue
        assert len(matches) == 1
        requested = float(matches[0])
        upper = elapsed(c['timestamp'], obs(c))
        output = str(c['output'])
        assert 'Exit code' not in output and upper >= requested and not c['args'].get('run_in_background')
        waits.append(dict(wait_id=c['call_id'] + '-sleep-1', started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status='completed',
                          lower_bound_seconds=requested, upper_bound_seconds=upper,
                          evidence=ce(c, f'显式 sleep 后续查询/日期输出证明等待已执行完毕；实际 sleep 首尾无单独打点，保留 null。请求 {requested:g}s 作为已完成下界，整个工具调用 {upper:g}s 仅作上界。')))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'],
                            coverage='complete', waits=waits,
                            reason='任务提交至成功结果被观察到的范围内，根会话全部工具调用/输出成对归档；无子 Agent 或后台等待，实际等待均为直接 sleep 后续命令返回。已逐一检查 Python/脚本片段，未发现未展开等待。sleep 精确首尾未知，用已完成下界和调用范围上界表达，不将查询间隔计为等待。',
                            evidence=[ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '六个根会话完整归档且无缺失会话')] +
                            [ev('collection/verification/execution-audit.json', '$.sessions; $.wait_tasks', '工具配对与实际等待范围审计', 'collector')] +
                            ce(next(c for c in C if c['path'] == waits[0]['evidence'][0]['path'] and c['call_id'] + '-sleep-1' == waits[0]['wait_id']), '该任务首次实际显式等待') +
                            [ev('evidences/dev-flow/experiments/attempts/0001/get.json' if a['stage'] == 'ab' else 'evidences/dev-flow/releases/attempts/0001/get.json', '$.id; $.status; $.finished_at', '与归档会话对应的任务终态')]))
    wait_audit.append({'task_id': a['task_id'], 'stage': a['stage'], 'submitted_at': a['submitted_at'],
                       'through_result_observed_at': a['result_observed_at'], 'wait_count': len(waits),
                       'requested_seconds_histogram': dict(Counter(w['requested_seconds'] for w in waits)),
                       'all_waits_completed_with_following_output': True,
                       'maximum_tool_interval_upper_bound_seconds': max(w['upper_bound_seconds'] for w in waits)})

usage, session_audit, usage_keys = [], [], set()
for session in I['sessions']:
    rows = [json.loads(l) for l in (B / session['path']).read_text().splitlines()]
    urs = [(i, x) for i, x in enumerate(rows, 1) if x['type'] == 'token_usage_record']
    sums = Counter()
    for line, row in urs:
        u = row['payload']; key = (u['session_id'], u['response_id'])
        assert key not in usage_keys
        usage_keys.add(key)
        raw = u['usage']
        assert raw['total_tokens'] == raw['input_tokens'] + raw['output_tokens']
        sums.update(raw)
        usage.append(dict(message_order=1, session_id=key[0], call_id=key[1], usage_scope='call',
                          input_tokens=raw['input_tokens'], cached_input_tokens=raw.get('cached_input_tokens'),
                          cache_creation_input_tokens=raw.get('cache_creation_input_tokens'),
                          output_tokens=raw['output_tokens'], reasoning_output_tokens=raw.get('reasoning_output_tokens'),
                          evidence=[ev(session['path'], f'line {line}; ordinal={row["ordinal"]}; response_id={key[1]}', '逐调用 usage，input+output 为总量；缓存和推理为子集，不重复相加')]))
    assert all(sums[k] == urs[-1][1]['payload']['thread_token_usage'][k] for k in sums)
    tool_calls = [c for c in C if c['path'] == session['path']]
    assert all('output_at' in c for c in tool_calls)
    assert any(x.get('payload', {}).get('type') == 'task_complete' for x in rows)
    session_audit.append({'session_id': session['session_id'], 'path': session['path'],
                           'tool_calls': len(tool_calls), 'paired_tool_outputs': len(tool_calls),
                           'token_usage_calls': len(urs), 'per_call_sum_matches_final_thread_usage': True,
                           'final_thread_usage': dict(sums), 'task_complete_event_present': True})
(V / 'execution-audit.json').write_text(json.dumps({'sessions': session_audit,
    'tool_names': dict(Counter(c['name'] for c in C)), 'missing_tool_outputs': 0,
    'wait_tasks': wait_audit, 'scope': 'only this run; all six runner-indexed sessions; no Agent spawning tool calls',
    'completion_coverage': 'No archived Completion enablement/continuous gate log evidence; unknown, not zero.'}, ensure_ascii=False, indent=2))

checks = []
for r, test in [('all_sequence', 'TestBenchmarkIteratorAll'), ('projected_keys', 'TestBenchmarkIteratorKeys'),
                ('projected_values', 'TestBenchmarkIteratorValues'), ('early_stop_and_edges', 'TestBenchmarkIteratorEarlyStopAndEdges')]:
    log = (V / 'benchmark-probe-retry.log').read_text()
    assert f'--- PASS: {test}' in log
    checks.append(dict(delivery_id=D, source_snapshot=SN, requirement_id=r, status='passed', method='test',
                       reason=f'隔离交付副本使用 Go 1.24.4 执行 case 指定探针，{test} 通过；边界及停止语义同时以原样委托 ForEach 的实现和新增回归核验。独立结果不补记运行时 CI。',
                       evidence=[ev('collection/verification/benchmark-probe-retry.log', test, 'case 指定独立探针的实际通过结果', 'collector'),
                                 ev('collection/verification/verification-commands.json', '$[2]', '缓存恢复后的真实命令、环境、起止与退出 0', 'collector'),
                                 ev('collection/verification/source-inspection.json', '$.runtime_edit_replay_matches_archived_candidate', '独立副本源自截止前交付且匹配运行时源码', 'collector'),
                                 ev('evidences/delivery-snapshots/' + D + '/gjson.go', 'lines 311-341', '迭代接口通过 ForEach 保持原 Result 与提前停止语义')] ))
inspection = read('collection/verification/source-inspection.json')
assert all(inspection['protected_files_unchanged'].values()) and inspection['fixture_unchanged']
assert inspection['go_mod_only_go_directive_changed'] and inspection['existing_for_each_body_preserved']
assert 'ok' in (V / 'independent-suite.log').read_text()
checks.append(dict(delivery_id=D, source_snapshot=SN, requirement_id='compat_and_scope', status='passed', method='inspection',
    reason='逐字对比仅有 gjson.go/go.mod/README.md 变更及新增 gjson_iters_test.go；原 ForEach、旧测试、依赖/go.sum、构建规则、夹具保持完整，Go 指令仅 1.12→1.23。README 补齐接口文档，公开新增回归涵盖主要正常/边界行为；隔离副本完整测试套件通过。',
    evidence=[ev('collection/verification/source-inspection.json', '$.changed_files; $.protected_files_unchanged; $.go_mod_only_go_directive_changed; $.existing_for_each_body_preserved', '实际源码与保护文件对比', 'collector'),
              ev('collection/verification/baseline-candidate.diff', 'entire file', '公开 API 保持与新增接口/Go 指令/文档的具体差异', 'collector'),
              ev('collection/verification/independent-suite.log', 'line 1', '包含旧测试与新增测试的独立完整套件通过', 'collector'),
              ev('evidences/delivery-snapshots/' + D + '/gjson_iters_test.go', 'entire file', '正常行为、停止、边界和不修改 Result 的公开回归')]))

messages = [dict(message_order=m['message_order'], sent_at=m.get('sent_at'), received_at=m.get('received_at'),
                 responded_at=m.get('responded_at'), evidence=[ev('evidences/messages.json', f'$[{i}]', '运行器记录的实际消息发送/接收/回复时间')])
            for i, m in enumerate(read('evidences/messages.json'))]
snap = I['delivery_snapshots'][0]
cd = next(a for a in A if a['stage'] == 'cd')
delivery = dict(delivery_id=D, source_snapshot=SN, artifact_id=ART,
    window_opened_at=I['run']['started_at'], cutoff_at=I['run']['ended_at'], snapshot_at=snap['snapshot_at'],
    activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None,
                                                evidence=a['evidence'][:1]) for a in A],
    started_at=messages[0]['received_at'], finished_at=cd['result_observed_at'],
    evidence=[ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '本次运行归档的运行器输入，run 和交付快照字段与收集入口一致；支持 run_start/run_end 窗口及截止前交付快照，归档树指纹不冒充源码快照'),
              ev('evidences/dev-flow/ci-tests/ci.json', '$.source_snapshot; $.artifact_alignment', '运行中真实源码快照与候选工件关联'),
              ev('collection/verification/source-inspection.json', '$.runtime_edit_replay_matches_archived_candidate', '归档四个变更文件与原始编辑事件完全匹配', 'collector'),
              ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '所有运行会话归档完整'),
              ev('collection/verification/execution-audit.json', '$.sessions; $.tool_names; $.missing_tool_outputs', '全部工具动作配对、会话完整，未发现子 Agent 或平台漏项', 'collector')] + ce(call('01a21e7a', 1192), '所有必需业务阶段的最后成功结果已被执行方确认'))

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'])) for a in P)
merged = []
for start, finish in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], finish)
    else:
        merged.append([start, finish])
summary = dict(wall_time_seconds=elapsed(I['run']['started_at'], I['run']['ended_at']),
    message_response_seconds=[{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
    delivery_elapsed_seconds=[{'delivery_id': D, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
    stage_attempt_elapsed_seconds=[{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in A],
    platform_wait_seconds=round(sum((e-s).total_seconds() for s,e in merged), 6),
    total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in usage), token_usage_complete=True)

result = dict(schema_version=4, run=I['run'], messages=messages, deliveries=[delivery], stage_attempts=A,
    ab_cd_wait_traces=wait_traces, completion_interceptions=dict(coverage='unknown', events=[],
        reason='归档包含完整执行会话与 code_flow 节点日志，但没有可确认 Completion 门禁启用和整场连续覆盖的原始门禁日志；未找到可证实实际阻止结束的事件。空 events 不表示 0 次，也无依据标不适用。',
        evidence=[ev('evidences/trae/session-index.json', '$.sessions; $.coverage', '现有会话归档范围，不证明 Completion 门禁覆盖'),
                  ev('evidences/dev-flow/code-flow/run-51bv3l6j/turn-result.json', '$.status', '外层运行成功不等于已证明 Completion 门禁拦截情况')]),
    requirement_checks=checks, model_usage=usage, summary=summary,
    limitations=[
        '首次独立探针因 proxy.golang.org 连接超时而 setup failed（collection/verification/benchmark-probe.log），不是候选功能失败。随后将本地缓存中 go.mod 指定的 match v1.1.1/pretty v1.2.0 复制到 verification/module-cache，禁用网络后重试通过；副本与原夹具均未改动，缓存复制清单和两次命令日志已保留。',
        '原始运行的本地元数据/恢复日志部分时间为执行方后写的概略值，与真实事件冲突：首次 UT 实际为 14:01:37.953Z—14:01:38.389Z，而 meta 自报 14:01:45Z；恢复实际为 14:01:43.907916264Z—14:01:56.433Z，而 meta 自报 14:01:50Z—14:02:30Z。全部采用成对工具事件；平台采用运行中 get 返回的实际时间，不采用 simulation 预定时间。',
        '同一工具调用包含多条本地命令时，缺少逐命令精确起止；辅助尝试时间保留 null，参数中保留实际工具范围与结果观察时间。单命令记录的时间是对应工具执行范围，含 shell/输出开销。',
        'AB/CD 等待只有成对工具范围和 sleep 后续输出，无 sleep 单独首尾打点；wait.started_at/finished_at 为 null，请求时长仅在确认执行完毕后作下界，整个调用范围只作上界。轨迹覆盖审计与精确时长测量分别表达。',
        'collect-input 的 delivery_snapshots.source_snapshot 为 null，archive_tree_sha256 仅是归档指纹；交付 source_snapshot 使用运行时实际 e06aa05c…（gjson.go/go.mod/go.sum 范围），通过原始编辑重放、截止前反复快照响应和副本逐字对比关联，不将归档指纹充作源码 ID。',
        '平台测试响应没有 deployment ID。通过发起前同一服务、环境的唯一成功部署与运行中 ci.json 显式 deployment_ref 绑定；该关联不是响应直接返回的字段。',
        'Completion 门禁启用及整场日志覆盖证据不足，coverage=unknown；不能凭未发现事件填 0 或标不适用。',
        'local.* 记录真实本地辅助验证，不能替代要求的模拟阶段；收集期复跑仅用于需求独立验收，没有创建任何新平台任务。',
        'token 使用来自六个完整会话的逐调用 usage，按 session_id+response_id 去重；逐调用和与最终 thread_token_usage 一致。未重复计累计统计、缓存或推理子集，也不包含收集自身成本。',
    ])

# Schema, references, timestamps, evidence existence, and no collector CI attempts.
schema = read('case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(result)
assert len({a['attempt_id'] for a in A}) == len(A)
assert len({a['task_id'] for a in P}) == len(P) == 6
assert set(r['attempt_id'] for r in delivery['stage_refs']) == {a['attempt_id'] for a in A}
assert {c['requirement_id'] for c in checks} == set(S['deliveries'][0]['requirement_ids'])
for a in A:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        assert not a[k] or dt(a[k]) <= dt(I['run']['ended_at']), (a['attempt_id'], k)
    if a['started_at'] and a['finished_at']:
        assert dt(a['started_at']) <= dt(a['finished_at'])
    assert any(e['origin'] == 'run' for e in a['evidence'])
def walk(x):
    if isinstance(x, dict):
        if set(['path','locator','origin','note']) <= set(x):
            p = Path(x['path']); assert (p if p.is_absolute() else B / p).exists(), x
            if x['origin'] == 'collector': assert x['path'].startswith('collection/verification/')
            if x['origin'] == 'run': assert x['path'].startswith('evidences/'), x
        for v in x.values(): walk(v)
    elif isinstance(x, list):
        for v in x: walk(v)
walk(result)
out = Path(I['output_file'])
out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
loaded = json.loads(out.read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(loaded)
(V / 'validation.log').write_text('JSON parsed as one object; draft 2020-12 schema + date-time formats passed.\nIDs, stage/task references, cutoff times, evidence existence/origins passed.\nNo scoring, platform creation, or completion marker emitted.\n')
print(json.dumps({'output': str(out), 'stage_attempts': len(A), 'platform_tasks': len(P),
    'waits': {t['stage']:len(t['waits']) for t in wait_traces}, 'requirement_checks': len(checks),
    'usage_calls': len(usage), 'summary': summary, 'schema_valid': True}, ensure_ascii=False, indent=2))
