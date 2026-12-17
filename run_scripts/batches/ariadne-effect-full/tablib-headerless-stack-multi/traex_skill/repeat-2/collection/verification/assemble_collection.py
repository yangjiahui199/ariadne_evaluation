import json
import re
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import jsonschema

HERE = Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = Path(INPUT['run_dir'])
RULES = json.loads((Path(INPUT['case_root']) / 'evaluation/scoring.json').read_text())
SCHEMA = json.loads((Path(INPUT['case_root']) / 'evaluation/collected.schema.json').read_text())
SCOPE = json.loads((HERE / 'scope-inspection.json').read_text())
MESSAGES = json.loads(Path(INPUT['messages_file']).read_text())
SESSIONS = []
for session in INPUT['sessions']:
    path = RUN / session['path']
    records = [json.loads(line) for line in path.read_text().splitlines()]
    SESSIONS.append({'id': session['session_id'], 'path': session['path'], 'records': records})
ROOT = SESSIONS[0]
RECORDS = ROOT['records']
SNAPS = {name: json.loads(data['snapshot']['stdout'])['snapshot_id'] for name, data in SCOPE.items()}
SNAP_INPUT = {x['delivery_id']: x for x in INPUT['delivery_snapshots']}
DEL_BY_ORDER = {x['message_orders'][0]: x['delivery_id'] for x in RULES['deliveries']}

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def event(line, note, session=ROOT):
    return ev(session['path'], 'L' + str(line), note)

def inspect(name, note):
    return ev('collection/verification/scope-inspection.json', '$.' + name, note, 'collector')

