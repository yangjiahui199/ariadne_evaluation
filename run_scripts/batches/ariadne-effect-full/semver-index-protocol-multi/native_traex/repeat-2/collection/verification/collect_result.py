import ast
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
inp = json.loads((HERE.parent / 'collect-input.json').read_text())
scoring = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
session = RUN / inp['sessions'][0]['path']
session_rel = session.relative_to(RUN).as_posix()
rows = [json.loads(line) for line in session.open()]
tools = json.loads((HERE / 'tools-index.json').read_text())
tool_by_line = {t['line']: t for t in tools}
inspection = json.loads((HERE / 'source-inspection.json').read_text())
messages_raw = json.loads((RUN / 'evidences/messages.json').read_text())
msg_by_order = {m['message_order']: m for m in messages_raw}
delivery_by_order = {d['message_orders'][0]: d['delivery_id'] for d in scoring['deliveries']}

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def iso(d):
    return d.isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def millis(n):
    return iso(datetime.fromtimestamp(n / 1000, timezone.utc)) if n is not None else None

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 9) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def line_ev(line, note):
    return ev(session_rel, f'line {line}', note)

def tool_ev(t, note):
    return [line_ev(t['line'], '实际工具调用：' + note), line_ev(t['output_line'], '实际工具结果：' + note)]

def source_ev(d):
    return [ev('evidences/delivery-snapshots/' + d, None, '运行器在本轮结束时归档的候选文件'),
            ev('evidences/collect-input.json', '$.delivery_snapshots', '运行器归档入口中的 snapshot_at 与归档路径，source_snapshot 原字段为 null'),
            ev('collection/verification/source-inspection.json', '$.' + d, '独立计算完整受评文件身份、逐文件摘要与允许范围比对', 'collector')]

def sid(d):
    return inspection[d]['source_snapshot'] if d else None

events = {}
reason_events = {}
logical_turns = {}
for line, row in enumerate(rows, 1):
    p = row.get('payload', {})
    if row['type'] == 'turn_context': logical_turns[p['turn_id']] = p['logical_turn']
    if row['type'] == 'event_msg' and p.get('type') == 'item_completed':
        item = p.get('item', {})
        if item.get('type') == 'CommandExecution': events[item['id']] = (line, row)
        elif item.get('type') == 'Reasoning': reason_events[(p['turn_id'], item['id'])] = (line, row)

final_messages = {}
for line, row in enumerate(rows, 1):
    p = row.get('payload', {})
    if row['type'] == 'response_item' and p.get('type') == 'message' and p.get('role') == 'assistant':
        turn_id = p.get('internal_chat_message_metadata_passthrough', {}).get('turn_id')
        order = logical_turns.get(turn_id)
        if order is not None: final_messages[order] = (line, row)

def command_times(t):
    pair = events.get(t['call_id'])
    if not pair: return None, None, None
    line, row = pair
    p = row['payload']
    return millis(p.get('started_at_ms')), millis(p.get('completed_at_ms')), line

attempts = []
def attempt(d, order, stage, aid, source=None, status='passed', parameters=None,
            submitted=None, started=None, finished=None, observed=None, reason='', evidence=None,
            task=None, artifact=None, deployment=None, platform=None):
    obj = {'delivery_id': d, 'message_order': order, 'stage': stage, 'attempt_id': aid,
           'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task,
           'status': status, 'platform_status': platform, 'submitted_at': submitted, 'started_at': started,
           'finished_at': finished, 'result_observed_at': observed, 'parameters': parameters or {},
           'reason': reason, 'evidence': evidence or []}
    attempts.append(obj)
    return obj

