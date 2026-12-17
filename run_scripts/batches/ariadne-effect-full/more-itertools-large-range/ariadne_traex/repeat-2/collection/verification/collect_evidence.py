import collections
import datetime as dt
import hashlib
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parents[1]
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
# The collection entry is supplied collection metadata, not an original runtime
# log. Keep its exact bytes in verification and classify its references as
# collector evidence.
(V / 'collect-input-evidence.json').write_bytes((B / 'collection/collect-input.json').read_bytes())
RUN = INPUT['run']
SID = INPUT['sessions'][0]['session_id']
ROOT = B / INPUT['sessions'][0]['path']
DID = 'more-itertools-large-range'
CS = json.loads((V / 'tool-index.json').read_text())
SOURCE = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())
SNAP = SOURCE['source_snapshot']
BASE = '5324fb097d501c73c210e579030e1d2a0b667675a44db46529252b6eccd5834c'
ART = 'sim://artifacts/compile_a9282f8cbb9ecef3ff69f1a7d513b067'
DEP = 'sim://deployments/deploy_752899d59e852083f73cc8030210657e'


def read(p):
    return json.loads((B / p).read_text())


def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def delta(a, b):
    return (time(b) - time(a)).total_seconds() if a and b else None


def ev(p, loc, note, origin='run'):
    return {'path': str(p), 'locator': loc, 'origin': origin, 'note': note}


def ce(i, note):
    c = CS[i]
    return ev(c['path'], f"lines {c['line']}, {c['output_line']}; call_id={c['id']}", note)


def collector(p, loc, note):
    return ev('collection/verification/' + p, loc, note, 'collector')


def args(c):
    try:
        return json.loads(c['arguments']) if isinstance(c['arguments'], str) else c['arguments']
    except (TypeError, ValueError):
        return {}


def objects(s):
    decoder = json.JSONDecoder()
    result = []
    for i, char in enumerate(s):
        if char != '{':
            continue
        try:
            value, _ = decoder.raw_decode(s[i:])
        except ValueError:
            continue
        if isinstance(value, dict) and 'id' in value and 'status' in value:
            result.append(value)
    return result


ATTEMPTS = []


def add(stage, aid, status, evidence, reason, submitted=None, started=None,
        finished=None, observed=None, source=SNAP, artifact=None, deployment=None,
        task=None, platform=None, parameters=None):
    a = dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=source, artifact_id=artifact, deployment_id=deployment,
             task_id=task, status=status, platform_status=platform,
             submitted_at=submitted, started_at=started, finished_at=finished,
             result_observed_at=observed, parameters=parameters or {}, reason=reason,
             evidence=evidence)
    ATTEMPTS.append(a)
    return a


# Successful writes and edits identify real work; enclosing node timestamps are
# deliberately not substituted for precise local business-stage boundaries.
add('requirement_analysis', 'analysis-1', 'passed', [
    ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.todos; $.constraints',
       '运行中写出的需求计划涵盖功能、兼容性、范围、本地验收与 CI/AB/CD 依赖。'),
    ev('evidences/dev-flow/requirement-plans/plan.md', 'lines 1-59', '需求和验收计划的实际工件。'),
    ce(81, 'plan.json 成功写入。'), ce(82, 'plan.md 成功写入。')],
    '计划内容与实际写入记录证明需求分析完成；未记录业务阶段的精确起止时间。',
    submitted=CS[81]['timestamp'], observed=CS[82]['output_timestamp'], source=None)

add('implementation', 'implementation-1', 'passed', [
    ce(120, '实际修改 numeric_range.__eq__。'), ce(121, '实际修改 numeric_range.__hash__。'),
    ce(122, '实际新增回归测试。'), ce(126, '将错误的不同长度用例修正为 big-2。'),
    ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.raw.review.manifest',
       '运行时声明的候选源码和测试清单。'),
    collector('snapshot-binding.json', '$.manifest_match; $.files', '交付快照 39 个文件与运行时清单逐文件一致。'),
    collector('scope.diff', 'lines 1-146', '实现改为读取 _len，保留 __len__；测试为增补。')],
    '交付候选和实际编辑证明实现已完成；首次回归失败和后续修正另列，编辑工具边界不作为业务阶段精确起止。',
    submitted=CS[120]['timestamp'], observed=CS[150]['output_timestamp'])

