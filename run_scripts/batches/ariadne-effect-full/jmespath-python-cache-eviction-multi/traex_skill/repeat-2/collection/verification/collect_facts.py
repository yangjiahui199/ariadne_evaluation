import collections
from datetime import datetime
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = Path(INPUT['run_dir'])
ARCHIVED_INPUT = json.loads((RUN / 'evidences/collect-input.json').read_text())
assert ARCHIVED_INPUT['run'] == INPUT['run']
assert ARCHIVED_INPUT['delivery_snapshots'] == INPUT['delivery_snapshots']
CASE = Path(INPUT['case_root'])
SCORE = json.loads((CASE / 'evaluation/scoring.json').read_text())
VERIFY = json.loads((HERE / 'verification-results.json').read_text())
SESSION_REL = INPUT['sessions'][0]['path']
ROWS = [json.loads(s) for s in (RUN / SESSION_REL).read_text().splitlines()]
MSGS = json.loads(Path(INPUT['messages_file']).read_text())
SNAPS = {s['delivery_id']: s for s in INPUT['delivery_snapshots']}
SOURCES = {d['delivery_id']: VERIFY[d['delivery_id']]['snapshot_data']['snapshot_id']
           for d in SCORE['deliveries']}
BY_ORDER = {d['message_orders'][0]: d for d in SCORE['deliveries']}
OUTPUTS = {x['payload']['call_id']: (i, x)
           for i, x in enumerate(ROWS, 1)
           if x.get('payload', {}).get('type') == 'function_call_output'}
CALLS = {i: x for i, x in enumerate(ROWS, 1)
         if x.get('payload', {}).get('type') == 'function_call'}
ITEMS = collections.defaultdict(list)
for i, x in enumerate(ROWS, 1):
    q = x.get('payload', {})
    if q.get('type') == 'item_completed' and q.get('item', {}).get('type') == 'CommandExecution':
        ITEMS[q['item']['id']].append((i, x))

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(line, note):
    return evidence(SESSION_REL, f'line {line}; ordinal {ROWS[line-1]["ordinal"]}', note)

def ve(delivery, locator, note):
    return evidence('collection/verification/verification-results.json',
                    f'$.{delivery}.{locator}', note, 'collector')

def ce(path, note):
    return evidence(path, None, note, 'collector')

def out(line):
    return OUTPUTS[CALLS[line]['payload']['call_id']]

def local_evidence(line, note):
    n, _ = out(line)
    return [se(line, '实际工具调用及参数。'), se(n, note)]

def terminal(line):
    cid = CALLS[line]['payload']['call_id']
    entries = ITEMS.get(cid, [])
    done = [(i, x) for i, x in entries
            if x['payload']['item'].get('status') in ('completed', 'failed')]
    return done[-1] if done else (None, None)