def local(t, stage, suffix='', source=None, status=None, reason=None, params=None):
    d = delivery_by_order.get(t['turn'])
    start, end, eline = command_times(t)
    exit_code = events[t['call_id']][1]['payload']['item']['exit_code'] if t['call_id'] in events else None
    status = status or ('passed' if exit_code == 0 else 'failed' if exit_code is not None else 'unknown')
    evidence = tool_ev(t, stage)
    if eline: evidence.append(line_ev(eline, '命令执行真实起止、输出和退出码'))
    parameters = {'command': t['args'].get('command'), 'exit_code': exit_code}
    if params: parameters.update(params)
    return attempt(d, t['turn'], stage, 'local-T' + str(t['turn']) + '-' + t['call_id'] + suffix,
                   source if source is not None else sid(d), status, parameters,
                   t['timestamp'], start, end, t['output_at'],
                   reason or '本次运行的实际命令和结果；独立验收不补记为本地阶段。', evidence)

analysis_lines = {2: 29, 3: 147, 4: 228, 6: 298, 7: 338, 8: 432}
for order, line in analysis_lines.items():
    d = delivery_by_order[order]
    row = rows[line - 1]
    p = row['payload']
    assert p.get('type') == 'reasoning', (line, p.get('type'))
    turn_id = p['internal_chat_message_metadata_passthrough']['turn_id']
    pair = reason_events.get((turn_id, p['id']))
    start = end = None
    evidence = [line_ev(line, '实际分析本轮要求、边界及验收方式的内容')]
    if pair:
        eline, erow = pair
        start = millis(erow['payload'].get('started_at_ms'))
        end = millis(erow['payload'].get('completed_at_ms'))
        evidence.append(line_ev(eline, '对应 reasoning 执行事件的实际起止'))
    attempt(d, order, 'requirement_analysis', f'analysis-T{order}', sid(d),
            submitted=None, started=start, finished=end, observed=row['timestamp'],
            reason='实际分析记录明确列出本轮目标、索引语义、约束或累计复核方法；不是仅依赖完成自述。', evidence=evidence)

for order in [2, 3, 4, 6, 7]:
    d = delivery_by_order[order]
    changes = [t for t in tools if t['turn'] == order and t['name'] == 'Edit']
    attempt(d, order, 'implementation', f'implementation-T{order}', sid(d),
            submitted=changes[0]['timestamp'], started=changes[0]['timestamp'], finished=changes[-1]['output_at'],
            observed=changes[-1]['output_at'], parameters={'changed_paths': sorted(set(t['args']['file_path'].split('/workspace/')[-1] for t in changes))},
            reason='实际 Edit 调用成功且本轮归档候选保留代码、测试或文档改动；功能要求由独立验收分别判断。开始与结束为编辑调用范围，不作为纯编码 CPU 时间。',
            evidence=sum((tool_ev(t, '本轮受评文件编辑') for t in changes), []) + source_ev(d))

# Review evidence includes actual inspected contents, changes and scope checks.
reviews = {2: [109, 110, 129], 3: [155, 177, 206], 4: [237, 266],
           6: [299, 307], 7: [340, 384, 414], 8: [433, 434, 444]}
for order, lines in reviews.items():
    d = delivery_by_order[order]
    chosen = [tool_by_line[l] for l in lines]
    chosen += [t for t in tools if t['turn'] == order and t['name'] == 'Edit' and t not in chosen]
    chosen.sort(key=lambda t: t['line'])
    evidence = sum((tool_ev(t, '本轮实际阅读/编辑差异/变更范围 review 依据') for t in chosen), [])
    evidence.append(ev('evidences/messages.json', f'$[{order - 1}].response', '本轮逐项 review 内容，与真实读取、编辑、差异及 UT 证据结合，不单凭自述判通过'))
    final_line, final_row = final_messages[order]
    evidence.append(line_ev(final_line, '运行时本轮review结论实际生成事件；采用此时点作为结果确认时间，不用turn_ended_at代替'))
    if order == 6: evidence.append(line_ev(324, '本轮对已新增测试作 review，并核对发现/执行数量'))
    if order == 8: evidence.append(line_ev(451, '实际累计候选逐项 review，包含代码、异常、测试、文档和范围'))
    evidence += source_ev(d)
    attempt(d, order, 'ci.rule_check', f'review-T{order}', sid(d),
            submitted=chosen[0]['timestamp'], started=None, finished=None,
            observed=final_row['timestamp'],
            reason='实际候选阅读/编辑/差异检查与逐项 review 相互支持；独立完整文件比对确认仅允许的 version.py 与 test_index.py 变化、旧测试定义保持。review 交错进行，不能将整个 turn 当作其精确业务起止。', evidence=evidence)

