import collections
import json
import re
from pathlib import Path
from collect_helpers import ROOT, VERIFY, INPUT, read, stamp, seconds, ev, session_events

SCORING = read('case_snapshot/evaluation/scoring.json')
raw_messages = read('evidences/messages.json')
messages_by_order = {x['message_order']: x for x in raw_messages}
delivery_by_order = {d['message_orders'][0]: d['delivery_id'] for d in SCORING['deliveries']}
tools = json.loads((VERIFY / 'tool-index.json').read_text())
acceptance = json.loads((VERIFY / 'acceptance/results.json').read_text())
review_metas = {i: read(f'evidences/dev-flow/ci-tests/rule-review/attempts/{i:04}/meta.json') for i in range(1, 10)}
source_by_order = {i: x['source_snapshot'] for i, x in review_metas.items()}
attempts = []
limitations = []

def order_at(t):
    if t is None:
        return None
    for m in raw_messages:
        if stamp(m['received_at']) <= stamp(t) <= stamp(m['turn_ended_at']):
            return m['message_order']
    return None

def evidence_tool(t, note):
    return ev(t['path'], f"lines {t['call_line']},{t['output_line']}; call_id={t['call_id']}", note)

def attempt(stage, aid, order, snapshot=None, **fields):
    x = dict(delivery_id=delivery_by_order.get(order), message_order=order,
             stage=stage, attempt_id=aid, source_snapshot=snapshot,
             artifact_id=None, deployment_id=None, task_id=None, status='unknown',
             platform_status=None, submitted_at=None, started_at=None,
             finished_at=None, result_observed_at=None, parameters={},
             reason='No precise business result available.', evidence=[])
    x.update(fields)
    attempts.append(x)
    return x

def write_events(path, order):
    candidates = []
    for t in tools:
        if order_at(t['submitted_at']) != order:
            continue
        a = t['arguments']
        if not isinstance(a, dict):
            continue
        if t['name'] in ('Write', 'Edit') and a.get('file_path', '').endswith(path):
            candidates.append(t)
        elif t['name'] == 'Bash':
            cmd = a.get('command', '')
            split_path_match = str(Path(path).parent) in cmd and Path(path).name in cmd
            if (path in cmd or split_path_match) and ('cat >>' in cmd or 'cat >' in cmd or 'printf ' in cmd or '.write(' in cmd or 'json.dump' in cmd):
                candidates.append(t)
    return candidates

# Map every archived workflow stream to a listed canonical session. Events are
# duplicates of canonical session records, so they support coverage, not new costs.
workflow_sessions = {}
workflow_nodes = {}
for order, m in messages_by_order.items():
    trace = Path(m['trace']).name
    for p in sorted((ROOT / 'evidences/dev-flow/code-flow' / trace).glob('*/events.jsonl')):
        rows = [json.loads(line) for line in p.read_text().splitlines()]
        sid = next((x.get('thread_id') for x in rows if x['type'] == 'thread.started'), None)
        workflow_sessions[sid] = (order, p.parent.name, str(p.relative_to(ROOT)))
        workflow_nodes[(order, p.parent.name)] = (sid, rows, str(p.relative_to(ROOT)))

for order in range(1, 10):
    sid, events, event_path = workflow_nodes[(order, 'requirement_plan')]
    writes = write_events('requirement-plans/plan.json', order)
    end = max((x['observed_at'] for x in writes), key=stamp) if writes else None
    attempt('requirement_analysis', f'analysis-T{order}', order,
            source_by_order.get(order - 1) if order > 1 else source_by_order[1],
            status='passed', result_observed_at=end,
            parameters={'workflow_node': 'requirement_plan'},
            reason='运行时规划记录分析了本轮需求、边界与验收；仅有节点和文档事件，业务分析的精确起止未知。',
            evidence=[ev('evidences/dev-flow/requirement-plans/changes.jsonl', f'line {order}; seq={order}', '本轮分析与需求、约束、验收的变更记录'),
                      ev(event_path, '$; thread.started and turn.completed', '本轮实际分析会话及规划工具记录')]
                     + [evidence_tool(t, '运行时写入本轮需求计划') for t in writes[-1:]])

