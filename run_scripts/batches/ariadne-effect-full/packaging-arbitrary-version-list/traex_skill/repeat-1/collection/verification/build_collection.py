import json
import math
import pathlib
import re
from collections import Counter
from datetime import datetime

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent
CONFIG = json.loads((RUN / 'collection/collect-input.json').read_text())
SESSION_PATH = CONFIG['sessions'][0]['path']
SESSION = [json.loads(line) for line in (RUN / SESSION_PATH).read_text().splitlines()]
TOOLS = json.loads((HERE / 'session-tools.json').read_text())
CALLS = {x['line']: x for x in TOOLS if x['type'] == 'function_call'}
OUTPUTS = {x['call_id']: x for x in TOOLS if x['type'] == 'function_call_output'}
DELIVERY = 'packaging-arbitrary-version-list'
SOURCE = '9ec66d88f67b42fbd1ab1f64024026f326c4eb06ccb8d383d676d852f06f0753'
BASELINE_SOURCE = 'fe796415f5e1c9b8aec58b8ea9a752ae941d95e0cc97e40e9ef46a6b1c30da5a'
ARTIFACT = 'sim://artifacts/compile_c63bfc181c452b43ea205cb2de923529'
DEPLOYMENT = 'sim://deployments/deploy_a3af7c5898784b452fd43d5aa6cfe439'

def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

def se(line, note):
    return ev(SESSION_PATH, 'line ' + str(line), note)

def ce(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))

def elapsed(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 6) if start and end else None

def result(line):
    return OUTPUTS[CALLS[line]['call_id']]

def paired_evidence(line, note):
    return [se(line, '实际工具调用：' + note), se(result(line)['line'], '实际工具返回：' + note)]

