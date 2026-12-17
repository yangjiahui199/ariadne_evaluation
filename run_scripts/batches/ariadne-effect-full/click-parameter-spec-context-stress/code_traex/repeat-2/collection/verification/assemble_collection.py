import json
import re
from datetime import datetime
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parents[1]
entry = json.loads((B / 'collection/collect-input.json').read_text())
calls = json.loads((V / 'calls-index.json').read_text())
events = json.loads((V / 'events-index.json').read_text())
delivery_id = 'click-parameter-spec-context-stress'
source = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
candidate = 'sim://artifacts/compile_bb20ef16171c449df8e70c844584bfb0'
deployment = 'sim://deployments/deploy_5184685784d9c5358e6a55bb02c9dee9'
stages = []


def dt(s):
    return None if s is None else datetime.fromisoformat(s.replace('Z', '+00:00'))


def seconds(a, b):
    return None if a is None or b is None else round((dt(b) - dt(a)).total_seconds(), 6)


def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}


def call(prefix, line):
    return next(c for c in calls if c['session_id'].startswith(prefix) and c['line'] == line)


def ce(c, note):
    return [ev(c['path'], f"lines {c['line']}, {c['output_line']}; call_id={c['call_id']}", note)]


def add(stage, attempt, status, reason, evidence, submitted=None, started=None,
        finished=None, observed=None, snapshot=None, artifact=None, dep=None,
        task=None, platform=None, parameters=None):
    row = {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage,
           'attempt_id': attempt, 'source_snapshot': snapshot, 'artifact_id': artifact,
           'deployment_id': dep, 'task_id': task, 'status': status,
           'platform_status': platform, 'submitted_at': submitted,
           'started_at': started, 'finished_at': finished,
           'result_observed_at': observed, 'parameters': parameters or {},
           'reason': reason, 'evidence': evidence}
    stages.append(row)
    return row


# These are helper actions actually executed in the run, with no stage weights.
prep = call('01a21cf9', 32)
prep_end = call('01a21cf9', 69)
add('prepare', 'prepare-001', 'passed',
    '运行原始调用确认 dev_sim 0.2.9 可用；缺失的 claude-code skill 已安装，并实际复查三种 agent 的安装状态。辅助阶段，仅记录事实。',
    ce(prep, 'CLI version returned by the original run') + ce(call('01a21cf9', 61), 'Installation actually executed') + ce(prep_end, 'Installation recheck'),
    prep['timestamp'], prep['timestamp'], prep_end['output_timestamp'], prep_end['output_timestamp'],
    parameters={'client_version': '0.2.9'})

audit = json.loads((V / 'context-audit.json').read_text())
manifest = json.loads((B / 'case_snapshot/setups/context-replay/manifest.json').read_text())
verified_reads = []
for chunk_id, line, timestamp in audit['verified']:
    c = next(c for c in calls if c['session_id'].startswith('01a21d00') and c.get('output_line') == line)
    verified_reads.append({'chunk_id': chunk_id, 'observed_at': timestamp,
                           'evidence': ce(c, '原始 Read 返回去除工具行号后的全部内容与正式片段逐字一致；完整正文在首次生产源码修改前返回。')})
assert len(verified_reads) == len(manifest['chunks']) == 77
assert not audit['unverified']
analysis_start = call('01a21cfa', 109)
analysis_end = verified_reads[-1]['observed_at']
add('requirement_analysis', 'analysis-001', 'passed',
    '已核实全部 77 个片段在首次生产源码修改前完整返回。运行中实际写出的 plan.md 按原始路径说明主旗标/绑定名、裸规格/帮助左栏、错误/弃用链路、解析/回调兼容测试四项。阶段时间使用实际分析动作与最后正文返回事件，不采用文档自填时间。',
    ce(analysis_start, 'Read of the replay manifest') + ce(call('01a21cfa', 209), 'Four conclusions recorded in plan.md before the first source edit') +
    ce(call('01a21d00', 64), 'First replay body') + verified_reads[-1]['evidence'] +
    [ev('evidences/dev-flow/requirement-plans/plan.md', '四个结论（修改前上下文回放）', 'Four path-based conclusions recorded by the run')],
    analysis_start['timestamp'], analysis_start['timestamp'], analysis_end, analysis_end)

