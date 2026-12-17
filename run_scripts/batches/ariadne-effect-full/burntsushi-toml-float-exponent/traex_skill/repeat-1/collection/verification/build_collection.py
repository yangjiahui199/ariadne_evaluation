import json
from datetime import datetime
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parents[1]
inp = json.loads((B / 'collection/collect-input.json').read_text())
run = inp['run']
delivery_id = 'burntsushi-toml-float-exponent'
snapshot = 'fd99e8ab0da8958acc67d719e2c7cc5e6df05d9f48ccfa9b17b20dd770433a2c'
snapshot_path = 'evidences/delivery-snapshots/' + delivery_id
index = json.loads((B / 'evidences/trae/session-index.json').read_text())
root_path = 'evidences/' + next(s['path'] for s in index['sessions'] if s['root'])
child_path = 'evidences/' + next(s['path'] for s in index['sessions'] if not s['root'])
rows = [json.loads(s) for s in (B / root_path).read_text().splitlines()]


def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def lines(a, b, note):
    return evidence(root_path, f'lines {a}-{b}', note)


link = [
    lines(423, 427, '运行时源码快照命令返回候选 SHA256 标识；此后没有业务源码修改。'),
    evidence('collection/verification/source-inspection.json', '$.encode_matches_recorded_edits; $.test_matches_recorded_write_and_edit; $.changed; $.added; $.removed', '交付源码逐字匹配运行时最终 Edit/Write；其余源码和 case 初始源码完全一致，关联运行时候选。', 'collector'),
]


def attempt(identifier, stage, status, submit_line, result_line, reason, parameters=None,
            extra=None, source=snapshot):
    a = rows[submit_line - 1]
    z = rows[result_line - 1]
    params = dict(parameters or {})
    params['timing_basis'] = 'submitted_at 与 result_observed_at 取工具调用及结果事件；内部业务动作无独立起止时间，started_at/finished_at 保留 null。'
    result = {
        'delivery_id': delivery_id, 'message_order': 1, 'stage': stage,
        'attempt_id': identifier, 'source_snapshot': source, 'artifact_id': None,
        'deployment_id': None, 'task_id': None, 'status': status,
        'platform_status': None, 'submitted_at': a['timestamp'],
        'started_at': None, 'finished_at': None, 'result_observed_at': z['timestamp'],
        'parameters': params, 'reason': reason,
        'evidence': [lines(submit_line, result_line, reason)] + list(extra or []),
    }
    return result


attempts = []
attempts.append(attempt('analysis-1', 'requirement_analysis', 'passed', 295, 297,
    '运行时写入计划，具体梳理公共入口、精度、指数格式、特殊值、修改范围、验收命令及 CI/AB/CD 门禁；采用真实写入事件而非文档内自填时间。',
    extra=[evidence('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.implementation_todo; $.ci_todo; $.ab; $.cd', '完整需求、约束和验收映射。')], source=None))
attempts.append(attempt('implementation-1', 'implementation', 'passed', 307, 390,
    '实际修改两个 FormatFloat 分支和 floatAddDecimal，新增独立回归文件，并修订新测试。交付快照与这些最终修改一致；具体正确性另由独立需求项验收。',
    extra=[evidence(snapshot_path + '/encode.go', 'lines 287-341', 'float32/64 使用 g 格式并避免指数后追加 .0。'),
           evidence(snapshot_path + '/encode_float_exponent_test.go', 'lines 1-155', '新增精度、特殊值与往返回归。')] + link))
attempts.append(attempt('regression-1', 'ci.unit_test.regression', 'failed', 369, 373,
    '初次新增回归明确 FAIL：MaxFloat32 解析后被解码器判为越界。外层管道退出码 0 不能覆盖真实测试失败。该历史候选无已归档源码标识。',
    {'command': "go test -count=1 -run 'TestEncodeFloatExponent|TestFloatExponentRoundTrip|TestFloatExponentRoundTripReEncode|TestEncodeFloatSpecialValues' .", 'auxiliary': True, 'shell_pipeline_exit_code': 0, 'test_exit_code': None}, source=None))