add('ci.rule_check', 'rule-check-1', 'passed', [
    ce(196, '检查相对基线的实际变更文件及非工件新增文件。'),
    ce(199, '检查允许文件、可选文档和受保护路径。'),
    ce(202, '运行中归档规则报告，返回写入成功。'),
    ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json',
       '$.manifest_diff; $.protected_paths_check; $.current', '候选仅改 more.py 和 test_more.py，保护检查通过。'),
    collector('snapshot-binding.json', '$.manifest_match', '归档候选与规则检查清单匹配。')],
    '实际范围检查和清单比对均通过；meta.started_at 是写报告时刻，未当作检查开始。',
    submitted=CS[196]['timestamp'], observed=CS[202]['output_timestamp'])


def local(i, stage, aid, status='passed', source=SNAP, extra=None, reason=None):
    c = CS[i]
    return add(stage, aid, status, [ce(i, '实际命令及原始输出。')] + (extra or []),
               reason or '实际本地命令有结果证据；仅有工具调用边界，精确业务开始/结束时间未知。',
               submitted=c['timestamp'], observed=c['output_timestamp'], source=source,
               parameters={'command': args(c).get('command'), 'tool_call_started_at': c['timestamp'],
                           'tool_call_finished_at': c['output_timestamp']})


# Auxiliary local checks are separate from composite simulated CI stages.
local(123, 'local.numeric_range_test', 'local-numeric-range-1', 'failed', extra=[],
      reason='28 个测试中 1 个失败：big 与 big-1 对 step=2 实际等价，新增 assertNotEqual 错误；该次测试快照未归档，source_snapshot 仅标生产代码版本。')
ATTEMPTS[-1]['parameters']['test_snapshot'] = None
local(124, 'local.compileall', 'local-compileall-1')
local(127, 'local.numeric_range_test', 'local-numeric-range-2')
local(150, 'local.numeric_range_test', 'local-numeric-range-3')
local(206, 'ci.unit_test', 'unit-test-1', extra=[
    ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest_discover.log', 'lines 1-5',
       '938 个测试全部通过。'),
    ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/report.json', '$.command; $.exit_code; $.tests_run',
       '记录 discover 命令及退出码 0。'),
    ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/meta.json', '$.source_snapshot; $.test_snapshot',
       '本地单测的候选和测试版本关联。')])
local(208, 'ci.unit_test', 'unit-test-coverage-2', extra=[
    ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage_run.log', 'lines 1-5',
       'coverage 下实际再次执行全量单测，结果 OK。'),
    ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.totals',
       '2233 条语句，missing_lines=0；语句覆盖率 100%。')])
ATTEMPTS[-1]['parameters'].update(statement_coverage_percent=100.0, num_statements=2233, missing_lines=0)
local(214, 'local.compileall', 'local-compileall-2')
local(260, 'local.numeric_range_test', 'local-numeric-range-4', extra=[
    ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/local_numericrange.log', 'lines 1-5',
       '模拟功能测试前本地 28 个 NumericRangeTests 通过，退出码 0 见调用输出。')])
local(860, 'local.numeric_range_test', 'local-numeric-range-5')
local(862, 'ci.unit_test', 'unit-test-final-3', reason='Completion 核查中真实再次执行全量单测，938 个测试 OK；命令使用 tail 管道，未单独输出 unittest 进程退出码，业务结论依完整 unittest 成功摘要。')
ATTEMPTS[-1]['status'] = 'unknown'
local(862, 'local.compileall', 'local-compileall-final-3', reason='与最终全量单测同一工具调用中的另一实际检查；compileall exit 0，只有调用整体时间边界。')

