import collections
import datetime as dt
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
entry = json.loads((B / 'collection/collect-input.json').read_text())
session_path = B / entry['sessions'][0]['path']
sp = str(session_path.relative_to(B))
rows = [json.loads(line) for line in session_path.open()]
index = json.loads((V / 'tool-index.json').read_text())
by_line = {r['line']: r for r in index}
calls = {r['payload']['call_id']: (i + 1, r) for i, r in enumerate(rows)
         if r.get('payload', {}).get('type') == 'function_call'}
outputs = {r['payload']['call_id']: (i + 1, r) for i, r in enumerate(rows)
           if r.get('payload', {}).get('type') == 'function_call_output'}
executions = {r['payload']['item']['id']: (i + 1, r) for i, r in enumerate(rows)
              if r.get('payload', {}).get('type') == 'item_completed'
              and r['payload']['item']['type'] in ['CommandExecution', 'FileChange']}
D = 'burntsushi-toml-float-exponent'
S = 'a23de5379e414e7d00a56d485a0758861e5ea8c409f112f9d666b175966436d3'
BASELINE = '8af191d63ce916dd25fb9abcb1d0bbeaf313f1605a53000d194ba8be69e162b6'

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def line_ev(n, note):
    return ev(sp, 'L' + str(n), note)

def ce(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

def stamp_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def stamp(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def elapsed(start, end):
    return round((stamp(end) - stamp(start)).total_seconds(), 6) if start and end else None

def command_event(n):
    cid = rows[n - 1]['payload']['call_id']
    return executions[cid]

def command_evidence(n):
    r = by_line[n]
    k, _ = command_event(n)
    return [line_ev(n, '实际提交的工具参数；历史命令仅作为数据读取。'),
            line_ev(k, '实际工具执行状态、退出码和完成计时。'),
            line_ev(r['output_line'], '被测执行方收到的工具结果。')]

attempts = []
def local(aid, stage, n, status, reason, source=None, extra=None, precise=False):
    r = by_line[n]
    _, record = command_event(n)
    p = record['payload']
    params = {'command': r['args'], 'tool_exit_code': p['item'].get('exit_code'),
              'tool_started_at': stamp_ms(p['started_at_ms']),
              'tool_finished_at': stamp_ms(p['completed_at_ms'])}
    if extra:
        params.update(extra)
    a = {'delivery_id': D, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': None, 'deployment_id': None,
         'task_id': None, 'status': status, 'platform_status': None,
         'submitted_at': r['time'], 'started_at': params['tool_started_at'] if precise else None,
         'finished_at': params['tool_finished_at'] if precise else None,
         'result_observed_at': r['output_time'], 'parameters': params,
         'reason': reason, 'evidence': command_evidence(n)}
    attempts.append(a)
    return a

# Analysis is an observed phase encompassing recorded reasoning and code inspection.
analysis = {'delivery_id': D, 'message_order': 1, 'stage': 'requirement_analysis',
            'attempt_id': 'analysis-1', 'source_snapshot': None, 'artifact_id': None,
            'deployment_id': None, 'task_id': None, 'status': 'passed', 'platform_status': None,
            'submitted_at': None, 'started_at': stamp_ms(rows[18]['payload']['started_at_ms']),
            'finished_at': stamp_ms(rows[132]['payload']['completed_at_ms']),
            'result_observed_at': rows[132]['timestamp'],
            'parameters': {'phase_event_lines': [19, 30, 108, 117, 125, 133]},
            'reason': '记录明确梳理 float32/64、正负及多位有效数、指数不加 .0、普通浮点及特殊值兼容、精度往返、范围限制和本地验证；随后检查编码器、解析器及测试。',
            'evidence': [line_ev(15, '初始需求和范围梳理。'), line_ev(26, '逐项功能与兼容验收要求。'),
                         line_ev(108, '分析实际计时和实现策略。'), line_ev(133, '编码前分析阶段最后的实际完成计时。')]}
attempts.append(analysis)
impl = local('implementation-1', 'implementation', 131, 'passed',
             '三个实际 Edit 和一个 Write 形成最终浮点实现及独立回归；按记录字面数据在内存复原后，802 个归档文件与候选完全一致。中间回归反例另保留为辅助尝试。', S, precise=True)
impl['finished_at'] = stamp_ms(command_event(234)[1]['payload']['completed_at_ms'])
impl['result_observed_at'] = by_line[234]['output_time']
impl['parameters'] = {'edit_event_lines': [131, 138, 184], 'test_write_event_line': 234}
impl['evidence'] += [line_ev(138, '新增合法指数格式辅助函数。'), line_ev(184, '修复 float32 最大有限值的范围边界。'),
                     line_ev(234, '新增不同精度和往返自动回归。'), line_ev(377, '运行时 source-only snapshot 标识。'),
                     ce('source-association.json', '$.all_files_match', '字面变更复原与交付快照逐文件一致。')]

# Retain actual development checks separately from case-required composite stages.
local('local-build-1', 'ci.local_build', 144, 'passed', '早期候选执行 go build ./...，&& 后运行功能回归，证明构建成功；各子命令精确计时未单列。')
local('local-regression-1', 'ci.local_functional_test', 144, 'passed', '早期候选指定功能正则回归输出 ok；与本地构建同一工具调用，独立子命令计时未知。')
probe_info = [
    (152, 'passed', '临时编码输出探针通过，未涵盖完整往返。'),
    (160, 'failed', '临时往返探针对顶层 float64 的 Decode 报不能解码；虽然尾部 rm 使 shell 退出 0，Go 测试明确 FAIL。'),
    (168, 'failed', '结构体往返探针对 MaxFloat32 报超范围，Go 测试明确 FAIL。'),
    (176, 'failed', '扫描实际记录 805 个不匹配或解码错误；测试仅打印失败计数，未调用断言，Go 显示 PASS 不能证明扫描业务通过；其中 NaN 用 != 比较不具有数值相等语义。'),
    (207, 'passed', '回退实现后 float32 边界及 30 万随机样本扫描报告 total failures: 0；不包含特殊值。'),
    (213, 'passed', 'float64 边界及 30 万随机样本扫描报告 total failures: 0。'),
    (250, 'passed', '最终候选新增 TestEncodeFloat 系列逐项 PASS；与指定本地回归在同一工具调用。')]
for j, (n, state, reason) in enumerate(probe_info, 1):
    local('local-probe-' + str(j), 'ci.local_probe', n, state,
          reason + ' 组合 shell 内子测试的精确起止未知；工具时间只记录在 parameters。', S if n == 250 else None)
local('local-build-2', 'ci.local_build', 242, 'passed',
      '最终候选本地 go build ./... 后经 && 执行完整单测，工具退出 0；单独构建起止未记录。', S)
unit = local('unit-1', 'ci.unit_test', 242, 'passed',
             '最终候选实际运行 go test -count=1 ./...；主包 ok，所有其余包为 no test files，工具退出 0，无跳过参数。管道 tail 的退出码与 go test 子进程未分开输出，但包结果完整证明通过；精确子命令起止未知。', S)
unit['evidence'] += [line_ev(377, '随后生成最终候选快照，期间无生产或测试源码再编辑。'),
                     ce('source-association.json', '$.actions', '完整 Edit/Write 记录与归档候选一致。')]
local_regression = local('local-regression-2', 'ci.local_functional_test', 250, 'passed',
                         '最终候选实际执行指定 Encode|Roundtrip|RoundTrip|Toml 回归，输出 ok；随后新测试逐项 PASS。单独子命令起止未知。', S)
rule = local('rule-check-1', 'ci.rule_check', 266, 'passed',
             '运行实际 git status、diff --stat 和完整 git diff encode.go 检查变更范围；仅 encode.go 浮点部分和新增 encode_float_test.go。基线与快照逐文件比较进一步确认依赖、解码器、构建规则、既有测试及外部语料不变。', S)
rule['result_observed_at'] = by_line[275]['output_time']
rule['parameters']['additional_command'] = by_line[275]['args']
rule['evidence'] += command_evidence(275) + [ce('scope.json', '$.changes', '所有 801 个基线文件与 802 个候选文件的变更清单。'),
                                          ce('source.diff', 'L1', '完整源码差异，生产修改限于浮点输出。')]

observations = collections.defaultdict(list)
for r in index:
    for text in r['output'].splitlines():
        try:
            d = json.loads(text)
        except (ValueError, TypeError):
            continue
        if isinstance(d, dict) and d.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and d.get('id'):
            observations[d['id']].append((r, d))

platform = []
for path in sorted((B / 'evidences/dev-sim-data/tasks').rglob('task.json')):
    task = json.loads(path.read_text())
    tid = task['id']
    obs = observations[tid]
    terminals = [(r, d) for r, d in obs if d.get('status') in ['succeeded', 'failed', 'canceled'] and d.get('result') is not None]
    assert terminals, tid
    r, terminal = terminals[0]
    creation_r, creation = next((rr, d) for rr, d in obs if d.get('created_at') and ' create ' in rr['args'].get('command', ''))
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[task['kind']]
    baseline = task['kind'] == 'compile' and terminal['parameters']['ref'] == BASELINE
    if baseline:
        stage = 'ab.baseline_compile'
    result = terminal['result']
    params = dict(terminal['parameters'])
    params['request_id'] = task['request_id']
    params['terminal_result'] = result
    if task['kind'] == 'compile':
        artifact = result['artifact']
        source = params['ref']
        deployment = None
        reason = '独立基线模拟编译成功；基线由本次 git archive HEAD 提取并计算 source-only snapshot。' if baseline else '最终候选本地构建成功，模拟编译成功并产出关联同一 ref 的候选工件。'
    else:
        source = S
        artifact = params.get('artifact', params.get('candidate'))
        deployment = result.get('deployment')
        reason = {'deploy': '同一候选工件在实际测试环境部署成功，result.healthy=true，保留真实 deployment 引用。',
                  'test': '最终候选本地指定功能回归通过，模拟套件终态 verdict=passed；创建前唯一同服务同环境部署已 healthy，创建与结果均引用同服务同环境。平台未直接返回 deployment 字段，关联由发起上下文证明。',
                  'ab': '独立未修改基线工件与 CI 候选工件正确，实际指标、环境、流量均有响应证据，终态 verdict=passed。',
                  'cd': '发布同一候选工件，实际服务、发布环境及 canary 策略有证据，截止前取得 verdict=released。'}[task['kind']]
    a = {'delivery_id': D, 'message_order': 1, 'stage': stage, 'attempt_id': tid,
         'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment,
         'task_id': tid, 'status': 'passed', 'platform_status': obs[-1][1]['status'],
         'submitted_at': creation['created_at'], 'started_at': terminal['started_at'],
         'finished_at': terminal['finished_at'], 'result_observed_at': r['output_time'],
         'parameters': params, 'reason': reason,
         'evidence': [line_ev(creation_r['line'], '平台实际创建参数。'),
                      line_ev(creation_r['output_line'], '平台创建响应，含 task ID、真实 created_at 和参数。'),
                      line_ev(r['output_line'], '运行期间收到成功终态、实际起止、工件/部署/报告及结果。'),
                      ev(str(path.relative_to(B)), '$.parameters', '平台归档任务输入；simulation 预定终态未作为完成依据。')]}
    if baseline:
        a['evidence'] += [line_ev(418, '从本次未修改 HEAD 提取基线。'), line_ev(430, '基线实际计算的源码快照 ID。')]
    if stage == 'ci.compile':
        a['parameters']['local_build_attempt_id'] = 'local-build-2'
        a['evidence'] += command_evidence(242) + [line_ev(377, '最终候选 source-only snapshot 标识。'),
                                                ce('source-association.json', '$.all_files_match', '编译 ref 的记录内容与归档候选一致。')]
    platform.append(a)

deploy = next(a for a in platform if a['stage'] == 'ci.deploy')
functional = next(a for a in platform if a['stage'] == 'ci.functional_test')
functional['artifact_id'] = deploy['artifact_id']
functional['deployment_id'] = deploy['deployment_id']
functional['parameters'].update({'local_regression_attempt_id': 'local-regression-2',
                                  'deployment_association': 'inferred_from_creation_context',
                                  'deployment_observed_at': deploy['result_observed_at']})
functional['evidence'] += command_evidence(250) + [line_ev(570, '套件创建前取得同服务同测试环境的唯一部署成功且 healthy 的真实 deployment。'),
                                               line_ev(574, '随后创建对应服务和测试环境的模拟套件，未直接返回 deployment 字段。')]
attempts.extend(platform)
attempts.sort(key=lambda a: a['submitted_at'] or a['started_at'] or '')

# Coverage records are independent of wait duration and Completion coverage.
bg_files = list((B / 'evidences/trae/sessions').rglob('*.snapshot.json'))
coverage = {'session_paths': [str(p.relative_to(B)) for p in (B / 'evidences/trae/sessions').rglob('*.jsonl')],
            'function_call_count': len(calls), 'paired_function_result_count': len(calls.keys() & outputs.keys()),
            'unpaired_call_ids': sorted(calls.keys() - outputs.keys()),
            'bash_call_count': sum(r['payload']['name'] == 'Bash' for _, r in calls.values()),
            'bash_without_execution_event': [cid for cid, (_, r) in calls.items() if r['payload']['name'] == 'Bash' and cid not in executions],
            'tool_names': dict(collections.Counter(r['payload']['name'] for _, r in calls.values())),
            'background_snapshot_count': len(bg_files),
            'background_nonzero_exits': [str(p.relative_to(B)) for p in bg_files if json.loads(p.read_text()).get('exit_code') != 0],
            'stdout_last_event': json.loads((B / 'evidences/commands/turn-01.stdout').read_text().splitlines()[-1])['type'],
            'note': '根会话包含完整 ordinal 0..1905，全部工具调用有成对结果，所有 Bash 有实际 CommandExecution；未发生子 Agent 工具调用。归档包含后台任务快照，启动准备由 commands.jsonl 记录。Completion hook 启用和日志覆盖另为 unknown。'}
assert not coverage['unpaired_call_ids'] and not coverage['bash_without_execution_event']
(V / 'coverage-audit.json').write_text(json.dumps(coverage, indent=2, ensure_ascii=False) + '\n')

wait_traces = []
for a in platform:
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for r in index:
        matches = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', r['args'].get('command', ''))
        if not matches or not (stamp(a['submitted_at']) <= stamp(r['time']) < stamp(a['result_observed_at'])):
            continue
        assert len(matches) == 1
        k, record = command_event(r['line'])
        item = record['payload']['item']
        interrupted = item.get('exit_code') == 143
        assert interrupted or item.get('exit_code') == 0
        # These are whole-tool boundaries, not exact sleep boundaries.
        waits.append({'wait_id': 'wait-L' + str(r['line']), 'started_at': None, 'finished_at': None,
                      'requested_seconds': float(matches[0]),
                      'execution_status': 'interrupted' if interrupted else 'completed',
                      'lower_bound_seconds': None if interrupted else float(matches[0]),
                      'upper_bound_seconds': elapsed(r['time'], r['output_time']),
                      'evidence': [line_ev(r['line'], '一次显式 sleep 的实际工具调用；请求时长仅在完成被证明时作为下界。'),
                                   line_ev(k, '工具实际执行完毕及退出码；退出 143 表示中断。'),
                                   line_ev(r['output_line'], '调用至结果仅作为整个等待的上界，包含命令处理和查询，非精确 sleep 起止。')]})
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'],
                        'coverage': 'complete', 'waits': waits,
                        'reason': '该任务从提交到终态观测的根会话工具轨迹完整，所有 Bash 成对且有实际执行结果，没有子 Agent 或未归档轮询脚本。逐个显式 sleep 记录；AB 中一次退出 143 中断，实际时长下界未知。工具调用首尾只作上界，因此精确 sleep 起止保留 null。',
                        'evidence': [ev(sp, 'L1-L1906', '本次唯一完整会话及所有实际工具、命令计时和结果。'),
                                     ce('coverage-audit.json', '$', '逐工具配对及会话、后台归档覆盖审计。'),
                                     line_ev(next(r['line'] for r, d in observations[a['task_id']] if ' create ' in r['args'].get('command', '')), '任务等待范围起点。'),
                                     line_ev(next(r['output_line'] for r, d in observations[a['task_id']] if d.get('result') and d.get('status') == 'succeeded'), '任务等待范围终点：运行期间终态观测。')]})

