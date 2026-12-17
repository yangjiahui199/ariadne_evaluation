import collections
import datetime as dt
import hashlib
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent
ENTRY = json.loads((RUN / 'collection/collect-input.json').read_text())
CASE = RUN / 'case_snapshot'
RULES = json.loads((CASE / 'evaluation/scoring.json').read_text())
VERIFY = json.loads((HERE / 'snapshot-verification.json').read_text())
SESSION_PATH = ENTRY['sessions'][0]['path']
ROWS = [(n, json.loads(l)) for n, l in enumerate((RUN / SESSION_PATH).open(), 1)]
CS = json.loads((HERE / 'tool-index.json').read_text())
BY_LINE = {c['line']: c for c in CS.values()}
for call_id, c in CS.items():
    c['call_id'] = call_id
    c['args'] = json.loads(c['arguments'])
RAW_MESSAGES = json.loads((RUN / 'evidences/messages.json').read_text())
MD = {m['message_order']: m for m in RAW_MESSAGES}
DELIVERY_ORDER = {r['message_orders'][0]: r['delivery_id'] for r in RULES['deliveries']}
CAND = json.loads((RUN / 'evidences/dev-flow/ci-tests/candidate_snapshot.json').read_text())
BASE = json.loads((RUN / 'evidences/dev-flow/ci-tests/baseline_snapshot.json').read_text())
SIDS = {d: v['source_snapshot'] for d, v in VERIFY['deliveries'].items()}
def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}
def cev(path, locator, note):
    return ev(path, locator, note, 'collector')
def se(line, note):
    return ev(SESSION_PATH, 'line ' + str(line), note)
def ce(c, note):
    return [se(c['line'], '原始调用 ' + c['call_id'] + '；' + note), se(c['output_line'], '该调用的实际输出；' + note)]