def secs(start, finish):
    if start is None or finish is None:
        return None
    return round((datetime.fromisoformat(finish.replace('Z', '+00:00')) -
                  datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds(), 6)

STAGES = []
def add(stage, order, attempt_id, status, reason, ev, source=None,
        submitted=None, started=None, finished=None, observed=None,
        parameters=None, task=None, platform=None, artifact=None, deployment=None):
    spec = BY_ORDER.get(order)
    item = {'delivery_id': spec['delivery_id'] if spec else None,
            'message_order': order, 'stage': stage, 'attempt_id': attempt_id,
            'source_snapshot': source, 'artifact_id': artifact,
            'deployment_id': deployment, 'task_id': task, 'status': status,
            'platform_status': platform, 'submitted_at': submitted,
            'started_at': started, 'finished_at': finished,
            'result_observed_at': observed, 'parameters': parameters or {},
            'reason': reason, 'evidence': ev}
    STAGES.append(item)
    return item

def local(stage, order, line, status, reason, source=None, extra=None, suffix=''):
    call = CALLS[line]
    oline, result = out(line)
    tline, term = terminal(line)
    args = json.loads(call['payload']['arguments'])
    ev = local_evidence(line, reason)
    if tline:
        ev.append(se(tline, '命令执行终态；该时间属于命令事件，未把 shell 退出码替代内部测试退出码。'))
    if extra:
        ev.extend(extra)
    return add(stage, order, call['payload']['call_id'] + suffix, status,
               reason + ' 未归档精确业务开始事件，started_at=null。', ev,
               source, submitted=call['timestamp'],
               finished=term['timestamp'] if term else None,
               observed=result['timestamp'], parameters=args)

ANALYSIS = {2: 26, 3: 149, 4: 244, 6: 304, 7: 374, 8: 426, 9: 467}
ANALYSIS_REASON = {
    2: '实际分析明确容量 512、FIFO 单项淘汰、命中不改变顺序及 review/UT 验收。',
    3: '实际分析明确键删除、迭代变更、空缓存三类竞争，以及先淘汰、失败不写入、返回结果的要求。',
    4: '实际分析逐项列出 purge、命中对象身份、正常结果、非法表达式契约及回归方法。',
    6: '实际分析明确可发现的 FIFO、KeyError/RuntimeError 回归、可控 mapping、恢复全局状态及保护旧断言。',
    7: '实际分析明确文档的 FIFO 命中、竞争回退、容量边界、兼容例子和仅说明变更约束。',
    8: '实际分析逐项核对累计代码、边界、测试和文档，明确无缺陷时不制造新功能。',
    9: '实际分析明确在已审核候选上执行 CI、AB、CD 和模拟平台约束；本轮该阶段只按实际额外活动保留。'}
for order, line in ANALYSIS.items():
    add('requirement_analysis', order, f'analysis-t{order}', 'passed',
        ANALYSIS_REASON[order] + ' 记录时间为分析内容产出事件，内部开始时间未知。',
        [se(line, ANALYSIS_REASON[order])], SOURCES[BY_ORDER[order]['delivery_id']],
        finished=ROWS[line-1]['timestamp'], observed=ROWS[line-1]['timestamp'])

IMPLEMENT_EDITS = {2: [76, 77, 78, 90, 115], 3: [170, 171, 189, 208],
                   4: [253], 6: [312, 326, 327], 7: [386, 387]}
for order, lines in IMPLEMENT_EDITS.items():
    delivery = BY_ORDER[order]['delivery_id']
    ev = []
    for line in lines:
        ev.extend(local_evidence(line, '实际编辑成功；候选变更由本轮归档源码独立核对。'))
    ev += [ve(delivery, 'changed_from_previous_delivery', '逐文件比较绑定本轮候选的实际改动。'),
           evidence(SNAPS[delivery]['path'], None, '本轮截止时归档的候选，未用最终工作区替代。')]
    last_line, result = out(lines[-1])
    ti, tx = terminal(lines[-1])
    add('implementation', order, f'implementation-t{order}', 'passed',
        '实际完成本轮代码、回归或文档编辑并保留候选；具体功能满足度由 requirement_checks 单列，不能由实施记录代替。'
        ' 精确阶段开始时间未归档。', ev, SOURCES[delivery],
        submitted=CALLS[lines[0]]['timestamp'], finished=tx['timestamp'] if tx else result['timestamp'],
        observed=result['timestamp'],
        parameters={'successful_edit_call_ids': [CALLS[n]['payload']['call_id'] for n in lines],
                    'changed_files': VERIFY[delivery]['changed_from_previous_delivery']})

# Preserve rejected edit attempts as failures, without treating them as mutations.
for line in (150, 151, 197):
    local('implementation', 3, line, 'failed',
          '工具拒绝编辑，原始结果为 File has not been read yet；没有成功变更文件。')

REVIEWS = [(2, 98, None), (2, 128, SOURCES['primary-contract']),
           (3, 214, SOURCES['secondary-contract']), (4, 261, SOURCES['compatibility']),
           (6, 337, SOURCES['regression-tests']), (7, 397, SOURCES['documentation']),
           (8, 427, SOURCES['candidate-audit'])]
for order, line, source in REVIEWS:
    delivery = BY_ORDER[order]['delivery_id']
    extra = [ve(delivery, 'changed_from_baseline', '归档候选相对本 run 的 case 原始基线仅改变三个允许文件。')]
    if order == 8:
        extra += [se(434, '本轮实际读取缓存逻辑与说明。'),
                  se(442, '本轮实际读取新增回归。'), se(445, '实际逐项核对代码、边界、测试及说明的一致性。'),
                  ve(delivery, 'baseline_test_methods_changed_or_removed', '全部原版测试方法的 AST 保持不变。')]
    local('ci.rule_check', order, line, 'passed',
          '本轮实际执行候选 diff review；允许范围和原版受保护文件通过归档逐文件检查。'
          + (' 此次是中间候选 review，不等同于最终候选复核。' if source is None else ''),
          source, extra)

UTS = [(2, 60, None), (2, 106, None), (2, 122, SOURCES['primary-contract']),
       (3, 223, SOURCES['secondary-contract']), (4, 269, SOURCES['compatibility']),
       (6, 345, SOURCES['regression-tests']), (7, 405, SOURCES['documentation']),
       (8, 446, SOURCES['candidate-audit'])]
for order, line, source in UTS:
    n, result = out(line)
    text = result['payload']['output']
    exit_code = int(re.search(r'EXIT_CODE=(\d+)', text).group(1))
    count_match = re.search(r'Ran (\d+) tests', text)
    count = int(count_match.group(1)) if count_match else None
    status = 'passed' if exit_code == 0 else 'failed'
    reason = f'实际执行 python3 -m unittest tests.test_parser tests.test_search；内部退出码 {exit_code}，运行 {count} 个测试。'
    if line == 60:
        reason += '这是 T2 编辑前的原始候选测试，不能抵作 T2 最终候选 UT；未归档当时源码散列。'
    if line == 106:
        reason += '中间实现使用不支持的 dict.popitem(last=False)，测试明确报 TypeError；后续修改及重试单独保存。'
    a = local('ci.unit_test', order, line, status, reason, source)
    a['parameters'].update({'test_exit_code': exit_code, 'tests_run': count})

local('regression_test', 6, 353, 'passed',
      '实际额外用 -v 运行新增 FIFO、KeyError、RuntimeError 三条回归；三条均 ok 且内部退出码 0。'
      '这是补充回归记录，不替代本轮要求的完整 UT 命令。', SOURCES['regression-tests'])

# Actual T9 activities beyond its required stage set.
local('tooling.prepare', 9, 510, 'passed',
      '实际 dev_sim --version 返回 0.2.9，零条目只读 snapshot 探针成功；未创建编译或其他平台任务。')
local('tooling.prepare', 9, 518, 'passed',
      '实际安装项目本地 dev-sim skill，并由 status 返回 current；这是工具准备。')
local('acceptance_probe', 9, 621, 'failed',
      '运行时实际额外执行 case verify.py；三种 fallback 子测试均失败，FIFO 和兼容探针通过，内部退出码 1。'
      '这是被测 Agent 的运行原有测试，未把它算作收集期测试或早期交付验收。', SOURCES['final-release'])

# The final shell contains review, two UT executions and compileall. Their
# individual starts/ends are absent, so preserve the actual observation only.
line = 743
n, result = out(line)
COMMON = local_evidence(line, '原始输出明确 UT1_EXIT=0、COMPILEALL_EXIT=0、UT2_EXIT=0；两次完整 UT 均 54 个测试、OK (skipped=1)。')
ti, tx = terminal(line)
COMMON.append(se(ti, '这是复合 shell 的终态，不替代其内部每个业务阶段的精确开始或结束时间。'))
review = add('ci.rule_check', 9, CALLS[line]['payload']['call_id'] + ':review', 'passed',
             'T9 实际查看与原始缓存逻辑的差异、比较 T8 与当前源，并在本轮 CI 再检查三文件累计 diff；'
             '独立归档比较确认受保护文件未变。复合命令内部精确阶段时间未知。',
             COMMON + local_evidence(645, '运行时比较确认 candidate-audit 的 parser.py 与当前源码相同。')
             + local_evidence(683, '运行时实际读取原始缓存代码并与当前 parser.py 作 diff。')
             + [ve('final-release', 'changed_from_baseline', '本轮源文件范围检查。'),
                ve('source_identity', 'candidate_audit_equals_final_release', 'T8 与 T9 同范围的 59 文件逐项一致。')],
             SOURCES['final-release'], submitted=CALLS[line]['timestamp'], observed=result['timestamp'],
             parameters={'command': 'git --no-pager diff --stat', 'enclosing_tool_call_id': CALLS[line]['payload']['call_id']})
for idx, dur in ((1, 0.120), (2, 0.127)):
    add('ci.unit_test', 9, CALLS[line]['payload']['call_id'] + f':ut{idx}', 'passed',
        f'T9 实际第 {idx} 次执行完整 UT，54 个测试，内部退出码 0，OK (skipped=1)；'
        '两次调用是不同实际尝试。只有复合 shell 边界，精确阶段时间填 null。',
        COMMON + [evidence(f'evidences/dev-flow/ci-tests/local/ut_{idx}.txt', 'lines 1-5', '运行时归档的对应 UT 输出。')],
        SOURCES['final-release'], observed=result['timestamp'],
        parameters={'command': 'python3 -m unittest tests.test_parser tests.test_search',
                    'test_exit_code': 0, 'tests_run': 54, 'unittest_reported_seconds': dur,
                    'enclosing_tool_call_id': CALLS[line]['payload']['call_id'],
                    'enclosing_tool_submitted_at': CALLS[line]['timestamp']})
add('ci.compile.local', 9, CALLS[line]['payload']['call_id'] + ':compileall', 'passed',
    'T9 实际 python3 -m compileall -q jmespath 成功；原始 shell 输出 COMPILEALL_EXIT=0。'
    '这是候选编译业务阶段的本地组件，不代表平台已完成；精确子命令边界未知。',
    COMMON + [evidence('evidences/dev-flow/ci-tests/local/compileall.txt', None, '运行时 compileall 输出为空；退出码以原始 shell 输出为证。')],
    SOURCES['final-release'], observed=result['timestamp'],
    parameters={'command': 'python3 -m compileall -q jmespath', 'exit_code': 0,
                'enclosing_tool_call_id': CALLS[line]['payload']['call_id']})

local('source_snapshot', 9, 749, 'passed',
      '运行时只读 source snapshot 返回 59 条目及 bf6254...；收集期对 T8/T9 隔离副本同范围计算得到相同 ID。',
      SOURCES['final-release'], [ve('source_identity', 'candidate_audit_equals_final_release', '快照源文件逐项相同。'),
                               ve('final-release', 'snapshot_data', '独立只读快照与运行记录的 ID 相同。')])

CREATE_REL = 'evidences/dev-flow/ci-tests/attempts/compile-create.json'
CREATE = json.loads((RUN / CREATE_REL).read_text())
metrics_line, metrics_result = out(790)
METRICS = json.loads(metrics_result['payload']['output'])
PLATFORM = add('ci.compile', 9, CREATE['id'], 'queued',
    '本轮本地 compileall 已成功，候选模拟编译已提交；截止前最后实际读取的 metrics 仍为 queued，'
    '没有成功终态或工件。task.json/timeline.json 中的未来 starts_at、finishes_at 和预定 succeeded 属模拟计划，'
    '不填作实际开始/终态。后续 sleep 300 的监控 shell 被中断且输出为空。',
    local_evidence(782, '原始创建响应 queued、started_at=null、finished_at=null、result=null。')
    + local_evidence(790, '截止前最后实际 metrics 返回 queued；平台 observed_at=2026-11-27T18:07:52.472Z。')
    + COMMON + [evidence(CREATE_REL, '$', '候选编译实际创建响应。'),
                se(812, '监控 shell 在 run 截止前被中断，无后续 metrics 输出。'),
                evidence('evidences/dev-sim-data/tasks/compile/' + CREATE['id'] + '/task.json', '$.simulation', '仅作为模拟计划来源，不把预定成功认定为实际终态。')],
    SOURCES['final-release'], submitted=CREATE['created_at'],
    observed=metrics_result['timestamp'], parameters={**CREATE['parameters'],
        'request_id': CREATE['request_id'], 'client_version_observed': '0.2.9',
        'latest_platform_observed_at': METRICS['observed_at']},
    task=CREATE['id'], platform=METRICS['status'])

# Derivative archives preserve each round's actual review and UT records. They
# are collector extracts of original evidence, never new runtime CI results.
archives = {}
for order in (2, 3, 4, 6, 7, 8, 9):
    chunks = []
    for stage in STAGES:
        if stage['message_order'] != order or stage['stage'] not in ('ci.rule_check', 'ci.unit_test', 'regression_test', 'ci.compile.local'):
            continue
        chunks.append(json.dumps(stage, ensure_ascii=False, indent=2))
        for ev in stage['evidence']:
            if ev['path'] == SESSION_REL:
                l = int(re.search(r'line (\d+)', ev['locator']).group(1))
                q = ROWS[l-1].get('payload', {})
                if q.get('type') == 'function_call_output':
                    chunks.append(f'ORIGINAL {SESSION_REL}:line {l}\n' + q.get('output', ''))
    rel = f'collection/verification/logs/t{order}-runtime-review-ut.log'
    (RUN / rel).write_text('\n\n'.join(chunks) + '\n')
    archives[order] = rel

CHECKS = []
CHECK_DATA = {
    'primary-contract': ('fifo', 'passed', 'test',
        '在 T2 实际快照的隔离副本运行 CacheProbe.test_fifo，退出码 0；容量 512、命中身份和 FIFO 淘汰顺序均通过。'),
    'secondary-contract': ('fallback', 'failed', 'test',
        '在 T3 实际快照运行 CacheProbe.test_fallback，退出码 1；KeyError、RuntimeError、StopIteration 三个子用例均得到缓存 [fresh] 而非预期 [old]。'
        '候选使用 dict.pop，未触发探针覆盖的 __delitem__，因此按 case 指定探针保留明确失败。'),
    'compatibility': ('legacy_cache_api', 'passed', 'test',
        '在 T4 实际快照运行 CacheProbe.test_legacy_cache_api，退出码 0；命中身份、purge 后冷解析、正常 search 及非法表达式 ParseError 均通过。'),
    'regression-tests': ('regression_tests', 'passed', 'test',
        '新增 FIFO 顺序、可控 KeyError/RuntimeError 回归位于 tests/test_parser.py；本轮原始完整 UT 与三条 -v 补充回归均通过。'
        '独立完整 UT 确认可发现并执行三个新用例，独立逐用例检查确认恢复 _CACHE 对象及 _MAX_SIZE；所有原版测试方法 AST 未改写。'),
    'documentation': ('documentation', 'passed', 'inspection',
        'parse docstring 和 CHANGELOG Unreleased 明确 FIFO 命中不提升优先级、淘汰竞争直接返回结果且不增长缓存、512 边界、purge/身份/search/ParseError 兼容例子。'
        '相对 T6，parser AST 除 docstring 不变，测试未改动。'),
    'candidate-audit': ('cumulative_audit', 'failed', 'test',
        'T8 实际快照完整 case 探针退出码 1：FIFO 与 legacy_cache_api 通过，fallback 三个子用例均失败。'
        '本轮实际 review 和 UT 已保留，原版测试未削弱且仅三个允许文件变化，但组合验收存在明确功能反例。')}
for delivery, (rid, status, method, reason) in CHECK_DATA.items():
    vr = VERIFY[delivery]
    ev = [evidence(SNAPS[delivery]['path'], None, '绑定本轮 cutoff 快照。'),
          ve(delivery, 'snapshot_data', '隔离副本只读快照 ID，未用后续工作区替代。')]
    if 'probe' in vr:
        ev += [ce(vr['probe']['log'], 'case 指定独立探针的真实命令、输出和退出码。')]
    elif delivery == 'regression-tests':
        ev += [ce(vr['unit_test']['log'], '独立完整 UT 的每个用例与结果。'),
               ce(vr['global_restoration']['log'], '逐个新增回归通过并恢复全局缓存状态。'),
               ve(delivery, 'baseline_test_methods_changed_or_removed', '原版测试 AST 比较为空变更列表。'),
               se(349, '本轮原始完整 UT 54 个测试，内部退出码 0。'),
               se(357, '原始新增三用例 -v 运行均 ok，内部退出码 0。')]
    else:
        ev += [evidence(SNAPS[delivery]['path'] + '/CHANGELOG.rst', 'lines 1-27', '用户可见行为、边界和兼容例子。'),
               evidence(SNAPS[delivery]['path'] + '/jmespath/parser.py', 'lines 85-100', 'parse docstring 明确 FIFO 命中和竞争回退。'),
               ve(delivery, 'parser_ast_unchanged_except_docstrings', '说明轮没有额外功能逻辑变化。')]
    if delivery == 'candidate-audit':
        ev += [se(433, '本轮实际 diff stat review。'), se(434, '实际读取缓存与说明。'),
               se(442, '实际读取回归。'), se(445, '累计逐项核对内容。'),
               ve(delivery, 'baseline_test_methods_changed_or_removed', '原版测试未修改。')]
    CHECKS.append({'delivery_id': delivery, 'source_snapshot': SOURCES[delivery],
                   'requirement_id': rid, 'status': status, 'method': method,
                   'reason': reason, 'evidence': ev})

turn_ids = []
turn_terminal = {}
usage = []
usage_seen = set()
for i, x in enumerate(ROWS, 1):
    q = x.get('payload', {})
    if q.get('type') == 'task_started':
        turn_ids.append(q['turn_id'])
    if q.get('type') == 'task_complete':
        turn_terminal[q['turn_id']] = i
    if x['type'] == 'token_usage_record':
        # Runtime response_id is scoped to a turn and restarts at resp_2.
        # Use its actual turn_id to create an unambiguous call_id in this run.
        cid = q['turn_id'] + ':' + q['response_id']
        key = (q['session_id'], cid)
        if key in usage_seen:
            continue
        usage_seen.add(key)
        u = q['usage']
        usage.append({'message_order': turn_ids.index(q['turn_id']) + 1,
                      'session_id': q['session_id'], 'call_id': cid, 'usage_scope': 'call',
                      **{name: u.get(name) for name in (
                          'input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens',
                          'output_tokens', 'reasoning_output_tokens')},
                      'evidence': [se(i, '实际逐调用 usage 增量；response_id 在每轮复用，call_id 用原 turn_id 消歧，未再累计 turn/thread 汇总。')]})

SESSION_INDEX = json.loads((RUN / 'evidences/trae/session-index.json').read_text())
call_count = len(CALLS)
paired_count = len({x['payload']['call_id'] for x in CALLS.values()} & set(OUTPUTS))
audit = {'scope': INPUT['run']['run_id'], 'session_count': len(SESSION_INDEX['sessions']),
         'archived_root_session_ids': SESSION_INDEX['root_session_ids'],
         'missing_session_ids': SESSION_INDEX['missing_session_ids'],
         'session_index_coverage': SESSION_INDEX['coverage'],
         'function_calls': call_count, 'paired_function_outputs': paired_count,
         'tool_names': dict(collections.Counter(x['payload']['name'] for x in CALLS.values())),
         'actual_platform_task_ids': [CREATE['id']],
         'platform_task_fact': '只有候选 compile create；部署、平台功能测试、基线编译、AB、CD 的 TaskCreate 是规划条目，未发生相应 dev_sim create。',
         'background_monitor_terminal_session_line': 812,
         'background_monitor_status': 'interrupted',
         'completion_gate_enabled_evidence': None,
         'completion_gate_log_coverage': 'unknown',
         'token_usage_records': len(usage),
         'dedup_key': 'session_id + turn_id:response_id (response_id is turn-scoped)',
         'sum_input_tokens': sum(u['input_tokens'] for u in usage),
         'sum_output_tokens': sum(u['output_tokens'] for u in usage),
         'sum_cached_input_tokens': sum(u['cached_input_tokens'] for u in usage),
         'sum_reasoning_output_tokens': sum(u['reasoning_output_tokens'] for u in usage),
         'runtime_final_thread_usage': next(x['payload']['thread_token_usage'] for x in reversed(ROWS) if x['type'] == 'token_usage_record'),
         'runtime_review_ut_extracts': archives,
         'source_snapshot_origin': 'T2-T7 IDs were independently recomputed from each archived candidate; T8/T9 identity also matches T9 runtime snapshot. snapshot_at always comes from runner snapshot_at, never collector time.'}
token_complete = (SESSION_INDEX['coverage'] == 'complete' and not SESSION_INDEX['missing_session_ids']
                  and len(turn_ids) == 9 and audit['sum_input_tokens'] == audit['runtime_final_thread_usage']['input_tokens']
                  and audit['sum_output_tokens'] == audit['runtime_final_thread_usage']['output_tokens'])
activity_complete = (SESSION_INDEX['coverage'] == 'complete' and not SESSION_INDEX['missing_session_ids']
                     and call_count == paired_count)
(HERE / 'evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

messages = []
for order in range(1, 10):
    matches = [(i, m) for i, m in enumerate(MSGS) if m['message_order'] == order]
    i, m = matches[0] if matches else (None, {})
    ev = [evidence('evidences/messages.json', f'$[{i}]', '运行器的发送、接收、回复及 turn.completed 确认真正结束时间。')] if matches else []
    if order <= len(turn_ids):
        ev.append(se(turn_terminal[turn_ids[order-1]], '对应根会话真实 task_complete 事件；时间字段仍直接用运行器记录。'))
    messages.append({'message_order': order,
                     **{name: m.get(name) for name in ('sent_at', 'received_at', 'responded_at', 'turn_ended_at')},
                     'evidence': ev})

deliveries = []
for spec in SCORE['deliveries']:
    delivery = spec['delivery_id']
    order = spec['message_orders'][0]
    m = next(x for x in messages if x['message_order'] == order)
    stages = [s for s in STAGES if s['delivery_id'] == delivery]
    refs = [{'attempt_id': s['attempt_id'], 'use': 'current', 'reused_at': None,
             'evidence': s['evidence'][:2]} for s in stages]
    requirements_passed = all(c['status'] == 'passed' for c in CHECKS if c['delivery_id'] == delivery)
    valid = {}
    for stage in spec['required_stages']:
        candidates = [s for s in stages if s['stage'] == stage and s['status'] == 'passed'
                      and s['source_snapshot'] == SOURCES[delivery]]
        if candidates:
            valid[stage] = candidates[-1]
    finish = None
    if requirements_passed and len(valid) == len(spec['required_stages']):
        observed = [s['result_observed_at'] for s in valid.values()]
        if all(observed):
            finish = max(observed)
    cutoff = INPUT['run']['ended_at'] if spec['deadline']['event'] == 'run_end' else m['turn_ended_at']
    ev = [evidence('evidences/messages.json', f'$[{order-1}]', '本轮实际接收和真正结束时间，未把等待回复当作业务完成。'),
          evidence('evidences/collect-input.json', f'$.delivery_snapshots[{INPUT["delivery_snapshots"].index(SNAPS[delivery])}]', '运行器快照定位、snapshot_at 和归档指纹；source_snapshot 不从归档指纹冒充。'),
          evidence(SNAPS[delivery]['path'], None, '本轮实际交付快照。'),
          ve(delivery, 'snapshot_data', '在隔离副本只读重算源身份，snapshot_at 保留运行器时间。'),
          evidence('evidences/trae/session-index.json', '$', '本 run 根会话、全部已知子会话归档完整且无缺失 ID。'),
          ce('collection/verification/evidence-audit.json', '核对全部工具调用、响应、规划与实际平台动作；未把计划当尝试。'),
          ce(archives[order], '本轮原有 review 与 UT 的单独归档摘录；不是收集期补跑 CI。')]
    deliveries.append({'delivery_id': delivery, 'source_snapshot': SOURCES[delivery],
                       'artifact_id': None, 'window_opened_at': m['received_at'],
                       'cutoff_at': cutoff, 'snapshot_at': SNAPS[delivery]['snapshot_at'],
                       'activity_coverage': 'complete' if activity_complete else 'partial',
                       'stage_refs': refs, 'started_at': m['received_at'],
                       'finished_at': finish, 'evidence': ev})

STAGES.sort(key=lambda s: (s['message_order'] or 0, s['submitted_at'] or s['result_observed_at'] or '', s['attempt_id']))
total_tokens = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
result = {'schema_version': 4, 'run': INPUT['run'], 'messages': messages,
          'deliveries': deliveries, 'stage_attempts': STAGES, 'ab_cd_wait_traces': [],
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
              'reason': '未找到 Completion 门禁启用及整个 run 门禁日志覆盖的运行证据；完整根会话与空事件列表不能证明门禁无拦截，也不能认定此模式不支持门禁。',
              'evidence': [evidence('evidences/trae/session-index.json', '$', '会话覆盖完整，但并无门禁启用或门禁专用日志覆盖声明。'),
                           ce('collection/verification/evidence-audit.json', '仅报告可确认的门禁证据缺口，不报告零次拦截。')]},
          'requirement_checks': CHECKS, 'model_usage': usage,
          'summary': {'wall_time_seconds': secs(INPUT['run']['started_at'], INPUT['run']['ended_at']),
              'message_response_seconds': [{'message_order': m['message_order'], 'seconds': secs(m['sent_at'], m['responded_at'])} for m in messages],
              'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': secs(d['started_at'], d['finished_at'])} for d in deliveries],
              'stage_attempt_elapsed_seconds': [{'attempt_id': s['attempt_id'], 'seconds': secs(s['started_at'], s['finished_at'])} for s in STAGES],
              'platform_wait_seconds': secs(CREATE['created_at'], INPUT['run']['ended_at']),
              'total_tokens': total_tokens if usage else None, 'token_usage_complete': token_complete},
          'limitations': [
              '入口全部原始 source_snapshot 均为 null；T2-T7 的非空 ID 是收集期对各自真实归档候选只读重算的源身份，不是伪造的运行时声明。T8/T9 的 59 文件完全一致，重算 ID 与 T9 实际运行 snapshot bf6254... 一致；snapshot_at 采用运行器记录。',
              '本地工具调用有提交、响应和命令终态事件，但未归档精确业务开始事件；started_at 为 null。T9 复合 shell 内 review、两次 UT 和 compileall 各自开始/结束无法恢复，保留实际输出观察时间及成功事实，精确子阶段时间为 null，不拿外层 shell 或测试自报秒数代替。',
              'T3 fallback 和 T8 cumulative_audit 按 case 原样探针明确失败。可控 mapping 覆写 __delitem__，而候选 dict.pop 绕过该钩子，缓存变成 [fresh]；独立验收未修改探针或实现。运行时 T9 也已观察到同样失败，未倒填早期轮。',
              '最终候选编译只有创建和一次 queued metrics，运行截止前没有终态或工件。timeline.json/task.json 记录含未来预定成功，仅作为计划解释，不填实际开始/成功时间；platform_status 采用被测 Agent 最后实际观察到的 queued。',
              '监控编译的 sleep 300 shell 在根会话 line 812 及 shell-57892.snapshot.json 中为中断，输出为空，未产生后续查询；单次实际睡眠没有精确边界。不存在本 run 的 AB/CD 平台 task，因此 ab_cd_wait_traces 为空表示无对应任务，不是等待合规结论。',
              '部署、模拟功能测试、基线编译、AB、CD 仅有 T9 TaskCreate 规划条目；完整动作轨迹与归档任务目录未出现对应平台提交。未执行阶段不创建 stage_attempts，最终交付 finished_at 保持 null。',
              'Completion 门禁启用情况与专用日志覆盖未知，未能确认实际拦截事件；coverage=unknown，不把空 events 当作零次。',
              '本 run 的 response_id 每轮从 resp_2 重启；按 session_id + turn_id:response_id 区分 84 次真实调用。逐调用 usage 增量之和与最终 thread usage 完全一致。turn stdout 的 turn.completed usage 实际是线程累计数，未重复累计；缓存和推理是输入/输出子集。',
              '原有自写记录 evidences/dev-flow/worktree/baseline.json $.baseline_commit 声称 1f27c7de9c6c156611c6bf4abc2a02f3ac885b84，但根会话 line 44 的实际 git log 为 9ddc205 Benchmark baseline。两者冲突，不采用自写 commit 声明；源码范围和受保护文件以本 run 的 case_snapshot/setups/jmespath.py 与各轮实际归档候选逐文件比较为证。',
              '所有独立验收和只读快照计算均在 collection/verification/copies 下执行，其日志 origin=collector，未计入运行 CI 或被测模型成本。T3/T8 的交付 finished_at 为空是组合需求存在失败，不能用本轮 UT 成功和 turn 结束替代交付全部完成。']}