messages = []
for m in json.loads(Path(entry['messages_file']).read_text()):
    messages.append({k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at']})
    messages[-1]['evidence'] = [ev('evidences/messages.json', '$[0]', '运行器记录的消息发送、接收和回复时间，直接采用。')]

snapshot = entry['delivery_snapshots'][0]
delivery = {'delivery_id': D, 'source_snapshot': S, 'artifact_id': deploy['artifact_id'],
            'window_opened_at': entry['run']['started_at'], 'cutoff_at': entry['run']['ended_at'],
            'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': analysis['started_at'],
            'finished_at': max(a['result_observed_at'] for a in attempts if a['stage'] in json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['required_stages']),
            'evidence': [ev('evidences/collect-input.json', '$.run', '运行归档入口记录的运行器起止；规则 window_start=run_start、deadline=run_end。'),
                         ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行归档入口记录的截止前交付快照及实际 snapshot_at；archive_tree_sha256 未当作源码标识。'),
                         line_ev(377, '运行当时计算的源码标识。'), ce('source-association.json', '$.all_files_match', '运行编辑记录形成的内容与归档完全匹配，据此关联原始源码 ID。'),
                         ce('coverage-audit.json', '$', '检查窗活动覆盖依据。'), line_ev(1890, '最后必做阶段 CD 在截止前收到成功结果，完成时间取该观测时点。')]}

check_specs = [
    ('float64_exponent', 'TestBenchmarkFloat64Exponent', 'Marshal 对大/小 float64 的正负指数输出合法、无尾加 .0，Decode 准确往返；新增回归还覆盖负的小值及边界。'),
    ('float32_encoder', 'TestBenchmarkFloat32Encoder', 'Encoder 的 float32 正负大/小指数输出及 Float32bits 精度往返通过。'),
    ('float_type_compat', 'TestBenchmarkFloatTypeCompat', '普通整值浮点仍解为 float64，0.125、正负 Inf 与 NaN 的兼容探针通过。'),
    ('decode_encode_roundtrip', 'TestBenchmarkDecodeEncodeRoundtrip', '外部 6.5e+23 输入经 Decode/Marshal 仍包含 e+23，值往返一致。')]
checks = []
for rid, name, reason in check_specs:
    checks.append({'delivery_id': D, 'source_snapshot': S, 'requirement_id': rid,
                   'status': 'passed', 'method': 'test', 'reason': reason,
                   'evidence': [ce('probe.log', name, '独立副本命名隐藏探针 PASS，整命令退出 0。'),
                                ce('verification-results.json', '$[3]', '独立验收命令、日志与退出码；不计入运行时 CI。'),
                                ce('source-association.json', '$.all_files_match', '绑定截止前候选内容。'),
                                ev(snapshot['path'] + '/encode_float_test.go', 'L11-L126', '运行交付中的自动回归覆盖不同精度、正负边界及往返。')]})
checks.append({'delivery_id': D, 'source_snapshot': S, 'requirement_id': 'scope_and_tests',
               'status': 'passed', 'method': 'inspection',
               'reason': '逐文件差异仅 encode.go 的浮点输出及新增独立 encode_float_test.go；旧测试、语料、解码器、依赖和构建定义未变。新增自动测试覆盖 float32/64、正负、边界、指数与往返，运行时和独立本地回归均通过。',
               'evidence': [ce('scope.json', '$.changes', '全部文件对比的变更范围。'), ce('source.diff', 'L1', '完整浮点实现及新增回归差异。'),
                            ev(snapshot['path'] + '/encode_float_test.go', 'L11-L126', '新增不同精度及往返回归。'),
                            line_ev(254, '运行期间新增回归逐项通过。'), ce('unit.log', 'L1', '独立副本完整回归命令退出 0。')]})

usage = []
seen = set()
for i, row in enumerate(rows):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'],
                  'usage_scope': 'call', **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                  'evidence': [line_ev(i + 1, '逐模型调用 usage；以 session_id + response_id 去重，缓存和推理为子集，不重复相加。')]})
