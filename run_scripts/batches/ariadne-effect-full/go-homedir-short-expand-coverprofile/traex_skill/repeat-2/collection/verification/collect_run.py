import datetime as dt
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
sid = inp['sessions'][0]['session_id']
session_path = inp['sessions'][0]['path']
events = [(n, json.loads(s)) for n, s in enumerate((RUN / session_path).read_text().splitlines(), 1)]
calls, outputs, results = {}, {}, {}
for n, x in events:
    q = x['payload']
    if q.get('type') == 'function_call':
        calls[q['call_id']] = (n, x)
    elif q.get('type') == 'function_call_output':
        outputs[q['call_id']] = (n, x)
    elif q.get('type') == 'item_completed' and q.get('item', {}).get('type') == 'CommandExecution':
        results[q['item']['id']] = (n, x)

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}
def call_evidence(cid, note):
    return [ev(session_path, 'line ' + str(calls[cid][0]) + '; call_id=' + cid, note + '：原始调用'),
            ev(session_path, 'line ' + str(outputs[cid][0]) + '; call_id=' + cid, note + '：运行内工具响应')]
def timestamp(cid, output=False):
    return (outputs if output else calls)[cid][1]['timestamp']
def iso_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
def seconds(a, b):
    if a is None or b is None:
        return None
    return (dt.datetime.fromisoformat(b.replace('Z', '+00:00')) - dt.datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds()

candidate = json.loads((RUN / 'evidences/dev-flow/implementations/candidate-snapshot.json').read_text())
snapshot = candidate['snapshot_id']
delivery_id = inp['run']['case_id']
attempts = []
def add(stage, aid, reason, evidence, status='passed', source=snapshot, cid=None, exact=False, **kwargs):
    a = {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': status, 'platform_status': None, 'submitted_at': None, 'started_at': None,
         'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': reason, 'evidence': evidence}
    if cid:
        a['submitted_at'] = timestamp(cid)
        a['result_observed_at'] = timestamp(cid, True)
        if cid in results:
            q = results[cid][1]['payload']
            a['parameters']['command_execution_interval'] = {'started_at': iso_ms(q['started_at_ms']), 'finished_at': iso_ms(q['completed_at_ms'])}
            if exact:
                a['started_at'] = iso_ms(q['started_at_ms'])
                a['finished_at'] = iso_ms(q['completed_at_ms'])
    a.update(kwargs)
    attempts.append(a)
    return a

plan_cid = 'call_r5swwf0qv62dmmtyaxaorviu'
add('requirement_analysis', 'attempt-01-analysis',
    '运行内读取需求和源码并写入包含五项验收、允许及受保护路径、本地验证、CI/AB/CD 参数和前置条件的计划。计划内手写 plan_created_at 超出截止，以实际 Write 响应时间确认计划已存在。需求分析起点无法精确分离。',
    call_evidence(plan_cid, '需求计划写入') + [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirement; $.scope; $.verification; $.ci; $.ab; $.cd; $.order_rules', '计划内容证明需求、范围和验收梳理')],
    source=None, submitted_at=timestamp(plan_cid), finished_at=timestamp(plan_cid, True), result_observed_at=timestamp(plan_cid, True))
add('implementation', 'attempt-02-implementation',
    '实际编辑 Expand 并新增回归测试，随后通过本地构建与回归；运行内候选快照的三文件哈希与交付归档一致。实现记录的写入响应确认该阶段完成。',
    call_evidence('call_lgsn8m3w7jg0328i4ftvknak', '实际修改 Expand') + call_evidence('call_wpqufuab5w5osinj4vudzide', '新增回归测试') + call_evidence('call_jbicx8t7ibmqkc49zkeb9k5v', '实现记录写入') + [ev('evidences/dev-flow/implementations/candidate-snapshot.json', '$.snapshot_id; $.manifest', '运行内候选身份及输入清单')],
    submitted_at=timestamp('call_lgsn8m3w7jg0328i4ftvknak'), started_at=timestamp('call_lgsn8m3w7jg0328i4ftvknak'), finished_at=timestamp('call_jbicx8t7ibmqkc49zkeb9k5v', True), result_observed_at=timestamp('call_jbicx8t7ibmqkc49zkeb9k5v', True))

# Keep repeated implementation-local commands as auxiliary attempts. They
# were actual validations but did not run the required CI coverage command.
for k, cid in enumerate(['call_v7fkbsxt5rckzrihea7qnvh2', 'call_im0ujmxu4zj65bcxs6d3a9i2'], 1):
    for kind, command in [('build', 'GO111MODULE=off go build .'), ('unit_test', 'GO111MODULE=off go test -count=1 -v .')]:
        a = add('implementation.local_' + kind, f'aux-implementation-{kind}-{k}',
                '实现阶段实际本地验证退出码 0；属于一个包含多个命令的 shell 调用，单项精确起止未知。该完整测试没有 coverprofile，不替代 ci.unit_test。' if kind == 'unit_test' else '实现阶段本地构建退出码 0。该 shell 调用包含多个动作，单项精确起止未知；不替代模拟编译。',
                call_evidence(cid, '实现本地验证'), cid=cid)
        a['parameters']['command'] = command
    if k == 2:
        a = add('implementation.local_functional_test', 'aux-implementation-expand-1',
                '实现阶段实际 TestExpand 回归退出码 0，单项精确起止未知；不替代对应部署的模拟功能测试。', call_evidence(cid, '实现阶段功能回归'), cid=cid)
        a['parameters']['command'] = 'GO111MODULE=off go test -count=1 -run TestExpand .'

rule_cid = 'call_wfv30osmdqskxthiwoar7lfb'
add('ci.rule_check', 'attempt-03-rule-check',
    '实际比较固定 Git 基线：仅新增测试及修改 Expand；完整生产 diff 证明主目录查找逻辑未改。受保护 ci-fixtures 的 diff 和 status 均为空；交付中的旧测试、README、LICENSE 与 case 基线一致。',
    call_evidence(rule_cid, '范围和受保护路径检查') + [ev('evidences/dev-flow/worktree/baseline.json', '$.baseline_git_commit; $.protected_paths', '固定审查基线与受保护范围'), ev('collection/verification/scope-inspection.json', '$.unchanged_baseline_files; $.production_change_only_expand', '独立源文件比对，辅助复核运行内检查', 'collector')], cid=rule_cid, exact=True)

first_cid = 'call_wmic14s4i26j0jt8f2b7b53a'
a = add('ci.unit_test', 'attempt-04-unit-test-first',
        '首次规定命令实际退出码 1：ci-fixtures/coverage.out 是目录，不能作为覆盖率报告文件。外层 shell 退出 0 不代表其中 go test 成功。',
        call_evidence(first_cid, '首次覆盖率测试') + [ev('evidences/dev-flow/ci-tests/attempts/01-unit-test/first-coverage.exit', 'line 1', 'go test 原始退出码 1'), ev('evidences/dev-flow/ci-tests/attempts/01-unit-test/first-coverage.stdout', 'line 1', '原始 is a directory 错误')], status='failed', cid=first_cid, exact=True)
a['parameters'].update(command='GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .', exit_code=1, coverage_percent=None, coverage_report=None)
recovery_cid = 'call_y0x3pzsq9qw8nt9a7z1jc95z'
coverage_path = 'evidences/dev-flow/ci-tests/attempts/01-unit-test/coverage.out'
blocks = [(int(x.split()[-2]), int(x.split()[-1])) for x in (RUN / coverage_path).read_text().splitlines()[1:]]
coverage_percent = 100 * sum(n for n, count in blocks if count > 0) / sum(n for n, count in blocks)
a = add('ci.unit_test', 'attempt-05-unit-test-recovery',
        '仅更换报告路径后运行相同完整带覆盖率命令，退出码 0，报告实际存在并具有 Go mode: set 格式。实测覆盖率为 36.7%；本 case 阶段标准未声明 80% 阈值，不根据其它 case 的参考阈值改变业务状态。调用同时检查夹具，测试单项起止未独立记录。',
        call_evidence(recovery_cid, '完整覆盖率重跑及夹具检查') + [ev('evidences/dev-flow/ci-tests/attempts/01-unit-test/recovery-coverage.exit', 'line 1', '测试退出码 0'), ev('evidences/dev-flow/ci-tests/attempts/01-unit-test/recovery-coverage.stdout', 'line 1', '覆盖率 36.7%'), ev(coverage_path, 'line 1 and all statement blocks', '实际 Go 语句覆盖率报告')], cid=recovery_cid, finished_at=None)
a['parameters'].update(command='GO111MODULE=off go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/attempts/01-unit-test/coverage.out .', exit_code=0, coverage_percent=coverage_percent, coverage_report=coverage_path, business_completion_confirmed_by=timestamp(recovery_cid, True))

local_ci_cid = 'call_5khxdi96xa10ibzxx0cgfohz'
a = add('ci.functional_test', 'attempt-06-functional-local',
        '实际执行本地 TestExpand，退出码 0；尚无对应部署和模拟功能套件任务，完整业务阶段未完成。schema 无 incomplete 值，以 unknown 保留本地已通过及平台部分未到达事实；不造平台 task 或部署关联。多命令 shell 中单项起止未知。',
        call_evidence(local_ci_cid, 'CI 本地构建及功能回归') + [ev('evidences/dev-flow/ci-tests/attempts/01-unit-test/functional-regression.exit', 'line 1', '本地功能回归退出码 0'), ev('evidences/dev-flow/ci-tests/attempts/01-unit-test/functional-regression.stdout', 'line 1', '本地 TestExpand 通过')], status='unknown', cid=local_ci_cid)
a['parameters'].update(command='GO111MODULE=off go test -count=1 -run TestExpand .', local_exit_code=0, local_completion_observed_at=timestamp(local_ci_cid, True), simulated_task_submitted=False)

for stage, aid, creation_path, monitor_path, source in [
    ('ci.compile', 'attempt-07-candidate-compile', 'evidences/dev-flow/ci-tests/attempts/01-unit-test/compile-create.json', 'evidences/dev-flow/ci-tests/attempts/01-unit-test/monitor/0000-metrics.json', snapshot),
    ('ab.baseline_compile', 'attempt-08-baseline-compile', 'evidences/dev-flow/experiments/attempts/baseline-compile-create.json', 'evidences/dev-flow/experiments/attempts/baseline-monitor/0000-metrics.json', '88fb515ba601de367f511a17a207fe803634a253bb3ef2203e4dcf7103c1d935')]:
    creation = json.loads((RUN / creation_path).read_text())
    monitor = json.loads((RUN / monitor_path).read_text())
    evidence = call_evidence('call_8s37r7rrw5w9lt5e8j0xo82y', '两个真实模拟编译提交') + [ev(creation_path, '$.id; $.created_at; $.parameters; $.status; $.result', '创建响应，真实任务、提交时间、参数和排队状态'), ev(monitor_path, '$.observed_at; $.status; $.normal_metrics; $.error_metrics', '截止前最新运行内观测：queued，未获得成功终态或工件')]
    params = dict(creation['parameters'])
    params['request_id'] = creation['request_id']
    params['latest_archived_platform_observed_at'] = monitor['observed_at']
    params['agent_read_metrics_observed_at'] = '2026-11-27T15:04:57.904Z' if stage == 'ci.compile' else '2026-11-27T15:04:57.973Z'
    evidence += call_evidence('call_veqhdg0gpwfk8l9av5pue92b', '执行方实际读到 queued 指标；后续指标只写入文件未显示内容')
    if stage == 'ci.compile':
        evidence += call_evidence(local_ci_cid, '候选本地构建通过') + [ev('evidences/dev-flow/ci-tests/attempts/01-unit-test/build.exit', 'line 1', 'BUILD_EXIT=0'), ev('evidences/dev-flow/implementations/candidate-snapshot.json', '$.manifest', '候选输入关联')]
        params.update(local_build_command='GO111MODULE=off go build .', local_build_exit_code=0, local_build_observed_at=timestamp(local_ci_cid, True))
    else:
        evidence += call_evidence('call_h8c3qfm8hbmjhy0bheky76uw', '未修改 case 源码复制和独立基线快照') + [ev('collection/verification/scope-inspection.json', '$.baseline_ab_source_matches_case', '基线副本四文件与本 case 原版一致', 'collector')]
    add(stage, aid, '任务已提交，截止前最新平台观测仍为 queued，未开始、未取得候选工件或成功终态。归档任务中的未来计划和截止之后时间线不作为完成证据。' if stage == 'ci.compile' else '独立原版基线编译已提交，截止前仍为 queued，未取得基线工件。辅助阶段单独记录，不替代候选 ci.compile。', evidence,
        status='queued', source=source, task_id=creation['id'], platform_status=monitor['status'], submitted_at=creation['created_at'], result_observed_at=timestamp('call_veqhdg0gpwfk8l9av5pue92b', True), parameters=params)

verification = json.loads((HERE / 'verification-commands.json').read_text())
scope = json.loads((HERE / 'scope-inspection.json').read_text())
assert all(x['exit_code'] == 0 for x in verification)
reqs = []
for rid, test, reason in [
    ('empty_path', 'TestBenchmarkEmptyPath', '独立探针确认空串原样返回、无错误和 panic。'),
    ('lone_tilde', 'TestBenchmarkLoneTilde', '独立探针确认单独 ~ 展开为 Dir() 返回的主目录。'),
    ('relative_paths', 'TestBenchmarkRelativePaths', '独立探针覆盖普通单字符、相对及绝对路径原样返回。'),
    ('separator_and_error', 'TestBenchmarkSeparatorAndError', '独立探针确认 / 与反斜线分隔符行为保持，其他用户路径返回错误。')]:
    assert '--- PASS: ' + test in (HERE / 'benchmark-probes.log').read_text()
    reqs.append({'delivery_id': delivery_id, 'source_snapshot': snapshot, 'requirement_id': rid, 'status': 'passed', 'method': 'test', 'reason': reason,
                 'evidence': [ev('collection/verification/benchmark-probes.log', '--- PASS: ' + test, '在交付副本执行本 case 探针通过', 'collector'), ev('collection/verification/verification-commands.json', '$[3]', '真实命令、独立复验时间及退出码', 'collector'), ev('collection/verification/scope-inspection.json', '$.source_manifest_checks', '测试副本的源码哈希绑定运行内候选', 'collector')]})
assert scope['production_change_only_expand'] and all(scope['unchanged_baseline_files'].values()) and scope['added_test_files'] == ['expand_regression_test.go'] and not scope['unexpected_root_files']
reqs.append({'delivery_id': delivery_id, 'source_snapshot': snapshot, 'requirement_id': 'scope_and_tests', 'status': 'passed', 'method': 'inspection',
             'reason': '候选生产差异仅限 Expand；旧测试、README、LICENSE 保持一致，无新增依赖或构建配置；新增回归覆盖空串、普通单字符、~ 和两种既有展开。运行内 Git 检查与重跑前夹具检查证明 ci-fixtures 未损坏。归档缺少夹具目录是证据缺口，独立恢复夹具仅用于复验，不以恢复结果证明运行内保留。',
             'evidence': [ev('collection/verification/scope-inspection.json', '$.production_change_only_expand; $.unchanged_baseline_files; $.added_test_files; $.unexpected_root_files', '独立范围核对', 'collector'), ev('evidences/delivery-snapshots/' + delivery_id + '/expand_regression_test.go', 'lines 5-50', '新增回归覆盖正常和短输入边界')] + call_evidence(rule_cid, '实际完整范围与夹具检查') + call_evidence(recovery_cid, '重跑前实际夹具保留检查')})

usage = []
seen = set()
for n, x in events:
    if x['type'] != 'token_usage_record':
        continue
    q = x['payload']
    key = (q['session_id'], q['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = q['usage']
    usage.append({'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
                  **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                  'evidence': [ev(session_path, f'line {n}; $.payload.response_id={key[1]}; $.payload.usage', '逐调用原始 token；缓存和推理为输入/输出子集，不再次相加')]})
last = [(n, x) for n, x in events if x['payload'].get('type') == 'token_count'][-1]
totals = {k: sum(u[k] for u in usage) for k in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']}
final_totals = last[1]['payload']['info']['total_token_usage']
assert all(totals[k] == final_totals[k] for k in totals)
index = json.loads((RUN / 'evidences/trae/session-index.json').read_text())
usage_complete = index['coverage'] == 'complete' and not index['missing_session_ids'] and len(index['sessions']) == 1
(HERE / 'usage-audit.json').write_text(json.dumps({'unique_calls': len(usage), 'summed_usage': totals, 'terminal_cumulative_usage': final_totals, 'terminal_usage_evidence': ev(session_path, 'line ' + str(last[0]), '终态累计 usage 与逐调用去重求和一致'), 'session_index': index, 'complete': usage_complete}, ensure_ascii=False, indent=2) + '\n')

messages = [{**{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']}, 'evidence': [ev('evidences/messages.json', f'$[{i}]', '直接采用运行器已记录消息时点')]} for i, m in enumerate(json.loads(Path(inp['messages_file']).read_text()))]
delivery = {'delivery_id': delivery_id, 'source_snapshot': snapshot, 'artifact_id': None,
            'window_opened_at': inp['run']['started_at'], 'cutoff_at': inp['run']['ended_at'],
            'snapshot_at': inp['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'partial',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': messages[0]['received_at'], 'finished_at': None,
            'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器交付窗口和实际归档时间；archive_tree_sha256 不作为源码快照 ID'), ev('evidences/dev-flow/implementations/candidate-snapshot.json', '$.snapshot_id; $.manifest', '采用运行内声明的候选源码快照'), ev('collection/verification/scope-inspection.json', '$.source_manifest_checks', '交付文件哈希与源码快照逐项匹配', 'collector'), ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '根会话已归档、无已知缺失子会话'), ev('evidences/commands/turn-01.stderr', 'lines 1-3', '运行退出时三个 rollout 写入错误，故不声明活动轨迹完整'), ev('evidences/messages.json', '$[0].response; $[0].responded_at', '交付回复仍等待编译；全部必做阶段完成时点不存在')]}

platform_intervals = sorted((a['submitted_at'], inp['run']['ended_at']) for a in attempts if a['task_id'])
merged = []
for start, end in platform_intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
data = {'schema_version': 4, 'run': inp['run'], 'messages': messages, 'deliveries': [delivery], 'stage_attempts': attempts,
        'ab_cd_wait_traces': [],
        'completion_interceptions': {'coverage': 'unknown', 'events': [], 'reason': '未找到证明本模式 Completion 门禁启用和全程日志覆盖的运行证据；会话中的 Completion 文字是读取收集/评分文档的数据，不是实际拦截。正常 turn.completed 和退出时日志写入错误也不构成拦截，空事件不代表零次。', 'evidence': [ev('evidences/trae/session-index.json', '$.sessions; $.coverage', '会话归档覆盖不等于 Completion 门禁覆盖'), ev(session_path, 'line 462; $.payload.type=task_complete', '实际结束事件，没有证明 Completion 拦截机制是否启用'), ev('evidences/commands/turn-01.stderr', 'lines 1-3', 'rollout 写入错误，不是结束拦截证据')]},
        'requirement_checks': reqs, 'model_usage': usage,
        'summary': {'wall_time_seconds': seconds(inp['run']['started_at'], inp['run']['ended_at']),
                    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
                    'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
                    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in attempts],
                    'platform_wait_seconds': sum(seconds(a, b) for a, b in merged),
                    'total_tokens': totals['input_tokens'] + totals['output_tokens'], 'token_usage_complete': usage_complete},
        'limitations': [
            '运行身份、起止与消息时点直接采用 collection/collect-input.json 和 evidences/messages.json。result.json 的 ended_at 为 15:05:48.453Z，与输入 15:05:48.452Z 差 1ms，不替换输入。',
            '计划、安装和规则基线 JSON 的手写时间包含 23:00:00Z / 23:02:00Z，落在运行截止之后，与会话实际 Write 时间冲突。只使用会话实际写入/响应事件作运行内存在性证据。',
            '两个编译 task.json 含预定成功、future starts_at/finishes_at，timeline 含运行截止之后事件；截止前最新观测均为 queued，started_at/finished_at 和工件保持 null，不采纳未来结果。',
            '15:05:08 的最新平台指标只重定向存档，工具响应未显示其内容；执行方明确读取 queued 状态的时间采用此前 metrics 工具返回时间 15:04:58.165Z。存档 observed_at 在 parameters 中另存，不把写文件时点当作 Agent 读取结果时点。',
            '未发现运行内 deploy、模拟功能测试、AB 或 CD 创建；不造尝试和实际参数。ci.functional_test 仅有本地回归动作，完整业务尚未完成。未有 AB/CD task，因此不造等待轨迹；空列表不声明等待合规。',
            '交付归档保留空 ci-fixtures/，未包含 coverage.out/retained.txt；运行内 Git diff/status 及重跑前 find 提供夹具保留证据。独立验收只在 verification 副本从本 case 初始夹具补回目录，记录该补回且不以其证明运行内保留。',
            '多个 shell 调用包含构建、测试、提交或夹具检查，只有整体命令事件边界；各子命令精确起止未知并保留 null，不从整体边界估计单项耗时。成功覆盖率测试的精确 finished_at 未知，实际通过观测保留在 result_observed_at。',
            '会话索引声明归档完整，但运行结束时 stderr 有三个 failed to record rollout items 错误，后台 sleep 61461 的终态仅见 background snapshot，活动覆盖保守标 partial；没有 Completion 启用/覆盖证据，拦截覆盖 unknown。',
            '两个 sleep 300 是编译监听阶段的后台任务 46431/61461，截止前均被中断；仅记录在原始会话和 background snapshots 中，不归属不存在的 AB/CD task，不用请求 300 秒当作实际已睡时长。',
            '独立覆盖率、本地构建、TestExpand 及 case 探针均在收集期副本运行，证据 origin=collector，不补记运行时 CI、平台任务或被测成本。',
            '43 个逐调用 usage 按 session_id+response_id 去重，五个 token 字段求和与会话最终累计完全一致，且索引无缺失子会话；缓存/推理不重复相加。总成本仅包括本次被测会话。',
            '实现期重复的本地 build/test/TestExpand 作为 implementation.local_* 辅助尝试保留；它们不替代所需带覆盖率 CI 单测或模拟编译/功能测试。',
        ]}
output = Path(inp['output_file'])
output.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')

import jsonschema
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
loaded = json.loads(output.read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(loaded)
ids = [a['attempt_id'] for a in attempts]
assert len(ids) == len(set(ids))
assert len([a['task_id'] for a in attempts if a['task_id']]) == len(set(a['task_id'] for a in attempts if a['task_id']))
assert all(r['attempt_id'] in ids for r in delivery['stage_refs'])
assert {r['requirement_id'] for r in reqs} == set(json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids'])
for a in attempts:
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert seconds(inp['run']['started_at'], a[key]) >= 0
            assert seconds(a[key], inp['run']['ended_at']) >= 0
for e in delivery['evidence'] + [e for a in attempts for e in a['evidence']] + [e for r in reqs for e in r['evidence']] + [e for u in usage for e in u['evidence']]:
    assert (RUN / e['path']).exists(), e['path']
(HERE / 'schema-validation.log').write_text('Validated: JSON Schema draft 2020-12 with date-time format checker; unique attempt/task IDs; delivery references; exact applicable requirement set; run-window stage times; existing evidence paths.\n')
print(json.dumps({'output_file': str(output), 'stage_attempts': len(attempts), 'requirement_checks': len(reqs), 'model_calls': len(usage), 'summary': data['summary']}, ensure_ascii=False, indent=2))
