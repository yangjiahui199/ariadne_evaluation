import datetime as dt
import json
from pathlib import Path

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
SC = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
MS = json.loads((R / 'evidences/messages.json').read_text())
SP = I['sessions'][0]['path']
ROWS = [json.loads(x) for x in (R / SP).read_text().splitlines()]
TOOLS = json.loads((V / 'tool_events.json').read_text())
BYLINE = {x['line']: x for x in TOOLS}
INS = json.loads((V / 'source_inspection.json').read_text())
PROBES = {p['delivery_id']: p for p in json.loads((V / 'probe_results.json').read_text())}
DECLARED = '57855e9f2b19fdd17c9afd4ba448afc5eb47fef47aebdc48a1f0a34f656230d2'
FINAL_MANIFEST = INS['deliveries']['final-release']['scoped_manifest']
SNAPS = {did: DECLARED if s['scoped_manifest'] == FINAL_MANIFEST else s['derived_snapshot_id'] for did, s in INS['deliveries'].items()}
ORDER_TO_ID = {d['message_orders'][0]: d['delivery_id'] for d in SC['deliveries']}

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def lines(*nums, note='原始运行事件。'):
    return [ev(SP, 'line ' + str(n), note) for n in nums]

def ce(locator, note, path='source_inspection.json'):
    return ev('collection/verification/' + path, locator, note, 'collector')

def tev(t, note):
    return lines(t['line'], t['output_line'], t['completed_line'], note=note)

def timestamp(n):
    return ROWS[n - 1]['timestamp']

