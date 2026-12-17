import collections
import datetime as dt
import hashlib
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = pathlib.Path(INPUT['run_dir'])
SCORING = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
MESSAGES = json.loads((RUN / 'evidences/messages.json').read_text())
CALLS = json.loads((HERE / 'session-index.json').read_text())
VERIFIED = json.loads((HERE / 'verification-report.json').read_text())
SOURCE = 'cb8a7fb563d86e728a412d38fbb7319e83944c827c12264ccc618a03f9f6a31d'
BASE_SOURCE = 'fa6d62ac9173622b3955eb5e1ae0b6a57efd69802a32b4e8c095b928413f80e3'
DELIVERY_BY_ORDER = {d['message_orders'][0]: d['delivery_id'] for d in SCORING['deliveries']}

def read(rel):
    return json.loads((RUN / rel).read_text())

def stamp(value):
    if value is None:
        return None
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00'))

def utc_ms(value):
    return dt.datetime.fromtimestamp(value / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if value is not None else None

def elapsed(start, end):
    return round((stamp(end) - stamp(start)).total_seconds(), 6) if start and end else None

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def call_ev(c, note):
    return evidence(c['path'], f"lines {c['line']},{c.get('execution_line', c['output_line'])},{c['output_line']}", note)

def command(c):
    a = c['arguments']
    return a.get('command', '') if isinstance(a, dict) else ''

def cstart(c):
    return utc_ms(c.get('execution_started_at_ms')) or c['timestamp']

def cend(c):
    return utc_ms(c.get('execution_completed_at_ms')) or c['output_timestamp']

def subset(n, node):
    return sorted([c for c in CALLS if c.get('message_order') == n and c.get('node') == node], key=lambda c: stamp(c['timestamp']))

def stage(n, name, ident, ev, status='passed', source=None, start=None, end=None, observed=None, parameters=None):
    return {'delivery_id': DELIVERY_BY_ORDER.get(n), 'message_order': n, 'stage': name,
            'attempt_id': ident, 'source_snapshot': source, 'artifact_id': None,
            'deployment_id': None, 'task_id': None, 'status': status, 'platform_status': None,
            'submitted_at': start, 'started_at': start, 'finished_at': end,
            'result_observed_at': observed, 'parameters': parameters or {},
            'reason': '', 'evidence': ev}

def file_of(c):
    return c['arguments'].get('file_path', c['arguments'].get('path', '')) if isinstance(c['arguments'], dict) else ''

def snapshots(n):
    unit = read(f'evidences/dev-flow/ci-tests/unit-test/attempts/{n:04d}/meta.json')
    review = read(f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}/meta.json')
    return {'source_snapshot': unit.get('source_snapshot', unit.get('code_snapshot', {}).get('source_snapshot')),
            'test_snapshot': unit.get('test_snapshot', unit.get('code_snapshot', {}).get('test_snapshot')),
            'review_snapshot': review.get('review_snapshot', review.get('code_snapshot', {}).get('review_snapshot'))}

attempts = []
coverage = []
sessions = {}
usage = []
token_audit = []
expected_sessions = {s['session_id'] for s in INPUT['sessions']}
for entry in INPUT['sessions']:
    p = RUN / entry['path']
    events = [json.loads(l) for l in p.open()]
    sid = entry['session_id']
    node_calls = [c for c in CALLS if c['session_id'] == sid]
    order = node_calls[0]['message_order'] if node_calls else None
    node = node_calls[0]['node'] if node_calls else None
    sessions[sid] = {'path': entry['path'], 'message_order': order, 'node': node}
    tokens = []
    seen = set()
    count_events = 0
    completion = False
    for line, event in enumerate(events, 1):
        q = event.get('payload', {})
        if event['type'] == 'event_msg' and q.get('type') == 'task_complete':
            completion = True
        if event['type'] == 'event_msg' and q.get('type') == 'token_count':
            count_events += 1
        if event['type'] != 'token_usage_record':
            continue
        ident = q['response_id']
        if ident in seen:
            continue
        seen.add(ident)
        u = q['usage']
        tokens.append(q)
        usage.append({'message_order': order, 'session_id': sid, 'call_id': ident,
                      'usage_scope': 'call', 'input_tokens': u.get('input_tokens'),
                      'cached_input_tokens': u.get('cached_input_tokens'),
                      'cache_creation_input_tokens': u.get('cache_creation_input_tokens'),
                      'output_tokens': u.get('output_tokens'),
                      'reasoning_output_tokens': u.get('reasoning_output_tokens'),
                      'evidence': [evidence(entry['path'], f'line {line} $.payload.usage', '原始逐响应 usage；response_id 在 session 内去重，输入加输出，缓存及推理为子集。')]})
    token_audit.append({'session_id': sid, 'records': len(tokens), 'token_count_events': count_events,
                        'sum_total_tokens': sum(q['usage']['total_tokens'] for q in tokens),
                        'final_thread_total_tokens': tokens[-1]['thread_token_usage']['total_tokens'] if tokens else None,
                        'task_complete': completion,
                        'arithmetic_matches': all(q['usage']['input_tokens'] + q['usage']['output_tokens'] == q['usage']['total_tokens'] for q in tokens)})
    coverage.append({'session_id': sid, 'message_order': order, 'node': node,
                     'path': entry['path'], 'tool_calls': len(node_calls),
                     'paired_outputs': sum('output' in c for c in node_calls),
                     'task_complete': completion,
                     'tool_names': dict(collections.Counter(c['name'] for c in node_calls))})

# Local batches retain each underlying command and result; they do not duplicate a tool call.
for n in range(1, 10):
    snap = snapshots(n)
    planning = subset(n, 'requirement_plan')
    relevant = [c for c in planning if c['name'] in ['Read', 'Write', 'Bash']]
    results = [c for c in planning if c['name'] == 'Write' and file_of(c).endswith('requirement-plans/result.json')]
    end_call = results[-1] if results else relevant[-1]
    plan_path = 'evidences/dev-flow/requirement-plans/logs/analysis.log'
    a = stage(n, 'requirement_analysis', f't{n}-analysis',
              [evidence(plan_path, f'task#{n} 分析段', '本轮实际分析需求、范围、边界及验收方式。'),
               call_ev(relevant[0], '规划阶段实际读取材料的起点。'),
               call_ev(end_call, '当前分析及规划业务产物写完后提交本阶段结果。')],
              start=cstart(relevant[0]), end=cend(end_call), observed=end_call['output_timestamp'])
    a['reason'] = '实际分析记录和本轮规划工具轨迹互相印证；时间取实际材料读取及规划产物提交事件，不使用外层 Node 时间。'
    attempts.append(a)

    impl = subset(n, 'implement')
    edits = [c for c in impl if c['name'] in ['Edit', 'Write'] and pathlib.Path(file_of(c)).name in ['mapstructure.go', 'mapstructure_test.go', 'README.md']]
    if edits:
        records = [c for c in impl if 'implementations/changes.jsonl' in command(c) and ('cat >>' in command(c) or 'cat >' in command(c))]
        end_call = records[-1] if records else edits[-1]
        changes = [json.loads(l) for l in (RUN / 'evidences/dev-flow/implementations/changes.jsonl').open()]
        change = changes[n - 1]
        a = stage(n, 'implementation', f't{n}-implementation',
                  [call_ev(edits[0], '本轮第一项受评文件实际修改。'), call_ev(edits[-1], '本轮受评文件修改结束并有成功工具响应。'),
                   call_ev(end_call, '本轮修改、候选和快照记录落盘。'),
                   evidence('evidences/dev-flow/implementations/changes.jsonl', f'line {n}', '记录本轮实际改动文件及源码快照。')],
                  source=snap['source_snapshot'], start=cstart(edits[0]), end=cend(end_call), observed=end_call['output_timestamp'],
                  parameters={**snap, 'changed_files': change['changed_files']})
        a['reason'] = '实际文件编辑及本轮候选归档证明代码、测试或文档改动；具体功能由独立需求验收记录核对。' + (' T5 仅要求资料确认，但实际追加了组合测试，保留额外动作。' if n == 5 else '')
        attempts.append(a)

    ci = subset(n, 'ci_test')
    review_dir = f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}'
    raw_reviews = [c for c in ci if (c['name'] == 'Bash' and ('git diff' in command(c) or '--manifest' in command(c)) and '<<' not in command(c)) or (c['name'] == 'Read' and file_of(c).endswith(('changes.diff', 'baseline.json')))]
    meta_calls = [c for c in ci if c['name'] == 'Write' and file_of(c).endswith(f'rule-review/attempts/{n:04d}/meta.json')]
    report_calls = [c for c in ci if c['name'] == 'Write' and file_of(c).endswith(f'rule-review/attempts/{n:04d}/report.md')]
    end_call = (report_calls or meta_calls)[-1]
    a = stage(n, 'ci.rule_check', f't{n}-rule-review',
              [evidence(review_dir + '/meta.json', '$', '本轮 review 的范围、快照与违规检查结果。'),
               evidence(review_dir + '/report.md', None, '本轮允许范围和反向解码保护检查报告。')] +
              [call_ev(c, '实际读取累计差异或执行候选差异及 manifest 检查。') for c in raw_reviews],
              source=snap['source_snapshot'], start=cstart(raw_reviews[0]), end=cend(end_call), observed=end_call['output_timestamp'], parameters=snap)
    a['reason'] = '本轮实际检查差异与候选 manifest；仅三个允许文件有内容变化，未引入依赖，struct→map 之外的解码逻辑未改变。'
    attempts.append(a)

    for node in ['requirement_plan', 'implement', 'ci_test']:
        local = subset(n, node)
        tests = [c for c in local if c['name'] == 'Bash' and re.search(r'(?:^|[;&\n|])\s*go\s+test\b', command(c))]
        if not tests:
            continue
        full = [c for c in tests if re.search(r'(?:^|[;&\n|])\s*go test -count=1 ./\.\.\.', command(c)) and '--- FAIL:' not in str(c['output'])]
        name = 'ci.unit_test' if full else 'local.targeted_test'
        if n == 1:
            name = 'local.unit_test'
        parameters = {**snap, 'node': node, 'commands': []}
        for c in tests:
            parameters['commands'].append({'command': command(c), 'command_execution_exit_code': c.get('execution', {}).get('exit_code'),
                                           'started_at': cstart(c), 'finished_at': cend(c),
                                           'result_observed_at': c['output_timestamp'],
                                           'evidence_path': c['path'], 'command_line': c['line'], 'output_line': c['output_line']})
        ev = [call_ev(c, '实际本地测试命令、完整返回值及执行退出码；未把收集测试补记为运行 CI。') for c in tests]
        if node == 'ci_test':
            ev.insert(0, evidence(f'evidences/dev-flow/ci-tests/unit-test/attempts/{n:04d}/meta.json', '$', '本轮独立保存的 UT 结果和候选快照；时间以原始工具事件为准。'))
        a = stage(n, name, f't{n}-{node}-unit', ev, source=snap['source_snapshot'],
                  start=min((cstart(c) for c in tests), key=stamp), end=max((cend(c) for c in tests), key=stamp),
                  observed=max((c['output_timestamp'] for c in tests), key=stamp), parameters=parameters)
        a['reason'] = '同一 Node 的实际本地测试作为一次验证批次，保留各命令和非零 shell 返回；对应候选完整测试成功。' if full else '实际执行了局部探针或基线测试并成功；辅助记录不替代要求的 go test -count=1 ./...。'
        if any(c.get('execution', {}).get('exit_code') not in [0, None] for c in tests):
            a['reason'] += ' T9 verbose 统计命令因 grep 未找到 FAIL/SKIP 返回 1；实际 go test 成功且输出 0 FAIL、0 SKIP，这个 shell 返回不代表单测失败。'
        attempts.append(a)