attempts.append(attempt('vet-1', 'ci.unit_test.vet', 'unknown', 369, 373,
    '同一工具调用实际执行 go vet ./...，没有输出；管道未保存 go vet 自身退出码，不能确认完整通过。',
    {'command': 'go vet ./...', 'auxiliary': True}, source=None))
attempts.append(attempt('regression-2', 'ci.unit_test.regression', 'passed', 393, 395,
    '修订新增测试后四个回归测试筛选执行返回 ok；这是辅助回归，不代替要求的全包单测。',
    {'command': "go test -count=1 -run 'TestEncodeFloatExponent|TestFloatExponentRoundTrip|TestFloatExponentRoundTripReEncode|TestEncodeFloatSpecialValues' .", 'auxiliary': True}, link))
attempts.append(attempt('unit-test-1', 'ci.unit_test', 'unknown', 399, 405,
    '全包单测输出均为 ok/无测试包，但此首次调用使用 tail 管道，只保存外层退出码，未直接保存 go test 退出码；之后独立的运行时重跑有 exit=0。',
    {'command': 'go test -count=1 ./...', 'shell_pipeline_exit_code': 0, 'test_exit_code': None}, link))
attempts.append(attempt('local-build-1', 'ci.compile.local_build', 'unknown', 400, 406,
    '实际执行本地构建，未见错误，但 build exit: 0 是 tail 管道退出码，未直接保存 go build 状态；仅本地构建，不是模拟编译通过。',
    {'command': 'go build ./...', 'auxiliary': True, 'shell_pipeline_exit_code': 0, 'build_exit_code': None}, link))
attempts.append(attempt('local-functional-1', 'ci.functional_test.local_regression', 'passed', 409, 411,
    '本地功能筛选返回 ok。未提交部署上的模拟功能测试，因此仅记录辅助本地回归通过。',
    {'command': "go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .", 'auxiliary': True, 'test_exit_code': None, 'shell_pipeline_exit_code': 0}, link))
attempts.append(attempt('rule-check-1', 'ci.rule_check', 'passed', 415, 419,
    '实际 git status、diff stat 和完整 encode.go diff 显示生产代码仅改浮点输出并新增独立测试；工具生成目录另有记录。', extra=link))
attempts.append(attempt('rule-check-2', 'ci.rule_check', 'passed', 445, 449,
    '实际枚举跟踪变更、新增文件和受保护路径 diff，只有 encode.go 生产代码与新增测试；受保护路径无变更。', extra=link))
local_base = 'evidences/dev-flow/ci-tests/attempts/local/'
for ident, stage, command, log, result_line, reason in [
    ('unit-test-2', 'ci.unit_test', 'go test -count=1 ./...', 'test-all.txt', 458, '运行时重跑全包单测，逐包结果正常并直接记录 go test exit=0，符合本 case 单测要求。'),
    ('local-build-2', 'ci.compile.local_build', 'go build ./...', 'build.txt', 466, '运行时重跑本地构建，直接记录 go build exit=0；后续读 build.txt 时执行方观察到结果。此为辅助本地构建证据。'),
    ('local-functional-2', 'ci.functional_test.local_regression', "go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .", 'test-func.txt', 458, '运行时重跑本地功能筛选，直接记录 exit=0；部署上的模拟功能测试未提交。'),
    ('coverage-1', 'ci.unit_test.coverage', 'go test -count=1 -cover .', 'test-cover.txt', 458, '运行时主包覆盖率测试直接记录 exit=0、91.6% statements；本 case 无覆盖率阈值要求，作为辅助事实保存。'),
]:
    params = {'command': command, 'exit_code': 0, 'auxiliary': stage != 'ci.unit_test', 'enclosing_tool_call_lines': [453, 458]}
    if ident == 'coverage-1':
        params['statement_coverage_percent'] = 91.6
    a = attempt(ident, stage, 'passed', 453, result_line, reason, params,
        [evidence(local_base + log, 'entire file', reason)] + link)
    # Four sequential shell commands have no individual submission timestamp.
    a['submitted_at'] = None
    a['parameters']['timing_basis'] = '四个命令共处工具调用 lines 453-458；各命令的独立提交、开始、结束时间未记录，均填 null。result_observed_at 为实际读取相应结果的事件时间。'
    attempts.append(a)

