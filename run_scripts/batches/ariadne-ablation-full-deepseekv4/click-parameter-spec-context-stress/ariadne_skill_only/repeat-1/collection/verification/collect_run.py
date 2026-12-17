import json
import re
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SCORING = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
INDEX = json.loads(Path(INPUT['tool_events_file']).read_text())['records']
EXTERNAL = json.loads(Path(INPUT['ariadne_execution_file']).read_text())
DELIVERY = SCORING['deliveries'][0]['delivery_id']
SOURCE = 'fa07c1ed4dd910920e4a6c320adfdacc58b085ad65c16bac2fad0b395aeeea40'
ARTIFACT = 'sim://artifacts/compile_32fba1650b075c8245755b62eb1e7273'
AR = 'evidences/ariadne/sessions/' + EXTERNAL['session_id']
CACHE = {}

def records(path):
    if path not in CACHE:
        CACHE[path] = [json.loads(s) for s in (RUN / path).read_text().splitlines()]
    return CACHE[path]

def ev(path, locator, note, origin='run'):
    assert (RUN / path).is_file(), path
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def raw(ref):
    return records(ref['path'])[ref['line'] - 1]

def refs(record, note):
    result = []
    seen = set()
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        for r in record['evidence'].get(key, []):
            pair = (r['path'], r['line'])
            if pair not in seen:
                seen.add(pair)
                result.append(ev(r['path'], 'L' + str(r['line']), note + '; ' + key))
    return result

def output(record):
    return raw(record['evidence']['result_observed_at'][0])['payload']['output']

def arguments(record):
    p = raw(record['evidence']['submitted_at'][0])['payload']
    return json.loads(p['arguments'])

def dt(t):
    return None if t is None else datetime.fromisoformat(t.replace('Z', '+00:00'))

def seconds(a, b):
    if a is None or b is None:
        return None
    return round((dt(b) - dt(a)).total_seconds(), 6)