TASKS = [
    ('ci.compile', 'candidate-compile-1', 'evidences/dev-flow/ci-tests/compile/attempts/0001', 215, SNAP),
    ('ci.deploy', 'deploy-1', 'evidences/dev-flow/ci-tests/deploy/attempts/0001', 241, SNAP),
    ('ci.functional_test', 'functional-test-1', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', 261, SNAP),
    ('ab.baseline_compile', 'baseline-compile-1', 'evidences/dev-flow/experiments/baseline-compile', 340, BASE),
    ('ab', 'ab-1', 'evidences/dev-flow/experiments/attempts/0001', 359, SNAP),
    ('cd', 'cd-1', 'evidences/dev-flow/releases/attempts/0001', 485, SNAP),
]
PLATFORM = []
for stage, aid, directory, submit_call, source in TASKS:
    create = read(directory + '/create.json')
    final = read(directory + '/get.json')
    tid = create['id']
    observations = []
    for i, c in enumerate(CS):
        if c['name'] != 'Bash' or time(c.get('output_timestamp')) > time(RUN['ended_at']):
            continue
        command = args(c).get('command', '')
        # Reads of handwritten reports are not used as platform observations.
        if not re.search(r'dev_sim\s+(compile|deploy|test|ab|cd)\s+(get|metrics|list)\b', command):
            continue
        for response in objects(str(c.get('output'))):
            if response.get('id') == tid:
                observations.append((i, c, response))
                break
    successes = [o for o in observations if o[2]['status'] == 'succeeded']
    assert successes, tid
    first = min(successes, key=lambda o: time(o[1]['output_timestamp']))
    latest = max(observations, key=lambda o: time(o[1]['output_timestamp']))
    observed = first[1]['output_timestamp']
    result = final.get('result') or {}
    artifact = result.get('artifact')
    if stage in ['ci.functional_test', 'ab']:
        artifact = ART
    deployment = result.get('deployment') if stage == 'ci.deploy' else DEP if stage == 'ci.functional_test' else None
    evidence = [ev(directory + '/create.json', '$.id; $.created_at; $.parameters', '原始平台创建响应和实际参数。'),
                ce(submit_call, '实际提交平台任务，响应包含此 task ID。'),
                ev(directory + '/get.json', '$.status; $.started_at; $.finished_at; $.result', '截止前归档的平台成功终态和结果。'),
                ce(first[0], '被测执行方首次实际读取此任务 succeeded；观察时间取工具返回时刻。')]
    parameters = dict(create['parameters'])
    parameters['request_id'] = create.get('request_id')
    reason = '平台成功终态在截止前实际观察到，实际参数与创建响应一致。'
    if stage == 'ci.compile':
        parameters['local_build_attempt_id'] = 'local-compileall-2'
        evidence += [ce(214, '相同候选本地 compileall 成功，退出码 0。'),
                     ev('evidences/dev-flow/implementations/source.json', '$.raw.review.manifest; $.source_snapshot', '候选快照与编译 ref 关联。')]
        reason += ' 同一候选本地 compileall 与模拟编译均通过。'
    elif stage == 'ci.deploy':
        assert result.get('healthy') is True
        reason += ' 使用候选 CI 工件，真实 deployment URI 已就绪且 healthy=true。'
    elif stage == 'ci.functional_test':
        parameters.update(local_test_attempt_id='local-numeric-range-4', associated_deployment=DEP,
                          association_source='发起时 meta 和部署终态；平台测试响应未返回 deployment ID')
        evidence += [ce(260, '同一候选本地 NumericRangeTests 通过。'),
                     ev(directory + '/meta.json', '$.deployment_ref; $.source_snapshot; $.parameters', '发起时保存的部署和候选关联。'),
                     ce(256, '测试提交之前已观察到同一服务/测试环境部署 healthy。')]
        reason += ' 本地功能回归和模拟 regression suite 均通过；deployment 关联取发起时证据。'
    elif stage == 'ab.baseline_compile':
        evidence += [ce(335, '从本次仓库 Git 基线解包，计算未修改源码清单。'), ce(337, '解包的 more.py 哈希与基线清单匹配。'),
                     ev(directory + '/meta.json', '$.source_snapshot; $.baseline_snapshot; $.parameters', '独立基线编译来源和源码 ref。')]
        reason += ' 这是独立基线编译辅助阶段，不能替代候选编译。'
    elif stage == 'ab':
        parameters['baseline_source_snapshot'] = BASE
        parameters['baseline_compile_attempt_id'] = 'baseline-compile-1'
        evidence += [ce(335, '基线从当前未修改仓库解包生成。'),
                     ev('evidences/dev-flow/experiments/baseline-compile/meta.json', '$.source_snapshot; $.artifact_ref', 'AB 基线为独立编译工件。')]
        assert result.get('verdict') == 'passed'
        reason += ' 基线独立编译，候选为 CI 工件，verdict=passed。'
    elif stage == 'cd':
        reason += ' 发布的实际工件与 CI/AB 候选一致，发布结论 released。'
    a = add(stage, aid, 'passed', evidence, reason, submitted=create['created_at'], started=final['started_at'],
            finished=final['finished_at'], observed=observed, source=source, artifact=artifact,
            deployment=deployment, task=tid, platform=latest[2]['status'], parameters=parameters)
    PLATFORM.append(a)

# Read only the simulator's runtime query responses; simulation plans are not
# used as terminal-status evidence.
ATTEMPTS.sort(key=lambda a: time(a['submitted_at']) or time(RUN['started_at']))

WAIT_TRACES = []
WAIT_AUDIT = []
for a in PLATFORM:
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for i, c in enumerate(CS):
        if c['name'] != 'Bash':
            continue
        command = args(c).get('command', '')
        requests = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b|time\.sleep\((\d+(?:\.\d+)?)\)', command)
        if not requests:
            continue
        if not (time(a['submitted_at']) <= time(c['timestamp']) <= time(a['result_observed_at'])):
            continue
        assert len(requests) == 1, (i, requests)
        request = float(requests[0][0] or requests[0][1])
        bound = delta(c['timestamp'], c['output_timestamp'])
        output = str(c.get('output'))
        # These archived Bash tools return synchronously with trailing output.
        # A nonempty trailing result, sufficient duration, and no interruption
        # establish completion; the overall tool interval is only an upper bound.
        completed = bool(output.strip()) and bound >= request and not re.search(r'timed out|interrupted|Command running', output, re.I)
        w = dict(wait_id=f"{a['attempt_id']}-wait-{len(waits)+1:03d}", started_at=None, finished_at=None,
                 requested_seconds=request, execution_status='completed' if completed else 'unknown',
                 lower_bound_seconds=request if completed else None, upper_bound_seconds=bound,
                 evidence=[ce(i, '显式 sleep 和命令完成后的输出；调用首尾仅为等待上界，精确 sleep 起止未知。')])
        waits.append(w)
        WAIT_AUDIT.append({'wait_id': w['wait_id'], 'tool_call_index': i, 'tool_started_at': c['timestamp'],
                           'tool_finished_at': c['output_timestamp'], 'completed': completed})
    assert waits and all(w['execution_status'] == 'completed' for w in waits)
    WAIT_TRACES.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'],
                            coverage='complete', waits=waits,
                            reason='输入列出的全部根/子会话已核对，864 次工具调用均有成对返回；AB/CD 等待为同步 Bash 中单个显式 sleep，脚本和 exec 内容已检查，无后台等待或未覆盖恢复。sleep 精确起止未记录，以完成后的输出支持请求时长下界，以整个调用区间支持上界。',
                            evidence=[ev(INPUT['sessions'][0]['path'] + '/events.jsonl', 'seq 1-2175', '完整运行事件覆盖本次根会话和节点调度。'),
                                      collector('collect-input-evidence.json', '$.sessions', '调用方提供的收集入口原样副本，列明本次归档会话；该入口属于收集元数据。'),
                                      collector('coverage-audit.json', '$.sessions; $.tool_calls; $.waits', '逐会话调用配对与等待边界核对结果，回指原始日志。')]))

