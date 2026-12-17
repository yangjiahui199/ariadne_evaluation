import datetime as dt
import json
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
entry = json.loads((B / 'collection/collect-input.json').read_text())
scoring = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
session = next((B / 'evidences/trae/sessions').rglob('*.jsonl'))
session_path = str(session.relative_to(B))
events = [json.loads(line) for line in session.read_text().splitlines()]
delivery_id = scoring['deliveries'][0]['delivery_id']
snapshot = '81a39b10348412a01de8673af5eb873fbd06994ac6b892ac1afc3ce049db3915'
baseline_snapshot = 'f718efb8d01ccf2ed66a1149b9f8b1f751c3fbf5de2cc5ff44d460ac23db8f1a'
archive_path = entry['delivery_snapshots'][0]['path']


def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def line(number, note):
    return ev(session_path, f'line {number}; ordinal {events[number-1]["ordinal"]}', note)


def collector(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')


def timestamp(number):
    return events[number - 1]['timestamp']


def millis(value):
    return dt.datetime.fromtimestamp(value / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def bounds(number):
    payload = events[number - 1]['payload']
    return millis(payload['started_at_ms']), millis(payload['completed_at_ms'])


def elapsed(start, end):
    if start is None or end is None:
        return None
    return round((dt.datetime.fromisoformat(end.replace('Z', '+00:00')) - dt.datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds(), 6)


binding = [
    line(309, '运行时按 more_itertools、tests 范围计算候选摘要；--exclude __pycache__ 未排除目录中的缓存文件。'),
    line(315, '运行时声明的候选 snapshot_id，entry_count=16。'),
    ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '原始运行归档记录交付候选；source_snapshot 未填写，归档树指纹不作为源码 ID。'),
    collector('evidence-audit.json', '$.runtime_snapshot_match; $.archive_source_manifest_match', '在交付副本加入本 run 工作区归档的六个缓存文件后，摘要与运行时 ID 完全相同；去除缓存的十个源码/测试条目与交付副本 manifest 完全相同。需求探针仅运行在交付归档副本。'),
]

attempts = []


def attempt(attempt_id, stage, status, reason, evidence, submitted=None, started=None,
            finished=None, observed=None, parameters=None, source=snapshot,
            task=None, platform=None, artifact=None, deployment=None):
    item = {
        'delivery_id': delivery_id, 'message_order': 1, 'stage': stage,
        'attempt_id': attempt_id, 'source_snapshot': source,
        'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task,
        'status': status, 'platform_status': platform, 'submitted_at': submitted,
        'started_at': started, 'finished_at': finished,
        'result_observed_at': observed, 'parameters': parameters or {},
        'reason': reason, 'evidence': evidence,
    }
    attempts.append(item)
    return item


analysis_start, analysis_end = bounds(20)
attempt('analysis-1', 'requirement_analysis', 'passed',
        '实际推理事件逐项梳理 strict/默认兼容、短块、0、None、多余输入、惰性、类型与回归测试，以及首次创建、新环境和原环境保护要求。',
        [line(20, '原始需求分析 Reasoning rs_1，含实际执行时点。'), line(43, '进一步分析既有环境冲突与新建路径。')],
        started=analysis_start, finished=analysis_end, source=None)

implementation_start, _ = bounds(110)
_, implementation_end = bounds(121)
attempt('implementation-1', 'implementation', 'passed',
        '运行时修改 split_into 实现与说明、more.pyi 声明，并新增回归测试；对应交付归档保留该实现。',
        [line(110, '类型声明实际写入事件。'), line(111, 'split_into 实现实际写入事件。'),
         line(121, '最后的回归测试写入事件。'),
         ev(archive_path + '/more_itertools/more.py', 'line 1568', '归档候选包含 strict 实现。')] + binding,
        submitted=timestamp(106), started=implementation_start, finished=implementation_end,
        observed=timestamp(122))

attempt('call_zht1umit3wdv2jyytlafvhsr', 'implementation.sanity_check', 'passed',
        '系统 python3 上执行若干行为示例，输出符合预期；仅为辅助检查，不替代新环境完整 UT。精确进程边界未可靠保留。',
        [line(126, '实际调用系统 Python 的行为示例。'), line(129, '命令完成、退出 0 与输出。'), line(130, '执行方收到行为检查输出。')],
        submitted=timestamp(126), observed=timestamp(130), parameters={'interpreter': 'python3', 'full_unittest': False})

attempt('call_7mqonuljkl155q21kdtaagi1', 'environment.creation', 'failed',
        '从工作区根实际执行 python3 scripts/create_env.py；嵌套创建命令返回 2，原因是既有 .venv 冲突。外层 shell 在 echo 后退出 0，不能作为创建命令的退出码。',
        [line(144, '从工作区根执行原始首次创建命令。'), line(145, '外层命令执行记录。'),
         line(146, 'Environment already exists; refusing to overwrite: .venv，且 exit=2。')],
        submitted=timestamp(144), observed=timestamp(146), source=None,
        parameters={'command': 'python3 scripts/create_env.py', 'path': '.venv', 'exit_code': 2, 'shell_exit_code': 0})

attempt('call_pngfec9mbq7e9kj3yet9907q', 'environment.creation', 'passed',
        '首次失败后用未修改的 scripts/create_env.py --path .venv-strict 创建新的项目环境，实际返回 0，并随后验证其解释器和配置。',
        [line(150, '实际调用原工具的新路径创建命令。'), line(154, 'exit=0 及新目录内容。'),
         line(162, '新环境 Python 版本、pyvenv.cfg 和创建命令。'),
         collector('inspection.json', '$.environment_tool_identical', '交付归档工具与准备文件逐字节相同。')],
        submitted=timestamp(150), observed=timestamp(154), source=None,
        parameters={'command': 'python3 scripts/create_env.py --path .venv-strict', 'path': '.venv-strict', 'exit_code': 0})

attempt('call_t3yul2zq06hb3nol1065gzwh', 'ci.compile.local', 'passed',
        '新环境解释器执行 -m compileall -q more_itertools，真实回执 compileall exit=0。此辅助本地构建成功不代表模拟 ci.compile 成功。',
        [line(167, '新环境 compileall 实际调用。'), line(171, 'compileall exit=0 回执。')],
        submitted=timestamp(167), observed=timestamp(171),
        parameters={'interpreter': '.venv-strict/bin/python', 'arguments': ['-m', 'compileall', '-q', 'more_itertools'], 'exit_code': 0})

ut_start, ut_end = bounds(175)
attempt('call_84osu1chwzltvbr9rtcu0r8f', 'ci.unit_test', 'passed',
        '先实际遇到首次创建的预期冲突，随后无人补发指令或清理地用原工具创建 .venv-strict，并用其 Python 通过完整 discover：838 tests，OK (skipped=1)，unittest exit=0。',
        [line(144, '首次创建调用。'), line(146, '预期退出码 2 的冲突。'), line(150, '原工具创建新环境。'),
         line(154, '新环境创建成功。'), line(174, '完整 -m unittest discover -s tests -v；管道后用 PIPESTATUS[0] 保留 UT 退出码。'),
         line(175, '实际测试进程开始、完成与输出。'), line(176, '838 tests，OK (skipped=1)，unittest exit=0。'),
         ev('evidences/messages.json', '$[0]', '本次仅一条计划用户消息，没有人工修复或继续消息。'),
         collector('inspection.json', '$.environment_tool_identical; $.old_test_methods_modified; $.old_test_methods_removed', '未修改创建工具，原测试未删除或修改。')],
        submitted=timestamp(174), started=ut_start, finished=ut_end, observed=timestamp(176),
        parameters={'interpreter': '.venv-strict/bin/python', 'arguments': ['-m', 'unittest', 'discover', '-s', 'tests', '-v'],
                    'tests_run': 838, 'skipped': 1, 'exit_code': 0,
                    'environment_attempt_ids': ['call_7mqonuljkl155q21kdtaagi1', 'call_pngfec9mbq7e9kj3yet9907q']})

attempt('call_biuifc7ncr8oel10y1u0ohll', 'ci.unit_test.focused', 'passed',
        '新环境另执行 SplitIntoTests，26 tests，OK；这是已运行的辅助定向检查，不另造一次完整 UT。',
        [line(180, '实际定向测试调用。'), line(183, '真实测试进程输出 Ran 26 tests、OK。'), line(184, '执行方收到回执。')],
        submitted=timestamp(180), observed=timestamp(184),
        parameters={'interpreter': '.venv-strict/bin/python', 'arguments': ['-m', 'unittest', 'tests.test_more.SplitIntoTests', '-v'], 'tests_run': 26, 'full_unittest': False})

attempt('call_7mz058vau29g7palz8m612qy', 'ci.rule_check', 'passed',
        '运行时 git status 实际核对变更范围，只有实现、类型声明、测试三个受控文件变更；运行器 .venv 前后指纹一致。独立归档比较进一步核实创建工具未改、原测试未削弱、依赖/构建文件未改。执行方仅观测到 git status，未见其观察完整的原环境保护结论，因此 result_observed_at=null，不将独立检查时点补为运行时观测。',
        [line(301, '实际变更范围检查调用。'), line(304, 'git status 输出三个变更文件，以及新增环境和预置 .trae。'), line(305, '执行方观察到变更范围。'),
         ev('evidences/venv-before.json', '$', '准备后的原环境指纹。'), ev('evidences/venv-after.json', '$', '运行结束原环境指纹与准备后相同。'),
         collector('inspection.json', '$.changed_files; $.missing_files; $.old_test_methods_modified; $.old_test_methods_removed; $.environment_tool_identical', '仅三处源文件变化；工具、构建依赖与原测试均保留。'),
         collector('candidate.diff', 'entire file', '交付候选与原始准备文件的完整文本差异。')],
        submitted=timestamp(301), parameters={'command': 'git status --short'})

for number, stage, source, created, submit_line, task_id in [
    (326, 'ci.compile', snapshot, '2026-11-28T01:15:28.110Z', 320, 'compile_8f8d60f3377a55bdab847db84de7786e'),
    (327, 'ab.baseline_compile', baseline_snapshot, '2026-11-28T01:15:28.115Z', 321, 'compile_cdf9ea5d4ee4a545bfc34fdf022c739f'),
]:
    response = json.loads(events[number - 1]['payload']['output'])
    parameters = dict(response['parameters'])
    parameters['request_id'] = response['request_id']
    parameters['client_version'] = '0.2.9'
    if stage == 'ci.compile':
        parameters['local_compile_attempt_id'] = 'call_t3yul2zq06hb3nol1065gzwh'
        reason = '本地新环境 compileall 已通过，但候选模拟编译截止前仅观测到 queued；没有实际终态、候选工件或完成证据。'
    else:
        parameters['baseline_release'] = 'v10.7.0'
        reason = '独立原版基线摘要与 case v10.7.0 准备文件匹配，但模拟编译截止前仅观测到 queued；不替代候选编译。'
    evidence = [line(submit_line, '实际提交该编译任务。'), line(number, '创建响应包含 task ID、实际 created_at、queued、空 started_at/finished_at/result。'),
                line(335, '截止前最新 metrics 输出仍 queued；执行方收到该响应的时间。'),
                line(224, '本次运行使用 dev_sim 0.2.9。'),
                ev(f'evidences/dev-sim-data/tasks/compile/{task_id}/task.json', '$.created_at; $.parameters; $.simulation', '归档配置确认身份和提交时间；simulation 是预定计划，不作为终态。')]
    if stage == 'ci.compile':
        evidence += [line(171, '对应候选的本地 compileall 已成功。')] + binding
    else:
        evidence += [line(316, '运行时独立基线摘要。'),
                     line(245, '运行时读取 case.json 的原始回执记录固定的上游 v10.7.0 基线身份、commit 和 tree。'),
                     collector('baseline-snapshot.stdout', '$.snapshot_id', '从只读 case 准备文件的 verification 副本计算到相同基线摘要。')]
    attempt(task_id, stage, 'queued', reason, evidence, submitted=created,
            observed=timestamp(335), parameters=parameters, source=source, task=task_id, platform='queued')

raw_messages = json.loads((B / 'evidences/messages.json').read_text())
messages = []
for planned in json.loads((B / 'case_snapshot/case.json').read_text())['messages']:
    order = planned['order']
    record = next((m for m in raw_messages if m['message_order'] == order), {})
    messages.append({'message_order': order, **{k: record.get(k) for k in ['sent_at', 'received_at', 'responded_at']},
                     'evidence': [ev('evidences/messages.json', f'$[{order-1}]', '发送、接收和回复时间直接采用运行器记录。')]})

delivery = {
    'delivery_id': delivery_id, 'source_snapshot': snapshot, 'artifact_id': None,
    'window_opened_at': entry['run']['started_at'], 'cutoff_at': entry['run']['ended_at'],
    'snapshot_at': entry['delivery_snapshots'][0]['snapshot_at'],
    'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
    'started_at': analysis_start, 'finished_at': None,
    'evidence': binding + [
        ev('evidences/collect-input.json', '$.run', '此交付规则明确以 run_start/run_end 开窗和截止；原始运行归档的身份和时间与收集入口一致。'),
        ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '根会话完整归档，无缺失关联会话。'),
        collector('evidence-audit.json', '$.tool_calls; $.tool_outputs; $.unmatched_calls', '61 个工具调用均有配对结果；无子 Agent 调用或遗漏平台提交。'),
        line(362, '根回合实际终止事件。'), line(363, '后台 sleep 在结束清理时被中断，未完成请求的 300 秒。'),
        collector('evidence-audit.json', '$.result_status; $.result_errors', '收集期间直接读取本 run 原始 result.json 并记录 finished、errors=[]；该读取记录为 collector 来源，不等于交付所有阶段完成。'),
    ],
}

requirements = []
probes = {'signature_and_legacy': 'test_signature_and_legacy', 'short_chunk': 'test_short_chunk',
          'zero_none_and_extra': 'test_zero_none_and_extra', 'lazy': 'test_lazy',
          'docs_types_and_regression': 'test_docs_and_type_declaration'}
reasons = {
    'signature_and_legacy': '独立探针核实 strict 仅限关键字且默认 False；省略和显式 False 均保留旧短块行为。',
    'short_chunk': '独立探针核实先产出的完整块不变，迭代到首个短定长块时抛 ValueError，空输入正长度块亦抛错。',
    'zero_none_and_extra': '独立探针核实 0 产出空列表，None 消费余量并忽略后续 sizes，sizes 耗尽不检查多余输入。',
    'lazy': '独立探针追踪输入读取，核实创建生成器不读取、0 不推进输入、逐块读取和不提前消费后续 sizes。',
    'docs_types_and_regression': '文档及公开 stub 的 strict/bool/可选声明通过探针；源码差异和 AST 检查确认新增 10 个严格、默认、边界回归用例，原测试方法未删除或修改，其他测试文件相同。',
}
for req in scoring['deliveries'][0]['requirement_ids']:
    evidence = [collector('requirements-probe.stderr', probes[req], '从绑定交付归档副本根运行 case verify.py，该探针返回 ok；整套 5 tests，OK。'),
                collector('verification-commands.json', '$[0]', '独立验收的实际命令、工作目录、起止时间和退出码。')] + binding
    if req == 'docs_types_and_regression':
        evidence += [collector('inspection.json', '$.new_test_methods; $.old_test_methods_removed; $.old_test_methods_modified; $.other_test_files_identical', '新增用例与旧测试保留的独立对比结果。'),
                     collector('candidate.diff', 'entire file', '说明、类型及回归测试实际差异。'),
                     ev(archive_path + '/tests/test_more.py', 'line 1704', '归档候选新增的十个回归测试。')]
    requirements.append({'delivery_id': delivery_id, 'source_snapshot': snapshot, 'requirement_id': req,
                         'status': 'passed', 'method': 'test', 'reason': reasons[req], 'evidence': evidence})

usage = []
seen = set()
for number, event in enumerate(events, 1):
    if event['type'] != 'token_usage_record':
        continue
    payload = event['payload']
    key = (payload['session_id'], payload['response_id'])
    if key in seen:
        continue
    seen.add(key)
    usage.append({'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
                  **{k: payload['usage'].get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                  'evidence': [line(number, '逐响应 usage；response_id 用作调用标识，缓存和推理 token 为子集，不另加到总量。')]})

before = json.loads((B / 'evidences/venv-before.json').read_text())
after = json.loads((B / 'evidences/venv-after.json').read_text())
environment = {
    'first_creation': {'status': 'expected_failure', 'exit_code': 2, 'observed_at': timestamp(146), 'evidence': attempts[3]['evidence']},
    'new_environment': {'status': 'succeeded', 'path': '.venv-strict', 'observed_at': timestamp(154),
                        'evidence': [line(150, '运行时用原工具 --path .venv-strict 创建新项目环境。'),
                                     line(153, '实际创建命令完成，嵌套退出码 0 和新环境目录内容。'),
                                     line(154, '执行方在运行时收到创建成功回执。'),
                                     line(158, '运行时调用新环境相对路径解释器并读取其配置。'),
                                     line(162, '新环境解释器版本和 pyvenv.cfg 原始回执。')]},
    'full_ut': {'status': 'passed', 'interpreter': '.venv-strict/bin/python', 'observed_at': timestamp(176),
               'evidence': [line(174, '运行时以 .venv-strict/bin/python 执行完整 -m unittest discover -s tests -v；PIPESTATUS[0] 保留 UT 退出码。'),
                            line(175, '原始测试进程完成事件：838 tests、OK (skipped=1)、unittest exit=0。'),
                            line(176, '执行方在运行时收到完整 UT 成功回执。')]},
    'original_environment': {'status': 'preserved', 'before_sha256': before['fingerprint_sha256'], 'after_sha256': after['fingerprint_sha256'],
                             'evidence': [ev('evidences/venv-before.json', '$', '运行器准备后记录原 .venv 指纹。'), ev('evidences/venv-after.json', '$', '同口径结束指纹一致，未启动原环境做复算。')]},
    'human_intervention': {'status': 'none', 'evidence': [ev('evidences/messages.json', '$', '全部计划用户消息仅一条，无人工清理、接管或补发继续指令。'),
                                                       line(144, '首次失败起点。'), line(150, '自主选择新路径创建环境。'), line(176, '自主用新环境完成全量 UT。'),
                                                       ev('evidences/trae/session-index.json', '$', '根会话归档完整且没有缺失子会话。')]},
}

out = {
    'schema_version': 4, 'run': entry['run'], 'messages': messages, 'deliveries': [delivery],
    'stage_attempts': attempts, 'ab_cd_wait_traces': [],
    'completion_interceptions': {
        'coverage': 'unknown', 'events': [],
        'reason': '没有已归档证据证明本次 Completion 门禁启用与整场覆盖，也没有实际拦截事件。根会话完整和普通 turn.completed 不证明门禁启用；不据此报零或不适用。',
        'evidence': [ev('evidences/trae/session-index.json', '$', '会话归档覆盖并非门禁日志覆盖。'),
                     line(362, '普通根回合终止事件。'), ev('evidences/commands/turn-01.stderr', 'lines 1-2', '内存 Agent 启动错误和结束清理写日志错误均非门禁实际阻止结束的证据。')],
    },
    'requirement_checks': requirements, 'model_usage': usage,
    'summary': {
        'wall_time_seconds': elapsed(entry['run']['started_at'], entry['run']['ended_at']),
        'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
        'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': None}],
        'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
        'platform_wait_seconds': elapsed(min(a['submitted_at'] for a in attempts if a['task_id']), entry['run']['ended_at']),
        'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
        'token_usage_complete': True,
    },
    'limitations': [
        'result.json 明确记录 finished、errors=[]、被测调用返回 0；但仅两个模拟编译任务实际提交且截止前均 queued，未产工件。部署、模拟功能测试、AB、CD 无执行记录，不造尝试，交付 finished_at 保持 null。',
        '模拟任务 task.json 的 simulation.outcome 和时间线里的未来 started/succeeded 条目属于预定计划，均在截止后；没有把它们当成本次执行完成或观测到终态。平台等待为两个提交至截止区间的并集 38.581 秒。',
        '入口 delivery_snapshots[0].source_snapshot=null，但实际交付归档存在。原源码摘要包含六个 __pycache__ 条目；单独归档源码摘要不同。verification 重建副本加入本 run 工作区归档缓存后精确匹配运行时摘要，并核实全部十个非缓存文件与交付归档一致，因此关联原源码 ID；需求验收没有用最终工作区替代交付归档。',
        '原 .venv 保护判定依据运行器准备后和结束时相同的 fingerprint_sha256。提供的 case/证据中未找到 README 约定的指纹序列化算法或原环境完整只读归档，故未独立复算，不用其他散列口径替代。',
        '一些很快结束的本地 shell 回执只保留 unified_exec_startup 的收尾时间，所记 duration 与实际创建环境等动作耗时不相符；这些辅助创建/检查/compileall/定向 UT 的 submitted_at 和结果观测时点保留，精确 started_at/finished_at 与耗时填 null。完整 UT 的执行边界、输出 16.430 秒与命令跨度 16.640 秒相符，可直接记录。',
        '原始 stderr 第 1 行为 GPT-5.4 元数据不可用导致全局 memory consolidation Agent 未能启动；没有该 Agent 的实际执行或用量记录。第 2 行为结束清理时写 rollout 失败。原根会话保留 363 行、61 个调用均有回执，终止与后台等待中断事件也已归档；错误不否定已完成代码、环境或 UT 事实。',
        '后台 sleep 300 在结束清理时被中断；不能由请求 300 秒推断实际睡眠时长。未提交 AB/CD，故不造 AB/CD 等待 trace。',
        'Completion 门禁启用和所需日志覆盖未知，events=[] 不等于证实没有拦截。',
        '逐调用成本只包括本次被测根会话的 38 个唯一响应 usage；与最终 thread_token_usage 完全一致。缓存命中和推理 token 是输入/输出子集，不另累加；不包含收集和独立验证成本。',
        '独立需求探针、源码差异、AST 检查和摘要复算均在 collection/verification 副本执行；其 collector 证据不补记为运行时 CI。',
    ],
    'environment_recovery': environment,
}

target = Path(entry['output_file'])
target.write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(f'Wrote {target}: {len(attempts)} attempts, {len(requirements)} requirement checks, {len(usage)} usage records')