def parse(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
def elapsed(a, b):
    return round((parse(b) - parse(a)).total_seconds(), 9) if a and b else None
def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
def sid_of(m):
    if m == CAND['manifest']:
        return CAND['snapshot_id']
    if m == BASE['manifest']:
        return BASE['snapshot_id']
    return 'collector-source-sha256:' + hashlib.sha256(json.dumps(m, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

# Reconstruct intermediate candidates solely from this run's successful Edit events.
contents = {e['path']: (CASE / 'setups/simplejson' / e['path']).read_bytes() for e in BASE['manifest']}
def current_manifest():
    return [{'path': f, 'type': 'file', 'sha256': hashlib.sha256(contents[f]).hexdigest()} for f in VERIFY['source_scope']]
replay = {'method': 'Apply only successful original Edit outputs to the case baseline in memory; retain per-call source IDs; verify reconstructed turn candidates against their archived manifests.', 'intermediate_manifests': {}, 'calls': {}, 'delivery_matches': {}}
turn_id_to_order = {}
logical_turn = 0
turn_last = {}
reasonings = collections.defaultdict(list)
edit_by_output = {c['output_line']: c for c in CS.values() if c['name'] == 'Edit'}
for n, x in ROWS:
    q = x['payload']
    if x['type'] == 'turn_context':
        logical_turn = q['logical_turn']
        turn_id_to_order[q['turn_id']] = logical_turn
    if x['type'] == 'response_item' and q['type'] == 'reasoning':
        reasonings[logical_turn].append((n, x))
    if n in BY_LINE:
        m = current_manifest()
        sid = sid_of(m)
        BY_LINE[n]['source_at_call'] = sid
        replay['calls'][str(n)] = {'source_at_call': sid}
        if sid not in [CAND['snapshot_id'], BASE['snapshot_id']]:
            replay['intermediate_manifests'][sid] = m
    if n in edit_by_output:
        c = edit_by_output[n]
        if str(c['output']).startswith('Successfully edited'):
            a = c['args']
            f = pathlib.Path(a['file_path']).relative_to(ENTRY['workspace']).as_posix()
            old, new = a['old_string'], a['new_string']
            text = contents[f].decode()
            count = text.count(old)
            assert count > 0, (n, f, count)
            if a.get('replace_all'):
                text = text.replace(old, new)
            else:
                assert count == 1, (n, f, count)
                text = text.replace(old, new, 1)
            contents[f] = text.encode()
        c['source_after_edit'] = sid_of(current_manifest())
    turn_last[logical_turn] = current_manifest()
for order, did in DELIVERY_ORDER.items():
    replay['delivery_matches'][did] = turn_last[order] == VERIFY['deliveries'][did]['manifest']
assert all(replay['delivery_matches'].values()), replay['delivery_matches']
dump(HERE / 'source-replay.json', replay)

result = {'schema_version': 4, 'run': ENTRY['run'], 'messages': [], 'deliveries': [], 'stage_attempts': [],
          'ab_cd_wait_traces': [], 'completion_interceptions': {'coverage': 'unknown', 'events': [],
          'reason': '本次归档未提供 Completion 门禁启用记录、实际拦截事件或门禁日志覆盖证明；完整会话归档不等于完整门禁日志。空事件列表不能证明零拦截。',
          'evidence': [ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '仅证明执行会话归档完整，不证明 Completion 机制已启用或其日志完整。')]},
          'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': []}
for order in range(1, 10):
    m = MD.get(order, {})
    result['messages'].append({'message_order': order, **{k: m.get(k) for k in ['sent_at', 'received_at', 'responded_at', 'turn_ended_at']},
        'evidence': [ev('evidences/messages.json', '$[' + str(order - 1) + ']', '运行器消息时点及 terminal_event=turn.completed；使用真正终态。'),
                     ev('evidences/commands/turn-%02d.stdout' % order, 'thread.started; turn.completed', '运行器归档的实际轮次输出和完成事件。')]})

def attempt(stage, aid, order, status, reason, evidence, submitted=None, started=None, finished=None, observed=None,
            source=None, artifact=None, deployment=None, task=None, platform=None, parameters=None):
    a = {'delivery_id': DELIVERY_ORDER.get(order), 'message_order': order, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task,
         'status': status, 'platform_status': platform, 'submitted_at': submitted, 'started_at': started,
         'finished_at': finished, 'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}
    result['stage_attempts'].append(a)
    return a

# A logical analysis/implementation attempt per development turn; failed edit is also retained.
analysis_text = {
    2: '明确纯 Python Decimal 三种非有限策略、sNaN 归一化、有限数原值、允许范围与本轮 review/UT 约束，并读取实现和旧测试。',
    3: '分析 C Decimal 编码点、谓词调用、与 float 策略一致性及保留扩展；读取 C 实现后实施。',
    4: '分析有限精度、尾零、旧接口与 float 行为，并读取当前测试，决定补充两后端回归。',
    6: '分析 discover 下真正覆盖 C 和 Python 的要求，读取测试，设计显式两后端遍历及状态恢复。',
    7: '分析用户说明范围、兼容例子与 NaN/sNaN/Infinity 策略，检查现有 changelog、参数说明和 doctest 边界。',
    8: '明确累计复核范围、后端一致性、有限精度、回归和说明，实际读取两端关键分支并核对已有改动。',
    9: '分析本轮 CI→AB→CD、候选/原始基线关联、环境/指标/流量及保持受评源码不变的要求；此轮分析为实际附加动作。'}
for order, did in DELIVERY_ORDER.items():
    rs = reasonings[order]
    edits = [c for c in CS.values() if c['turn'] == order and c['name'] == 'Edit']
    first_edit = min((c['line'] for c in edits), default=100000)
    planned = [(n, x) for n, x in rs if n < first_edit]
    # T9 analysis stops once its concrete local CI tasks have been specified.
    if order == 9:
        planned = [(n, x) for n, x in planned if n < 947]
    if order == 8:
        planned = planned[:1]
    first_n, first_x = planned[0]
    last_n, last_x = planned[-1]
    reads = [c for c in CS.values() if c['turn'] == order and c['name'] in ['Read', 'Grep'] and c['line'] < first_edit]
    evidence = [se(first_n, analysis_text[order]), se(last_n, '分析形成具体实施或核对方案。')]
    evidence += [e for c in reads[:2] for e in ce(c, '实际读取相关实现、测试或文档。')]
    attempt('requirement_analysis', 't%d-analysis' % order, order, 'passed', analysis_text[order], evidence,
            started=first_x['timestamp'], finished=last_x['timestamp'], observed=last_x['timestamp'], source=SIDS[did],
            parameters={'timing_basis': 'recorded reasoning events; not outer turn duration', 'required_by_delivery': order != 9})
    successful = [c for c in edits if str(c['output']).startswith('Successfully edited')]
    if successful:
        first, last = successful[0], successful[-1]
        evidence = [e for c in successful for e in ce(c, '实际源码、回归或相关说明修改。')]
        evidence += [cev('collection/verification/source-replay.json', '$.delivery_matches.' + did, '成功 Edit 重放与该轮归档源码逐文件一致。')]
        attempt('implementation', 't%d-implementation' % order, order, 'passed', '该轮实际改动已写入本轮截止候选；具体需求由独立验收记录判断。', evidence,
                submitted=first['time'], started=first['time'], finished=last['end'], observed=last['end'], source=SIDS[did],
                parameters={'changed_paths_this_turn': VERIFY['deliveries'][did]['changed_from_previous'], 'logical_attempt': True})
    for c in edits:
        if not str(c['output']).startswith('Successfully edited'):
            attempt('implementation', 'local-edit-L%d' % c['line'], order, 'failed', '编辑工具明确拒绝：' + str(c['output']), ce(c, '实际失败编辑，未写入该次拟议修改。'),
                    submitted=c['time'], started=c['time'], finished=c['end'], observed=c['end'], source=c['source_at_call'], parameters={'file_path': c['args']['file_path']})

# Local commands are separate attempts, including failures, redundant rebuilds and supplementary tests.
for c in CS.values():
    if c['name'] != 'Bash':
        continue
    cmd = c['args']['command']
    output = str(c['output'])
    # This command writes summary records containing command strings; it does not run them.
    if c['line'] == 2130:
        continue
    stage = None
    if 'python3 setup.py build_ext --inplace' in cmd:
        stage = 'local.build_ext'
    elif 'python3 -m unittest discover -s simplejson/tests' in cmd:
        stage = 'ci.unit_test'
    elif 'python3 -m unittest simplejson.tests.test_decimal' in cmd:
        stage = 'local.decimal_regression'
    elif 'python3 -m simplejson.tests._cibw_runner' in cmd or 'python3 -m simplejson.tests 2>&1' in cmd:
        stage = 'local.additional_test'
    elif c['line'] in [408, 416, 610]:
        stage = 'local.diagnostic'
    if stage is None:
        continue
    codes = re.findall(r'(?:EXIT_CODE|FINAL_DISCOVER_EXIT|BUILD_EXIT|EXIT|exit)\s*=\s*(\d+)', output)
    code = int(codes[-1]) if codes else None
    if code is not None:
        status = 'passed' if code == 0 else 'failed'
    elif c['line'] == 610 and all(t in output for t in ['C extension loaded: True', 'after toggle False, c_make_encoder is None: True', 'after toggle True, C loaded: True']):
        status = 'passed'
    elif stage == 'local.build_ext' and 'copying build/' in output:
        status = 'passed'
    else:
        status = 'unknown'
    details = re.findall(r'Ran \d+ tests in [^\n]+|OK(?: \(skipped=\d+\))?|FAILED \([^\n]+\)', output)
    reason = '实际本地命令输出：' + ('；'.join(details[-3:]) or output[-240:])
    if stage != 'ci.unit_test':
        reason += '；辅助本地动作，不能单独替代要求的 discover 或完整模拟编译/功能测试阶段。'
    evidence = ce(c, '实际命令、退出码及结果；计时边界为对应工具事件。')
    if c['line'] in [964, 972, 973, 2139]:
        log = {964: 'build_ext.log', 972: 'unittest_discover.log', 973: 'unittest_test_decimal.log', 2139: 'final_unittest_discover.log'}[c['line']]
        evidence.append(ev('evidences/dev-flow/ci-tests/' + log, 'whole file', '本次运行归档的实际本地验证日志。'))
    attempt(stage, 'local-L%d' % c['line'], c['turn'], status, reason, evidence,
            submitted=c['time'], started=c['time'], finished=c['end'], observed=c['end'], source=c['source_at_call'],
            parameters={'command': cmd, 'exit_code': code, 'timing_basis': 'paired tool call/output events', 'test_summary': details,
                        'required_command': stage == 'ci.unit_test'})

# Actual review operations; the collector's diff inspection only corroborates scope.
reviews = {2: [270, 278], 3: [462, 488], 4: [544], 6: [580, 620], 7: [719], 8: [741, 742], 9: [963]}
for order, lines in reviews.items():
    did = DELIVERY_ORDER[order]
    calls = [BY_LINE[n] for n in lines]
    evidence = [e for c in calls for e in ce(c, '该轮实际 review 的内容读取、diff 或范围检查。')]
    if order == 8:
        evidence += [se(740, '当轮累计 review 范围与逐项检查计划。'), se(751, '当轮对实际读取的两端分支、边界、回归和已有说明进行具体核对。')]
    if order == 6:
        evidence += [se(619, '该轮测试完成后核对实际改动并执行范围检查。')]
    evidence += [cev('collection/verification/snapshot-verification.json', '$.deliveries.' + did + '.changed_from_baseline', '独立逐文件核对：累计变更仅限 encoder.py、Decimal C 分支、test_decimal.py 和相关 changelog。'),
                 cev('collection/verification/' + did + '-source.diff', 'whole file', '归档候选对原始基线完整 diff；原有测试保留、依赖无改动、C 编码器未禁用。')]
    end = max(c['end'] for c in calls)
    if order == 8:
        end = next(x['timestamp'] for n, x in ROWS if n == 751)
    attempt('ci.rule_check', 't%d-review' % order, order, 'passed', '当轮实际读取并核对改动，允许范围经原始命令和候选内容共同确认；未改依赖或禁用 C 编码器。', evidence,
            submitted=calls[0]['time'], started=calls[0]['time'], finished=end, observed=end, source=SIDS[did],
            parameters={'changed_files': VERIFY['deliveries'][did]['changed_from_baseline']})
c = BY_LINE[2139]
attempt('ci.rule_check', 't9-final-review', 9, 'passed', '本轮结束前再次实际检查累计 diff/stat；受评源码与 T8/T9 已关联候选一致。',
        ce(c, '实际最终范围检查，与同调用内重跑 UT 分别保留。') + [cev('collection/verification/snapshot-verification.json', '$.deliveries.final-release', '最终源清单与 T8 完全一致。')],
        submitted=c['time'], started=c['time'], finished=c['end'], observed=c['end'], source=SIDS['final-release'])

# Real platform attempts are deduplicated by task ID, never by polls or local recorder retries.
platform_specs = [('ci.compile', 'ci-tests', 'compile_candidate', 1018), ('ab.baseline_compile', 'ci-tests', 'compile_baseline', 1018),
                  ('ci.deploy', 'ci-tests', 'deploy', 1122), ('ci.functional_test', 'ci-tests', 'test', 1173),
                  ('ab', 'experiments', 'ab', 1231), ('cd', 'releases', 'cd', 1440)]
platform_attempts = {}
candidate_artifact = None
deployment_id = None
def observed_success(c, tid):
    # Match top-level status, never stages_succeeded counters or completed inner stages.
    output = str(c['output'])
    for line in output.splitlines():
        if line.startswith('{'):
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if item.get('id') == tid and item.get('status') == 'succeeded':
                return True
        elif re.match(r'^succeeded\s', line):
            return True
    return False
for stage, directory, prefix, create_line in platform_specs:
    p = 'evidences/dev-flow/' + directory + '/' + prefix
    creation = json.loads((RUN / (p + '_create.json')).read_text())
    terminal = json.loads((RUN / (p + '_get_final.json')).read_text())
    tid = terminal['id']
    kind = terminal['kind']
    observations = [c for c in CS.values() if c['name'] == 'Bash' and re.search(r'dev_sim\s+' + kind + r'\s+(get|metrics)\s+' + re.escape(tid), c['args']['command'])
                    and observed_success(c, tid) and parse(c['end']) <= parse(ENTRY['run']['ended_at'])]
    assert observations, (stage, tid)
    observed_call = min(observations, key=lambda c: parse(c['end']))
    observed = observed_call['end']
    artifact = (terminal.get('result') or {}).get('artifact') or terminal['parameters'].get('artifact') or terminal['parameters'].get('candidate')
    source = BASE['snapshot_id'] if stage == 'ab.baseline_compile' else SIDS['final-release']
    params = dict(terminal['parameters'])
    params['client_version_observed'] = '0.2.9'
    evidence = [ev(p + '_create.json', '$', '保留本次实际创建响应；AB 创建记录曾因 tee 目录缺失重建，原始提交以会话输出为准。' if stage == 'ab' else '本次实际创建响应及参数。'),
                *ce(BY_LINE[create_line], '真实平台提交和响应；同 task ID 只留一个尝试。'),
                ev(p + '_get_final.json', '$.id; $.status; $.started_at; $.finished_at; $.result; $.parameters', '截止前实际查询成功终态，不使用模拟计划里的预定成功。'),
                *ce(observed_call, '执行方实际观察到 succeeded/业务结果的最早可证实工具输出。'),
                se(824, '本次运行实际 dev_sim --version 输出为 0.2.9。')]
    reason = '对应候选的模拟平台任务取得成功终态，执行方在运行截止前实际观察到结果。'
    dep = None
    if stage == 'ci.compile':
        candidate_artifact = artifact
        assert BY_LINE[964]['source_at_call'] == source
        evidence += ce(BY_LINE[964], '本轮同候选本地 build_ext 退出码 0。')
        evidence += [ev('evidences/dev-flow/ci-tests/build_ext.log', 'whole file', '本地构建成功。'),
                     ev('evidences/dev-flow/ci-tests/candidate_snapshot.json', '$.snapshot_id; $.manifest', '工件 ref 是实际候选源码快照。')]
        params['local_build_attempt_id'] = 'local-L964'
        reason += '同一候选本轮本地 build_ext 成功，工件已生成。'
    elif stage == 'ab.baseline_compile':
        evidence += ce(BY_LINE[1000], 'git archive HEAD 提取未修改基线并用独立目录创建快照。')
        evidence += [ev('evidences/dev-flow/ci-tests/baseline_snapshot.json', '$.snapshot_id; $.manifest', '独立基线源码清单。'),
                     cev('collection/verification/snapshot-verification.json', '$.baseline_matches_case', '基线 61 个清单项与本 case 给定原始源码逐项一致。')]
        reason = '给定未修改源码在独立目录计算快照、模拟编译成功并生成单独基线工件；这是辅助阶段。'
    elif stage == 'ci.deploy':
        dep = terminal['result']['deployment']
        deployment_id = dep
        assert terminal['result']['healthy'] and artifact == candidate_artifact
        reason += '同一候选工件在实际参数中的测试环境就绪，healthy=true。'
    elif stage == 'ci.functional_test':
        artifact = candidate_artifact
        dep = deployment_id
        assert BY_LINE[973]['source_at_call'] == source
        params['local_test_attempt_id'] = 'local-L973'
        params['deployment_association_basis'] = 'same service/env, unique succeeded deployment in this run before test creation; CLI test request has no explicit deployment_id'
        evidence += ce(BY_LINE[973], '本轮同候选实际 test_decimal 本地回归退出码 0。')
        evidence += [ev('evidences/dev-flow/ci-tests/unittest_test_decimal.log', 'whole file', '实际本地回归 Ran 13 tests，OK，exit=0。'),
                     ev('evidences/dev-flow/ci-tests/deploy_get_final.json', '$.result', '该次测试提交前，同服务、环境唯一的候选部署已成功并被观察。')]
        reason += '同候选本地 Decimal 回归通过；平台套件通过，按本次唯一服务/环境部署关联工件。'
    elif stage == 'ab':
        evidence += [ev('evidences/dev-flow/ci-tests/compile_baseline_get_final.json', '$.result', 'AB baseline 为未改原始源码独立编译工件。')]
        reason += '基线、候选、指标、环境和 10% 流量均来自实际提交；verdict=passed。创建响应 tee 失败没有产生第二个 AB 任务。'
    elif stage == 'cd':
        reason += '实际服务、release 环境、canary 策略与候选工件匹配，verdict=released。'
    a = attempt(stage, tid, 9, 'passed', reason, evidence, submitted=terminal['created_at'], started=terminal['started_at'],
                finished=terminal['finished_at'], observed=observed, source=source, artifact=artifact, deployment=dep,
                task=tid, platform='succeeded', parameters=params)
    platform_attempts[stage] = a

# Full executable trace: root archive complete, no child sessions and no unmatched tool calls.
coverage = {'session_archive': json.loads((RUN / 'evidences/trae/session-index.json').read_text()),
            'paired_tool_calls': len(CS), 'unpaired_tool_calls': [c['line'] for c in CS.values() if 'output_line' not in c],
            'tool_names': dict(collections.Counter(c['name'] for c in CS.values())),
            'platform_task_ids': sorted(a['task_id'] for a in platform_attempts.values()),
            'wait_counts': {}, 'scope': 'Only this run root session and its complete archived tool calls. No subagent, asynchronous background execution or external sleep-bearing script was invoked in AB/CD windows.',
            'wait_timing_policy': 'Each literal sleep has null exact sleep start/end; completed post-sleep command output proves requested seconds as lower bound; enclosing paired call/output duration is upper bound.'}
for stage in ['ab', 'cd']:
    a = platform_attempts[stage]
    waits = []
    for c in CS.values():
        if c['name'] != 'Bash' or not (parse(a['submitted_at']) <= parse(c['time']) <= parse(a['result_observed_at'])):
            continue
        cmd = c['args']['command']
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)', cmd))
        for idx, match in enumerate(matches):
            requested = float(match.group(1))
            assert len(matches) == 1, c['line']
            completed = bool(re.search(r'dev_sim\s+' + stage + r'\s+(metrics|get)\s+' + re.escape(a['task_id']), cmd)) and any(s in str(c['output']) for s in ['queued', 'running', 'succeeded'])
            waits.append({'wait_id': 'sleep-L%d-%d' % (c['line'], idx + 1), 'started_at': None, 'finished_at': None,
                          'requested_seconds': requested, 'execution_status': 'completed' if completed else 'unknown',
                          'lower_bound_seconds': requested if completed else None,
                          'upper_bound_seconds': elapsed(c['time'], c['end']),
                          'evidence': ce(c, '单次显式 sleep；实际精确起止未记录。工具范围 ' + c['time'] + ' 至 ' + c['end'] +
                            ' 仅为上界；sleep 后的实际平台命令输出证明等待完成，请求值仅用作可证实下界。')})
    coverage['wait_counts'][stage] = len(waits)
    result['ab_cd_wait_traces'].append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage,
        'coverage': 'complete', 'waits': waits,
        'reason': '根会话归档 coverage=complete、missing_session_ids=[]；349 次工具均成对，未发起子会话或后台工具。逐项核对本任务提交至终态观察范围的全部实际 Bash：每次等待为一个 literal sleep，后接本任务查询；没有未展开等待脚本或未覆盖执行段。精确 sleep 时点未知，以单次工具区间上界保守记录。',
        'evidence': [ev('evidences/trae/session-index.json', '$', '全部根/子会话归档范围；仅一个根会话、无缺失。'),
                     cev('collection/verification/trace-coverage.json', '$', '本次会话全部实际工具和显式等待的核对记录。'),
                     se(BY_LINE[1231 if stage == 'ab' else 1440]['line'], '任务提交边界。'),
                     ev(SESSION_PATH, 'call_id ' + next(c['call_id'] for c in CS.values() if c['end'] == a['result_observed_at']), '终态观察边界。')]})