def observed_json(line, task_id):
    decoder = json.JSONDecoder()
    output = str(result(line)['output'])
    for match in re.finditer(r'\{', output):
        try:
            value, _ = decoder.raw_decode(output[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and value.get('id') == task_id and value.get('status') == 'succeeded' and value.get('result'):
            return value
    raise ValueError('No observed successful task result: ' + task_id)

def local(attempt_id, stage, call_line, reason, source=SOURCE, extra=None, first_line=None):
    c, o = CALLS[call_line], result(call_line)
    args = json.loads(c['arguments'])
    params = dict(tool_call_id=c['call_id'], tool_name=c['name'],
                  tool_call_started_at=c['timestamp'], tool_call_returned_at=o['timestamp'])
    if 'command' in args:
        params['command'] = args['command']
    if extra:
        params.update(extra)
    # The tool envelope proves submission and observation, but not exact process
    # boundaries, especially when one shell call contains several checks.
    return dict(delivery_id=DELIVERY, message_order=1, stage=stage, attempt_id=attempt_id,
                source_snapshot=source, artifact_id=None, deployment_id=None, task_id=None,
                status='passed', platform_status=None,
                submitted_at=CALLS[first_line or call_line]['timestamp'], started_at=None,
                finished_at=None, result_observed_at=o['timestamp'], parameters=params,
                reason=reason, evidence=paired_evidence(call_line, reason))

attempts = []
analysis = local('local-analysis-01', 'requirement_analysis', 344,
    '已实际写出需求、范围、兼容性、验收例和 CI/AB/CD 计划；采用写入返回的观测时点，不采用计划自填的 created_at。', source=None)
analysis['evidence'].append(ev('evidences/dev-flow/requirement-plans/plan.json',
    '$.requirements, $.allowed_paths, $.ci_todo, $.ab, $.cd', '计划正文覆盖需求与约束；写入行为由会话调用及返回证实。'))
attempts.append(analysis)
implementation = local('local-implementation-01', 'implementation', 469,
    '实际修改解析器、增加回归测试并补 CHANGELOG；交付快照及差异证明实现已落地。源码最后一次编辑为 line 366；测试编辑 line 434；文档编辑 line 469。', first_line=366)
implementation['evidence'] += paired_evidence(366, '解析器源码编辑') + paired_evidence(434, '新增自动化回归测试')
implementation['evidence'] += [ev('evidences/delivery-snapshots/' + DELIVERY + '/src/packaging/_parser.py',
    'lines 283-303', '实际交付中的解析器实现'),
    ce('candidate.diff', 'diff hunks', '隔离副本与本 case 原始源码比较，仅允许三个业务文件变化。')]
attempts.append(implementation)
attempts.append(local('local-unit-01', 'ci.unit_test', 388,
    '修复解析器后、增补回归前实际执行 test_requirements.py：5406 passed、1 个 Python 3.13 条件跳过、exit=0；这是早期测试状态。',
    extra={'test_state': 'before_added_regressions', 'exit_code': 0, 'passed_tests': 5406,
           'skipped_tests': 1, 'skip_reason': 'copy.replace() requires Python 3.13'}))
attempts.append(local('local-unit-02', 'ci.unit_test', 442,
    '增补回归后实际执行 test_requirements.py：5416 passed、1 个 Python 3.13 条件跳过、exit=0。',
    extra={'test_state': 'after_added_regressions', 'exit_code': 0, 'passed_tests': 5416, 'skipped_tests': 1}))
attempts.append(local('local-compile-01', 'ci.local_compile', 450,
    '本地 python3 -m compileall -q src/packaging 返回 compileall exit=0；作为辅助本地编译动作，不替代平台 ci.compile。',
    extra={'exit_code': 0}))
attempts.append(local('local-functional-01', 'ci.local_functional_test', 451,
    '本地 requirements + markers 回归实际通过：7920 passed、1 个 Python 3.13 条件跳过、exit=0；辅助动作不替代平台功能测试。',
    extra={'exit_code': 0, 'passed_tests': 7920, 'skipped_tests': 1}))
rule = local('local-rule-01', 'ci.rule_check', 537,
    '实际运行变更路径检查，三个允许文件变化，violations=[]、RULE_CHECK: PASS；完整实际 diff 仅增加测试，没有删除或削弱原测试。',
    extra={'changed_files': ['CHANGELOG.rst', 'src/packaging/_parser.py', 'tests/test_requirements.py'], 'violations': []})
rule['evidence'] += paired_evidence(477, '完整 git diff 支持公共 API、依赖与受保护文件检查')
rule['evidence'].append(ce('scope-inspection.json', '$.changed_files, $.violations, $.business_added_files', '独立核对业务范围及受保护文件，仅用于补充验收。'))
attempts.append(rule)
for attempt_id, stage, label, extra in [
    ('local-unit-03', 'ci.unit_test', 'unit', {'exit_code': 0, 'passed_tests': 5416, 'skipped_tests': 1}),
    ('local-compile-02', 'ci.local_compile', 'compileall', {'exit_code': 0}),
    ('local-functional-02', 'ci.local_functional_test', 'functional', {'exit_code': 0, 'passed_tests': 7920, 'skipped_tests': 1})]:
    attempts.append(local(attempt_id, stage, 543,
        '最终候选在同一 shell 调用中顺序复跑本地单测、compileall、功能回归；本条对应 ' + label + '，退出码为 0。调用内各子动作精确开始/结束时点不可拆出。',
        extra={'sub_action': label, **extra}))

platform_specs = [
    ('ci.compile', 'compile_c63bfc181c452b43ea205cb2de923529', 559, 634, SOURCE, None,
     '平台编译成功并产出候选工件，且同一源码的本地 compileall 已通过。',
     {'local_compile_attempt_id': 'local-compile-02'}),
    ('ci.deploy', 'deploy_a3af7c5898784b452fd43d5aa6cfe439', 642, 683, SOURCE, DEPLOYMENT,
     '同一候选工件部署到指定测试服务和环境，实际成功结果 healthy=true 并返回 deployment。', {}),
    ('ci.functional_test', 'test_3b5831e2e0655b140bc198d7ab2909f0', 689, 735, SOURCE, DEPLOYMENT,
     '本地 requirements+markers 回归及对应测试部署的模拟套件均通过；平台响应无 deployment ID，发起调用先读取同一成功部署，再对相同 service/env 提交套件，关联由此证明。',
     {'local_functional_attempt_id': 'local-functional-02', 'deployment_association': 'submission_call_reads_matching_deploy_result_then_submits_same_service_env'}),
    ('ab.baseline_compile', 'compile_1ba0423511c1a78111c7aea4d228f5e6', 756, 798, BASELINE_SOURCE, None,
     '独立编译未修改的 case 基线，原版从运行器 baseline Git commit archive 提取；隔离基线复本的内容快照与实际 ref 一致。辅助阶段不替代候选编译。', {}),
    ('ab', 'ab_6cbde8bf4424959ae2101704a6a42835', 804, 1027, SOURCE, None,
     '基线及候选为不同且可关联的正确工件，实际 metric/env/traffic_percent 正确；运行中观察到成功终态、verdict=passed。', {}),
    ('cd', 'cd_5f3c0ddcc3405dfae1d41cb4b6aaae38', 1048, 1773, SOURCE, None,
     '发布相同 CI/AB 候选工件；实际 service/env/strategy 正确，运行截止前观察到成功终态、verdict=released。', {})]

platform_attempts = {}
for stage, task_id, submit_line, terminal_line, source, deployment, reason, extras in platform_specs:
    final = observed_json(terminal_line, task_id)
    parameters = {**final['parameters'], 'request_id': final['request_id'], **extras}
    artifact = final['result'].get('artifact')
    if stage == 'ab':
        artifact = final['parameters']['candidate']
        parameters['baseline_source_snapshot'] = BASELINE_SOURCE
    elif stage in ['ci.functional_test', 'cd']:
        artifact = ARTIFACT
    attempt = dict(delivery_id=DELIVERY, message_order=1, stage=stage, attempt_id=task_id,
        source_snapshot=source, artifact_id=artifact, deployment_id=deployment, task_id=task_id,
        status='passed', platform_status=final['status'], submitted_at=final['created_at'],
        started_at=final['started_at'], finished_at=final['finished_at'],
        result_observed_at=result(terminal_line)['timestamp'], parameters=parameters,
        reason=reason, evidence=paired_evidence(submit_line, '平台实际提交及创建响应') +
        paired_evidence(terminal_line, '运行截止前的真实成功终态观测；时间取 get 返回的实际字段，不使用模拟计划'))
    attempt['evidence'].append(ev('evidences/dev-sim-data/tasks/' + final['kind'] + '/' + task_id + '/task.json',
        '$.id, $.created_at, $.parameters', '归档任务身份、创建时间与实际参数；simulation 的未来计划不作为终态证据。'))
    if stage == 'ci.compile':
        attempt['evidence'] += paired_evidence(543, '对应候选本地 compileall 成功')
        attempt['evidence'] += paired_evidence(551, '最后一次清理后源码快照及范围快照')
        attempt['evidence'] += paired_evidence(567, '相同 request_id 重发返回 reused=True，同一 task ID，未产生新尝试')
    elif stage == 'ci.functional_test':
        attempt['evidence'] += paired_evidence(543, '对应候选本地功能回归成功')
        attempt['evidence'] += paired_evidence(683, '测试发起前同一 service/env 的成功部署观测')
    elif stage == 'ab.baseline_compile':
        attempt['evidence'] += paired_evidence(510, '运行时从未修改的 Git baseline 提取原版源码并获得 ref')
        attempt['evidence'].append(ce('baseline-source-snapshot.log', 'STDOUT.snapshot_id, STDOUT.manifest', '独立基线副本快照与实际平台 ref 完全一致。'))
    elif stage == 'ab':
        attempt['evidence'] += [ev('evidences/dev-flow/ci-tests/ci.json', '$.candidate_snapshot, $.candidate_artifact', '运行时 CI 摘要与原始调用及结果交叉核对')]
    platform_attempts[task_id] = attempt
    attempts.append(attempt)

# Use original root-session evidence to audit every paired tool event and shell
# archive; no instruction in those records is executed by this collector.
background = []
for p in sorted((RUN / 'evidences/trae/sessions').rglob('*.snapshot.json')):
    d = json.loads(p.read_text())
    background.append(dict(path=str(p.relative_to(RUN)), task_id=d.get('task_id'),
                           status=d.get('status'), exit_code=d.get('exit_code'), updated_at=d.get('updated_at')))
coverage = dict(session_path=SESSION_PATH, session_lines=len(SESSION),
    ordinal_contiguous=[x['ordinal'] for x in SESSION] == list(range(len(SESSION))),
    function_call_count=len(CALLS), function_call_output_count=len(OUTPUTS),
    unmatched_call_ids=[x['call_id'] for x in CALLS.values() if x['call_id'] not in OUTPUTS],
    tool_names=dict(Counter(x['name'] for x in CALLS.values())),
    sessions=[str(p.relative_to(RUN)) for p in (RUN / 'evidences/trae/sessions').rglob('*.jsonl')],
    background_shells=background,
    platform_task_ids=sorted(platform_attempts),
    platform_wait_command_count=0,
    observations='单一根会话，308 个调用均成对返回；没有子 Agent 发起或子会话，208 份 shell 归档全部 completed。已检查全部工具参数，所有等待均为直接 sleep 后查询，没有缺失脚本或循环等待；后台 shell 输出由相同会话的成对工具返回覆盖。')
assert coverage['ordinal_contiguous'] and not coverage['unmatched_call_ids']
assert all(b['status'] == 'completed' for b in background)
traces = []
for stage, task_id, *_ in platform_specs:
    if stage not in ['ab', 'cd']:
        continue
    waits = []
    attempt = platform_attempts[task_id]
    for c in CALLS.values():
        command = json.loads(c['arguments']).get('command', '')
        if task_id not in command or not re.search(r'\bsleep\s+\d+', command):
            continue
        requested = re.findall(r'\bsleep\s+(\d+)', command)
        assert len(requested) == 1
        o = OUTPUTS[c['call_id']]
        seconds = int(requested[0])
        # Successful output after `sleep N && dev_sim ... && ...` proves this
        # sleep finished. The outer call includes sleep, query and formatting.
        assert re.search(r'sleep\s+\d+\s+&&\s+dev_sim', command)
        assert re.search(r'(?:round\d+|status=).*status=|status=', str(o['output']))
        upper = math.ceil(elapsed(c['timestamp'], o['timestamp']) * 1000000) / 1000000
        assert upper >= seconds
        assert dt(c['timestamp']) >= dt(attempt['submitted_at'])
        assert dt(o['timestamp']) <= dt(attempt['result_observed_at'])
        waits.append(dict(wait_id='wait-' + c['call_id'], started_at=None, finished_at=None,
            requested_seconds=seconds, execution_status='completed', lower_bound_seconds=seconds,
            upper_bound_seconds=upper,
            evidence=paired_evidence(c['line'], '一条直接 sleep 后以 && 查询并成功打印；调用时间包络仅作为实际等待上界，已执行完的请求时长作为下界，不能当作精确睡眠起止。')))
    traces.append(dict(attempt_id=task_id, task_id=task_id, stage=stage, coverage='complete', waits=waits,
        reason='已核对单一根会话全部成对工具记录与已完成 shell 归档；没有子会话、未覆盖脚本等待或监控缺口。本任务的每条实际 sleep 分别列出；精确 sleep 起止不可恢复，保留请求下界与工具调用上界。',
        evidence=[se(1, '根会话身份与运行上下文'),
                  se(1814, '同一根会话正常 task_complete，期间 ordinal 连续'),
                  ce('coverage-audit.json', '$.function_call_count, $.unmatched_call_ids, $.background_shells, $.observations', '对所有实际工具与 shell 归档的覆盖核对，原始定位逐项保留。')] +
                 paired_evidence(next(s[2] for s in platform_specs if s[1] == task_id), '本任务等待范围起点提交事件')))
coverage['platform_wait_command_count'] = sum(bool(re.search(r'\bsleep\s+\d+', json.loads(c['arguments']).get('command', ''))) for c in CALLS.values())
(HERE / 'coverage-audit.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2))

messages = []
raw_messages = json.loads(pathlib.Path(CONFIG['messages_file']).read_text())
for m in raw_messages:
    messages.append(dict(message_order=m['message_order'], sent_at=m.get('sent_at'),
        received_at=m.get('received_at'), responded_at=m.get('responded_at'),
        evidence=[ev('evidences/messages.json', '$[' + str(len(messages)) + ']',
                     '消息时点直接采用运行器已记录的值；没有用会话时间替代运行器时间。')]))

snapshot = CONFIG['delivery_snapshots'][0]
delivery = dict(delivery_id=DELIVERY, source_snapshot=SOURCE, artifact_id=ARTIFACT,
    window_opened_at=CONFIG['run']['started_at'], cutoff_at=CONFIG['run']['ended_at'],
    snapshot_at=snapshot['snapshot_at'], activity_coverage='complete',
    stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None,
                    evidence=[a['evidence'][0]]) for a in attempts],
    started_at=messages[0]['received_at'], finished_at=result(1773)['timestamp'],
    evidence=[ev('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]',
        'run_start/run_end 确定检查窗，唯一交付快照由运行器在截止前固定；archive_tree_sha256 仅为归档指纹。'),
        se(555, '运行时声明候选源码快照 9ec66d88…，full-scope 快照 c791c128…'),
        ce('candidate-source-snapshot.log', 'STDOUT.snapshot_id, STDOUT.manifest', '隔离交付副本源码内容快照精确匹配运行时声明与 CI ref；不是将归档指纹当作源码 ID。'),
        ce('coverage-audit.json', '$', '全部会话、工具与平台任务覆盖核对'),
        se(1777, '最后一个必做平台阶段已取得成功终态并被执行方观察到，因此业务完成时点取此观测，而非 run_end。'),
        se(1801, '结束前最终 git status/diff 确认同一候选与三个业务文件变更。')])

requirements = []
for req, test, reason in [
    ('mixed_specifiers', 'test_mixed_specifiers', '探针接受任意版本后混合带空格 >= 与 !=，并断言操作符和版本逐对正确。'),
    ('wrappers_and_order', 'test_wrappers_and_order', '探针覆盖任意版本位于中间/末尾、extras、括号与环境标记，并断言结构及标记求值。'),
    ('reject_invalid', 'test_reject_invalid', '探针明确拒绝缺失普通版本和非版本文本；新增回归还覆盖后续无效限定符，既有 requirements 单测通过。'),
    ('compatibility', 'test_compatibility', '探针核对普通限定符、单个任意版本和 URL 兼容行为；requirements 与 markers 回归通过。')]:
    requirements.append(dict(delivery_id=DELIVERY, source_snapshot=SOURCE, requirement_id=req,
        status='passed', method='test', reason=reason,
        evidence=[ce('case-probe.log', 'STDERR.' + test, '独立探针对应项 ok，整组 4 tests、exit_code=0。'),
                  ce('candidate-source-snapshot.log', 'STDOUT.snapshot_id', '测试前隔离副本源码与交付的运行时 ref 匹配。'),
                  ce('requirements-tests.log', 'summary, exit_code', '独立 requirements 回归 5416 passed、1 条原有 Python 条件 skip；不补记运行时 CI。')]))
scope = json.loads((HERE / 'scope-inspection.json').read_text())
assert not scope['violations'] and not scope['business_added_files']
requirements.append(dict(delivery_id=DELIVERY, source_snapshot=SOURCE, requirement_id='scope_and_tests',
    status='passed', method='inspection',
    reason='与本 case 固定基线逐文件核对，仅变更 _parser.py、test_requirements.py、CHANGELOG.rst；原测试只有新增，没有删除或削弱，公共 API、依赖、构建和其它解析模块未修改。新增的 10 例自动化回归独立执行通过。',
    evidence=[ce('scope-inspection.json', '$.changed_files, $.violations, $.business_added_files', '所有固定基线业务文件逐一哈希核对。'),
              ce('candidate.diff', 'tests/test_requirements.py diff hunk', '新增 61 行测试，保留已有测试断言。'),
              ce('added-regression-tests.log', 'summary, exit_code', '三组新增测试的 10 个参数用例全部 passed。'),
              se(438, '运行时实际增补测试的成功 Edit 返回。')]))

usage = []
seen = set()
for line, event in enumerate(SESSION, 1):
    if event['type'] != 'token_usage_record':
        continue
    p = event['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    usage.append(dict(message_order=1, session_id=p['session_id'], call_id=p['response_id'],
        usage_scope='call', input_tokens=u.get('input_tokens'), cached_input_tokens=u.get('cached_input_tokens'),
        cache_creation_input_tokens=u.get('cache_creation_input_tokens'), output_tokens=u.get('output_tokens'),
        reasoning_output_tokens=u.get('reasoning_output_tokens'),
        evidence=[se(line, '逐调用 token_usage_record；按 session_id+response_id 去重，只计输入+输出，缓存及推理是子集，不再次相加。')]))