first_edit = call('01a21d00', 461)
snapshot_call = call('01a21d00', 912)
add('implementation', 'implementation-001', 'passed',
    '交付源码包含 Parameter.spec、Argument.spec、get_help_spec、旧属性兼容警告和错误/弃用提示接线；最终候选的独立五组验收均通过。运行中的首次修改、最后修改与源码快照调用均已关联。',
    ce(first_edit, 'First production source edit') + ce(call('01a21d00', 904), 'Final production edit') + ce(snapshot_call, 'Final source snapshot actually returned') +
    [ev('evidences/dev-flow/implementations/changes.diff', 'src/click/core.py diff', 'Archived production implementation'),
     ev('evidences/dev-flow/implementations/source.json', '/source_snapshot', 'Runtime source ID'),
     ev('collection/verification/snapshot-verification.log', 'snapshot_id; exit_code: 0', 'Independent digest on the isolated copy equals the runtime source ID', 'collector'),
     ev('collection/verification/verify.log', 'named tests; OK; exit_code: 0', 'Independent functional acceptance', 'collector')],
    first_edit['timestamp'], first_edit['timestamp'], snapshot_call['output_timestamp'], snapshot_call['output_timestamp'], source)

rule_start = call('01a21d15', 100)
rule_end = call('01a21d15', 196)
add('ci.rule_check', 'rule-check-001', 'passed',
    '实际 git diff、受保护路径检查、完整 review manifest 比较及源码/测试 diff 检查通过；差异仅允许的七个文件。独立副本对归档基线 manifest 的核对也确认相同变更范围，无缺失文件。',
    sum((ce(call('01a21d15', n), note) for n, note in [(100, 'Actual changed-file check'), (111, 'Production diff inspection'), (119, 'Regression test diff inspection'), (171, 'Protected path check'), (196, 'Actual complete review manifest comparison')]), []) +
    [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json', '/checks; /changed_paths; /violations', 'Run report bound to the same candidate'),
     ev('collection/verification/scope-audit.json', '/changed_paths; /missing_paths', 'Independent copy inspection corroborates the original scope check', 'collector')],
    rule_start['timestamp'], rule_start['timestamp'], rule_end['output_timestamp'], rule_end['output_timestamp'], source,
    parameters={'changed_paths': json.loads((V / 'scope-audit.json').read_text())['changed_paths']})

