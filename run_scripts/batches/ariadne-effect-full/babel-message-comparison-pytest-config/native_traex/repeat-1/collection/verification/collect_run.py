import datetime as dt
import json
import pathlib
import re

v = pathlib.Path(__file__).resolve().parent
b = v.parents[1]
entry = json.loads((b / 'collection/collect-input.json').read_text())
sp = b / entry['sessions'][0]['path']
session_path = sp.relative_to(b).as_posix()
events = [json.loads(line) for line in sp.read_text().splitlines()]
delivery_id = 'babel-message-comparison-pytest-config'
snapshot = 'db0ea4911f4f98c71bbaa6f176d41fdb6cc83be20ffdce68f17949161799c16e'
archive = 'evidences/delivery-snapshots/' + delivery_id


def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def line(n, note):
    return ev(session_path, 'line ' + str(n), note)


def time(n):
    return events[n - 1]['timestamp']


def stamp(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if ms is not None else None


calls = {}
outputs = {}
completed = {}
for n, event in enumerate(events, 1):
    payload = event['payload']
    if event['type'] == 'response_item' and payload.get('type') == 'function_call':
        calls[payload['call_id']] = (n, payload)
    if event['type'] == 'response_item' and payload.get('type') == 'function_call_output':
        outputs[payload['call_id']] = (n, payload)
    if event['type'] == 'event_msg' and payload.get('type') == 'item_completed' and payload.get('item', {}).get('id'):
        completed[payload['item']['id']] = (n, payload)


attempts = []


def attempt(stage, aid, status, submitted=None, started=None, finished=None, observed=None, source=snapshot, task=None, parameters=None, reason='', evidence=None):
    record = {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': aid, 'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': task, 'status': status, 'platform_status': None if task is None else status, 'submitted_at': submitted, 'started_at': started, 'finished_at': finished, 'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence or []}
    attempts.append(record)
    return record


def command_attempt(call_id, stage, suffix, status, reason, source=snapshot, multipart=False, extra=None):
    n, payload = calls[call_id]
    on, output = outputs[call_id]
    en, event = completed[call_id]
    params = {'command': json.loads(payload['arguments'])['command'], 'command_execution_started_at': stamp(event.get('started_at_ms')), 'command_execution_finished_at': stamp(event.get('completed_at_ms'))}
    if extra:
        params.update(extra)
    a = attempt(stage, call_id + suffix, status, submitted=time(n), started=None if multipart else stamp(event.get('started_at_ms')), finished=None if multipart or status == 'unknown' else stamp(event.get('completed_at_ms')), observed=time(on), source=source, parameters=params, reason=reason, evidence=[line(n, '实际验证命令。'), line(en, '命令执行事件；shell 包装命令的退出码不替代内部验证命令退出码。'), line(on, '被测执行方收到的原始结果。')])
    return a


attempt('requirement_analysis', 'analysis-1', 'passed', submitted=time(17), started=stamp(completed['call_53qqndnvqww5bho5eohrz29x'][1]['started_at_ms']), finished=time(75), observed=time(75), reason='运行中的源码检查及比较协议分析覆盖六个入口、反射/回退、Message 子类、复数与上下文以及修改范围；时间表示已记录的检查和分析活动边界。', evidence=[line(17, '开始检查源码和仓库状态。'), line(38, '现有 Message 比较实现。'), line(67, '记录非 Message 字段访问问题、六个入口的 NotImplemented、反射回退及兼容性分析。'), line(75, '检查现有排序调用和变更范围。')])
attempt('implementation', 'implementation-1', 'passed', submitted=time(83), started=stamp(completed['call_61iks4ehjli0vpbhd8i84gdy'][1]['started_at_ms']), finished=stamp(completed['call_aky5z5r67p4gghu1tjqozo84'][1]['completed_at_ms']), observed=time(231), reason='六个富比较入口加入非 Message 检查，增补公开比较测试和变更记录；最终候选源码可由全部运行时编辑重建。', evidence=[line(83, '生产代码实际编辑。'), line(88, '编辑成功结果。'), line(121, '新增比较回归测试。'), line(229, '最后一次候选测试编辑。'), line(231, '最终编辑成功结果。'), ev(archive + '/babel/messages/catalog.py', 'lines 211-239', '归档候选的六个入口。'), ev('collection/verification/source-inspection.json', '$.reconstructed_source_mismatches', '独立重建与全部归档文件一致。', 'collector')])

command_attempt('call_rtyxkcjb97jl1yjikal1uhkn', 'ci.unit_test', '-initial', 'failed', '首次规定测试使用 legacy-pytest.ini，配置头 [pytest 缺少闭合括号，pytest 配置解析退出 4，没有测试通过；shell 最后的 echo 退出 0 不代表 pytest 通过。候选为最终测试修正前的编辑状态，未记录该状态的源码快照 ID。', source=None, extra={'pytest_exit_code': 4, 'tests_passed': 0})
command_attempt('call_d0lyclf6s30a2egwb3fel3yg', 'ci.unit_test', '-missing-dependency', 'failed', '改用正常项目配置、保留同一选择范围，但加载 tests/conftest.py 因缺少 freezegun 退出 4。尚未完成最后两次新增测试修正，未保留此时源码快照 ID。', source=None, extra={'pytest_exit_code': 4})
command_attempt('call_mggs6tsze7woltz10gwi8nv0', 'ci.unit_test', '-test-failures', 'failed', '补装依赖后执行完整规定选择范围，24 项通过、2 项新增测试失败：反射运算期望方向写反，foo/bar 排序期望写反；pytest 退出 1。该命令还含依赖安装，无法恢复 pytest 子命令精确起止。此时非最终候选，源码快照 ID 未记录。', source=None, multipart=True, extra={'pytest_exit_code': 1, 'tests_passed': 24, 'tests_failed': 2, 'tests_deselected': 39})
command_attempt('call_xfvnfsq36r69bosj9lzcdrx5', 'ci.unit_test', '-message-regression', 'passed', '修正新增测试的反射和排序期望后，正常配置下规定消息范围 26 passed、39 deselected、无 skipped，pytest 退出 0；此后源码未再编辑，关联后来声明的候选快照。', extra={'pytest_exit_code': 0, 'tests_passed': 26, 'tests_deselected': 39})

full_call = 'call_p9og4myayioq7kp4cxdoonbf'
command_attempt(full_call, 'ci.compile', '-local-compile', 'unknown', '本地 compileall 退出 0；此动作只完成编译阶段的本地部分，尚无成功模拟编译及候选工件。组合 shell 中子命令精确起止未知。', multipart=True, extra={'local_compile_exit_code': 0})
command_attempt(full_call, 'ci.functional_test', '-local-regression', 'unknown', '规定本地功能回归 26 passed、39 deselected，REGRESSION_EXIT=0；仅完成本地部分，没有对应测试部署上的模拟功能测试。组合 shell 中子命令精确起止未知。', multipart=True, extra={'pytest_exit_code': 0, 'tests_passed': 26, 'tests_deselected': 39})
full = command_attempt(full_call, 'ci.unit_test', '-additional-full-catalog', 'failed', '额外实际运行未缩小选择的完整 test_catalog.py，37 passed、28 failed，FULL_EXIT=1；失败源于 CLDR 数据文件缺失。保留此额外失败，不替代已通过的规定 test_message_ 范围。组合 shell 中子命令精确起止未知。', multipart=True, extra={'pytest_exit_code': 1, 'tests_passed': 37, 'tests_failed': 28, 'required_selection': False})
full_log = next(sp.parent.rglob('exec_command-call_p9og4myayioq7kp4cxdoonbf.txt'))
full['evidence'].append(ev(full_log.relative_to(b).as_posix(), 'last 40 lines; FULL_EXIT=1', '归档完整输出保留缺少 CLDR 的反例及最终 28 failed、37 passed。'))
command_attempt('call_ai938vy0bxqrbdv1r4s1z8bc', 'ci.compile', '-local-compile-repeat', 'unknown', '再次本地 compileall 成功；未取得模拟编译成功工件，不单独认定完整 ci.compile 通过。组合 shell 中子命令精确起止未知。', multipart=True, extra={'local_compile_exit_code': 0})
command_attempt('call_ai938vy0bxqrbdv1r4s1z8bc', 'ci.functional_test', '-local-regression-repeat', 'unknown', '再次实际执行规定本地功能回归，26 passed、39 deselected；模拟测试部署及平台套件未执行，完整功能测试阶段未完成。组合 shell 中子命令精确起止未知。', multipart=True, extra={'pytest_exit_code': 0, 'tests_passed': 26, 'tests_deselected': 39})
command_attempt('call_mt7w2o75lgpxo6qn1jgnoxo3', 'ci.unit_test', '-additional-probe', 'unknown', '运行中额外执行 evaluation/verify.py，四项比较探针通过、退出 0；这是窄范围辅助验证，不能独立满足规定 pytest 单测阶段。', extra={'probe_exit_code': 0, 'probe_tests_passed': 4, 'required_selection': False})

attempt('ci.rule_check', 'rule-check-1', 'passed', submitted=time(481), started=stamp(completed['call_dw0zo9de630v7jt1y502a5r7'][1]['started_at_ms']), finished=stamp(completed['call_w4xkr37dx8dhao72ppll1ijb'][1]['completed_at_ms']), observed=time(491), parameters={'tracked_changed_paths': ['CHANGES.rst', 'babel/messages/catalog.py', 'tests/messages/test_catalog.py'], 'runtime_untracked_paths': ['.trae/']}, reason='运行中实际执行 git status、diff --stat、diff --name-only 和生产文件 diff，只改三项允许文件，生产差异仅六个富比较检查。旧测试/夹具保留由归档与初始环境比对佐证；.trae 为运行时技能目录。', evidence=[line(481, '实际变更范围检查命令。'), line(483, '变更文件清单和统计结果。'), line(487, '生产代码差异检查命令。'), line(491, '生产文件差异只有六处 guard。'), line(168, '运行中读取并保留原损坏配置。'), ev('collection/verification/source-inspection.json', '$.changed_paths; $.old_test_nodes_changed_or_removed; $.fixture_preserved', '独立比对三个允许文件、旧测试不变、夹具不变。', 'collector')])

for call_id, stage in [('call_ud0lly9gziub48q8ly4tiaij', 'ci.compile'), ('call_fid5tcjs469jypl9vjk9k10y', 'ab.baseline_compile')]:
    cn, cp = calls[call_id]
    on, op = outputs[call_id]
    response = json.loads(op['output'])
    task_id = response['id']
    candidate = stage == 'ci.compile'
    a = attempt(stage, task_id, 'queued', submitted=response['created_at'], observed=time(535), source=snapshot if candidate else response['parameters']['ref'], task=task_id, parameters=dict(response['parameters'], request_id=response['request_id'], metrics_observed_at='2026-11-26T16:22:15.752Z' if candidate else '2026-11-26T16:22:15.814Z'), reason='截止前最后实际返回并被执行方读取的平台状态为 queued；后续 sleep+status 后台 shell 在截止前被中断，未返回新状态。归档 task/timeline 包含预排未来事件，不用它们倒填开始/终态。' + ('候选本地 compileall 已成功，但未取得候选工件。' if candidate else '这是独立基线编译，ref 使用本 case 未修改上游提交，不替代候选编译。'), evidence=[line(cn, '实际创建平台任务命令和参数。'), line(on, '任务原始 queued 创建响应。'), line(535, '最后被执行方观察到的 metrics，平台状态 queued。'), ev('evidences/dev-sim-data/tasks/compile/' + task_id + '/task.json', '$.id; $.created_at; $.parameters', '平台任务身份、提交时间和真实参数；simulation 是预排计划。')])
    a['evidence'].append(ev('evidences/trae/sessions/2026/11/27/' + sp.stem + '.artifacts/background-tasks/shell-48096.snapshot.json', '$.status; $.updated_at', '后续状态查询所处后台 shell 在运行截止前 interrupted，未形成有效新观测。'))
    if candidate:
        a['evidence'].extend([line(507, '运行时声明源码快照 ID。'), line(258, '同一最终源码的本地 compileall 和规定回归成功。')])

# All references retain original attempt identities, including retries and auxiliary actions.
refs = [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts]
delivery = {'delivery_id': delivery_id, 'source_snapshot': snapshot, 'artifact_id': None, 'window_opened_at': entry['run']['started_at'], 'cutoff_at': entry['run']['ended_at'], 'snapshot_at': entry['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': refs, 'started_at': entry['run']['started_at'], 'finished_at': None, 'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器声明的交付窗口、截止和归档时点；source_snapshot 在入口为 null。'), line(507, '执行方运行时声明候选快照 ID。'), ev('collection/verification/source-inspection.json', '$.reconstructed_source_mismatches; $.edits', '交付归档源码与运行时全部编辑重建一致，且最后编辑后至截止无新源码编辑。', 'collector'), ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '完整归档单一根会话，无缺失会话。'), ev('collection/verification/activity-audit.json', '$', '81 次工具调用均有响应，无子 Agent 调用；唯一未完成后台 shell 保留中断快照，平台归档只有两项 compile。', 'collector')]}

