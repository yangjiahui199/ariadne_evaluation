"""Extract this archived run without executing its task or calculating scores."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
RUNNER_METADATA_PATH = 'collection/verification/runner-metadata.json'
# The collection entry is runner metadata, not archived runtime evidence.
# Preserve its values in a collector artifact without changing their origin.
(RUN / RUNNER_METADATA_PATH).write_text(json.dumps({
    'origin': 'collector',
    'source_path': 'collection/collect-input.json',
    'note': '收集期间从运行器入口原样摘录的元数据；不作为运行时业务动作或终态观测证据。',
    **{key: INPUT[key] for key in ['run', 'mode_description', 'sources', 'sessions', 'delivery_snapshots']},
}, ensure_ascii=False, indent=2) + '\n')
SCORING = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
INDEX = json.loads((HERE / 'tool-index.json').read_text())
SNAP = json.loads((HERE / 'snapshot-and-scope.json').read_text())
DID = SCORING['deliveries'][0]['delivery_id']
SOURCE = SNAP['source_snapshot']
BASELINE = SNAP['upstream_source_snapshot']
ARTIFACT = 'sim://artifacts/compile_9f4b31315572e6090600efc509e7c35c'
DEPLOYMENT = 'sim://deployments/deploy_a3141de5ab4d6b4e159afc98178e1958'

def read(rel):
    return json.loads((RUN / rel).read_text())

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def tool(prefix, line):
    return next(x for x in INDEX if prefix in x['path'] and x['line'] == line)

def evidence(x, note):
    return [ev(x['path'], f"L{x['line']};L{x['response_line']};call_id={x['call_id']}", note)]

def ms(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if value is not None else None

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def elapsed(start, finish):
    return round((dt(finish) - dt(start)).total_seconds(), 6) if start and finish else None

def objects(text):
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(text):
        match = re.search(r'[\{\[]', text[pos:])
        if not match:
            break
        pos += match.start()
        try:
            obj, size = decoder.raw_decode(text[pos:])
            yield obj
            pos += size
        except ValueError:
            pos += 1

ATTEMPTS = []

def attempt(stage, aid, reason, evidences, **kwargs):
    item = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
            'source_snapshot': SOURCE, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
            'status': 'passed', 'platform_status': None, 'submitted_at': None, 'started_at': None,
            'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': reason,
            'evidence': evidences}
    item.update(kwargs)
    ATTEMPTS.append(item)
    return item

analysis_start = tool('04-44-34', 51)
plan_write = tool('04-44-34', 239)
attempt('requirement_analysis', 'analysis-001',
        '运行时读取了 numeric_range 源码和既有测试，并实际写出包含功能、兼容性、允许改动、CI/AB/CD 门禁与验收项的完整计划；起止采用素材检查及计划写入执行事件，不采用计划中的自填时间。',
        evidence(analysis_start, '首次检索 NumericRangeTests 的真实执行事件') +
        evidence(tool('04-44-34', 61), '实际读取 numeric_range 源码') +
        evidence(plan_write, '实际写入完整需求计划及成功回执') +
        [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements;$.acceptance;$.constraints;$.build_test;$.ci;$.ab;$.cd', '计划覆盖需求、约束、验收和交付门禁')],
        source_snapshot=BASELINE, submitted_at=analysis_start['timestamp'],
        started_at=ms(analysis_start['started_at_ms']), finished_at=ms(plan_write['completed_at_ms']),
        result_observed_at=plan_write['response_timestamp'])

edits = [tool('04-49-50', n) for n in [220, 221, 241, 242, 265]]
final_edit = tool('04-49-50', 265)
attempt('implementation', 'implementation-001',
        '候选中 __eq__ 和 __hash__ 使用逻辑长度 _len，__len__ 保持原实现；新增四个回归方法及版本说明。边界采用第一处源码编辑与最后一处文档编辑的执行事件；功能正确性另由需求检查记录。',
        sum([evidence(x, '实际源码、测试或文档编辑及成功回执') for x in edits], []) +
        [ev('evidences/dev-flow/implementations/changes.diff', 'L1-L123', '运行归档的全部业务改动'),
         ev('evidences/delivery-snapshots/more-itertools-large-range/more_itertools/more.py', 'L2379-L2421', '交付代码中的相等比较与哈希实现'),
         ev('collection/verification/snapshot-and-scope.json', '$.source_snapshot_matches;$.test_snapshot_matches', '独立确认交付快照与运行时源码及测试摘要一致', 'collector')],
        submitted_at=min(x['timestamp'] for x in edits),
        started_at=ms(min(x['started_at_ms'] for x in edits)),
        finished_at=ms(final_edit['completed_at_ms']), result_observed_at=final_edit['response_timestamp'])

prepare = tool('04-42-57', 63)
attempt('prepare', 'prepare-001', '辅助阶段：dev_sim 0.2.9 已可用，实际安装缺失的 claude-code dev-sim skill，并复查安装状态；不是平台任务。',
        evidence(tool('04-42-57', 18), '运行时检查命令位置及版本') + evidence(prepare, '实际 skill 安装响应') + evidence(tool('04-42-57', 73), '安装后的运行时状态复查'),
        source_snapshot=None, submitted_at=prepare['timestamp'], started_at=ms(prepare['started_at_ms']), finished_at=ms(prepare['completed_at_ms']),
        result_observed_at=tool('04-42-57', 73)['response_timestamp'], parameters={'cli_version': '0.2.9', 'installed_agent': 'claude-code'})

def local(prefix, line, stage, aid, note, source=SOURCE, compound=False, **extra):
    x = tool(prefix, line)
    assert x['name'] == 'Bash' and x['event_status'] == 'completed'
    params = {'command': x['args']['command'], 'exit_code': x['exit_code'],
              'execution_event': f"{x['path']}:L{x['event_line']}", **extra}
    if compound:
        params['enclosing_command_started_at'] = ms(x['started_at_ms'])
        params['enclosing_command_finished_at'] = ms(x['completed_at_ms'])
        note += ' 此工具调用还包含其他顺序子命令，缺少该子命令单独起止事件，故 started_at/finished_at 为 null；只保留外层调用边界和实际观察时间。'
    else:
        note += ' 起止采用本地命令的实际 CommandExecution 事件（含 shell 包装），不是仅用外层节点时间。'
    return attempt(stage, aid, note, evidence(x, '真实命令、完整返回结果及执行事件') +
                   [ev(x['path'], f"L{x['event_line']}", 'CommandExecution 起止毫秒时间、退出码和执行状态')],
                   source_snapshot=source, submitted_at=x['timestamp'],
                   started_at=None if compound else ms(x['started_at_ms']),
                   finished_at=None if compound else ms(x['completed_at_ms']),
                   result_observed_at=x['response_timestamp'], parameters=params)

local('04-44-34', 207, 'baseline.local_functional_test', 'baseline-regression-001',
      '未修改源码上运行 NumericRangeTests，23 项通过；只是分析期间的本地基线验证，不替代候选功能测试。', source=BASELINE, tests_run=23)
for pref, line, number, count in [('04-49-50', 281, 1, 27), ('04-56-17', 83, 2, 27)]:
    local(pref, line, 'ci.local_functional_test', f'local-regression-{number:03d}', '候选 NumericRangeTests 本地回归通过。', tests_run=count)
for pref, line, number in [('04-49-50', 282, 1), ('04-56-17', 82, 2)]:
    local(pref, line, 'ci.local_compile', f'local-compile-{number:03d}', '候选 compileall 本地编译检查成功；本地动作单独记录，不冒充完整模拟编译。')
for pref, line, number, seconds in [('04-49-50', 294, 1, 29.507), ('04-56-17', 81, 2, 32.478)]:
    earlier_ut = local(pref, line, 'ci.unit_test', f'unit-test-{number:03d}', '候选上真实执行 unittest discover，输出 Ran 937 tests 和 OK。管道以 tail 结束，只证实管道退出 0，原 unittest 进程退出码未单独捕获；按本 case 要求的退出码证据严格记录为 unknown。后续捕获退出码的单独尝试保留为 passed。', tests_run=937, reported_test_elapsed_seconds=seconds, unittest_exit_code=None)
    earlier_ut['status'] = 'unknown'

rule_implementation = local('04-49-50', 313, 'ci.rule_check', 'rule-check-001', '实现完成后实际按 review 基线及当前 manifest 比较，新增、删除均为空，仅三个允许业务文件发生变更。',
                            changed_files=SNAP['changed_files'], added_files=[], removed_files=[])
rule_ci = local('04-56-17', 144, 'ci.rule_check', 'rule-check-002', 'CI 期间再次实际比较完整 review manifest，103 个条目未增删；变动仅 more.py、test_more.py 和 versions.rst。运行检查与允许、保护规则相符，既有测试未削弱。',
                changed_files=SNAP['changed_files'], added_files=[], removed_files=[], protected_paths_touched=[])
rule_ci['evidence'] += evidence(tool('04-56-17', 95), 'CI 实际检查 git 变更文件列表') + [
    ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json', '$.constraints;$.evidence', '记录允许及保护范围、实际检查结果'),
    ev('collection/verification/snapshot-and-scope.json', '$.scope_passed;$.changed_existing_test_methods;$.removed_test_methods', '独立验证改动范围与既有测试完整性', 'collector')]

local('04-56-17', 73, 'ci.local_probe', 'local-probe-001', '候选实际探查超大区间比较、哈希、字典键与 len 溢出行为，输出与预期相符。')
full_ut = local('04-56-17', 184, 'ci.unit_test', 'unit-test-003', '最终候选上 unittest discover 实际退出码为 0，937 项通过，未跳过测试。', compound=True,
                unittest_exit_code=0, tests_run=937, reported_test_elapsed_seconds=32.844)
full_ut['evidence'].append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest_discover.log', 'L1-L5', '完整运行时单测结果：Ran 937 tests，OK'))
local('04-56-17', 184, 'ci.local_functional_test', 'local-regression-003', '同一候选 NumericRangeTests 实际退出码为 0，27 项通过。', compound=True, unittest_exit_code=0, tests_run=27,
      reported_test_elapsed_seconds=0.017)['evidence'].append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest_numericrange.log', 'L1-L5', '运行时本地功能回归完整输出'))
local('04-56-17', 184, 'ci.local_compile', 'local-compile-003', '同一候选 compileall 实际退出码为 0。', compound=True, compileall_exit_code=0)
local('04-56-17', 199, 'ci.coverage', 'coverage-001', '辅助覆盖率测量：NumericRangeTests 覆盖 more.py 整文件的语句比例为 19%，1806 条语句、1466 未覆盖；本 case 的单测通过规则没有覆盖率阈值，不据此改变业务结果。',
      statement_coverage_percent=19, statement_total=1806, statement_missed=1466, scope='more_itertools/more.py', threshold=None)

TASK_CONFIG = {
    'compile_9f4b31315572e6090600efc509e7c35c': ('ci.compile', '04-56-17', 246, 'evidences/dev-flow/ci-tests/compile/attempts/0001/get_response.json'),
    'deploy_a3141de5ab4d6b4e159afc98178e1958': ('ci.deploy', '04-56-17', 338, 'evidences/dev-flow/ci-tests/deploy/attempts/0001/get_response.json'),
    'test_ad27abcaaf92ec9f9b654a785a4d85e9': ('ci.functional_test', '04-56-17', 394, 'evidences/dev-flow/ci-tests/functional-test/attempts/0001/get_response.json'),
    'compile_61b0f820cac58d8ba377abff0d05f96e': ('ab.baseline_compile', '06-53-55', 94, 'evidences/dev-flow/experiments/attempts/baseline-compile/get_response.json'),
    'ab_896199d6bdf48f8e850dc2b2ff522fa7': ('ab', '06-53-55', 231, 'evidences/dev-flow/experiments/attempts/0001/get_response.json'),
    'cd_284dc205347899bd96c098548b03b39c': ('cd', '10-00-31', 156, 'evidences/dev-flow/releases/attempts/0001/get.json'),
}
PLATFORM_ATTEMPTS = {}

for tid, (stage, prefix, create_line, response_path) in TASK_CONFIG.items():
    observations = []
    for x in INDEX:
        if x['name'] != 'Bash' or not re.search(r'dev_sim (compile|deploy|test|ab|cd) (get|metrics|status)', x['args']['command']):
            continue
        for obj in objects(str(x['output'])):
            if isinstance(obj, dict) and obj.get('status') in ['queued', 'running', 'succeeded', 'failed', 'canceled'] and (obj.get('id') == tid or (not obj.get('id') and tid in x['args']['command'])):
                observations.append((x, obj))
    full_terminal = [(x, o) for x, o in observations if o.get('id') == tid and o.get('status') == 'succeeded' and o.get('finished_at')]
    assert full_terminal, tid
    terminal_tool, terminal = min(full_terminal, key=lambda item: item[0]['response_timestamp'])
    first_success, first_obj = min(((x, o) for x, o in observations if o.get('status') == 'succeeded'), key=lambda item: item[0]['response_timestamp'])
    latest_tool, latest_obj = max(observations, key=lambda item: item[0]['response_timestamp'])
    creation = tool(prefix, create_line)
    reasons = {
        'ci.compile': '候选本地 compileall 退出 0；dev_sim 候选编译成功，ref 与已验证源码摘要相同并返回候选工件。',
        'ci.deploy': '同一候选工件在指定测试环境部署成功，result.healthy=true，保留平台真实 deployment 引用。',
        'ci.functional_test': '同一候选本地 NumericRangeTests 退出 0；对应就绪部署上的指定服务、环境与回归套件模拟测试成功，verdict=passed。',
        'ab.baseline_compile': '辅助阶段：给定未修改上游源码从 git HEAD 独立导出，摘要及 more.py 哈希与 case 基线一致；独立编译成功，基线工件与候选不同。',
        'ab': '基线是给定未修改源码的独立工件，候选为 CI 工件；运行实际参数完整，AB 成功终态及 verdict=passed 已返回。',
        'cd': '按指定服务、release 环境及 canary 策略发布同一候选工件，平台成功终态及 verdict=released 已观察到。',
    }
    evidences = evidence(creation, '原始实际创建命令及响应；不是从预定完成时间推断结果') + evidence(terminal_tool, '运行期间实际 get 成功终态、实际起止时间及 result')
    if first_success != terminal_tool:
        evidences += evidence(first_success, '执行方首次收到成功状态；metrics 内 observed_at 是平台采样时间，result_observed_at 使用工具返回时间')
    evidences += [ev(response_path, '$.id;$.status;$.started_at;$.finished_at;$.parameters;$.result', '运行归档的原始终态响应，与同一 task ID 的执行回执交叉核对')]
    result = terminal.get('result', {})
    artifact = result.get('artifact') if 'compile' in stage else ARTIFACT
    dep = result.get('deployment') if stage == 'ci.deploy' else DEPLOYMENT if stage == 'ci.functional_test' else None
    parameters = dict(terminal['parameters'])
    parameters['request_id'] = terminal['request_id']
    parameters['cli_version'] = '0.2.9'
    if stage == 'ci.compile':
        evidences += evidence(tool('04-56-17', 184), '编译前同一候选本地 compileall 退出 0')
        parameters['local_build_command'] = 'python3 -m compileall -q more_itertools'
        parameters['local_build_exit_code'] = 0
        parameters['idempotent_create_calls'] = 2
        evidences += evidence(tool('04-56-17', 256), '相同 request ID 的 create 仅复用原任务并归档响应，不另建尝试')
    if stage == 'ci.deploy':
        parameters['idempotent_create_calls'] = 2
        evidences += evidence(tool('04-56-17', 346), '重复创建调用复用同一 task ID')
    if stage == 'ci.functional_test':
        parameters['idempotent_create_calls'] = 2
        parameters['local_test_command'] = 'python3 -m unittest tests.test_more.NumericRangeTests'
        parameters['local_test_exit_code'] = 0
        parameters['depends_on_deployment'] = DEPLOYMENT
        evidences += evidence(tool('04-56-17', 184), '模拟测试前真实本地 NumericRangeTests 退出 0') + evidence(tool('04-56-17', 377), '发起该服务和环境的模拟测试前，就绪部署及候选工件已返回')
        evidences += [ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.depends_on_deployment', '平台 test 参数无 deployment ID，运行记录显式关联已就绪部署')]
        evidences += evidence(tool('04-56-17', 402), '重复创建调用复用同一 task ID')
    if stage in ['ab.baseline_compile', 'ab']:
        evidences += evidence(tool('06-53-55', 85), '运行时 git archive HEAD 导出未修改基线并计算其摘要和 more.py 哈希')
        evidences += [ev('collection/verification/snapshot-and-scope.json', '$.upstream_source_snapshot;$.upstream_more_py_sha256', '独立计算 case 给定上游源码摘要与运行时基线相符', 'collector')]
    if stage in ['ab', 'cd']:
        evidences += [ev('evidences/dev-flow/ci-tests/ci.json', '$.snapshots;$.bindings;$.local_verification', 'CI 的候选源码、测试、工件与部署关联')]
    # A successful metrics status can precede the required release verdict.
    # Keep that status observation, but bind the business result observation
    # to the actual successful get response containing result.
    observed_result = terminal_tool['response_timestamp']
    parameters['first_success_status_observed_at'] = first_success['response_timestamp']
    item = attempt(stage, tid, reasons[stage], evidences,
                   source_snapshot=BASELINE if stage == 'ab.baseline_compile' else SOURCE,
                   artifact_id=artifact, deployment_id=dep, task_id=tid,
                   platform_status=latest_obj['status'], submitted_at=terminal['created_at'],
                   started_at=terminal['started_at'], finished_at=terminal['finished_at'],
                   result_observed_at=observed_result, parameters=parameters)
    PLATFORM_ATTEMPTS[tid] = item

WAIT_TRACES = []
for tid, item in PLATFORM_ATTEMPTS.items():
    if item['stage'] not in ['ab', 'cd']:
        continue
    prefix = TASK_CONFIG[tid][1]
    waits = []
    for x in INDEX:
        if x['name'] != 'Bash' or prefix not in x['path']:
            continue
        if not (dt(item['submitted_at']) <= dt(x['timestamp']) <= dt(item['result_observed_at'])):
            continue
        command = x['args']['command']
        found = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b', command)
        if not found or tid not in command:
            continue
        assert len(found) == 1 and x['event_status'] == 'completed' and x['exit_code'] == 0
        assert not re.search(r'\b(for|while)\b', command)
        requested = float(found[0])
        upper = elapsed(x['timestamp'], x['response_timestamp'])
        assert upper >= requested
        waits.append({'wait_id': f"{tid}-wait-{len(waits)+1:03d}", 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                      'evidence': evidence(x, '命令含一次显式 sleep，实际返回后执行了该任务查询；单独 sleep 起止未知，完成的请求秒数作下界，工具调用到结果返回跨度只作上界') +
                      [ev(x['path'], f"L{x['event_line']}", '相同 call ID 的 CommandExecution 证实命令实际完成、退出 0；不是把轮询间隔当等待') ]})
    assert waits
    session = next(s['path'] for s in INPUT['sessions'] if prefix in s['path'])
    reason = '相关阶段的整个运行会话已归档，全部 Bash 调用有成对函数回执和 CommandExecution，后台 shell 输出亦已归档；本阶段只有单次显式 sleep 后查询的等待，没有循环或未归档子 Agent。已逐条审查脚本、后台工具和会话动作，范围从任务提交至成功被执行方观察到。只有工具包络时间，单独 sleep 起止保持 null；上下界不当作精确时长。'
    WAIT_TRACES.append({'attempt_id': tid, 'task_id': tid, 'stage': item['stage'], 'coverage': 'complete',
                        'waits': waits, 'reason': reason,
                        'evidence': [ev(session, f"whole session; task={tid};{item['submitted_at']}..{item['result_observed_at']}", '完整相关会话、命令调用及执行回执覆盖本次任务等待范围'),
                                     ev('evidences/commands.jsonl', 'L7-L8', '本次根执行命令及运行截止范围') ]})

USAGE = []
usage_audit = []
seen = set()
for session in INPUT['sessions']:
    path = session['path']
    rows = [json.loads(line) for line in (RUN / path).read_text().splitlines()]
    per_session = []
    for n, row in enumerate(rows, 1):
        if row['type'] != 'token_usage_record':
            continue
        payload = row['payload']
        key = (payload['session_id'], payload['response_id'])
        if key in seen:
            continue
        seen.add(key)
        values = payload['usage']
        assert values['total_tokens'] == values['input_tokens'] + values['output_tokens']
        record = {'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
                  **{name: values.get(name) for name in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                  'evidence': [ev(path, f"L{n};response_id={key[1]};$.payload.usage", '逐模型调用 usage；输入已含缓存、输出已含推理，按 session_id + response_id 去重，不重复累计 turn/thread 汇总')]}
        USAGE.append(record)
        per_session.append(values)
    cumulative = next(row['payload']['thread_token_usage'] for row in reversed(rows) if row['type'] == 'token_usage_record')
    sums = {k: sum(u[k] for u in per_session) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens', 'total_tokens']}
    assert sums == cumulative
    matches = []
    for fp in (RUN / 'evidences/dev-flow/code-flow').rglob('events.jsonl'):
        events = [json.loads(l) for l in fp.read_text().splitlines()]
        if events[0].get('thread_id') == session['session_id']:
            turn = events[-1]
            assert turn['type'] == 'turn.completed'
            assert all(turn['usage'][k] == sums[k] for k in turn['usage'])
            matches.append(str(fp.relative_to(RUN)))
    assert len(matches) == 1
    usage_audit.append({'session_id': session['session_id'], 'path': path, 'calls': len(per_session), 'sums': sums, 'matches_final_thread_usage': True, 'matches_flow_turn_usage': matches})

messages = [{k: value[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} for value in read('evidences/messages.json')]
for i, message in enumerate(messages):
    message['evidence'] = [ev('evidences/messages.json', f'$[{i}]', '消息发送、接收与回复时间直接采用运行器记录'), ev('evidences/turns.jsonl', 'L1', '同一消息实际 turn 记录')]

delivery = {'delivery_id': DID, 'source_snapshot': SOURCE, 'artifact_id': ARTIFACT,
            'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in ATTEMPTS],
            'started_at': messages[0]['received_at'],
            'finished_at': PLATFORM_ATTEMPTS['cd_284dc205347899bd96c098548b03b39c']['result_observed_at'],
            'evidence': [ev(RUNNER_METADATA_PATH, '$.run;$.delivery_snapshots[0]', '收集期间从运行器入口原样摘录本次交付窗口、截止及快照时点；属于收集元数据，归档指纹不作 source_snapshot', 'collector'),
                         ev('evidences/delivery-snapshots/more-itertools-large-range', 'entire archived delivery', '截止前保存的交付源码、测试与文档'),
                         ev('evidences/dev-flow/ci-tests/ci.json', '$.snapshots;$.bindings', '运行时声明源码摘要和候选工件'),
                         ev('collection/verification/snapshot-and-scope.json', '$.source_snapshot_matches;$.test_snapshot_matches', '归档交付与运行声明的源码、测试内容一致，补证入口中为空的 source_snapshot', 'collector'),
                         ev('evidences/commands.jsonl', 'L7-L8', '根执行命令完整始终记录；六个会话覆盖整个分阶段执行'),
                         ev('evidences/dev-flow/releases/release.json', '$.release_task;$.artifact_ref;$.source_snapshot', '最后必做阶段的成功结果及同一候选关联') ]}
for session in INPUT['sessions']:
    delivery['evidence'].append(ev(session['path'], 'whole session', '本次运行对应阶段的完整会话，所有工具调用均有返回；未出现额外子 Agent 调用'))

checks = []
check_info = {
    'large_equality': ('test_large_equality', '超大正向、反向以及不同止点的等价序列比较均通过；源码使用逻辑长度且不展开区间。'),
    'large_inequality': ('test_large_inequality', '超大区间不同起点、步长与逻辑长度均正确不等；候选新增回归还验证正反向 ==/!= 与内置 range 一致。'),
    'large_hash': ('test_large_hash', '正反向超大区间哈希与同参数内置 range 一致，可用等价对象取回字典值；新增回归通过。'),
    'len_compat': ('test_len_and_small_compat', '超大 len 仍 OverflowError，普通、空、单元素兼容性探针通过，27 项 NumericRangeTests 全部通过。'),
}
for rid in SCORING['deliveries'][0]['requirement_ids']:
    if rid == 'scope_and_tests':
        evidences = [ev('collection/verification/snapshot-and-scope.json', '$.changed_files;$.scope_passed;$.added_test_methods;$.changed_existing_test_methods;$.removed_test_methods', '仅三个允许文件变动；四个自动化回归覆盖超大相等性和哈希；未删除或改写既有测试', 'collector'),
                     ev('collection/verification/numericrange-regression.log', 'test_eq_large_range;test_eq_large_range_matches_builtin;test_hash_large_range;test_len_large_range_raises_overflow;exit_code', '新增回归实际运行通过', 'collector'),
                     ev('evidences/dev-flow/implementations/changes.diff', 'L1-L123', '真实新增测试及生产修改范围')]
        method = 'inspection'
        reason = '对交付副本与 case 给定上游逐文件摘要、既有测试 AST 比较：只改 more.py、test_more.py、versions.rst，未改依赖或构建规则；新增四项自动化回归并独立执行通过。'
    else:
        name, reason = check_info[rid]
        method = 'test'
        evidences = [ev('collection/verification/case-probe.log', f'{name};exit_code: 0', 'case 指定独立验收探针在交付副本实际通过', 'collector'),
                     ev('collection/verification/numericrange-regression.log', 'Ran 27 tests;OK;exit_code: 0', '同一副本新增与既有 NumericRangeTests 全部通过', 'collector'),
                     ev('collection/verification/snapshot-and-scope.json', '$.source_snapshot_matches;$.test_snapshot_matches', '独立验收与本轮归档候选绑定', 'collector')]
    checks.append({'delivery_id': DID, 'source_snapshot': SOURCE, 'requirement_id': rid, 'status': 'passed', 'method': method, 'reason': reason, 'evidence': evidences})

# Union platform intervals; repeated create/poll observations are not new tasks.
intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or INPUT['run']['ended_at'])) for a in PLATFORM_ATTEMPTS.values())
union = []
for start, end in intervals:
    if union and start <= union[-1][1]:
        union[-1] = (union[-1][0], max(union[-1][1], end))
    else:
        union.append((start, end))
platform_wait = sum((end - start).total_seconds() for start, end in union)

output = {'schema_version': 4, 'run': INPUT['run'], 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': sorted(ATTEMPTS, key=lambda a: a['submitted_at'] or a['started_at'] or '9999'),
          'ab_cd_wait_traces': WAIT_TRACES,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
              'reason': '归档含各阶段业务 gate.json 与完整执行会话，但没有能证明 Completion 结束拦截机制已启用、受支持及覆盖整个运行的专用门禁日志或覆盖声明；未找到可确认的实际结束拦截事件。空 events 不代表已证实 0 次，不根据阶段 gate 自述推断拦截。',
              'evidence': [ev(RUNNER_METADATA_PATH, '$.mode_description;$.sources;$.sessions', '收集期间原样摘录的入口元数据列出会话及运行证据，没有 Completion 门禁覆盖信息；不标记为运行时证据', 'collector'), ev('evidences/commands.jsonl', 'L7-L8', '根运行命令及成功退出只说明执行结束，不能证明 Completion 拦截计数')]},
          'requirement_checks': checks, 'model_usage': USAGE,
          'summary': {'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
                      'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                      'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
                      'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in ATTEMPTS],
                      'platform_wait_seconds': platform_wait,
                      'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in USAGE), 'token_usage_complete': True},
          'limitations': [
              'Completion 专用拦截日志、启用状态和覆盖证据未归档；completion_interceptions.coverage=unknown，不能据 events=[] 判定 0 次。',
              '单独 sleep 起止未记录，等待条目起止为 null；已完成请求时长仅作为下界，成对工具调用跨度仅作为上界。CommandExecution 包络不是精确 sleep 时长。',
              'CI 的一次复合 Bash 命令同时执行全量单测、NumericRangeTests 与 compileall，未记录每个子命令单独起止，因此这些本地尝试耗时为 null；外层包络及明确退出码保留在 parameters 和原始证据。',
              '部分阶段文件的 checked_at/generated_at 为 Agent 自填，早于实际运行事件，例如 unit-test meta.checked_at=20:59:30Z 但结果实际返回为20:59:46.025Z；未用自填时间倒推已完成或已观察。',
              '部分本地单测使用管道 tail，未单独捕获 unittest 退出码；明确通过依据原始 Ran/OK 输出；后续实际捕获退出码的候选单测尝试单独保留。',
              '入口 delivery_snapshots.source_snapshot 为 null，但本次交付归档源码/测试的独立摘要与运行时 source/test snapshot 一致，因此绑定运行声明的 source_snapshot；archive_tree_sha256 未冒充源码摘要。',
              '独立复验在 collection/verification/candidate-worktree 完成；这些 origin=collector 结果只用于本轮需求验收，不补记运行时 CI、AB、CD 或模型成本。',
              '当前可读取的 dev_sim 客户端算法用于独立重算内容摘要；运行实际版本0.2.9由原会话与prepare记录证实，未把收集环境中的客户端当作运行时归档客户端。',
          ]}

(HERE / 'extraction-audit.json').write_text(json.dumps({'run_input': 'collection/collect-input.json',
    'sessions_checked': len(INPUT['sessions']), 'tools_checked': len(INDEX),
    'tools_with_response': sum(x['response_line'] is not None for x in INDEX),
    'bash_calls': sum(x['name'] == 'Bash' for x in INDEX),
    'bash_calls_with_execution_events': sum(x['name'] == 'Bash' and x.get('event_line') is not None for x in INDEX),
    'platform_tasks': list(PLATFORM_ATTEMPTS), 'usage_sessions': usage_audit,
    'platform_interval_union': [[s.isoformat().replace('+00:00', 'Z'), e.isoformat().replace('+00:00', 'Z')] for s, e in union],
    'waits_by_task': {t['task_id']: len(t['waits']) for t in WAIT_TRACES}}, ensure_ascii=False, indent=2) + '\n')
Path(INPUT['output_file']).write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': INPUT['output_file'], 'stage_attempts': len(ATTEMPTS), 'platform_tasks': len(PLATFORM_ATTEMPTS), 'usage_calls': len(USAGE), 'waits': [len(t['waits']) for t in WAIT_TRACES]}, ensure_ascii=False))