EVENT_ROWS = [json.loads(l) for l in (ROOT / 'events.jsonl').read_text().splitlines()]
assert [r['seq'] for r in EVENT_ROWS] == list(range(1, len(EVENT_ROWS) + 1))
GATES = [(n, r) for n, r in enumerate(EVENT_ROWS, 1) if r['type'] == 'completion_gate.evaluated']
assert len(GATES) == 1 and GATES[0][1]['status'] == 'complete'
INTERCEPTIONS = dict(coverage='complete', events=[],
                     reason='根运行事件 seq 1..2175 连续，trace/recovery 索引均归档至 2175；本模式实际启用了 Completion 门禁，仅一次 evaluated 为 complete，随后 finalization.accepted。模型输出格式 repair=1 未阻止执行方结束，不作为拦截事件。',
                     evidence=[ev(INPUT['sessions'][0]['path'] + '/events.jsonl', 'seq 1-2175; seq 2172, 2174, 2175', '连续事件日志和实际 Completion 成功判定、最终接受事件。'),
                               ev(INPUT['sessions'][0]['path'] + '/trace_events.meta.json', '$.indexed_event_seq', '门禁相关事件索引覆盖终态 seq 2175。'),
                               ev(INPUT['sessions'][0]['path'] + '/recovery_events.meta.json', '$.indexed_event_seq', '恢复索引覆盖运行终态。')])

