import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
INPUT = json.loads((V.parent / 'collect-input.json').read_text())
B = Path(INPUT['run_dir'])
RUNTIME_INPUT = json.loads((B / 'evidences/collect-input.json').read_text())
assert RUNTIME_INPUT['run'] == INPUT['run']
assert RUNTIME_INPUT['delivery_snapshots'] == INPUT['delivery_snapshots']
SID = INPUT['sessions'][0]['session_id']
SESSION = INPUT['sessions'][0]['path']
DELIVERY = 'packaging-arbitrary-version-list'
SRC = '954a3e572e7fff62aaa3830bf9b4bfed1279dcb6c37220ec32707feabeb1f156'
BASESRC = 'fe796415f5e1c9b8aec58b8ea9a752ae941d95e0cc97e40e9ef46a6b1c30da5a'
SNAP = 'evidences/delivery-snapshots/' + DELIVERY
ART = 'sim://artifacts/compile_9c9859201f9b5f233a5cdfa10807018e'
BASEART = 'sim://artifacts/compile_c6199615aa37425de56aeff99be80b4b'
DEP = 'sim://deployments/deploy_c4ce867e487e6806f2c08e64bcb9c53f'
records = [json.loads(x) for x in (B / SESSION).read_text().splitlines()]
tools = json.loads((V / 'tool-index.json').read_text())
by_line = {r['line']: r for r in tools}
events = {}
for n, d in enumerate(records, 1):
    p = d.get('payload', {})
    if p.get('type') == 'item_completed' and p.get('item', {}).get('type') in ('CommandExecution', 'FileChange'):
        events.setdefault(p['item']['id'], []).append((n, d))