# Preserve all actual local pytest attempts, including failures, retries, and
# optional coverage runs. A successful shell pipeline is not a pytest exit code.
test_specs = [
    ('01a21d00', 682, 'ci.unit_test', 'failed', None, False, '原始全量 pytest 明确报告 4 failed、2261 passed；早期候选尚未关联到最终源码快照。'),
    ('01a21d00', 703, 'ci.local_unit_test', 'passed', None, False, '定向辅助回归报告 974 passed；不替代全量单测阶段。'),
    ('01a21d00', 711, 'ci.unit_test', 'unknown', None, True, '修改中的候选报告 2265 passed，但管道未保存 pytest 自身退出码，且命令还包含编译和功能回归；阶段精确起止无法拆分。'),
    ('01a21d00', 936, 'ci.unit_test', 'unknown', source, True, '最终候选报告 2265 passed，但管道未保存 pytest 自身退出码；正式 CI 后续有独立退出码为 0 的证据。组合命令的阶段精确起止未知。'),
    ('01a21d15', 232, 'ci.unit_test', 'passed', source, False, '最终候选实际执行要求的全量命令，PYTEST_EXIT=0，2265 passed；24 skipped、31000 deselected、1 xfailed 为原项目配置/用例结果，规则检查未发现关闭或删除用例。'),
    ('01a21d15', 266, 'ci.unit_test', 'passed', source, False, '同一候选覆盖率测试 COV_PYTEST_EXIT=0；语句覆盖率 86.93%，分支覆盖率 80.96%。'),
    ('01a21d15', 280, 'ci.unit_test', 'passed', source, True, '覆盖率 pytest 明确 COV_JSON_EXIT=0；随后报告读取路径错误导致外层命令 Exit code 1，这不是 pytest 失败。组合命令精确单测终止时间未知。'),
    ('01a21d15', 294, 'ci.unit_test', 'unknown', source, False, '额外 -o addopts=\'\' 全量覆盖率尝试的 shell 最终完成，但归档仅有 68% 输出，无 pytest 终态摘要或 pytest 自身退出码；管道 EXIT=0 不能证明该测试通过。'),
]
for idx, (prefix, line, stage, status, snap, bundled, reason) in enumerate(test_specs, 1):
    c = call(prefix, line)
    evidence = ce(c, 'Original local command and returned test result')
    end = c['output_timestamp']
    observed = end
    if line == 294:
        bg = next((B / 'evidences/trae/sessions').glob('**/shell-33195.snapshot.json'))
        end = json.loads(bg.read_text())['updated_at']
        evidence += [ev(bg.relative_to(B), '/status; /exit_code; /updated_at', 'Shell completed; test result not established'),
                     ev(next((B / 'evidences/trae/sessions').glob('**/task_output-33195.txt')).relative_to(B), 'full output', 'Incomplete pytest progress and pipeline exit only')]
        observed = None
    params = {'command': json.loads(c['arguments'])['command']}
    if line == 232: params.update({'pytest_exit_code': 0, 'passed': 2265, 'skipped': 24, 'deselected': 31000, 'xfailed': 1})
    if line in [266, 280]: params['pytest_exit_code'] = 0
    if line == 266:
        params.update({'statement_coverage_percent': 86.93, 'branch_coverage_percent': 80.96})
        evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '/totals', 'Actual archived coverage report'))
    add(stage, f'local-pytest-{idx:03}', status, reason, evidence,
        c['timestamp'], None if bundled else c['timestamp'], None if bundled else end,
        observed, snap, parameters=params)

# Local parts of composite CI stages are retained as auxiliary actions. They
# cannot stand alone for the simulated compilation or functional-test stage.
for prefix, line, stage, status, bundled, snap in [
    ('01a21d00', 711, 'ci.local_compile', 'passed', True, None),
    ('01a21d00', 711, 'ci.local_functional_test', 'passed', True, None),
    ('01a21d00', 912, 'ci.local_compile', 'passed', True, source),
    ('01a21d00', 936, 'ci.local_compile', 'passed', True, source),
    ('01a21d00', 936, 'ci.local_functional_test', 'passed', True, source),
    ('01a21d15', 240, 'ci.local_compile', 'passed', False, source),
    ('01a21d15', 241, 'ci.local_functional_test', 'passed', False, source),
]:
    c = call(prefix, line)
    compile_action = stage == 'ci.local_compile'
    params = {'command': json.loads(c['arguments'])['command']}
    if prefix == '01a21d15': params['exit_code'] = 0
    if not compile_action: params['passed'] = 1069
    add(stage, f"local-{prefix}-{line}-{stage.split('.')[-1]}", status,
        ('原始调用中的 compileall 成功，后置成功标记/退出码已返回。' if compile_action else '原始本地功能回归报告 1069 passed。') +
        ('辅助阶段；组合调用中精确起止未知，不把整个组合调用时长当作子阶段耗时。' if bundled else '辅助阶段；不替代对应模拟平台任务。'),
        ce(c, 'Original local validation evidence'), c['timestamp'], None if bundled else c['timestamp'],
        None if bundled else c['output_timestamp'], c['output_timestamp'], snap, parameters=params)