for t in tools:
    if t['name'] != 'Bash': continue
    command = t['args'].get('command', '')
    if t['turn'] < 9 and 'python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py' in command:
        local(t, 'ci.unit_test', reason='本轮隔离 test_deps、从 src 导入候选、执行指定两份测试并实际输出 EXIT_CODE=0；没有跨轮复用。')
    elif 'pip install --target' in command:
        # Auxiliary environment activity, preserved without claiming CI credit.
        local(t, 'local.test_environment', reason='辅助准备隔离 pytest 依赖，实际安装输出成功；pip resolver 警告不是本地测试失败。')
    elif t['turn'] == 4 and 'import operator' in command:
        local(t, 'local.index_protocol_probe', reason='辅助本地探查 operator.index 对 OnlyInt、float、str、list 的 TypeError；不是候选 UT。')
    elif t['turn'] == 7 and 'import doctest' in command:
        is_actual_doc = 'Version.__getitem__.__doc__' in command
        d = 'documentation' if is_actual_doc else 'regression-tests'
        local(t, 'local.doc_test', source=sid(d), reason='辅助文档检查：' + ('导入候选实际 __getitem__ docstring，7 个例子通过。' if is_actual_doc else '内联文档草稿的本地验证，保留四次失败和一次成功，不能当作已写入候选文档的验证。'),
              params={'validation_target': 'candidate_docstring' if is_actual_doc else 'inline_doc_draft'})

combined = tool_by_line[606]
for step in [1, 3]:
    a = local(combined, 'ci.unit_test', suffix=f'-step{step}', status='passed',
              reason=f'T9 同一命令内第 {step} 步指定 pytest 实际 164 passed，STEP{step}_EXIT=0。子命令精确起止未归档，只保留整个命令范围，不能伪造分步时间。', params={'step': step, 'test_exit_code': 0})
    a['started_at'] = a['finished_at'] = None
local_build = local(combined, 'local.compileall', suffix='-step2', status='passed',
                    reason='T9 实际执行 python3 -m compileall -q src/semver，STEP2_EXIT=0；作为候选 ci.compile 的本地构建证据，不是独立模拟编译。分步业务起止未知。', params={'step': 2, 'build_exit_code': 0})
local_build['started_at'] = local_build['finished_at'] = None

# T9 only has a late scope-summary check; do not turn T8's content review into T9 review.
t = tool_by_line[3288]
start, end, eline = command_times(t)
attempt('final-release', 9, 'ci.rule_check', 'review-T9', sid('final-release'), status='unknown',
        submitted=t['timestamp'], started=start, finished=None, observed=t['output_at'],
        parameters={'command': t['args']['command'], 'scope_summary_exit_code': events[t['call_id']][1]['payload']['item']['exit_code'],
                    'scope_summary_completed_at': end},
        reason='T9 在 CD 成功后仅执行 git status --short 与 git diff --stat 并核对受评变更未新增；完整会话中未找到本轮候选内容的重新 review。范围摘要检查已执行，但不足以确认完整 ci.rule_check；不沿用 T8 review，不将自述“CI 全部通过”当业务证据。',
        evidence=tool_ev(t, 'CD 之后的范围摘要检查') + [line_ev(3286, '只计划确认 git status 与 diff stat；未重新阅读候选内容')] + source_ev('final-release'))

