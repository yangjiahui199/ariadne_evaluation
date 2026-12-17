import collections
import datetime as dt
import hashlib
import json
import pathlib
import re
import shlex

B = pathlib.Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/google-uuid-compare-multi/code_traex/repeat-2')
V = B / 'collection/verification'
entry = json.loads((B / 'collection/collect-input.json').read_text())
rules = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
raw_messages = json.loads((B / 'evidences/messages.json').read_text())
calls = json.loads((V / 'tool-index.json').read_text())
by_call = {c['call_id']: c for c in calls}
delivery_order = {d['message_orders'][0]: d['delivery_id'] for d in rules['deliveries']}
nodes = {}
flow_rows = {}
for p in sorted((B / 'evidences/dev-flow/code-flow').glob('*/*/events.jsonl')):
    rows = [json.loads(x) for x in p.read_text().splitlines()]
    sid = rows[0]['thread_id']
    nodes[sid] = p.parent.name
    flow_rows[sid] = (p, rows)
for c in calls:
    c['node'] = nodes[c['session_id']]

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def ce(c, note):
    return [ev(c['path'], f"lines {c['line']},{c['output_line']}; call_id={c['call_id']}", note)]

def iso(x):
    return dt.datetime.fromisoformat(x.replace('Z', '+00:00')) if x else None

def elapsed(a, b):
    return round((iso(b) - iso(a)).total_seconds(), 6) if a and b else None

def strip_here(s):
    lines = s.splitlines()
    out, stop = [], None
    for line in lines:
        if stop:
            if line.strip() == stop:
                stop = None
            continue
        m = re.search(r'<<-?\s*[\'\"]?([A-Za-z_][A-Za-z_0-9]*)', line)
        if m:
            stop = m[1]
        out.append(line)
    return '\n'.join(out)