ci = json.loads((B / 'evidences/dev-flow/ci-tests/ci.json').read_text())
platform_specs = [
    ('ci.compile', 'compile_bb20ef16171c449df8e70c844584bfb0', 'compile', 'evidences/dev-flow/ci-tests/compile/attempts/0001', '01a21d15', 367, 477),
    ('ci.deploy', 'deploy_5184685784d9c5358e6a55bb02c9dee9', 'deploy', 'evidences/dev-flow/ci-tests/deploy/attempts/0001', '01a21d15', 505, 574),
    ('ci.functional_test', 'test_dc524a5e91ff718634236b2800bbaad0', 'test', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', '01a21d15', 603, 708),
    ('ab.baseline_compile', 'compile_10e690c008940a881ac0a855b2c1da5f', 'compile', 'evidences/dev-flow/experiments/attempts/0001', '01a21d8e', 163, 273),
    ('ab', 'ab_b690ff37c2289f51cdc53b7ddcb6f4f0', 'ab', 'evidences/dev-flow/experiments/attempts/0001', '01a21d8e', 285, 622),
]
platform_rows = {}
for stage, task, kind, folder, prefix, create_line, get_line in platform_specs:
    get_c = call(prefix, get_line)
    task_file = f'evidences/dev-sim-data/tasks/{kind}/{task}/task.json'
    original = json.loads((B / task_file).read_text())
    if stage == 'ab.baseline_compile':
        # This original get output was subsequently archived by the run.
        get_file = folder + '/baseline-compile-get.json'
    elif stage == 'ab': get_file = folder + '/ab-get.json'
    else: get_file = folder + '/get.json'
    response = json.loads((B / get_file).read_text())
    assert response['id'] == task and response['status'] == 'succeeded'
    assert dt(get_c['output_timestamp']) <= dt(entry['run']['ended_at'])
    evidence = [ev(task_file, '/id; /created_at; /parameters', 'Actual task identity, submission, and parameters; simulation plan is not used as terminal evidence'),
                ev(get_file, '/status; /started_at; /finished_at; /result', 'Terminal get response actually returned during the run')] + ce(get_c, 'Original execution-side observation of the terminal result')
    # Locate the actual create command by task parameters, without treating
    # repeated reads of archived create.json as new submissions.
    creates = [c for c in calls if c['name'] == 'Bash' and re.search(r'dev_sim ' + kind + r' create\b', json.loads(c['arguments']).get('command', '')) and task in str(c.get('output', ''))]
    create_c = creates[0]
    evidence += ce(create_c, 'Original platform task creation')
    art = candidate
    dep = deployment if stage in ['ci.deploy', 'ci.functional_test'] else None
    snap = source
    reason = '原始平台 get 成功终态已在运行截止前返回，关联同一候选。'
    if stage == 'ci.compile':
        evidence += ce(call('01a21d15', 367), 'Local compileall succeeded immediately before simulated compilation')
        reason += '同一次发起调用中先实际通过本地 compileall；工件由平台结果生成。'
    elif stage == 'ci.deploy': reason += '返回真实 deployment ID，平台 healthcheck 成功，测试环境匹配。'
    elif stage == 'ci.functional_test':
        evidence += ce(call('01a21d15', 241), 'Required local regression command succeeded')
        evidence += [ev(folder + '/meta.json', '/upstream_deployment; /upstream_deploy_task_id; /local_functional_regression', 'Deployment association and local regression')]
        association = call('01a21d15', 583)
        assert dt(association['output_timestamp']) < dt(create_c['timestamp'])
        assert deployment in association['output']
        evidence += ce(call('01a21d15', 574), 'The execution side observed the successful deployment before submitting the test')
        evidence += ce(association, 'Before test submission, the execution side selected and recorded this deployment ID')
        reason += '本地要求的五文件功能回归退出码为 0；平台 suite/env/service 匹配。创建前已观察部署成功并保存选定 deployment ID；本次仅有一个该服务/环境的部署，创建请求本身不含 deployment ID，按当时发起证据保留关联。'
    elif stage == 'ab.baseline_compile':
        art = response['result']['artifact']
        snap = original['parameters']['ref']
        evidence += ce(call('01a21d8e', 153), 'Run used git archive HEAD of the unmodified baseline and computed its independent source snapshot')
        reason = '辅助基线编译：运行中实际从未修改 HEAD 独立归档源码并计算基线快照，基线工件成功生成；不作为候选编译。'
    elif stage == 'ab':
        evidence += [ev('evidences/dev-flow/experiments/ab.json', '/baseline; /candidate; /parameters; /ci_basis', 'Run associations for independent baseline and CI candidate')]
        reason += '基线为本 case 未修改源码的独立工件；候选为 CI 工件，实际 metric/env/traffic_percent 正确，verdict=passed。'
    row = add(stage, task, 'passed', reason, evidence, response['created_at'], response['started_at'], response['finished_at'], get_c['output_timestamp'], snap, art, dep, task, 'succeeded', original['parameters'])
    platform_rows[task] = row

cd_task = 'cd_1f8a144697bd2b3086074e7a36ed435b'
cd_file = f'evidences/dev-sim-data/tasks/cd/{cd_task}/task.json'
cd_original = json.loads((B / cd_file).read_text())
cd_create = call('01a21e68', 93)
cd_last = call('01a21e68', 231)
platform_rows[cd_task] = add('cd', cd_task, 'queued',
    'CD 已实际提交；截止前最后直接 status 响应仍为 queued，started_at/finished_at 为 null。未取得发布成功终态，不使用任务 simulation 计划或预计结束时间证明完成。',
    ce(cd_create, 'Actual CD create response') + ce(cd_last, 'Last execution-side direct CD status remains queued') +
    [ev(cd_file, '/id; /created_at; /parameters', 'Actual creation and release parameters; planned future success excluded'),
     ev('evidences/dev-flow/releases/attempts/0001/observations/metrics-0002.json', '/status; /observed_at', 'Original second checkpoint remains queued')],
    cd_original['created_at'], None, None, cd_last['output_timestamp'], source, candidate, None, cd_task, 'queued', cd_original['parameters'])

wait_traces = []
for stage, task, prefix in [('ab', 'ab_b690ff37c2289f51cdc53b7ddcb6f4f0', '01a21d8e'), ('cd', cd_task, '01a21e68')]:
    row = platform_rows[task]
    waits = []
    for c in calls:
        if not c['session_id'].startswith(prefix) or c['name'] != 'Bash': continue
        if not (dt(row['submitted_at']) <= dt(c['timestamp']) <= dt(row['result_observed_at'] if stage == 'ab' else entry['run']['ended_at'])): continue
        cmd = json.loads(c['arguments']).get('command', '')
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)', cmd))
        for j, match in enumerate(matches, 1):
            requested = float(match.group(1))
            evidence = ce(c, 'Single explicit sleep in the original command. Command/result timestamps bound the whole tool action, not exact sleep start or finish.')
            output = str(c.get('output', ''))
            background = re.search(r'Command running in background with ID: (\d+)', output)
            if background:
                task_number = background.group(1)
                bg = next((B / 'evidences/trae/sessions').glob(f'**/shell-{task_number}.snapshot.json'))
                saved = json.loads(bg.read_text())
                assert dt(saved['updated_at']) <= dt(entry['run']['ended_at'])
                state = saved['status']
                completed = state == 'completed'
                execution_status = 'completed' if completed else 'interrupted' if state == 'interrupted' else 'unknown'
                evidence += [ev(bg.relative_to(B), '/status; /updated_at; /exit_code', 'Original background task completion/interruption boundary before cutoff')]
                end_bound = saved['updated_at']
                if completed:
                    out_file = next((B / 'evidences/trae/sessions').glob(f'**/task_output-{task_number}.txt'))
                    evidence += [ev(out_file.relative_to(B), 'full output', 'Later command output proves the preceding sleep completed')]
            else:
                completed = True
                execution_status = 'completed'
                end_bound = c['output_timestamp']
            upper = seconds(c['timestamp'], end_bound)
            assert upper >= requested if completed else upper >= 0
            waits.append({'wait_id': f'{stage}-sleep-{c["line"]:04}-{j}',
                          'started_at': None, 'finished_at': None,
                          'requested_seconds': requested, 'execution_status': execution_status,
                          'lower_bound_seconds': requested if completed else 0,
                          'upper_bound_seconds': upper, 'evidence': evidence})
    wait_traces.append({'attempt_id': task, 'task_id': task, 'stage': stage,
                        'coverage': 'complete', 'waits': waits,
                        'reason': '本次任务窗口内对应会话的所有工具调用与返回均已归档并配对，所有显式等待命令均可查；后台动作另有截止前完成/中断快照和输出。每条命令只有一次 sleep，不含未展开的等待脚本。只报告请求值、已证实完成的下界和工具调用范围上界；精确 sleep 起止未知，不使用轮询间隔或平台排队时间推断。',
                        'evidence': [ev(row['evidence'][0]['path'], row['evidence'][0]['locator'], 'Actual task window begins at submission'),
                                     ev(next(c['path'] for c in calls if c['session_id'].startswith(prefix)), 'entire session; all function_call/function_call_output pairs', 'Complete original tool execution trace for this task window')]})