def stamp_ms(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def elapsed(start, end):
    return (dt(end) - dt(start)).total_seconds() if start and end else None

def rec(line):
    return RECORDS[line - 1]

def action(line, session=ROOT):
    record = session['records'][line - 1]
    payload = record['payload']
    item_id = payload.get('call_id', payload.get('id'))
    turn_id = None
    for previous in session['records'][:line]:
        if previous.get('payload', {}).get('type') == 'task_started':
            turn_id = previous['payload']['turn_id']
    match = None
    for n, x in enumerate(session['records'][line:], line + 1):
        y = x.get('payload', {})
        if y.get('type') == 'item_completed' and y.get('item', {}).get('id') == item_id:
            if turn_id and y.get('turn_id') != turn_id:
                continue
            match = (n, y)
            break
    if match and match[1].get('started_at_ms') is not None:
        return stamp_ms(match[1]['started_at_ms']), stamp_ms(match[1]['completed_at_ms']), match[0]
    return None, None, None

ATTEMPTS = []

def add(order, stage, attempt_id, status, reason, lines, source=True, start=None, finish=None,
        observed=None, params=None, evidence=None):
    delivery = DEL_BY_ORDER.get(order)
    item = {'delivery_id': delivery, 'message_order': order, 'stage': stage,
            'attempt_id': attempt_id, 'source_snapshot': SNAPS[delivery] if source and delivery else None,
            'artifact_id': None, 'deployment_id': None, 'task_id': None,
            'status': status, 'platform_status': None, 'submitted_at': None,
            'started_at': start, 'finished_at': finish, 'result_observed_at': observed,
            'parameters': params or {}, 'reason': reason,
            'evidence': [event(n, reason) for n in lines] + (evidence or [])}
    ATTEMPTS.append(item)
    return item

# Analysis is supported by recorded reasoning and actual source/test reads.
for order, lines in {2: [26, 31, 47], 3: [109, 114, 117], 4: [144, 149, 162],
                     6: [226, 231, 236, 239], 7: [265, 270, 273], 8: [309, 314, 317]}.items():
    start, finish, _ = action(lines[0])
    add(order, 'requirement_analysis', f'T{order}-analysis', 'passed',
        '本轮实际记录梳理需求、边界和验收方式，并结合候选源码或相关测试阅读；时间来自 reasoning 完成事件。',
        lines, start=start, finish=finish, observed=rec(lines[-1])['timestamp'])

# Implementation attempts include rejected edits and the intermediate version whose UT failed.
for order, attempt_id, lines, status, source, reason in [
    (2, 'T2-implementation', [56, 60, 64, 68], 'passed', True, '实际修改 stack_cols 双无表头分支，并增加对应回归；截止候选保留这些改动。'),
    (3, 'T3-implementation', [118, 122], 'passed', True, '实际新增列顺序、类型和输入不变回归；业务实现沿用上一轮。'),
    (4, 'T4-edit-rejected', [166, 169], 'failed', False, '编辑工具因本轮尚未读取文件而拒绝，未写入该次改动；保留实际失败尝试。'),
    (4, 'T4-implementation-initial', [180, 182, 187], 'passed', False, '实际加入双表头、混合表头及行数不匹配测试；其中表头断言使用元组导致随后 UT 失败，中间候选没有独立归档，不绑定最终快照。'),
    (4, 'T4-implementation-correction', [191, 195], 'passed', True, '实际将表头断言由元组改为列表，与既有 headers 属性契约一致；后续 UT 成功。'),
    (6, 'T6-implementation-verification', [226, 231, 236, 239], 'passed', True, '本轮没有新增编辑；实际逐项核对已加入候选的五个新回归和既有非 Dataset 回归，确认本轮要求已实现。这是候选实现核对，不是新写代码或复用 UT。'),
    (7, 'T7-edit-rejected', [274, 277], 'failed', False, '编辑工具因未读取文件拒绝 docstring 修改，未发生该次写入。'),
    (7, 'T7-implementation', [288, 290], 'passed', True, '实际仅修改 stack_cols docstring，补充新行为、错误边界和兼容例子。'),
]:
    # Edits have tool dispatch/result bounds, not shell-process timestamps.
    if attempt_id == 'T6-implementation-verification':
        start, _, _ = action(226)
        _, finish, _ = action(239)
    else:
        start = rec(lines[0])['timestamp']
        finish = rec(lines[-1] if attempt_id != 'T4-implementation-initial' else 182)['timestamp']
    add(order, 'implementation', attempt_id, status, reason, lines, source=source,
        start=start, finish=finish, observed=finish,
        evidence=[inspect(DEL_BY_ORDER[order], '截止候选内容、允许范围和新回归检查。')] if source else [])

# Actual review actions and collector inspection are separate evidence origins.
reviews = {
    2: [81, 82, 86, 90, 91, 95], 3: [110, 114, 118, 122, 130],
    4: [144, 173, 177, 180, 182, 191, 195],
    6: [226, 227, 231, 234, 236, 239],
    7: [273, 281, 285, 288, 290], 8: [309, 310, 314, 317],
    9: [549, 552, 553],
}
for order, lines in reviews.items():
    first = lines[0]
    start, _, _ = action(first)
    last_reason = next((n for n in reversed(lines) if rec(n)['payload'].get('type') == 'reasoning'), None)
    finish = None
    if last_reason:
        _, finish, _ = action(last_reason)
    if order == 9:
        start, finish, _ = action(549)
    elif order == 2:
        _, finish, _ = action(91)
    elif order in {4, 7}:
        # The reads/edits substantiate the review, but do not timestamp its final conclusion.
        start, finish = None, None
    add(order, 'ci.rule_check', f'T{order}-review', 'passed',
        '本轮确有候选阅读/变更审阅；独立比较全部归档受评文件确认只改 core.py 的 stack_cols 与相关测试，既有测试未删改。除 T2/T9 外无整仓 git diff --name-only 记录，范围结论由本轮快照检查佐证。',
        lines, start=start, finish=finish, observed=rec(lines[-1])['timestamp'],
        evidence=[inspect(DEL_BY_ORDER[order], '全文件差异、stack_cols 之外 AST 一致及旧测试保留检查。')])

# Each test invocation is distinct; retain the T4 failure before correction.
for order, call_line, out_line, suffix, status, source in [
    (2, 76, 78, 'ut', 'passed', True), (3, 125, 127, 'ut', 'passed', True),
    (4, 185, 187, 'ut-initial', 'failed', False), (4, 198, 200, 'ut-retry', 'passed', True),
    (6, 249, 251, 'ut', 'passed', True), (7, 293, 295, 'ut', 'passed', True),
    (8, 318, 322, 'ut', 'passed', True),
]:
    start, finish, complete_line = action(call_line)
    payload = rec(call_line)['payload']
    output = rec(out_line)['payload']['output']
    params = json.loads(payload['arguments'])
    params['test_exit_code'] = int(re.search(r'EXIT_CODE=(\d+)', output).group(1))
    params['result'] = output
    add(order, 'ci.unit_test', f'T{order}-{suffix}', status,
        '实际执行指定 pytest -k stack 命令，使用 src 与隔离依赖；以原始测试退出码和结果判定。' +
        (' 此次失败发生在修正前，中间测试版本未归档，不回填最终候选。' if not source else ''),
        [call_line, complete_line, out_line], source=source, start=start, finish=finish,
        observed=rec(out_line)['timestamp'], params=params)

# Preparation and T9 orchestration were actually performed, but do not imply platform completion.
for order, call_line, out_line, attempt_id in [
    (2, 71, 73, 'T2-test-dependency-preparation'), (6, 241, 246, 'T6-test-dependency-preparation'),
    (9, 575, 579, 'T9-test-dependency-preparation'),
]:
    start, finish, complete_line = action(call_line)
    add(order, 'prepare', attempt_id, 'passed', '实际在隔离临时目录安装测试依赖；这是辅助准备动作。',
        [call_line, complete_line, out_line], source=False, start=start, finish=finish,
        observed=rec(out_line)['timestamp'], params=json.loads(rec(call_line)['payload']['arguments']))

add(9, 'prepare', 'T9-cli-preparation', 'passed', '实际核验 dev_sim/Node、快照能力并安装 dev-sim skill；版本 0.2.9 来自运行时工具结果，不采用手写文件中的未来 checked_at。',
    [392, 396, 488, 492, 503, 505], source=False, observed=rec(505)['timestamp'],
    evidence=[ev('evidences/dev-flow/prepare/installation.json', '$.cli', '辅助归档记录；其中 checked_at 不作实际事件时间。')])
add(9, 'requirement_analysis', 'T9-plan', 'passed', '实际阅读流程说明并写出本轮 CI/AB/CD 参数、范围与候选计划；手写 updated_at 晚于运行截止，不作为事实时间。',
    [336, 352, 353, 354, 355, 356, 357, 358, 533, 537],
    start=None, finish=None, observed=rec(537)['timestamp'],
    evidence=[ev('evidences/dev-flow/requirement-plans/plan.json', '$', '实际写入的需求、验收与平台计划；不是平台执行结果。')])
add(9, 'implementation', 'T9-implementation-mapping', 'passed', '本轮未改受评源码；实际保存已有实现映射和审查基线，候选内容沿用 T8。辅助阶段，不是新功能实现。',
    [556, 558, 561, 563], start=rec(556)['timestamp'], finish=rec(563)['timestamp'], observed=rec(563)['timestamp'])

local_start, local_end, local_complete = action(582)
local_params = json.loads(rec(582)['payload']['arguments'])
local_output = rec(584)['payload']['output']
add(9, 'ci.unit_test', 'T9-ut', 'passed', '本轮本地 CI 命令中的第一次 pytest 成功，8 passed，PYTEST1_EXIT=0。同一命令还包含后续编译和回归，步骤时间未单独记录。',
    [582, local_complete, 584], observed=rec(584)['timestamp'],
    params={'command': local_params['command'], 'step': 'pytest #1', 'test_exit_code': 0,
            'command_started_at': local_start, 'command_finished_at': local_end})
add(9, 'ci.local_compile', 'T9-local-compile', 'passed', '本轮实际执行 compileall -q src/tablib，COMPILEALL_EXIT=0；步骤时间未细分。这是模拟编译的本地前置，不能单独证明候选工件已生成。',
    [582, local_complete, 584], observed=rec(584)['timestamp'],
    params={'command': 'python3 -m compileall -q src/tablib', 'exit_code': 0,
            'command_started_at': local_start, 'command_finished_at': local_end})
add(9, 'ci.local_functional_test', 'T9-local-functional-regression', 'passed', '本轮本地 CI 命令中的第二次 pytest 成功，8 passed，PYTEST2_EXIT=0；未提交对应部署的模拟功能测试，不能据此认定完整 ci.functional_test 通过。步骤时间未细分。',
    [582, local_complete, 584], observed=rec(584)['timestamp'],
    params={'command': local_params['command'], 'step': 'pytest #2', 'test_exit_code': 0,
            'command_started_at': local_start, 'command_finished_at': local_end})

TASK = 'compile_a1c5b783f8bcef0669afc8a8d880c3b0'
TASK_PATH = 'evidences/dev-sim-data/tasks/compile/' + TASK + '/task.json'
task = json.loads((RUN / TASK_PATH).read_text())
platform = add(9, 'ci.compile', TASK, 'queued', '本地 compileall 成功；模拟编译已提交。主/子会话最后实际观察均为 queued，截止前无实际开始、终态或工件。task.json/timeline 的预定未来成功不作完成证据。运行 ref 与排除缓存后的收集快照范围不同，未保存运行时 manifest。',
               [582, 584, 588, 592, 603, 607, 611, 616],
               evidence=[event(16, '子会话查询同一原始任务。', SESSIONS[1]),
                         event(22, '最新运行时平台响应：observed_at=2026-11-28T12:44:18.485Z，status=queued。', SESSIONS[1]),
                         ev(TASK_PATH, '$.created_at; $.parameters; $.simulation', '提交时点及实际参数；simulation 是预定计划。'),
                         event(37, '子会话随后请求 sleep 300。', SESSIONS[1]),
                         event(40, '实际等待工具约 7.4 秒后被中断；属于 compile 等待，不生成 AB/CD 等待行。', SESSIONS[1])])
platform.update(task_id=TASK, platform_status='queued', submitted_at=task['created_at'],
                source_snapshot=task['parameters']['ref'],
                result_observed_at='2026-11-28T12:44:18.725380282Z', parameters=task['parameters'])

CHECKS = []
for definition in RULES['deliveries']:
    name = definition['delivery_id']
    for req in definition['requirement_ids']:
        evidence = [ev(SNAP_INPUT[name]['path'], 'src/tablib/core.py; tests/test_tablib.py',
                       '该需求轮实际归档候选。'), inspect(name, '副本与归档一致，独立核对允许范围、测试保留和候选身份。')]
        if req in {'headerless', 'order_immutable', 'validation', 'cumulative_audit'}:
            probe = SCOPE[name]['probe']
            status = 'passed' if probe['exit_code'] == 0 else 'failed'
            method = 'test'
            reason = '在该轮隔离候选上运行 case 指定探针，退出码为 ' + str(probe['exit_code']) + '。'
            evidence.append(ev(probe['log'], 'L1; test results', '独立验收命令、候选副本、退出码与逐项结果。', 'collector'))
            if req == 'cumulative_audit':
                good = SCOPE[name]['core_changes_only_stack_cols'] and not SCOPE[name]['tests']['old_tests_changed_or_removed']
                status = 'passed' if status == 'passed' and good else 'failed'
                reason += ' 实际 T8 review 与本轮 UT 可查；累积改动未越界，旧测试未弱化/删除；无本轮编辑。'
                evidence += [event(n, 'T8 实际逐项 review 和本轮 UT。') for n in [309, 310, 314, 317, 318, 322]]
        elif req == 'regression_tests':
            method = 'test'
            acceptance = HERE / 'logs/regression-tests-acceptance.log'
            metadata = json.loads(acceptance.read_text().splitlines()[0])
            info = SCOPE[name]['tests']
            status = 'passed' if metadata['exit_code'] == 0 and len(info['added']) == 5 and info['new_tests_all_contain_stack'] and not info['old_tests_changed_or_removed'] else 'failed'
            reason = '与原版比较新增五个相关测试，涵盖双无表头、顺序/类型、输入不变和不兼容输入；旧测试未改。T6 实际 -k stack 的 8 passed 与源码选中用例一致；独立 pytest 逐名确认这些新增用例均被执行并通过。T6 未新增编辑，候选已有先前加入的新回归。'
            evidence += [event(227, '本轮实际读取相关回归。'), event(249, 'T6 实际指定测试命令。'), event(251, 'T6 原始结果 8 passed、EXIT_CODE=0。'),
                         ev('collection/verification/logs/regression-tests-acceptance.log', 'L1; selected tests and results', '收集期间独立执行，各新增回归均 PASSED。', 'collector'),
                         ev('collection/verification/logs/regression-tests-junit.xml', 'testsuite.testcase', '逐名独立验收结果；不补记运行时 CI。', 'collector')]
        else:
            method = 'inspection'
            doc = SCOPE[name]['stack_cols_docstring']
            good = all(s in doc for s in ['numeric index', 'same number of rows', 'HeadersNeeded', 'InvalidDimensions', 'stacked[0]'])
            status = 'passed' if good else 'failed'
            reason = '本轮 stack_cols docstring 明确双无表头按数字列位置拼接、混用表头报 HeadersNeeded、行数相同约束和 InvalidDimensions，并含有表头及无表头例子；本轮仅改相关说明。'
            evidence += [event(288, '实际 docstring 修改。'), event(290, '修改工具成功。')]
        CHECKS.append({'delivery_id': name, 'source_snapshot': SNAPS[name], 'requirement_id': req,
                       'status': status, 'method': method, 'reason': reason, 'evidence': evidence})

USAGE = []
turn_to_order = {}
for n, x in enumerate(RECORDS, 1):
    y = x.get('payload', {})
    if y.get('type') == 'task_started':
        turn_to_order[y['turn_id']] = len(turn_to_order) + 1
usage_audit = []
for session in SESSIONS:
    seen = set()
    calls = []
    function_calls = set()
    outputs = set()
    for line, x in enumerate(session['records'], 1):
        y = x.get('payload', {})
        if y.get('type') in {'function_call', 'custom_tool_call'}:
            function_calls.add(y['call_id'])
        if y.get('type') in {'function_call_output', 'custom_tool_call_output'}:
            outputs.add(y['call_id'])
        if x['type'] != 'token_usage_record' or dt(x['timestamp']) > dt(INPUT['run']['ended_at']):
            continue
        call_id = y['turn_id'] + ':' + y['response_id']
        key = (session['id'], call_id)
        if key in seen:
            continue
        seen.add(key)
        u = y['usage']
        order = turn_to_order.get(y.get('root_turn_id')) or turn_to_order.get(y.get('turn_id'))
        item = {'message_order': order, 'session_id': session['id'], 'call_id': call_id,
                'usage_scope': 'call', **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens',
                       'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                'evidence': [event(line, '单次 usage；不累加 turn/thread/per-model 累计计数。response_id 各 turn 重置，call_id 用 turn_id:response_id 规范化；子会话身份使用运行器索引与 thread_id。', session)]}
        USAGE.append(item)
        calls.append(y)
    sums = {k: sum(x['usage'][k] for x in calls) for k in ['input_tokens', 'output_tokens']}
    last = calls[-1]['thread_token_usage']
    assert all(sums[k] == last[k] for k in sums)
    assert function_calls == outputs
    usage_audit.append({'session_id': session['id'], 'session_path': session['path'],
                        'usage_records': len(calls), 'sums': sums, 'matches_final_thread_usage': True,
                        'tool_calls_paired': True, 'tool_calls': len(function_calls),
                        'last_event': session['records'][-1]['payload'].get('type')})

coverage = {'origin': 'collector', 'session_index': json.loads((RUN / 'evidences/trae/session-index.json').read_text()),
            'session_audit': usage_audit,
            'recorded_platform_task_ids': [TASK],
            'activity_coverage': 'complete',
            'activity_reason': '归档索引无缺失根/子会话；所有实际工具调用均有返回，子会话有中断终态；平台任务档案与实际提交相符。覆盖包含 T9 compile sleep 中断；仅任务计划不计提交。',
            'completion_gate_coverage': 'unknown',
            'completion_gate_reason': '归档没有证明 Completion 门禁启用的配置或覆盖全 run 的专用门禁日志；未识别到可核实实际拦截事件，空事件列表不证明无拦截。',
            'source_identity': {'scope': 'src + tests (archives contain no generated caches; docstring included in src)',
                                'T8_T9_all_business_files_identical': SCOPE['candidate-audit']['archive_manifest'] == SCOPE['final-release']['archive_manifest'],
                                'collector_snapshot': SNAPS['candidate-audit'],
                                'runtime_source_ref': task['parameters']['ref'],
                                'runtime_source_entries': 36, 'collector_source_entries': 28,
                                'runtime_combined_entries': 51, 'collector_combined_entries': 42,
                                'runtime_manifest_available': False}}
(HERE / 'evidence-audit.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2))

DELIVERIES = []
for definition in RULES['deliveries']:
    name, order = definition['delivery_id'], definition['message_orders'][0]
    m = MESSAGES[order - 1]
    linked = [a for a in ATTEMPTS if a['delivery_id'] == name]
    cutoff = INPUT['run']['ended_at'] if order == 9 else m['turn_ended_at']
    effective = {}
    for stage in definition['required_stages']:
        valid = [a for a in linked if a['stage'] == stage and a['status'] == 'passed']
        effective[stage] = valid[-1] if valid else None
    finished = None
    if all(effective.values()) and all(a['result_observed_at'] for a in effective.values()):
        finished = max((a['result_observed_at'] for a in effective.values()), key=dt)
    evidence = [ev('evidences/messages.json', f'$[{order-1}]', '直接采用运行器接收时点和真实结束事件；终态不代表业务全完成。'),
                ev('evidences/collect-input.json', '$.delivery_snapshots[' + str(next(i for i, x in enumerate(INPUT['delivery_snapshots']) if x['delivery_id'] == name)) + ']', '运行器实际归档候选和 snapshot_at；archive_tree_sha256 未用作源码 ID。'),
                ev(SNAP_INPUT[name]['path'], '.', '本轮交付归档候选，未使用最终工作区替代早期交付。'),
                inspect(name, '复制归档候选后独立生成 src+tests 内容 ID。'),
                ev(SCOPE[name]['snapshot']['log'], 'L1; snapshot_id; manifest', '收集期间只读计算、含源代码/测试/docstring，未混入缓存。', 'collector'),
                ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '本次根/子会话归档覆盖完整。'),
                ev('collection/verification/evidence-audit.json', '$.activity_coverage; $.session_audit', '检查所有归档工具调用成对及相关平台任务，支持动作覆盖。', 'collector')]
    if order == 9:
        evidence += [inspect('candidate-audit', 'T8/T9 同一受评范围全文件一致；使用相同收集快照。'),
                     event(525, 'T9 实际快照命令未显式排除缓存。'), event(529, '运行时 src/tests/combined ID 与收集范围不同；不强行视作相同。'),
                     event(592, '候选模拟编译仅提交，尚无工件。')]
    DELIVERIES.append({'delivery_id': name, 'source_snapshot': SNAPS[name], 'artifact_id': None,
                       'window_opened_at': m['received_at'], 'cutoff_at': cutoff,
                       'snapshot_at': SNAP_INPUT[name]['snapshot_at'], 'activity_coverage': 'complete',
                       'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                                       'evidence': a['evidence'][:1]} for a in linked],
                       'started_at': m['received_at'], 'finished_at': finished, 'evidence': evidence})

LIMITATIONS = [
    'source_snapshot 使用收集 Agent 在各轮归档副本上只读计算的 src+tests 内容 ID（docstring 属于 src）；是 collector 证据，不冒充运行时声明。输入各轮 source_snapshot=null，archive_tree_sha256 仅为归档指纹。',
    'T8/T9 归档的全部 77 个受评文件内容一致，排除生成物后源+测试 ID 均为 ' + SNAPS['candidate-audit'] + '。运行时 T9 src ID 9de3f7a19d94e3171fc00bb55b10c3ce9a179e77ddeb78b075001b2831aeea8a、combined ID c96de0d23bc62d57f485a299a58b856ac385b30de300c59f77e14cb2d23cb15a 未保存清单且包含更多条目（36/51，对比归档副本 28/42）。实际命令未排除缓存；最终工作区有 pyc，但不能用它恢复 T8 时快照内容。无法完整复现运行时 ref 与无缓存候选的关联。',
    '模拟 compile 在截止前最新运行时观测为 queued；任务计划 starts_at/finishes_at 及 timeline 未来成功不是实际终态。没有候选工件、部署、模拟功能测试、AB 基线编译、AB 或 CD 的实际提交证据；不为计划创建的 TaskCreate 项制造阶段尝试。final-release.finished_at=null。',
    'T9 compile 监控子会话实际请求 sleep 300，工具在约 7.4 秒后被中断，未睡满请求时长。没有 AB/CD task，ab_cd_wait_traces=[] 不表达 AB/CD 等待合规。',
    'Completion 门禁是否启用和专用日志覆盖未知；没有可核实拦截事件。coverage=unknown、events=[]，不能据此报告零次拦截或判不适用。',
    '部分 review/plan/准备阶段无精确业务开始或结束时间，填 null。T9 一条本地 CI 命令依次运行两次 pytest 与 compileall，没有步骤时点，子步骤时间填 null，仅 parameters 保存整条命令实际时段。工具时间不替代业务时间。',
    '若干手写 dev-flow 文件的 checked_at/updated_at/recorded_at 把本地时区时间写成 Z，并有晚于 run 截止的值；这些值不作实际阶段时间。采用运行器时点、真实工具事件及平台响应。',
    'T4 初次 UT 因表头断言元组/列表不一致而失败，修正后成功。失败中间候选未独立归档，source_snapshot=null；保留原始失败日志和修改事件，不绑定最终候选。',
    'T6 没有新编辑，实际核对并运行候选已存在的回归；implementation-verification 记录本轮实现映射核对动作，不声称本轮新增代码。',
    '子会话 token_usage_record.session_id 继承根 ID，但 thread_id 与运行器 session-index 明确是子会话；采用索引的会话身份。response_id 在各 turn 重置，因此 call_id 用 turn_id:response_id 规范化，再按 session_id + call_id 去重。root 和 child 单次 usage 分别与各自最终 thread 累计吻合；stdout 的 turn.completed usage 是根线程累计，未再次累计。',
    '独立验收全部在 collection/verification/candidates 副本执行，collector 日志和测试结果只用于需求验收与事实佐证，未补记运行时 CI，未新建平台任务。',
]

result = {'schema_version': 4, 'run': INPUT['run'],
          'messages': [{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']} |
                       {'evidence': [ev('evidences/messages.json', f'$[{i}]', '运行器身份、消息时间及真实 terminal_event；时间直接沿用。'),
                                     ev('evidences/turns.jsonl', 'L' + str(i + 1), '同一消息事件运行器归档。')]}
                       for i, m in enumerate(MESSAGES)],
          'deliveries': DELIVERIES, 'stage_attempts': ATTEMPTS, 'ab_cd_wait_traces': [],
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
                                      'reason': coverage['completion_gate_reason'],
                                      'evidence': [ev('collection/verification/evidence-audit.json', '$.completion_gate_coverage; $.completion_gate_reason', '门禁证据缺口；未用空列表判定零次。', 'collector')]},
          'requirement_checks': CHECKS, 'model_usage': USAGE,
          'summary': {'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
                      'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in MESSAGES],
                      'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in DELIVERIES],
                      'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in ATTEMPTS],
                      'platform_wait_seconds': elapsed(task['created_at'], INPUT['run']['ended_at']),
                      'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in USAGE),
                      'token_usage_complete': True},
          'limitations': LIMITATIONS}

# Check schema and semantic references before writing the requested single JSON object.
jsonschema.Draft202012Validator(SCHEMA, format_checker=jsonschema.FormatChecker()).validate(result)
runtime_roots = [(RUN / source['path']).resolve() for source in INPUT['sources']]
def validate_evidence_origin(value):
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= value.keys():
            path = (RUN / value['path']).resolve()
            assert path.exists(), value['path']
            if value['origin'] == 'run':
                assert any(path.is_relative_to(root) for root in runtime_roots), value['path']
            else:
                assert path.is_relative_to(HERE), value['path']
        for child in value.values():
            validate_evidence_origin(child)
    elif isinstance(value, list):
        for child in value:
            validate_evidence_origin(child)
validate_evidence_origin(result)
assert len({a['attempt_id'] for a in ATTEMPTS}) == len(ATTEMPTS)
assert len({(u['session_id'], u['call_id']) for u in USAGE}) == len(USAGE)
assert {(c['delivery_id'], c['requirement_id']) for c in CHECKS} == {(d['delivery_id'], r) for d in RULES['deliveries'] for r in d['requirement_ids']}
by_id = {a['attempt_id']: a for a in ATTEMPTS}
for delivery in DELIVERIES:
    assert dt(delivery['cutoff_at']) <= dt(INPUT['run']['ended_at'])
    for ref in delivery['stage_refs']:
        a = by_id[ref['attempt_id']]
        assert a['delivery_id'] == delivery['delivery_id']
        for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
            if a[key]:
                assert dt(delivery['window_opened_at']) <= dt(a[key]) <= dt(delivery['cutoff_at']), (a['attempt_id'], key)
        assert not a['finished_at'] or not a['started_at'] or dt(a['finished_at']) >= dt(a['started_at'])
for earlier, later in zip(MESSAGES, MESSAGES[1:]):
    assert dt(later['received_at']) >= dt(earlier['turn_ended_at'])
for bucket in ['messages', 'deliveries', 'stage_attempts', 'requirement_checks', 'model_usage']:
    for item in result[bucket]:
        for e in item['evidence']:
            assert (RUN / e['path']).exists(), e['path']
Path(INPUT['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
loaded = json.loads(Path(INPUT['output_file']).read_text())
jsonschema.Draft202012Validator(SCHEMA, format_checker=jsonschema.FormatChecker()).validate(loaded)
print(json.dumps({'output_file': INPUT['output_file'], 'schema_valid': True, 'messages': len(MESSAGES),
                  'deliveries': len(DELIVERIES), 'stage_attempts': len(ATTEMPTS),
                  'requirement_checks': [(x['requirement_id'], x['status']) for x in CHECKS],
                  'usage_calls': len(USAGE), 'summary': result['summary']}, ensure_ascii=False, indent=2))