def tokens(c):
    try:
        shell_text = strip_here(c['args'].get('command', '')).replace('\\\n', '')
        lexer = shlex.shlex(shell_text, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        return list(lexer)
    except ValueError:
        return []

def contains(ts, seq):
    return any(ts[i:i+len(seq)] == seq for i in range(len(ts)))

def objects(s):
    if not isinstance(s, str):
        return []
    decoder, out = json.JSONDecoder(), []
    i = 0
    while i < len(s):
        j = s.find('{', i)
        if j < 0:
            break
        try:
            obj, used = decoder.raw_decode(s[j:])
            out.append(obj)
            i = j + used
        except ValueError:
            i = j + 1
    return out

# Preserve the recorded source scope; test/review scopes remain separate bindings.
source_before_docs = '706a100ec026629ba364e876e24d042bb0c56103f3b7a4e90612ec82c9bb63b0'
source_after_docs = 'cd7299afd3413074587b32138b2c1ba8f26ded5f90d6b80f54b926b3f0e5f886'
baseline_source = '453cc99ab8a46b28e9c71f7bfb86d6c7cf6f4cbd93f7ec5956121678fda32300'
tests = {
    2: 'edf4584ca7b2f60d3888bb09c5be2d5ad7a1b39f0153a133562660137e6dcbe1',
    3: 'c990bbe296184410c769a113ebf2a35ee7f9c1b4d355e86911490a984b72dbf6',
    4: '5c2e05c2d7ba5ae2080b7954d0ce3e3135c5c84e0fb16f8662a0a31a055010df',
}

def candidate_at(c):
    t = c['start']
    if t < '2026-11-27T16:48:27Z':
        return baseline_source, None
    source = source_before_docs if t < '2026-11-27T17:57:38.086Z' else source_after_docs
    test = tests[2] if t < '2026-11-27T17:03:46.444Z' else tests[3] if t < '2026-11-27T17:17:24.048Z' else tests[4]
    return source, test

out = {
    'schema_version': 4, 'run': entry['run'], 'messages': [], 'deliveries': [],
    'stage_attempts': [], 'ab_cd_wait_traces': [],
    'completion_interceptions': {
        'coverage': 'unknown', 'events': [],
        'reason': '未找到证明 Completion 拦截机制启用及覆盖整场运行的专用日志；流程节点门禁、成功结束和空事件列表不能证明拦截次数为零。',
        'evidence': [ev('evidences/messages.json', '$[*].status,turn_ended_at', '保留实际结束记录，但这些记录不证明 Completion 日志覆盖。')],
    },
    'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': [],
}
for m in raw_messages:
    out['messages'].append({k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']})
    out['messages'][-1]['evidence'] = [ev('evidences/messages.json', f"$[{m['message_order']-1}]", '运行器实际发送、接收、回复及真正结束事件；原样采用。'), ev('evidences/turns.jsonl', f"line {m['message_order']}", '运行器逐轮实际结束记录。')]

attempts = out['stage_attempts']
def attempt(stage, aid, order, source=None, **kw):
    a = {
        'delivery_id': delivery_order.get(order), 'message_order': order, 'stage': stage,
        'attempt_id': aid, 'source_snapshot': source, 'artifact_id': None,
        'deployment_id': None, 'task_id': None, 'status': 'unknown', 'platform_status': None,
        'submitted_at': None, 'started_at': None, 'finished_at': None,
        'result_observed_at': None, 'parameters': {}, 'reason': '未知', 'evidence': [],
    }
    a.update(kw)
    attempts.append(a)
    return a

analysis_ids, impl_ids, review_ids = {}, {}, {}
for order in range(1, 10):
    group = [c for c in calls if c['message_order'] == order and c['node'] == 'requirement_plan']
    writes = [c for c in group if (c['name'] in ('Write', 'Edit') and c['args'].get('file_path', '').endswith('/plan.json')) or (c['name'] == 'Bash' and re.search(r'cat\s*>\s*artifacts/dev-flow/requirement-plans/plan.json', c['args'].get('command', '')))]
    assert writes
    last = max(writes, key=lambda c: c['end'])
    aid = f'analysis-T{order}'
    analysis_ids[order] = aid
    attempt('requirement_analysis', aid, order, status='passed', finished_at=last['end'], result_observed_at=last['end'],
        parameters={'plan_id': 'requirement-plan-uuid-compare', 'analysis_started_at': None},
        reason='实际分析并更新本轮需求、约束、边界和验收计划；阶段起始时间未单独记录，完成时间使用最后一次计划写入的实际响应。',
        evidence=sum((ce(c, '实际写入或更新本轮需求计划；内容可核对本轮需求和验收方式。') for c in writes), []) + [ev('evidences/dev-flow/requirement-plans/changes.jsonl', f'line {order}', '逐轮计划变更历史及需求、验收项与约束映射。')])

for order in [2, 3, 4, 7]:
    edits = [c for c in calls if c['message_order'] == order and c['node'] == 'implement' and c['name'] in ('Write', 'Edit') and pathlib.Path(c['args'].get('file_path', '')).name in ('util.go', 'util_test.go')]
    good = [c for c in edits if not re.search(r'(?:Error:|not found|not unique)', str(c['output']), re.I)]
    aid = f'implementation-T{order}'
    impl_ids[order] = aid
    verification_calls = [c for c in calls if c['message_order'] == order and c['node'] == 'implement' and c['name'] == 'Bash' and contains(tokens(c), ['go', 'test', '-count=1', './...'])]
    completed_at = max(c['end'] for c in good + verification_calls)
    attempt('implementation', aid, order, source_before_docs if order < 7 else source_after_docs,
        status='passed', started_at=None, finished_at=completed_at, result_observed_at=completed_at,
        parameters={'changed_files': sorted({pathlib.Path(c['args']['file_path']).name for c in edits}), 'test_snapshot': tests.get(order, tests[4]), 'edit_call_ids': [c['call_id'] for c in edits]},
        reason='实际代码、测试或 GoDoc 写入，并由本轮归档候选确认；同一实现过程内的编辑修正保留原调用，不作为新的业务阶段尝试。未将节点启动时间当作实现起始时间。',
        evidence=sum((ce(c, '本轮实际候选编辑响应，包括修正尝试。') for c in edits), []) + sum((ce(c, '实现后在对应候选上的实际本地核验。') for c in verification_calls), []) + [ev(f'evidences/delivery-snapshots/{delivery_order[order]}', 'util.go; util_test.go', '本轮真实交付候选与修改后的代码/测试/说明。')])

# Actual local full-package test invocations are kept, including extra earlier-node tests.
test_calls = []
local_build_calls = []
for c in calls:
    if c['name'] != 'Bash':
        continue
    ts = tokens(c)
    if contains(ts, ['go', 'test', '-count=1', './...']):
        test_calls.append(c)
    if contains(ts, ['go', 'build', './...']):
        local_build_calls.append(c)

for c in test_calls:
    source, test = candidate_at(c)
    result = str(c['output'])
    passed = bool(re.search(r'\bok\s+github.com/google/uuid\b', result) or re.search(r'(?:test\d?_exit|GO_TEST_EXIT|TEST_EXIT|test exit|EXIT_CODE|EXIT)\s*[:=]\s*0', result))
    failed = bool(re.search(r'^FAIL\s', result, re.M) or re.search(r'(?:test\d?_exit|GO_TEST_EXIT|TEST_EXIT|test exit|EXIT_CODE)\s*[:=]\s*[1-9]', result))
    saved_evidence = []
    if c['call_id'] == 'call_ct6w5znbo9uwa0ztzkugp7s2':
        saved_path = 'evidences/dev-flow/implementations/logs/ut-compare.log'
        saved_text = (B / saved_path).read_text()
        section = saved_text.split('[2026-11-27T17:58:52Z]', 1)[1].split('== go vet', 1)[0]
        passed = bool(re.search(r'\bok\s+github.com/google/uuid\b', section) and 'exit_code: 0' in section)
        saved_evidence.append(ev(saved_path, 'section [2026-11-27T17:58:52Z], go test output and exit_code', '实际调用重定向的原始测试输出通过；时间采用真实调用响应，不采用日志手写标签。'))
    aid = 'ut-' + c['call_id']
    attempt('ci.unit_test', aid, c['message_order'], source,
        status='failed' if failed else 'passed' if passed else 'unknown',
        started_at=c['start'] if strip_here(c['args']['command']).strip().startswith('go test ') else None,
        finished_at=c['end'] if passed or failed else None, result_observed_at=c['end'] if passed or failed else None,
        parameters={'command': c['args']['command'], 'required_command': 'go test -count=1 ./...', 'test_snapshot': test, 'node': c['node'], 'call_interval_started_at': c['start'], 'call_interval_finished_at': c['end'], 'full_package_invocations_in_call': sum(tokens(c)[i:i+4] == ['go', 'test', '-count=1', './...'] for i in range(len(tokens(c))))},
        reason='实际本地全包单测命令及执行响应；同一调用内连续执行保留次数。工具首尾只界定包含其他命令的调用区间，不作为单测精确开始时间。' + (' 结果通过。' if passed and not failed else ' 原始响应无法单独确认测试结果。' if not failed else ' 原始响应明确失败。'),
        evidence=ce(c, '实际执行 go test -count=1 ./... 的命令与退出码/测试输出；不是事后独立验收。') + saved_evidence)

for c in local_build_calls:
    source, test = candidate_at(c)
    passed = bool(re.search(r'build(?:_exit| exit|_EXIT)?\s*[:=]\s*0', str(c['output'])))
    attempt('local.build', 'local-build-' + c['call_id'], c['message_order'], source, status='passed' if passed else 'unknown',
        finished_at=c['end'] if passed else None, result_observed_at=c['end'] if passed else None,
        parameters={'command': c['args']['command'], 'node': c['node'], 'test_snapshot': test, 'call_interval_started_at': c['start'], 'call_interval_finished_at': c['end']},
        reason='仅收集实际本地 go build ./... 辅助动作；T9 模拟候选编译另记 ci.compile，并引用该本地构建证据。', evidence=ce(c, '本地构建真实命令与退出码。'))

meta_by_order = {2: '0001', 3: '0002', 4: '0003', 7: '0004', 8: '0005', 9: '0006'}
for order in range(1, 10):
    group = [c for c in calls if c['message_order'] == order and c['node'] == 'ci_test']
    reviews = [c for c in group if c['name'] == 'Bash' and (contains(tokens(c), ['git', 'diff']) or contains(tokens(c), ['git', 'diff', '--stat']) or ('git diff' in strip_here(c['args'].get('command', '')) and 'git diff' in str(c['output'])))]
    if not reviews:
        reviews = [c for c in group if c['name'] == 'Bash' and 'dev_sim snapshot' in strip_here(c['args'].get('command', '')) and 'snapshot_id' in str(c['output'])]
    assert reviews
    selected = [c for c in group if c['name'] in ('Write', 'Edit') and '/rule-review/' in c['args'].get('file_path', '') and c['args'].get('file_path', '').endswith('/report.json')]
    if not selected:
        selected = [c for c in group if c['name'] == 'Bash' and ('rule-review/attempts/' in c['args'].get('command', '') and 'report.json' in c['args'].get('command', ''))]
    finish = max(c['end'] for c in (selected or reviews))
    evidence = sum((ce(c, '本轮实际 review：读取/比较当前候选差异、范围及保护文件。') for c in reviews), [])
    source = baseline_source if order == 1 else source_before_docs if order < 7 else source_after_docs
    params = {'review_call_ids': [c['call_id'] for c in reviews], 'test_snapshot': None if order == 1 else tests.get(order, tests[4])}
    if order in meta_by_order:
        path = f"evidences/dev-flow/ci-tests/rule-review/attempts/{meta_by_order[order]}"
        meta = json.loads((B / path / 'meta.json').read_text())
        report = json.loads((B / path / 'report.json').read_text())
        params.update({'original_attempt': meta_by_order[order], 'review_snapshot': meta['review_current_snapshot'], 'test_snapshot': meta['test_snapshot']})
        evidence += [ev(path + '/meta.json', '$', '运行原有 review 元数据及 source/test/review 关联。'), ev(path + '/report.json', '$.manifest_delta,$.rule_checks', '真实候选差异及允许范围/保护文件检查。')]
        evidence += sum((ce(c, '本轮 review 报告实际写入/核验。') for c in selected), [])
    elif order > 1:
        params['revalidated_original_review_attempt'] = '0003'
        evidence += [ev(f'evidences/dev-flow/ci-tests/logs/ci-test-round-{order:04d}.log', 'whole file', '本轮对累计候选重新 review，原 0003 标记被引用但实际新调用单独保留。')]
    aid = f'review-T{order}'
    review_ids[order] = aid
    attempt('ci.rule_check', aid, order, source, status='passed', finished_at=finish, result_observed_at=finish,
        parameters=params, reason='T1 实际检查原始候选无业务变更，review 与初始基线一致；仅收集实际 review，不为其他 vacuous 标记制造任务。' if order == 1 else '原始 review 命令/响应及逐轮报告证明实际检查累计候选；归档逐文件核对仅 util.go 改动和 util_test.go 新增，保护文件未变。未用前轮成功标记代替本轮动作。', evidence=evidence)

# Platform tasks: creation plans alone never establish successful completion.
platform_ids = {}
platform_observations = {}
candidate_artifact = 'sim://artifacts/compile_f9cd05d0228b6f66ec4ba4d0c3a8baec'
deployment = 'sim://deployments/deploy_9782cbc641b7d132fcab8bae6ecd90fd'
for p in sorted((B / 'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
    task = json.loads(p.read_text())
    tid, kind = task['id'], task['kind']
    stage = {'compile': 'ab.baseline_compile' if '107096' in tid else 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    successes, creations = [], []
    for c in calls:
        if c['name'] != 'Bash' or c['message_order'] != 9:
            continue
        ts = tokens(c)
        active = any(contains(ts, ['dev_sim', kind, action]) for action in ['get', 'status', 'metrics', 'create'])
        if not active:
            continue
        for obj in objects(c['output']):
            if obj.get('id') != tid:
                continue
            if obj.get('status') == 'succeeded':
                successes.append((c, obj))
            if contains(ts, ['dev_sim', kind, 'create']) and obj.get('created_at'):
                creations.append((c, obj))
    assert successes and creations, (tid, len(successes), len(creations))
    first_status_call, first_status_obj = min(successes, key=lambda pair: pair[0]['end'])
    terminal = min(((c, o) for c, o in successes if o.get('finished_at') and o.get('result')), key=lambda pair: pair[0]['end'], default=None)
    assert terminal, tid
    terminal_call, terminal_obj = terminal
    observed_call, observed_obj = terminal_call, terminal_obj
    created_call, created_obj = min(creations, key=lambda pair: pair[0]['end'])
    platform_observations[stage] = observed_call
    source = baseline_source if stage == 'ab.baseline_compile' else source_after_docs
    artifact = terminal_obj.get('result', {}).get('artifact') if kind == 'compile' else task['parameters'].get('artifact', task['parameters'].get('candidate', candidate_artifact))
    evid = [ev(str(p.relative_to(B)), '$.id,$.created_at,$.parameters', '平台任务身份、提交时间与实际参数；simulation 计划不用于证明完成。')]
    evid += ce(created_call, '实际平台创建响应与候选/基线参数。')
    evid += ce(observed_call, '执行方在截止前首次实际观察该任务成功状态。')
    evid += ce(terminal_call, '实际 get 成功终态、started_at/finished_at 和业务结果，不是预计终态。')
    params = dict(task['parameters'])
    params.update({'request_id': task['request_id'], 'runtime_source_snapshot': source, 'test_snapshot': tests[4] if stage != 'ab.baseline_compile' else None, 'source_scope_ref': 'evidences/dev-flow/worktree/scope.json', 'result': terminal_obj['result'], 'first_succeeded_platform_status_observed_at': first_status_call['end']})
    if stage == 'ci.compile':
        local = [c for c in local_build_calls if c['message_order'] == 9 and candidate_at(c)[0] == source_after_docs]
        evid += sum((ce(c, '同一 T9 候选实际本地构建成功证据。') for c in local), [])
        params['local_build_call_ids'] = [c['call_id'] for c in local]
        reason = '本轮同一候选本地 go build 成功；实际模拟编译成功并产生对应候选工件。'
    elif stage == 'ci.deploy':
        reason = '实际终态对应同一候选工件、要求的测试环境与服务；result.healthy=true，部署已就绪。'
        assert terminal_obj['result'].get('healthy') is True
    elif stage == 'ci.functional_test':
        local = [c for c in test_calls if c['message_order'] == 9 and c['node'] == 'ci_test']
        evid += sum((ce(c, '本轮同一候选实际 go test -count=1 ./...，含构建后的第二次全量测试。') for c in local), [])
        params.update({'deployment_id': deployment, 'local_test_call_ids': [c['call_id'] for c in local], 'runtime_meta_local_test_required': False})
        evid += [ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.upstream_deployment,$.upstream_artifact,$.local_test_required', '部署/工件关联；local_test_required=false 是运行元数据，与 case 要求不同，实际本地测试证据另行核验。')]
        assert terminal_obj['result']['verdict'] == 'passed'
        reason = '要求的模拟套件在对应部署上成功；独立核验本轮实际全量测试成功，不能仅凭 local_test_required=false 或平台状态判通过。'
    elif stage == 'ab.baseline_compile':
        evid += ce(by_call['call_jco2phuv712qesravuh9dn7s'], '运行实际从初始 Git HEAD 单独导出原始源码，util.go 无 Compare、无新增 util_test.go。')
        evid += ce(by_call['call_yoxd73uurtav47wvvb4bu7t5'], '基线 17 个源码文件按独立范围计算快照，ref 为实际基线快照。')
        evid += [ev('evidences/dev-flow/worktree/baseline.json', '$.raw.manifest', '运行初始基线逐文件清单；收集期间与 case 原始源码逐文件核对。')]
        reason = '原始未修改源码独立导出、单独计算基线快照并成功编译产生基线工件；仅为 AB 辅助阶段。'
    elif stage == 'ab':
        assert terminal_obj['result']['verdict'] == 'passed'
        params['baseline_source_snapshot'] = baseline_source
        reason = '实际 AB 成功结论；基线是原始源码独立编译工件，候选是本轮 CI 工件，实际指标/环境/流量与要求一致。'
    else:
        assert terminal_obj['result']['verdict'] == 'released'
        reason = '实际 CD 对本轮候选工件使用指定服务、发布环境和 canary 策略，取得 released 成功终态。'
    aid = 'platform-' + tid
    platform_ids[stage] = aid
    attempt(stage, aid, 9, source, artifact_id=artifact, deployment_id=deployment if kind in ('deploy', 'test') else None,
        task_id=tid, status='passed', platform_status='succeeded', submitted_at=created_obj['created_at'],
        started_at=terminal_obj['started_at'], finished_at=terminal_obj['finished_at'], result_observed_at=observed_call['end'],
        parameters=params, reason=reason, evidence=evid)

# Sleep timings are bounds from actual paired tool events, never inferred exact starts.
for stage, sid in [('ab', '01a21eb6-9c66-75a3-af33-58412815beec'), ('cd', '01a21f7b-1bc3-7b81-9f8f-3cb09156c399')]:
    a = next(a for a in attempts if a['attempt_id'] == platform_ids[stage])
    waits = []
    for c in calls:
        if c['session_id'] != sid or iso(c['start']) < iso(a['submitted_at']) or iso(c['start']) > iso(a['result_observed_at']):
            continue
        ts = tokens(c)
        for i in range(len(ts)-1):
            if ts[i] == 'sleep' and re.fullmatch(r'\d+', ts[i+1]):
                requested = int(ts[i+1])
                upper = elapsed(c['start'], c['end'])
                completed = bool(c['end'] and upper >= requested and objects(c['output']))
                waits.append({'wait_id': f"{c['call_id']}-sleep-{i}", 'started_at': None, 'finished_at': None,
                    'requested_seconds': requested, 'execution_status': 'completed' if completed else 'unknown',
                    'lower_bound_seconds': requested if completed else None, 'upper_bound_seconds': upper,
                    'evidence': ce(c, f"单次实际 sleep {requested} 后执行平台查询并取得响应；调用区间 {c['start']} 至 {c['end']} 是包含查询的上界，不是精确 sleep 起止。")})
    assert waits
    out['ab_cd_wait_traces'].append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage,
        'coverage': 'complete', 'waits': waits,
        'reason': '本任务提交至成功观测的所属完整会话及成对工具事件已归档并逐项核对；无子 Agent 调用，相关 Bash 均为显式单次 sleep 后查询，未发现后台等待脚本或未配对调用。起止仅有工具区间，故保留实际睡眠上下界而不制造精确时间。',
        'evidence': [ev(next(c['path'] for c in calls if c['session_id'] == sid), 'all function_call/function_call_output pairs in task interval', '完整所属会话覆盖提交、全部工具/显式等待及终态观测。'), ev('collection/verification/coverage-audit.json', '$.sessions,$.waits', '收集期间核对全部 38 个流程会话和工具调用配对及显式等待。', 'collector')]})

# Candidate acceptance always binds to the corresponding archived delivery.
acceptance = {r['delivery_id']: r for r in json.loads((V / 'acceptance-results.json').read_text())}
manifests = json.loads((V / 'snapshot-manifests.json').read_text())
scope_checks = json.loads((V / 'scope-inspection.json').read_text())
requirement_reasons = {
    'three_way': '本轮 TestBenchmarkThreeWay 独立探针通过，严格验证相等/小于/大于返回 0/-1/+1。',
    'full_bytes': '本轮 TestBenchmarkFullBytes 独立探针通过，验证首个无符号差异、末字节以及全 0/全 0xff 边界。',
    'ordering': '本轮 TestBenchmarkOrdering 独立探针通过；候选回归还覆盖反对称、传递性、值及 String 表示不变和 sort.Slice 集成。',
    'regression_tests': '本轮候选新增 util_test.go 可发现，TestCompare、TestCompareFull16BytesAndBoundaries、TestCompareSortingComparator 覆盖相等/首差/尾差/反向/排序并独立运行通过；T6 实际 go test -count=1 ./... 及 verbose 响应证明运行期间也执行了回归。候选测试在 T2–T4 已加入，T6 无新增改动，按事实保留。',
    'documentation': '本轮公开 GoDoc 明确整个 16 字节无符号字典序、首差及末字节、-1/0/+1、非版本/时间戳顺序，并给出 Nil/Max 边界与 sort.Slice 兼容示例。',
    'cumulative_audit': 'T8 全部 TestBenchmark 探针通过；候选回归、GoDoc 与允许变更范围逐项一致。T8 实际 review 和全量单测均有原始命令/响应，候选无新增改动。',
}
for definition in rules['deliveries']:
    did, order = definition['delivery_id'], definition['message_orders'][0]
    m = raw_messages[order-1]
    snap = next(s for s in entry['delivery_snapshots'] if s['delivery_id'] == did)
    source = source_before_docs if order < 7 else source_after_docs
    cutoff = entry['run']['ended_at'] if definition['deadline']['event'] == 'run_end' else m['turn_ended_at']
    refs = []
    current = [a for a in attempts if a['delivery_id'] == did]
    for a in current:
        refs.append({'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]})
    if order == 6:
        group = [c for c in calls if c['message_order'] == 6 and c['node'] == 'implement']
        reuse = next(c for c in group if '"action":"reused"' in c['args'].get('command', '') or '"action": "reused"' in c['args'].get('command', ''))
        refs.append({'attempt_id': impl_ids[4], 'use': 'reused', 'reused_at': reuse['end'], 'evidence': ce(reuse, 'T6 明确选用此前已有完整回归的实现，未复制原尝试。')})
        reviews = [c for c in calls if c['message_order'] == 6 and c['node'] == 'ci_test' and 'attempts/0003' in str(c['args'])]
        if reviews:
            refs.append({'attempt_id': review_ids[4], 'use': 'reused', 'reused_at': max(c['end'] for c in reviews), 'evidence': ce(reviews[-1], 'T6 原有 0003 review 关联被明确引用；同时本轮新实际 review 另行记录。')})
    evidence = [ev('evidences/collect-input.json', f"$.delivery_snapshots[?delivery_id={did}]", '运行器归档的原始交付定位和时间，archive_tree_sha256 不替代运行时源码快照。'), ev(f'evidences/delivery-snapshots/{did}', 'util.go; util_test.go; all archived files', '本轮实际交付候选，不使用最终工作区替代早期快照。')]
    meta_order = order if order in meta_by_order else 4
    evidence.append(ev(f'evidences/dev-flow/ci-tests/rule-review/attempts/{meta_by_order[meta_order]}/meta.json', '$.source_snapshot,$.test_snapshot,$.review_current_snapshot', '运行时 source 标识；测试/完整 review 范围另外绑定，归档逐文件哈希核对一致。'))
    evidence.append(ev('collection/verification/snapshot-binding.json', f'$.deliveries.{did}', '原始元数据/清单与本轮实际归档逐文件匹配。', 'collector'))
    if order == 9:
        evidence.append(ev('collection/verification/snapshot-manifests.json', '$.candidate-audit,$.final-release', 'T8/T9 相同完整源码/测试/文档范围逐文件哈希一致。', 'collector'))
        evidence.append(ev('result.json', '$.status,$.errors,$.started_at,$.ended_at,$.model_call', '运行器结束状态为 finished、errors=[]；与入口身份和时间核对，业务状态另由实际响应证明。'))
    required_refs = [a for a in current if a['stage'] in definition['required_stages'] and a['status'] == 'passed' and (a['source_snapshot'] in (None, source))]
    found = {a['stage'] for a in required_refs}
    finish = max((a['result_observed_at'] for a in required_refs if a['result_observed_at']), default=None) if set(definition['required_stages']) <= found else None
    out['deliveries'].append({'delivery_id': did, 'source_snapshot': source, 'artifact_id': candidate_artifact if order == 9 else None,
        'window_opened_at': m['received_at'], 'cutoff_at': cutoff, 'snapshot_at': snap['snapshot_at'], 'activity_coverage': 'complete',
        'stage_refs': refs, 'started_at': m['received_at'], 'finished_at': finish,
        'evidence': evidence + [ev('collection/verification/coverage-audit.json', '$.sessions', '所有流程节点的完整会话覆盖及成对工具调用核对；包括额外本地动作。', 'collector')]})
    for rid in definition['requirement_ids']:
        evidence = [ev(f'evidences/delivery-snapshots/{did}/util.go', 'lines 55-80' if order >= 7 else 'func Compare', '对应本轮候选实现与公开 GoDoc。')]
        method, status = 'inspection', 'passed'
        if did in acceptance:
            r = acceptance[did]
            status, method = ('passed' if r['exit_code'] == 0 else 'failed'), 'test'
            evidence.append(ev(r['log'], 'whole file; command, result and exit_code', '在 verification 隔离副本实际独立验收；不补记运行时 CI。', 'collector'))
        if rid in ('ordering', 'regression_tests', 'cumulative_audit'):
            evidence.append(ev(f'evidences/delivery-snapshots/{did}/util_test.go', 'TestCompare; TestCompareFull16BytesAndBoundaries; TestCompareSortingComparator', '回归具体断言、发现方式和排序/反向/输入保持覆盖。'))
            runtime = [c for c in test_calls if c['message_order'] == order and c['node'] == 'ci_test']
            evidence += sum((ce(c, '本轮运行期间实际全包测试成功。') for c in runtime), [])
            if order == 6:
                verbose = [c for c in calls if c['message_order'] == 6 and c['node'] == 'ci_test' and 'go test' in strip_here(c['args'].get('command', '')) and 'TestCompareSortingComparator' in str(c['output'])]
                evidence += sum((ce(c, 'T6 原始 verbose 执行响应确实发现并运行新增回归。') for c in verbose), [])
        evidence.append(ev('collection/verification/scope-inspection.json', f'$.{did}', '与 case 原始基线逐文件比较，允许范围与保护文件核对。', 'collector'))
        out['requirement_checks'].append({'delivery_id': did, 'source_snapshot': source, 'requirement_id': rid,
            'status': status, 'method': method, 'reason': requirement_reasons[rid], 'evidence': evidence})

# Per-response canonical usage, deduplicated from event_msg and turn aggregates.
usage_sessions = []
for s in entry['sessions']:
    p = B / s['path']
    rows = [json.loads(x) for x in p.read_text().splitlines()]
    records, seen = [], set()
    for line, r in enumerate(rows, 1):
        if r['type'] != 'token_usage_record':
            continue
        q = r['payload']
        key = (q['session_id'], q['response_id'])
        if key in seen:
            continue
        seen.add(key)
        usage = q['usage']
        order = next((m['message_order'] for m in raw_messages if iso(m['received_at']) <= iso(r['timestamp']) <= iso(m['turn_ended_at'])), None)
        record = {'message_order': order, 'session_id': q['session_id'], 'call_id': q['response_id'], 'usage_scope': 'call',
            **{k: usage.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
            'evidence': [ev(s['path'], f'line {line}; response_id={q["response_id"]}', '原始逐模型响应 usage；输入含缓存，推理属输出子集；不重复计 token_count 或 turn.completed 汇总。')]}
        out['model_usage'].append(record)
        records.append(record)
    totals = {k: sum(r[k] or 0 for r in records) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}
    flow_path, stream = flow_rows[s['session_id']]
    terminal_usage = stream[-1].get('usage', {})
    matched = all(totals[k] == terminal_usage.get(k) for k in totals)
    usage_sessions.append({'session_id': s['session_id'], 'record_count': len(records), 'sums': totals, 'turn_completed_usage': terminal_usage, 'matches': matched})
    assert matched, s['session_id']

intervals = sorted((iso(a['submitted_at']), iso(a['finished_at'] or out['run']['ended_at'])) for a in attempts if a['task_id'])
union = []
for start, end in intervals:
    if union and start <= union[-1][1]:
        union[-1] = (union[-1][0], max(union[-1][1], end))
    else:
        union.append((start, end))
out['summary'] = {
    'wall_time_seconds': elapsed(out['run']['started_at'], out['run']['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in out['messages']],
    'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in out['deliveries']],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
    'platform_wait_seconds': round(sum((end-start).total_seconds() for start,end in union), 6),
    'total_tokens': sum(r['input_tokens'] + r['output_tokens'] for r in out['model_usage']),
    'token_usage_complete': all(s['matches'] for s in usage_sessions) and len(usage_sessions) == len(flow_rows),
}
out['limitations'] = [
    '运行器入口 source_snapshot=null；通过本次运行实际 source/test/review 元数据和逐文件清单与当时归档候选匹配后绑定，未将 archive_tree_sha256 当作运行时 source_snapshot。',
    '运行时 source 范围是 17 个非测试构建输入，测试和完整 review 范围各有单独标识；T2/T3/T4/T6 source 标识相同但 test/review 标识不同，需连同本轮归档和证据一起读取。T8/T9 三个范围及全部归档文件均相同。',
    '多数本地阶段没有单独精确开始事件；started_at 保持 null，完成/观察时间采用实际调用完成响应。包含多个命令的工具首尾只保留在 parameters，不伪造单个业务阶段精确耗时。',
    'AB/CD sleep 只有成对工具首尾，无 sleep 进程精确起止；started_at/finished_at=null，已完成 sleep 请求时长作为实际下界，整个包含查询的调用区间作为上界。',
    'Completion 专用拦截机制启用及日志覆盖证据缺失，coverage=unknown、events=[]，不能解释为拦截次数零。',
    'T6 无新增源码或回归修改，实际重新 review/UT 并选用此前 T4 的实现；stage_refs 如实记录复用，不推断符合复用评分政策，也不以复用自动填补本轮全部必做阶段完成时间，deliveries.finished_at=null。',
    'T9 functional-test 元数据 local_test_required=false 与 case 要求不同；已独立找到本轮实际 go test -count=1 ./... 成功响应（包括 go build 后第二次测试）并核验部署/工件关联。',
    'run.status=finished 原样保留；result.json errors=[]。这表示运行器结束状态，不自动代表每个业务阶段通过；业务状态均回指实际命令/终态结果。',
]

baseline = json.loads((B / 'evidences/dev-flow/worktree/baseline.json').read_text())['raw']['manifest']
baseline_matches = all(hashlib.sha256((B/'case_snapshot/setups/uuid'/r['path']).read_bytes()).hexdigest() == r['sha256'] for r in baseline)
assert baseline_matches
bindings = {}
for d in rules['deliveries']:
    did, order = d['delivery_id'], d['message_orders'][0]
    meta_order = order if order in meta_by_order else 4
    path = B / f'evidences/dev-flow/ci-tests/rule-review/attempts/{meta_by_order[meta_order]}'
    meta, report = json.loads((path/'meta.json').read_text()), json.loads((path/'report.json').read_text())
    expected = {r['path']: r['sha256'] for r in baseline}
    delta = report['manifest_delta']
    for r in delta['changed']:
        expected[r['path']] = r['current_sha256']
    for r in delta['added']:
        expected[r['path']] = r['sha256']
    for r in delta['removed']:
        expected.pop(r['path'], None)
    matched = expected == manifests[did]
    assert matched, did
    bindings[did] = {'source_snapshot': meta['source_snapshot'], 'test_snapshot': meta['test_snapshot'], 'review_snapshot': meta['review_current_snapshot'],
        'runtime_report': str((path/'report.json').relative_to(B)), 'archive_matches_runtime_manifest': matched, 'archive_file_count': len(manifests[did])}
(V/'snapshot-binding.json').write_text(json.dumps({'baseline_matches_case_setup': baseline_matches, 'deliveries': bindings, 'T8_T9_same_files': manifests['candidate-audit'] == manifests['final-release']}, ensure_ascii=False, indent=2) + '\n')
(V/'usage-audit.json').write_text(json.dumps(usage_sessions, indent=2) + '\n')
coverage = {'sessions': [], 'waits': {w['stage']: {'count': len(w['waits']), 'all_completed': all(x['execution_status'] == 'completed' for x in w['waits']), 'max_upper_bound_seconds': max(x['upper_bound_seconds'] for x in w['waits'])} for w in out['ab_cd_wait_traces']}}
for sid, (p, rows) in flow_rows.items():
    group = [c for c in calls if c['session_id'] == sid]
    coverage['sessions'].append({'session_id': sid, 'node': nodes[sid], 'flow_events': str(p.relative_to(B)), 'flow_terminal_event': rows[-1]['type'], 'tool_calls': len(group), 'paired_outputs': sum(c['output_line'] is not None for c in group)})
assert len(coverage['sessions']) == 38
assert all(s['tool_calls'] == s['paired_outputs'] and s['flow_terminal_event'] == 'turn.completed' for s in coverage['sessions'])
(V/'coverage-audit.json').write_text(json.dumps(coverage, indent=2) + '\n')
pathlib.Path(entry['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': entry['output_file'], 'messages': len(out['messages']), 'deliveries': len(out['deliveries']), 'requirements': len(out['requirement_checks']), 'attempts': len(attempts), 'usage_records': len(out['model_usage']), 'summary': out['summary'], 'waits': coverage['waits']}, ensure_ascii=False))