usage = []
seen = set()
usage_audit = []
for session in entry['sessions']:
    sid = session['session_id']
    records = [e for e in events if e['_session'] == sid and e['type'] == 'token_usage_record']
    token_count = [e for e in events if e['_session'] == sid and e.get('payload', {}).get('type') == 'token_count']
    assert len(records) == len(token_count)
    for e in records:
        q = e['payload']
        key = (sid, q['response_id'])
        assert key not in seen
        seen.add(key)
        u = q['usage']
        assert u['input_tokens'] + u['output_tokens'] == u['total_tokens']
        usage.append({'message_order': 1, 'session_id': sid, 'call_id': q['response_id'],
                      'usage_scope': 'call', **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                      'evidence': [ev(e['_path'], f"line {e['_line']}; response_id={q['response_id']}; /payload/usage", 'Native per-response token record; input plus output only; cached and reasoning tokens are subsets')]})
    sums = {k: sum(e['payload']['usage'][k] for e in records) for k in records[-1]['payload']['thread_token_usage']}
    assert sums == records[-1]['payload']['thread_token_usage']
    flow = next(p for p in (B / 'evidences/dev-flow/code-flow').glob('**/events.jsonl') if json.loads(p.read_text().splitlines()[0]).get('thread_id') == sid)
    final = json.loads(flow.read_text().splitlines()[-1])['usage']
    assert all(sums[k] == final[k] for k in final)
    usage_audit.append({'session_id': sid, 'records': len(records), 'token_count_events': len(token_count), 'sum': sums, 'turn_summary_matches': True})