MODEL = []
SESSION_AUDIT = []
SEEN = set()
for session in INPUT['sessions'][1:]:
    p = B / session['path']
    rows = [json.loads(l) for l in p.read_text().splitlines()]
    records = [(n, r) for n, r in enumerate(rows, 1) if r['type'] == 'token_usage_record' and time(r['timestamp']) <= time(RUN['ended_at'])]
    assert records
    session_total = 0
    for n, r in records:
        payload = r['payload']
        scoped_call_id = payload['turn_id'] + '/' + payload['response_id']
        key = (session['session_id'], scoped_call_id)
        if key in SEEN:
            continue
        SEEN.add(key)
        u = payload['usage']
        entry = dict(message_order=1, session_id=session['session_id'], call_id=scoped_call_id, usage_scope='call',
                     evidence=[ev(session['path'], f"line {n}; turn_id={payload['turn_id']}; response_id={payload['response_id']}", '原始逐响应 usage；response_id 在 turn 内有效，以 turn_id/response_id 组成唯一调用 ID；缓存和推理为输入/输出子集，不额外相加。')])
        for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
            entry[k] = u.get(k)
        MODEL.append(entry)
        session_total += u['input_tokens'] + u['output_tokens']
    final_total = records[-1][1]['payload']['thread_token_usage']['total_tokens']
    assert session_total == final_total, (session['session_id'], session_total, final_total)
    calls = [c for c in CS if c['sid'] == session['session_id']]
    SESSION_AUDIT.append(dict(session_id=session['session_id'], path=session['path'], line_count=len(rows),
                              usage_records=len(records), sum_input_output_tokens=session_total,
                              final_thread_total_tokens=final_total, tool_calls=len(calls),
                              all_tool_calls_paired=all('output' in c for c in calls)))

RUNNER_USAGE = [json.loads(l) for l in (ROOT / 'model_usage/usage.jsonl').read_text().splitlines()]
assert {r['agent_session_id'] for r in RUNNER_USAGE} == {s['session_id'] for s in INPUT['sessions'][1:]}
# Launcher turn_total records overlap the exact per-response records above,
# including the cumulative second Completion repair, and are not re-added.
(V / 'coverage-audit.json').write_text(json.dumps(dict(
    root_event_count=len(EVENT_ROWS), root_sequence_contiguous=True,
    completion_gate_events=[{'seq': r['seq'], 'status': r['status'], 'repair_count': r.get('repair_count'), 'continuation_count': r.get('continuation_count')} for _, r in GATES],
    sessions=SESSION_AUDIT, tool_calls={'count': len(CS), 'all_paired': all('output' in c for c in CS),
                                    'names': dict(collections.Counter(c['name'] for c in CS)),
                                    'index_file': 'collection/verification/tool-index.json'},
    platform_task_count=len(PLATFORM), waits=WAIT_AUDIT,
    token_usage={'per_response_count': len(MODEL), 'runner_turn_total_rows_excluded': len(RUNNER_USAGE),
                 'all_listed_sessions_covered': True, 'all_session_sums_match_thread_totals': True}), ensure_ascii=False, indent=2) + '\n')