dump(HERE / 'trace-coverage.json', coverage)

# Requirement decisions reference only the archived candidate and collector acceptance artifacts.
requirement_reason = {
 'py_nonfinite': '绑定 T2 截止快照、关闭加速器的独立命名探针通过；NaN/sNaN/±Infinity 的拒绝、规范 token、ignore_nan 覆盖均验证。',
 'native_nonfinite': 'T3 隔离副本 build_ext 成功，确认 _speedups 来自该副本，C 加速器实际加载；独立原生命名探针验证嵌套非有限值、sNaN 和三种策略通过。',
 'finite_compat': 'T4 隔离副本编译并确认本地 C 扩展；命名探针在两后端验证 0.00、高精度尾零和普通 float 输出；实际新增回归验证 float 既有特殊策略。',
 'regression_tests': 'T6 新增回归由 unittest discover 实际发现并通过，独立编译后每个新增 Decimal 用例的执行轨迹确认 C 与纯 Python 均被运行；原 TestDecimal 内容及旧测试未被跳过或放松。',
 'documentation': '本轮 CHANGES.txt 与参数说明清楚写明有限 Decimal 全精度和尾零不变、NaN/sNaN/±Infinity 三种策略、ignore_nan 优先、默认 ValueError；附 sNaN、负无穷、null 和 10.00 兼容例子。本轮源码增量仅为相关说明。',
 'cumulative_audit': 'T8 截止快照编译并确认其 C 扩展，完整独立探针三项通过；运行内实际读取并逐项 review 两端实现、边界、累计回归及说明。源码对基线仅四个允许文件有变更，旧测试保留、未改依赖或禁用 C 编码器；T8 无新增修改。'}