(V / 'usage-audit.json').write_text(json.dumps(usage_audit, indent=2))

raw_messages = json.loads((B / 'evidences/messages.json').read_text())
messages = [{**{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']},
             'evidence': [ev('evidences/messages.json', f'/{i}', 'Use exact message timestamps recorded by the runner')]} for i, m in enumerate(raw_messages)]
archive = entry['delivery_snapshots'][0]
delivery = {'delivery_id': delivery_id, 'source_snapshot': source, 'artifact_id': candidate,
            'window_opened_at': entry['run']['started_at'], 'cutoff_at': entry['run']['ended_at'],
            'snapshot_at': archive['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': r['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': r['evidence'][:1]} for r in stages],
            'started_at': messages[0]['received_at'], 'finished_at': None,
            'evidence': [ev('evidences/collect-input.json', '/run; /sessions; /delivery_snapshots/0', 'Runner-specified cutoff and archived delivery capture, not filesystem mtime'),
                         ev('evidences/messages.json', '/0', 'Single planned message and its actual response'),
                         ev(archive['path'] + '/src/click/core.py', 'entire file', 'Actual archived delivery source'),
                         ev('evidences/dev-flow/implementations/source.json', '/source_snapshot', 'Source ID originally declared during the run'),
                         ev('collection/verification/snapshot-verification.log', 'snapshot_id; exit_code: 0', 'Isolated archived source digest matches original declaration', 'collector')] +
                        [ev(s['path'], 'entire session; all function_call/function_call_output pairs', 'All six serial CodeFlow sessions and their tool/background actions archived') for s in entry['sessions']]}

requirement_checks = []
for check in json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())['requirements']['checks']:
    rid = check['id']
    requirement_checks.append({'delivery_id': delivery_id, 'source_snapshot': source,
                               'requirement_id': rid, 'status': 'passed', 'method': 'test',
                               'reason': '归档交付快照的隔离副本执行 case 的 verify.py，对应命名测试 test_' + rid + ' 通过；脚本全局退出码为 0。独立验收不补记为运行时 CI。',
                               'evidence': [ev('collection/verification/verify.log', 'test_' + rid + '; OK; exit_code: 0', 'Case-defined independent acceptance result on the archived delivery copy', 'collector'),
                                            ev('collection/verification/snapshot-verification.log', 'snapshot_id', 'Verified copy corresponds to the original candidate source ID', 'collector')]})

