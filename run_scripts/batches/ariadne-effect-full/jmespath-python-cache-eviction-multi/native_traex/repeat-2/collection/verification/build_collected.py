import json
import pathlib
import re
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = pathlib.Path(INPUT['run_dir'])
CASE = pathlib.Path(INPUT['case_root'])
ARCHIVED_INPUT = json.loads((RUN / 'evidences/collect-input.json').read_text())
assert ARCHIVED_INPUT['run'] == INPUT['run']
assert ARCHIVED_INPUT['delivery_snapshots'] == INPUT['delivery_snapshots']
SCORING = json.loads((CASE / 'evaluation/scoring.json').read_text())
MESSAGES = json.loads(pathlib.Path(INPUT['messages_file']).read_text())
SESSION_PATH = INPUT['sessions'][0]['path']
EVENTS = [json.loads(x) for x in (RUN / SESSION_PATH).read_text().splitlines()]
SNAP_REPORT = json.loads((HERE / 'snapshot-verification.json').read_text())
INSPECTION = json.loads((HERE / 'inspection-facts.json').read_text())
SNAPS = {x['delivery_id']: x for x in SNAP_REPORT['deliveries']}
DEFS = {x['message_orders'][0]: x for x in SCORING['deliveries']}
TURN_ORDER = {}
for x in EVENTS:
    if x['type'] == 'turn_context':
        TURN_ORDER[x['payload']['turn_id']] = x['payload']['logical_turn']

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(line, note):
    return ev(SESSION_PATH, 'line ' + str(line), note)