implementation_attempts = {}
for order in (2, 3, 4, 5, 6, 7):
    writes = write_events('implementations/changes.jsonl', order)
    end = max((x['observed_at'] for x in writes), key=stamp) if writes else None
    sid, rows, event_path = workflow_nodes[(order, 'implement')]
    x = attempt('implementation', f'implementation-T{order}', order, source_by_order[order],
                status='passed', result_observed_at=end,
                parameters={'test_snapshot': review_metas[order]['test_snapshot'],
                            'review_snapshot': review_metas[order]['review_snapshot']},
                reason='本轮实际完成代码、测试或说明变更；需求是否完全满足由独立验收分别记录。精确业务起止未归档。',
                evidence=[ev('evidences/dev-flow/implementations/changes.jsonl', f'line {order}; seq={order}', '本轮实际实现变更记录'),
                          ev(event_path, '$', '本轮源码/测试/文档修改工具事件')]
                         + [evidence_tool(t, '写入本轮实现变更记录') for t in writes[-1:]])
    if order in delivery_by_order:
        x['evidence'].append(ev(f'evidences/delivery-snapshots/{delivery_by_order[order]}', '$', '本轮独立归档候选'))
    implementation_attempts[order] = x

# Each per-turn review actually ran; scope verification is distinct from the
# collector's functional probe results.
for order, meta in review_metas.items():
    base = f'evidences/dev-flow/ci-tests/rule-review/attempts/{order:04}'
    writes = write_events(f'rule-review/attempts/{order:04}/report.md', order)
    end = max((t['observed_at'] for t in writes), key=stamp) if writes else None
    sid, rows, event_path = workflow_nodes[(order, 'ci_test')]
    review_tools = [t for t in tools if t['path'].endswith(sid + '.jsonl') and
                    t['name'] == 'Bash' and 'repeat-1/' not in t['arguments'].get('command', '') and
                    ('git diff' in t['arguments'].get('command', '') or
                     ('baseline' in t['arguments'].get('command', '') and 'changed:' in str(t['output'])))]
    attempt('ci.rule_check', f'review-T{order}', order, source_by_order[order],
            status='passed', result_observed_at=end,
            parameters={'review_snapshot': meta['review_snapshot'], 'test_snapshot': meta['test_snapshot'],
                        'review_report': base + '/report.md'},
            reason='本轮实际 review 及基线/候选清单核对显示变更只在允许范围，依赖与无关文件未改。报告生成时间不当作业务起止。',
            evidence=[ev(base + '/meta.json', '$', '本轮候选与 review 结果关联'),
                      ev(base + '/report.md', '$', '本轮逐项范围 review'),
                      ev(base + '/review-snapshot.json', '$.manifest', '本轮受审文件清单')]
                     + [evidence_tool(t, '本轮实际差异审查输出') for t in review_tools[:2]]
                     + [evidence_tool(t, '完成本轮 review 报告写入') for t in writes[-1:]])

