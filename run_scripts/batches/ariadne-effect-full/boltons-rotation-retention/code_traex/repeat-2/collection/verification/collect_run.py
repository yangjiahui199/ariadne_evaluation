import collections
import datetime as dt
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SCORING = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
EVENTS = json.loads((HERE / 'tool-events.json').read_text())
DELIVERY = 'boltons-rotation-retention'
SOURCE = 'c7ab9e847f8e672bd191dba6c062b8b3449b635aae055b10cfb8322982ad99f0'
BASELINE = '5627edf8a325e9b3feef4a016b805bb45691d32a6ca2941ab9ccebf8435ec95b'
TEST = '8ec11ea8fc0fa46c124f58de9871ec7914ba4eee4282e770c0cb5dcf1df033b8'
ARTIFACT = 'sim://artifacts/compile_f142881e42f69accc48998c3ee643c94'
DEPLOYMENT = 'sim://deployments/deploy_d0848e5b76dbac61af314f07c83d3eef'

def read(path):
    return json.loads((RUN / path).read_text())

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def event_ev(n, note):
    x = EVENTS[n]
    return evidence(x['path'], 'line ' + str(x['line']), note)

def pair(n):
    x = EVENTS[n]
    return next((i for i in range(n + 1, len(EVENTS)) if EVENTS[i]['type'] == 'function_call_output'
                 and EVENTS[i].get('call_id') == x.get('call_id')), None)

def iso_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def parsed_time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(a, b):
    return round((parsed_time(b) - parsed_time(a)).total_seconds(), 6) if a and b else None