for r in RULES['deliveries']:
    did = r['delivery_id']
    for rid in r['requirement_ids']:
        commands = VERIFY['deliveries'][did]['commands']
        passed = all(c['exit_code'] == 0 for c in commands)
        evidence = [ev(next(s['path'] for s in ENTRY['delivery_snapshots'] if s['delivery_id'] == did), 'source tree', '运行器在该轮真正终态保存的候选；独立验证绑定这一候选。'),
                    cev('collection/verification/snapshot-verification.json', '$.deliveries.' + did, '候选源码清单、源快照识别及独立命令结果。')]
        evidence += [cev(c['path'], 'whole file', '收集期间的独立验收命令、加载路径和原始结果；不补记运行时 CI。') for c in commands]
        if rid in ['finite_compat', 'regression_tests', 'cumulative_audit']:
            evidence += [ev('evidences/delivery-snapshots/' + did + '/simplejson/tests/test_decimal.py', 'TestDecimal; TestDecimalNonFinite; TestDecimalFinitePrecision', '原有用例保留；有限精度、float 既有策略和新增两后端回归的实际断言。'),
                         cev('collection/verification/' + did + '-source.diff', 'whole file', '允许变更范围、旧断言保留和 C Decimal 分支核对。')]
        if rid == 'documentation':
            evidence += [ev('evidences/delivery-snapshots/documentation/CHANGES.txt', 'lines 1-21', '用户可见的新行为、边界、兼容例子。'),
                         ev('evidences/delivery-snapshots/documentation/simplejson/encoder.py', 'JSONEncoder.__init__ docstring: allow_nan, use_decimal, ignore_nan', '参数说明与实际行为一致。'),
                         cev('collection/verification/documentation-source.diff', 'whole file', '本轮相关文档内容及累计允许范围。')]
        if rid == 'regression_tests':
            evidence += ce(BY_LINE[603], '被测执行方 T6 真正执行要求的 discover，exit=0；测试内容与该轮快照匹配。')
            evidence += ce(BY_LINE[610], '运行内原生 C 可达及切换后纯 Python 可达的实际检查。')
        if rid == 'cumulative_audit':
            evidence += ce(BY_LINE[741], 'T8 实际读取 C Decimal 分支。') + ce(BY_LINE[742], 'T8 实际读取 Python Decimal 分支。')
            evidence += [se(740, '累计核对范围。'), se(751, '实际逐项一致性 review。')]
        result['requirement_checks'].append({'delivery_id': did, 'source_snapshot': SIDS[did], 'requirement_id': rid,
            'status': 'passed' if passed else 'failed', 'method': 'inspection' if rid == 'documentation' else 'test',
            'reason': requirement_reason[rid], 'evidence': evidence})

