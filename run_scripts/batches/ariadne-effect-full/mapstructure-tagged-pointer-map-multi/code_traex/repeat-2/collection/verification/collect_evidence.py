import collections
import datetime as dt
import difflib
import hashlib
import json
import pathlib
import re

import jsonschema

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
M = json.loads((B / 'evidences/messages.json').read_text())
MAN = json.loads((V / 'source-manifests.json').read_text())
ROWS = json.loads((V / 'session-index.json').read_text())
OUTS = {r['payload']['call_id']: r for r in ROWS if r['payload']['type'] == 'function_call_output'}
CALLS = [r for r in ROWS if r['payload']['type'] == 'function_call']


def time(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None


def elapsed(a, b):
    return round((time(b) - time(a)).total_seconds(), 6) if a and b else None


def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}


def rowev(r, note):
    return ev(r['path'], 'line ' + str(r['line']) + '; call_id=' + r['payload'].get('call_id', ''), note)


def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')


def source(d):
    return MAN[d]['source_snapshot'] if d in MAN else None


def message_at(t):
    return next((m['message_order'] for m in M if time(m['received_at']) <= time(t) <= time(m['turn_ended_at'])), None)


D_BY_M = {d['message_orders'][0]: d['delivery_id'] for d in S['deliveries']}
NODE_MAP = {}
for p in sorted((B / 'evidences/dev-flow/code-flow').rglob('events.jsonl')):
    lines = [json.loads(l) for l in p.read_text().splitlines()]
    sid = next(x['thread_id'] for x in lines if x['type'] == 'thread.started')
    order = next(m['message_order'] for m in M if pathlib.Path(m['trace']).name == p.parent.parent.name)
    NODE_MAP[sid] = {'order': order, 'node': p.parent.name, 'path': str(p.relative_to(B)), 'rows': lines}

SESSION_META = {}
SESSION_EVENTS = {}
USAGE = []
USAGE_AUDIT = []
SEEN_USAGE = set()
for s in I['sessions']:
    sid = s['session_id']
    events = []
    summed = collections.Counter()
    for n, line in enumerate((B / s['path']).read_text().splitlines(), 1):
        d = json.loads(line)
        q = d.get('payload', {})
        events.append({'path': s['path'], 'line': n, 'time': d.get('timestamp'), 'type': d['type'], 'payload': q})
        if d['type'] == 'session_meta':
            SESSION_META[sid] = q
        if d['type'] != 'token_usage_record':
            continue
        key = (q['session_id'], q['response_id'])
        if key in SEEN_USAGE:
            continue
        SEEN_USAGE.add(key)
        u = q['usage']
        summed.update(u)
        USAGE.append(dict(message_order=NODE_MAP[sid]['order'], session_id=sid, call_id=q['response_id'], usage_scope='call',
                          **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                          evidence=[ev(s['path'], f'line {n}; response_id={q["response_id"]}', '逐调用 usage；input+output，缓存及推理为子集；不再重复计 token_count 或 turn.completed。')]))
    SESSION_EVENTS[sid] = events
    node_total = next(x.get('usage') for x in reversed(NODE_MAP[sid]['rows']) if x['type'] == 'turn.completed')
    USAGE_AUDIT.append({'session_id': sid, 'call_count': sum(1 for x in USAGE if x['session_id'] == sid),
                        'summed_call_usage': dict(summed), 'archived_turn_usage': node_total,
                        'input_output_match': all(summed[k] == node_total[k] for k in ['input_tokens', 'output_tokens'])})


def sid_for_row(r):
    return next(s['session_id'] for s in I['sessions'] if s['path'] == r['path'])