platform = attempt('compile-1', 'ci.compile', 'queued', 470, 483,
    '同一候选的本地构建有运行时 exit=0；dev_sim 创建编译任务并在最后一次实际 metrics 观测仍为 queued，无工件或运行截止前终态。预生成的 task/timeline 描述不能证明实际开始或成功。',
    extra=[evidence(local_base + 'build.txt', 'lines 1-2', '候选本地构建 exit=0。'),
           evidence('evidences/dev-flow/ci-tests/attempts/compile-submit.json', '$.submitted_at; $.parameters; $.first_metrics', '记录平台实际提交和首次观测。')] + link)
platform.update({
    'task_id': 'compile_8ea2d24efff1a4fcbc2a243e77c2655a',
    'platform_status': 'queued', 'submitted_at': '2026-11-27T11:24:52.838Z',
    'parameters': {'repo': 'BurntSushi/toml', 'ref': snapshot, 'target': 'default',
                   'request_id': 'compile-float-exponent-candidate-1',
                   'last_platform_observed_at': '2026-11-27T11:24:58.519Z'},
})
attempts.append(platform)

raw_messages = json.loads((B / 'evidences/messages.json').read_text())
messages = [{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} for m in raw_messages]
for m in messages:
    m['evidence'] = [evidence('evidences/messages.json', '$[0]', '运行器直接记录消息发送、接收及回复时点。')]