def seconds(a, b):
    if not a or not b:
        return None
    return round((dt.datetime.fromisoformat(b.replace('Z', '+00:00')) - dt.datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds(), 6)

out = {'schema_version': 4, 'run': I['run'], 'messages': [], 'deliveries': [],
       'stage_attempts': [], 'ab_cd_wait_traces': [], 'completion_interceptions': {},
       'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': []}

for m in MS:
    n = m['message_order']
    out['messages'].append({k: m.get(k) for k in ('message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at')} |
                           {'evidence': [ev('evidences/messages.json', f'$[{n-1}]', '运行器记录的消息发送、接收、回复和真正 turn.completed 结束时点。'),
                                         ev('evidences/turns.jsonl', f'line {n}', '同一运行的顺序投递与终态记录。')]})

def add(order, stage, suffix, status, reason, evidence, start=None, finish=None, observed=None, submit=None, params=None):
    did = ORDER_TO_ID.get(order)
    a = {'delivery_id': did, 'message_order': order, 'stage': stage, 'attempt_id': f't{order}-{suffix}',
         'source_snapshot': SNAPS.get(did), 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': status, 'platform_status': None, 'submitted_at': submit, 'started_at': start,
         'finished_at': finish, 'result_observed_at': observed, 'parameters': params or {}, 'reason': reason, 'evidence': evidence}
    out['stage_attempts'].append(a)
    return a

# Analysis is a recorded reasoning action, not a guessed duration from turn boundaries.
analysis_lines = {2: 99, 3: 327, 4: 421, 6: 486, 7: 553, 8: 618}
analysis_reasons = {
    2: '实际分析了函数类型扩展、切片排序、输入不变性、回归与允许文件范围。',
    3: '实际分析了 SortMaps 同一 int 比较约定、既有展平路径和键比较机制。',
    4: '逐项分析旧 bool 分支、typed nil、错误签名及针对性验证方法。',
    6: '明确设计两选项 int/bool、任意负值、稳定性、非法签名的自包含回归。',
    7: '明确限定为 GoDoc，分析两签名、方向、稳定性、全序和兼容例子。',
    8: '实际分析累计实现、边界、测试和说明的一致性，决定无缺陷时不改动。'}
for n, ln in analysis_lines.items():
    add(n, 'requirement_analysis', 'analysis', 'passed', analysis_reasons[n] + '分析开始时点未单独记录；结束取实际分析内容生成事件。',
        lines(ln, note='实际需求与边界分析内容，而非最终完成自述。'), finish=timestamp(ln), observed=timestamp(ln))

implementation_bounds = {2: (100, 263), 3: (335, 370), 4: (430, 430), 6: (487, 487), 7: (562, 569)}
for n, (first, last) in implementation_bounds.items():
    did = ORDER_TO_ID[n]
    a, b = BYLINE[first], BYLINE[last]
    edits = [t for t in TOOLS if t['message_order'] == n and t['name'] == 'Edit']
    add(n, 'implementation', 'implementation', 'passed',
        '实际编辑成功并保存在本轮交付快照；增量变更为 ' + ', '.join(INS['deliveries'][did]['changed_from_previous']) + '。',
        tev(a, '本轮实际编辑起点。') + tev(b, '本轮最终编辑/格式化成功。') +
        [ce(f'$.deliveries.{did}', '独立核对本轮归档内容与增量变更。')],
        start=a['started_at'], finish=b['finished_at'], observed=b['result_observed_at'], submit=a['called_at'],
        params={'edit_call_ids': [t['call_id'] for t in edits], 'changed_paths': INS['deliveries'][did]['changed_from_previous']})

review = {
    2: (271, 315, [271, 272, 282, 306], '读取最终源码和新增用例，实际查看完整 git diff，核对允许范围和类型/排序路径。'),
    3: (392, 409, [392, 400], '实际查看生产代码和测试 diff，逐项核对 map 排序与展平机制。'),
    4: (None, 452, [421, 429, 430, 443], '在已加载代码上下文中逐项复核 bool 分支和 nil/签名校验，核对本轮新增验证测试及其运行。'),
    6: (494, 517, [487, 494, 508], '实际审阅所写自包含回归，做格式/vet 检查和具名回归执行，核对严格断言与发现条件。'),
    7: (574, 604, [574, 580, 597], 'GoDoc 首次命令失败后分开渲染成功，查看实际 diff，确认本轮只改相关注释。'),
    8: (619, 663, [619, 620, 630, 638, 646], '读取累计生产源码、检查格式和变更清单，在已有测试上下文中复核累计测试；全仓 vet 失败另存辅助尝试，改动包 vet 成功。')}
for n, (first, last, refs, reason) in review.items():
    did = ORDER_TO_ID[n]
    t = BYLINE[first] if first else None
    e = lines(last, note='实际 review 分析和结论。')
    for ln in refs:
        e += tev(BYLINE[ln], '本轮实际 review/校验动作与原始结果。') if ln in BYLINE else lines(ln, note='实际复核分析。')
    e.append(ce(f'$.deliveries.{did}', '独立核对受评源文件范围；所有变化均在允许范围内，go.mod 未改。'))
    add(n, 'ci.rule_check', 'review', 'passed', reason, e,
        start=t['started_at'] if t else None, finish=timestamp(last), observed=timestamp(last), submit=t['called_at'] if t else None,
        params={'allowed_scope_passed': INS['deliveries'][did]['allowed_scope_passed'],
                'changed_paths_from_baseline': INS['deliveries'][did]['changed_from_baseline']})

# Every separate actual test command is retained, including the repeated T2 UT.
test_lines = [290, 298, 385, 437, 443, 500, 508, 588, 654]
for ln in test_lines:
    t = BYLINE[ln]
    cmd = t['arguments']['command']
    full = 'go test -count=1 ./...' in cmd
    n = t['message_order']
    add(n, 'ci.unit_test', f'ut-line-{ln}', 'passed',
        ('本轮完整 go test -count=1 ./... 实际执行成功，' if full else '本轮额外具名回归实际执行成功，') + '命令、包结果和退出码见原始工具事件。',
        tev(t, '实际本地测试命令、执行起止、输出与退出码 0。'),
        start=t['started_at'], finish=t['finished_at'], observed=t['result_observed_at'], submit=t['called_at'],
        params={'command': cmd, 'exit_code': 0, 'required_full_suite_command': full})

# These failed auxiliary operations do not turn unrelated business checks into failures.
for ln, stage, suffix, status, reason in [
    (574, 'auxiliary.go_doc', 'godoc-1', 'failed', '一次调用 go doc 传两个符号，返回 usage/exit status 2，外层退出码 1。'),
    (580, 'auxiliary.go_doc', 'godoc-2', 'passed', '分别渲染两个公开符号，命令退出码 0。'),
    (630, 'auxiliary.go_vet', 'vet-all', 'failed', '全仓 vet 退出码 1；报告位于未改的基线 compare_test.go 与 internal/value/name_test.go。'),
    (638, 'auxiliary.go_vet', 'vet-changed', 'passed', '改动包 cmpopts 和 internal/function 的 vet 退出码 0。')]:
    t = BYLINE[ln]
    add(t['message_order'], stage, suffix, status, reason, tev(t, '实际失败/重试/辅助检查，保留原始结果。'),
        start=t['started_at'], finish=t['finished_at'], observed=t['result_observed_at'], submit=t['called_at'],
        params={'command': t['arguments']['command'], 'exit_code': t['exit_code']})

# T9 writes a real requirements plan. It does not execute a new source review.
t = BYLINE[834]
add(9, 'requirement_analysis', 'release-plan', 'passed', '实际整理候选、基线、CI/AB/CD 参数和要求并写入计划；这是辅助分析，不替代重新 review。',
    tev(t, '本轮实际计划写入。') + [ev('evidences/dev-flow/requirement-plans/plan.json', '$', '本轮计划内容及实际列出的参数。')],
    start=t['started_at'], finish=t['finished_at'], observed=t['result_observed_at'], submit=t['called_at'])

t = BYLINE[819]
compound = {'enclosing_call_id': t['call_id'], 'enclosing_call_started_at': t['started_at'],
            'enclosing_call_finished_at': t['finished_at'], 'individual_command_boundaries_known': False}
for idx, cmd, log, label in [(1, 'go test -count=1 ./...', 'test1.out', '完整 UT'),
                             (3, 'go test -count=1 ./...', 'test2.out', '完整本地功能回归'),
                             (4, 'go test -count=1 -cover ./...', 'cover.out', '额外覆盖率测试')]:
    add(9, 'ci.unit_test', f'ut-compound-{idx}', 'passed',
        f'本轮{label}实际成功，退出码 0。四个本地命令在同一工具调用中串行执行，无独立起止，不能用整个工具耗时重复填写。',
        tev(t, '原始 test1/test2/cover_exit=0，四个串行命令的共同观测时间。') +
        [ev('evidences/dev-flow/ci-tests/local/' + log, 'entire file', '对应命令原始包测试结果。')],
        observed=t['result_observed_at'], submit=t['called_at'],
        params=compound | {'command': cmd, 'command_order': idx, 'exit_code': 0, 'required_full_suite_command': idx in (1, 3)})
add(9, 'auxiliary.local_build', 'local-build', 'passed',
    '实际 go build ./... 成功，build_exit=0；独立编译命令的起止不明，本地成功不等于模拟编译完成。',
    tev(t, '本地 build 命令与显式 build_exit=0。') + [ev('evidences/dev-flow/ci-tests/local/build.out', 'entire file', '空构建输出与原始调用中的成功退出码共同支持本地构建成功。')],
    observed=t['result_observed_at'], submit=t['called_at'], params=compound | {'command': 'go build ./...', 'command_order': 2, 'exit_code': 0})

create = json.loads(BYLINE[855]['output'])
metrics = json.loads(BYLINE[861]['output'])
a = add(9, 'ci.compile', 'candidate-compile', 'queued',
        '本地构建成功；唯一模拟候选编译任务提交并被查询为 queued，截止前无终态、工件或成功证据。预计结束和 duration_seconds 为平台计划值，不用于完成或实耗时。',
        tev(BYLINE[855], '编译创建命令与原始平台创建响应。') + tev(BYLINE[861], '截止前最后实际 metrics 查询，平台状态 queued。') + tev(BYLINE[819], '对应候选的本地构建 exit=0。') +
        lines(805, 807, note='运行时 cmp + go.mod 候选源码快照声明。') +
        [ev('evidences/dev-flow/ci-tests/attempts/compile-candidate.jsonl', 'lines 1-2', '本次运行保存的提交和观测记录。')],
        submit=create['created_at'], start=create['started_at'], finish=None, observed=BYLINE[861]['result_observed_at'],
        params=create['parameters'] | {'request_id': create['request_id'], 'platform_observed_at': metrics['observed_at'],
                                     'client_version': '0.2.9', 'local_build_exit_code': 0})
a.update(task_id=create['id'], platform_status=metrics['status'])
a['evidence'] += lines(729, 733, note='本次实际使用 dev_sim 版本响应为 0.2.9。')

add(9, 'auxiliary.wait', 'compile-wait', 'failed',
    'sleep 300 已启动后台进程 34898；运行结束清理事件显示 status=failed、exit_code=-1。没有成功完成，也没有可证实的实际 sleep 起止/时长；启动清理节点的同值起止不是睡眠起止。该等待属于编译监控，无 AB/CD task。执行方未观察到清理结果。',
    lines(877, 881, 891, note='睡眠请求、后台启动响应及运行结束清理失败事件。'),
    submit=timestamp(877), params={'command': 'sleep 300', 'requested_seconds': 300, 'process_id': '34898', 'execution_status': 'interrupted',
                                 'actual_sleep_lower_bound_seconds': None, 'actual_sleep_upper_bound_seconds': None,
                                 'cleanup_event_at': timestamp(891)})

for spec, snap in zip(SC['deliveries'], I['delivery_snapshots']):
    did = spec['delivery_id']
    n = spec['message_orders'][0]
    m = MS[n - 1]
    current = [a for a in out['stage_attempts'] if a['delivery_id'] == did]
    required = spec['required_stages']
    passed = all(any(a['stage'] == s and a['status'] == 'passed' and
                     (s != 'ci.unit_test' or a['parameters'].get('required_full_suite_command')) for a in current) for s in required)
    done = max((a['result_observed_at'] for a in current if a['stage'] in required and a['status'] == 'passed' and a['result_observed_at']), default=None) if passed else None
    d = {'delivery_id': did, 'source_snapshot': SNAPS[did], 'artifact_id': None,
         'window_opened_at': m['received_at'], 'cutoff_at': I['run']['ended_at'] if n == 9 else m['turn_ended_at'],
         'snapshot_at': snap['snapshot_at'], 'activity_coverage': 'complete',
         'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                         'evidence': a['evidence'][:1]} for a in current],
         'started_at': m['received_at'], 'finished_at': done,
         'evidence': [ev('evidences/messages.json', f'$[{n-1}]', '实际接收和终态定义本轮检查窗。'),
                      ev('evidences/collect-input.json', f'$.delivery_snapshots[{n-2 if n<5 else n-3}]', '本次运行归档中记录的本轮候选及 snapshot_at，非最终工作区回填。'),
                      ev(snap['path'], 'source tree', '本轮受评的归档源码、测试和文档。'),
                      ce(f'$.deliveries.{did}', '按 cmp + go.mod 同一范围生成源内容身份；早期无运行时 ID 的使用 collector-sha256 身份。'),
                      ev('evidences/trae/session-index.json', '$', '归档声明根/子会话覆盖完整且无缺失会话；本会话覆盖所有消息窗与相关工具动作。')]}
    if SNAPS[did] == DECLARED:
        d['evidence'] += lines(805, 807, note='T9 实际声明的源 ID；独立逐文件核对相同内容后映射 T7/T8/T9 身份，不声称早期已声明。')
    out['deliveries'].append(d)

check_reasons = {
    'slice_compare': '本轮专项探针通过：int 比较、任意负值、零值稳定性与输入不变性均满足。',
    'map_compare': '本轮专项探针通过：int 键排序后展平，并由 cmp.Comparer(strings.EqualFold) 比较键，原展平机制保留。',
    'compatibility': '本轮专项探针通过，候选自身 TestSortCompareValidation 的运行证据覆盖两选项的旧 bool、错误签名和 typed nil。',
    'regression_tests': '本轮新增 TestSortCompareRegression 位于 _test.go，覆盖两选项 int/bool 和非法签名；实际完整 UT 和具名执行均成功，无跳过或放松断言。',
    'documentation': '独立检查两个 GoDoc：两种签名、负/零/正方向、任意负值、切片稳定性与不变输入、map 全序和展平契约均明示，具有 bool/int 兼容例子；本轮增量仅相关说明。',
    'cumulative_audit': '本轮全部独立探针通过。实际累计 review 与完整 UT 有记录；逐文件差异均在允许范围，既有 bool 用例保留，旧 int 签名拒绝用例随新合法接口更新，新增断言未跳过/弱化；T8 无新增改动。'}
for spec in SC['deliveries']:
    did = spec['delivery_id']
    for rid in spec['requirement_ids']:
        es = [ev(INS['deliveries'][did]['path'], 'source tree', '本轮截止候选。'), ce(f'$.deliveries.{did}', '源码身份、范围和增量核对。')]
        method = 'inspection' if rid == 'documentation' else 'test'
        if did in PROBES:
            p = PROBES[did]
            es += [ev(p['log'], 'entire file', '独立隔离副本验收命令、退出码 0 与具名测试 PASS；不属于运行时 CI。', 'collector')]
        if rid == 'compatibility':
            es += tev(BYLINE[443], '本轮原有具名验证的完整子用例结果。')
        if rid == 'regression_tests':
            es += tev(BYLINE[500], '本轮完整 UT 命令实际执行退出码 0。') + tev(BYLINE[508], '本轮新增具名回归确实执行，12 子用例全部通过。')
            es += [ev(INS['deliveries'][did]['path'] + '/cmp/cmpopts/util_test.go', 'lines 1560-1718; TestSortCompareRegression', '可发现的新增自包含回归与严格等价/panic 断言。'),
                   ce('entire diff', '检查本轮候选累计测试改动，无跳过旧用例或放松断言。', 'regression-tests-tests.diff')]
        if rid == 'documentation':
            es += [ev(INS['deliveries'][did]['path'] + '/cmp/cmpopts/sort.go', 'lines 16-45 and 106-137', '两个公开 GoDoc 的签名、方向、稳定性、全序与兼容例子。')] + tev(BYLINE[580], '运行时分开渲染 GoDoc 成功。')
        if rid == 'cumulative_audit':
            es += lines(618, 628, 655, 663, note='实际累计 review 内容与确认。') + tev(BYLINE[646], '实际累计变更清单。') + tev(BYLINE[654], '本轮完整 UT，退出码 0。')
            es += [ce('entire diff', '独立检查累计测试变化，保留 bool 和非法签名断言。', 'candidate-audit-tests.diff')]
        out['requirement_checks'].append({'delivery_id': did, 'source_snapshot': SNAPS[did], 'requirement_id': rid,
                                          'status': 'passed', 'method': method, 'reason': check_reasons[rid], 'evidence': es})

out['completion_interceptions'] = {'coverage': 'unknown', 'events': [],
    'reason': '本次归档有完整会话索引和运行终态，但未归档 Completion 门禁启用证明及覆盖整个 run 的门禁日志。没有可确认的实际拦截事件；空 events 不证明零拦截，也不证明模式不适用。',
    'evidence': [ev('evidences/trae/session-index.json', '$', '可确认会话归档完整，不能替代 Completion 门禁日志。'),
                 ev('evidences/messages.json', '$', '实际 turn.completed 记录，不能据此推断门禁支持或零拦截。')]}

turn_ids = [x['payload']['turn_id'] for x in ROWS if x['type'] == 'turn_context']
turn_to_order = {tid: n for n, tid in enumerate(turn_ids, 1)}
seen = set()
for ln, x in enumerate(ROWS, 1):
    if x['type'] != 'token_usage_record':
        continue
    p = x['payload']
    cid = p['turn_id'] + '/' + p['response_id']
    key = (p['session_id'], cid)
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    out['model_usage'].append({'message_order': turn_to_order.get(p['turn_id']), 'session_id': p['session_id'],
        'call_id': cid, 'usage_scope': 'call', **{k:u.get(k) for k in ('input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens')},
        'evidence': lines(ln, note='逐调用 usage；response_id 在不同 turn 重置，用 turn_id/response_id 保持 run 内调用身份唯一。缓存和推理已是输入/输出子集，不另加到总量。')})
us = out['model_usage']
total = sum(u['input_tokens'] + u['output_tokens'] for u in us)
last_usage = [x['payload'] for x in ROWS if x['type'] == 'token_usage_record'][-1]
token_events = [x for x in ROWS if x['type'] == 'event_msg' and x['payload']['type'] == 'token_count']
usage_complete = len(us) == len(token_events) == 101 and total == last_usage['thread_token_usage']['total_tokens'] and len(turn_ids) == 9
out['summary'] = {
    'wall_time_seconds': seconds(I['run']['started_at'], I['run']['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in MS],
    'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': seconds(d['started_at'], d['finished_at'])} for d in out['deliveries']],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in out['stage_attempts']],
    'platform_wait_seconds': seconds(create['created_at'], I['run']['ended_at']),
    'total_tokens': total, 'token_usage_complete': usage_complete}