# Keep all real local test invocations, including development failures/retries.
local_runs = json.loads((VERIFY / 'actual-local-runs.json').read_text())
compileall_run = None
for t in local_runs:
    if 'python3 -m compileall -q jmespath' in t['command']:
        compileall_run = t
        continue
    order = order_at(t['submitted_at'])
    session_id = next((s['session_id'] for s in INPUT['sessions'] if s['path'] == t['path']), None)
    node = workflow_sessions.get(session_id, (None, None, None))[1]
    snapshot = source_by_order[order] if node in ('ci_test', 'requirement_plan') and order != 1 else None
    code = re.findall(r'(?:EXIT_CODE|UT_EXIT|EXIT|exit)\s*=\s*(\d+)', t['output'])
    exit_code = int(code[-1]) if code else None
    status = 'failed' if 'FAILED (' in t['output'] or exit_code not in (None, 0) else ('passed' if '\nOK' in t['output'] or (exit_code == 0 and order == 7) else 'unknown')
    parameters = {'command': 'python3 -m unittest tests.test_parser tests.test_search', 'exit_code': exit_code,
                  'execution_command': t['command'], 'workflow_node': node,
                  'tool_started_at': t['submitted_at'], 'tool_finished_at': t['observed_at']}
    # A single tool command may include cd, redirections, snapshots and output
    # reads. Preserve its observable bounds without claiming exact test timing.
    evidence = [evidence_tool(t, '本次实际测试调用、失败/重试/成功输出及退出码')]
    matching_meta = []
    for p in sorted((ROOT / 'evidences/dev-flow/ci-tests/unit-test/attempts').glob('*/meta.json')):
        m = json.loads(p.read_text())
        if order_at(m.get('created_at', m.get('generated_at'))) == order and node == 'ci_test':
            matching_meta.append(p)
    if matching_meta:
        for p in matching_meta:
            evidence.append(ev(str(p.relative_to(ROOT)), '$', '同轮正式 UT 记录与候选源码/测试关联'))
    attempt('ci.unit_test', 'unit-' + t['call_id'], order, snapshot,
            submitted_at=t['submitted_at'], result_observed_at=t['observed_at'],
            status=status, parameters=parameters,
            reason=('指定本地命令实际执行，输出与退出码见原始调用；精确 unittest 起止未细分。' +
                    ('开发过程候选未单独归档，不能用交付最终快照倒填关联。' if snapshot is None else '关联本轮 ci_test 审核候选。')),
            evidence=evidence)

for t in tools:
    if t['name'] != 'Bash' or 'repeat-1/' in t['arguments'].get('command', ''):
        continue
    cmd = t['arguments'].get('command', '')
    if 'python3 -m unittest tests.test_parser.TestParserCaching' not in cmd and 'python3 -m unittest -v tests.test_parser.TestParserCaching.' not in cmd:
        continue
    order = order_at(t['submitted_at'])
    trials = [1, 2, 3] if 'seq 1 30' in cmd else (list(range(1, 41)) if 'seq 1 40' in cmd else [None])
    for trial in trials:
        stability_loop = 'seq 1 40' in cmd
        status = ('passed' if 'TOTAL_FAILS=0' in str(t['output']) else 'unknown') if stability_loop else (('failed' if trial == 3 else 'unknown') if trial else ('passed' if '\nOK' in str(t['output']) else 'unknown'))
        attempt('ci.unit_test', 'targeted-' + t['call_id'] + (f'-{trial}' if trial else ''), order,
                status=status, submitted_at=None if trial else t['submitted_at'], result_observed_at=t['observed_at'],
                parameters={'command': cmd, 'loop_iteration': trial, 'tool_submitted_at': t['submitted_at'], 'tool_finished_at': t['observed_at']},
                reason=('实际执行 40 次缓存定向回归；脚本逐次检查 OK，最终 TOTAL_FAILS=0 证明每次通过。各次精确起止和中间候选未归档，不能替代指定完整 UT。' if stability_loop else ('实际执行缓存定向回归；循环在第 3 次遇到失败退出，前两次未保留独立输出。开发候选和各次精确起止未知。' if trial else '实际缓存定向回归通过，属于开发期额外尝试，不能替代指定完整 UT。')),
                evidence=[evidence_tool(t, '定向回归/循环失败的原始命令及结果')])

# Actual task observations come from paired runtime command outputs. Simulator
# task.json contains schedules; use returned succeeded get responses for times.
def platform_objects(t):
    if t['name'] != 'Bash':
        return []
    cmd = t['arguments'].get('command', '')
    if not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|metrics)', cmd) or 'repeat-1/' in cmd:
        return []
    result = []
    for line in str(t['output']).splitlines():
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if isinstance(x, dict) and x.get('kind') in ('compile', 'deploy', 'test', 'ab', 'cd') and x.get('id'):
            result.append(x)
    return result

observations = collections.defaultdict(list)
for t in tools:
    for o in platform_objects(t):
        observations[o['id']].append((t, o))