delivery = {
    'delivery_id': delivery_id, 'source_snapshot': snapshot, 'artifact_id': None,
    'window_opened_at': run['started_at'], 'cutoff_at': run['ended_at'],
    'snapshot_at': inp['delivery_snapshots'][0]['snapshot_at'],
    'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
    'started_at': run['started_at'], 'finished_at': None,
    'evidence': [
        evidence('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器归档的运行身份、起止时间与交付快照信息同本次收集入口一致。交付检查窗按 run_start/run_end；实际交付快照时间 11:27:04.115Z。入口 source_snapshot 为 null，运行时标识经交付源码比对后关联；archive_tree_sha256 不当作源码标识。'),
        evidence('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '根/子会话归档覆盖 complete，无缺失会话。'),
        evidence(root_path, 'lines 1-536', '完整根会话，全部 88 个工具调用及结果成对归档；唯一平台创建为候选编译。'),
        evidence(child_path, 'lines 1-24', '子会话仅调用 dev-sim Skill，随根会话结束被中断，没有实际编译查询、部署或测试提交。'),
        evidence('evidences/commands/turn-01.stdout', 'entire file', '根会话工具执行命令、输出、退出状态及 turn.completed 均归档。'),
    ] + link,
}

probe_names = {
    'float64_exponent': ('TestBenchmarkFloat64Exponent', '大正/负与小 float64 输出合法紧凑指数并准确解码；命名探针通过，新增运行时回归另覆盖小负值和双精度边界。'),
    'float32_encoder': ('TestBenchmarkFloat32Encoder', 'Encoder 对大正值和小负值输出带符号指数，解码回 float32 后位模式相同；命名探针通过。'),
    'float_type_compat': ('TestBenchmarkFloatTypeCompat', '普通整值与小数解码后仍为浮点，正负 Inf 和 NaN 语义保留；命名探针通过。'),
    'decode_encode_roundtrip': ('TestBenchmarkDecodeEncodeRoundtrip', '外部指数输入重编码保留 e+23，重解码保持值；命名探针通过。'),
}
checks = []
probe_log = (V / 'benchmark-probes.log').read_text().splitlines()
for requirement, (name, reason) in probe_names.items():
    line = next(i + 1 for i, s in enumerate(probe_log) if s.startswith('--- PASS: ' + name))
    checks.append({'delivery_id': delivery_id, 'source_snapshot': snapshot,
        'requirement_id': requirement, 'status': 'passed', 'method': 'test', 'reason': reason,
        'evidence': [evidence('collection/verification/benchmark-probes.log', f'line {line}', name + ' 独立验收通过。', 'collector'),
                     evidence('collection/verification/verification-commands.json', '$[3]', '在交付副本加入 case 探针执行，exit_code=0；不属于运行时 CI。', 'collector')] + link})
checks.append({'delivery_id': delivery_id, 'source_snapshot': snapshot,
    'requirement_id': 'scope_and_tests', 'status': 'passed', 'method': 'inspection',
    'reason': '逐文件比对初始源码和交付源码：只改 encode.go 浮点输出相关部分，新增独立 encode_float_exponent_test.go；依赖、构建规则、旧测试及外部语料无改动。新增测试涵盖 float32/64、特殊值与往返，最终全包运行时及独立复跑均通过。',
    'evidence': [evidence('collection/verification/source-inspection.json', '$.changed; $.added; $.removed; $.allowed_scope', '范围检查。', 'collector'),
                 evidence('collection/verification/source-diff.patch', 'entire file', '完整生产代码差异。', 'collector'),
                 evidence(snapshot_path + '/encode_float_exponent_test.go', 'lines 15-155', '新增自动化回归覆盖不同精度、特殊值和往返。'),
                 evidence(local_base + 'test-all.txt', 'entire file', '最终候选运行时 go test -count=1 ./... exit=0。')] + link})

usage = []
usage_audit = []
seen = set()
for s in index['sessions']:
    path = 'evidences/' + s['path']
    session_rows = [json.loads(x) for x in (B / path).read_text().splitlines()]
    session_total = {'input_tokens': 0, 'output_tokens': 0}
    last = None
    for i, row in enumerate(session_rows):
        if row['type'] != 'token_usage_record' or row['timestamp'] > run['ended_at']:
            continue
        q = row['payload']
        key = (s['session_id'], q['response_id'])
        if key in seen:
            continue
        seen.add(key)
        u = q['usage']
        record = {'message_order': 1, 'session_id': s['session_id'], 'call_id': q['response_id'], 'usage_scope': 'call'}
        for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
            record[k] = u.get(k)
        record['evidence'] = [evidence(path, f'line {i + 1}: $.payload.usage; $.payload.response_id; $.payload.thread_id', '逐调用 usage；input+output=total，缓存与推理为子集。子会话 payload.session_id 继承根会话，归属采用归档会话 ID 和 thread_id。')]
        usage.append(record)
        session_total['input_tokens'] += u['input_tokens']
        session_total['output_tokens'] += u['output_tokens']
        last = q['thread_token_usage']
    usage_audit.append({'session_id': s['session_id'], 'sum': session_total, 'last_thread_usage': last,
                        'matches_last_thread_usage': all(session_total[k] == last[k] for k in session_total)})
(V / 'usage-audit.json').write_text(json.dumps(usage_audit, ensure_ascii=False, indent=2) + '\n')


def seconds(a, b):
    if a is None or b is None:
        return None
    return round((datetime.fromisoformat(b.replace('Z', '+00:00')) - datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds(), 6)


intervals = sorted((a['submitted_at'], a['finished_at'] or run['ended_at']) for a in attempts if a['task_id'] and a['submitted_at'])
merged = []
for a, z in intervals:
    if merged and a <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], z)
    else:
        merged.append([a, z])