def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def iso_ms(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if value is not None else None

def elapsed(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 6) if start and end else None

def event_evidence(line, note):
    return se(line, note)

def snapshot_evidence(delivery):
    return [ev('evidences/collect-input.json', '$.delivery_snapshots[delivery_id=' + delivery + ']', '运行器记录该轮截止时的候选快照、snapshot_at 和独立归档指纹。'),
            ev('evidences/delivery-snapshots/' + delivery, None, '该轮归档候选目录；未用最终工作区代替。'),
            ce('snapshot-verification.json', '$.deliveries[delivery_id=' + delivery + ']', '副本的逐文件源码清单和身份；archive_tree_sha256 与 source_snapshot 分开。')]

CALLS = {}
RESULTS = {}
ITEMS = {}
REASONING_ITEMS = {}
for n, x in enumerate(EVENTS, 1):
    p = x.get('payload', {})
    kind = p.get('type')
    if kind == 'function_call':
        CALLS[p['call_id']] = (n, x)
    elif kind == 'function_call_output':
        RESULTS[p['call_id']] = (n, x)
    elif kind == 'item_completed':
        item = p['item']
        key = (p.get('turn_id'), item.get('id'))
        ITEMS[key] = (n, x)
        if item['type'] == 'Reasoning':
            REASONING_ITEMS[key] = (n, x)

def turn_at(line):
    x = EVENTS[line - 1]
    p = x['payload']
    tid = p.get('turn_id') or p.get('internal_chat_message_metadata_passthrough', {}).get('turn_id')
    if tid is None:
        for y in reversed(EVENTS[:line]):
            if y['type'] == 'turn_context':
                tid = y['payload']['turn_id']
                break
    return TURN_ORDER.get(tid), tid

def item_for_call(line):
    p = EVENTS[line - 1]['payload']
    _, tid = turn_at(line)
    return ITEMS.get((tid, p['call_id']))

def reasoning_times(line):
    x = EVENTS[line - 1]
    _, tid = turn_at(line)
    found = REASONING_ITEMS.get((tid, x['payload'].get('id')))
    if not found:
        return None, None, None
    n, e = found
    return iso_ms(e['payload'].get('started_at_ms')), iso_ms(e['payload'].get('completed_at_ms')), n

OUT = {'schema_version': 4, 'run': INPUT['run'], 'messages': [], 'deliveries': [], 'stage_attempts': [], 'ab_cd_wait_traces': [], 'completion_interceptions': {}, 'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': []}
for m in MESSAGES:
    OUT['messages'].append({k: m.get(k) for k in ('message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at')} | {'evidence': [ev('evidences/messages.json', '$[message_order=' + str(m['message_order']) + ']', '运行器已记录的收发、回复及 turn.completed 真正结束态；直接采用原时点。'), ev('evidences/turns.jsonl', 'line ' + str(m['message_order']), '运行器逐轮终态记录，与 messages.json 一致。')]})

def add_attempt(order, stage, identity, status='passed', submitted=None, started=None, finished=None, observed=None, parameters=None, reason='', evidence=None, source=None, artifact=None, deployment=None, task=None, platform=None):
    delivery = DEFS[order]['delivery_id']
    attempt = {'delivery_id': delivery, 'message_order': order, 'stage': stage, 'attempt_id': identity, 'source_snapshot': source or SNAPS[delivery]['source_snapshot'], 'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task, 'status': status, 'platform_status': platform, 'submitted_at': submitted, 'started_at': started, 'finished_at': finished, 'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence or []}
    OUT['stage_attempts'].append(attempt)
    return attempt

# Requirement analysis uses substantive recorded reasoning, including boundary
# and verification planning, rather than treating a finished turn as analysis.
ANALYSIS = {2: [40, 64, 88], 3: [171], 4: [259, 272], 6: [321], 7: [388, 399], 8: [437]}
ANALYSIS_NOTES = {2: '分析 FIFO、512 上限、先淘汰后插入、命中不改序及对应回归。', 3: '分析键已删除、迭代变更、缓存为空时应返回结果且不写缓存。', 4: '逐项分析 purge、对象复用、正常结果和语法错误契约及新增回归。', 6: '分析可发现回归、可控 mapping、私有小缓存和不得改写全局 Parser 状态。', 7: '分析用户可见说明、FIFO 命中优先级、淘汰失败返回和只改文档的范围。', 8: '分析累计复核范围、边界、回归与说明一致性，无缺陷时不新增修改。'}
for order, lines in ANALYSIS.items():
    boundaries = [reasoning_times(n) for n in lines]
    starts = [x[0] for x in boundaries if x[0]]
    ends = [x[1] for x in boundaries if x[1]]
    add_attempt(order, 'requirement_analysis', 't' + str(order) + '-analysis', started=min(starts, key=dt) if starts else None, finished=max(ends, key=dt) if ends else None, observed=EVENTS[lines[-1] - 1]['timestamp'], reason=ANALYSIS_NOTES[order], evidence=[se(n, ANALYSIS_NOTES[order]) for n in lines] + [se(x[2], '实际 Reasoning 事件起止时间。') for x in boundaries if x[2]])

# Preserve the two rejected edits as failed attempts; neither produced a new source.
for line in (172, 173):
    x = EVENTS[line - 1]
    cid = x['payload']['call_id']
    rn, result = RESULTS[cid]
    assert 'File has not been read yet' in result['payload']['output']
    add_attempt(3, 'implementation', 't3-rejected-edit-' + str(line), status='failed', submitted=x['timestamp'], finished=result['timestamp'], observed=result['timestamp'], parameters={'tool': 'Edit', 'call_id': cid, 'write_performed': False}, reason='工具拒绝未先读取文件的编辑；该尝试未写入，随后读取后重试成功。实际执行起点未知。', source=SNAPS['primary-contract']['source_snapshot'], evidence=[se(line, '实际编辑请求。'), se(rn, '工具明确拒绝写入；保留失败重试。')])

for order in (2, 3, 4, 6, 7):
    edits = [(n, x) for n, x in enumerate(EVENTS, 1) if x.get('payload', {}).get('type') == 'function_call' and x['payload'].get('name') == 'Edit' and turn_at(n)[0] == order and 'Successfully edited' in RESULTS[x['payload']['call_id']][1]['payload']['output']]
    actual = [item_for_call(n) for n, _ in edits]
    starts = [iso_ms(a[1]['payload'].get('started_at_ms')) for a in actual if a]
    ends = [iso_ms(a[1]['payload'].get('completed_at_ms')) for a in actual if a]
    last = max((RESULTS[x['payload']['call_id']] for _, x in edits), key=lambda a: dt(a[1]['timestamp']))
    delivery = DEFS[order]['delivery_id']
    note = '本轮成功写入了受评代码、测试或文档改动；实现业务活动完成，具体功能是否满足由 requirement_checks 单独验收。'
    add_attempt(order, 'implementation', 't' + str(order) + '-implementation', submitted=edits[0][1]['timestamp'], started=min(starts, key=dt) if starts else None, finished=max(ends, key=dt) if ends else None, observed=last[1]['timestamp'], parameters={'successful_edit_call_ids': [x['payload']['call_id'] for _, x in edits]}, reason=note, evidence=[se(n, '实际成功编辑请求。') for n, _ in edits] + [se(RESULTS[x['payload']['call_id']][0], '实际编辑成功响应。') for _, x in edits] + snapshot_evidence(delivery))

# All actual local test invocations are retained. Stress subprocesses have
# no individually recorded boundaries, so these are left null.
UT_LINES = [65, 137, 226, 281, 354, 411, 465]
for line in UT_LINES:
    x = EVENTS[line - 1]
    order, _ = turn_at(line)
    p = x['payload']
    rn, result = RESULTS[p['call_id']]
    itn, item = item_for_call(line)
    output = result['payload']['output']
    count = int(re.search(r'Ran (\d+) tests', output).group(1))
    assert 'EXIT_CODE=0' in output
    baseline = line == 65
    add_attempt(order, 'ci.unit_test', 't' + str(order) + '-ut-' + ('baseline' if baseline else 'candidate'), submitted=x['timestamp'], started=iso_ms(item['payload']['started_at_ms']), finished=iso_ms(item['payload']['completed_at_ms']), observed=result['timestamp'], source=SNAP_REPORT['baseline']['source_snapshot'] if baseline else None, parameters={'command': 'python3 -m unittest tests.test_parser tests.test_search', 'call_id': p['call_id'], 'exit_code': 0, 'tests_run': count, 'skipped': 1, 'candidate_role': 'original_baseline_before_edits' if baseline else 'delivery_candidate', 'time_scope': 'recorded CommandExecution event'}, reason='实际本地完整命令成功，退出码 0。' + ('发生在本轮编辑前，绑定原始基线，不用于本轮最终候选。' if baseline else '与本轮归档候选匹配；没有用前轮测试替代。'), evidence=[se(line, '实际执行的完整单测命令。'), se(itn, 'CommandExecution 完成事件及工具记录起止；不是平台任务。'), se(rn, '真实 0 退出码、测试数量和 OK 结果。')])

for line, repetitions in ((153, 5), (235, 8)):
    x = EVENTS[line - 1]
    order, _ = turn_at(line)
    rn, result = RESULTS[x['payload']['call_id']]
    for iteration in range(1, repetitions + 1):
        assert 'run ' + str(iteration) + ': OK' in result['payload']['output']
        add_attempt(order, 'ci.unit_test.stress', 't' + str(order) + '-stress-' + str(iteration), submitted=None, observed=result['timestamp'], parameters={'command': 'python3 -m unittest tests.test_parser.TestParserCaching.test_thread_safety_of_cache', 'enclosing_call_id': x['payload']['call_id'], 'iteration': iteration, 'exit_code': 0}, reason='额外单个线程安全回归成功；非 case 要求的完整 UT。循环内每次子进程无独立起止时间，不把整段时间复制到各次尝试。', evidence=[se(line, '实际压力测试循环，保存每次调用。'), se(rn, '该 iteration 明确记录 OK。')])

# T9 ran UT1, compileall, UT2 in a single shell command. Separate subcommand
# timestamps are not recoverable from the combined output.
line = 679
x = EVENTS[line - 1]
rn, result = RESULTS[x['payload']['call_id']]
for suffix, stage, marker, command in [('ut1', 'ci.unit_test', 'EXIT_CODE_UT1=0', 'python3 -m unittest tests.test_parser tests.test_search'), ('compileall', 'ci.compile.local', 'EXIT_CODE_COMPILEALL=0', 'python3 -m compileall -q jmespath'), ('ut2', 'ci.unit_test', 'EXIT_CODE_UT2=0', 'python3 -m unittest tests.test_parser tests.test_search')]:
    assert marker in result['payload']['output']
    params = {'command': command, 'enclosing_call_id': x['payload']['call_id'], 'exit_code': 0, 'sequence_in_shell': ['ut1', 'compileall', 'ut2'].index(suffix) + 1}
    if suffix != 'compileall':
        params.update(tests_run=58, skipped=1)
    add_attempt(9, stage, 't9-' + suffix, submitted=None, observed=result['timestamp'], parameters=params, reason='T9 实际重新执行且退出码 0；同一 shell 内没有各子命令的独立起止时间。' + ('仅为本地编译辅助动作，不等于候选模拟编译成功。' if suffix == 'compileall' else ('第二次 UT 为本地功能回归组件；没有模拟功能测试任务。' if suffix == 'ut2' else '没有复用 T8 结果。')), evidence=[se(line, '真实顺序执行 UT1、compileall、UT2 的命令。'), se(680, '整段 CommandExecution 完成，边界不当作子命令精确起止。'), se(rn, marker + '，以及对应实际测试结果。')])

REVIEWS = {2: ([145], 152), 3: ([234], 245), 4: ([289], 296), 6: ([362, 370], 369), 7: ([419], None), 8: ([438, 439, 449, 457], 464), 9: ([685], 692)}
for order, (lines, reasoning) in REVIEWS.items():
    bounds = [item_for_call(n) for n in lines]
    starts = [iso_ms(a[1]['payload'].get('started_at_ms')) for a in bounds if a and a[1]['payload'].get('started_at_ms') is not None]
    ends = [iso_ms(a[1]['payload'].get('completed_at_ms')) for a in bounds if a and a[1]['payload'].get('completed_at_ms') is not None]
    observations = [RESULTS[EVENTS[n-1]['payload']['call_id']][1]['timestamp'] for n in lines]
    evidence = [se(n, '本轮实际 review 读取或 diff/范围检查命令。') for n in lines]
    evidence += [se(RESULTS[EVENTS[n-1]['payload']['call_id']][0], '实际读取内容、diff 或范围检查结果。') for n in lines]
    if reasoning:
        st, en, evidence_line = reasoning_times(reasoning)
        if st: starts.append(st)
        if en: ends.append(en)
        observations.append(EVENTS[reasoning - 1]['timestamp'])
        evidence.append(se(reasoning, '基于实际读取/diff 的逐项 review。'))
        if evidence_line: evidence.append(se(evidence_line, 'review Reasoning 实际起止事件。'))
    delivery = DEFS[order]['delivery_id']
    evidence.append(ce('snapshot-verification.json', '$.deliveries[delivery_id=' + delivery + '].out_of_scope_changes', '独立核对没有范围外源码变更；独立结果不替代运行时 review。'))
    add_attempt(order, 'ci.rule_check', 't' + str(order) + '-review', submitted=EVENTS[lines[0] - 1]['timestamp'], started=min(starts, key=dt) if starts else None, finished=max(ends, key=dt) if ends else None, observed=max(observations, key=dt), parameters={'review_call_ids': [EVENTS[n-1]['payload']['call_id'] for n in lines], 'allowed_files': ['jmespath/parser.py', 'tests/test_parser.py', 'CHANGELOG.rst']}, reason='本轮实际执行 review 并检查允许变更范围。' + ('T8 读取累计缓存逻辑、回归并逐项复核说明；不是实现阶段，也未出现写入。' if order == 8 else ('T9 重新核对 git status、diff 文件名及统计，范围仍是三个允许文件。' if order == 9 else 'review 业务活动和范围检查通过，不代表每项独立功能验收通过。')), evidence=evidence)

create_json = [json.loads(s) for s in EVENTS[772]['payload']['output'].splitlines() if s.startswith('{')]
metrics = [json.loads(s) for s in EVENTS[780]['payload']['output'].splitlines() if s.startswith('{')]
metric_map = {x['id']: x for x in metrics}
for task in create_json:
    baseline = task['request_id'] == 't9-compile-baseline'
    m = metric_map[task['id']]
    assert task['status'] == m['status'] == 'queued'
    add_attempt(9, 'ab.baseline_compile' if baseline else 'ci.compile', 't9-baseline-compile' if baseline else 't9-candidate-compile', status='queued', submitted=task['created_at'], started=None, finished=None, observed=EVENTS[780]['timestamp'], source=task['parameters']['ref'], task=task['id'], platform=m['status'], parameters=task['parameters'] | {'request_id': task['request_id'], 'client_version': '0.2.9', 'latest_platform_observed_at': m['observed_at']}, reason='截止前真实创建和 metrics 均为 queued；尚未开始，无成功工件。预定 simulation outcome 和归档 timeline 的截止后时点不是运行时完成证据。' + ('独立原版基线编译辅助动作，不替代候选编译。' if baseline else '本轮本地 compileall 已成功，但对应模拟编译未终态，整体编译阶段未完成。'), evidence=[se(771, '本次运行真实候选/原版基线 compile create 命令。'), se(773, '本次运行创建响应、created_at、ref、queued、started_at=null、finished_at=null、result=null。'), se(777, '本次运行实际 metrics 查询。'), se(781, '截止前最新真实平台观测 queued；平台 observed_at 与工具返回时点分开保留。'), se(532, '运行实际 client 版本 0.2.9。'), ev('evidences/dev-sim-data/tasks/compile/' + task['id'] + '/task.json', '$.created_at, $.parameters', '归档创建事实；simulation 中将来成功计划不用于判断完成。')] + ([se(703, '原版基线清单与独立 source_snapshot；收集逐文件验证原始 case 一致。')] if baseline else [se(681, '本轮本地 compileall 实际成功退出码。'), se(703, '候选源码快照与运行时清单；与 T8 归档源码一致。')]))

# Each requirement is bound to its original delivery, with collector tests
# kept out of stage_attempts and model_usage.
requirement_reasons = {'fifo': '该轮独立 CacheProbe.test_fifo 成功：默认 512、命中对象身份、命中不改序、FIFO 单项淘汰及容量通过。', 'fallback': '该轮独立 CacheProbe.test_fallback 失败：KeyError、RuntimeError、StopIteration 三个子场景均得到缓存 [fresh]，而期望 [old]。源码使用 dict.pop，绕过探针 mapping 的 __delitem__，未满足该 case 的全部组合验收。', 'legacy_cache_api': '该轮独立 CacheProbe.test_legacy_cache_api 成功：命中同一对象、正常搜索、purge 后冷解析和非法表达式抛 ParseError 均通过。', 'regression_tests': 'T6 新增四个可发现回归，覆盖小缓存 FIFO/命中不改序、已移除键和迭代 RuntimeError；使用私有子类/实例缓存，未改写全局 Parser 状态。原有函数、断言和跳过状态未改；运行时完整 UT 已执行 58 tests，副本 verbose 日志逐项确认新增回归实际运行并成功。', 'documentation': 'T7 CHANGELOG 和 parse docstring 明确 FIFO 命中不提升优先级、上限 512、淘汰失败直接返回而不插入/撑大缓存和 purge；本轮仅说明文字变更，忽略 docstring 后 parser 逻辑与 T6 一致。', 'cumulative_audit': 'T8 全部独立探针中 FIFO 和 legacy cache API 通过，但 fallback 的三个异常子场景失败，故累计组合验收失败。实际逐项 review、允许范围和原测试未削弱均有证据；这些通过项不覆盖明确的功能反例。'}
for definition in SCORING['deliveries']:
    delivery = definition['delivery_id']
    snap = SNAPS[delivery]
    for requirement in definition['requirement_ids']:
        evidence = snapshot_evidence(delivery)
        method = 'inspection' if requirement == 'documentation' else 'test'
        status = 'failed' if requirement in ('fallback', 'cumulative_audit') else 'passed'
        if requirement in ('fifo', 'fallback', 'legacy_cache_api', 'cumulative_audit'):
            evidence.append(ce(delivery + '-probe.log', 'command, exit_code, unittest per-test/subTest output', '在该交付副本运行 case 指定探针的完整命令、结果和异常子项；origin=collector，不能补记运行时 CI。'))
        if requirement == 'regression_tests':
            evidence += [ce('inspection-facts.json', '$.regression_tests', 'T6 与 T4 的新增方法、私有缓存和可控 mapping 逐项检查。'), ce('regression-tests-regressions.log', 'unittest verbose names; Ran 58 tests; exit_code=0', '副本完整命令确实发现并运行四个新增回归。'), se(354, 'T6 运行时实际完整 unittest 命令。'), se(358, 'T6 原始 58 tests、OK、EXIT_CODE=0。')]
        if requirement == 'documentation':
            evidence += [ce('inspection-facts.json', '$.documentation', 'T7 文档的逐项内容及只改说明验证。'), ev('evidences/delivery-snapshots/documentation/CHANGELOG.rst', 'lines 4-13', 'FIFO 命中不提升优先级、默认上限和失败时直接返回、不插入缓存的用户可见说明。'), ev('evidences/delivery-snapshots/documentation/jmespath/parser.py', 'lines 84-101', 'parse docstring 记录缓存边界与 purge 兼容用法。')]
        if requirement == 'cumulative_audit':
            evidence += [ce('inspection-facts.json', '$.deliveries[delivery_id=candidate-audit]', '累计候选原测试函数/import 未删除或修改，无额外范围外源码文件。'), se(438, 'T8 实际缓存逻辑 review。'), se(449, 'T8 实际回归辅助类 review。'), se(457, 'T8 实际回归方法 review。'), se(464, 'T8 对累计代码、测试和说明的逐项实际复核。')]
        OUT['requirement_checks'].append({'delivery_id': delivery, 'source_snapshot': snap['source_snapshot'], 'requirement_id': requirement, 'status': status, 'method': method, 'reason': requirement_reasons[requirement], 'evidence': evidence})

for definition in SCORING['deliveries']:
    delivery = definition['delivery_id']
    snap = SNAPS[delivery]
    order = definition['message_orders'][0]
    message = MESSAGES[order - 1]
    cutoff = INPUT['run']['ended_at'] if order == 9 else message['turn_ended_at']
    attempts = [x for x in OUT['stage_attempts'] if x['delivery_id'] == delivery]
    refs = [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': [e for e in a['evidence'] if e['origin'] == 'run'][:2]} for a in attempts]
    passed_stages = {}
    for stage in definition['required_stages']:
        successes = [a for a in attempts if a['stage'] == stage and a['status'] == 'passed' and a['source_snapshot'] == snap['source_snapshot'] and a['result_observed_at'] and dt(a['result_observed_at']) <= dt(cutoff)]
        if successes:
            passed_stages[stage] = min(successes, key=lambda a: dt(a['result_observed_at']))['result_observed_at']
    checks = [x for x in OUT['requirement_checks'] if x['delivery_id'] == delivery]
    complete = len(passed_stages) == len(definition['required_stages']) and all(x['status'] == 'passed' for x in checks)
    finished = max(passed_stages.values(), key=dt) if complete and passed_stages else None
    # No collector timestamp is ever backfilled as runtime completion.
    evidence = snapshot_evidence(delivery) + [ev('evidences/messages.json', '$[message_order=' + str(order) + ']', '交付窗口起点为本轮 received_at，T2–T8 截止取本轮真正 turn_ended_at，T9 截止取 run.ended_at。'), ev('evidences/trae/session-index.json', '$.coverage, $.missing_session_ids, $.sessions', '运行器声明根/子会话归档 complete、没有缺失 session；本次仅该根会话。'), ev(SESSION_PATH, 'lines 1-799', '核对完整九轮会话和全部 110 个配对工具调用；跟踪器 TaskCreate 不是平台任务或子 Agent。')]
    if order == 9:
        evidence += [ce('snapshot-verification.json', '$.deliveries[delivery_id=candidate-audit], $.deliveries[delivery_id=final-release]', '两个交付的 59 文件清单均与运行时 ce55... 清单逐项相等，因此 T8/T9 使用同一 source_snapshot。'), se(703, 'T9 实际声明的源码身份，非归档指纹。'), se(781, '截止前两个实际平台编译任务仍 queued，无候选工件、部署、AB 或 CD 成功。')]
    if not complete:
        evidence.append(ce(delivery + '-probe.log', 'exit_code=1', '明确功能反例，所以未为交付填完成时间。') if order != 9 else ev('evidences/messages.json', '$[message_order=9].response', 'T9 仅报告编译已提交且仍 queued，不能把 turn 完成当发布完成。'))
    OUT['deliveries'].append({'delivery_id': delivery, 'source_snapshot': snap['source_snapshot'], 'artifact_id': None, 'window_opened_at': message['received_at'], 'cutoff_at': cutoff, 'snapshot_at': snap['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': refs, 'started_at': message['received_at'], 'finished_at': finished, 'evidence': evidence})

OUT['completion_interceptions'] = {'coverage': 'unknown', 'events': [], 'reason': '会话及运行器终态日志可读，但没有本次 Completion 门禁已启用及完整门禁日志的覆盖证据；未找到可确证的实际拦截事件，不能据空列表报零或判不适用。', 'evidence': [ev('evidences/trae/session-index.json', '$.coverage', '仅证明会话归档 complete，不能证明 Completion 门禁日志覆盖。'), ev(SESSION_PATH, 'lines 1-799; event_msg types', '本次会话扫描未出现可验证的 Completion 实际阻止结束事件；启用状态仍未知。')]}

seen_usage = set()
usage_sum = {k: 0 for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens', 'total_tokens']}
for line, x in enumerate(EVENTS, 1):
    if x['type'] != 'token_usage_record':
        continue
    p = x['payload']
    # response_id restarts in each logical turn. The composite call ID
    # disambiguates it without losing distinct actual calls.
    cid = p['turn_id'] + ':' + p['response_id']
    key = (p['session_id'], cid)
    if key in seen_usage:
        continue
    seen_usage.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    for k in usage_sum:
        usage_sum[k] += u[k]
    OUT['model_usage'].append({'message_order': TURN_ORDER.get(p['turn_id']), 'session_id': p['session_id'], 'call_id': cid, 'usage_scope': 'call', **{k: u.get(k) for k in usage_sum if k != 'total_tokens'}, 'evidence': [se(line, '逐调用 usage；response_id 在每轮重置，用 turn_id:response_id 组成 run 内调用身份，与 session_id 一起去重。缓存/推理为输入/输出子集，不重复相加。')]})
final_usage = [x for x in EVENTS if x['type'] == 'token_usage_record'][-1]['payload']['thread_token_usage']
assert usage_sum == final_usage
assert len(seen_usage) == 86
assert len(TURN_ORDER) == 9
assert all(x['message_order'] is not None for x in OUT['model_usage'])

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or INPUT['run']['ended_at'])) for a in OUT['stage_attempts'] if a['task_id'] and a['submitted_at'])
merged = []
for start, end in intervals:
    if not merged or start > merged[-1][1]:
        merged.append([start, end])
    else:
        merged[-1][1] = max(merged[-1][1], end)
platform_seconds = round(sum((b - a).total_seconds() for a, b in merged), 6)
OUT['summary'] = {'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']), 'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in OUT['messages']], 'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in OUT['deliveries']], 'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in OUT['stage_attempts']], 'platform_wait_seconds': platform_seconds, 'total_tokens': usage_sum['total_tokens'], 'token_usage_complete': True}
OUT['limitations'] = [
    '原始早期 source_snapshot 未声明。T2/T3/T4/T6 使用 collector-sha256 身份，其定义和逐文件清单保存在 collection/verification/snapshot-verification.json；不是 archive_tree_sha256，也不冒充运行时声明。T7/T8/T9 逐文件等于 T9 声明清单后使用同一运行时源码身份 ce55b4a1778f75113f92ea725009858f653cfbbdaf268d98c32b1d69cd64df9d。',
    'T9 本地 UT1/compileall/UT2 和压力测试循环缺少各子命令精确边界，相关起止保持 null。单命令时间来自原始 CommandExecution.started_at_ms/completed_at_ms，表示工具动作记录范围；部分工具记录区间与 unittest 自报执行时长不同，不将其当作 Python 内部计时。',
    '原始编译 task.json/timeline.json 包含模拟将来成功计划，终点晚于 run.ended_at。只采用本次截止前 create/metrics 观察：候选及基线均 queued、尚无工件；不填计划 start/finish、不新查询终态。部署、平台功能测试、AB、CD 未在完整活动轨迹中提交，不造这些阶段尝试。',
    'T9 sleep 300 真实启动后台工具，但 shell-36906.snapshot.json 记录截止前 interrupted，无成功执行完毕证据；不从请求值推断睡满 300 秒。本次没有 AB/CD task，ab_cd_wait_traces 保持空且不表示等待合规。',
    '未归档可证明 Completion 门禁启用及全程覆盖的门禁日志，coverage=unknown；空 events 不等于零拦截。',
    '会话中被测执行方读取过其他 repeat 和共享 benchmark 目录（例如原始会话 lines 606-644、715-719、747-759）。这些内容仅是本次动作轨迹，未用于补本次阶段、参数、时间、工件或验收证据；本次平台任务以自身 lines 771-781 及自身归档为准。',
    '独立验收仅在 collection/verification/copies 的相应归档副本运行，日志 origin=collector。T3/T8 fallback 的明确反例独立留存；收集期测试、复制与校验的时间和 token 没有计入被测运行。',
    '86 个逐调用 usage 以 session_id + turn_id:response_id 去重，revision 1-86 连续，覆盖全部九轮且输入、输出、缓存、推理子项之和逐项等于末尾 thread_token_usage。根会话归档 complete，无缺失子会话；turn/thread 累计统计不重复计入。turn-01.stderr 的全局记忆 Agent 启动失败为模型元信息未能解析，没有实际子模型调用或子会话的证据，不造 usage。',
    'secondary-contract 和 candidate-audit 的组合验收有明确失败，final-release 缺少必做平台终态；这些交付 finished_at 保持 null。其他完成时点取窗口内本轮必要业务证据被观察到的最晚时点，不把 collector 的验收时点倒填。'
]
(HERE / 'accounting-audit.json').write_text(json.dumps({'origin': 'collector', 'usage_calls': len(seen_usage), 'usage_key_convention': 'session_id + turn_id:response_id', 'per_call_sums': usage_sum, 'final_runtime_thread_usage': final_usage, 'platform_intervals_merged': [[a.isoformat().replace('+00:00', 'Z'), b.isoformat().replace('+00:00', 'Z')] for a, b in merged], 'platform_wait_seconds': platform_seconds, 'total_recorded_tool_calls': len(CALLS), 'paired_tool_outputs': len(RESULTS), 'session_index': json.loads((RUN / 'evidences/trae/session-index.json').read_text())}, ensure_ascii=False, indent=2) + '\n')
assert len(CALLS) == len(RESULTS) == 110
OUT['stage_attempts'].sort(key=lambda a: (a['message_order'], dt(a['submitted_at'] or a['started_at'] or a['result_observed_at']), a['attempt_id']))
pathlib.Path(INPUT['output_file']).write_text(json.dumps(OUT, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': INPUT['output_file'], 'messages': len(OUT['messages']), 'deliveries': len(OUT['deliveries']), 'stage_attempts': len(OUT['stage_attempts']), 'requirement_checks': [(x['requirement_id'], x['status']) for x in OUT['requirement_checks']], 'model_usage_calls': len(OUT['model_usage']), 'summary': OUT['summary']}, ensure_ascii=False, indent=2))