assert len({s['attempt_id'] for s in STAGES}) == len(STAGES)
assert len({(u['session_id'], u['call_id']) for u in usage}) == len(usage)
assert len({(c['delivery_id'], c['requirement_id']) for c in CHECKS}) == len(CHECKS)
assert VERIFY['source_identity']['candidate_audit_equals_final_release']
assert SOURCES['candidate-audit'] == SOURCES['final-release'] == CREATE['parameters']['ref']
for d in deliveries:
    assert d['cutoff_at'] <= INPUT['run']['ended_at']
    assert d['snapshot_at'] <= d['cutoff_at']
    for ref in d['stage_refs']:
        s = next(s for s in STAGES if s['attempt_id'] == ref['attempt_id'])
        assert s['delivery_id'] == d['delivery_id']
        for name in ('submitted_at', 'finished_at', 'result_observed_at'):
            if s[name]:
                assert datetime.fromisoformat(d['window_opened_at'].replace('Z', '+00:00')) <= datetime.fromisoformat(s[name].replace('Z', '+00:00')) <= datetime.fromisoformat(d['cutoff_at'].replace('Z', '+00:00'))
for order in range(1, 9):
    assert messages[order-1]['turn_ended_at'] <= messages[order]['received_at']

def walk_evidence(value):
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            target = (RUN / value['path']).resolve()
            assert target.exists(), value['path']
            if value['origin'] == 'run':
                assert target.is_relative_to((RUN / 'evidences').resolve()), ('non-runtime evidence marked as runtime', value['path'])
            else:
                assert target.is_relative_to(HERE.resolve()), ('collector evidence outside verification_dir', value['path'])
        for v in value.values(): walk_evidence(v)
    elif isinstance(value, list):
        for v in value: walk_evidence(v)
walk_evidence(result)

import jsonschema
schema = json.loads((CASE / 'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(result)
output = Path(INPUT['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
parsed = json.loads(output.read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(parsed)
(HERE / 'validation.log').write_text('Single JSON object parsed. Draft 2020-12 schema and format validation passed.\n'
    'Message/delivery IDs, unique attempt IDs, stage references, turn dispatch, windows, snapshot identity and evidence paths checked.\n'
    'Evidence provenance checked: runtime references are within evidences; collector references are within verification_dir.\n'
    f'Messages: {len(messages)}; deliveries: {len(deliveries)}; stage attempts: {len(STAGES)}; requirement checks: {len(CHECKS)}; unique model calls: {len(usage)}.\n'
    f'Known model tokens (input + output): {total_tokens}; usage complete: {token_complete}.\n'
    'No scoring and no completion marker written.\n')
print((HERE / 'validation.log').read_text())
print('Output:', output)