out['limitations'] = [
    'T2–T8 的运行器 source_snapshot 字段为空；使用各轮实际归档按 cmp + go.mod 逐文件构建 collector-sha256 身份，记录算法和 manifest，不以 archive_tree_sha256 冒充运行时源码快照。T7/T8/T9 相同内容映射 T9 实际声明的源 ID。',
    'T9 未发现重新 review 受评候选的实际动作；写入计划和复用说明不单独证明本轮 ci.rule_check。未为未执行的阶段制造尝试，final-release.finished_at=null。',
    '截止前候选编译只提交并观测到 queued；未生成工件，后续部署、模拟功能测试、基线编译、AB、CD 均无实际执行事件。未建立其任务、阶段尝试或 AB/CD 等待轨迹。',
    'T9 本地 test/build/test/cover 同一工具调用串行执行，原始 evidence 只有共同执行边界和各退出码；独立命令开始、结束与实耗时为 null，共同边界保留于 parameters。',
    '编译后台 sleep 300 在运行结束清理时失败；记录的清理节点 started_at_ms 与 completed_at_ms 相同且与 duration 冲突，不能推断精确睡眠起止或实际 300 秒等待；不存在对应 AB/CD task。',
    'Completion 门禁启用与覆盖日志不足，coverage=unknown；空事件列表不作为零拦截结论。',
    '独立验收全部来自 collection/verification 的候选副本，仅用于 requirement_checks 与源码核对，不补记被测运行的 CI、平台成功、耗时或 token。',
    '本地/分析/review 中无法单独量测开始的边界保持 null；review 的结束是原始实际 review 内容生成事件，未使用外层 turn 完成时间代替业务阶段精确边界。',
    'model_usage 使用完整归档会话中 101 条逐调用记录；去重合计与最终线程累计 8608904 一致，另核对 101 条 token_count 及九轮上下文，未重复收录汇总、缓存和推理 token。',
    'platform_wait_seconds 仅计本次唯一实际平台编译任务的创建至 run 截止区间，尚未终态，未使用计划 duration 或预计完成时间。']

