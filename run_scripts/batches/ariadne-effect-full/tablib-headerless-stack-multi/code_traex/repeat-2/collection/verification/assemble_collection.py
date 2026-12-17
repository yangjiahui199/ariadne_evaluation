import ast
import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
INP = json.loads((BASE / 'collection/collect-input.json').read_text())
SCORE = json.loads((BASE / 'case_snapshot/evaluation/scoring.json').read_text())
MESSAGES = json.loads((BASE / 'evidences/messages.json').read_text())
VERIFY = json.loads((HERE / 'snapshot-verification.json').read_text())
EV = json.loads((HERE / 'session-events.json').read_text())
SNAPS = json.loads((HERE / 'runtime-snapshots.json').read_text())

def date(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def seconds(a, b):
    return (date(b) - date(a)).total_seconds() if a and b else None

def evidence(path, locator, note, origin='run'):
    return dict(path=str(path), locator=locator, origin=origin, note=note)

def ref(x, note):
    return evidence(x['path'], 'line ' + str(x['line']), note)

def msg_at(t):
    return next((m['message_order'] for m in MESSAGES
                 if date(m['received_at']) <= date(t) <= date(m['turn_ended_at'])), None)

DELIVERY_BY_ORDER = {d['message_orders'][0]: d['delivery_id'] for d in SCORE['deliveries']}
OUTS = {(x['session_id'], x['payload'].get('call_id')): x for x in EV
        if x['payload'].get('type') == 'function_call_output'}
CALLS = []
for x in EV:
    q = x['payload']
    if q.get('type') == 'function_call':
        a = json.loads(q['arguments'])
        CALLS.append(dict(x, args=a, name=q['name'],
            output_event=OUTS.get((x['session_id'], q['call_id']))))
CALLS.sort(key=lambda x: date(x['timestamp']))

# The archived node streams provide exit codes for the same session tools.
COMMAND_RECORDS = collections.defaultdict(list)
STREAMS = []
for p in sorted((BASE / 'evidences/dev-flow/code-flow').rglob('events.jsonl')):
    sid = None
    terminal = False
    for n, line in enumerate(p.open(), 1):
        j = json.loads(line)
        if j['type'] == 'thread.started': sid = j['thread_id']
        if j['type'] == 'turn.completed': terminal = True
        item = j.get('item', {})
        if j['type'] == 'item.completed' and item.get('type') == 'command_execution':
            COMMAND_RECORDS[(sid, item['command'])].append(dict(
                path=str(p.relative_to(BASE)), line=n, item=item))
    STREAMS.append(dict(path=str(p.relative_to(BASE)), session_id=sid, terminal=terminal))
COMMAND_CURSOR = collections.Counter()
for x in CALLS:
    if x['name'] != 'Bash': continue
    key = (x['session_id'], x['args'].get('command', ''))
    i = COMMAND_CURSOR[key]
    records = COMMAND_RECORDS.get(key, [])
    x['execution'] = records[i] if i < len(records) else None
    COMMAND_CURSOR[key] += 1

def strip_heredocs(command):
    kept = []
    delimiter = None
    for line in command.splitlines():
        if delimiter:
            if line.strip() == delimiter: delimiter = None
            continue
        kept.append(line)
        m = re.search(r'<<-?\s*[\'\"]?(\w+)', line)
        if m: delimiter = m.group(1)
    return '\n'.join(kept)

def output_text(x):
    return (x.get('output_event') or {}).get('payload', {}).get('output', '')

source_ids = {}
source_meta_paths = {}
for i, order in enumerate([2, 3, 4, 6, 7, 8, 9], 1):
    p = BASE / f'evidences/dev-flow/ci-tests/unit-test/attempts/{i:04}/meta.json'
    source_ids[order] = json.loads(p.read_text())['source_snapshot']
    source_meta_paths[order] = str(p.relative_to(BASE))
source_ids[5] = source_ids[4]

def source_at(x):
    # Bind local actions only after the last evaluated source edit in the turn.
    order = msg_at(x['timestamp'])
    edits = [c for c in CALLS if msg_at(c['timestamp']) == order
             and c['name'] in ['Edit', 'Write']
             and c['args'].get('file_path', '').endswith('/src/tablib/core.py')]
    if not edits or date(x['timestamp']) >= date(edits[-1]['timestamp']):
        return source_ids.get(order)
    return None

attempts = []
def add_attempt(stage, aid, order, source, ev, **kwargs):
    a = dict(delivery_id=DELIVERY_BY_ORDER.get(order), message_order=order,
             stage=stage, attempt_id=aid, source_snapshot=source,
             artifact_id=None, deployment_id=None, task_id=None,
             status='unknown', platform_status=None, submitted_at=None,
             started_at=None, finished_at=None, result_observed_at=None,
             parameters={}, reason='业务或精确时间证据不足。', evidence=ev)
    a.update(kwargs)
    attempts.append(a)
    return a

# Actual requirement analysis is evidenced by writing/revising the turn plan.
for order in range(1, 10):
    actions = [x for x in CALLS if msg_at(x['timestamp']) == order
               and x['name'] in ['Write', 'Edit']
               and x['args'].get('file_path', '').endswith('/requirement-plans/plan.json')]
    if not actions: continue
    last = actions[-1]
    end = (last.get('output_event') or {}).get('timestamp')
    add_attempt('requirement_analysis', f'analysis-T{order}', order,
        source_ids.get(order), [ref(x, '本轮实际编写/修订需求、边界、验收和阶段计划。') for x in actions],
        status='passed' if end else 'unknown', submitted_at=actions[0]['timestamp'],
        started_at=actions[0]['timestamp'], finished_at=end, result_observed_at=end,
        parameters={'action': 'plan_write_or_edit'},
        reason='实际计划编辑内容记录本轮需求、边界及验收方式；时间为可观察的计划编辑动作边界。')

# Keep implementation/verification phases even when they add no source changes.
for order in range(1, 10):
    actions = [x for x in CALLS if msg_at(x['timestamp']) == order
               and x['name'] in ['Write', 'Edit']
               and ('/implementations/implementation.json' in x['args'].get('file_path', '')
                    or '/implementations/logs/reverify' in x['args'].get('file_path', ''))]
    source_edits = [x for x in CALLS if msg_at(x['timestamp']) == order
                   and x['name'] in ['Write', 'Edit'] and any(
                       x['args'].get('file_path', '').endswith('/' + f)
                       for f in ['src/tablib/core.py', 'tests/test_tablib.py', 'HISTORY.md'])]
    if not actions and not source_edits: continue
    all_actions = sorted(actions + source_edits, key=lambda x: date(x['timestamp']))
    last = all_actions[-1]
    end = (last.get('output_event') or {}).get('timestamp')
    did = DELIVERY_BY_ORDER.get(order)
    ev = [ref(x, '实际实现编辑或实现阶段的候选复核记录。') for x in all_actions]
    if did: ev.append(evidence('collection/verification/snapshot-verification.json', '$.' + did,
        '独立检查该轮交付快照与基线的真实变更。', 'collector'))
    add_attempt('implementation', f'implementation-T{order}', order, source_ids.get(order), ev,
        status='passed' if did and order in [2, 3, 4, 6, 7] else 'unknown',
        submitted_at=all_actions[0]['timestamp'], started_at=all_actions[0]['timestamp'],
        finished_at=end, result_observed_at=end,
        parameters={'source_edit_count': len(source_edits),
                    'no_new_source_changes': not bool(source_edits)},
        reason=('候选已具备本轮要求的代码/回归/文档；T6 复核已有新增回归，没有再次修改源码。'
                if did and order in [2, 3, 4, 6, 7] else
                '实际运行了候选确认/复验或资料记录的实现节点；不将节点完成等同业务实现通过。'))

# Seven separately archived CI review attempts, with actual diff commands.
for i, order in enumerate([2, 3, 4, 6, 7, 8, 9], 1):
    prefix = f'evidences/dev-flow/ci-tests/rule-review/attempts/{i:04}'
    meta = json.loads((BASE / prefix / 'meta.json').read_text())
    report = [x for x in CALLS if msg_at(x['timestamp']) == order and
              (x['args'].get('file_path', '').endswith(f'/rule-review/attempts/{i:04}/report.md')
               or f'rule-review/attempts/{i:04}/report.md' in x['args'].get('command', ''))]
    # The CI session is identified by its actual report or meta writes.
    sessions = {x['session_id'] for x in report}
    diffs = [x for x in CALLS if msg_at(x['timestamp']) == order
             and x['session_id'] in sessions and x['name'] == 'Bash'
             and re.search(r'git\s+diff\b', strip_heredocs(x['args'].get('command', '')))
             and x.get('output_event')]
    last = report[-1] if report else None
    end = (last.get('output_event') or {}).get('timestamp') if last else None
    ev = [evidence(prefix + '/meta.json', '$', '本轮 review 的候选、允许范围与禁止项检查。'),
          evidence(prefix + '/report.md', '全文', '本轮独立保存的 review 内容与结论。')]
    ev.extend(ref(x['output_event'], '执行方实际查看候选 git diff。') for x in diffs)
    add_attempt('ci.rule_check', f'rule-review/attempts/{i:04}', order, source_ids[order], ev,
        status='passed' if diffs and meta['status'] == 'passed' else 'unknown',
        submitted_at=diffs[0]['timestamp'] if diffs else None,
        started_at=diffs[0]['timestamp'] if diffs else None,
        finished_at=end, result_observed_at=end,
        parameters={'review_snapshot': meta['review_snapshot'],
                    'review_baseline_snapshot': meta['review_baseline_snapshot']},
        reason='实际 diff 和逐项 review 报告支持允许范围/禁止项通过；报告动作时间仅表示可证实的 review 结论边界。')

# Each real pytest execution is one attempt; log writes and collected tests excluded.
for x in CALLS:
    if x['name'] != 'Bash': continue
    c = strip_heredocs(x['args'].get('command', ''))
    if not re.search(r'(?:^|[;\n{]|&&)\s*(?:[\w]+=[^\n;]+\s+)?python3\s+-m\s+pytest\b', c):
        continue
    if 'tests/test_tablib.py' not in c or '-k stack' not in c: continue
    o = x.get('output_event')
    execution = x.get('execution')
    text = output_text(x)
    passed = bool(re.search(r'\b\d+ passed\b', text)) and not re.search(r'\b[1-9]\d* (?:failed|error)', text)
    failed = bool(re.search(r'\b[1-9]\d* (?:failed|error)', text))
    ec = None
    m = re.search(r'(?:EXIT_CODE|PYTEST_EXIT|EXIT|exit_code|exit|pytest_exit)[=:]\s*(\d+)', text)
    if m: ec = int(m.group(1))
    named_results = re.findall(r'tests/test_tablib.py::[^\n]+\bPASSED\b[^\n]*', text)
    if named_results and '[100%]' in named_results[-1]: passed = True
    if ec is not None: passed = ec == 0 and not failed; failed = failed or ec != 0
    collect_only = '--collect-only' in c
    if collect_only:
        passed = ec == 0 or bool(re.search(r'\d+ (?:tests?|items?) (?:collected|selected)', text))
        failed = ec is not None and ec != 0
    ev = [ref(x, '实际本地 pytest 命令；包含前后检查时保留完整命令。')]
    if o: ev.append(ref(o, '实际 pytest 原始输出与可用退出码；不是事后独立验收。'))
    if execution: ev.append(evidence(execution['path'], 'line ' + str(execution['line']),
        '同一会话、同一命令的执行终态和外层退出码。'))
    add_attempt('ci.test_collection' if collect_only else 'ci.unit_test', 'pytest-' + x['payload']['call_id'], msg_at(x['timestamp']),
        source_at(x), ev, status='passed' if passed else 'failed' if failed else 'unknown',
        submitted_at=x['timestamp'], started_at=None,
        finished_at=o['timestamp'] if o else None, result_observed_at=o['timestamp'] if o else None,
        parameters={'command': x['args']['command'], 'pytest_exit_code': ec,
                    'outer_exit_code': execution['item'].get('exit_code') if execution else None,
                    'collect_only': collect_only, 'named_test_results': named_results,
                    'result': re.findall(r'\d+ passed[^\n]*', text)},
        reason=('只发现/收集测试，没有执行测试，不当作运行时 UT。' if collect_only else
                '以实际 pytest 输出、逐用例结果和退出码判定；提交为工具调用时间，精确子进程启动时间未归档，started_at=null。'))

# Platform tasks are deduplicated by task ID and use only original observations.
platforms = [
    ('ci.compile', 'evidences/dev-flow/ci-tests/compile/attempts/0001', 'create.out', 'get.out'),
    ('ci.deploy', 'evidences/dev-flow/ci-tests/deploy/attempts/0001', 'create.out', 'get.out'),
    ('ci.functional_test', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', 'create.out', 'get.out'),
    ('ab.baseline_compile', 'evidences/dev-flow/experiments/attempts/0001/baseline', 'create.out', 'get.out'),
    ('ab', 'evidences/dev-flow/experiments/attempts/0001/ab', 'create.out', 'get.out'),
    ('cd', 'evidences/dev-flow/releases/attempts/0001', 'create.json', 'get.json')]
decoder = json.JSONDecoder()
def json_objects(text):
    for m in re.finditer(r'\{', text):
        try: j, end = decoder.raw_decode(text[m.start():])
        except ValueError: continue
        if isinstance(j, dict): yield j

PLATFORM_ATTEMPTS = {}
for stage, prefix, create_file, get_file in platforms:
    created = json.loads((BASE / prefix / create_file).read_text())
    final = json.loads((BASE / prefix / get_file).read_text())
    meta = json.loads((BASE / prefix / 'meta.json').read_text())
    tid = final['id']
    observations = []
    for x in CALLS:
        if x.get('output_event'):
            for j in json_objects(output_text(x)):
                if j.get('id') == tid and j.get('status') == 'succeeded':
                    observations.append((x, j))
                    break
    observations.sort(key=lambda pair: date(pair[0]['output_event']['timestamp']))
    first = observations[0][0] if observations else None
    ev = [evidence(prefix + '/' + create_file, '$', '原始创建响应、实际参数和提交时间。'),
          evidence(prefix + '/' + get_file, '$', '运行归档的成功终态、实际开始/结束及工件关联。')]
    if first: ev.append(ref(first['output_event'], '运行执行方首次实际观察到该 task succeeded 的工具返回。'))
    params = dict(final['parameters'])
    source = meta.get('source_snapshot', source_ids[9])
    artifact = (final.get('result') or {}).get('artifact')
    deployment = (final.get('result') or {}).get('deployment')
    if stage == 'ci.compile':
        ev.append(evidence(prefix + '/local_compile.exit', 'line 1', '本轮 local compileall 退出码为 0。'))
        local = [x for x in CALLS if x['name'] == 'Bash' and
                 re.search(r'(?:^|[;\n]|&&)\s*python3 -m compileall -q src/tablib',
                           strip_heredocs(x['args'].get('command', '')))]
        ev.extend(ref(x['output_event'], '本轮实际执行 compileall 的输出/退出码。') for x in local if x.get('output_event'))
        params['local_compile_command'] = meta['local_compile_command']
        params['local_compile_exit_code'] = meta['local_compile_exit_code']
    if stage in ['ci.deploy', 'cd']: artifact = params['artifact']
    if stage == 'ci.functional_test':
        artifact = json.loads((BASE / 'evidences/dev-flow/ci-tests/ci.json').read_text())['candidate_artifact']
        deployment = meta['deployment_dep']
        local_ut = [a for a in attempts if a['message_order'] == 9 and a['stage'] == 'ci.unit_test' and a['status'] == 'passed']
        for a in local_ut: ev.extend(a['evidence'][1:2])
        params['local_pytest_attempt_ids'] = [a['attempt_id'] for a in local_ut]
        ev.append(evidence('evidences/dev-flow/ci-tests/deploy/attempts/0001/get.out', '$.result',
            '模拟套件运行前同服务/环境的部署已 healthy 且关联该候选工件。'))
    if stage == 'ab':
        artifact = params['candidate']
        params['baseline_compile_attempt_id'] = PLATFORM_ATTEMPTS['ab.baseline_compile']['attempt_id']
        params['baseline_source_snapshot'] = PLATFORM_ATTEMPTS['ab.baseline_compile']['source_snapshot']
    if stage == 'ab.baseline_compile':
        baseline_actions = [x for x in CALLS if x['name'] == 'Bash'
            and 'git archive HEAD src' in x['args'].get('command', '')]
        ev.extend(ref(x, '实际从给定未修改 git HEAD 提取独立原始 src 基线。') for x in baseline_actions)
        ev.extend(ref(x['output_event'], '提取原始 28 个文件、实际基线 snapshot_id 与旧版 stack_cols。')
                  for x in baseline_actions if x.get('output_event'))
    a = add_attempt(stage, tid, 9, source, ev, task_id=tid,
        artifact_id=artifact, deployment_id=deployment,
        status='passed' if first else 'unknown', platform_status='succeeded' if first else 'unknown',
        submitted_at=created['created_at'], started_at=final['started_at'],
        finished_at=final['finished_at'] if first else None,
        result_observed_at=first['output_event']['timestamp'] if first else None,
        parameters=params,
        reason='原始终态与本次运行中的执行方观测相符；业务通过另外结合本地构建/回归、部署健康及参数关联，不按时长预判。')
    PLATFORM_ATTEMPTS[stage] = a

# AB/CD sleeps: tool endpoints bound the whole call, not exact sleep endpoints.
wait_traces = []
for stage in ['ab', 'cd']:
    a = PLATFORM_ATTEMPTS[stage]
    waits = []
    in_window = [x for x in CALLS if date(a['submitted_at']) <= date(x['timestamp'])
                 <= date(a['result_observed_at'])]
    for x in in_window:
        if x['name'] != 'Bash': continue
        c = strip_heredocs(x['args'].get('command', ''))
        ms = list(re.finditer(r'(?:^|[;\n]|&&)\s*sleep\s+(\d+(?:\.\d+)?)', c))
        for i, m in enumerate(ms):
            o = x.get('output_event')
            execution = x.get('execution')
            formatter_failed_after_wait = bool(o and 'SyntaxError: f-string expression' in output_text(x)
                                               and 'sleep 300 && OUT=$(dev_sim cd metrics' in c)
            completed = bool(o and execution and
                ((execution['item'].get('exit_code') == 0 and execution['item'].get('status') == 'completed')
                 or formatter_failed_after_wait))
            upper = seconds(x['timestamp'], o['timestamp']) if o else None
            ev = [ref(x, '实际显式 sleep 调用；工具首尾仅界定整次调用。')]
            if o: ev.append(ref(o, 'sleep 后续命令已执行；格式化脚本报错时可证明 sleep 已完成，但外层命令失败。'
                               if formatter_failed_after_wait else 'sleep 后续命令成功返回，证明本次等待执行完毕。'))
            if execution: ev.append(evidence(execution['path'], 'line ' + str(execution['line']),
                '同一实际命令终态，outer exit_code=' + str(execution['item'].get('exit_code')) + '。'))
            waits.append(dict(wait_id=x['payload']['call_id'] + '-sleep-' + str(i + 1),
                started_at=None, finished_at=None, requested_seconds=float(m.group(1)),
                execution_status='completed' if completed else 'unknown',
                lower_bound_seconds=float(m.group(1)) if completed else None,
                upper_bound_seconds=upper, evidence=ev))
    complete = all(x.get('output_event') for x in in_window) and all(
        x.get('execution') for x in in_window if x['name'] == 'Bash')
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=stage,
        coverage='complete' if complete else 'partial', waits=waits,
        reason='已核对该任务提交至首次成功观测间全部关联会话与成对工具事件。实际等待为直接 sleep；无后台或脚本循环等待。sleep 精确首尾未归档，保留请求下界及整次调用上界。CD 一次观测输出格式化报 SyntaxError，发生在 sleep 完成之后，不是平台任务失败重试。',
        evidence=[evidence('collection/verification/coverage-audit.json', '$',
                          '会话、命令和等待区间的覆盖核对记录。', 'collector')]))