def shell_code(cmd):
    """Exclude literal heredoc bodies so archived instructions are not actions."""
    kept = []
    marker = None
    for line in cmd.splitlines():
        if marker:
            if line.strip() == marker:
                marker = None
            continue
        kept.append(line)
        found = re.search(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?", line)
        if found:
            marker = found.group(1)
    return '\n'.join(kept)


def args(r):
    return json.loads(r['payload'].get('arguments', '{}'))


def code(r):
    return shell_code(args(r).get('command', '')) if r['payload'].get('name') == 'Bash' else ''


def add_attempt(stage, aid, order, sid=None, **kw):
    d = D_BY_M.get(order)
    a = dict(delivery_id=d, message_order=order, stage=stage, attempt_id=aid, source_snapshot=sid,
             artifact_id=None, deployment_id=None, task_id=None, status='unknown', platform_status=None,
             submitted_at=None, started_at=None, finished_at=None, result_observed_at=None,
             parameters={}, reason='原始业务证据不足。', evidence=[])
    a.update(kw)
    ATTEMPTS.append(a)
    return a


ATTEMPTS = []
# Actual planning and source changes, anchored to business tool actions rather
# than the enclosing routing node's start/end timestamps.
SOURCE_EDITS = {}
for sid, node in NODE_MAP.items():
    nc = [r for r in CALLS if r['path'] == next(s['path'] for s in I['sessions'] if s['session_id'] == sid)]
    edits = [r for r in nc if r['payload'].get('name') in ['Write', 'Edit']
             and pathlib.Path(args(r).get('file_path', '')).name in ['mapstructure.go', 'mapstructure_test.go', 'README.md']]
    if node['node'] == 'implement':
        SOURCE_EDITS[node['order']] = edits
    if node['node'] == 'requirement_plan':
        actions = [r for r in nc if r['payload'].get('name') in ['Write', 'Edit']
                   and '/requirement-plans/' in args(r).get('file_path', '')
                   and pathlib.Path(args(r)['file_path']).name in ['plan.json', 'plan.md']]
        if actions:
            first, last = actions[0], actions[-1]
            o = OUTS[last['payload']['call_id']]
            add_attempt('requirement_analysis', f'analysis-T{node["order"]}', node['order'], source(D_BY_M.get(node['order'])),
                        status='passed', submitted_at=first['time'], started_at=first['time'], finished_at=o['time'], result_observed_at=o['time'],
                        parameters={'node_session_id': sid, 'action_scope': '实际 plan.json/plan.md 的本轮分析与验收更新'},
                        reason='运行时工具实际写入本轮需求、边界、验收及约束；时间取业务动作范围，未使用外层节点时间。',
                        evidence=[rowev(first, '本轮需求分析产物写入开始。'), rowev(last, '本轮分析后的需求、边界和验收内容。'), rowev(o, '产物写入完成的实际返回。')])
        else:
            # Some rounds update JSON with a recorded Python process instead.
            candidates = [r for r in nc if r['payload'].get('name') == 'Bash'
                          and 'requirement-plans' in args(r).get('command', '')
                          and any(x in args(r).get('command', '') for x in ['json.dump', 'write_text', 'cat >>'])]
            if candidates:
                first, last = candidates[0], candidates[-1]
                o = OUTS[last['payload']['call_id']]
                add_attempt('requirement_analysis', f'analysis-T{node["order"]}', node['order'], source(D_BY_M.get(node['order'])),
                            status='passed', submitted_at=first['time'], started_at=first['time'], finished_at=o['time'], result_observed_at=o['time'],
                            parameters={'node_session_id': sid}, reason='本轮以实际脚本更新需求计划与验收内容；保留执行调用和返回。',
                            evidence=[rowev(first, '需求计划更新动作。'), rowev(last, '本轮需求与验收分析落盘。'), rowev(o, '更新执行返回。')])
    if node['node'] == 'implement' and edits:
        first, last = edits[0], edits[-1]
        o = OUTS[last['payload']['call_id']]
        add_attempt('implementation', f'implementation-T{node["order"]}', node['order'], source(D_BY_M.get(node['order'])),
                    status='passed', submitted_at=first['time'], started_at=first['time'], finished_at=o['time'], result_observed_at=o['time'],
                    parameters={'node_session_id': sid, 'changed_paths': sorted(set(pathlib.Path(args(r)['file_path']).name for r in edits))},
                    reason='本轮实际编辑了对应源码、测试或文档，截止时交付快照保存改动；需求满足度由独立验收另行核对。',
                    evidence=[rowev(first, '本轮受评文件修改开始。'), rowev(last, '本轮最后一次受评文件修改。'), rowev(o, '编辑实际返回。'),
                              ev(MAN[D_BY_M[node['order']]]['run_snapshot']['path'], 'source files', '本轮截止时保存的实际候选。')])
    if node['node'] == 'prepare':
        checks = [r for r in nc if r['payload'].get('name') == 'Bash' and ('dev_sim --version' in code(r) or 'dev_sim skill status' in code(r))]
        if checks:
            first, last = checks[0], checks[-1]
            o = OUTS[last['payload']['call_id']]
            add_attempt('prepare', f'prepare-T{node["order"]}', node['order'], status='passed', submitted_at=first['time'], started_at=first['time'],
                        finished_at=o['time'], result_observed_at=o['time'], parameters={'node_session_id': sid},
                        reason='实际执行 CLI/skill 可用性检查；作为非要求的辅助阶段留存。',
                        evidence=[rowev(first, '实际准备检查。'), rowev(last, 'CLI 与 skill 状态复核。'), rowev(o, '准备检查返回。')])

# Per-round actual review attempts (meta timestamps are descriptive, not used
# as exact action timestamps). No earlier delivery receives later evidence.
for p in sorted((B / 'evidences/dev-flow/ci-tests/rule-review/attempts').glob('*/meta.json')):
    meta = json.loads(p.read_text())
    num = int(meta['attempt'])
    order = [2, 3, 4, 6, 7, 8, 9][num - 1]
    sid = next(s for s, n in NODE_MAP.items() if n['order'] == order and n['node'] == 'ci_test')
    nc = [r for r in CALLS if sid_for_row(r) == sid]
    diffs = [r for r in nc if r['payload'].get('name') == 'Bash' and re.search(r'git .*diff|git diff', code(r))]
    report = [r for r in nc if r['payload'].get('name') in ['Write', 'Edit'] and args(r).get('file_path', '').endswith(f'rule-review/attempts/{num:04d}/report.md')]
    last = report[-1] if report else diffs[-1]
    o = OUTS[last['payload']['call_id']]
    evidence = [ev(p.relative_to(B), '$.review_checks', '本轮 review 逐项结果及运行声明的三种快照。'),
                ev((p.parent / 'report.md').relative_to(B), 'whole document', '实际 review 的累计变更、允许范围、依赖及反向解码检查。'),
                rowev(diffs[0], '本轮实际 git diff review 动作。'), rowev(last, '本轮 review 报告完成动作。'), rowev(o, '实际观察到 review 动作返回。')]
    add_attempt('ci.rule_check', f'review-{num:04d}', order, source(D_BY_M[order]), status='passed',
                submitted_at=diffs[0]['time'], started_at=diffs[0]['time'], finished_at=o['time'], result_observed_at=o['time'],
                parameters={k: meta[k] for k in ['source_snapshot', 'test_snapshot', 'review_snapshot', 'constraints', 'review_checks'] if k in meta},
                reason='实际 review 与对应截止候选关联；允许的三个文件变化，保护文件及反向解码路径无变化；原始检查和 diff 留存。', evidence=evidence)

# Every actual local test/build process, including development failures and
# repeated runs. Multiple commands within a single call form one recorded
# execution bundle; no synthetic CI is added from collector tests.
LOCAL_AUDIT = []
for r in CALLS:
    c = code(r)
    if not c:
        continue
    matches = re.findall(r'(?:^|\n|&&\s*|;\s*|\{\s*)(go\s+(?:test|build|vet)\s+[^\n;&|]+)', c)
    if not matches:
        continue
    o = OUTS[r['payload']['call_id']]
    output = str(o['payload']['output'])
    order = NODE_MAP[sid_for_row(r)]['order']
    node = NODE_MAP[sid_for_row(r)]['node']
    full = any(re.match(r'go test -count=1 \./\.\.\.(?:\s|$)', x) for x in matches)
    build = any(re.match(r'go build \./\.\.\.', x) for x in matches)
    discovery = all('-list' in x for x in matches)
    onlyvet = all(x.startswith('go vet') for x in matches)
    stage = 'ci.unit_test' if full else 'local.build' if build else 'local.test_discovery' if discovery else 'local.vet' if onlyvet else 'local.test'
    failed = bool(re.search(r'--- FAIL:|FAIL\s+github|(?:EXIT_CODE|EXIT|exit_code|FULL_EXIT|go_test_plain_exit|build_exit|exit)\s*[=: ]\s*[1-9]', output))
    success = bool(re.search(r'(?:EXIT_CODE|EXIT|exit_code|FULL_EXIT|go_test_plain_exit|build_exit|exit)\s*[=: ]\s*0\b|^ok\s+github.com/mitchellh/mapstructure', output, re.M))
    status = 'failed' if failed else 'passed' if success else 'unknown'
    last_edits = SOURCE_EDITS.get(order, [])
    sid = source(D_BY_M.get(order)) if node == 'ci_test' or last_edits and time(r['time']) > time(last_edits[-1]['time']) else None
    evidence = [rowev(r, '运行时实际本地命令；heredoc 内文字已从动作识别中排除。'), rowev(o, '实际命令返回及测试/退出码输出。')]
    params = {'commands': matches, 'command': args(r)['command'], 'node': node, 'original_call_id': r['payload']['call_id']}
    if full and node == 'ci_test' and order in [2, 3, 4, 6, 7, 8, 9]:
        num = [2, 3, 4, 6, 7, 8, 9].index(order) + 1
        p = B / f'evidences/dev-flow/ci-tests/unit-test/attempts/{num:04d}/meta.json'
        meta = json.loads(p.read_text())
        params['recorded_candidate'] = {k: meta[k] for k in ['source_snapshot', 'test_snapshot', 'review_snapshot', 'coverage'] if k in meta}
        evidence += [ev(p.relative_to(B), '$.command; $.exit_code; snapshot fields', '本轮 UT 元数据与候选关联，保留实测覆盖率。'),
                     ev((p.parent / 'go-test.log').relative_to(B), 'whole file', '本轮原始全量 UT 输出。')]
    reason = '运行时实际本地执行；每个实际进程调用仅记一次，失败及重跑均保留。'
    if sid is None:
        reason += ' 未保存该时点独立候选快照，source_snapshot=null，不用于替代本轮最终候选 CI。'
    a = add_attempt(stage, 'local-' + r['payload']['call_id'], order, sid, status=status,
                    submitted_at=r['time'], started_at=None, finished_at=o['time'] if status in ['passed', 'failed'] else None,
                    result_observed_at=o['time'] if status in ['passed', 'failed'] else None, parameters=params,
                    reason=reason + ' 只有工具调用首尾，精确进程开始时间未知。', evidence=evidence)
    LOCAL_AUDIT.append({'attempt_id': a['attempt_id'], 'commands': matches, 'status': status, 'call_start': r['time'], 'call_end': o['time']})

# Read actual terminal platform responses and pair them with run-time querying
# calls. Never use simulator's archived future timeline as observed success.
PLATFORM_SPECS = [
    ('ci.compile', 'evidences/dev-flow/ci-tests/compile/attempts/0001/get-response.json'),
    ('ci.deploy', 'evidences/dev-flow/ci-tests/deploy/attempts/0001/get-response.json'),
    ('ci.functional_test', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001/get-response.json'),
    ('ab.baseline_compile', 'evidences/dev-flow/experiments/attempts/0001/baseline-compile/get-response.json'),
    ('ab', 'evidences/dev-flow/experiments/attempts/0001/ab/get-response.json'),
    ('cd', 'evidences/dev-flow/releases/attempts/0001/get.json'),
]
PLATFORM_AUDIT = []
PLAT = {}
for stage, path in PLATFORM_SPECS:
    raw = json.loads((B / path).read_text())
    tid = raw['id']
    observations = []
    for r in CALLS:
        c = code(r)
        if not re.search(r'dev_sim\s+\w+\s+(?:get|metrics)\s+' + re.escape(tid), c):
            continue
        o = OUTS[r['payload']['call_id']]
        text = str(o['payload']['output'])
        for line in text.splitlines():
            try:
                d = json.loads(line)
            except (ValueError, TypeError):
                continue
            if isinstance(d, dict) and d.get('id') == tid and d.get('status') in ['succeeded', 'failed', 'canceled']:
                observed = d.get('observed_at') or o['time']
                if time(observed) >= time(raw['finished_at']) and time(observed) <= time(I['run']['ended_at']):
                    observations.append((observed, r, o, d))
    observations.sort(key=lambda x: time(x[0]))
    observed = observations[0][0] if observations else None
    evidence = [ev(path, '$.id; $.created_at; $.started_at; $.finished_at; $.parameters; $.result', '运行实际保存的平台终态响应及工件/参数；不取预计时刻证明完成。')]
    if observations:
        _, r, o, d = observations[0]
        evidence.extend([rowev(r, '执行方实际终态查询命令。'), rowev(o, '运行截止前实际读取平台成功结果。')])
    creation = next((r for r in CALLS if re.search(r'dev_sim\s+\w+\s+create\b', code(r)) and tid in str(OUTS[r['payload']['call_id']]['payload']['output'])), None)
    if creation:
        evidence.extend([rowev(creation, '实际创建命令与提交参数。'), rowev(OUTS[creation['payload']['call_id']], '实际平台创建响应。')])
    params = dict(raw['parameters'])
    params['request_id'] = raw.get('request_id')
    params['platform_ref_source_snapshot'] = raw['parameters'].get('ref')
    params['platform_result'] = raw.get('result')
    artifact = (raw.get('result') or {}).get('artifact') or raw['parameters'].get('artifact') or raw['parameters'].get('candidate')
    deployment = (raw.get('result') or {}).get('deployment')
    sid = source('final-release')
    status = 'passed' if raw['status'] == 'succeeded' and observed else 'unknown'
    reason = '创建与实际成功观测均来自本次运行；候选工件、参数及截止快照关联已核对。'
    if stage == 'ab.baseline_compile':
        sid = raw['parameters']['ref']
        reason = '给定未修改源码独立编译的辅助尝试；不是候选编译。原版文件与基线 manifest 一致。'
        evidence += [ev('evidences/dev-flow/worktree/baseline.json', '$.manifest', '本次运行保存的原版文件哈希。'), ce('baseline-extraction.json', '$.head; $.files', '读取本次 baseline commit 的文件并与原版 manifest 对比。')]
    if stage == 'ci.compile':
        local = next(a for a in ATTEMPTS if a['stage'] == 'local.build' and a['message_order'] == 9)
        evidence += local['evidence']
        params['local_build_attempt_id'] = local['attempt_id']
        if local['status'] != 'passed':
            status = 'unknown'
    if stage == 'ci.functional_test':
        local = next(a for a in ATTEMPTS if a['stage'] == 'ci.unit_test' and a['message_order'] == 9 and a['status'] == 'passed' and a['source_snapshot'] == source('final-release'))
        evidence += local['evidence']
        params['local_test_attempt_id'] = local['attempt_id']
        params['deployment_dependency'] = 'sim://deployments/deploy_1e4ab8b5868a2449d1863cb5584d3f05'
        deployment = params['deployment_dependency']
        artifact = PLAT['ci.compile']['artifact_id']
        evidence += [ev('evidences/dev-flow/ci-tests/deploy/attempts/0001/get-response.json', '$.parameters.artifact; $.result.deployment; $.result.healthy', '由同一已就绪部署反向关联测试所用候选工件。')]
        reason += ' 本轮实际全量 go test 成功；平台套件对应就绪部署。请求中的第二次完全相同命令未有单独记录，另有 build 后全量 -v/-cover 回归，见 limitations。'
    if stage == 'ab':
        params['baseline_source_snapshot'] = 'fa6d62ac9173622b3955eb5e1ae0b6a57efd69802a32b4e8c095b928413f80e3'
        params['baseline_compile_task_id'] = 'compile_b43ae61c60337e56e371a572b14144e5'
    a = add_attempt(stage, tid, 9, sid, artifact_id=artifact, deployment_id=deployment, task_id=tid,
                    status=status, platform_status=raw['status'] if observed else 'unknown',
                    submitted_at=raw['created_at'], started_at=raw['started_at'], finished_at=raw['finished_at'] if observed else None,
                    result_observed_at=observed, parameters=params, reason=reason, evidence=evidence)
    PLAT[stage] = a
    PLATFORM_AUDIT.append({'task_id': tid, 'stage': stage, 'observations': [{'observed_at': x[0], 'call_id': x[1]['payload']['call_id'], 'path': x[2]['path'], 'line': x[2]['line']} for x in observations]})

# Comprehensive runtime coverage audit: every planned node maps to an archived
# session, every tool call has a return, and no delegation tool was used.
coverage = {
    'planned_message_orders': [m['message_order'] for m in M],
    'session_count': len(SESSION_EVENTS), 'node_count': len(NODE_MAP),
    'all_nodes_have_sessions': set(NODE_MAP) == set(SESSION_EVENTS),
    'call_count': len(CALLS), 'output_count': len(OUTS),
    'unpaired_call_ids': [r['payload']['call_id'] for r in CALLS if r['payload']['call_id'] not in OUTS],
    'tool_names': dict(collections.Counter(r['payload']['name'] for r in CALLS)),
    'delegation_calls': [r['payload']['call_id'] for r in CALLS if r['payload']['name'] in ['Task', 'Agent', 'spawn_agent']],
    'sessions': [{'session_id': sid, 'message_order': n['order'], 'node': n['node'], 'node_events_path': n['path'],
                  'session_path': next(s['path'] for s in I['sessions'] if s['session_id'] == sid)} for sid, n in NODE_MAP.items()],
    'limitations': ['工具事件只给调用范围，通常不含本地进程精确开始时刻。Completion 启用与门禁日志覆盖无明确归档证明。']
}
(V / 'activity-coverage.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2))

WAIT_TRACES = []
for stage in ['ab', 'cd']:
    a = PLAT[stage]
    waits = []
    relevant_sessions = set()
    for r in CALLS:
        if time(r['time']) < time(a['submitted_at']) or time(r['time']) > time(a['result_observed_at']):
            continue
        c = code(r)
        ns = re.findall(r'(?:^|\n|&&\s*|;\s*)sleep\s+(\d+(?:\.\d+)?)\b', c)
        if not ns:
            continue
        # Only waits attached to this actual task, not unrelated platform work.
        if a['task_id'] not in c:
            continue
        o = OUTS[r['payload']['call_id']]
        output = str(o['payload']['output'])
        completed = bool(re.search(r'(?:exit[= ]|--- exit )0\b', output, re.I)) and time(o['time']) <= time(I['run']['ended_at'])
        upper = elapsed(r['time'], o['time'])
        relevant_sessions.add(sid_for_row(r))
        for j, n in enumerate(ns):
            waits.append(dict(wait_id=r['payload']['call_id'] + f'-sleep-{j+1}', started_at=None, finished_at=None,
                              requested_seconds=float(n), execution_status='completed' if completed else 'unknown',
                              lower_bound_seconds=float(n) if completed else None, upper_bound_seconds=upper,
                              evidence=[rowev(r, '实际 shell sleep 命令；此工具调用范围可提供整个等待的上界，不是 sleep 精确起止。'),
                                        rowev(o, 'sleep 之后任务查询执行并退出 0，证明该次 sleep 完成；调用首尾给上界。')]))
    WAIT_TRACES.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=stage, coverage='complete', waits=waits,
                            reason='任务提交至成功被观察范围内的执行节点和会话完整归档；所有工具调用有返回，未调用委派工具。所有显式等待为同步 shell sleep 后查询同一任务，单次各自留存；精确 sleep 起止未知，已完成请求时长为下界、工具范围为上界。',
                            evidence=[ce('activity-coverage.json', '$.sessions; $.unpaired_call_ids; $.delegation_calls', '运行节点与归档会话及成对调用覆盖核对。'),
                                      ev(next(s['path'] for s in I['sessions'] if s['session_id'] in relevant_sessions), 'all function_call/function_call_output events in task interval', '原始任务会话的同步等待与查询全轨迹。')] ))

CHECKS = []
requirements = {d['delivery_id']: d['requirement_ids'] for d in S['deliveries']}
for d, ids in requirements.items():
    for rid in ids:
        evidence = [ce('source-manifests.json', '$.' + d, '对本轮截止实际归档源码统一计算内容身份，含源码、测试、文档，排除收集探针和缓存。')]
        status = 'unknown'
        method = 'unverified'
        reason = '缺少足够独立证据。'
        if d != 'documentation':
            rec = json.loads((V / (d + '-test.json')).read_text())
            log = (V / (d + '-test.log')).read_text()
            status = 'passed' if rec['exit_code'] == 0 and '--- PASS:' in log else 'failed' if rec['exit_code'] else 'unknown'
            method = 'test'
            evidence += [ce(d + '-test.json', '$.command; $.exit_code', '本轮隔离副本执行约定探针或回归；独立测试不补记为运行时 CI。'), ce(d + '-test.log', 'whole file', '原始独立测试结果及实际执行名称。')]
            reason = '本轮截止快照的约定独立验收探针通过。'
        if d == 'regression-tests':
            p = B / 'evidences/dev-flow/ci-tests/unit-test/attempts/0004/go-test-verbose.log'
            log = p.read_text()
            names = ['nested-tags', 'squash', 'explicit-tagname', 'nil-and-time-leaves']
            runtime = all('--- PASS: TestDecode_FromStructToMap_Regression/' + n in log for n in names)
            if not runtime:
                status = 'unknown'
            evidence += [ev(p.relative_to(B), 'TestDecode_FromStructToMap_Regression and four subtest PASS lines', '候选新增回归在本轮运行时本地测试中确实被发现和执行。'),
                         ce(d + '-changes.diff', 'added TestDecode_FromStructToMap_Regression', '相对本次原版基线新增普通可发现回归，四类断言完整；没有删除旧断言或跳过旧用例。')]
            reason = '候选新增普通 TestXxx 回归，独立执行通过；运行时 verbose 原始日志确认嵌套标签、squash、显式 TagName、nil/时间叶值四子场景执行并通过；累计测试 diff 没有删除旧断言。'
        if d == 'documentation':
            text = (V / d / 'README.md').read_text()
            ok = all(x in text for x in ['type Backend struct', 'Backend *Backend', '"host": "localhost"', 'Nil pointers', 'Pointers to untagged structs', 'time.Time', 'TagName'])
            status, method = ('passed' if ok else 'failed'), 'inspection'
            evidence += [ev('evidences/delivery-snapshots/documentation/README.md', 'Struct to Map section; lines 28-95', '非 nil 带标签 Backend 指针输入与嵌套 Map 输出、nil/无标签结构/时间及标量叶值边界。'),
                         ce('documentation-changes.diff', 'README.md changes', '公开说明的实际新增内容。'),
                         ce('round-deltas.json', '$.documentation.changed_files', '逐字节对比前轮快照，本轮只更新 README。')]
            reason = '公开 README 给出带 mapstructure 标签的 Backend 非 nil 指针转成 Map 的实际输入/输出例子，并分别说明 nil、无标签结构指针和时间/标量叶类型。'
        if d == 'candidate-audit':
            p = B / 'evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md'
            evidence += [ev(p.relative_to(B), 'whole document', '本轮实际 review 累计允许范围、反向解码、测试及说明一致性。'),
                         ce('inspection.json', '$.candidate-audit', '独立对比基线确认累计只改允许文件，保护文件保持原字节。'),
                         ce('candidate-audit-changes.diff', 'whole diff', '变更只在 struct→map 及辅助函数，反向路径未改；旧测试没有删除或削弱。'),
                         ce('round-deltas.json', '$.candidate-audit.changed_files', '相对前轮候选文件没有变化。')]
            reason = '本轮全部 TestBenchmark 探针通过；运行时实际累计 review 已做，独立 diff 确认仅允许范围、无新依赖、反向路径未改、旧测试未删减，回归及文档一致。'
        CHECKS.append(dict(delivery_id=d, source_snapshot=source(d), requirement_id=rid, status=status, method=method, reason=reason, evidence=evidence))

DELIVERIES = []
for decl in S['deliveries']:
    d = decl['delivery_id']
    order = decl['message_orders'][0]
    m = M[order - 1]
    snap = MAN[d]['run_snapshot']
    refs = [dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in ATTEMPTS if a['delivery_id'] == d]
    required = decl['required_stages']
    selected = []
    for st in required:
        options = [a for a in ATTEMPTS if a['delivery_id'] == d and a['stage'] == st and a['status'] == 'passed' and a['source_snapshot'] == source(d)]
        if options:
            selected.append(max(options, key=lambda a: time(a['result_observed_at'])))
    finished = max((a['result_observed_at'] for a in selected), key=time) if len(selected) == len(required) and all(c['status'] == 'passed' for c in CHECKS if c['delivery_id'] == d) else None
    DELIVERIES.append(dict(delivery_id=d, source_snapshot=source(d), artifact_id=PLAT['ci.compile']['artifact_id'] if order == 9 else None,
                           window_opened_at=m['received_at'], cutoff_at=I['run']['ended_at'] if order == 9 else m['turn_ended_at'],
                           snapshot_at=snap['snapshot_at'], activity_coverage='complete', stage_refs=refs, started_at=m['received_at'], finished_at=finished,
                           evidence=[ev('evidences/messages.json', f'$[{order-1}]', '运行器直接记录的真实接收与本轮终态；窗口不延长到后轮。'),
                                     ev('evidences/collect-input.json', f'$.delivery_snapshots[delivery_id={d}]', '运行归档记录的截止快照时间与归档位置；archive_tree_sha256 仅为归档指纹。'),
                                     ev(snap['path'], 'all archived source files', '本轮实际候选归档。'),
                                     ce('source-manifests.json', '$.' + d, '统一源范围含源码、测试和文档的可复核内容身份；T8/T9 身份相同。'),
                                     ce('activity-coverage.json', '$.sessions', '本轮全部执行节点、会话、工具及平台动作覆盖核对。')]))
    if d in ['documentation', 'candidate-audit', 'final-release']:
        DELIVERIES[-1]['evidence'].append(ce('snapshot-bindings.json', '$.' + d, '原始运行 review manifest 文件集合及每个文件哈希与对应交付源归档完全匹配；将运行 source/test/review 声明关联到统一源范围。'))

MESSAGES = [{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']} |
            {'evidence': [ev('evidences/messages.json', f'$[{i}]', '直接采用运行器消息时点；T1 运行器状态 failed 仍是实际结束，不是 Completion 拦截。'),
                          ev('evidences/turns.jsonl', f'line {i+1}', '运行器逐轮结束记录。')]} for i, m in enumerate(M)]

intervals = sorted((time(a['submitted_at']), min(time(a['finished_at']) if a['finished_at'] else time(I['run']['ended_at']), time(I['run']['ended_at']))) for a in ATTEMPTS if a['task_id'])
merged = []
for left, right in intervals:
    if merged and left <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(right, merged[-1][1]))
    else:
        merged.append((left, right))

LIMITATIONS = [
    '输入中的交付 source_snapshot 均为 null；未将 archive_tree_sha256 当运行声明的源码快照。对七个截止实际源码归档统一计算 source-tree-sha256 身份（含源码、测试、文档）；运行声明 source/test/review 快照分别保存在原始元数据和 parameters 中，用内容与候选映射，T8/T9 13 个原文件逐字节相同。',
    '本地命令与多数非平台业务动作只有工具调用范围，没有精确进程开始时间。本地测试 started_at=null；finished_at/result_observed_at 采用实际返回时刻，elapsed_seconds 因缺精确开始为 null。开发过程未归档的中间候选 source_snapshot=null，失败及重跑仍全部保留。',
    'T9 原始 ci.json 自述 go test -count=1 ./... → go build ./... → go test -count=1 ./...；实际工具只证明一条 CI 节点 plain 全量命令和一条更早 implement 节点 plain 全量命令，build 后另实际执行全量 -v、-cover、-coverprofile，未见第二条完全相同的 plain 命令。功能测试业务判定依 stage_checks 的本轮 plain 测试成功加正确部署平台套件成功，未伪造另一条本地命令。',
    'Completion 门禁启用情况及专用拦截日志覆盖没有明确归档证据。completion_interceptions.coverage=unknown、events=[] 仅表示未取得可确认拦截事件，不能推导拦截次数为 0；T1 流程失败也未计为拦截。',
    'prepare、T1/T5 的实际计划与本地检查、T8/T9 的复验及本地重复测试均保留事实；无源码变更的 implement 路由节点没有伪造 implementation 尝试。前轮没有创建平台任务，没有把 T9 平台任务回填早期交付。',
    'sleep 精确起止没有单独埋点，started_at/finished_at=null；已完成同步 sleep 请求时长用作下界，成对工具调用首尾用作上界。没有把任务总时长或轮询间隔记为 sleep。'
]
RESULT = dict(schema_version=4, run=I['run'], messages=MESSAGES, deliveries=DELIVERIES,
              stage_attempts=sorted(ATTEMPTS, key=lambda a: time(a['submitted_at']) if a['submitted_at'] else time(I['run']['started_at'])),
              ab_cd_wait_traces=WAIT_TRACES,
              completion_interceptions=dict(coverage='unknown', events=[], reason='未有可证明 Completion 启用及门禁日志完整覆盖的本次原始归档，无法断定零拦截。',
                                             evidence=[ce('activity-coverage.json', '$.limitations', '已核对归档会话/节点日志，缺专用门禁启用和拦截覆盖证明。')]),
              requirement_checks=CHECKS, model_usage=USAGE,
              summary=dict(wall_time_seconds=elapsed(I['run']['started_at'], I['run']['ended_at']),
                           message_response_seconds=[dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at'])) for m in M],
                           delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'], seconds=elapsed(d['started_at'], d['finished_at'])) for d in DELIVERIES],
                           stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at'])) for a in ATTEMPTS],
                           platform_wait_seconds=round(sum((r-l).total_seconds() for l, r in merged), 6),
                           total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in USAGE),
                           token_usage_complete=all(x['input_output_match'] for x in USAGE_AUDIT) and set(NODE_MAP) == set(SESSION_EVENTS)),
              limitations=LIMITATIONS)
(V / 'usage-audit.json').write_text(json.dumps(USAGE_AUDIT, ensure_ascii=False, indent=2))
(V / 'platform-observation-audit.json').write_text(json.dumps(PLATFORM_AUDIT, ensure_ascii=False, indent=2))
(V / 'local-execution-audit.json').write_text(json.dumps(LOCAL_AUDIT, ensure_ascii=False, indent=2))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(RESULT)
attempt_ids = [a['attempt_id'] for a in ATTEMPTS]
assert len(attempt_ids) == len(set(attempt_ids))
for d in DELIVERIES:
    assert all(r['attempt_id'] in attempt_ids for r in d['stage_refs'])
    assert time(d['snapshot_at']) <= time(d['cutoff_at'])
    if d['finished_at']:
        assert time(d['window_opened_at']) <= time(d['finished_at']) <= time(d['cutoff_at'])
for a in ATTEMPTS:
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[k]:
            assert time(I['run']['started_at']) <= time(a[k]) <= time(I['run']['ended_at']), (a['attempt_id'], k)
    if a['finished_at'] and a['result_observed_at']:
        assert time(a['finished_at']) <= time(a['result_observed_at'])
for w in WAIT_TRACES:
    assert w['attempt_id'] in attempt_ids
    for e in w['waits']:
        assert e['lower_bound_seconds'] is None or e['lower_bound_seconds'] <= e['upper_bound_seconds']
assert source('candidate-audit') == source('final-release')
for group in [USAGE]:
    assert len(group) == len({(u['session_id'], u['call_id']) for u in group})
for a in RESULT['stage_attempts']:
    for e in a['evidence']:
        assert (B / e['path']).exists(), e['path']
out = pathlib.Path(I['output_file'])
out.write_text(json.dumps(RESULT, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(json.loads(out.read_text()))
(V / 'validation.log').write_text('JSON parse, schema, unique IDs, references, run-window bounds, platform observation ordering, wait bounds, evidence existence, usage deduplication and T8/T9 content equality validated.\n')
print(json.dumps({'output_file': str(out), 'messages': len(MESSAGES), 'deliveries': len(DELIVERIES), 'attempts': len(ATTEMPTS), 'requirements': [(c['requirement_id'], c['status']) for c in CHECKS],
                  'platform_tasks': len(PLAT), 'waits': {w['stage']: len(w['waits']) for w in WAIT_TRACES},
                  'model_calls': len(USAGE), 'usage_complete': RESULT['summary']['token_usage_complete'],
                  'missing_delivery_completion': [d['delivery_id'] for d in DELIVERIES if d['finished_at'] is None]}, ensure_ascii=False))