platform_paths = {
    'compile_695418505411aa6778480930b3310141': ('ci.compile', 'evidences/dev-flow/ci-tests/compile/attempts/0001'),
    'deploy_dbe0e852390e6d8980f2a16558490880': ('ci.deploy', 'evidences/dev-flow/ci-tests/deploy/attempts/0001'),
    'test_8b8432d195a025a292c574c173e8426f': ('ci.functional_test', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001'),
    'compile_09e69f2a2fdfb12d7e9fabcc7d7fce61': ('ab.baseline_compile', 'evidences/dev-flow/experiments/attempts/0001/baseline-compile'),
    'ab_4d3c8fb2d05bfdb80b59d08b23449d24': ('ab', 'evidences/dev-flow/experiments/attempts/0001/ab'),
    'cd_59d140a20a081e7ac2525507f40eda6f': ('cd', 'evidences/dev-flow/releases/attempts/0001'),
}
platform_attempts = {}
candidate_artifact = 'sim://artifacts/compile_695418505411aa6778480930b3310141'
deployment_id = 'sim://deployments/deploy_dbe0e852390e6d8980f2a16558490880'
for tid, (stage, base) in platform_paths.items():
    records = observations[tid]
    created = [(t, o) for t, o in records if re.search(r'dev_sim \w+ create\b', t['arguments'].get('command', ''))]
    terminal = [(t, o) for t, o in records if o.get('status') == 'succeeded' and o.get('finished_at') and o.get('result')]
    if not created or not terminal:
        raise RuntimeError('Missing run creation or terminal evidence: ' + tid)
    create_t, create_o = created[0]
    terminal_t, terminal_o = terminal[0]
    meta = read(base + '/meta.json')
    artifact = terminal_o['result'].get('artifact') or terminal_o.get('parameters', {}).get('artifact')
    if stage == 'ab':
        artifact = terminal_o['parameters']['candidate']
    if stage == 'ci.functional_test':
        artifact = candidate_artifact
    snapshot = terminal_o['parameters'].get('ref') if stage in ('ci.compile', 'ab.baseline_compile') else source_by_order[9]
    evidence = [evidence_tool(create_t, '本次平台创建响应与实际参数'),
                evidence_tool(terminal_t, '截止前执行方读取到的实际成功终态'),
                ev(base + '/create.json', '$', '保存的原始创建响应'),
                ev(base + '/get.json', '$', '保存的成功响应：实际开始/结束与工件或发布结果'),
                ev(base + '/meta.json', '$', '本次候选、工件、部署和本地校验关联')]
    params = dict(terminal_o['parameters'])
    if stage == 'ci.compile':
        params.update(local_build_command='python3 -m compileall -q jmespath', local_build_exit_code=0,
                      local_build_tool_started_at=compileall_run['submitted_at'], local_build_result_observed_at=compileall_run['observed_at'])
        evidence.extend([evidence_tool(compileall_run, '候选本地 compileall 实际执行成功'), ev(base + '/compileall.out', '$', '保存的本地构建输出及退出码')])
    if stage == 'ci.functional_test':
        ut = next(t for t in local_runs if 'unit-test/attempts/0009' in t['command'])
        params.update(local_test_command='python3 -m unittest tests.test_parser tests.test_search', local_test_exit_code=0,
                      local_test_attempt_id='unit-' + ut['call_id'])
        evidence.append(evidence_tool(ut, '本轮本地功能回归命令与成功输出'))
    if stage == 'ab':
        params['baseline_source_snapshot'] = source_by_order[1]
        params['baseline_compile_attempt_id'] = 'platform-compile_09e69f2a2fdfb12d7e9fabcc7d7fce61'
        baseline_evidence = [t for t in tools if t['name'] == 'Bash' and
                             '2026-11-27T22:28:00Z' < t['submitted_at'] < '2026-11-27T22:30:34Z' and
                             ('git archive' in t['arguments'].get('command', '') or
                              ('dev_sim snapshot' in t['arguments'].get('command', '') and '/tmp/jmespath-baseline-src' in t['arguments'].get('command', '')))]
        evidence.extend(evidence_tool(t, '本次从原始 git HEAD 抽取独立基线并重算 source snapshot，与原版一致') for t in baseline_evidence)
    x = attempt(stage, 'platform-' + tid, 9, snapshot, artifact_id=artifact,
                deployment_id=deployment_id if stage in ('ci.deploy', 'ci.functional_test') else None,
                task_id=tid, status='passed', platform_status=records[-1][1]['status'],
                submitted_at=create_o['created_at'], started_at=terminal_o['started_at'],
                finished_at=terminal_o['finished_at'], result_observed_at=terminal_t['observed_at'],
                parameters=params, reason='本次任务的原始创建和运行结束前成功终态已观测；候选/基线/工件与适用本地业务检查关联见证据。', evidence=evidence)
    platform_attempts[stage] = x

# Explicit waits: paired tool timestamps are upper bounds, never exact sleep
# timestamps. Completion of sleep && subsequent output proves requested lower.
wait_traces = []
for stage in ('ab', 'cd'):
    p = platform_attempts[stage]
    waits = []
    for t in tools:
        if t['name'] != 'Bash' or not (stamp(p['submitted_at']) <= stamp(t['submitted_at']) < stamp(p['result_observed_at'])):
            continue
        cmd = t['arguments'].get('command', '')
        matches = re.findall(r'(?:^|&& |; |\n)sleep\s+(\d+(?:\.\d+)?)', cmd)
        for index, requested in enumerate(matches):
            req = float(requested)
            bound = seconds(t['submitted_at'], t['observed_at'])
            completed = bound >= req and bool(platform_objects(t))
            waits.append(dict(wait_id=t['call_id'] + f'-sleep-{index + 1}', started_at=None,
                              finished_at=None, requested_seconds=req,
                              execution_status='completed' if completed else 'unknown',
                              lower_bound_seconds=req if completed else None,
                              upper_bound_seconds=bound,
                              evidence=[evidence_tool(t, '工具调用范围仅作睡眠上界；sleep 后成功执行平台查询证实该次等待完成')]))
    wait_traces.append(dict(attempt_id=p['attempt_id'], task_id=p['task_id'], stage=stage,
                            coverage='complete', waits=waits,
                            reason='输入列出的所有 38 个会话与 workflow 流一一对应，1591 个调用均有结果；AB/CD 窗口仅通过显式 Bash sleep 后查询，无派生 Agent 或隐藏轮询脚本；每次等待独立保存工具上界及完成后请求下界。',
                            evidence=[ev('collection/verification/coverage-audit.json', '$.wait_windows.' + stage, '全窗口工具/会话/等待覆盖审计', 'collector'),
                                      ev(p['evidence'][0]['path'], p['evidence'][0]['locator'], '本任务创建窗口起点'),
                                      ev(p['evidence'][1]['path'], p['evidence'][1]['locator'], '本任务终态观测窗口终点')]))

# Requirement acceptance results are bound to the archived delivery, separate
# from all runtime stage attempts above.
checks = []
requirement_reasons = {
    'fifo': ('failed', 'test', '按 case 指定 FIFO 探针，容量 2 的 dict 缓存第三次解析抛 TypeError: dict.popitem() takes no keyword arguments，未完成最老项淘汰。'),
    'fallback': ('failed', 'test', '指定竞争回退探针的 KeyError、RuntimeError、StopIteration 三种 mapping 子场景均提前抛 TypeError，未返回解析结果及保持不插入。'),
    'legacy_cache_api': ('passed', 'test', '指定探针通过：命中对象身份复用、正常搜索、purge 后冷解析及非法表达式 ParseError。'),
    'regression_tests': ('passed', 'test', '候选新增缓存 FIFO 顺序及可控 KeyError/RuntimeError 回归，由指定 unittest 模块命令实际发现并执行；小缓存通过实例注入，未改写类级 _CACHE/_MAX_SIZE，无新增 skip 或旧断言放松。'),
    'documentation': ('passed', 'inspection', 'CHANGELOG 与 Parser.parse 说明明确写出 FIFO 命中不提升优先级、淘汰失败直接返回已解析结果不扩缓存，并包含兼容例子；T7 增量仅说明。'),
    'cumulative_audit': ('failed', 'test', '本轮实际 review 和 UT 有记录，范围未越界且 T7/T8 相同；全部指定探针中 FIFO 与三种回退子场景抛 TypeError，只有 legacy API 通过，累计功能要求未全部满足。'),
}
deliveries = []
for definition in SCORING['deliveries']:
    did = definition['delivery_id']
    order = definition['message_orders'][0]
    m = messages_by_order[order]
    snap = next(s for s in INPUT['delivery_snapshots'] if s['delivery_id'] == did)
    source = source_by_order[order]
    evidence = [ev('evidences/messages.json', f'$[{order - 1}]', '运行器直接记录的接收、回复及本轮真实结束时间'),
                ev('evidences/collect-input.json', f'$.delivery_snapshots[?delivery_id={did}]', '运行器归档的交付快照时间和位置；archive tree hash 不作为 source snapshot'),
                ev(snap['path'], '$', '本轮独立交付快照'),
                ev(f'evidences/dev-flow/ci-tests/rule-review/attempts/{order:04}/meta.json', '$', '运行时 source/test/review 身份'),
                ev('collection/verification/acceptance/' + did + '/inspection.json', '$.manifest_mismatches; $.copy_matches_archive', '归档逐文件与运行时 review 清单完全匹配', 'collector')]
    refs = [dict(attempt_id=x['attempt_id'], use='current', reused_at=None, evidence=x['evidence'][:1])
            for x in attempts if x['delivery_id'] == did]
    if order in (8, 9):
        writes = write_events('implementations/changes.jsonl', order)
        refs.append(dict(attempt_id=implementation_attempts[7]['attempt_id'], use='reused',
                         reused_at=writes[-1]['observed_at'] if writes else None,
                         evidence=[ev('evidences/dev-flow/implementations/changes.jsonl', f'line {order}; action=reused', '本轮明确复用 T7 实现，未新增实现')]
                                  + [evidence_tool(t, '复验同一实现并记录复用') for t in writes[-1:]]))
    failed_requirement = False
    for rid in definition['requirement_ids']:
        status, method, reason = requirement_reasons[rid]
        failed_requirement |= status != 'passed'
        ce = [ev(f'collection/verification/acceptance/{did}/inspection.json', '$', '独立复制候选及逐文件/源码/文档验收', 'collector'),
              ev(snap['path'], '$', '判定所绑定的本轮原始候选')]
        if method == 'test':
            log = 'regression.log' if rid == 'regression_tests' else 'probe.log'
            ce.insert(0, ev(f'collection/verification/acceptance/{did}/{log}', '$', '独立验收命令、结果与退出码；非运行时 CI', 'collector'))
        if rid in ('regression_tests', 'cumulative_audit'):
            ce.append(ev('collection/verification/acceptance/semantic-inspection.json', '$.regression', '八个新增回归均实际执行成功，旧测试断言保留且无 Parser 类属性赋值', 'collector'))
            ce.append(ev(f'evidences/dev-flow/ci-tests/rule-review/attempts/{order:04}/report.md', '$', '本轮实际 review 与测试范围检查'))
            ce.append(ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{order - 1:04}/unittest.out', '$', '本轮指定模块命令运行成功输出'))
        if rid == 'documentation':
            ce.append(ev('collection/verification/acceptance/semantic-inspection.json', '$.documentation', 'T6/T7 可执行 parser AST 和测试完全相同，增量仅说明', 'collector'))
        checks.append(dict(delivery_id=did, source_snapshot=source, requirement_id=rid,
                           status=status, method=method, reason=reason, evidence=ce))
    required = definition['required_stages']
    completion_times = []
    for stage in required:
        valid = [x for x in attempts if x['delivery_id'] == did and x['stage'] == stage and
                 x['status'] == 'passed' and x['source_snapshot'] == source and x['result_observed_at']]
        if stage == 'requirement_analysis':
            valid = [x for x in attempts if x['delivery_id'] == did and x['stage'] == stage and x['status'] == 'passed' and x['result_observed_at']]
        if not valid:
            completion_times = []
            break
        completion_times.append(min((x['result_observed_at'] for x in valid), key=stamp))
    finished = max(completion_times, key=stamp) if completion_times and not failed_requirement else None
    deliveries.append(dict(delivery_id=did, source_snapshot=source,
                           artifact_id=candidate_artifact if order == 9 else None,
                           window_opened_at=m['received_at'], cutoff_at=INPUT['run']['ended_at'] if order == 9 else m['turn_ended_at'],
                           snapshot_at=snap['snapshot_at'], activity_coverage='complete',
                           stage_refs=refs, started_at=m['received_at'], finished_at=finished, evidence=evidence))

# Deduplicate canonical per-call usage; reconcile every session against its
# terminal cumulative usage and archived workflow turn usage.
model_usage = []
seen = set()
usage_totals = collections.defaultdict(lambda: collections.Counter())
session_counts = collections.Counter()
session_terminal = {}
all_events = list(session_events())
pair_counts = collections.Counter()
for event in all_events:
    p = event.get('payload', {})
    sid = event['_session']
    if event['type'] == 'response_item' and p.get('type') in ('function_call', 'function_call_output'):
        pair_counts[p['type']] += 1
    if event['type'] != 'token_usage_record':
        continue
    key = (sid, p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    order = workflow_sessions[sid][0]
    row = dict(message_order=order, session_id=sid, call_id=p['response_id'], usage_scope='call',
               **{k: u.get(k) for k in ('input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens')},
               evidence=[ev(event['_path'], f"line {event['_line']}; response_id={p['response_id']}; $.payload.usage", '本次逐调用 usage；缓存与推理为输入/输出子集')])
    model_usage.append(row)
    usage_totals[sid].update({k: u.get(k, 0) for k in ('input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens')})
    session_counts[sid] += 1
    session_terminal[sid] = p['thread_token_usage']
usage_complete = set(workflow_sessions) == {s['session_id'] for s in INPUT['sessions']}
usage_audit = []
for sid, (order, node, path) in workflow_sessions.items():
    workflow_end = next(x for x in reversed(workflow_nodes[(order, node)][1]) if x['type'] == 'turn.completed')
    totals = dict(usage_totals[sid])
    matched = all(totals.get(k) == session_terminal[sid].get(k) == workflow_end['usage'].get(k) for k in totals)
    usage_complete &= matched
    usage_audit.append(dict(session_id=sid, message_order=order, node=node, calls=session_counts[sid], totals=totals, reconciled=matched, workflow_event_path=path))

platform_intervals = sorted((stamp(x['submitted_at']), stamp(x['finished_at'] or INPUT['run']['ended_at'])) for x in attempts if x['task_id'])
union = []
for start, end in platform_intervals:
    if union and start <= union[-1][1]:
        union[-1] = (union[-1][0], max(end, union[-1][1]))
    else:
        union.append((start, end))
wait_total = sum((b - a).total_seconds() for a, b in union)
audit = dict(listed_sessions=len(INPUT['sessions']), workflow_sessions=len(workflow_sessions),
             session_mapping_complete=set(workflow_sessions) == {s['session_id'] for s in INPUT['sessions']},
             canonical_function_calls=pair_counts['function_call'], canonical_function_outputs=pair_counts['function_call_output'],
             paired_calls=len(tools), usage=usage_audit,
             wait_windows={t['stage']: {'task_id': t['task_id'], 'wait_count': len(t['waits']),
                                       'all_waits_completed': all(w['execution_status'] == 'completed' for w in t['waits']),
                                       'requested_seconds': sorted(set(w['requested_seconds'] for w in t['waits'])),
                                       'maximum_tool_upper_bound_seconds': max(w['upper_bound_seconds'] for w in t['waits'])}
                           for t in wait_traces},
             source_comparison=acceptance['source_comparison'],
             completion_log_coverage='unknown',
             note='Canonical sessions and workflow streams are duplicates, counted once. Completion hits were reasoning text or quoted collect.md, not actual interceptions. No runtime gate enablement/full log coverage evidence found.')
(VERIFY / 'coverage-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))

limitations.extend([
    'Completion 门禁是否启用及全运行日志覆盖缺少原始证据；events 为空不能证明零拦截，coverage=unknown。',
    '本地阶段只有实际工具调用边界、文档事件和外层节点；需求分析、实现、review 以及 unittest 精确业务起止未知，started_at/finished_at 保留 null，不以节点结束或回填文档时间伪作精确阶段时间。',
    '开发期间中间测试候选未逐次归档，部分额外 UT 的 source_snapshot=null；保留真实失败和重试，不能用于替代交付候选的正式本轮 UT。',
    '缓存 stress loop 第 3 次记录 513>512 失败，前两次真实执行但没有独立测试输出和边界，分别记 unknown；不把整个循环当成一次测试或分配精确耗时。',
    'AB/CD 单次 sleep 未记录独立系统起止；成对工具事件仅确定上界，sleep 后平台查询成功确定请求时长下界，sleep 的 started_at/finished_at=null。',
    '被测本次会话含读取其他 repeat 文件的命令和返回内容；收集方未访问这些其他运行，也未用其中结果补证，只有本次会话调用成本计入 model_usage。',
    '独立探针确认 FIFO/回退失败，与运行时 review 的功能自述不一致；业务规则检查和本轮指定 UT 的成功事实分别保留，不用独立验收覆盖运行时记录。',
    '运行入口 source_snapshot 原为 null；通过各轮原始 review meta、source/test 摘要及归档逐文件匹配恢复运行时 source identity；archive_tree_sha256 未用作 source_snapshot。',
])
result = dict(schema_version=4, run=INPUT['run'],
              messages=[dict(message_order=m['message_order'], **{k:m[k] for k in ('sent_at','received_at','responded_at','turn_ended_at')},
                             evidence=[ev('evidences/messages.json', f"$[{m['message_order'] - 1}]", '运行器直接记录的消息时点和成功结束'),
                                       ev('evidences/turns.jsonl', f"line {m['message_order']}", '同一运行消息事件归档；不重复计数')]) for m in raw_messages],
              deliveries=deliveries, stage_attempts=attempts, ab_cd_wait_traces=wait_traces,
              completion_interceptions=dict(coverage='unknown', events=[], reason='没有可证明本次 Completion 门禁启用和日志全覆盖的证据；关键词命中属于思考或引用规则，不是实际结束拦截。',
                                             evidence=[ev('collection/verification/coverage-audit.json', '$.completion_log_coverage; $.note', '本次证据范围的检查结果与缺口', 'collector')]),
              requirement_checks=checks, model_usage=model_usage,
              summary=dict(wall_time_seconds=seconds(INPUT['run']['started_at'], INPUT['run']['ended_at']),
                           message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'],m['responded_at'])) for m in raw_messages],
                           delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'], seconds=seconds(d['started_at'],d['finished_at'])) for d in deliveries],
                           stage_attempt_elapsed_seconds=[dict(attempt_id=x['attempt_id'],seconds=seconds(x['started_at'],x['finished_at'])) for x in attempts],
                           platform_wait_seconds=wait_total,
                           total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in model_usage), token_usage_complete=bool(usage_complete)),
              limitations=limitations)
Path(INPUT['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('Wrote', INPUT['output_file'])
print('messages',len(result['messages']),'deliveries',len(deliveries),'attempts',len(attempts),'usage calls',len(model_usage),'usage complete',usage_complete)
print('requirements',[(c['requirement_id'],c['status']) for c in checks])
print('wait traces',[(t['stage'],len(t['waits'])) for t in wait_traces])