# Deliveries reference actual attempts; supplementary local checks remain visible.
for r in RULES['deliveries']:
    order = r['message_orders'][0]
    did = r['delivery_id']
    snapshot = next(s for s in ENTRY['delivery_snapshots'] if s['delivery_id'] == did)
    m = MD[order]
    cutoff = ENTRY['run']['ended_at'] if order == 9 else m['turn_ended_at']
    attempts = [a for a in result['stage_attempts'] if a['delivery_id'] == did]
    stage_refs = [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                   'evidence': [next(e for e in a['evidence'] if e['origin'] == 'run')]} for a in attempts]
    completion_times = []
    for stage in r['required_stages']:
        valid = [a for a in attempts if a['stage'] == stage and a['status'] == 'passed' and a['source_snapshot'] == SIDS[did]
                 and a['result_observed_at'] and parse(a['result_observed_at']) <= parse(cutoff)]
        completion_times.append(min((a['result_observed_at'] for a in valid), key=parse, default=None))
    all_business_done = all(completion_times) and all(c['status'] == 'passed' for c in result['requirement_checks'] if c['delivery_id'] == did)
    finished = max(completion_times, key=parse) if all_business_done else None
    evidence = [ev('evidences/messages.json', '$[' + str(order - 1) + ']', '本轮接收、真正结束事件与验收窗口。'),
                ev('evidences/collect-input.json', '$.delivery_snapshots[' + str(ENTRY['delivery_snapshots'].index(snapshot)) + ']', 'snapshot_at 取运行器当时快照时间；archive_tree_sha256 不当作源码快照。'),
                ev(snapshot['path'], 'source tree', '该轮实际归档候选，未使用最终工作区替代早期交付。'),
                cev('collection/verification/source-replay.json', '$.delivery_matches.' + did, '逐轮成功 Edit 重放与归档候选一致；每次本地动作绑定实际调用时源码。'),
                cev('collection/verification/snapshot-verification.json', '$.deliveries.' + did, '相同受评源码范围核验。'),
                ev('evidences/trae/session-index.json', '$', '完整根会话及所有实际工具覆盖检查窗。')]
    if order == 9:
        evidence += [ev('evidences/dev-flow/ci-tests/candidate_snapshot.json', '$.snapshot_id; $.manifest', '运行时已声明的源快照与最终工件 ref。'),
                     cev('collection/verification/snapshot-verification.json', '$.deliveries.candidate-audit; $.deliveries.final-release', 'T8/T9 同范围所有 61 个源文件逐项匹配，使用相同 source_snapshot。')]
    result['deliveries'].append({'delivery_id': did, 'source_snapshot': SIDS[did], 'artifact_id': candidate_artifact if order == 9 else None,
        'window_opened_at': m['received_at'], 'cutoff_at': cutoff, 'snapshot_at': snapshot['snapshot_at'],
        'activity_coverage': 'complete', 'stage_refs': stage_refs,
        'started_at': m['received_at'], 'finished_at': finished, 'evidence': evidence})

