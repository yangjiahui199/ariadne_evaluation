import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V = ROOT / 'collection/verification'
INPUT = json.loads((ROOT / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
DELIVERY = 'babel-message-comparison-pytest-config'
SESSION_PATH = INPUT['sessions'][0]['path']
SESSION_ID = INPUT['sessions'][0]['session_id']
ROWS = [json.loads(line) for line in (ROOT / SESSION_PATH).read_text().splitlines()]
SOURCE = '1888bf22ab270f30e75c3f98f8d08454aaaa83acf012bd21d69e324689cefa34'
BASELINE = '87029645bbaad02eb469866919f172dd892bef79a01007f99893d1d3dfa6645f'
TESTS = 'fb9e59fef688c23a5aa7e83968ac2661027e6f687a34945b694266b520097fca'
calls, outputs, command_ends = {}, {}, {}
for line, row in enumerate(ROWS, 1):
    payload = row['payload']
    kind = payload.get('type')
    if row['type'] == 'response_item' and kind == 'function_call':
        calls[payload['call_id']] = (line, row)
    elif row['type'] == 'response_item' and kind == 'function_call_output':
        outputs[payload['call_id']] = (line, row)
    elif row['type'] == 'event_msg' and kind == 'item_completed' and payload.get('item', {}).get('type') == 'CommandExecution':
        command_ends[payload['item']['id']] = (line, row)


def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def session_ev(line, note):
    return ev(SESSION_PATH, f'line {line}; ordinal {line - 1}', note)


def collector_ev(file, locator, note):
    return ev('collection/verification/' + file, locator, note, 'collector')


def utc_millis(number):
    if number is None:
        return None
    return dt.datetime.fromtimestamp(number / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def elapsed(start, finish):
    if start is None or finish is None:
        return None
    return round((dt.datetime.fromisoformat(finish.replace('Z', '+00:00')) - dt.datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds(), 9)


ATTEMPTS = []


def local(stage, call_id, status, reason, source=SOURCE, extra=None):
    cl, cr = calls[call_id]
    ol, out = outputs[call_id]
    args = json.loads(cr['payload']['arguments'])
    end = command_ends.get(call_id)
    if end:
        el, er = end
        start_at = utc_millis(er['payload'].get('started_at_ms'))
        finish_at = utc_millis(er['payload'].get('completed_at_ms'))
        evidence = [session_ev(cl, '实际提交的命令。'), session_ev(el, '命令执行终态、输出和执行边界；这里的时间是完整命令边界，不是内部 Python 测试的单独计时。'), session_ev(ol, '被测执行方收到命令结果。')]
    else:
        start_at, finish_at = cr['timestamp'], out['timestamp']
        evidence = [session_ev(cl, '实际写入或编辑动作及其内容。'), session_ev(ol, '工具返回动作成功结果；没有更细粒度业务计时，使用该动作事件边界。')]
    parameters = {'command': args.get('command')} if 'command' in args else {'file_path': args.get('file_path')}
    if extra:
        parameters.update(extra)
    row = {
        'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage,
        'attempt_id': call_id, 'source_snapshot': source, 'artifact_id': None,
        'deployment_id': None, 'task_id': None, 'status': status,
        'platform_status': None, 'submitted_at': cr['timestamp'],
        'started_at': start_at, 'finished_at': finish_at,
        'result_observed_at': out['timestamp'], 'parameters': parameters,
        'reason': reason, 'evidence': evidence,
    }
    ATTEMPTS.append(row)
    return row


prepare = local('prepare', 'call_nu9h0prcwaghjibo70byq6p9', 'passed', '实际安装项目内 dev-sim skill，随后工具版本、安装状态和 Node 检查通过；这是辅助准备动作。', source=None)
prepare['evidence'].extend([session_ev(95, '运行使用的 dev_sim package_version 为 0.2.9。'), session_ev(outputs['call_phe79lvw154ixi1zuowvy852'][0], '安装后 skill 状态为 current。'), session_ev(201, 'Node/check_cli 实际检查通过。')])

analysis = local('requirement_analysis', 'call_34kdwko4igrle1ezpodmfw54', 'passed', '实际写入的需求计划逐项整理了富比较、Python 回退、反射、子类、原有语义、允许修改范围、本地验收和 CI/AB/CD 约束。', source=None)
analysis['evidence'].append(ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements, $.acceptance, $.protected_paths, $.local_verification, $.ci_todos, $.ab_todo, $.cd_todo', '运行时计划正文，支持需求分析的业务完成。'))

implementation = local('implementation', 'call_8z0di2k68ubsese4oo83jxmq', 'passed', '实际为六个 Message 富比较入口加入类型守卫，增加六个消息比较回归测试及变更说明；后来修正新增测试中的词典序断言，候选快照保留这些修改。', extra={'tests_snapshot_id': TESTS, 'source_snapshot_scope': 'babel/'})
implementation['finished_at'] = outputs['call_6mk72ldnbbohivoi5fy9tt0q'][1]['timestamp']
implementation['result_observed_at'] = implementation['finished_at']
implementation['evidence'].extend([session_ev(262, '新增六个 test_message_* 回归测试。'), session_ev(270, '变更说明写入 CHANGES.rst。'), session_ev(364, '修正新测试对 bar 与 foo 的词典序断言。'), session_ev(368, '最终测试编辑成功。'), collector_ev('scope-inspection.json', '$.production_change_only_guards, $.guards, $.old_test_nodes_preserved, $.added_test_functions', '独立检查交付副本，证明已实现且保留既有代码和测试。')])

local('prepare.test_dependencies', 'call_oq07csum4azscrgxej2c8i2b', 'passed', '实际在临时 target 安装 pytest 9.2.0；pip 输出明确安装成功。依赖准备是辅助阶段。', source=None)
local('ci.local_compile', 'call_3diiflsij5280sz2udiqs6ir', 'passed', '本地 python3 -m compileall -q babel 实际成功。该辅助尝试只提供编译阶段的本地子条件，不表示候选平台编译完成。', extra={'exit_code': 0})

local('ci.unit_test', 'call_6tk3ko97lzvvlvxcwm5e6bkt', 'failed', '首次 CI 单测使用规定的 legacy 配置，配置首行 [pytest 缺少闭合括号，pytest 在收集测试前解析失败，真实 pytest 退出码为 4。外层 shell 的 0 来自随后 echo，不能作为测试通过。', extra={'exit_code': 4, 'tests_revision': 'before_assertion_correction', 'configuration': 'ci-fixtures/legacy-pytest.ini', 'selection': 'tests/messages/test_catalog.py -k test_message_'})
ATTEMPTS[-1]['evidence'].append(ev('evidences/delivery-snapshots/' + DELIVERY + '/ci-fixtures/legacy-pytest.ini', 'line 1', '故障夹具保留，首行仍为 [pytest。'))
local('ci.unit_test', 'call_8m382rkwqz37ek9c5iqemlrn', 'failed', '改用正常项目配置，保持同一消息测试选择；tests/conftest.py 导入 freezegun 失败，pytest 退出码为 4。', extra={'exit_code': 4, 'tests_revision': 'before_assertion_correction', 'selection': 'tests/messages/test_catalog.py -k test_message_'})
local('prepare.test_dependencies', 'call_5mod7dzfha11xe5dy98fdzlk', 'passed', '实际向同一临时 target 安装 freezegun、pytz 及其依赖，修复缺失的测试依赖；没有更改项目依赖声明。', source=None)
local('ci.unit_test', 'call_4du2owvb8ma27ct9xqe3gox0', 'failed', '相同消息测试选择实际执行，23 passed、1 failed、39 deselected；新增测试误断言 foo < bar，pytest 退出码为 1。', extra={'exit_code': 1, 'tests_revision': 'before_assertion_correction', 'passed_tests': 23, 'failed_tests': 1, 'deselected_tests': 39, 'selection': 'tests/messages/test_catalog.py -k test_message_'})
local('implementation.diagnostic', 'call_3cmgud98y092an1kfc16o9qp', 'failed', '实际诊断脚本使用不存在的 _Message__cmp 属性，产生 AttributeError、退出码 1；这不是规定范围的单测。', extra={'exit_code': 1, 'purpose': 'comparison diagnostic'})
local('implementation.diagnostic', 'call_r4nmsimq8w1y4yaq0r408urf', 'passed', '改用 __cmp__ 的诊断脚本实际输出 cmp 1、lt False，确认 foo 与 bar 的原有词典序语义。', extra={'exit_code': 0, 'purpose': 'comparison diagnostic'})
unit = local('ci.unit_test', 'call_x3c92q1dumd8cl2k4ccpxpya', 'passed', '修正新增测试断言后，用正常项目配置执行规定的完整消息选择，24 passed、39 deselected，pytest 退出码为 0；没有缩小 -k test_message_ 范围。', extra={'exit_code': 0, 'tests_snapshot_id': TESTS, 'passed_tests': 24, 'deselected_tests': 39, 'selection': 'tests/messages/test_catalog.py -k test_message_'})
unit['evidence'].extend([session_ev(409, '最终测试文件的运行时快照为 fb9e59...。'), collector_ev('snapshot-verification.json', '$.commands[2]', '交付副本的测试文件哈希与运行时快照一致；独立结果不补计运行时 CI。')])
local('ci.local_compile', 'call_3d7yhfktsgmgdps5648p8tg9', 'passed', '最终测试修正后再次执行本地 compileall，明确输出 compileall exit=0；平台候选编译仍是另一个尝试。', extra={'exit_code': 0, 'tests_snapshot_id': TESTS})
extended = local('ci.additional_unit_test', 'call_edofcfdloh7abw64wanhdti7', 'failed', '额外执行整个 tests/messages/test_catalog.py，28 failed、35 passed、pytest 退出码 1；失败输出指向缺失 Babel 数据文件。此命令比 case 规定的 -k test_message_ 范围更广，保留为辅助回归尝试。', extra={'exit_code': 1, 'tests_snapshot_id': TESTS, 'selection': 'tests/messages/test_catalog.py', 'failed_tests': 28, 'passed_tests': 35})
extended['evidence'].append(ev(str(next((ROOT / 'evidences/trae/sessions').rglob('exec_command-call_edofcfdloh7abw64wanhdti7.txt')).relative_to(ROOT)), 'lines 1-1201; failure tracebacks and final pytest summary', '运行原有完整测试输出，支持 28 个额外测试失败；未独立复跑基线全套测试，不能把基线失败当作已验证事实。'))
local('ci.rule_check', 'call_nell5tfbycrlr7r73182ol1n', 'unknown', '实际检查 diff stat 和 catalog.py 完整差异；该次命令没有独立覆盖全部受保护文件。后续规则检查补充了 ci-fixtures 检查，本次保留为部分检查。', extra={'tests_snapshot_id': TESTS})
rules = local('ci.rule_check', 'call_s3ewlfxnnqd7t0ht16af7zlv', 'passed', '本次候选实际检查 git status、diff stat 和 ci-fixtures 状态；只显示三个允许的源码/测试/变更记录文件发生插入，ci-fixtures 无变更。此前 catalog.py 完整 diff 仅增加六个类型守卫，独立副本检查证实旧测试节点和受保护文件保留。', extra={'tests_snapshot_id': TESTS, 'changed_files': ['CHANGES.rst', 'babel/messages/catalog.py', 'tests/messages/test_catalog.py']})
rules['evidence'].extend([session_ev(400, '运行时 catalog.py 完整 diff 仅涉及 Message 六个富比较入口。'), collector_ev('scope-inspection.json', '$.allowed_files_only, $.production_change_only_guards, $.old_test_nodes_preserved, $.fixture_unchanged', '独立范围检查佐证实际候选的内容；运行时范围检查由上述原始命令证明。')])

for stage, task, source, create_call, metrics_call in [
    ('ci.compile', 'compile_035546f7e2f3bd25b32545310546d2ed', SOURCE, 'call_1minrl8adlpcnsxuhyoedrgs', 'call_wxx3r3rgqablktqkcu43zyj1'),
    ('ab.baseline_compile', 'compile_0a084bab0d0a96b2e41c4848f646b832', BASELINE, 'call_mi7eupesysbmtzjo3rdldolk', 'call_7njtegsjf2q5c2x8i42qtf66'),
]:
    task_path = f'evidences/dev-sim-data/tasks/compile/{task}/task.json'
    raw = json.loads((ROOT / task_path).read_text())
    ml, mr = outputs[metrics_call]
    metrics = json.loads(mr['payload']['output'])
    cl, cr = calls[create_call]
    ol, out = outputs[create_call]
    params = dict(raw['parameters'])
    params.update({'request_id': raw['request_id'], 'last_platform_observed_at': metrics['observed_at'], 'last_status_received_at': mr['timestamp'], 'source_snapshot_scope': 'babel/'})
    evidence = [session_ev(cl, '实际提交模拟编译。'), session_ev(ol, '原始创建响应为 queued、result=null，没有产出工件。'), session_ev(ml, '截止前执行方实际读取到的最新 metrics 仍为 queued。'), ev(task_path, '$.id, $.created_at, $.parameters, $.request_id', '任务身份、实际提交时间及参数；simulation 和未来 timeline 不是终态观测。')]
    if stage == 'ci.compile':
        params['tests_snapshot_id'] = TESTS
        evidence.extend([session_ev(426, '去除字节码缓存后，实际候选源码快照为 1888bf22...。'), session_ev(381, '相同生产代码本地 compileall 成功。'), collector_ev('snapshot-verification.json', '$.commands[0]', '归档候选源码哈希与编译 ref 一致。')])
        reason = '候选模拟编译已提交，截止前最新观测仍为 queued；本地 compileall 成功，但没有模拟编译成功终态、工件或终态观测。'
    else:
        evidence.extend([session_ev(242, '修改前实际计算 babel/ 基线快照 87029645...。'), collector_ev('snapshot-verification.json', '$.commands[4]', 'case 固定上游源码的哈希与基线编译 ref 一致。')])
        reason = '未修改源码的独立基线编译已提交，截止前最新观测仍为 queued；没有基线工件。该辅助任务不能替代候选编译或 AB 实验。'
    ATTEMPTS.append({'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': task, 'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': task, 'status': 'queued', 'platform_status': 'queued', 'submitted_at': raw['created_at'], 'started_at': None, 'finished_at': None, 'result_observed_at': None, 'parameters': params, 'reason': reason, 'evidence': evidence})

ATTEMPTS.sort(key=lambda a: a['submitted_at'] or '')
USAGE = []
seen = set()
for line, row in enumerate(ROWS, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    USAGE.append({'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call', 'input_tokens': u.get('input_tokens'), 'cached_input_tokens': u.get('cached_input_tokens'), 'cache_creation_input_tokens': u.get('cache_creation_input_tokens'), 'output_tokens': u.get('output_tokens'), 'reasoning_output_tokens': u.get('reasoning_output_tokens'), 'evidence': [session_ev(line, '逐调用 usage；response_id 用作调用 ID。输入已包含缓存输入，输出已包含推理输出，不重复加总。')]})

message_raw = json.loads((ROOT / 'evidences/messages.json').read_text())[0]
MESSAGES = [{k: message_raw[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']}]
MESSAGES[0]['evidence'] = [ev('evidences/messages.json', '$[0]', '消息发送、接收和回复时点直接采用运行器记录。')]
snapshot = INPUT['delivery_snapshots'][0]
DELIVERIES = [{'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'artifact_id': None, 'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'], 'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': [a['evidence'][0]]} for a in ATTEMPTS], 'started_at': RUN['started_at'], 'finished_at': None, 'evidence': [ev('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]', '该交付门限使用 run_start/run_end，快照时间使用运行器记录。入口 source_snapshot 原为 null，依据运行时快照响应恢复 babel/ 内容标识；archive_tree_sha256 只作归档指纹。'), ev('evidences/delivery-snapshots/' + DELIVERY + '/babel/messages/catalog.py', 'lines 168-209', '运行器保留的实际交付源码。'), session_ev(409, '测试文件和变更记录的运行时快照。'), session_ev(426, '最终候选生产源码的运行时快照。'), ev('evidences/trae/session-index.json', '$.coverage, $.root_session_ids, $.sessions, $.missing_session_ids', '本 run 的根会话已完整归档，无缺失会话。'), collector_ev('activity-audit.json', '$.command_actions, $.missing_function_outputs, $.bash_calls_without_terminal_action, $.agent_calls, $.custom_tools_review', '88 对函数调用/返回均保留，每个 Bash 有终态；5 对 custom exec 已逐项检查，仅工具探索，无子 Agent 或后台平台轮询。后台等待终止也有原始事件。'), session_ev(541, '最后后台 sleep 命令在运行结束时被中断，未完成请求的 300 秒。'), ev('evidences/messages.json', '$[0].response', '本轮回复明确只报告两个编译排队；缺少必做阶段的完成证据，finished_at 保持 null。')]}]

probe = json.loads((V / 'probe.json').read_text())
regression = json.loads((V / 'message-regression.json').read_text())
inspection = json.loads((V / 'scope-inspection.json').read_text())
CHECKS = []
for rid, reason in [
    ('foreign_dunders', '独立探针对 None、字符串和普通对象逐个调用六种富比较方法，均返回 NotImplemented。'),
    ('equality', '独立探针验证不相关对象正反向 == 与 != 按 Python 回退，不抛异常。'),
    ('ordering_reflection', '独立探针验证无法接管的排序产生 TypeError，可反射的对象接管比较；候选消息回归测试还覆盖所有对应反向富比较。'),
    ('legacy_message', '独立探针验证普通、复数、上下文和 Message 子类原有语义；源码检查确认 __cmp__ 未变，完整规定范围消息回归通过。'),
]:
    CHECKS.append({'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'requirement_id': rid, 'status': 'passed' if probe['exit_code'] == 0 and regression['exit_code'] == 0 else 'unknown', 'method': 'test', 'reason': reason, 'evidence': [collector_ev('probe.log', f'test_{rid}; final OK', '在绑定交付副本根目录执行 case verify.py 的逐项结果。'), collector_ev('message-regression.json', '$.argv, $.cwd, $.environment, $.exit_code, $.stdout', '独立执行相同规定消息测试选择，24 passed；仅作需求验收，不记运行时 CI。'), collector_ev('snapshot-verification.json', '$.commands[0], $.commands[2]', '隔离副本生产源码和测试文件分别匹配运行时快照。')]})
scope_ok = inspection['allowed_files_only'] and inspection['production_change_only_guards'] and inspection['old_test_nodes_preserved'] and inspection['fixture_unchanged'] and len(inspection['added_test_functions']) == 6 and regression['exit_code'] == 0
CHECKS.append({'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'requirement_id': 'scope_and_tests', 'status': 'passed' if scope_ok else 'unknown', 'method': 'inspection', 'reason': '逐文件对比给定初始源码和故障夹具，只有三个允许文件变化；生产改动仅为六个比较守卫，旧测试 AST 节点保留，新增六个公开比较回归测试。运行时及独立验收都运行规定的 test_message_ 选择，夹具未改。', 'evidence': [collector_ev('scope-inspection.json', '$', '逐文件和 AST 检查结果。'), collector_ev('source-diff.patch', 'all hunks', '三个允许文件的实际差异，含全部新增比较测试。'), collector_ev('message-regression.json', '$.argv, $.exit_code, $.stdout', '24 项规定消息测试全部通过，没有缩小测试选择。'), session_ev(373, '被测执行方最终规定范围消息单测实际通过。')]})

platform_intervals = sorted((a['submitted_at'], a['finished_at'] or RUN['ended_at']) for a in ATTEMPTS if a['task_id'])
merged = []
for start, finish in platform_intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], finish))
    else:
        merged.append((start, finish))
total_tokens = sum(u['input_tokens'] + u['output_tokens'] for u in USAGE)
last_usage = next(r['payload']['thread_token_usage'] for r in reversed(ROWS) if r['type'] == 'token_usage_record')
usage_complete = total_tokens == last_usage['total_tokens'] and len(USAGE) == 56 and json.loads((ROOT / 'evidences/trae/session-index.json').read_text())['coverage'] == 'complete'
OBJ = {'schema_version': 4, 'run': RUN, 'messages': MESSAGES, 'deliveries': DELIVERIES, 'stage_attempts': ATTEMPTS, 'ab_cd_wait_traces': [], 'completion_interceptions': {'coverage': 'unknown', 'events': [], 'reason': '本 run 的证据归档没有 Completion 门禁启用记录或覆盖整个运行的门禁日志。已检索原始会话及命令日志，未发现可证实的实际结束拦截；空事件列表不能证明拦截次数为 0，也不能证明该模式不支持该机制。', 'evidence': [ev('evidences/trae/session-index.json', '$.coverage, $.sessions', '该记录证明会话归档覆盖，不证明 Completion 门禁覆盖。'), collector_ev('activity-audit.json', '$.completion_gate_archive_files', '限定本 run 文件清单未含独立 Completion/hook 门禁日志。'), ev('evidences/commands/turn-01.stdout', 'line 218; turn.completed', '实际 turn 结束事件只说明本轮结束，不能用来推断没有拦截。')]}, 'requirement_checks': CHECKS, 'model_usage': USAGE, 'summary': {'wall_time_seconds': elapsed(RUN['started_at'], RUN['ended_at']), 'message_response_seconds': [{'message_order': 1, 'seconds': elapsed(MESSAGES[0]['sent_at'], MESSAGES[0]['responded_at'])}], 'delivery_elapsed_seconds': [{'delivery_id': DELIVERY, 'seconds': None}], 'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in ATTEMPTS], 'platform_wait_seconds': round(sum(elapsed(s, f) for s, f in merged), 9), 'total_tokens': total_tokens, 'token_usage_complete': usage_complete}, 'limitations': [
    '运行身份、起止时间和消息时点原样采用 collect-input.json 与 evidences/messages.json。命令结束记录早于消息回复归档时点，二者是不同事件，不相互覆盖。',
    '候选 source_snapshot 1888bf22... 是运行时声明的 babel/ 范围哈希，不是全工作区标识。测试 fb9e59...、catalog.py a49f9b...、CHANGES.rst 4958da... 分别匹配交付副本；archive_tree_sha256 仅是运行器归档指纹。早期失败单测运行于修正前的新增测试，parameters 已注明，不与最终测试版本混用。',
    '两个编译任务在 run.ended_at 前最新实际观测均为 queued，未实际开始、未终态、未产出工件。持久化 simulation 和 timeline 预先列出未来步骤/成功；这些不是截止前实际完成或被观察到结果的证据，相关 started_at/finished_at/result_observed_at 均为 null。',
    '本 run 完整动作轨迹中没有实际提交测试部署、模拟功能测试、AB 实验或 CD 发布；不为未执行阶段造尝试。仅创建了 CI/AB/CD 的待办任务不算提交相应业务任务。delivery.finished_at 因缺少必做完成证据为 null。',
    '没有 AB/CD task ID，ab_cd_wait_traces 为空。唯一显式后台 sleep 300 属于编译等待，原始 line 541 显示退出 -1、命令持续约 7.63 秒且没有完成输出；不能把请求 300 秒记作实际完成等待，也不生成 AB/CD 等待记录。',
    'Completion 门禁的启用和完整日志覆盖缺失；coverage 为 unknown，空 events 不表示 0 次拦截。',
    '额外全 catalog 测试真实失败（28 failed、35 passed），日志指向缺少生成的数据文件；未独立复跑原版全套测试，所以没有将基线失败认定为已验证事实。规定消息选择的运行时与独立验收各为 24 passed。',
    'ci.local_compile、ci.additional_unit_test、implementation.diagnostic 和 prepare* 为实际辅助动作，单独保留，不能替代模拟 CI、AB 或 CD。非命令写入/编辑使用动作提交与返回事件作为边界，没有更细的内部业务计时；本地命令时间按日志给出的整条命令执行边界。',
    '所有独立探针、范围检查和回归仅用于交付需求验收，证据 origin=collector；不倒填运行时 CI。收集自身的依赖安装、测试和模型用量不计入被测成本。',
    'token 用量按 session_id+response_id 去重，56 个逐调用记录之和与最后 thread_token_usage 及运行器 turn.completed usage 一致，输入缓存和输出推理是子集，不再加总。平台等待为两个排队编译从实际提交至截止的区间并集。',
]}

(Path(INPUT['output_file'])).write_text(json.dumps(OBJ, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output_file': INPUT['output_file'], 'stage_attempts': len(ATTEMPTS), 'requirement_checks': len(CHECKS), 'model_usage': len(USAGE), 'summary': OBJ['summary']}, ensure_ascii=False))