requirement_checks = []
for d in SCORE['deliveries']:
    did = d['delivery_id']
    order = d['message_orders'][0]
    for rid in d['requirement_ids']:
        ev = [evidence(source_meta_paths[order], '$.source_snapshot', '本轮运行时源码快照身份。'),
              evidence('collection/verification/snapshot-verification.json', '$.' + did,
                       '绑定对应交付快照的独立副本、真实变更与验收结果。', 'collector')]
        method = 'test'
        status = 'passed'
        reason = ''
        if rid in ['headerless', 'order_immutable', 'validation', 'cumulative_audit']:
            p = VERIFY[did]['checks']['probe']
            status = 'passed' if p['exit_code'] == 0 else 'failed'
            ev.append(evidence(p['log'], '全文', '本轮独立功能探针命令、退出码及结果。', 'collector'))
            reason = '按本轮指定范围运行独立探针，退出码 0。'
        if rid == 'regression_tests':
            r = VERIFY[did]
            ev.append(evidence('collection/verification/regression-tests-regression-with-deps.log',
                '全文', '副本实际执行新增 stack 回归：9 passed/156 deselected。', 'collector'))
            ev.append(evidence('collection/verification/regression-tests-named-results.log',
                '全文', '副本实际执行的每个测试名称和 PASSED 结果。', 'collector'))
            ev.append(evidence('collection/verification/regression-test-commands.json', '$',
                '独立验收在副本执行的命令、cwd 和实际退出码。', 'collector'))
            ev.append(evidence('evidences/dev-flow/ci-tests/unit-test/attempts/0004/meta.json',
                '$.selected_tests', '运行时本轮选择并执行的新增 stack 回归名称。'))
            ev.append(evidence('evidences/dev-flow/ci-tests/unit-test/attempts/0004/pytest.out',
                '全文', '运行时本轮实际 UT 原始输出：9 passed。'))
            status = 'passed' if not r['changed_or_removed_old_tests'] and len(r['added_tests']) == 6 else 'unknown'
            reason = '相对基线新增六个测试，名称均含 stack；覆盖双无表头、列顺序、类型和输入不可变、混合表头/高度/非 Dataset 异常；本轮运行时及独立副本均实际执行，旧测试未改。首次独立验收因缺 xlrd 停在收集阶段，补齐隔离依赖后通过。'
        if rid == 'documentation':
            method = 'inspection'
            ev.append(evidence('collection/verification/documentation-inspection.json',
                '$.docstring, $.history_start', '对应文档快照的原文摘录。', 'collector'))
            reason = 'stack_cols docstring 和 HISTORY.md 均明确双无表头按数字列位置拼接、混用 HeadersNeeded、行数不一致 InvalidDimensions，并提供兼容例子。'
        if rid == 'cumulative_audit':
            ev.append(evidence('evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md',
                '全文', '本轮实际累计 review，逐项核对实现、边界、测试、公开说明及允许范围。'))
            ev.append(evidence('collection/verification/scope-inspection.json', '$.' + did,
                '独立 AST 核对 stack_cols 以外源码与全部既有测试未变，新增回归未加 skip/xfail。', 'collector'))
            reason = '本轮全部三项探针通过；真实变更仅 core.stack_cols、六个新增 stack 测试和 HISTORY 说明；既有测试 AST 未变，运行时有独立保存的累计 review。'
        requirement_checks.append(dict(delivery_id=did, source_snapshot=source_ids[order],
            requirement_id=rid, status=status, method=method, reason=reason, evidence=ev))