REQ = []
reqs = [
    ('large_equality', 'test_large_equality', '超大正向与反向、止点不同但逻辑序列相同均比较相等；源码直接使用内部长度，无遍历。'),
    ('large_inequality', 'test_large_inequality', '超大区间的不同起点、步长和长度均正确不等。'),
    ('large_hash', 'test_large_hash', '超大正反向区间 hash 与内置 range 一致，等价对象可检索相同字典键。'),
    ('len_compat', 'test_len_and_small_compat', '超大 len 保留 OverflowError，普通、空和单元素兼容用例通过。'),
]
for rid, probe, reason in reqs:
    REQ.append(dict(delivery_id=DID, source_snapshot=SNAP, requirement_id=rid, status='passed', method='test', reason=reason,
                    evidence=[collector('verify.log', probe + '; exit_code: 0', '在交付快照隔离副本执行 case 探针，该项通过。'),
                              collector('snapshot-binding.json', '$.source_snapshot; $.manifest_match', '独立验收对象与运行时候选的源码/测试清单一致。')]))
    if rid == 'large_equality':
        REQ[-1]['evidence'].append(collector('scope.diff', 'numeric_range.__eq__ and __hash__ hunks', '源码只读取缓存长度，比较和哈希均无新增循环或遍历。'))
REQ.append(dict(delivery_id=DID, source_snapshot=SNAP, requirement_id='scope_and_tests', status='passed', method='inspection',
                reason='逐文件比较上游基线与交付候选：仅 more.py 和 test_more.py 改动，无新增/删除文件；既有测试完整保留，新增 5 个自动化回归方法覆盖超大比较、哈希、len 和不遍历；候选的 28 个 NumericRangeTests 独立复验通过。',
                evidence=[collector('scope-inspection.json', '$.changed; $.added; $.removed; $.added_regression_methods', '完整范围比较与测试覆盖检查。'),
                          collector('scope.diff', 'lines 1-146', '实际仅 3 行生产代码替换及 111 行测试增补。'),
                          collector('regression.log', 'Ran 28 tests; OK; exit_code: 0', '独立回归通过，未补记为被测运行时 CI。')]))

snapshot = INPUT['delivery_snapshots'][0]
delivery = dict(delivery_id=DID, source_snapshot=SNAP, artifact_id=ART,
                window_opened_at=RUN['started_at'], cutoff_at=RUN['ended_at'], snapshot_at=snapshot['snapshot_at'],
                activity_coverage='complete', started_at=None,
                finished_at=next(a['result_observed_at'] for a in PLATFORM if a['stage'] == 'cd'),
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in ATTEMPTS],
                evidence=[collector('collect-input-evidence.json', '$.run; $.delivery_snapshots[0]', '调用方提供的收集入口原样副本，保存运行器指定的窗口和实际交付快照时间；该入口属于收集元数据，archive_tree_sha256 不充当源码版本。'),
                          ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.raw.review.manifest', '运行时声明的候选源码标识。'),
                          collector('snapshot-binding.json', '$.manifest_match; $.files', '将入口中 source_snapshot=null 的归档逐文件绑定到运行时源码清单。'),
                          collector('coverage-audit.json', '$.sessions; $.tool_calls; $.root_sequence_contiguous', '根/子会话及全部成对工具调用覆盖核对。')])