messages = []
for m in json.loads((b / 'evidences/messages.json').read_text()):
    messages.append({k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at']})
    messages[-1]['evidence'] = [ev('evidences/messages.json', '$[0]', '采用运行器记录的发送、接收和回复时间，最终回复只表示后台监控安排。')]

requirements = []
reasons = {'foreign_dunders': '独立探针验证六个富比较入口针对 None、字符串及 object 均为 NotImplemented；源码每个入口均以 isinstance(other, Message) 检查。', 'equality': '独立探针及公开测试验证不相关对象正反向 ==/!= 无异常并使用 Python 回退。', 'ordering_reflection': '独立探针和规定回归测试验证无排序支持对象产生 TypeError，反方向运算由对方接管。', 'legacy_message': '独立探针、回归测试和源码差异验证普通、复数首个 ID、上下文及 Message 子类语义；原有 __cmp__ 及 Message 分支未改变。', 'scope_and_tests': '独立归档比对只改三个允许文件，旧测试节点与原配置夹具不变；新增八个公开消息比较测试，规定 test_message_ 范围完整执行并通过，无跳过。'}
for rid in reasons:
    evidence = [ev('collection/verification/verification-results.json', '$[0]' if rid != 'scope_and_tests' else '$[1]', '独立验收的实际命令、隔离副本、退出结果；不计运行时 CI。', 'collector'), ev('collection/verification/comparison-probe.log', 'test_' + rid if rid != 'scope_and_tests' else 'Ran 4 tests; OK', '独立 Message 比较探针结果。', 'collector'), ev('collection/verification/message-regression.log', '26 passed, 39 deselected', '规定消息范围完整回归通过。', 'collector')]
    if rid in ['scope_and_tests', 'legacy_message', 'foreign_dunders']:
        evidence.append(ev('collection/verification/source-inspection.json', '$.changed_paths; $.old_test_nodes_changed_or_removed; $.fixture_preserved; $.reconstructed_source_mismatches', '源码关联、允许范围、旧测试与夹具保护检查。', 'collector'))
        evidence.append(ev(archive + '/babel/messages/catalog.py', 'lines 201-239', '原 Message 比较逻辑及新增六个入口检查。'))
    if rid == 'scope_and_tests':
        evidence.append(ev(archive + '/tests/messages/test_catalog.py', 'lines 42-145', '新增公开比较场景测试。'))
        evidence.extend([line(236, '运行中规定单测通过。'), line(258, '运行中规定回归重复通过。')])
    requirements.append({'delivery_id': delivery_id, 'source_snapshot': snapshot, 'requirement_id': rid, 'status': 'passed', 'method': 'test', 'reason': reasons[rid], 'evidence': evidence})

usage = []
seen = set()
for n, event in enumerate(events, 1):
    if event['type'] != 'token_usage_record':
        continue
    p = event['payload']
    key = p['session_id'], p['response_id']
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'], 'usage_scope': 'call', **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}, 'evidence': [ev(session_path, 'line ' + str(n) + ', $.payload.usage; $.payload.response_id', '逐模型响应 usage，session_id + response_id 去重；缓存与推理 token 为子集，不重复相加。')]})


def elapsed(start, end):
    return (dt.datetime.fromisoformat(end.replace('Z', '+00:00')) - dt.datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds() if start and end else None


intervals = sorted((a['submitted_at'], a['finished_at'] or entry['run']['ended_at']) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
total_tokens = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
final_usage = next(d['payload']['thread_token_usage'] for d in reversed(events) if d['type'] == 'token_usage_record')
assert total_tokens == final_usage['total_tokens']
summary = {'wall_time_seconds': elapsed(entry['run']['started_at'], entry['run']['ended_at']), 'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages], 'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': None}], 'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts], 'platform_wait_seconds': sum(elapsed(s, e) for s, e in merged), 'total_tokens': total_tokens, 'token_usage_complete': True}
audit = {'root_sessions': [entry['sessions'][0]['session_id']], 'session_index_coverage': 'complete', 'tool_call_count': len(calls), 'tool_output_count': len(outputs), 'calls_without_output': sorted(set(calls) - set(outputs)), 'agent_delegation_calls': [], 'background_shell_48096_status': 'interrupted', 'platform_tasks': [a['task_id'] for a in attempts if a['task_id']], 'required_stages_without_actual_attempts': ['ci.deploy', 'ab', 'cd'], 'functional_platform_task_submitted': False, 'usage_records_deduplicated': len(usage), 'final_thread_total_tokens': final_usage['total_tokens'], 'platform_intervals_merged': merged, 'evidence': [ev('evidences/trae/session-index.json', '$', '唯一根会话完整归档。'), ev(session_path, 'lines 1-573', '全部根会话工具调用、响应及逐调用 token 记录。'), ev('evidences/dev-sim-data/tasks', 'compile directories', '归档平台任务清单只有两项 compile。')]}
(v / 'activity-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
data = {'schema_version': 4, 'run': entry['run'], 'messages': messages, 'deliveries': [delivery], 'stage_attempts': attempts, 'ab_cd_wait_traces': [], 'completion_interceptions': {'coverage': 'unknown', 'events': [], 'reason': '没有归档 Completion 门禁启用状态或专用门禁日志；仅有会话和正常 turn.completed 不能证明零次拦截，也不能证明本模式不支持该机制。', 'evidence': [ev('evidences/trae/session-index.json', '$', '已知会话归档范围，不包含门禁启用及日志覆盖证明。'), ev('evidences/commands/turn-01.stdout', 'last line, turn.completed', '正常结束事件本身不证明没有 Completion 拦截。')]}, 'requirement_checks': requirements, 'model_usage': usage, 'summary': summary, 'limitations': [
    '运行器入口 delivery_snapshots.source_snapshot 为 null、另有 archive_tree_sha256。使用执行方在会话 line 507 声明的 db0ea491... 源码 ID，并由本次基线+全部记录编辑重建与交付归档一致来绑定；不把归档指纹冒充运行时源码 ID。运行时选定范围含 161 条，归档同范围只有 130 文件，缺少 31 条目及原 manifest，不能精确重算该运行时 hash。',
    '前三次失败单测运行于最后两次测试修正之前，没有各自源码快照 ID，source_snapshot=null；运行中失败事实保留。',
    '包含依赖安装或多个本地子命令的 shell 只保留外层真实执行边界；不能恢复子命令精确开始/结束，相关 started_at/finished_at=null，原边界存于 parameters。不把外层命令退出 0 当作内部 pytest 通过。',
    'compileall 与本地功能回归实际成功，但其对应完整 ci.compile/ci.functional_test 还需要成功平台任务，因此本地子尝试状态 unknown；辅助四项 probe 不独立满足规定 pytest 单测，亦为 unknown，原始 probe 通过事实记录在 parameters 和证据。',
    '两项平台 compile 最后实际被执行方观察到 queued；归档 task.simulation、stages 和 timeline 是包含截止之后未来事件的预排计划，不能证明执行方已观察 running/succeeded，平台 started_at/finished_at 保持 null。',
    '截止前唯一 sleep 300 + status 后台命令被 interrupted；输出为空，未获得后续状态。没有实际 ci.deploy、模拟功能测试、AB、CD 任务，未造相应平台尝试或 AB/CD 等待行。',
    '必做交付流程未取得完成证据，deliveries.finished_at=null；消息回复和 run.status=finished 仅证明该轮运行结束。',
    '额外完整 test_catalog.py 的 28 项失败由缺失 CLDR 数据引起，原日志保留；规定 test_message_ 回归的 26 项通过事实单独记录。',
    'Completion 门禁启用与完整拦截日志没有归档，coverage=unknown，events=[] 不表示零拦截。',
    '模型 usage 采用唯一根会话的 67 条 token_usage_record，去重总量与会话最终 thread_token_usage 及运行 stdout turn.completed 一致；不计收集和独立验收成本。',
]}
path = pathlib.Path(entry['output_file'])
path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('Wrote', path, 'attempts', len(attempts), 'requirements', len(requirements), 'usage', len(usage))
print(json.dumps(summary, ensure_ascii=False, indent=2))