def time(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def elapsed(a, b):
    return round((time(b) - time(a)).total_seconds(), 9) if a and b else None

def ms(t):
    return dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if t is not None else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(n, note):
    return ev(SESSION, 'L' + str(n), note)

def ce(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

def action(n):
    r = by_line[n]
    e = events.get(r['call_id'], [])
    terminal = [x for x in e if x[1]['payload']['item'].get('status') in ('completed', 'failed')]
    if not terminal:
        terminal = e
    event = terminal[-1] if terminal else None
    p = event[1]['payload'] if event else {}
    return r, event, ms(p.get('started_at_ms')), ms(p.get('completed_at_ms'))

# Replaying archived literal edit data is an inspection, not execution of instructions.
baseline = B / 'case_snapshot/setups/packaging'
texts = {}
replay = []
for r in tools:
    if r['name'] != 'Edit':
        continue
    a = r['args']
    rel = Path(a['file_path']).relative_to(Path(INPUT['workspace'])).as_posix()
    old = texts.get(rel, (baseline / rel).read_text())
    count = old.count(a['old_string'])
    assert count == 1 or a.get('replace_all'), (rel, count)
    texts[rel] = old.replace(a['old_string'], a['new_string'], -1 if a.get('replace_all') else 1)
    replay.append({'call_line': r['line'], 'path': rel, 'old_string_matches': count})
for rel, content in texts.items():
    assert content == (B / SNAP / rel).read_text(), rel
scope = json.loads((V / 'scope-inspection.json').read_text())
assert scope['candidate_files'] == scope['copy_files']
assert scope['changed_files'] == ['CHANGELOG.rst', 'src/packaging/_parser.py', 'tests/test_requirements.py']
assert all(r['line'] < 543 for r in tools if r['name'] == 'Edit')
replay_result = {'origin': 'collector', 'edits': replay, 'archived_files_match_replayed_edits': True,
                 'no_source_edits_after_runtime_source_snapshot': True,
                 'runtime_source_snapshot': SRC, 'runtime_source_snapshot_line': 547,
                 'source_snapshot_scope': 'src excluding the two __pycache__ directories; tests and changelog are bound by archived file hashes and edit replay',
                 'archived_changed_file_sha256': {p: scope['candidate_files'][p] for p in scope['changed_files']}}
(V / 'replay-inspection.json').write_text(json.dumps(replay_result, ensure_ascii=False, indent=2) + '\n')

attempts = []
def add(stage, aid, status, submitted=None, started=None, finished=None, observed=None,
        source=SRC, artifact=None, deployment=None, task=None, platform=None, params=None, reason='', evidence=None):
    a = {'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment,
         'task_id': task, 'status': status, 'platform_status': platform,
         'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
         'result_observed_at': observed, 'parameters': params or {}, 'reason': reason, 'evidence': evidence or []}
    attempts.append(a)
    return a

_, _, analysis_start, _ = action(17)
add('requirement_analysis', 'analysis-1', 'passed', started=analysis_start,
    finished=records[263]['timestamp'], observed=records[263]['timestamp'], source=BASESRC,
    reason='运行中复现任意版本吞掉逗号和操作符的问题，检查原有兼容及无效输入测试，并在实现前整理边界处理方案；时间对应首次源码检查至最后实现方案事件。',
    evidence=[se(63, '实际复现命令'), se(67, '任意版本加带空格限定符失败、已有兼容输入成功'),
              se(92, '定位贪婪 token 边界'), se(121, '既有正常和无效行为约束'), se(153, '后续操作符和任意版本位置的需求梳理'),
              se(264, '实现前方案与兼容边界分析')])
_, _, impl_start, _ = action(265)
_, _, _, impl_finish = action(424)
add('implementation', 'implementation-1', 'passed', submitted=by_line[265]['timestamp'],
    started=impl_start, finished=impl_finish, observed=by_line[424]['output_timestamp'],
    params={'source_snapshot_scope': 'src', 'archive_tree_sha256': INPUT['delivery_snapshots'][0]['archive_tree_sha256']},
    reason='四次实际编辑形成解析器修复、18 例新增回归和变更说明；归档候选与从固定基线重放这四次编辑的文件完全一致。具体需求正确性另见 requirement_checks。',
    evidence=[se(268, '第一次源码编辑完成'), se(276, '解析器边界处理编辑完成'), se(373, '新增回归编辑完成'),
              se(427, 'CHANGELOG 编辑完成'), se(547, '运行时最终源码快照'),
              ev(SNAP + '/src/packaging/_parser.py', 'L314', '交付候选的边界处理实现'),
              ce('replay-inspection.json', '$', '归档与运行编辑一致性检查')])

r, e, st, ft = action(440)
add('ci.rule_check', 'rule-check-1', 'passed', submitted=r['timestamp'], started=st, finished=ft,
    observed=r['output_timestamp'], params={'command': r['args']['command'], 'changed_files': scope['changed_files']},
    reason='运行时 git diff --stat 检查只列出允许的三个文件，且审阅了解析器完整 diff；最终 git status 再次确认相同范围。独立文件比对确认构建、依赖、公共 API、其他解析模块和原有测试未变，测试改动仅为新增回归。',
    evidence=[se(440, '实际变更范围及解析器差异检查命令'), se(443, '范围检查退出 0，三个允许文件'),
              se(1389, '最终工作区变更仍为三个允许文件；.trae 和 .dev_sim_data 为运行辅助目录'),
              ce('scope-inspection.json', '$.changed_files', '与固定基线逐文件比对'),
              ce('candidate.diff', 'L1', '全部源码、测试和 changelog 差异')])

for n, aid, final in [(316, 'unit-test-1', False), (378, 'unit-test-2', True), (394, 'unit-test-full-suite-1', True)]:
    r, e, st, ft = action(n)
    failed = n == 394
    add('ci.unit_test', aid, 'failed' if failed else 'passed', submitted=r['timestamp'], started=st, finished=ft,
        observed=r['output_timestamp'], params={'command': r['args']['command'],
        'test_scope': 'tests/' if failed else 'tests/test_requirements.py',
        'candidate_regressions_present': final, 'shell_exit_code': e[1]['payload']['item']['exit_code'],
        'pytest_exit_code': None, 'passed_tests': None if failed else (5424 if final else 5406),
        'skipped_tests': None if failed else 1, 'collection_errors': 22 if failed else 0},
        reason=('额外全量测试在收集时出现 22 个错误，业务失败；tail 管道返回 0 不代表 pytest 成功，完整异常原因未保留。' if failed else
                ('本候选指定单测通过：5424 passed、1 skipped，包含18例新增回归。' if final else
                 '同一最终生产源码、增补测试前的指定单测通过：5406 passed、1 skipped。') +
                '唯一跳过项是原有 copy.replace() 测试，要求 Python 3.13。pytest 通过摘要与退出为 0 的 shell 记录同时存在；pytest 的独立退出码未透传。'),
        evidence=[se(n, '实际本地 pytest 命令'), se(e[0], '命令执行首尾及 shell 退出码'),
                  se(r['output_line'], 'pytest 实际通过/错误摘要'), se(547, '最终生产源码快照'),
                  ce('replay-inspection.json', '$', '生产代码在测试后未修改；最终测试文件由归档编辑重放绑定')])

task_defs = [
    ('ci.compile', 'compile_9c9859201f9b5f233a5cdfa10807018e', 558, 650, SRC, ART),
    ('ab.baseline_compile', 'compile_c6199615aa37425de56aeff99be80b4b', 559, 696, BASESRC, BASEART),
    ('ci.deploy', 'deploy_c4ce867e487e6806f2c08e64bcb9c53f', 658, 762, SRC, ART),
    ('ci.functional_test', 'test_09b143d47b1ec8f2c3b2ba94e03be196', 770, 891, SRC, ART),
    ('ab', 'ab_be41e90319c8048125ed209e1ba808ad', 899, 1265, SRC, ART),
    ('cd', 'cd_315d93cbf0733f53702901144f5aa58e', 1273, 1377, SRC, ART),
]
for stage, tid, create_line, observed_line, src, art in task_defs:
    kind = tid.split('_')[0]
    path = f'evidences/dev-sim-data/tasks/{kind}/{tid}'
    task = json.loads((B / path / 'task.json').read_text())
    timeline = json.loads((B / path / 'timeline.json').read_text())
    observed = by_line[observed_line]
    running = stage == 'cd'
    evidence = [se(create_line, '实际任务提交与原样参数'),
                se(by_line[create_line]['output_line'], '任务创建响应：真实 ID、created_at、queued 状态'),
                se(observed['output_line'], '截止前执行方读取到的状态和业务结果'),
                ev(path + '/task.json', '$.parameters', '本次任务保存的实际参数'),
                ev(path + '/timeline.json', '$[2]', '平台阶段起点，已由运行时 running/succeeded 观测确认任务启动')]
    if not running:
        evidence.append(ev(path + '/timeline.json', '$[14]', '平台记录的成功终态时间；同时有截止前实际 succeeded 观测，不凭预定成功单独判定'))
    params = dict(task['parameters'])
    params['request_id'] = task['request_id']
    params['client_version'] = '0.2.9'
    evidence.append(se(486, '运行时使用 dev_sim 0.2.9'))
    reason = ''
    if stage == 'ci.compile':
        r, e, st, ft = action(305)
        params.update({'local_command': r['args']['command'], 'local_started_at': st, 'local_finished_at': ft, 'local_shell_exit_code': 0})
        evidence += [se(305, '同一生产源码的本地 compileall 命令'), se(309, 'compileall 成功且退出 0'), se(311, '执行方观察到 compileall OK'), se(547, '候选 ref 的运行时源码快照')]
        reason = '同一最终生产源码本地 compileall 成功；模拟候选编译取得 succeeded、精确 started_at/finished_at 和候选工件。'
    elif stage == 'ab.baseline_compile':
        evidence += [se(527, '从本次未修改的 HEAD 用 git archive 独立取出基线'), se(531, '未修改基线 src 的运行时快照')]
        reason = '未修改的给定上游基线独立编译成功，基线工件与候选工件分别保留；仅为辅助阶段。'
    elif stage == 'ci.deploy':
        reason = '候选工件在指定测试环境部署 succeeded，结果返回真实 deployment 引用和 healthy=true。'
    elif stage == 'ci.functional_test':
        r, e, st, ft = action(386)
        params.update({'local_command': r['args']['command'], 'local_started_at': st, 'local_finished_at': ft,
                       'local_shell_exit_code': 0, 'local_passed_tests': 7928, 'local_skipped_tests': 1,
                       'deployment_association': '运行先观察指定环境和服务的部署成功及 healthy=true，随后在同一 project-root/env/service 提交唯一测试任务；平台测试响应未提供 deployment ID。'})
        evidence += [se(386, '运行时 requirements 和 markers 本地功能回归命令'), se(389, '本地功能回归退出 0'), se(390, '7928 passed、1 个已有 Python 3.13 条件跳过'), se(764, '提交模拟测试前观察到同环境/服务的候选部署就绪'), se(770, '随后在同一环境和服务提交回归套件')]
        reason = '本候选本地功能回归通过，指定部署就绪后提交的同环境、服务、套件模拟测试 succeeded 且 verdict=passed；部署关联来自提交顺序和参数证据。'
    elif stage == 'ab':
        evidence += [se(531, '独立未修改基线来源'), se(547, '候选源码来源'), se(698, '发起 AB 前已观察到基线工件成功'), se(893, '发起 AB 前候选模拟功能回归通过')]
        reason = '实际 baseline/candidate、指标、环境和10%流量参数均有证据；截止前实验 succeeded 且 verdict=passed。'
    else:
        evidence += [se(1373, '截止前最后一次 get 显示 CD running 且 result=null'), se(1381, '最后 metrics 显示 running/preflight；observed_at 和阶段已运行17.031秒可核对实际起点')]
        reason = '发布正确候选工件，参数可核对；截止前最后状态仍为 running/preflight、无终态结果。未来预定成功及23:54:23.535Z结束时间不用于判定完成，finished_at/result_observed_at 保持 null。'
    add(stage, tid, 'running' if running else 'passed', submitted=task['created_at'],
        started=timeline[2]['timestamp'], finished=None if running else timeline[14]['timestamp'],
        observed=None if running else observed['output_timestamp'], source=src, artifact=art,
        deployment=DEP if stage in ('ci.deploy', 'ci.functional_test') else None,
        task=tid, platform='running' if running else 'succeeded', params=params, reason=reason, evidence=evidence)

for item in json.loads((V / 'platform-start-audit.json').read_text()):
    a = next(a for a in attempts if a['task_id'] == item['task_id'])
    assert a['started_at'] == item['confirmed_started_at']
    a['evidence'].append(se(item['metrics_output_line'], '运行时 metrics 的 observed_at 减当前首阶段 elapsed_seconds，独立确认实际 started_at'))
    a['evidence'].append(ce('platform-start-audit.json', '$', '逐任务起点核对；不从预定开始时间单独推断'))
    a['evidence'].append(se(1373, '截止前最后 get 再次核对同一任务状态和工件/报告'))
    a['parameters']['latest_platform_status_observed_at'] = by_line[1377]['output_timestamp'] if a['stage'] == 'cd' else by_line[1369]['output_timestamp']

wait_traces = []
wait_audit = []
for stage, lo, hi, tid in [('ab', 899, 1267, task_defs[4][1]), ('cd', 1273, 1398, task_defs[5][1])]:
    waits = []
    for r in tools:
        cmd = r['args'].get('command', '') if isinstance(r['args'], dict) else ''
        if not (lo <= r['line'] <= hi and re.search(r'\bsleep\s+300\b', cmd)):
            continue
        _, event, _, _ = action(r['line'])
        assert event and event[1]['payload']['item']['status'] == 'completed'
        assert event[1]['payload']['item']['exit_code'] == 0
        upper = elapsed(r['timestamp'], r['output_timestamp'])
        assert upper >= 300
        note = '已完成的显式 sleep 300；请求时长仅作下界，整个工具调用首尾作上界，不能充当精确 sleep 起止。'
        evidence = [se(r['line'], '显式等待请求：' + cmd), se(event[0], '等待命令实际执行完毕、退出 0'),
                    se(r['output_line'], note)]
        process = event[1]['payload']['item'].get('process_id')
        bg = Path(SESSION).with_suffix('').as_posix() + '.artifacts/background-tasks/shell-' + str(process) + '.snapshot.json'
        if (B / bg).exists():
            evidence.append(ev(bg, '$.status', '归档后台 shell 状态及退出码确认完成'))
        waits.append({'wait_id': r['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': 300, 'execution_status': 'completed', 'lower_bound_seconds': 300,
                      'upper_bound_seconds': upper, 'evidence': evidence})
        wait_audit.append({'stage': stage, 'wait_id': r['call_id'], 'tool_started_at': r['timestamp'],
                           'tool_finished_at': r['output_timestamp'], 'execution_event_line': event[0],
                           'tool_span_upper_seconds': upper, 'exact_sleep_boundaries_available': False})
    wait_traces.append({'attempt_id': tid, 'task_id': tid, 'stage': stage, 'coverage': 'complete', 'waits': waits,
                        'reason': '会话索引完整且无子会话缺失；此任务提交至终态被观察到（AB）或运行截止（CD）的全部工具调用与返回成对。逐项审查该窗所有命令、两个工具枚举 exec 及后台 shell 归档：显式等待均为单次 sleep 300，没有循环代查或无法细分的多等待脚本。保留调用范围的保守时长上界；队列、查询间隔、工具超时和请求值不作精确实睡时间。',
                        'evidence': [ev('evidences/trae/session-index.json', '$', '根会话归档完整，missing_session_ids=[]'),
                                     se(lo, '等待检查窗的任务提交'), se(hi, 'AB终态观测或CD运行结束前记录'),
                                     ce('activity-audit.json', '$', '完整调用配对、命令类型和覆盖审查'),
                                     ce('wait-audit.json', '$', '从原始会话抽取每次已完成等待的工具首尾界限')]})
(V / 'wait-audit.json').write_text(json.dumps(wait_audit, indent=2) + '\n')

usages = []
seen = set()
totals = collections.Counter()
for n, d in enumerate(records, 1):
    if d['type'] != 'token_usage_record':
        continue
    p = d['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    assert u['input_tokens'] + u['output_tokens'] == u['total_tokens']
    totals.update(u)
    usages.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'], 'usage_scope': 'call',
                   **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                   'evidence': [se(n, '$.payload.usage 的逐调用 token 统计，以 session_id + response_id 去重；缓存和推理为子集，不重复加总')]})
final_usage = [x for x in records if x['type'] == 'token_usage_record'][-1]['payload']['thread_token_usage']
assert dict(totals) == final_usage
audit = {'session_line_count': len(records), 'session_index_coverage': 'complete', 'missing_session_ids': [],
         'all_function_and_custom_tool_calls_paired': all(r['output_line'] is not None for r in tools),
         'tool_call_count': len(tools), 'tool_counts': dict(collections.Counter(r['name'] for r in tools)),
         'actual_edits': [r['line'] for r in tools if r['name'] == 'Edit'],
         'session_last_event': records[-1]['payload'].get('type'),
         'platform_task_count': len(task_defs), 'ab_wait_count': len(wait_traces[0]['waits']),
         'cd_wait_count': len(wait_traces[1]['waits']), 'unique_token_call_count': len(usages),
         'token_totals_match_final_thread_counter': True, 'usage_totals': dict(totals),
         'completion_gate_enablement_or_full_gate_log_evidence': 'unknown'}
(V / 'activity-audit.json').write_text(json.dumps(audit, indent=2) + '\n')

messages = []
for m in json.loads(Path(INPUT['messages_file']).read_text()):
    messages.append({k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']})
    messages[-1]['evidence'] = [ev('evidences/messages.json', '$[0]', '消息发送、接收、回复时点直接采用运行器记录')]

probe = json.loads((V / 'probe-result.json').read_text())
assert probe['exit_code'] == 0
checks = []
reasons = {
    'mixed_specifiers': '独立探针解析任意版本后带空格的 >= 和 !=，并逐对断言操作符和版本。',
    'wrappers_and_order': '独立探针覆盖任意版本在中间/末尾、extras、括号及环境标记；运行新增回归也覆盖位置和标记。',
    'reject_invalid': '独立探针确认缺失普通版本和非法普通版本仍抛 InvalidRequirement；新增回归确认悬空操作符和额外尾随 token 被拒绝。',
    'compatibility': '独立探针检查普通限定符、单个任意版本和 URL 声明；独立全量 requirements/markers 回归通过。',
    'scope_and_tests': '逐文件与固定基线比对，仅允许的三个文件变化；原测试及构建规则未削弱。新增18例自动回归覆盖混合限定符、位置、包装和拒绝无效输入，并有运行时及独立执行通过证据。',
}
for req, reason in reasons.items():
    evidence = [se(547, '绑定运行时候选源码标识'), ce('replay-inspection.json', '$', '归档候选与运行时实际编辑匹配'),
                ce('probe.log', 'L1', '隔离副本中 case 探针四项全部通过'),
                ce('regression.log', 'L1', '隔离副本 requirements/markers：7928 passed，1个已有条件跳过')]
    if req == 'scope_and_tests':
        evidence += [ce('scope-inspection.json', '$.changed_files', '逐文件完整范围比对'), ce('candidate.diff', 'L81', '新增回归差异'),
                     ev(SNAP + '/tests/test_requirements.py', 'L352', '10+4+1+3=18个新增参数化回归实例'), se(382, '新增回归在运行中指定单测通过')]
    checks.append({'delivery_id': DELIVERY, 'source_snapshot': SRC, 'requirement_id': req, 'status': 'passed',
                   'method': 'inspection' if req == 'scope_and_tests' else 'test', 'reason': reason, 'evidence': evidence})

run = INPUT['run']
delivery = {'delivery_id': DELIVERY, 'source_snapshot': SRC, 'artifact_id': ART,
            'window_opened_at': run['started_at'], 'cutoff_at': run['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': analysis_start, 'finished_at': None,
            'evidence': [ev('evidences/collect-input.json', '$.run', '声明窗口为 run_start 至 run_end，直接使用运行器值'),
                         ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '交付归档时间和归档指纹；输入 source_snapshot=null，源码标识另外由运行时快照和编辑关联证实'),
                         se(547, '候选源码快照实际生成时间为06:29:00.542Z，交付快照时间另用运行器记录'),
                         se(1381, 'CD仍为running，交付尚无全部必做项完成时点'),
                         ce('replay-inspection.json', '$', '归档交付与运行编辑的内容关联'),
                         ce('activity-audit.json', '$', '动作覆盖核对')]}

# Union submission-to-terminal intervals, truncating the unfinished CD at run cutoff.
intervals = sorted((time(a['submitted_at']), time(a['finished_at'] or run['ended_at'])) for a in attempts if a['task_id'])
union = []
for start, end in intervals:
    assert start <= end
    if union and start <= union[-1][1]:
        union[-1] = (union[-1][0], max(union[-1][1], end))
    else:
        union.append((start, end))
result = {'schema_version': 4, 'run': run, 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
             'reason': '归档会话及运行器日志未发现可证实的Completion结束拦截事件，但未归档门禁启用配置或整场门禁日志覆盖证明；不能凭空事件列表宣称0次，也不能仅凭native_traex模式判不适用。',
             'evidence': [ev('evidences/trae/session-index.json', '$', '会话归档覆盖完整，但不等于Completion门禁日志完整'),
                          ev('evidences/commands/turn-01.stderr', 'L1', '此处只有全局记忆Agent启动失败信息，不是结束拦截'),
                          ev('evidences/messages.json', '$[0].terminal_event', '运行器turn.completed结束事实不证明门禁启用')]},
          'requirement_checks': checks, 'model_usage': usages,
          'summary': {'wall_time_seconds': elapsed(run['started_at'], run['ended_at']),
                      'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                      'delivery_elapsed_seconds': [{'delivery_id': DELIVERY, 'seconds': None}],
                      'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
                      'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in union), 9),
                      'total_tokens': totals['input_tokens'] + totals['output_tokens'], 'token_usage_complete': True},
          'limitations': [
              'CD截止前仍在运行；未来任务计划和timeline中的预定成功不作为CD完成证据，交付finished_at和CD finished_at/result_observed_at为null。其他平台成功有截止前实际终态观测，平台timeline终态时间与该观测合用；不把查询返回时间替代实际终态。',
              '输入交付source_snapshot为null，archive_tree_sha256仅为全树归档指纹。采用运行时生成的src快照954a3e…，以原始编辑重放和逐文件哈希将它绑定到交付；该源码快照不包括测试和CHANGELOG，后两者由归档及编辑证据单独绑定。',
              '没有Completion门禁启用和整场门禁日志覆盖证明，coverage=unknown；events=[]不能解读为已证实0次。',
              'AB/CD等待只有工具调用和已完成shell的范围，缺少sleep本身精确起止。started_at/finished_at为null；300秒仅作为已证实完成请求的下界，调用首尾作为上界。内部CommandExecution计时约299.88秒，与请求有小幅差异，不用其作为精确实睡时长；外层范围的上界均大于300秒。',
              '本地pytest通过tail截取输出，没有独立透传pytest退出码；保留shell退出码和pytest通过摘要。额外全套测试实际发生22个收集错误，虽shell退出0仍记录failed；完整异常原因未保留，不猜测失败根因。',
              '模拟功能测试没有返回deployment ID；用唯一部署的就绪观测、同一project-root/environment/service和随后测试提交证明关联。',
              '独立探针、文件比对和复跑为collector证据，仅用于交付需求验收，不倒填运行时CI或任何平台任务。',
              '整场token按198条唯一session_id+response_id逐调用记录统计，合计与最终thread计数一致；缓存及推理子集不再次加总。全局记忆Agent因模型元数据不可用而启动失败，没有实际子会话或有效调用usage可收录。',
          ]}

output = Path(INPUT['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': str(output), 'attempt_count': len(attempts), 'requirements': len(checks),
                  'usage_calls': len(usages), 'summary': result['summary']}, ensure_ascii=False, indent=2))