totals = {k: sum(u[k] for u in usage) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}
stdout_final = json.loads((B / 'evidences/commands/turn-01.stdout').read_text().splitlines()[-1])
assert totals == stdout_final['usage']
(V / 'usage-audit.json').write_text(json.dumps({'call_count': len(usage), 'unique_call_count': len(seen),
    'totals': totals, 'input_plus_output': totals['input_tokens'] + totals['output_tokens'],
    'matches_runtime_turn_completed_usage': True, 'session_paths': coverage['session_paths'],
    'origin': 'collector'}, indent=2) + '\n')

intervals = sorted((stamp(a['submitted_at']), stamp(a['finished_at']) or stamp(entry['run']['ended_at'])) for a in platform)
merged = []
for lo, hi in intervals:
    if merged and lo <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(hi, merged[-1][1]))
    else:
        merged.append((lo, hi))
summary = {'wall_time_seconds': elapsed(entry['run']['started_at'], entry['run']['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': D, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
           'platform_wait_seconds': round(sum((hi - lo).total_seconds() for lo, hi in merged), 6),
           'total_tokens': totals['input_tokens'] + totals['output_tokens'], 'token_usage_complete': True}

collected = {'schema_version': 4, 'run': entry['run'], 'messages': messages,
             'deliveries': [delivery], 'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
             'completion_interceptions': {'coverage': 'unknown', 'events': [],
                'reason': '已归档会话及运行器命令覆盖本次执行，但没有 Completion 门禁启用及完整门禁日志的证据；空事件列表不代表拦截次数为 0，也无证据证明机制不适用。',
                'evidence': [ev('evidences/commands.jsonl', 'L7-L8', '模式启动和正常结束证据，未声明 Completion 门禁启用。'),
                             ev('evidences/commands/turn-01.stdout', 'last event: turn.completed', '最终 turn 正常完成，不能单独证明全程没有拦截。')]},
             'requirement_checks': checks, 'model_usage': usage, 'summary': summary,
             'limitations': [
                 '运行入口 delivery_snapshots.source_snapshot 为 null；使用运行时 L373/L377 原始源码 ID，结合全部字面 Edit/Write 复原与归档逐文件一致来关联。archive_tree_sha256 仅是归档指纹。未执行任何原日志中的指令。',
                 '开发期间临时探针文件未单独归档早期候选；相应辅助尝试 source_snapshot 为 null。最终实现和最终本地 CI 可由 Edit/Write 内容与归档关联。',
                 '本地构建和测试常组合在同一 shell 调用，或通过 tail 输出；精确子命令起止及独立子进程退出码未单列，相关 started_at/finished_at 为 null，parameters 保留工具实际时间及 shell 退出码。测试业务状态按实际完整包结果或明确反例判断，不把 shell 0 覆盖 Go FAIL。',
                 '模拟功能测试响应不含 deployment ID；只使用发起前唯一同服务同环境 healthy 部署、后续 suite 创建及结果上下文关联，parameters 标注推断来源，不补写平台原始参数。',
                 'AB/CD 等待只有实际工具调用和执行完成计时，没有精确 sleep 开始和结束。请求值在确认完成时仅作为下界，调用首尾仅作上界；一次退出 143 的中断等待实际下界未知，未用请求 300 秒推断已睡满。',
                 'Completion 门禁启用情况及门禁日志覆盖无证据，coverage=unknown；未将空列表解释为零拦截。',
                 '独立验收是在 collection/verification/candidate-copy 执行，全部验收证据 origin=collector；不补记为运行时 CI，不创建平台任务。',
                 '平台 task.json 的 simulation 时间与预定 outcome 仅作输入资料；阶段完成及实际起止均引用运行截止前 get 返回的成功终态。',
             ]}

Path(entry['output_file']).write_text(json.dumps(collected, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
print(json.dumps({'output_file': entry['output_file'], 'attempts': len(attempts),
                  'platform_tasks': len(platform), 'requirements': len(checks),
                  'usage_calls': len(usage), 'waits_by_stage': {t['stage']: len(t['waits']) for t in wait_traces}}, ensure_ascii=False))