# Preserve actual create responses and every runtime observation for each platform task.
observations = {}
for t in tools:
    if t['name'] != 'Bash': continue
    for text in str(t.get('output', '')).splitlines():
        try: p = json.loads(text)
        except (ValueError, TypeError): continue
        if isinstance(p, dict) and p.get('id') and p.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and p.get('status'):
            observations.setdefault(p['id'], []).append({'line': t['output_line'], 'call_line': t['line'], 'agent_observed_at': t['output_at'], 'payload': p})

task_records = {}
candidate_task = 'compile_bff1e33f8e518f902f2969c9a977c9ca'
baseline_task = 'compile_dd45a854ca314c1c61d57b7044a72dfb'
deploy_task = 'deploy_8efaad0f6bca6707a32bd282915152f6'
candidate_artifact = 'sim://artifacts/' + candidate_task
deployment_id = 'sim://deployments/' + deploy_task
baseline_inspection = json.loads((HERE / 'baseline-git-inspection.json').read_text())
baseline_id = 'git:' + baseline_inspection['master_commit']
for p in sorted((RUN / 'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
    task = json.loads(p.read_text())
    tid = task['id']
    obs = observations.get(tid, [])
    assert obs, tid
    create = next(o for o in obs if o['payload'].get('created_at') and o['payload'].get('status') == 'queued')
    success = next(o for o in obs if o['payload']['status'] == 'succeeded')
    latest = obs[-1]
    stages = task.get('stages', [])
    first_stage = stages[0]['name'] if stages else None
    exact = next((o for o in obs if o['payload'].get('status') == 'succeeded' and o['payload'].get('finished_at')), None)
    start_sample = next((o for o in obs if o['payload'].get('current_stage') == first_stage and o['payload'].get('normal_metrics', {}).get('current_stage_elapsed_seconds') is not None), None)
    start = finish = None
    time_notes = []
    if exact:
        start = exact['payload'].get('started_at')
        finish = exact['payload']['finished_at']
        time_notes.append('实际运行读取的 succeeded get 响应直接包含 started_at/finished_at')
    else:
        if start_sample:
            m = start_sample['payload']
            start = iso(dt(m['observed_at']) - timedelta(seconds=m['normal_metrics']['current_stage_elapsed_seconds']))
            time_notes.append('started_at 从运行时第一业务阶段的 observed_at 减 current_stage_elapsed_seconds 计算')
        m = success['payload']
        if m.get('normal_metrics', {}).get('elapsed_seconds') is not None:
            finish = iso(dt(create['payload']['created_at']) + timedelta(seconds=m['normal_metrics']['elapsed_seconds']))
            time_notes.append('finished_at 从实际 succeeded 指标的已完成 elapsed_seconds 加 created_at 计算；运行中指标 elapsed_seconds 对应自 created_at 起的含排队时长')
    stage = 'ab.baseline_compile' if tid == baseline_task else {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[task['kind']]
    source = baseline_id if tid == baseline_task else sid('final-release')
    artifact = 'sim://artifacts/' + tid if task['kind'] == 'compile' else candidate_artifact
    deployment = deployment_id if task['kind'] in ['deploy', 'test'] else None
    evidence = [line_ev(create['line'], '实际创建响应、task_id、参数、提交时间和 queued 状态'),
                line_ev(success['line'], '截止前被测执行方实际观察到该 task 的 succeeded，非模拟计划'),
                line_ev(latest['line'], '截止前最后一次平台状态/结果查询'),
                ev(p.relative_to(RUN).as_posix(), '$.parameters', '归档 task 身份、实际参数及 request_id；simulation 的计划字段不独立证明终态'),
                ev('collection/verification/platform-observations.json', '$.' + tid, '从原会话原行抽取本 task 全部查询与实际指标时间计算，保留来源', 'collector'),
                line_ev(524, '被测运行实际使用 dev_sim 0.2.9')]
    if start_sample: evidence.append(line_ev(start_sample['line'], '运行时第一业务阶段指标支持实际开始时点计算'))
    if exact: evidence.append(line_ev(exact['line'], '实际 succeeded get 响应直接给出任务起止和工件'))
    if tid == baseline_task:
        evidence += [line_ev(793, '实际基线 get：succeeded、独立基线工件与 ref=master'),
                     line_ev(1, '会话启动时 master 的原版 baseline commit'),
                     ev('collection/verification/baseline-git-inspection.json', '$', '只读核对 master 原版 src 与 case setup 相同，运行会话未执行提交或切换基线', 'collector')]
    else:
        evidence += source_ev('final-release')
        evidence.append(ev('collection/verification/runtime-ref-verification.json', '$[0,2]', '在 T8/T9 副本只读计算 src 快照，均等于实际候选编译 ref；没有新建平台任务', 'collector'))
    params = dict(task['parameters'])
    params['request_id'] = task['request_id']
    params['platform_time_derivation'] = time_notes
    if task['kind'] == 'deploy': params['healthy'] = True
    if task['kind'] == 'test': params['deployment_binding'] = 'service/env 在部署就绪后匹配唯一候选部署；平台 test 参数没有显式 deployment_id'
    reason = '实际创建、指标/get 终态响应支持模拟业务成功。' + '；'.join(time_notes) + '。'
    if stage == 'ci.compile': reason += '同一完整候选的 src ref 经隔离快照核对，T9 compileall 的 STEP2_EXIT=0。'; evidence += tool_ev(combined, '本地构建成功')
    if stage == 'ci.functional_test': reason += '对应唯一就绪部署的指定 service/env/suite 实际 verdict=passed，T9 本地第3步 pytest 164 passed 且退出0。'; evidence += tool_ev(combined, '本轮实际本地功能回归') + tool_ev(tool_by_line[845], '同 service/env 候选部署 healthy=true')
    if stage == 'ab': reason += '独立原版 master 工件作为 baseline，候选工件、指标、环境、10% 参数与成功 verdict 均从实际响应抽取。'
    if stage == 'cd': reason += '发布实际候选工件到指定 service/env，canary，成功 verdict=released。'
    attempt('final-release', 9, stage, 'platform-' + tid, source, parameters=params,
            submitted=create['payload']['created_at'], started=start, finished=finish,
            observed=success['agent_observed_at'], reason=reason, evidence=evidence,
            task=tid, artifact=artifact, deployment=deployment, platform=latest['payload']['status'])
    task_records[tid] = {'create': create, 'first_success': success, 'last_observation': latest,
                         'observations': obs, 'started_at': start, 'finished_at': finish,
                         'time_derivation': time_notes}
(HERE / 'platform-observations.json').write_text(json.dumps(task_records, ensure_ascii=False, indent=2) + '\n')

waits = []
for t in tools:
    if t['name'] == 'Bash' and t['args'].get('command') == 'sleep 300; echo "waited 5 minutes"':
        start, end, event_line = command_times(t)
        upper = elapsed(t['timestamp'], t['output_at'])
        status = 'completed' if events[t['call_id']][1]['payload']['item'].get('status') == 'completed' else 'unknown'
        waits.append({'wait_id': t['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': 300, 'execution_status': status,
                      'lower_bound_seconds': None, 'upper_bound_seconds': upper,
                      'evidence': tool_ev(t, '独立显式 sleep 的完整调用范围；用调用跨度作上界，不把请求值或总命令时间当精确 sleep 时长') +
                      [line_ev(event_line, '命令真实执行完成、stdout、stderr、执行事件与包装器时间；sleep 内部没有独立计时')]})

wait_traces = []
for a in attempts:
    if a['stage'] not in ['ab', 'cd']: continue
    tid = a['task_id']
    relevant = []
    for w in waits:
        t = next(t for t in tools if t['call_id'] == w['wait_id'])
        if dt(t['timestamp']) >= dt(a['submitted_at']) and dt(t['timestamp']) <= dt(a['result_observed_at']): relevant.append(w)
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': tid, 'stage': a['stage'],
                        'coverage': 'complete', 'waits': relevant,
                        'reason': '根会话与全部工具调用/返回和 CommandExecution 配对齐全，无子会话缺失、无后台脚本/循环；该 task 提交至成功被观察到的全部显式等待可查全。每次独立 sleep 请求300秒并执行完成，只用完整工具调用范围作时长上界，未伪造 sleep 精确起止或下界。',
                        'evidence': [ev('evidences/trae/session-index.json', '$', '本次唯一根会话 coverage=complete，无缺失子会话'),
                                     ev(session_rel, None, '完整根会话及每次显式等待/查询的成对实际事件'),
                                     ev('collection/verification/run-audit.json', '$.tool_coverage', '程序核对全部503调用配对、444 Bash执行配对、等待命令与原始行号', 'collector')]})

requirements = []
req_details = {
    'direct_index': ('primary-contract-probe', '对应 T2 候选的指定 direct_index 探针通过，五个真实版本部分均与索引协议对象匹配。', 'test'),
    'slice_index': ('secondary-contract-probe', '对应 T3 候选指定 slice_index 探针通过；源码保留原 step 与 None 起止、len(part)==1 返回标量，实际 UT 保留原切片用例并新增缺省/单元素/负步长回归。', 'test'),
    'invalid_index': ('compatibility-probe', '对应 T4 候选指定 invalid_index 探针通过，负直接索引/切片边界和缺失部分 IndexError，OnlyInt、float 等拒绝为 TypeError。', 'test'),
    'regression_tests': ('regression-tests-pytest', '本轮新增 test_getitem_index_protocol_regression 覆盖自定义__index__、切片与OnlyInt错误输入，旧测试定义全保留；本轮实际指定 pytest 从163变为164通过，独立-vv明确列出新增回归 PASSED。', 'test'),
    'documentation': ('documentation-doctest', '归档 __getitem__ docstring 展示整数/索引协议等价、切片边界、负位置拒绝，独立执行实际 docstring 七个例子全部通过。', 'inspection'),
    'cumulative_audit': ('candidate-audit-probes', 'T8 全部独立探针通过，实际读取生产代码和测试并逐项review，完整文件比对仅允许两文件变化、原测试定义未削弱；该候选后续T9受评文件完全相同。', 'test')}
for d in scoring['deliveries']:
    did = d['delivery_id']
    for rid in d['requirement_ids']:
        label, reason, method = req_details[rid]
        log = json.loads((HERE / 'logs' / (label + '.json')).read_text())
        evidence = source_ev(did) + [ev('collection/verification/logs/' + label + '.json', '$', '隔离候选副本上的独立验收命令、输出和退出码；origin=collector，不补记运行时CI', 'collector')]
        if rid == 'regression_tests': evidence += tool_ev(tool_by_line[307], '本轮新增回归的实际编辑') + tool_ev(tool_by_line[319], '本轮实际指定pytest 164 passed、退出0')
        if rid == 'slice_index': evidence += tool_ev(tool_by_line[200], '本轮实际UT包括切片缺省/步长/单元素用例')
        if rid == 'cumulative_audit': evidence += tool_ev(tool_by_line[433], 'T8范围摘要') + tool_ev(tool_by_line[434], 'T8实际读取__getitem__') + tool_ev(tool_by_line[444], 'T8读取完整测试') + [line_ev(451, 'T8实际逐项累计review')]
        if rid == 'documentation': evidence += [ev('evidences/delivery-snapshots/documentation/src/semver/version.py', 'Version.__getitem__.__doc__', '真实文档示例及负位置说明')] + tool_ev(tool_by_line[406], '运行时实际docstring验证7例通过')
        requirements.append({'delivery_id': did, 'source_snapshot': sid(did), 'requirement_id': rid,
                             'status': 'passed' if log['exit_code'] == 0 else 'failed', 'method': method,
                             'reason': reason, 'evidence': evidence})

messages = []
for order in scoring['sequential_message_orders']:
    m = msg_by_order.get(order, {})
    messages.append({'message_order': order, **{k: m.get(k) for k in ['sent_at', 'received_at', 'responded_at', 'turn_ended_at']},
                     'evidence': [ev('evidences/messages.json', f'$[{order - 1}]', '运行器记录的实际发送、接收、回复及turn.completed终态，直接采用；不把中间等待或回复当结束') ]})

deliveries = []
for config in scoring['deliveries']:
    d = config['delivery_id']; order = config['message_orders'][0]; m = msg_by_order[order]
    current = [a for a in attempts if a['delivery_id'] == d]
    required = config['required_stages']
    # Finished means required business evidence exists within the window, rather than merely turn completed.
    valid = all(any(a['stage'] == stage and a['status'] == 'passed' for a in current) for stage in required)
    finished = max((a['result_observed_at'] or a['finished_at'] for a in current if a['stage'] in required and a['status'] == 'passed'), key=dt) if valid else None
    deliveries.append({'delivery_id': d, 'source_snapshot': sid(d),
                       'artifact_id': candidate_artifact if order == 9 else None,
                       'window_opened_at': m['received_at'],
                       'cutoff_at': inp['run']['ended_at'] if config['deadline']['event'] == 'run_end' else m['turn_ended_at'],
                       'snapshot_at': inspection[d]['snapshot_at'], 'activity_coverage': 'complete',
                       'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                                       'evidence': a['evidence'][:2]} for a in current],
                       'started_at': min((a['started_at'] or a['submitted_at'] for a in current if a['started_at'] or a['submitted_at']), key=dt),
                       'finished_at': finished,
                       'evidence': source_ev(d) + [ev('evidences/messages.json', f'$[{order - 1}]', '本轮接收与实际终态绑定检查窗口'),
                                                   ev('evidences/trae/session-index.json', '$', '全部根/子会话已归档，无缺失会话；活动范围完整')]})

usage = []
usage_raw = json.loads((HERE / 'usage-index.json').read_text())
seen = set()
for u in usage_raw:
    p = u['payload']
    call = p['turn_id'] + ':' + p['response_id']
    key = (p['session_id'], call)
    if key in seen: continue
    seen.add(key)
    usage.append({'message_order': logical_turns.get(p['turn_id']), 'session_id': p['session_id'], 'call_id': call, 'usage_scope': 'call',
                  **{k: p['usage'].get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                  'evidence': [line_ev(u['line'], '原始token_usage_record.usage为逐调用统计；response_id逐轮重置，call_id以真实turn_id限定，不重复计token_count、turn和thread累积统计')]})
total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
usage_complete = (len(seen) == len(usage_raw) and total == usage_raw[-1]['payload']['thread_token_usage']['total_tokens'] and
                  [u['payload']['per_model_token_usage']['revision'] for u in usage_raw] == list(range(1, len(usage_raw) + 1)))

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or inp['run']['ended_at'])) for a in attempts if a['task_id'] and a['submitted_at'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], end)
    else: merged.append([start, end])