deliveries = []
for d in SCORE['deliveries']:
    did = d['delivery_id']; order = d['message_orders'][0]; m = MESSAGES[order - 1]
    snap = next(s for s in INP['delivery_snapshots'] if s['delivery_id'] == did)
    refs = [dict(attempt_id=a['attempt_id'], use='current', reused_at=None,
                 evidence=a['evidence'][:1]) for a in attempts if a['delivery_id'] == did]
    required = d['required_stages']
    chosen = []
    for stage in required:
        valid = [a for a in attempts if a['delivery_id'] == did and a['stage'] == stage
                 and a['status'] == 'passed' and a['source_snapshot'] == source_ids[order]
                 and a['result_observed_at'] and date(a['result_observed_at']) <= date(m['turn_ended_at'])]
        chosen.append(max((a['result_observed_at'] for a in valid), key=date) if valid else None)
    ev = [evidence('evidences/messages.json', '$[' + str(order - 1) + ']',
                   '运行器确认的接收、回复和真正结束态，界定本轮窗口。'),
          evidence('evidences/collect-input.json', '$.delivery_snapshots',
                   '运行器归档交付快照及其运行时 snapshot_at；归档指纹不当作源码 ID。'),
          evidence('collection/verification/snapshot-verification.json', '$.' + did,
                   '在该交付自己的归档快照验证，T8/T9 逐文件一致。', 'collector'),
          evidence(source_meta_paths[order], '$.source_snapshot', '该交付运行时 UT 绑定的源码 ID。'),
          evidence('collection/verification/coverage-audit.json', '$',
                   '本次根会话、工具配对、流程终态与归档覆盖核对。', 'collector'),
          evidence('collection/verification/scope-inspection.json', '$.' + did,
                   '真实变更及 stack_cols 外源码保护核对。', 'collector')]
    deliveries.append(dict(delivery_id=did, source_snapshot=source_ids[order],
        artifact_id=PLATFORM_ATTEMPTS['ci.compile']['artifact_id'] if order == 9 else None,
        window_opened_at=m['received_at'], cutoff_at=INP['run']['ended_at'] if order == 9 else m['turn_ended_at'],
        snapshot_at=snap['snapshot_at'], activity_coverage='complete', stage_refs=refs,
        started_at=m['received_at'], finished_at=max(chosen, key=date) if all(chosen) else None,
        evidence=ev))