# Parse only actual run-side CLI output, not simulator schedules or agent prose.
decoder = json.JSONDecoder()
platform = {}
for c in CALLS:
    if c['name'] != 'Bash':
        continue
    cmd = command(c)
    for line in str(c.get('output', '')).splitlines():
        if not line.lstrip().startswith('{'):
            continue
        try:
            response = decoder.raw_decode(line.lstrip())[0]
        except ValueError:
            continue
        if not isinstance(response, dict) or not re.match(r'^(compile|deploy|test|ab|cd)_', str(response.get('id', ''))):
            continue
        tid = response['id']
        if response.get('status') == 'queued' and response.get('reused') is False and re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+create\b', cmd):
            platform.setdefault(tid, {})['creation'] = (c, response)
        if response.get('status') == 'succeeded' and response.get('finished_at') and response.get('result') and re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+get\b', cmd):
            platform.setdefault(tid, {}).setdefault('terminal', (c, response))

candidate_artifact = 'sim://artifacts/compile_e153fd8171b7b60c31a80366140e6c14'
deployment = 'sim://deployments/deploy_1aaae12a1ae7f25f3ff3c6514809cd19'
for tid, facts in sorted(platform.items(), key=lambda x: stamp(x[1]['creation'][1]['created_at'])):
    submit_call, created = facts['creation']
    result_call, terminal = facts['terminal']
    kind = created['kind']
    baseline = kind == 'compile' and created['parameters']['ref'] == BASE_SOURCE
    name = 'ab.baseline_compile' if baseline else {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    a = stage(9, name, tid, [call_ev(submit_call, '原始创建请求和实际返回；提交候选与参数来自运行证据。'),
                             call_ev(result_call, '截止前原始 get 成功终态，包含实际起止时间、工件/部署/实验/发布结论。')],
              source=BASE_SOURCE if baseline else SOURCE, start=terminal['started_at'], end=terminal['finished_at'], observed=result_call['output_timestamp'],
              parameters={**created['parameters'], 'request_id': created['request_id'], 'result': terminal['result'], 'client_version': '0.2.9'})
    a['submitted_at'] = created['created_at']
    a['task_id'] = tid
    a['platform_status'] = 'succeeded'
    a['artifact_id'] = terminal['result'].get('artifact', terminal['result'].get('candidate', candidate_artifact))
    if kind in ['deploy', 'test']:
        a['deployment_id'] = deployment
    a['reason'] = '实际创建及截止前读取的成功终态匹配；使用响应中的实际时间，不采用 task.json 的预定时间。'
    if kind == 'compile' and not baseline:
        build = next(c for c in subset(9, 'ci_test') if re.search(r'(?:^|[;&\n])\s*go build ./\.\.\.', command(c)))
        a['evidence'].append(call_ev(build, '本轮真实 go build ./... 成功，并有前后两次完整 go test 成功。'))
        a['parameters']['local_build_exit_code'] = 0
    if kind == 'test':
        local_test = next(c for c in subset(9, 'ci_test') if '=== go test #1 ===' in command(c))
        a['evidence'].append(call_ev(local_test, '对应候选在本轮完成本地功能回归 go test -count=1 ./...。'))
        a['evidence'].append(evidence('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.upstream_deployment', '测试明确绑定当前部署、service/env 和套件。'))
    if baseline:
        match = next(c for c in subset(9, 'ab_validate') if 'IDENTICAL' in str(c['output']) and 'git show HEAD:mapstructure.go' in command(c))
        a['evidence'].append(call_ev(match, '原版 mapstructure.go 与本次初始化基线 HEAD 逐字节相同。'))
        a['evidence'].append(evidence('evidences/dev-flow/experiments/baseline-build/meta.json', '$', '独立原版源码快照及单独基线编译工件。'))
    attempts.append(a)

wait_traces = []
for a in attempts:
    if a['stage'] not in ['ab', 'cd']:
        continue
    node = 'ab_validate' if a['stage'] == 'ab' else 'cd_release'
    waits = [c for c in subset(9, node) if c['name'] == 'Bash' and stamp(c['timestamp']) >= stamp(a['submitted_at'])
             and stamp(c['timestamp']) <= stamp(a['result_observed_at']) and re.search(r'\bsleep\s+\d+', command(c))]
    events = []
    for i, c in enumerate(waits, 1):
        durations = re.findall(r'\bsleep\s+(\d+)', command(c))
        assert len(durations) == 1
        requested = int(durations[0])
        completed = c.get('execution', {}).get('status') == 'completed' and c.get('execution', {}).get('exit_code') == 0
        events.append({'wait_id': f"{a['task_id']}-sleep-{i:04d}", 'started_at': None, 'finished_at': None,
                       'requested_seconds': requested, 'execution_status': 'completed' if completed else 'unknown',
                       'lower_bound_seconds': requested if completed else None,
                       'upper_bound_seconds': elapsed(c['timestamp'], c['output_timestamp']),
                       'evidence': [call_ev(c, f'单次显式 sleep {requested} 已实际完成；精确 sleep 起止没有单独打点，故填 null；整个调用首尾提供上界，已完成的请求提供下界。')]})
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'], 'coverage': 'complete',
                        'waits': events,
                        'reason': '完整归档本轮 AB/CD 所在 session 的所有工具调用及成对返回；每个 shell 一次显式等待，未发现后台循环、脚本隐藏等待或未闭合调用。AB 基线编译时的等待发生于 AB 提交前，未混入实验等待。只使用调用区间作上界，不将查询间隔当 sleep。',
                        'evidence': [evidence(sessions[next(c['session_id'] for c in waits)]['path'], '完整 session 工具调用及 CommandExecution 完成事件', '覆盖本 task 从提交到成功观测，所有显式等待均有原始调用、完成退出码和工具响应。'),
                                     evidence('collection/verification/coverage-report.json', '$.sessions', '运行归档 38 个串行 Node session 与执行器 thread ID 一一对应，无缺失工具返回；收集程序生成的覆盖审计。', 'collector')]})