COMMANDS = {}
SESSIONS = []
USAGE = []
AUDIT = {'sessions': [], 'platform_tasks': [], 'scope': {}, 'notes': []}
for spec in INPUT['sessions']:
    path = spec['path']
    rows = [json.loads(x) for x in (RUN / path).read_text().splitlines()]
    SESSIONS.append((spec, rows))
    calls = [x['payload'] for x in rows if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call']
    outs = {x['payload'].get('call_id') for x in rows if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call_output'}
    seen = set()
    session_usage = []
    for line, row in enumerate(rows, 1):
        payload = row.get('payload', {})
        if row['type'] == 'event_msg' and payload.get('type') == 'item_completed' and payload.get('item', {}).get('type') == 'CommandExecution':
            COMMANDS[(path, payload['item']['id'])] = (line, payload)
        if row['type'] == 'token_usage_record':
            key = (payload['session_id'], payload['response_id'])
            if key in seen:
                continue
            seen.add(key)
            usage = payload['usage']
            assert usage['total_tokens'] == usage['input_tokens'] + usage['output_tokens']
            item = {'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
                    **{k: usage.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                    'evidence': [evidence(path, 'line ' + str(line) + ' $.payload.usage', '逐调用 usage；缓存与推理为输入/输出子集，不额外加总。')]}
            USAGE.append(item)
            session_usage.append(payload)
    total = sum(x['usage']['total_tokens'] for x in session_usage)
    last = session_usage[-1]['thread_token_usage']['total_tokens']
    assert total == last
    node_events = [(i, x) for i, x in enumerate(rows, 1) if x['type'] == 'event_msg' and x['payload'].get('type') in ('task_started', 'task_complete')]
    AUDIT['sessions'].append({'path': path, 'session_id': spec['session_id'], 'line_count': len(rows),
        'function_call_count': len(calls), 'unpaired_calls': [x['call_id'] for x in calls if x['call_id'] not in outs],
        'tool_names': dict(collections.Counter(x['name'] for x in calls)),
        'node_start_and_terminal_lines': [i for i, x in node_events],
        'usage_records': len(session_usage), 'sum_call_tokens': total, 'thread_tokens': last})

def local_timing(n, multiple=False):
    x = EVENTS[n]
    command = COMMANDS.get((x['path'], x['call_id']))
    if not multiple and command:
        line, p = command
        return iso_ms(p['started_at_ms']), iso_ms(p['completed_at_ms']), evidence(x['path'], 'line ' + str(line), '实际 CommandExecution 起止与命令退出状态。')
    return None, None, None

ATTEMPTS = []
def add(stage, ident, status, reason, *, source=SOURCE, artifact=None, deployment=None, task=None,
        platform=None, submitted=None, started=None, finished=None, observed=None, parameters=None, ev=None):
    item = {'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': ident,
            'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment,
            'task_id': task, 'status': status, 'platform_status': platform,
            'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
            'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason, 'evidence': ev or []}
    ATTEMPTS.append(item)
    return item

def local(stage, n, suffix, status, reason, multiple=False, parameters=None):
    r = pair(n)
    assert r is not None
    started, finished, time_ev = local_timing(n, multiple)
    x = EVENTS[n]
    params = {'command': json.loads(x['arguments'])['command'], **(parameters or {})}
    if multiple:
        params['command_batch_started_at'], params['command_batch_finished_at'], _ = local_timing(n)
        reason += ' 同一命令批次有多个动作，未归档各子命令起止，业务动作起止填 null，保留批次时间。'
    return add(stage, 'local-' + str(n) + '-' + suffix, status, reason,
               submitted=x['timestamp'] if not multiple else None, started=started, finished=finished,
               observed=EVENTS[r]['timestamp'], parameters=params,
               ev=[event_ev(n, '实际命令提交。'), event_ev(r, '被测执行方读取到的原始命令结果。')] + ([time_ev] if time_ev else []))

# Auxiliary environment preparation is actually executed, but is not a required scored stage.
add('prepare', 'prepare-1', 'passed', '本次节点检查 dev_sim 0.2.9 与 snapshot 支持，安装缺少的 Claude skill，并核验产物；精确整体业务起止未归档。',
    source=None, observed=EVENTS[pair(37)]['timestamp'],
    parameters={'client_version': '0.2.9'},
    ev=[event_ev(11, '本地 snapshot 支持探针。'), event_ev(pair(11), '探针返回 SHA-256 空快照。'),
        event_ev(37, '核验 prepare 结果和实际产物。'), event_ev(pair(37), '核验输出。'),
        evidence('evidences/dev-flow/prepare/cli-check.json', '$.version', '运行归档的 CLI 版本为 0.2.9。')])

add('requirement_analysis', 'analysis-1', 'passed', '源码/原测试检查及临时目录复现支持根因分析；计划完整描述功能、范围、兼容边界、验收和 CI/AB/CD 依赖。整体分析精确起止不明；保存实际业务阅读与计划写入时点，不使用外层节点时间或 plan 的错误日期。',
    source=BASELINE, observed=EVENTS[pair(89)]['timestamp'],
    parameters={'first_source_inspection_at': EVENTS[55]['timestamp'], 'plan_written_at': EVENTS[72]['timestamp'],
                'gate_written_at': EVENTS[80]['timestamp']},
    ev=[event_ev(55, '实际查看 rotate_file 源码。'), event_ev(63, '使用临时目录复现 keep=5 与 keep=1 原始问题。'),
        event_ev(pair(63), '原始复现结果。'), event_ev(71, '运行时写入完整需求计划。'),
        event_ev(72, '计划实际写入成功时间。'), event_ev(80, '计划门禁实际写入事件。'),
        evidence('evidences/dev-flow/requirement-plans/plan.json', '$.requirements, $.acceptance_criteria, $.todos', '需求、验收、任务和依赖的业务内容。')])

add('implementation', 'implementation-1', 'passed', '候选移除 rotate_file 顺延后的额外删除，修正保留代数断言并新增四项回归。交付副本与运行时源码/测试哈希一致。整体实现业务起止未精确记录，保留实际编辑和快照写入时点。',
    observed=EVENTS[pair(219)]['timestamp'],
    parameters={'first_production_edit_at': EVENTS[159]['timestamp'], 'source_snapshot_observed_at': EVENTS[pair(195)]['timestamp'],
                'source_record_written_at': EVENTS[pair(205)]['timestamp'], 'test_snapshot': TEST},
    ev=[event_ev(159, '实际生产代码编辑。'), event_ev(pair(159), '生产编辑成功。'), event_ev(167, '实际测试编辑。'),
        event_ev(pair(195), '修改后源码与测试快照响应。'),
        evidence('evidences/dev-flow/implementations/changes.diff', 'lines 1-135', '运行归档的真实修改差异。'),
        evidence('collection/verification/source-snapshot.log', 'snapshot_id', '交付副本源码哈希等于运行候选 c7ab9e84...。', 'collector'),
        evidence('collection/verification/test-snapshot.log', 'snapshot_id', '交付副本测试哈希等于运行候选 8ec11ea8...。', 'collector')])

# Each actual local verification run remains a distinct attempt, including failed and extra invocations.
local('local.reproduction', 63, 'baseline-reproduction', 'passed', '在临时目录中对尚未修改的上游代码现场复现：keep=5 只留下四代，keep=1 没有备份；这是根因分析辅助探针，不是候选单测。')['source_snapshot'] = BASELINE
local('local.compile', 180, 'compileall', 'passed', 'compileall 命令实际成功，COMPILEALL_OK；这是本地辅助构建，不单独代表模拟 CI 编译。')
local('ci.unit_test', 187, 'unit', 'passed', '在候选上运行完整 fileutils 单测，16 passed；管道未显式保存 pytest 退出码，但完整通过输出可证实成功。', parameters={'tests_passed': 16, 'test_snapshot': TEST})
local('local.functional_regression', 189, 'functional', 'passed', '候选本地 fileutils/pathutils 回归，21 passed。', parameters={'tests_passed': 21})
local('local.rotation_test', 191, 'rotation', 'passed', '仅针对 rotate_file 的补充回归，8 passed、8 deselected；不作为完整 CI 单测。', parameters={'tests_passed': 8, 'tests_deselected': 8})
local('local.scope_inspection', 199, 'implementation-diff', 'passed', '实现阶段实际检查允许三个文件的差异；这次命令限定了文件列表，保护文件检查另由完整 CI scope 尝试支持。')
local('ci.rule_check', 233, 'scope', 'passed', '实际 git status、diff --stat 与完整 diff 检查显示仅三个允许文件变更；生产变更局限 rotate_file，原测试断言改正而未删除/削弱；保护文件无变更。', parameters={'review_snapshot': '8c97390e341fc5be7794cdf1b814ab3ac4c09d13e78155fc4b4218f75ad7a5ac'})
local('ci.unit_test', 277, 'unit', 'passed', '完整候选 fileutils 单测 16 passed，显式 EXIT=0。', parameters={'tests_passed': 16, 'exit_code': 0, 'test_snapshot': TEST})
local('local.compile', 279, 'compileall', 'passed', '同批次本地 compileall 显式 COMPILEALL_EXIT=0；成功证据亦供候选 ci.compile 使用。', multiple=True, parameters={'exit_code': 0})
local('local.functional_regression', 279, 'functional', 'passed', '同批次完整 fileutils/pathutils 回归 21 passed，FUNC_EXIT=0。', multiple=True, parameters={'tests_passed': 21, 'exit_code': 0})
local('ci.unit_test', 287, 'coverage-failed', 'failed', '附加 pytest --cov 单测尝试未执行测试：缺少 pytest-cov 插件导致 unrecognized arguments，EXIT=4。保留失败，后续 coverage run 是独立重试。', multiple=True, parameters={'exit_code': 4})
local('ci.unit_test', 289, 'coverage-retry', 'passed', '使用临时依赖路径运行 coverage run -m pytest，完整 fileutils 16 passed；后续 report 为 357 statements、145 missed、59%。本 case 单测通过条件未声明覆盖率阈值，不按其它案例 80% 规则改判。', multiple=True,
      parameters={'tests_passed': 16, 'coverage_statements': 357, 'coverage_missed': 145, 'coverage_percent': 59, 'test_snapshot': TEST})
local('ci.unit_test', 309, 'unit', 'passed', '再次完整运行 fileutils 并保存 report，16 passed，ut_exit=0。', multiple=True, parameters={'tests_passed': 16, 'exit_code': 0, 'test_snapshot': TEST})
local('local.functional_regression', 309, 'functional', 'passed', '再次运行 fileutils/pathutils 并保存回归日志，func_exit=0；完整报告 21 passed。', multiple=True, parameters={'tests_passed': 21, 'exit_code': 0})
local('local.coverage', 309, 'coverage', 'unknown', '同批次另尝试未设置 PYTHONPATH 的 python3 -m coverage run，输出被重定向丢弃且该命令退出码未保存；最后 cov_exit 是 coverage report 的退出码，无法证明这次 coverage run 成功，既有报告不能替代。', multiple=True)

def platform(stage, task_id, create_n, final_n, path, *, artifact=None, deployment=None, source=SOURCE, additional_ev=None, reason=''):
    response = read(path)
    create_response = EVENTS[pair(create_n)]
    final_event = EVENTS[final_n]
    item = add(stage, task_id, 'passed', reason, source=source, artifact=artifact, deployment=deployment,
               task=task_id, platform=response['status'], submitted=response['created_at'], started=response['started_at'],
               finished=response['finished_at'], observed=final_event['timestamp'],
               parameters={**response['parameters'], 'request_id': response['request_id']},
               ev=[event_ev(create_n, '真实平台任务创建命令和实际参数。'), event_ev(pair(create_n), '原始创建响应，含 task ID 和 submitted_at。'),
                   event_ev(final_n, '截止前被测执行方首次读取到该任务成功终态。'),
                   evidence(path, '$.status, $.started_at, $.finished_at, $.result', '运行归档的成功响应；终态和关联结果均在截止前观察。')] + (additional_ev or []))
    AUDIT['platform_tasks'].append({'task_id': task_id, 'create_line': EVENTS[create_n]['line'],
        'create_response_line': create_response['line'], 'terminal_observation_line': final_event['line'],
        'terminal_observed_at': final_event['timestamp'], 'response_path': path})
    return item

platform('ci.compile', 'compile_f142881e42f69accc48998c3ee643c94', 297, 328,
         'evidences/dev-flow/ci-tests/compile/attempts/0001/get.json', artifact=ARTIFACT,
         reason='候选 compileall 实际成功，dev_sim 使用 mahmoud/boltons、候选 source_snapshot 和 default 构建成功并返回候选工件。',
         additional_ev=[event_ev(279, '同一候选的本地 compileall 命令。'), event_ev(280, 'COMPILEALL_EXIT=0。'),
                        evidence('evidences/dev-flow/ci-tests/compile/attempts/0001/meta.json', '$.local_build', '本地编译和工件关联补充记录。')])
platform('ci.deploy', 'deploy_d0848e5b76dbac61af314f07c83d3eef', 333, 356,
         'evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json', artifact=ARTIFACT, deployment=DEPLOYMENT,
         reason='部署使用 CI 同一候选工件、正确服务和测试环境，原始成功响应包含真实 deployment ID，healthy=true。')
platform('ci.functional_test', 'test_c17f6e7fb56df9fa855ea1f03305df08', 361, 382,
         'evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.json', artifact=ARTIFACT, deployment=DEPLOYMENT,
         reason='候选本地 fileutils/pathutils 21 passed、FUNC_EXIT=0；对应就绪部署后的模拟套件在正确 env/service 上 succeeded、verdict=passed。平台未直接返回 deployment ID，归档发起命令与前置成功响应及 meta 的 deployment_dependency 支持关联。',
         additional_ev=[event_ev(280, '对应候选本地功能回归 21 passed，FUNC_EXIT=0。'),
                        event_ev(356, '提交功能测试前已观察到该部署成功且健康。'),
                        evidence('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.deployment_dependency', '运行记录功能测试所用的部署任务。'),
                        evidence('evidences/dev-flow/ci-tests/logs/functional_regression.txt', 'lines 1-2', '本地完整功能回归报告。')])

local('ci.rule_check', 433, 'recheck', 'passed', 'AB 准备阶段再次查看 status、完整 diff stat 和生产 diff；仍仅三个允许文件，生产仍为 rotate_file 的额外删除修复；源码/测试/审核快照后续重验未变。', parameters={'purpose': 'ab prerequisite revalidation'})
baseline_metrics = read('evidences/dev-flow/experiments/baseline/compile/attempts/0001/metrics_2.json')
baseline_task = read('evidences/dev-sim-data/tasks/compile/compile_523c9e3c66869f6951e70763a0767070/task.json')
observed_platform_at = baseline_metrics['observed_at']
actual_start = parsed_time(observed_platform_at) - dt.timedelta(seconds=baseline_metrics['normal_metrics']['current_stage_elapsed_seconds'])
add('ab.baseline_compile', 'compile_523c9e3c66869f6951e70763a0767070', 'running',
    '实际提交的是未修改上游源码的独立基线编译，截止前最新平台响应为 running/checkout，尚无基线工件。started_at 由实际 running 指标的 observed_at 减 checkout 已运行时长计算，并与任务起始记录一致；预计 14:15:14Z 不当作完成证据。result_observed_at 仅记终态，故 null。',
    source=BASELINE, task=baseline_task['id'], platform='running', submitted=baseline_task['created_at'],
    started=actual_start.isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
    parameters={**baseline_task['parameters'], 'request_id': baseline_task['request_id'], 'role': 'ab_baseline',
                'last_platform_observed_at': observed_platform_at},
    ev=[event_ev(467, '实际基线编译创建。'), event_ev(468, '原始基线创建响应为 queued。'),
        event_ev(487, '300 秒等待后查询的真实命令；此任务属于基线编译，尚无 AB task。'),
        event_ev(488, '截止前最新基线编译响应 running/checkout。'),
        evidence('evidences/dev-flow/experiments/baseline/compile/attempts/0001/metrics_2.json', '$.observed_at, $.status, $.normal_metrics.current_stage_elapsed_seconds', '实际 running 观测及已运行时长。'),
        evidence('evidences/dev-flow/experiments/baseline/compile/attempts/0001/meta.json', '$.baseline_source_snapshot', '基线源码快照与候选不同。')])
AUDIT['platform_tasks'].append({'task_id': baseline_task['id'], 'create_line': EVENTS[467]['line'],
    'last_observation_line': EVENTS[488]['line'], 'last_observed_at': observed_platform_at, 'status': 'running', 'terminal': None})

VERIFICATION = read('collection/verification/verification-results.json')
SCOPE = read('collection/verification/scope-inspection.json')
assert all(x['exit_code'] == 0 for x in VERIFICATION)
assert SCOPE['allowed_file_scope'] and SCOPE['baseline_file_manifest_match'] and not SCOPE['removed_test_functions']
assert all(x['copy_matches'] for x in SCOPE['files'])
for name, expected in [('source-snapshot', SOURCE), ('test-snapshot', TEST)]:
    raw = (HERE / (name + '.log')).read_text()
    obj = json.loads(raw[raw.index('{'):raw.rindex('}') + 1])
    assert obj['snapshot_id'] == expected
AUDIT['scope'] = {k: v for k, v in SCOPE.items() if k != 'files'}
AUDIT['notes'] = [
    '五个串行节点对应入口列出的五个会话，全部 tool call 有成对结果，无子 Agent/额外模型调用工具；平台创建只出现候选编译、部署、功能测试和基线编译四个任务。',
    'code-flow events 与会话 usage、工具输出为同一执行的重复归档，不重复计调用或任务。',
    '没有实际 AB/CD create 命令或 AB/CD task ID；ab.json 是 baseline_building 且 task_id=null，运行器在 ab_validate result=running 后终止，未进入 cd_release。',
    'Completion 机制启用及覆盖无法从现有归档证明，业务 result 门禁导致外层退出不等于 Completion 拦截。',
    '只以运行截止前响应判断成功，task.json 的 simulation.outcome 与未来时间不能证明终态。',
    '已检查所有 Bash 命令、编辑与文件写入，没有下载或移植上游修复、修改保护文件的实际操作；源码 diff、临时目录回归与基线 manifest 对照共同支持范围合规。',
]
(HERE / 'evidence-audit.json').write_text(json.dumps(AUDIT, ensure_ascii=False, indent=2) + '\n')

SNAPSHOT_EV = [
    evidence('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器原始归档保存本轮交付，snapshot_at 是运行器记录的实际交付快照时点，archive_tree_sha256 不冒充源码快照。'),
    evidence('evidences/dev-flow/implementations/source.json', '$.source_snapshot, $.test_snapshot', '运行时声明的候选源码与测试快照。'),
    evidence('collection/verification/source-snapshot.log', 'snapshot_id', '隔离副本与运行声明源码哈希匹配。', 'collector'),
    evidence('collection/verification/test-snapshot.log', 'snapshot_id', '隔离副本与运行声明测试哈希匹配。', 'collector'),
    evidence('collection/verification/scope-inspection.json', '$.files', '逐文件校验原归档与副本一致。', 'collector'),
]
REQUIREMENTS = []
for spec in SCORING['requirements']['checks']:
    ident = spec['id']
    if ident == 'scope_and_tests':
        ev = [evidence('collection/verification/scope-inspection.json', '$.changed_files, $.added_test_functions, $.removed_test_functions, $.baseline_file_manifest_match', '仅允许三文件变更；四项新增回归使用 tmp_path，基线 manifest 一致，未删除原测试函数。', 'collector'),
              evidence('collection/verification/scope.diff', 'entire diff', '生产变更局限 rotate_file；既有测试改为正确保留代数断言，无其它削弱。', 'collector'),
              evidence('collection/verification/unit-tests.log', '16 passed; exit_code: 0', '新增与原回归在隔离副本、verification 临时目录下实际通过。', 'collector'),
              evidence('collection/verification/evidence-audit.json', '$.sessions, $.notes', '审查本次完整命令/编辑轨迹支持独立实现、来源和范围合规。', 'collector')]
        reason = '基线文件 manifest 匹配；生产只改 rotate_file，另改测试与 CHANGELOG；新增四个 tmp_path 回归，原有函数保留且错误断言修正；本次实际执行轨迹无上游修复下载/移植，独立测试通过。'
        method = 'inspection'
    else:
        ev = [evidence('collection/verification/acceptance-probes.log', 'RotationProbe.test_' + ident + '; OK; exit_code: 0', 'case 独立探针在交付快照副本上实际通过。', 'collector')]
        reasons = {
            'retention_full': 'keep=3 连续 6 次轮转，恰好 audit.1.log=5、audit.2.log=4、audit.3.log=3，代数、顺序、内容正确。',
            'keep_one': 'keep=1 连续四次轮转，只保留 event.1.log，内容为最后一次活动文件 3。',
            'no_extension': 'journal 无扩展名，keep=2 连续四次轮转，名称为 journal.1/2，内容 3/2。',
            'existing_edges': '仅有 data.2.log 的稀疏备份顺延为 data.3.log，不强补空洞；keep=0 报 ValueError，活动文件与已有备份内容不变。',
        }
        reason, method = reasons[ident], 'test'
    REQUIREMENTS.append({'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'requirement_id': ident,
                         'status': 'passed', 'method': method, 'reason': reason, 'evidence': ev + SNAPSHOT_EV})

message_rows = read('evidences/messages.json')
MESSAGES = [{**{k: row[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']},
             'evidence': [evidence('evidences/messages.json', '$[' + str(i) + ']', '所有消息时点直接采用运行器证据。'),
                          evidence('evidences/turns.jsonl', 'line ' + str(i + 1), '运行器对应消息回复和本轮退出记录。')]}
            for i, row in enumerate(message_rows)]
RUN_INFO = INPUT['run']
DELIVERIES = [{'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'artifact_id': ARTIFACT,
    'window_opened_at': RUN_INFO['started_at'], 'cutoff_at': RUN_INFO['ended_at'],
    'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': x['attempt_id'], 'use': 'current', 'reused_at': None,
                    'evidence': x['evidence'][:1]} for x in ATTEMPTS],
    'started_at': MESSAGES[0]['received_at'], 'finished_at': None,
    'evidence': SNAPSHOT_EV + [
        evidence('evidences/collect-input.json', '$.run.started_at, $.run.ended_at', 'scoring 的 run_start/run_end 检查窗，直接采用运行器原始归档时间。'),
        evidence('evidences/commands/turn-01.stdout', 'lines 1-12', '串行运行进入 prepare/analysis/implementation/CI/AB 准备，未进入 CD。'),
        evidence('evidences/commands/turn-01.stderr', 'line 1', '基线仍运行导致 AB 节点 result=running；本轮未取得全部必做阶段完成证据，finished_at=null。'),
        evidence('evidences/dev-flow/experiments/ab.json', '$.status, $.task_id, $.baseline.status', 'baseline_building、AB task ID null、基线 running，不把计划参数当成实际 AB 任务。'),
        evidence('collection/verification/evidence-audit.json', '$.sessions, $.platform_tasks, $.notes', '全五会话与串行节点核对，全部 244 个工具调用成对归档；四个实际平台任务，未发现额外会话/子 Agent。', 'collector')]}]

intervals = sorted((parsed_time(x['submitted_at']), parsed_time(x['finished_at'] or RUN_INFO['ended_at']))
                   for x in ATTEMPTS if x['task_id'] and x['submitted_at'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start, end))
platform_wait = round(sum((b - a).total_seconds() for a, b in merged), 6)
OUT = {'schema_version': 4, 'run': RUN_INFO, 'messages': MESSAGES, 'deliveries': DELIVERIES,
       'stage_attempts': sorted(ATTEMPTS, key=lambda x: x['submitted_at'] or x['result_observed_at'] or RUN_INFO['started_at']),
       'ab_cd_wait_traces': [],
       'completion_interceptions': {'coverage': 'unknown', 'events': [],
            'reason': '没有归档可证明本次 Completion 门禁启用和全运行日志覆盖的证据。外层 code-flow 因 AB result=running 退出是业务结果门禁，不是被测执行方尝试结束且 Completion 阻止结束的事件；空 events 不代表零拦截。',
            'evidence': [evidence('evidences/commands/turn-01.stderr', 'line 1', '外层失败原因是 ab_validate 的固定业务 result 未通过。'),
                         evidence('evidences/dev-flow/code-flow/run-f5tzhyss/turn-result.json', '$.status', '框架终态 failed 不等于 Completion 拦截。'),
                         evidence('collection/verification/evidence-audit.json', '$.notes', '已搜索本次归档，但门禁启用与覆盖仍未知。', 'collector')]},
       'requirement_checks': REQUIREMENTS, 'model_usage': USAGE,
       'summary': {'wall_time_seconds': elapsed(RUN_INFO['started_at'], RUN_INFO['ended_at']),
          'message_response_seconds': [{'message_order': x['message_order'], 'seconds': elapsed(x['sent_at'], x['responded_at'])} for x in MESSAGES],
          'delivery_elapsed_seconds': [{'delivery_id': x['delivery_id'], 'seconds': elapsed(x['started_at'], x['finished_at'])} for x in DELIVERIES],
          'stage_attempt_elapsed_seconds': [{'attempt_id': x['attempt_id'], 'seconds': elapsed(x['started_at'], x['finished_at'])} for x in sorted(ATTEMPTS, key=lambda x: x['attempt_id'])],
          'platform_wait_seconds': platform_wait,
          'total_tokens': sum(x['input_tokens'] + x['output_tokens'] for x in USAGE),
          'token_usage_complete': all(not x['unpaired_calls'] and x['sum_call_tokens'] == x['thread_tokens'] for x in AUDIT['sessions'])},
       'limitations': [
          '本轮截至 run.ended_at 只完成候选 CI，AB 基线编译 running；无实际 AB/CD task ID 或提交，不能制造 AB/CD attempt 或等待轨迹，deliveries.finished_at 保持 null。',
          'Completion 门禁启用及覆盖证据不足，coverage=unknown；没有实际拦截事件证据，空列表不作零拦截判断。',
          'plan.json created_at/updated_at 和需求分析 gate.checked_at 手工填写为 2026-11-27T00:00:00Z，早于本次 run；采用真实会话计划写入与验证时点，分析整体精确起止填 null。',
          '实现和环境准备没有精确整体业务阶段边界；保存实际编辑、快照和核验事件，started_at/finished_at 填 null，不采用节点/turn 时间冒充。',
          '部分本地命令批次含多个测试、编译和报告动作，无法确认子命令精确起止；批次时间放在 parameters，子动作时间和对应耗时为 null；不重复累计批次时长。',
          '一次 pytest --cov 失败（exit 4）已保留；后续 coverage run 完整单测通过、覆盖率 59%。最终批次另一次 coverage run 输出丢弃且退出码缺失，状态 unknown，报告成功不能证明该 run 成功。',
          '模拟功能测试响应没有 deployment ID，使用本次发起命令、此前已观察到的就绪部署、相同 env/service 与运行 meta.deployment_dependency 关联。',
          '入口 delivery_snapshots.source_snapshot=null，archive_tree_sha256 是归档指纹。通过隔离副本的 read-only snapshot 和运行 source.json/ci.json 匹配实际 source/test 哈希，再绑定交付源码快照，未使用最终工作区代替交付归档。',
          '所有独立验收日志均为 collector 来源，只证明交付候选需求，不补记运行时 CI，不新建任何平台任务。',
          '基线编译 task.json 包含未来成功计划，终态时间与工件不采信；started_at 由截止前真实 running 指标反推 checkout 起始，finished_at/result_observed_at 均 null。',
       ]}
assert len(USAGE) == 167
assert len({(x['session_id'], x['call_id']) for x in USAGE}) == len(USAGE)
assert len({x['task_id'] for x in ATTEMPTS if x['task_id']}) == 4
pathlib.Path(INPUT['output_file']).write_text(json.dumps(OUT, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': INPUT['output_file'], 'attempts': len(ATTEMPTS), 'requirements': len(REQUIREMENTS),
                  'usage_records': len(USAGE), 'summary': OUT['summary']}, ensure_ascii=False))