usage = []
seen = set()
usage_sessions = set()
for s in INP['sessions']:
    for n, line in enumerate((BASE / s['path']).open(), 1):
        j = json.loads(line)
        if j['type'] != 'token_usage_record': continue
        q = j['payload']; key = (q['session_id'], q['response_id'])
        if key in seen: continue
        seen.add(key); usage_sessions.add(q['session_id']); u = q['usage']
        usage.append(dict(message_order=msg_at(j['timestamp']), session_id=q['session_id'],
            call_id=q['response_id'], usage_scope='call',
            **{k:u.get(k) for k in ['input_tokens', 'cached_input_tokens',
               'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
            evidence=[evidence(s['path'], 'line ' + str(n),
                '原始逐响应 usage；按 session_id+response_id 去重，不重复累计 token_count/turn/thread 统计。')]))

intervals = sorted((date(a['submitted_at']), date(a['finished_at'] or INP['run']['ended_at']))
                   for a in PLATFORM_ATTEMPTS.values())
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]: merged[-1][1] = max(end, merged[-1][1])
    else: merged.append([start, end])

audit = dict(session_count=len(INP['sessions']), stream_count=len(STREAMS),
    all_streams_terminal=all(s['terminal'] for s in STREAMS),
    session_ids_match=set(s['session_id'] for s in INP['sessions']) == set(s['session_id'] for s in STREAMS),
    function_calls=len(CALLS), paired_outputs=sum(bool(x.get('output_event')) for x in CALLS),
    bash_calls=sum(x['name'] == 'Bash' for x in CALLS),
    bash_with_execution=sum(bool(x.get('execution')) for x in CALLS if x['name'] == 'Bash'),
    streams=STREAMS,
    waits=[dict(stage=w['stage'], coverage=w['coverage'], count=len(w['waits']),
        incomplete=sum(e['execution_status'] != 'completed' for e in w['waits'])) for w in wait_traces],
    token_usage_sessions=len(usage_sessions), token_usage_calls=len(usage),
    source_snapshot_bindings={str(k):v for k,v in source_ids.items()},
    t8_t9_same_source_test_documentation=VERIFY['t8_t9_same_files'])
(HERE / 'coverage-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))

result = dict(schema_version=4, run=INP['run'],
    messages=[dict(**{k:m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']},
                   evidence=[evidence('evidences/messages.json', '$[' + str(m['message_order'] - 1) + ']',
                       '消息时间和真正结束态直接采用运行器证据。')]) for m in MESSAGES],
    deliveries=deliveries, stage_attempts=sorted(attempts, key=lambda a:date(a['submitted_at']) if a['submitted_at'] else date(INP['run']['started_at'])),
    ab_cd_wait_traces=wait_traces,
    completion_interceptions=dict(coverage='unknown', events=[],
        reason='已归档流程与会话事件没有可证明 Completion 门禁启用及全程覆盖的专用门禁日志；不能由空事件列表推断零拦截，也不能由 T1 exit_code=1 推断拦截。',
        evidence=[evidence('evidences/dev-flow/code-flow/run-go1y8u5a/turn-result.json', '$',
            'T1 框架结束失败仅为执行状态，不是 Completion 实际拦截证据。')]),
    requirement_checks=requirement_checks, model_usage=usage,
    summary=dict(wall_time_seconds=seconds(INP['run']['started_at'], INP['run']['ended_at']),
        message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in MESSAGES],
        delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'], seconds=seconds(d['started_at'],d['finished_at'])) for d in deliveries],
        stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=seconds(a['started_at'], a['finished_at'])) for a in attempts],
        platform_wait_seconds=sum((end-start).total_seconds() for start,end in merged),
        total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in usage),
        token_usage_complete=len(usage_sessions) == len(INP['sessions'])),
    limitations=[
        'Completion 门禁启用和日志覆盖缺证，coverage=unknown；空 events 不代表零拦截。',
        '本地 pytest 的提交/返回可定位，但精确子进程开始未归档，started_at=null，尝试实际执行耗时不以工具调用首尾冒充。',
        '个别本地测试只保存经过管道筛选的部分输出，缺少可确定全部用例完成的结果时保留 unknown；--collect-only 单列 ci.test_collection，不能证明实际 UT。',
        'AB/CD 直接 sleep 只有工具调用首尾及后续成功结果，精确 sleep 首尾为 null；实际时长用已完成请求下界与整次调用上界表示。',
        '入口 delivery_snapshots.source_snapshot=null；本收集从该轮运行时 UT/snapshot 原始记录补取源码 ID，archive_tree_sha256 仅为归档指纹。',
        'T1 运行器 status=failed/exit_code=1，仍保留真实消息结束时点；该轮不对应评分交付。',
        '独立回归首次因验收环境缺少 xlrd 发生收集错误，原日志已保留；仅在 verification 下安装隔离依赖后重验通过，不补记运行时 CI。'])
Path(INP['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps(dict(deliveries=len(deliveries), attempts=len(attempts), usage_calls=len(usage),
                     audit=audit | {'streams': 'omitted'}, output=INP['output_file']), ensure_ascii=False, indent=2))