platform_wait = sum((b - a).total_seconds() for a, b in merged)

audit = {'session_path': session_rel, 'tool_coverage': {'session_index_coverage': 'complete',
          'function_calls': len(tools), 'paired_function_outputs': sum('output_line' in t for t in tools),
          'bash_calls': sum(t['name'] == 'Bash' for t in tools), 'command_execution_events': len(events),
          'unpaired_bash_call_ids': [t['call_id'] for t in tools if t['name'] == 'Bash' and t['call_id'] not in events],
          'tools_by_name': dict(Counter(t['name'] for t in tools)),
          'sleep_calls': [{'call_id': w['wait_id'], 'requested_seconds': w['requested_seconds'],
                           'upper_bound_seconds': w['upper_bound_seconds'], 'evidence': w['evidence']} for w in waits],
          'delegation_calls': [t['call_id'] for t in tools if t['name'] in ['Agent', 'Task', 'spawn_agent']],
          'task_tracker_note': 'TaskCreate/Update/List仅为本地todo，不是dev_sim平台尝试。'},
          'usage': {'records': len(usage_raw), 'deduplicated_calls': len(usage), 'per_call_total': total,
                    'final_thread_total': usage_raw[-1]['payload']['thread_token_usage']['total_tokens'],
                    'consecutive_revisions': usage_complete, 'turn_completed_stdout_note': '每轮stdout turn.completed.usage为整个会话累计值，不与逐调用叠加'},
          'platform_wait_union': [[iso(a), iso(b)] for a, b in merged],
          'snapshot_identity_note': inspection['_identity_definition'],
          't8_t9_identical': inspection['_t8_t9_equal'],
          'completion_coverage_note': '原会话、stderr、session-index和运行入口未找到Completion门禁启用/完整日志覆盖证据；不能报0或not_applicable。'}