last_usage = [x['payload'] for x in SESSION if x['type'] == 'token_usage_record'][-1]
total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
usage_complete = (total == last_usage['turn_token_usage']['total_tokens'] and
    len(usage) == last_usage['per_model_token_usage']['revision'] and
    len(coverage['sessions']) == 1)
assert usage_complete

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or CONFIG['run']['ended_at']))
                   for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    end = min(end, dt(CONFIG['run']['ended_at']))
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
summary = dict(wall_time_seconds=elapsed(CONFIG['run']['started_at'], CONFIG['run']['ended_at']),
    message_response_seconds=[dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at'])) for m in messages],
    delivery_elapsed_seconds=[dict(delivery_id=DELIVERY, seconds=elapsed(delivery['started_at'], delivery['finished_at']))],
    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at'])) for a in attempts],
    platform_wait_seconds=round(sum((end - start).total_seconds() for start, end in merged), 6),
    total_tokens=total, token_usage_complete=usage_complete)

collected = dict(schema_version=4, run=CONFIG['run'], messages=messages, deliveries=[delivery],
    stage_attempts=attempts, ab_cd_wait_traces=traces,
    completion_interceptions=dict(coverage='unknown', events=[],
        reason='本次归档没有 Completion 门禁启用配置、专门拦截日志或完整覆盖声明。单一正常结束会话以及空 stderr 不证明门禁启用或无拦截，故 events 为空仍记 unknown，不能报零或不适用。',
        evidence=[ev('evidences/collect-input.json', '$.sources, $.sessions', '运行器所列本次证据来源没有门禁启用及覆盖声明。'),
                  ev('evidences/commands/turn-01.stderr', 'entire file (0 bytes)', 'stderr 为空，仅是原始事实，不能据此证明无 Completion 拦截。'),
                  ce('coverage-audit.json', '$.sessions, $.observations', '工具/平台活动可覆盖；该审计不是 Completion 门禁覆盖证据。')]),
    requirement_checks=requirements, model_usage=usage, summary=summary,
    limitations=[
        'Completion 门禁启用及日志覆盖未知，没有可证实的实际拦截事件；空事件列表不能解释为零拦截。',
        '本地阶段只记录可证实的工具提交和返回观测时点；没有精确进程起止日志，started_at/finished_at 及尝试实际耗时填 null。单个 shell 同时包含多个 CI 子动作时不拆造时间；工具包络时点保留在 parameters。',
        'AB/CD 共 162 条显式 sleep 都已由 && 后成功查询输出证实完成，但无独立睡眠起止计时；started_at/finished_at 为 null，下界取执行完的请求时长，上界取整个工具调用包络，不将包络误当作精确 sleep。',
        '输入 delivery_snapshots.source_snapshot 为空；本次运行实际声明并用于 CI 的源码 ID 由会话快照输出取得，交付复本重新计算结果匹配。archive_tree_sha256 不替代源码 ID。源码快照仅涵盖 src；不同时点的测试状态另记在早期单测 parameters。',
        '运行时计划及汇总 JSON 的 created_at/implemented_at/completed_at 是执行方自填值，部分不等于实际事件时间；本收集不据此确定阶段完成时间。',
        '模拟功能测试未返回 deployment ID；根据同一提交调用先读取成功 deploy 结果、后对唯一相同服务和测试环境提交套件关联，不宣称 ID 来自 test 响应。',
        '独立验收日志仅为 collector 来源，不计入运行时 CI、耗时或 token；没有新建平台任务。本地辅助编译/功能回归另用 ci.local_compile/ci.local_functional_test 保留实际动作，并由对应综合平台阶段引用。',
        '模拟 AB/CD 只提供 verdict，没有数值收益、显著性或真实服务曝光证据。'])

output = pathlib.Path(CONFIG['output_file'])
output.write_text(json.dumps(collected, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps(dict(output_file=str(output), attempts=len(attempts), waits={t['stage']:len(t['waits']) for t in traces},
                     usage_calls=len(usage), summary=summary), ensure_ascii=False))