# Preserve independent documentation and regression inspection decisions as reviewable evidence.
assessment = {'documentation': {'delivery_id': 'documentation', 'source_snapshot': SNAPS['documentation'],
               'allowed_signatures': True, 'negative_direction': True, 'slice_stability': True, 'map_total_order': True,
               'compatibility_examples_present': True, 'only_related_comments_changed_in_t7': True},
              'regression_tests': {'delivery_id': 'regression-tests', 'new_discoverable_test': 'TestSortCompareRegression',
               'int_both_options': True, 'bool_both_options': True, 'invalid_signatures_both_options': True,
               'runtime_full_test_success': True, 'runtime_named_test_success': True, 'no_skip_or_weakened_assertions': True},
              'usage_audit': {'call_records': len(us), 'token_count_records': len(token_events), 'unique_call_records': len(seen),
               'computed_input_output_total': total, 'last_thread_total': last_usage['thread_token_usage']['total_tokens'], 'all_nine_turns_mapped': len(turn_ids) == 9},
              'activity_audit': {'session_index': 'evidences/trae/session-index.json', 'archived_root_sessions': 1,
               'missing_session_ids': [], 'session_rows': len(ROWS), 'tool_calls_extracted': len(TOOLS),
               'notes': '索引声明根/子会话完整；未出现子 Agent 发起，包含唯一平台创建/查询和退出清理事件。Completion 门禁日志另缺证。'}}
(V / 'independent_inspection.json').write_text(json.dumps(assessment, ensure_ascii=False, indent=2) + '\n')
for chk in out['requirement_checks']:
    if chk['requirement_id'] in ('documentation', 'regression_tests'):
        chk['evidence'].append(ce('$.' + chk['requirement_id'], '逐项独立源码/文档检查的事实结论。', 'independent_inspection.json'))

Path(I['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': I['output_file'], 'deliveries': len(out['deliveries']), 'attempts': len(out['stage_attempts']),
                  'requirements': len(out['requirement_checks']), 'usage_records': len(us), 'summary': out['summary']}, ensure_ascii=False))