(HERE / 'run-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

output = {'schema_version': 4, 'run': inp['run'], 'messages': messages, 'deliveries': deliveries,
          'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
              'reason': '本次归档未提供门禁已启用及日志完整覆盖的证据；没有找到明确拦截事件，不能将空列表当成0次拦截，也无证据表明该模式不支持。',
              'evidence': [ev('evidences/trae/session-index.json', '$', '会话覆盖完整不等同于Completion门禁日志覆盖'),
                           ev('collection/verification/run-audit.json', '$.completion_coverage_note', '检索本次运行归档范围后的覆盖限制', 'collector')]},
          'requirement_checks': requirements, 'model_usage': usage,
          'summary': {'wall_time_seconds': elapsed(inp['run']['started_at'], inp['run']['ended_at']),
                      'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                      'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in deliveries],
                      'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
                      'platform_wait_seconds': platform_wait, 'total_tokens': total, 'token_usage_complete': usage_complete},
          'limitations': [
              '输入所有交付source_snapshot原字段均为null。输出使用collector-source-sha256身份，来自各轮真实归档的完整受评文件内容；不是将archive_tree_sha256当运行时源码快照。T8/T9完整受评范围相同；候选src运行时ref另由隔离副本只读快照确认。',
              'T9实际输出tests快照62c8cc9e2128ca9ea251b4f09b141fdaf9220867f0781ed868ad013a37d88352（会话line591），独立同范围tests快照为49e61448189b4a159edc2f1ef385b190104b0b7c017cdbb9173bb25348561e3e，无法恢复该差异原因。保留冲突；逐文件内容证明T8/T9归档和最终workspace测试相同，且src候选ref368f59...准确匹配，不用声称的tests ID替代完整候选身份。',
              'T9完整ci.rule_check不能确认：仅在CD成功后执行git状态/差异摘要核对，未找到本轮候选内容重新review；review-T9状态unknown、交付finished_at保持null，不能用turn结束或平台成功补齐。',
              '需求分析、review交错过程及T9同一Bash内的两个pytest/compileall子命令，无法恢复所有分阶段精确起止。已知工具范围仅作证据，缺失业务时间null，不用整轮耗时倒填。',
              'AB/CD显式sleep只有成对工具/命令执行包装事件，没有sleep内部独立起止测量；请求300秒不能当精确实际时长。输出实际执行完成和可证工具范围上界，sleep起止和下界null。',
              '除候选compile直接get返回真实起止外，平台时间根据运行时第一业务阶段指标与succeeded已完成elapsed_seconds计算并附原行；不以task.json的simulation预设终态或预计结束独立证明完成，没有收集时查询平台。',
              'Completion门禁启用和完整覆盖未知；空事件列表不代表确认0次拦截。',
              '新增回归实际执行由本轮真实pytest成功数量、实际新增函数和独立-vv发现/执行证据结合确认；独立探针、文档与副本pytest不补记为运行时CI或成本。'
          ]}
Path(inp['output_file']).write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('wrote', inp['output_file'])
print('counts', len(messages), len(deliveries), len(attempts), len(requirements), len(usage), [(w['stage'], len(w['waits'])) for w in wait_traces])
print('summary', output['summary']['wall_time_seconds'], platform_wait, total, usage_complete)