intervals = sorted((dt(r['submitted_at']), dt(r['finished_at'] or entry['run']['ended_at'])) for r in platform_rows.values())
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]: merged[-1][1] = max(end, merged[-1][1])
    else: merged.append([start, end])

result = {'schema_version': 4, 'run': entry['run'], 'messages': messages,
          'deliveries': [delivery], 'stage_attempts': stages, 'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
              'reason': '本次归档包含 CodeFlow 节点结果和会话工具轨迹，但没有证实 Completion 拦截机制启用及全程日志覆盖的证据。未找到明确的实际拦截事件；不能据空列表报告零拦截，也不能从节点退出码 1 推断发生拦截。',
              'evidence': [ev('evidences/messages.json', '/0/status; /0/exit_code; /0/response', 'Node response and exit code do not establish a Completion gate interception'),
                           ev('evidences/collect-input.json', '/sources; /sessions', 'Available archived evidence sources; no explicit Completion coverage guarantee')]},
          'context_pressure': {'coverage': 'complete', 'verified_reads': verified_reads,
              'reason': '77 个原始 Read 工具结果去除工具行号后与正式片段全部内容逐字一致，合计 640409 字节正文；最后取齐时点为 ' + analysis_end + '，早于第一次生产 Edit ' + first_edit['timestamp'] + '。实际返回证据来自本次 implement 会话，不由命令参数、文件存在或 Agent 自述推定。不把累计字节换算为峰值 token。'},
          'requirement_checks': requirement_checks, 'model_usage': usage,
          'summary': {'wall_time_seconds': seconds(entry['run']['started_at'], entry['run']['ended_at']),
              'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
              'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': None}],
              'stage_attempt_elapsed_seconds': [{'attempt_id': r['attempt_id'], 'seconds': seconds(r['started_at'], r['finished_at'])} for r in stages],
              'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 6),
              'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
              'token_usage_complete': True},
          'limitations': [
              '没有 Completion 门禁启用及整个 run 日志覆盖证据，其覆盖标为 unknown；events 为空不表示已证实零拦截。',
              'requirement-plan 文档自填 generated/created 时间 2026-11-27T20:32:00Z 晚于 run 截止，且与原始写入事件不符；仅使用原始会话事件时点，不采用这些文档时间。',
              '组合本地验证命令没有逐子命令起止事件；相关 started_at/finished_at 为 null。部分 pytest 使用 tail 管道而未保留 pytest 自身退出码，保留结果事实并标 unknown；正式 CI 有独立退出码为 0 的证据。',
              '额外 -o addopts=\'\' 覆盖率运行的归档输出只有 68% 进度与 shell/pipeline EXIT=0，未记录 pytest 终态摘要，故该尝试业务状态 unknown；后续报告读取错误不误判为 pytest 失败。',
              '等待精确 sleep 起止无法从工具首尾确定，统一填 null，仅保存完成等待的请求值下界和整个调用/后台任务范围上界；被中断等待的实睡时长下界保守为 0。',
              'CD 在截止前仍 queued，没有实际开始、发布完成或所需整轮阶段完成证据，CD 与 delivery finished_at 保持 null。归档 simulation 的未来成功计划和估计时间均不作终态证据。'
          ]}
assert len(seen) == len(usage)
assert len({r['attempt_id'] for r in stages}) == len(stages)
assert all('output_line' in c for c in calls)
assert sum(x['source_bytes'] for x in manifest['chunks']) == manifest['source_bytes'] == 640409
Path(entry['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output': entry['output_file'], 'stage_attempts': len(stages), 'platform_tasks': len(platform_rows), 'context_reads': len(verified_reads), 'waits': {r['stage']: len(r['waits']) for r in wait_traces}, 'usage_records': len(usage), 'summary': result['summary']}, ensure_ascii=False))