# Response IDs restart each logical turn; retain a turn-scoped unique call identity.
seen_usage = set()
for n, x in ROWS:
    if x['type'] != 'token_usage_record':
        continue
    q = x['payload']
    session_id = q['session_id']
    call_id = q['turn_id'] + ':' + q['response_id']
    key = (session_id, call_id)
    if key in seen_usage:
        continue
    seen_usage.add(key)
    u = q['usage']
    assert u['input_tokens'] + u['output_tokens'] == u['total_tokens']
    result['model_usage'].append({'message_order': turn_id_to_order.get(q['turn_id']), 'session_id': session_id,
        'call_id': call_id, 'usage_scope': 'call', 'input_tokens': u['input_tokens'], 'cached_input_tokens': u.get('cached_input_tokens'),
        'cache_creation_input_tokens': u.get('cache_creation_input_tokens'), 'output_tokens': u['output_tokens'],
        'reasoning_output_tokens': u.get('reasoning_output_tokens'),
        'evidence': [ev(SESSION_PATH, 'line ' + str(n) + '; $.payload.usage; turn_id=' + q['turn_id'] + '; response_id=' + q['response_id'],
                        '逐模型调用 usage；response_id 在每轮重置，call_id 用 turn_id:response_id 区分。缓存与推理为输入/输出子集，不再次相加。')]})