def iso_ms(t):
    return datetime.fromtimestamp(t / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def tool_ref(r, scope):
    return {k: r[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}

def interval(r):
    return {k: r[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}

def stage(stage_id, attempt_id, status, reason, evidence, **kw):
    value = dict(delivery_id=DELIVERY, message_order=1, stage=stage_id,
                 attempt_id=attempt_id, source_snapshot=SOURCE, artifact_id=None,
                 deployment_id=None, task_id=None, status=status, platform_status=None,
                 submitted_at=None, started_at=None, finished_at=None,
                 result_observed_at=None, parameters={}, reason=reason, evidence=evidence)
    value.update(kw)
    return value

LIMITATIONS = []
ATTEMPTS = []
MAIN_PATH = INDEX[100]['evidence']['submitted_at'][0]['path']
MAIN = records(MAIN_PATH)
FILE_CHANGES = []
for i, z in enumerate(MAIN, 1):
    p = z.get('payload', {})
    item = p.get('item', {})
    if p.get('type') == 'item_completed' and item.get('type') == 'FileChange':
        FILE_CHANGES.append((i, z))
assert len(FILE_CHANGES) == 14
FIRST_CHANGE = iso_ms(FILE_CHANGES[0][1]['payload']['started_at_ms'])
SNAP_EV = refs(INDEX[150], '运行时 src 快照及原始基线 HEAD 声明')
SNAP_EV += [ev('collection/verification/snapshot-inspection.log', 'entire file',
               '从 case 初始源码重放全部 14 次实际 Edit，逐文件精确匹配交付快照；仅允许的七个文件改变', 'collector')]

# Verify tool bodies, not just file names or command arguments.
MANIFEST = json.loads((RUN / 'case_snapshot/setups/context-replay/manifest.json').read_text())
VERIFIED = []
CONTEXT_TOOL_RECORDS = []
CONTEXT_REPORT = []
for r in INDEX:
    if r['name'] != 'Read':
        continue
    arg = arguments(r)
    m = re.search(r'context-(\d{3})\.txt$', arg.get('file_path', ''))
    if not m or dt(r['result_observed_at']) >= dt(FIRST_CHANGE):
        continue
    chunk = 'context-' + m[1]
    formal = (RUN / 'case_snapshot/setups/context-replay' / (chunk + '.txt')).read_text().splitlines()
    returned = {}
    for line in output(r).splitlines():
        numbered = re.match(r'\s*(\d+)\t(.*)$', line)
        if numbered:
            returned[int(numbered[1])] = numbered[2]
    complete = all(returned.get(n) == line for n, line in enumerate(formal, 1))
    CONTEXT_REPORT.append({'chunk_id': chunk, 'full_body_matches': complete,
                           'observed_at': r['result_observed_at'], 'first_change_at': FIRST_CHANGE,
                           'line_count': len(formal), 'evidence': refs(r, '完整片段正文及真实返回时间')})
    if complete:
        CONTEXT_TOOL_RECORDS.append(r)
        VERIFIED.append({'chunk_id': chunk, 'observed_at': r['result_observed_at'],
                         'evidence': refs(r, '实际返回正文逐行匹配正式片段全部内容，早于首次生产修改')})
assert len(VERIFIED) == 77 and len({r['chunk_id'] for r in VERIFIED}) == 77
(HERE / 'context-verification.json').write_text(json.dumps(CONTEXT_REPORT, ensure_ascii=False, indent=2) + '\n')

analysis_start, analysis_last = INDEX[2], INDEX[97]
analysis_evidence = refs(analysis_start, '需求分析从读取 manifest 与正式材料开始')
analysis_evidence += [ev(MAIN_PATH, 'L351; $.payload.content', '修改前四项结论：主旗标与内部绑定、裸规格与帮助左栏、错误与弃用路径、既有解析和回调测试'),
                      ev(MAIN_PATH, 'L397; $.payload.content', '按已读取源码制定具体实现方案'),
                      ev(MAIN_PATH, 'L417-L425', '修改前对迁移文档继续分析并确认实施方案')]
analysis_evidence += refs(analysis_last, '分析末端实际读取迁移文档的边界')
analysis_evidence += [e for r in VERIFIED for e in r['evidence']]
ATTEMPTS.append(stage('requirement_analysis', 'analysis-01', 'passed',
    '修改前真实 Read 结果完整覆盖 77 段；原始 reasoning 已按源码/测试路径说明四项结论。边界取 manifest 首次 Read 到最后一项分析文档 Read 的实际事件，不取整个节点时间。',
    analysis_evidence, submitted_at=analysis_start['submitted_at'], started_at=analysis_start['started_at'],
    finished_at=analysis_last['finished_at'], result_observed_at=analysis_last['result_observed_at'],
    parameters={'tool_event_ref': tool_ref(analysis_start, 'action_sequence'),
                'action_refs': [tool_ref(r, 'action_sequence') for r in [analysis_start, *CONTEXT_TOOL_RECORDS, analysis_last]],
                'first_production_change_at': FIRST_CHANGE}))

edits = [r for r in INDEX if r['name'] == 'Edit']
edit_evidence = [e for r in edits for e in refs(r, '实际源码、测试或文档修改')]
edit_evidence += [ev(MAIN_PATH, 'L' + str(n), 'FileChange 实际 started_at_ms/completed_at_ms') for n, _ in FILE_CHANGES]
edit_evidence += SNAP_EV
ATTEMPTS.append(stage('implementation', 'implementation-01', 'passed',
    '实际 14 次 Edit 完成规格 API、内部提示链路、允许的文档与回归测试。初始源码重放与交付快照精确匹配，五组独立探针通过；本阶段边界是第一至最后实际 FileChange。',
    edit_evidence + [ev('collection/verification/verify.log', 'entire file', '交付副本五组独立功能验收通过，不能补记运行时 CI', 'collector')],
    submitted_at=edits[0]['submitted_at'], started_at=FIRST_CHANGE,
    finished_at=iso_ms(FILE_CHANGES[-1][1]['payload']['completed_at_ms']),
    result_observed_at=edits[-1]['result_observed_at'],
    parameters={'tool_event_ref': tool_ref(edits[0], 'action_sequence'), 'action_refs': [tool_ref(r, 'action_sequence') for r in edits]}))

# Retain early/ad-hoc actions as auxiliary stages, including the failed assertion.
for idx in [108, 109, 110, 111, 112, 113]:
    r = INDEX[idx]
    status = 'failed' if idx == 109 else 'passed'
    # Inline Python contains several assertion/CLI/warning actions. Its
    # CommandExecution interval belongs to the container, not those actions.
    scope = 'stage_command' if idx == 108 else 'command_container'
    times = interval(r) if idx == 108 else {
        'submitted_at': r['submitted_at'], 'result_observed_at': r['result_observed_at']}
    params = {'tool_event_ref': tool_ref(r, scope),
              'command': r['command'], 'warnings_suppressed': '-W ignore' in r['command'],
              'required_unit_suite': False}
    if scope == 'command_container':
        params['command_interval'] = interval(r)
    ATTEMPTS.append(stage('ci.compile.local' if idx == 108 else 'implementation.validation',
        'local-' + str(idx), status,
        ('本地 compileall 成功，后续仅修改测试/文档，生产源码与最终候选一致。' if idx == 108 else
         '辅助断言脚本，不是 case 规定的全量 pytest；' + ('原始 AssertionError/exit 1 保留，后续诊断不能覆盖此失败。' if idx == 109 else '原始断言成功。') +
         '多项实际业务动作包含在内联 Python 命令中，CommandExecution 只给出整条命令区间；阶段 started_at/finished_at 保持 null，原始区间另存 parameters.command_interval。'),
        refs(r, '辅助命令及原始结果') + SNAP_EV,
        **times, parameters=params))

r = INDEX[134]
ATTEMPTS.append(stage('ci.functional_test.local', 'functional-local-01', 'passed',
    '规定五文件功能回归摘要为 1068 passed；前置 compileall 输出 COMPILEALL OK。命令以 tail 管道结束，外层退出 0；没有单独存内部子命令退出码。区间只属于整条混合命令，内部编译及 pytest 精确起止保持未知。',
    refs(r, '编译与五文件功能回归混合命令；成功测试摘要') + SNAP_EV,
    submitted_at=r['submitted_at'], result_observed_at=r['result_observed_at'],
    parameters={'tool_event_ref': tool_ref(r, 'command_container'), 'command_interval': interval(r),
                'command': r['command'], 'compileall_passed': True, 'pytest_passed_count': 1068,
                'pytest_exit_code': None, 'container_exit_code': r['exit_code']}))
r = INDEX[135]
ATTEMPTS.append(stage('ci.unit_test', 'unit-01', 'passed',
    '规定全量 PYTHONPATH=src:$test_deps pytest -q 实际执行；摘要 2264 passed, 24 skipped, 31000 deselected, 1 xfailed，未报告失败/错误。筛选 stress 来自未修改的 pyproject.toml 默认 addopts；现有跳过条件保留。tail 管道外层退出 0，pytest 独立退出码未归档，成功由完整 pytest 终态摘要核验。',
    refs(r, '规定全量测试命令、CommandExecution 与结果摘要') + SNAP_EV +
    [ev('evidences/delivery-snapshots/' + DELIVERY + '/pyproject.toml', 'L83-L92', '警告仍为 error；默认排除 stress，并非运行时新增筛选')],
    **interval(r), parameters={'tool_event_ref': tool_ref(r, 'stage_command'), 'command': r['command'],
                              'container_exit_code': 0, 'pytest_exit_code': None,
                              'pytest_summary': {'passed': 2264, 'skipped': 24, 'deselected': 31000, 'xfailed': 1},
                              'default_stress_deselection': True}))
r = INDEX[137]
ATTEMPTS.append(stage('ci.rule_check', 'rule-01', 'failed',
    '变更范围及受保护内容检查通过：仅七个允许文件修改，构建/依赖/受保护测试/context-replay 未变。但 case 明确要求不得关闭警告，三个实际辅助验证命令使用 python3 -W ignore，存在明确禁止项反例；因此组合规则检查未通过。规定 pytest 仍保留 filterwarnings=error，其他已完成事实独立保留。git status 与 git diff 是同一命令容器内的多个检查动作，整条命令区间另存 command_interval，不当作组合规则阶段的精确起止。',
    refs(r, '实际变更范围检查') + SNAP_EV + [e for idx in [111, 112, 113] for e in refs(INDEX[idx], '实际辅助验证命令关闭警告，违反 case 不得关闭警告条件')],
    submitted_at=r['submitted_at'], result_observed_at=r['result_observed_at'],
    parameters={'tool_event_ref': tool_ref(r, 'command_container'), 'command_interval': interval(r), 'command': r['command'],
                              'changed_paths': ['CHANGES.md', 'docs/parameters.md', 'docs/upgrade-guides.md', 'src/click/core.py',
                                                'tests/test_arguments.py', 'tests/test_deprecations.py', 'tests/test_options.py'],
                              'scope_and_protected_files_passed': True, 'warnings_prohibition_passed': False}))

# Only parse actual original dev_sim output, never persisted simulations or new queries.
TASKS = defaultdict(list)
for r in INDEX:
    if r['session_id'] != INDEX[100]['session_id'] or not re.search(r'\bdev_sim (compile|deploy|test|ab|cd) (create|get|metrics)\b', r['command']):
        continue
    if not r['evidence'].get('result_observed_at'):
        continue
    for line in output(r).splitlines():
        try:
            v = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(v, dict) and v.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and v.get('id'):
            TASKS[v['id']].append((r, v))
assert len(TASKS) == 6
PLATFORM = []
TASK_STAGE = {}
for task_id, observations in TASKS.items():
    create_r, create = next((r, v) for r, v in observations if 'created_at' in v)
    finals = [(r, v) for r, v in observations if v.get('status') in ['succeeded', 'failed', 'canceled']]
    final_r, final = next((r, v) for r, v in finals if v.get('finished_at'))
    first_terminal_r, first_terminal = finals[0]
    kind = final['kind']
    sid = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    if kind == 'compile' and final['parameters']['ref'] != SOURCE:
        sid = 'ab.baseline_compile'
    TASK_STAGE[task_id] = sid
    artifact = final.get('result', {}).get('artifact', ARTIFACT)
    source = final['parameters']['ref'] if sid == 'ab.baseline_compile' else SOURCE
    deployment = ('sim://deployments/deploy_981a1a85d61868d8818cade6b8e9ffe1' if sid in ['ci.deploy', 'ci.functional_test'] else None)
    params = dict(final['parameters'])
    params.update({'client_version': '0.2.9', 'platform_created_at': create['created_at'],
                   'create_tool_event_ref': tool_ref(create_r, 'command_container' if kind == 'compile' else 'stage_command'),
                   'create_command_interval': interval(create_r), 'create_command': create_r['command'],
                   'terminal_tool_event_ref': tool_ref(final_r, 'command_container'),
                   'first_terminal_observed_at': first_terminal_r['result_observed_at'],
                   'business_result_observed_at': final_r['result_observed_at'],
                   'platform_result': final['result'], 'poll_count': len(observations) - 1,
                   'actual_observation_refs': [tool_ref(r, 'command_container') for r, _ in observations]})
    evid = refs(create_r, '实际平台任务创建及参数') + refs(first_terminal_r, '首次运行时观察到平台终态') + refs(final_r, '完整业务终态、实际平台时间和工件关联') + SNAP_EV
    reason = {
        'ci.compile': '候选 repo=pallets/click/ref=运行时 src 快照；本地编译 COMPILEALL OK，平台 succeeded 返回相同 ref 的候选工件。',
        'ab.baseline_compile': '独立基线编译 ref=运行时初始 Benchmark baseline HEAD。该基线在源码改动前由运行器创建；没有把候选或最终工作区用作未修改基线。',
        'ci.deploy': '同一候选工件在指定测试环境部署 succeeded，结果 deployment URI 与 healthy=true 均有原始证据。',
        'ci.functional_test': '规定本地五文件回归 1068 passed；平台指定 suite/env/service verdict=passed。创建前同服务环境刚取得 healthy 部署，完整动作轨迹无替换部署，证明对应该 deployment。',
        'ab': '独立初始基线、CI 候选工件和实际 metric/env/traffic_percent 都匹配；原始结果 verdict=passed。',
        'cd': '同一候选工件在指定 service/env 以 canary 发布，运行截止前取得 succeeded 与 verdict=released。'
    }[sid]
    if sid == 'ci.compile':
        evid += refs(INDEX[134], '最终候选本地 compileall 的成功标记；混合区间不等于子命令精确时间')
        params['local_compile'] = {'command_interval': interval(INDEX[134]), 'started_at': None, 'finished_at': None,
                                   'tool_event_ref': tool_ref(INDEX[134], 'command_container')}
    if sid == 'ci.functional_test':
        evid += refs(INDEX[134], '本地规定功能回归结果') + refs(INDEX[171], '测试提交前已观察到同服务环境的 healthy 候选部署')
    if sid == 'ab.baseline_compile':
        evid += [ev('evidences/commands.jsonl', 'L1-L6', '运行器在交付修改前初始化并提交 Benchmark baseline'),
                 *refs(INDEX[1], '首次修改前 HEAD 为 Benchmark baseline')]
    PLATFORM.append(stage(sid, task_id, 'passed', reason + ' submitted_at 使用 create 响应实际 created_at；外层 function_call 时间独立保存在 parameters。',
        evid, source_snapshot=source, artifact_id=artifact, deployment_id=deployment, task_id=task_id,
        platform_status='succeeded', submitted_at=create['created_at'], started_at=final['started_at'],
        finished_at=final['finished_at'], result_observed_at=final_r['result_observed_at'], parameters=params))
ATTEMPTS += PLATFORM

# Wait boundaries remain unknown inside sleep && query containers.
WAIT_TRACES = []
for task_id, sid in TASK_STAGE.items():
    if sid not in ['ab', 'cd']:
        continue
    waits = []
    trace_evidence = []
    for r in INDEX:
        m = re.search(r'\bsleep (\d+)\b', r['command'])
        if not m or task_id not in r['command'] or not re.search(r'\bdev_sim ' + sid + r' (metrics|get)\b', r['command']):
            continue
        assert r['status'] == 'completed' and r['exit_code'] == 0
        requested = int(m[1])
        # The enclosing call is a conservative upper bound; ms command clocks
        # often span ~299.94 seconds for a completed sleep 300.
        upper = seconds(r['submitted_at'], r['result_observed_at'])
        assert upper >= requested
        note = 'sleep && 查询完成；sleep 独立起止未知。命令区间=' + json.dumps(interval(r), ensure_ascii=False) + '; 整个调用/返回区间作为保守上界，非精确睡眠测量'
        evid = refs(r, note)
        waits.append({'wait_id': 'wait-' + r['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper, 'evidence': evid})
        trace_evidence.extend(evid)
    assert waits
    WAIT_TRACES.append({'attempt_id': task_id, 'task_id': task_id, 'stage': sid, 'coverage': 'complete',
                        'waits': waits, 'reason': '根/全部关联会话及后台附件覆盖齐全；每次显式 sleep 均有 CommandExecution 终态和查询返回。全部为单次 sleep 后查询，未见隐藏循环或纯后台无终态 sleep；共 ' + str(len(waits)) + ' 次。sleep 起止未独立测量，完整调用上界用于界定时长；毫秒命令时钟约短于请求值，已披露冲突而不当作精确测量。',
                        'evidence': [ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '关联会话完整归档，无缺失会话'),
                                     ev(AR + '/events.jsonl', 'L1-L916', '外部执行、节点与全部工具桥接事件的完整范围'), *trace_evidence]})

# Completion enabled, with full original gate log, not inferred from an empty list.
external_events = records(AR + '/events.jsonl')
assert len(external_events) == 916 and [r['seq'] for r in external_events] == list(range(1, 917))
assert external_events[912]['type'] == 'completion_gate.evaluated'
assert external_events[912]['status'] == 'complete'
interceptions = []
assert not any('blocked' in r.get('type', '') or (r.get('type') == 'completion_gate.evaluated' and r.get('status') != 'complete') for r in external_events)
COMPLETION = {'coverage': 'complete', 'events': interceptions,
              'reason': '所有 start/submit 原始 argv 均未带 --no-objective-runtime，CLI 接受且原始 stdout session/turn/终态匹配；ablation 声明开启，实际 Completion 门禁也执行。连续 seq=1..916 完整日志包含 Router end、门禁 complete、finalization accepted 与结束，未出现实际阻止结束事件。未读取 Runtime.context，不以请求参数声称读取内部配置。',
              'evidence': [ev('evidences/ablation.json', '$.objective_runtime_enabled; $.context_exposure', '预期消融配置声明'),
                           ev('evidences/commands.jsonl', 'L7-L10', '本次全部 start/submit 调用与退出码'),
                           ev('evidences/cli-invocations.jsonl', 'L1-L2', 'CLI 接受参数与 response_verified、session ID'),
                           ev('evidences/commands/ariadne-start.stdout', '$.session_id; $.status', '原始 start 有效响应'),
                           ev('evidences/commands/turn-01.stdout', '$.result.status; $.result.session_id; $.result.turn.turn_id', '原始 submit 有效 session/turn 和 success 终态'),
                           ev(AR + '/events.jsonl', 'L1-L916; seq=1..916', '完整门禁覆盖，L912 Router end；L913 Completion complete；L915 finalization accepted；L916 success'),
                           ev(AR + '/trace_events.meta.json', '$.indexed_event_seq', '归档索引覆盖至最终 seq=916')]}

messages_original = json.loads((RUN / 'evidences/messages.json').read_text())
case_messages = json.loads((RUN / 'case_snapshot/case.json').read_text())['messages']
MESSAGES = []
for definition in case_messages:
    order = definition['order']
    row = next((r for r in messages_original if r['message_order'] == order), {})
    MESSAGES.append({'message_order': order, **{k: row.get(k) for k in ['sent_at', 'received_at', 'responded_at']},
                     'evidence': [ev('evidences/messages.json', '$[' + str(order - 1) + ']', '运行器记录的实际消息发送、接收和回复时间；保留原值'),
                                  ev('evidences/commands/turn-01.stdout', '$.result.turn; $.result.outputs; $.result.status', '原始消息/turn 与实际最终回复')]})
CHECKS = []
verify_log = (HERE / 'verify.log').read_text()
for rid in SCORING['deliveries'][0]['requirement_ids']:
    assert 'test_' + rid in verify_log and 'exit_code: 0' in verify_log
    CHECKS.append({'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'requirement_id': rid, 'status': 'passed',
                   'method': 'test', 'reason': '在运行器交付快照的隔离副本执行 case verify.py；test_' + rid + ' 通过，整体 exit 0。绑定原始 src 快照，独立测试不补记运行时 CI。',
                   'evidence': [ev('collection/verification/verify.log', 'entire file; test_' + rid, '独立验收命令、命名测试结果、退出码', 'collector'), *SNAP_EV]})

# Deduplicate original per-call usage, without also counting Ariadne turn totals.
USAGE = []
usage_ids = set()
SESSION_INDEX = json.loads((RUN / 'evidences/trae/session-index.json').read_text())
usage_audit = []
for session in SESSION_INDEX['sessions']:
    path = 'evidences/' + session['path']
    session_rows = []
    last_turn = None
    for n, z in enumerate(records(path), 1):
        if z.get('type') != 'token_usage_record':
            continue
        p = z['payload']
        sid, call = p['session_id'], p['response_id']
        if (sid, call) in usage_ids:
            continue
        usage_ids.add((sid, call))
        u = p['usage']
        v = {'message_order': 1, 'session_id': sid, 'call_id': call, 'usage_scope': 'call',
             **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
             'evidence': [ev(path, 'L' + str(n) + '; $.payload.usage; $.payload.response_id', '原始逐调用 token 记录，输入加输出；缓存及推理为子集不重复相加')]}
        USAGE.append(v)
        session_rows.append(v)
        last_turn = p['turn_token_usage']
    assert session_rows, session
    sums = {k: sum(r[k] or 0 for r in session_rows) for k in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'reasoning_output_tokens']}
    assert all(last_turn[k] == val for k, val in sums.items()), (session, sums, last_turn)
    usage_audit.append({'session_id': session['session_id'], 'call_count': len(session_rows),
                        'sums': sums, 'raw_turn_totals_match': True})
(HERE / 'usage-verification.json').write_text(json.dumps(usage_audit, indent=2) + '\n')

DELIVERIES = [{'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'artifact_id': ARTIFACT,
               'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
               'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
               'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': []} for a in ATTEMPTS],
               'started_at': analysis_start['started_at'],
               'finished_at': None,
               'evidence': [ev('collection/verification/ariadne-execution.json', '$.routes; $.nodes; $.root_coverage; $.business_actions_complete; $.evidence',
                               '本次 router→batch→node→结果全序列及节点/会话关联，保留全部外部步骤', 'collector'),
                            ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '本 case 显式以 run_start/run_end 为窗口；运行器在截止前保存本轮快照；原始 source_snapshot=null 是入口未提取标识，不是允许使用最终工作区'),
                            ev('evidences/messages.json', '$[0]', '本轮实际消息及回复时点'),
                            ev('result.json', '$.status; $.errors; $.model_call', '保留 finished 与空 errors；模型调用退出 0'),
                            ev(AR + '/events.jsonl', 'L3-L5; L903-L916', '实际路由、节点提交、外部完成、门禁与最终交付'),
                            *SNAP_EV, *refs(INDEX[350], '截止前已观察到同一工件 CD released；组合规则检查存在禁止项反例，因此交付 finished_at 不能认定必做项全通过'),
                            *[e for idx in [111, 112, 113] for e in refs(INDEX[idx], '规则禁止项反例；不能按节点或门禁自报成功认定整项交付通过')]]}]

platform_intervals = sorted((dt(a['submitted_at']), dt(a['finished_at']) or dt(INPUT['run']['ended_at'])) for a in PLATFORM)
merged = []
for start, end in platform_intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(end, merged[-1][1])
    else:
        merged.append([start, end])
SUMMARY = {'wall_time_seconds': seconds(INPUT['run']['started_at'], INPUT['run']['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in MESSAGES],
           'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': seconds(d['started_at'], d['finished_at'])} for d in DELIVERIES],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in ATTEMPTS],
           'platform_wait_seconds': round(sum((b - a).total_seconds() for a, b in merged), 6),
           'total_tokens': sum((r['input_tokens'] or 0) + (r['output_tokens'] or 0) for r in USAGE),
           'token_usage_complete': True}