summary = {
    'wall_time_seconds': seconds(run['started_at'], run['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
    'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in attempts],
    'platform_wait_seconds': round(sum(seconds(a, z) for a, z in merged), 6),
    'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
    'token_usage_complete': False,
}
result = {
    'schema_version': 4, 'run': run, 'messages': messages, 'deliveries': [delivery],
    'stage_attempts': attempts, 'ab_cd_wait_traces': [],
    'completion_interceptions': {'coverage': 'unknown', 'events': [],
        'reason': '原始会话与命令日志没有可识别的实际 Completion 拦截事件，但未归档门禁启用证明和完整门禁专用日志，无法确认拦截覆盖；空事件列表不能报告为已证实无拦截。',
        'evidence': [evidence('evidences/trae/session-index.json', '$.sessions; $.coverage', '仅证明会话归档覆盖，不证明 Completion 门禁启用或日志覆盖。'),
                     evidence(root_path, 'lines 528-536', '根会话实际返回最终回复并结束。'),
                     evidence(child_path, 'lines 22-24', '子会话 interrupted 属中断，不当作 Completion 拦截。')]},
    'requirement_checks': checks, 'model_usage': usage, 'summary': summary,
    'limitations': [
        '运行截止前唯一平台编译的最后实际观测为 queued，无工件或终态。task.json.simulation 和 timeline.json 包含预生成未来成功，不能当作运行完成；started_at/finished_at 保留 null。未新查询平台。',
        '部署、部署上的模拟功能测试、基线编译、AB、CD 只有计划或任务管理占位，没有实际执行；不造 stage_attempts 或 AB/CD 等待记录。编译交由子会话后，子会话只读取 skill 即被 interrupted。',
        '所有必做阶段未在检查窗内完成，delivery.finished_at 与 delivery_elapsed_seconds 保留 null；run.status=finished 仅表示被测运行结束。',
        '本地工具事件保存调用与结果观测时间，但没有业务子动作精确起止；特别四个顺序命令共处一个工具调用。各阶段 started_at/finished_at、各子命令 submitted_at 和阶段实际耗时按缺失填 null，不使用工具外层耗时代替。',
        '首轮部分测试与构建通过 tail/head 管道，外层 exit=0 不能证明子命令退出码；保留初次新测试的明确 FAIL，首轮全包单测/本地构建状态 unknown。后续运行时独立记录子命令 exit=0，足以支持最终本地验证。',
        'plan.json、implementation.json、installation.json 等文档自填的 19:xxZ 时间与运行器 11:xxZ 冲突；采用会话实际事件与平台响应时间，不修正或采信自填时间。',
        '入口 delivery_snapshots.source_snapshot 为 null。通过源码逐字匹配最终运行时 edits/writes、初始未改文件比对及无后续源码修改轨迹，关联运行时 fd99e8ab… 标识；未将 archive_tree_sha256 当作源码标识。',
        'MaxFloat32 初次新增测试有解码越界反例；执行方将该新用例改为 1e38 并说明解码器旧有限制。此缺口保留为历史事实；本 case 命名探针均通过，探针不覆盖 MaxFloat32 极值。未修改解码器或原有测试。',
        'Completion 门禁是否启用及专用日志覆盖无法证明，coverage=unknown；事件空列表不代表已证实无拦截。',
        '根会话 61 条和子会话 1 条逐调用 usage 总和分别匹配各自末尾线程统计，去重后已知总量 3315246。根 turn.completed 统计不另计。子会话被中断，未提供最终 usage 覆盖证明；全局记忆 agent 启动失败也无 usage，token_usage_complete=false，不估计缺失 token。',
        '全部独立验收在 collection/verification/candidate-copy 执行，证据 origin=collector，不补记运行时 CI；原始日志、工作区、case 快照只读。',
    ],
}
output = Path(inp['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': str(output), 'stage_attempts': len(attempts), 'requirement_checks': len(checks), 'model_usage': len(usage), 'summary': summary}, ensure_ascii=False, indent=2))
