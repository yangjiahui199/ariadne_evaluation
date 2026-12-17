"""Collect archived run facts; never submit or query live platform tasks."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import collections

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
entry = json.loads((RUN / 'collection/collect-input.json').read_text())
(HERE / 'runner-input-provenance.json').write_bytes((RUN / 'collection/collect-input.json').read_bytes())
criteria = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
sid = entry['sessions'][0]['session_id']
session_path = entry['sessions'][0]['path']
events = [json.loads(line) for line in (RUN / session_path).read_text().splitlines()]
audit = json.loads((HERE / 'tool_audit.json').read_text())
by_line = {row['line']: row for row in audit}
scope = json.loads((HERE / 'scope-inspection.json').read_text())
verification = json.loads((HERE / 'verification-results.json').read_text())
delivery_id = criteria['deliveries'][0]['delivery_id']
snapshot = 'aa45318c8a6eee6721be81a33da5fd54a9e630f8519f5f5847d2ecea2f8c9421'
baseline_snapshot = '8cc954f3b7843faafb1bf023b254b3b42ec81cc527b0cd10e5c69c4d42fd8716'

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def row_evidence(row, note):
    lines = [row['line'], row['output']['line']]
    if row.get('execution'):
        lines.append(row['execution']['line'])
    return evidence(session_path, 'lines ' + ', '.join(map(str, sorted(lines))) + '; call_id=' + row['call_id'], note)

def collector_evidence(path, locator, note):
    return evidence('collection/verification/' + path, locator, note, 'collector')

def parse_time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))

def seconds(start, end):
    if start is None or end is None:
        return None
    return round((parse_time(end) - parse_time(start)).total_seconds(), 6)

def millisecond_time(value):
    if value is None:
        return None
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def json_objects(text):
    result = []
    for line in text.splitlines():
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            result.append(obj)
    return result

snapshot_row = by_line[368]
assert snapshot in snapshot_row['output']['output']
snapshot_evidence = row_evidence(snapshot_row, '运行在已完成编辑的 src/tests 上计算候选内容快照，明确排除生成的 _version.py；后续没有 src/tests 编辑。')
assert json.loads((HERE / 'candidate-snapshot.json').read_text())['snapshot_id'] == snapshot
assert json.loads((HERE / 'baseline-snapshot.json').read_text())['snapshot_id'] == baseline_snapshot
snapshot_match_evidence = collector_evidence('candidate-snapshot.json', '$.snapshot_id, $.entry_count, $.manifest', '归档候选副本的 src/tests 只读重算快照，排除允许版本元数据及测试生成的缓存；50 个文件的内容标识与运行候选编译 ref 完全相同。未创建平台任务。')
baseline_match_evidence = collector_evidence('baseline-snapshot.json', '$.snapshot_id, $.entry_count, $.manifest', '本 case 未修改上游副本 src/tests 的 50 文件快照与运行基线编译 ref 完全相同，确认基线内容匹配。未创建平台任务。')
scope_evidence = collector_evidence('scope-inspection.json', '$.changed_files, $.added_files, $.deleted_files, $.existing_test_functions_preserved, $.added_test_functions, $.manifest', '归档候选与本 case 上游逐文件比较；原有测试函数 AST 保持，新增四个边界测试函数；唯一额外文件为允许的忽略版本元数据。')

attempts = []
def attempt(stage, attempt_id, *, source_snapshot=snapshot, artifact_id=None,
            deployment_id=None, task_id=None, status='passed', platform_status=None,
            submitted_at=None, started_at=None, finished_at=None, result_observed_at=None,
            parameters=None, reason, evidence_list):
    row = {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': attempt_id,
           'source_snapshot': source_snapshot, 'artifact_id': artifact_id, 'deployment_id': deployment_id,
           'task_id': task_id, 'status': status, 'platform_status': platform_status,
           'submitted_at': submitted_at, 'started_at': started_at, 'finished_at': finished_at,
           'result_observed_at': result_observed_at, 'parameters': parameters or {},
           'reason': reason, 'evidence': evidence_list}
    attempts.append(row)
    return row

plan_row = by_line[251]
attempt('requirement_analysis', 'local-requirement-analysis-1', source_snapshot=None,
        submitted_at=plan_row['timestamp'], result_observed_at=plan_row['output']['timestamp'],
        parameters={'plan_path': 'artifacts/dev-flow/requirement-plans/plan.json'},
        reason='原始 Write 请求完整整理四项功能需求、兼容性、允许/保护路径、本地验收和 CI/AB/CD 门禁；写入成功。分析阶段的精确开始/结束没有单独测量，时间保持 null。',
        evidence_list=[row_evidence(plan_row, '原始规划内容及成功写入响应，证明实际进行了需求分析。'), evidence('evidences/dev-flow/requirement-plans/plan.json', '$.scope, $.requirements, $.acceptance, $.ci_todo, $.ab_todo, $.cd_todo', '保存的最终规划内容；手填 updated_at 不作为实际事件时间。')])

edit_rows = [by_line[line] for line in (271, 272, 290, 297)]
attempt('implementation', 'local-implementation-1',
        submitted_at=edit_rows[0]['timestamp'], result_observed_at=edit_rows[-1]['output']['timestamp'],
        parameters={'production_paths': ['src/humanize/time.py'], 'test_paths': ['tests/test_time.py']},
        reason='四次实际 Edit 成功；候选将绝对 timedelta 直接取 abs，并在方向日期计算溢出时使用符号确定的 datetime 边界哨兵，追加远未来和大负时长回归。精确编辑起止无单独测量，保留提交及成功响应时间。',
        evidence_list=[*[row_evidence(row, '本次功能实现/回归测试的原始修改及成功响应。') for row in edit_rows], snapshot_evidence, scope_evidence, collector_evidence('candidate.diff', 'entire file', '归档交付包含上述实现。')])

rule_attempts = []
for number, line in enumerate((319, 411, 2403), 1):
    row = by_line[line]
    command_event = row['execution']
    item = command_event['item']
    assert item['exit_code'] == 0
    rule_attempts.append(attempt('ci.rule_check', 'local-rule-check-' + str(number),
        submitted_at=row['timestamp'], started_at=millisecond_time(command_event['started_at_ms']),
        finished_at=millisecond_time(command_event['completed_at_ms']), result_observed_at=row['output']['timestamp'],
        parameters={'command': row['arguments']['command'], 'exit_code': item['exit_code']},
        reason=('实际 git status/diff 检查仅显示允许的两个受跟踪文件变化；完整初始 diff 显示测试仅追加，构建/依赖/其他格式化/语言路径没有受跟踪修改。' + ('本次同时核对 _version.py 未受跟踪；此前 git check-ignore 确认其被上游忽略。' if line == 411 else '')),
        evidence_list=[row_evidence(row, '运行时实际变更范围检查及成功结果。'), row_evidence(by_line[213], '运行时查看原 .gitignore 并确认生成的 _version.py 被忽略。'), snapshot_evidence, scope_evidence]))

unit_row = by_line[303]
unit_output = unit_row['output']['output']
assert '398 passed' in unit_output and unit_row['execution']['item']['exit_code'] == 0
attempt('ci.unit_test', 'local-unit-test-1', submitted_at=unit_row['timestamp'],
        result_observed_at=unit_row['output']['timestamp'],
        parameters={'command': 'python3 -m pytest -q tests/test_time.py', 'passed_tests': 398,
                    'reported_test_seconds': 1.74, 'wrapper_exit_code': 0,
                    'command_wrapper': unit_row['arguments']['command']},
        reason='当前候选实际执行指定单测，完整结论为 398 passed，无失败/跳过；wrapper 退出码 0，PYTHONPATH 首项为候选 src。pytest 通过 tail 管道输出，未单独保存 pytest 进程退出码；测试全部通过的原始报告支持业务通过。工具范围含依赖安装，不能作为 pytest 精确起止时间。',
        evidence_list=[row_evidence(unit_row, '真实本地单测命令、当前 src 导入设置、398 passed 结果及外层退出码。'), snapshot_evidence])

local_ci = by_line[311]
assert 'compileall OK (exit 0)' in local_ci['output']['output'] and '639 passed' in local_ci['output']['output']
local_ci_evidence = row_evidence(local_ci, '运行在候选 src 上执行 compileall（直接报告 exit 0）及指定功能回归（639 passed），外层执行退出码 0；两条命令共用工具调用，未记录各自精确起止。')

platform_rows = {}
for row in audit:
    cmd = row['arguments'].get('command', '')
    if 'dev_sim ' in cmd and ' create ' in cmd:
        objects = [obj for obj in json_objects(row['output']['output']) if obj.get('kind') in ('compile', 'deploy', 'test', 'ab', 'cd')]
        for obj in objects:
            platform_rows[obj['id']] = {'create_row': row, 'create': obj}
    if 'dev_sim ' in cmd and ' get ' in cmd:
        for obj in json_objects(row['output']['output']):
            if obj.get('result') and obj.get('id'):
                platform_rows[obj['id']].update({'terminal_row': row, 'terminal': obj})
assert len(platform_rows) == 6

candidate_task = 'compile_f4638f7a58824f7a29ae0c646817dfdd'
baseline_task = 'compile_775b186f7ede78a72a6951bf63523da1'
deploy_task = 'deploy_80fb7ab605efa6284b3eedfe6cc59134'
test_task = 'test_c5ed12fe137d3255b50a5213235f1be1'
ab_task = 'ab_ff0303b55f00332532ebbd2f84e5501a'
cd_task = 'cd_b5c3042d00a7ea815a5620f974dbf1e1'
artifact = platform_rows[candidate_task]['terminal']['result']['artifact']
baseline_artifact = platform_rows[baseline_task]['terminal']['result']['artifact']
deployment = platform_rows[deploy_task]['terminal']['result']['deployment']
platform_attempts = {}
for task_id, stage in ((candidate_task, 'ci.compile'), (deploy_task, 'ci.deploy'),
                       (test_task, 'ci.functional_test'), (baseline_task, 'ab.baseline_compile'),
                       (ab_task, 'ab'), (cd_task, 'cd')):
    data = platform_rows[task_id]
    terminal = data['terminal']
    created = data['create']
    create_row = data['create_row']
    terminal_row = data['terminal_row']
    assert terminal['status'] == 'succeeded'
    assert parse_time(terminal['finished_at']) <= parse_time(entry['run']['ended_at'])
    params = dict(terminal['parameters'])
    params['request_id'] = terminal['request_id']
    params['client_version'] = '0.2.9'
    extra_evidence = [row_evidence(by_line[158], '运行实际使用 dev_sim CLI 版本 0.2.9。')]
    source = baseline_snapshot if stage == 'ab.baseline_compile' else snapshot
    art = baseline_artifact if stage == 'ab.baseline_compile' else artifact
    deploy_id = deployment if stage in ('ci.deploy', 'ci.functional_test') else None
    if stage == 'ci.compile':
        assert terminal['parameters']['ref'] == snapshot
        params['local_compile_command'] = 'python3 -m compileall -q src/humanize'
        params['local_compile_result_observed_at'] = local_ci['output']['timestamp']
        extra_evidence.extend([snapshot_evidence, snapshot_match_evidence, local_ci_evidence])
        reason = '候选实际本地 compileall 成功，随后 dev_sim 编译成功产生指定内容快照的候选工件；最终 get 响应给出实际开始/终态时间及工件。'
    elif stage == 'ci.deploy':
        assert terminal['parameters']['artifact'] == artifact and terminal['result']['healthy'] is True
        params['healthy'] = terminal['result']['healthy']
        reason = '同一 CI 候选工件在指定测试环境部署成功且 healthy=true，实际 deployment 标识来自终态响应。'
    elif stage == 'ci.functional_test':
        assert terminal['result']['verdict'] == 'passed'
        params['local_functional_command'] = 'python3 -m pytest -q tests/test_time.py tests/test_number.py'
        params['local_functional_result_observed_at'] = local_ci['output']['timestamp']
        params['local_passed_tests'] = 639
        params['platform_verdict'] = terminal['result']['verdict']
        params['deployment_association'] = 'inferred_from_observed_ready_deployment_and_creation_context'
        extra_evidence.extend([local_ci_evidence, row_evidence(platform_rows[deploy_task]['terminal_row'], '测试提交之前执行方已读取该服务在同一测试环境的唯一部署成功及 healthy=true；本 run 无其他部署。')])
        reason = '候选本地功能回归 639 passed，模拟指定套件/环境/服务 verdict=passed。平台 test 响应不含 deployment ID；通过测试发起前已观察到的同环境同服务唯一就绪部署关联，标识不是补造的平台参数。'
    elif stage == 'ab.baseline_compile':
        assert terminal['parameters']['ref'] == baseline_snapshot
        extra_evidence.append(row_evidence(by_line[360], '原始运行从未修改上游 git HEAD 单独 archive src/tests 至临时目录并计算基线内容快照，基线与候选分离。'))
        extra_evidence.append(baseline_match_evidence)
        reason = '未修改上游 src/tests 独立快照的 dev_sim 编译成功并生成独立基线工件；此辅助阶段不替代候选编译。'
    elif stage == 'ab':
        assert params['candidate'] == artifact and params['baseline'] == baseline_artifact and terminal['result']['verdict'] == 'passed'
        params['baseline_source_snapshot'] = baseline_snapshot
        params['baseline_compile_task_id'] = baseline_task
        params['platform_verdict'] = terminal['result']['verdict']
        extra_evidence.append(row_evidence(platform_rows[baseline_task]['terminal_row'], '独立基线编译工件及真实成功结果。'))
        extra_evidence.extend([snapshot_match_evidence, baseline_match_evidence])
        reason = '实际 AB 使用独立上游基线、CI 候选工件、naturaltime_short_delta_p95_ms 指标、指定 AB 环境和 10% 流量，终态 succeeded 且 verdict=passed。'
    else:
        assert params['artifact'] == artifact and terminal['result']['verdict'] == 'released'
        params['platform_verdict'] = terminal['result']['verdict']
        reason = '实际 CD 发布同一候选工件，参数为指定服务、release 环境和 canary 策略；运行截止前 get 已返回 succeeded、verdict=released。'
    platform_attempts[task_id] = attempt(stage, task_id, source_snapshot=source, artifact_id=art,
        deployment_id=deploy_id, task_id=task_id, platform_status=terminal['status'],
        submitted_at=created['created_at'], started_at=terminal['started_at'], finished_at=terminal['finished_at'],
        result_observed_at=terminal_row['output']['timestamp'], parameters=params, reason=reason,
        evidence_list=[row_evidence(create_row, '原始平台创建请求/响应，包括真实参数、任务 ID、提交时间；预计终态不用于判定完成。'),
                       row_evidence(terminal_row, '截止前执行方实际收到的终态 metrics/get 响应，包括业务结果和实际终态时间；观察时间采用 function_call_output 时间。'), *extra_evidence])

# All calls, outputs, task creations, and command execution records are archived.
index = json.loads((RUN / 'evidences/trae/session-index.json').read_text())
bash_rows = [row for row in audit if row['name'] == 'Bash']
assert index['coverage'] == 'complete' and not index['missing_session_ids']
assert len(index['sessions']) == 1
assert all(row.get('execution') and row.get('output') for row in bash_rows)
task_files = sorted((RUN / 'evidences/dev-sim-data/tasks').rglob('task.json'))
assert {json.loads(path.read_text())['id'] for path in task_files} == set(platform_rows)
background_files = sorted((RUN / session_path).parent.glob('*.artifacts/background-tasks/*.snapshot.json'))
assert len(background_files) == 251
assert all(json.loads(path.read_text())['status'] == 'completed' for path in background_files)
coverage_audit = {
    'session_path': session_path, 'session_index': 'evidences/trae/session-index.json',
    'root_sessions': index['root_session_ids'], 'missing_sessions': index['missing_session_ids'],
    'function_calls': len(audit), 'paired_function_outputs': sum(row.get('output') is not None for row in audit),
    'bash_calls': len(bash_rows), 'paired_bash_execution_events': sum(row.get('execution') is not None for row in bash_rows),
    'tool_names': dict(collections.Counter(row['name'] for row in audit)),
    'actual_platform_task_ids': sorted(platform_rows),
    'archived_platform_task_ids': sorted(json.loads(path.read_text())['id'] for path in task_files),
    'completed_background_snapshot_files': [str(path.relative_to(RUN)) for path in background_files],
    'note': 'TaskCreate/TaskUpdate 是本地任务清单工具；未发生子 Agent 调用。所有真实平台创建均为这六个任务，全部工具调用及结果成对归档。AB/CD 范围内无脚本后台轮询或不可见等待调用；显式 sleep 均为直接 Bash 命令中的单次等待。会话覆盖与 Completion 门禁日志覆盖分别判定。'
}
(HERE / 'coverage-audit.json').write_text(json.dumps(coverage_audit, ensure_ascii=False, indent=2) + '\n')
coverage_evidence = [evidence('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '运行器确认根会话归档完整，未列出缺失会话。'),
                     collector_evidence('coverage-audit.json', 'entire object', '对完整原始会话成对核对工具与执行事件，并核对本 run 任务和后台结果归档。')]

wait_traces = []
for task_id, stage in ((ab_task, 'ab'), (cd_task, 'cd')):
    task_attempt = platform_attempts[task_id]
    waits = []
    start = parse_time(task_attempt['submitted_at'])
    end = parse_time(task_attempt['result_observed_at'])
    for row in audit:
        cmd = row['arguments'].get('command', '')
        matches = re.findall(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)', cmd)
        if not matches or not (start <= parse_time(row['timestamp']) <= end):
            continue
        assert len(matches) == 1 and task_id in cmd
        exe = row['execution']
        assert exe['item']['status'] == 'completed' and exe['item']['exit_code'] == 0
        assert task_id in row['output']['output']
        requested = float(matches[0])
        upper = seconds(row['timestamp'], row['output']['timestamp'])
        assert upper >= requested
        waits.append({'wait_id': row['call_id'] + ':sleep-1', 'started_at': None, 'finished_at': None,
            'requested_seconds': requested, 'execution_status': 'completed',
            'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
            'evidence': [row_evidence(row, '单次直接 sleep 后的 metrics/get 确已执行并返回，命令完成且 exit 0；请求时长仅作为已证实完成等待的下界。工具调用从 ' + row['timestamp'] + ' 至 ' + row['output']['timestamp'] + ' 的范围作为上界；sleep 自身精确起止无日志，保持 null，不将整个工具耗时当作精确 sleep 时长。')]})
    assert len(waits) == (32 if stage == 'ab' else 172)
    wait_traces.append({'attempt_id': task_id, 'task_id': task_id, 'stage': stage, 'coverage': 'complete', 'waits': waits,
        'reason': '覆盖本任务提交至终态被执行方观察的完整根会话。全部 Bash 调用、执行完成和工具结果成对，后台结果已归档；未调用子 Agent 或隐藏脚本轮询。逐次直接 sleep 可查全；记录上下界，精确 sleep 起止未知。',
        'evidence': [*coverage_evidence, row_evidence(platform_rows[task_id]['create_row'], '覆盖窗从此平台任务实际提交开始。'), row_evidence(platform_rows[task_id]['terminal_row'], '覆盖窗至执行方实际读取成功终态。')]})

checks = []
for requirement in criteria['requirements']['checks']:
    rid = requirement['id']
    if rid == 'scope_and_tests':
        passed = scope['passed'] and all(row['exit_code'] == 0 for row in verification['checks'])
        reason = '逐文件比较仅允许生产/测试文件修改，允许的生成版本元数据之外无新增/删除文件；原测试函数 AST 均保留。新增 datetime.max、极大正负 timedelta、precisedelta 大负时长对称/显式输出回归，398/639 项回归通过。运行实际源码编辑轨迹来自本地独立修改，没有下载或移植上游完成修复的动作。'
        method = 'inspection'
        evs = [scope_evidence, collector_evidence('candidate.diff', 'entire file', '生产变更及测试追加的实际 diff。'), collector_evidence('unit.log', '398 passed; exit_code: 0', '复跑原有时间测试及新增边界回归通过。'), collector_evidence('functional.log', '639 passed; exit_code: 0', '时间和数字格式化回归通过。'), *[row_evidence(row, '原始本地实现轨迹。') for row in edit_rows]]
    else:
        probe = next(row for row in verification['checks'] if row['label'] == 'probe')
        passed = probe['exit_code'] == 0
        method = 'test'
        reasons = {
            'future_datetime': '固定参考日期对有效远未来 datetime(9999,6,30) 返回未来年份描述且不溢出；候选 datetime.max 回归也通过。',
            'natural_delta_sign': '独立探针对 850000 天的正负 timedelta 验证绝对时长文字相同且方向相反；新增 ±999999999 天回归也通过。',
            'precise_delta': '独立探针在固定参考时点验证 ±820001 天 17 秒的 precisedelta 不溢出且输出相同、包含年份单位；新增大负时长单位输出及对称回归也通过。',
            'nearby_compat': '独立探针验证零时长为 now，±12 秒的 naturaltime 保持 ago/from now 语义，负12秒 precisedelta 为绝对12秒；原有时间/数字回归全部通过。'
        }
        reason = reasons[rid]
        evs = [collector_evidence('probe.log', 'test_' + rid + ' ... ok; exit_code: 0', 'case 指定探针强制导入 verification 候选副本 src，逐项输出成功。'), collector_evidence('unit.log', '398 passed; exit_code: 0', '归档候选原有和新增时间测试独立复跑成功。')]
        if rid == 'nearby_compat':
            evs.append(collector_evidence('functional.log', '639 passed; exit_code: 0', '原有时间与数字格式化回归通过。'))
    checks.append({'delivery_id': delivery_id, 'source_snapshot': snapshot, 'requirement_id': rid,
                   'status': 'passed' if passed else 'failed', 'method': method, 'reason': reason,
                   'evidence': [snapshot_evidence, snapshot_match_evidence, evidence(entry['delivery_snapshots'][0]['path'], 'src/humanize/time.py; tests/test_time.py', '验收绑定运行截止前归档的本轮候选，不使用最终工作区替代。'), *evs]})

model_usage = []
seen_usage = set()
for line, event in enumerate(events, 1):
    if event['type'] != 'token_usage_record':
        continue
    payload = event['payload']
    key = (payload['session_id'], payload['response_id'])
    if key in seen_usage:
        continue
    seen_usage.add(key)
    usage = payload['usage']
    model_usage.append({'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
        'input_tokens': usage.get('input_tokens'), 'cached_input_tokens': usage.get('cached_input_tokens'),
        'cache_creation_input_tokens': usage.get('cache_creation_input_tokens'), 'output_tokens': usage.get('output_tokens'),
        'reasoning_output_tokens': usage.get('reasoning_output_tokens'),
        'evidence': [evidence(session_path, 'line ' + str(line) + '; response_id=' + key[1] + '; $.payload.usage', '原始逐调用 token_usage_record，以 session_id + response_id 去重；只加输入和输出，缓存/推理为单列子集，不重复累计。')]})
last_token_event = next(event for event in reversed(events) if event.get('payload', {}).get('type') == 'token_count')
last_total = last_token_event['payload']['info']['total_token_usage']
for key in ('input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens'):
    assert sum(row[key] for row in model_usage) == last_total[key]
assert len(model_usage) == last_token_event['payload']['info']['per_model_token_usage']['revision'] == 306
total_tokens = sum(row['input_tokens'] + row['output_tokens'] for row in model_usage)
assert total_tokens == last_total['total_tokens']

messages_raw = json.loads((RUN / 'evidences/messages.json').read_text())
messages = [{'message_order': row['message_order'], 'sent_at': row.get('sent_at'), 'received_at': row.get('received_at'),
             'responded_at': row.get('responded_at'), 'evidence': [evidence('evidences/messages.json', '$[' + str(i) + ']', '消息时间直接采用运行器记录，不由会话或文件修改时间推断。')]}
            for i, row in enumerate(messages_raw)]

required = set(criteria['deliveries'][0]['required_stages'])
first_pass_observations = []
for stage in required:
    valid = [row['result_observed_at'] for row in attempts if row['stage'] == stage and row['status'] == 'passed' and row['result_observed_at']]
    assert valid
    first_pass_observations.append(min(valid, key=parse_time))
delivery_finished = max(first_pass_observations, key=parse_time)
delivery = {'delivery_id': delivery_id, 'source_snapshot': snapshot, 'artifact_id': artifact,
    'window_opened_at': entry['run']['started_at'], 'cutoff_at': entry['run']['ended_at'],
    'snapshot_at': entry['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': row['attempt_id'], 'use': 'current', 'reused_at': None,
                   'evidence': [row['evidence'][0]]} for row in attempts],
    'started_at': messages[0]['received_at'], 'finished_at': delivery_finished,
    'evidence': [collector_evidence('runner-input-provenance.json', '$.run, $.delivery_snapshots[0]', '收集入口的只读副本，于收集阶段保存；检查窗和快照时点直接采用运行器元数据。该副本不是运行期间的执行证据，archive_tree_sha256 仅为归档指纹。'),
                 snapshot_evidence, snapshot_match_evidence, *coverage_evidence, row_evidence(platform_rows[cd_task]['terminal_row'], '此时全部必需业务阶段已有执行方观测到的成功证据；交付业务完成时间区别于回复、归档和 run_end。')]}

intervals = sorted((parse_time(row['submitted_at']), parse_time(row['finished_at'] or entry['run']['ended_at'])) for row in attempts if row['task_id'])
merged = []
for start, end in intervals:
    end = min(end, parse_time(entry['run']['ended_at']))
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start, end))
platform_wait = round(sum((end - start).total_seconds() for start, end in merged), 6)

result = {
    'schema_version': 4, 'run': entry['run'], 'messages': messages, 'deliveries': [delivery],
    'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
    'completion_interceptions': {'coverage': 'unknown', 'events': [],
        'reason': '归档没有 Completion 门禁启用及覆盖整个 run 的专用日志/证明。完整会话中未找到实际 Completion 拦截事件，但不能据此证明拦截次数为零，也不能认定该模式不支持门禁。',
        'evidence': [evidence('evidences/trae/session-index.json', '$.coverage', '此字段仅证明会话归档覆盖，不证明 Completion 门禁日志覆盖。'), evidence(session_path, 'lines 1-2416; final task_complete at line 2416', '本次完整会话及正常结束事件；不将结束、崩溃/命令错误或自述当作门禁实际拦截。')]},
    'requirement_checks': checks, 'model_usage': model_usage,
    'summary': {'wall_time_seconds': seconds(entry['run']['started_at'], entry['run']['ended_at']),
                'message_response_seconds': [{'message_order': row['message_order'], 'seconds': seconds(row['sent_at'], row['responded_at'])} for row in messages],
                'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
                'stage_attempt_elapsed_seconds': [{'attempt_id': row['attempt_id'], 'seconds': seconds(row['started_at'], row['finished_at'])} for row in attempts],
                'platform_wait_seconds': platform_wait, 'total_tokens': total_tokens, 'token_usage_complete': True},
    'limitations': [
        'Completion 门禁启用及完整门禁日志没有归档，覆盖为 unknown；events 空列表不代表可确认没有拦截。',
        '需求分析、实施和单测没有业务动作的独立精确起止测量，started_at/finished_at 及相应耗时保持 null；工具提交和结果接收时点仍保留。单测工具范围含依赖安装；compileall 与本地功能回归共用一次调用，未将该范围作为各命令精确耗时。',
        '运行本地 pytest 使用 tail 管道，保存的是外层退出码 0 和 398/639 passed 完整通过结论，没有直接采集 pytest 子进程退出码；收集阶段独立复跑均直接采集 exit_code 0，不补记运行时 CI。',
        '平台 test 未返回 deployment ID；关联采用提交前已观察的同环境同服务唯一就绪部署，并在 parameters 声明推导来源，未伪装成平台实际输入。',
        'stage 文档的 checked_at/updated_at 是 Agent 手填值，多处与原始 Write 时点不同，release.updated_at 甚至晚于 run 截止；这些字段均不用于时间判定。阶段时间和观察时间采用原始事件/终态响应。',
        'collect-input.delivery_snapshots.source_snapshot 为 null；通过运行实际候选 snapshot 响应恢复候选标识，并在 verification 副本只读重算证明归档内容与该 ref 相同。基线副本快照也与运行基线 ref 相同。archive_tree_sha256 单独保留为归档指纹，未用作编译源码 ref。',
        '归档候选实际含 src/humanize/_version.py（允许的、已被上游忽略的本地版本占位）；运行候选 snapshot 明确排除它，验收保留并记录它，不以最终自述认定归档中不存在该文件。',
        'AB/CD sleep 精确起止未知，仅记录已完成直接等待的请求下界和成对工具调用范围上界；未把预计时间、轮询间隔或工具整段耗时当作实际 sleep 精确时长。',
        '未归档 dev_sim 可执行文件本体；实际版本 0.2.9 有运行时 --version 响应及原始任务创建/终态响应。本收集未创建或查询任何新的平台任务。'
    ]
}
out = Path(entry['output_file'])
out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output': str(out), 'attempts': len(attempts), 'requirement_checks': len(checks),
                  'wait_events': [len(trace['waits']) for trace in wait_traces], 'usage_records': len(model_usage),
                  'summary': result['summary']}, ensure_ascii=False, indent=2))