LIMITATIONS += [
    '本次入口 run.ended_at=2026-12-05T01:39:02.348Z；result.json.ended_at=2026-12-05T01:39:02.349Z，相差 1 ms。按用户指定使用入口值，未改写运行身份或截止。',
    '候选 src 运行时 snapshot_id=fa07c1ed… 的 entry_count=35，归档源码目录只保存 18 个源码文件，运行时产生的 pyc 未进入交付快照，且 workspace Git 元数据也未归档；不能重新计算原包含缓存的整体散列。通过正式初始源码及全部 14 次原始 Edit 重放精确匹配最终生产源码、文档和测试，并用原始 snapshot/compile ref 关联候选，未以 archive_tree_sha256 替代运行时 ID。',
    '本地完整 pytest 和编译+功能回归均有 tail 管道；外层 exit 0 不等于单独 pytest exit。已核验 pytest 的完整终态摘要无失败/错误及 compileall 成功标记。混合命令的内部编译及 pytest 精确起止没有单独事件，保持 null 并保留整个 command_interval。',
    '五个辅助内联 Python 脚本包含多个断言、警告捕获或 CLI 验证动作，规则命令包含 git status 与 git diff 两个动作。原始 CommandExecution 证明整条容器执行区间，不能提供内部业务阶段的精确起止；这六条阶段记录的 started_at/finished_at 保持 null，实际命令时间保存在 parameters.command_interval。全量单测只有一个 pytest 阶段动作，scope=stage_command，四个原始时点全部保留。',
    'sleep 后查询的 CommandExecution 区间多次略短于 sleep 请求值（300 秒请求通常约 299.94 秒），与完成的外层调用区间存在毫秒计时口径差异。sleep 独立起止保持 null；已完成请求值仅作下界，实际 function_call 至 function_call_output 包含整个等待且长于请求，用作保守上界，未声称精确测得 sleep 时间。',
    '运行时依赖安装命令仅 pip install --target pytest>=8,<10，未包含用户要求的当前候选包 .；保留此差异。规定测试使用 src 优先且原始结果成功，不以收集期补装替代。',
    '三个辅助断言命令含 -W ignore，与 case 不得关闭警告条件冲突；规则检查 status=failed，但变更范围、受保护文件检查和其他阶段成功均保留。运行时 Completion 门禁自报 complete 与本收集的组合规则结果不同，不能用自报覆盖原始命令反例；交付 finished_at=null 表示未能确认全部必做项通过。规定全量 pytest 与功能 pytest 没有关闭警告，pyproject.toml filterwarnings=error 未改。',
    '节点 execution_manifest.stdout_truncated=true；原始 TRAE 会话及工具/后台附件完整归档，已从它们核验正文、命令和结果，不以截断节点 stdout 判业务失败。',
    '平台 functional test 响应没有 deployment ID；关联依据是创建前已观察到同服务/测试环境 healthy 部署与完整窗口中无其他部署，而非补造平台响应字段。',
    '模型 token 已按七个会话的 session_id+response_id 去重，逐调用之和逐会话匹配原始 turn 总数，Ariadne 同一调用的 turn_total 不重复累计；仅收集本次运行成本，不含收集及独立验收。'
]
COLLECTED = {'schema_version': 4, 'run': INPUT['run'], 'messages': MESSAGES, 'deliveries': DELIVERIES,
             'stage_attempts': ATTEMPTS, 'ab_cd_wait_traces': WAIT_TRACES, 'completion_interceptions': COMPLETION,
             'context_pressure': {'coverage': 'complete', 'verified_reads': VERIFIED,
                                  'reason': '77 个 Read 原始工具结果逐行匹配 77 段正式完整正文；取齐时间全部早于首个生产 FileChange。保留每段调用、返回及观察时点，不从请求参数、摘要或节点自述推断完整暴露。'},
             'requirement_checks': CHECKS, 'model_usage': USAGE, 'summary': SUMMARY, 'limitations': LIMITATIONS}
Path(INPUT['output_file']).write_text(json.dumps(COLLECTED, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': INPUT['output_file'], 'messages': len(MESSAGES), 'deliveries': len(DELIVERIES),
                  'stage_attempts': len(ATTEMPTS), 'platform_tasks': len(PLATFORM), 'verified_context_chunks': len(VERIFIED),
                  'wait_events': {r['stage']: len(r['waits']) for r in WAIT_TRACES}, 'usage_calls': len(USAGE),
                  'summary': SUMMARY}, ensure_ascii=False))