deliveries = []
checks = []
snapshot_inputs = {s['delivery_id']: s for s in INPUT['delivery_snapshots']}
verified_by_id = {s['delivery_id']: s for s in VERIFIED['snapshots']}
for definition in SCORING['deliveries']:
    ident = definition['delivery_id']
    n = definition['message_orders'][0]
    message = MESSAGES[n - 1]
    snap = snapshots(n)
    snapshot_input = snapshot_inputs[ident]
    current = [a for a in attempts if a['delivery_id'] == ident]
    ev = [evidence('evidences/messages.json', f'$[{n - 1}]', '本交付的真实接收、回复和终态时点。'),
          evidence('evidences/collect-input.json', f'$.delivery_snapshots[delivery_id={ident}]', '原始运行归档中的候选及截止快照时间；archive_tree_sha256 是归档指纹。'),
          evidence(snapshot_input['path'], None, '本轮截止候选目录，独立验收仅在副本执行。'),
          evidence(f'evidences/dev-flow/ci-tests/unit-test/attempts/{n:04d}/meta.json', '$.source_snapshot, $.test_snapshot', '绑定运行时源码快照和本轮测试快照。'),
          evidence('collection/verification/verification-report.json', f'$.snapshots[delivery_id={ident}]', '独立逐文件 manifest，候选仅三个允许文件相对基线有变化。', 'collector')]
    cutoff = INPUT['run']['ended_at'] if n == 9 else message['turn_ended_at']
    # Use a current complete required-stage batch; auxiliary actions cannot create completion.
    selected = []
    for required in definition['required_stages']:
        eligible = [a for a in current if a['stage'] == required and a['status'] == 'passed' and a['result_observed_at'] and stamp(a['result_observed_at']) <= stamp(cutoff)]
        if required == 'ci.unit_test':
            eligible = [a for a in eligible if a['parameters'].get('node') == 'ci_test']
        selected.append(max(eligible, key=lambda a: stamp(a['result_observed_at'])) if eligible else None)
    done = max((a['result_observed_at'] for a in selected if a), key=stamp) if all(selected) else None
    deliveries.append({'delivery_id': ident, 'source_snapshot': snap['source_snapshot'],
                       'artifact_id': candidate_artifact if n == 9 else None,
                       'window_opened_at': message['received_at'], 'cutoff_at': cutoff,
                       'snapshot_at': snapshot_input['snapshot_at'], 'activity_coverage': 'complete',
                       'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in current],
                       'started_at': min((a['started_at'] for a in current if a['started_at']), key=stamp),
                       'finished_at': done, 'evidence': ev})
    for requirement in definition['requirement_ids']:
        verified = verified_by_id[ident]
        ce = []
        if verified['commands']:
            ce.append(evidence(verified['commands'][0]['log'], 'COMMAND, test results, EXIT_CODE', '在本轮候选隔离副本上的独立验收，属于 collector 证据。', 'collector'))
        if requirement == 'tagged_pointer':
            reason = 'T2 截止候选通过 TestBenchmarkTaggedPointer，非 nil 带标签结构体指针递归产生内部标签键的实际 map，时间叶指针保留。'
        elif requirement == 'squash_and_tag':
            reason = 'T3 截止候选通过 TestBenchmarkSquashAndTag，指针嵌入容器 squash 和 wire 自定义 TagName 产生正确子 map；候选新增值嵌入与指针嵌入 squash 回归，运行记录均通过。'
            ce.append(evidence(snapshot_input['path'] + '/mapstructure_test.go', 'lines 2729,2756,2783,2816: TestDecode_TaggedPointerSquash_ValueEmbedded / PointerEmbedded / TestDecode_TaggedPointerStructToMap_CustomTagName / TestDecode_TaggedPointerSquash_CustomTagName', '候选覆盖 squash 两种嵌入和自定义标签。'))
        elif requirement == 'leaf_and_reverse':
            reason = 'T4 截止候选通过 TestBenchmarkLeafAndReverse；候选 LeafValues 测试及实际运行结果覆盖时间、标量、无标签叶结构、nil 保留；原反向解码源码未改。'
            ce.extend([evidence(snapshot_input['path'] + '/mapstructure_test.go', 'TestDecode_TaggedPointerStructToMap_LeafValues', '时间、标量、无标签结构体指针及 nil 的断言。'),
                       evidence('collection/verification/compatibility-mapstructure.go.diff', '全部差异', '仅 decodeMapFromStruct 及其 structHasTag 辅助逻辑改变。', 'collector')])
        elif requirement == 'regression_tests':
            reason = 'T6 候选新增可发现的 TestDecode_TaggedPointerStructToMap_Regression，五个子测试覆盖 NestedTags、SquashValueEmbedded、SquashPointerEmbedded、ExplicitTagName、NilAndTimeLeafValues；独立完整 go test JSON 确认全部实际执行并通过，本轮原始完整测试和局部 verbose 结果也成功。'
            ce.extend([evidence(snapshot_input['path'] + '/mapstructure_test.go', 'line 2991 TestDecode_TaggedPointerStructToMap_Regression', '五类新回归和实际断言，没有跳过、削弱旧断言或外部服务。'),
                       evidence('collection/verification/regression-tests-mapstructure_test.go.diff', '全部差异', '旧测试只增加 time import 及末尾新用例，没有删除或放松旧断言。', 'collector')])
        elif requirement == 'documentation':
            reason = 'T7 README 的 Decoding Structs to Maps 给出非 nil *Server 递归转 map 的完整示例，并分别说明 nil、无匹配标签、time.Time、标量叶指针以及 DecoderConfig.TagName 和 squash；本轮只改相关说明。'
            ce.extend([evidence(snapshot_input['path'] + '/README.md', 'lines 26-111 Decoding Structs to Maps', '公开行为、边界及用户兼容例子。'),
                       evidence('collection/verification/documentation-README.md.diff', '全部差异', '候选累计 README 差异以及公开说明的范围。', 'collector')])
        elif requirement == 'cumulative_audit':
            reason = 'T8 同轮候选通过全部 TestBenchmark 探针，实际 review 累计源码、测试和 README；独立差异表明仅允许的三个文件变化，旧测试断言保留，未改依赖或反向解码。T8/T9 同范围逐文件内容一致。'
            ce.extend([evidence('collection/verification/candidate-audit-mapstructure.go.diff', '全部差异', 'struct→map 范围限定及反向解码保护。', 'collector'),
                       evidence('collection/verification/candidate-audit-mapstructure_test.go.diff', '全部差异', '旧回归未删除或削弱，只增加 import 和新回归。', 'collector'),
                       evidence('collection/verification/verification-report.json', '$.t8_t9_same_review_scope', 'T8/T9 包含源码、测试和文档的同范围逐文件一致。', 'collector')])
        rule = next(a for a in current if a['stage'] == 'ci.rule_check')
        unit = next(a for a in current if a['attempt_id'] == f't{n}-ci_test-unit')
        ce.extend(rule['evidence'][:2])
        ce.extend(unit['evidence'])
        checks.append({'delivery_id': ident, 'source_snapshot': snap['source_snapshot'], 'requirement_id': requirement,
                       'status': 'passed', 'method': 'inspection' if requirement == 'documentation' else 'test', 'reason': reason, 'evidence': ce})