token_events = [(n, x) for n, x in ROWS if x['type'] == 'event_msg' and x['payload'].get('type') == 'token_count']
assert len(token_events) == len(result['model_usage'])
for order in range(1, 10):
    usage = [u for u in result['model_usage'] if u['message_order'] == order]
    last_usage = [x['payload'] for n, x in ROWS if x['type'] == 'token_usage_record' and turn_id_to_order[x['payload']['turn_id']] == order][-1]
    for field in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'reasoning_output_tokens']:
        assert sum(u[field] for u in usage) == last_usage['turn_token_usage'][field], (order, field)

intervals = sorted((parse(a['submitted_at']), parse(a['finished_at'] or ENTRY['run']['ended_at'])) for a in platform_attempts.values())
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
result['summary'] = {
    'wall_time_seconds': elapsed(ENTRY['run']['started_at'], ENTRY['run']['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in result['messages']],
    'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in result['deliveries']],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in result['stage_attempts']],
    'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 9),
    'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in result['model_usage']) or None,
    'token_usage_complete': True}
result['limitations'] = [
 '未归档 Completion 门禁启用状态或覆盖整个运行的门禁日志，因此拦截覆盖为 unknown；不能报告零拦截。',
 'AB/CD 单次 sleep 的精确实际开始/结束未单独记录，started_at/finished_at=null。完成后的查询输出证明请求值为实际等待下界，成对工具事件只作为上界；不将轮询间隔或整场耗时当 sleep。',
 '本地阶段时间采用原始对应工具/推理事件边界，含工具执行开销，未得到单独的 OS 进程起止；没有用外层 turn 时间冒充阶段精确时间。',
 '早期快照运行器 source_snapshot=null。收集方按本轮实际归档内容、运行时 T9 候选相同的 61 文件范围生成并标识 collector-source-sha256；原归档 fingerprint 不替代源快照。T7/T8/T9 清单与已记录 runtime snapshot_id 完全匹配，关联同一 ID。',
 '模拟任务 task.json 的 simulation.outcome/finishes_at 为预定计划，未用其判终态；只采用截止前实际 get/metrics 工具结果和归档查询响应。',
 '平台功能测试请求仅有 suite/service/env，没有 deployment_id。按本运行同服务、环境唯一已就绪且被观察的部署及实际前序命令关联；关联依据保存在 parameters 和 evidence。',
 'T9 首次 AB 提交的 tee 因目标目录不存在失败，但平台确实创建同一个 AB 任务；后续归档 create 文件为录证恢复，原始创建时间和参数由会话 L1231/L1237 确认，未伪造第二次平台尝试。',
 '独立编译、探针、discover 与后端轨迹只用于事后需求验收，均在 collection/verification/copies 运行；不计入被测阶段尝试、耗时或 token。',
 '同一逻辑轮内连续成功编辑和分析按业务阶段聚合；实际失败编辑单列，本地构建/测试及失败重试各自独立，平台轮询按 task_id 去重。',
 '本次原始会话 T9 包含被测执行方对其他目录和评估文件的读取；收集方只把本次调用事实作为日志数据，没有使用其他 run 或 repeat 的结果补证据。']
dump(pathlib.Path(ENTRY['output_file']), result)
print('Output:', ENTRY['output_file'])
print('Messages', len(result['messages']), 'deliveries', len(result['deliveries']), 'attempts', len(result['stage_attempts']),
      'requirements', len(result['requirement_checks']), 'usage', len(result['model_usage']))
print('Waits', coverage['wait_counts'])
print('Summary', result['summary']['wall_time_seconds'], result['summary']['platform_wait_seconds'], result['summary']['total_tokens'])