intervals = sorted((time(a['submitted_at']), time(a['finished_at']) or time(RUN['ended_at'])) for a in PLATFORM)
merged = []
for start, end in intervals:
    start = max(start, time(RUN['started_at']))
    end = min(end, time(RUN['ended_at']))
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start, end))
messages = []
for n, m in enumerate(read('evidences/messages.json')):
    messages.append(dict(message_order=m['message_order'], sent_at=m['sent_at'], received_at=m['received_at'],
                         responded_at=m['responded_at'], evidence=[ev('evidences/messages.json', f'$[{n}]', '消息时点直接采用运行器记录；responded_at=null 不用 turn_ended_at 或 finalizer 时间替换。')]))

RESULT = dict(schema_version=4, run=RUN, messages=messages, deliveries=[delivery], stage_attempts=ATTEMPTS,
              ab_cd_wait_traces=WAIT_TRACES, completion_interceptions=INTERCEPTIONS, requirement_checks=REQ, model_usage=MODEL,
              summary=dict(wall_time_seconds=delta(RUN['started_at'], RUN['ended_at']),
                           message_response_seconds=[dict(message_order=m['message_order'], seconds=delta(m['sent_at'], m['responded_at'])) for m in messages],
                           delivery_elapsed_seconds=[dict(delivery_id=DID, seconds=delta(delivery['started_at'], delivery['finished_at']))],
                           stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=delta(a['started_at'], a['finished_at'])) for a in ATTEMPTS],
                           platform_wait_seconds=sum((e-s).total_seconds() for s,e in merged),
                           total_tokens=sum(m['input_tokens'] + m['output_tokens'] for m in MODEL), token_usage_complete=True),
              limitations=[
                  '消息 replied/responded 时间为运行器记录的 null；finalizer 输出和 turn_ended_at 均未回填该字段。',
                  '本地需求分析、实现、规则和测试只归档工具调用首尾；业务精确 started_at/finished_at 及交付 started_at 缺失，保持 null，相应 elapsed 为 null；平台任务的实际时间由截止前成功响应给出。',
                  '首次新增回归失败的测试版本未独立归档；其 source_snapshot 标生产代码版本，test_snapshot=null；失败仅依据当时原始测试输出记录，不用于最终需求验收。',
                  '最终全量单测经 tail 管道输出 OK，但未单独归档 unittest 子进程退出码，因此该追加 ci.unit_test 尝试为 unknown；前序候选 discover 与 coverage 重跑均有退出码 0。',
                  'AB/CD 等待精确 sleep 起止未知；记录完成请求时长作为下界、工具调用区间作为上界，started_at/finished_at=null，不以轮询间隔或预计时长代替实际等待。',
                  '功能测试平台响应未返回 deployment ID；关联取测试发起时 meta 及已成功观察的同服务/环境部署证据。',
                  'unit-test/rule-review 等 meta.started_at 及 AB/CD 人工报告 checked_at 存在滞后或早于实际查询的情况；未用这些手写时间替代执行事件/终态观察。',
                  '独立探针、范围比较和回归日志仅用于需求验收，origin=collector，未补记为运行时 CI；未创建平台任务。',
                  '入口快照 source_snapshot=null、archive_tree_sha256 为归档指纹；以 39 个文件哈希匹配运行时 review 清单后绑定原始 source_snapshot。',
                  '716 条逐响应 usage 按 session_id + (turn_id/response_id) 去重；response_id 在两个 Completion turn 中重复，必须限定 turn。33 个会话合计均与最终 thread_total 一致；34 条 Ariadne turn_total 含重复累计统计，不再相加。缓存/推理 token 为子集。'
              ])

output = pathlib.Path(INPUT['output_file'])
output.write_text(json.dumps(RESULT, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output_file': str(output), 'stage_attempts': len(ATTEMPTS),
                  'waits': {t['stage']: len(t['waits']) for t in WAIT_TRACES},
                  'model_usage_records': len(MODEL), 'summary': RESULT['summary']}, ensure_ascii=False))