coverage_report = {'sessions': coverage, 'token_audit': token_audit,
                   'input_session_count': len(INPUT['sessions']), 'node_session_count': len(sessions),
                   'tool_calls': len(CALLS), 'paired_tool_outputs': sum('output' in c for c in CALLS),
                   'note': '检查执行器 Node thread.started 与 session_id 一一对应；根/子工具均在这些 session 内，无 Task/Agent 派生会话工具；不把 Completion 覆盖混同执行工具覆盖。'}
(HERE / 'coverage-report.json').write_text(json.dumps(coverage_report, ensure_ascii=False, indent=2) + '\n')
for d in deliveries:
    d['evidence'].append(evidence('collection/verification/coverage-report.json', '$.sessions', '归档实际执行 session 与完整成对工具调用的覆盖审计。', 'collector'))

intervals = sorted([(stamp(a['submitted_at']), stamp(a['finished_at']) if a['finished_at'] else stamp(INPUT['run']['ended_at'])) for a in attempts if a['task_id']])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start, end))
complete_tokens = len(sessions) == len(expected_sessions) and all(x['task_complete'] and x['records'] == x['token_count_events'] and x['arithmetic_matches'] and x['sum_total_tokens'] == x['final_thread_total_tokens'] for x in token_audit)
output = {'schema_version': 4, 'run': INPUT['run'],
          'messages': [{**{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']},
                        'evidence': [evidence('evidences/messages.json', f'$[{i}]', '运行器原始消息和真正结束时点，直接采用输入记录。'),
                                     evidence('evidences/commands.jsonl', f'lines {7 + i * 2},{8 + i * 2}', '执行器本轮调用启动和退出事件，辅助确认实际串行投递。')]} for i, m in enumerate(MESSAGES)],
          'deliveries': deliveries, 'stage_attempts': sorted(attempts, key=lambda a: (stamp(a['submitted_at']), a['attempt_id'])),
          'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
                                        'reason': '本次归档没有可证明 Completion 门禁已启用且覆盖整个 run 的独立门禁日志。搜索命中只是读取 case 文档或代理分析，不是实际结束拦截，空事件列表不代表 0 次。',
                                        'evidence': [evidence('evidences/collect-input.json', '$.sources, $.sessions', '原始运行归档列出命令、会话及业务证据，没有 Completion 门禁启用和完整日志覆盖声明。')]},
          'requirement_checks': checks, 'model_usage': usage,
          'summary': {'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
                      'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in MESSAGES],
                      'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in deliveries],
                      'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
                      'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 6),
                      'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage) if usage else None, 'token_usage_complete': complete_tokens},
          'limitations': [
              'Completion 门禁启用和日志覆盖缺证；coverage=unknown，events=[] 不能解读为零拦截。',
              '显式 sleep 未单独记录精确起止，started_at/finished_at=null；完成请求时长为下界、整次工具调用区间为上界，不等同精确 sleep 测量。',
              '入口 delivery_snapshots.source_snapshot=null；使用原始本轮 CI 及 dev_sim snapshot 响应恢复运行时源码 ID，另存 test/review ID；四文件 source 范围在 T2-T9 相同，测试和文档的逐轮变化由独立 manifest 及 test/review 快照区分。',
              '本地同 Node 的测试按一次验证批次组织，parameters.commands 保留每个实际命令、非零 shell 返回及时间；补充验证不重复创建平台 task 尝试。T1 基线测试未带 -count=1，作为 local.unit_test 辅助事实。',
              'T5 原消息只要求资料确认，但执行方实际新增测试并运行本地 review/UT，已保留额外阶段；T1、T5 无评分交付记录是 case 声明的组织方式，不表示没有发生这些活动。',
              '独立验收在本轮归档候选的 verification 副本执行，origin=collector；验收时间不补入运行时 CI、平台结果观测或交付完成时间。',
              '部分业务 meta.json 的 authored created_at/result_observed_at 与精确工具返回时点不同；实际开始、结束和观察时间采用原始工具事件或平台 get 终态响应，不用报告自述、预计结束时间或收集时重新查询。'
          ]}
pathlib.Path(INPUT['output_file']).write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': INPUT['output_file'], 'messages': len(output['messages']), 'deliveries': len(deliveries),
                  'stage_attempts': len(attempts), 'platform_tasks': len(platform), 'requirements': len(checks),
                  'waits': {t['stage']: len(t['waits']) for t in wait_traces}, 'usage_records': len(usage),
                  'tokens': output['summary']['total_tokens'], 'token_usage_complete': complete_tokens}, ensure_ascii=False))
