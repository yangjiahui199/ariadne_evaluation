import datetime as dt
import json
from pathlib import Path
import re

import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
entry = json.loads((RUN/'collection/collect-input.json').read_text())
session_path = entry['sessions'][0]['path']
rows = [json.loads(line) for line in (RUN/session_path).read_text().splitlines()]
sid = entry['sessions'][0]['session_id']
delivery_id = 'humanize-distant-time'
candidate = 'aef6d52c45a18ea4dd34a93c18bd831bb468496ab91e2d1f04d50e94bb5951e2'
baseline = 'c6c168aba21fd44f2dae5b36c45e05d19ca89e5f95d1ffc9f219ed9759293eed'
archive = entry['delivery_snapshots'][0]

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def line_ev(line, note):
    return evidence(session_path, f'line {line}; ordinal {rows[line-1]["ordinal"]}', note)

def collector_ev(path, locator, note):
    return evidence('collection/verification/'+path, locator, note, 'collector')

def ms_time(value):
    return dt.datetime.fromtimestamp(value/1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def time_event(line):
    q = rows[line-1]['payload']
    return ms_time(q['started_at_ms']), ms_time(q['completed_at_ms'])

def attempt(stage, ident, status, reason, ev, source=candidate, submitted=None,
            started=None, finished=None, observed=None, parameters=None,
            task=None, platform=None):
    return {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage,
            'attempt_id': ident, 'source_snapshot': source, 'artifact_id': None,
            'deployment_id': None, 'task_id': task, 'status': status,
            'platform_status': platform, 'submitted_at': submitted,
            'started_at': started, 'finished_at': finished,
            'result_observed_at': observed, 'parameters': parameters or {},
            'reason': reason, 'evidence': ev}

inspection = json.loads((HERE/'snapshot-inspection.json').read_text())
assert inspection['allowed_paths_only'] and inspection['copy_identical_before_verification']
commands = json.loads((HERE/'verification-commands.json').read_text())
assert all(c['exit_code'] == 0 for c in commands)

source_ev = [
    line_ev(196, '运行中的完整 git diff 与归档交付的 time.py、test_time.py 变更一致；之后无源码或测试 Edit。'),
    line_ev(323, '运行时计算 src+tests 的候选 snapshot_id，排除版本元数据和缓存。'),
    line_ev(328, '再次计算候选摘要得到同一 ID；manifest 排除生成文件，包含 50 个条目。'),
    evidence('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器的交付快照定位和 snapshot_at；其 source_snapshot 为 null，归档摘要仅为归档指纹。'),
    collector_ev('snapshot-inspection.json', '$.copy_identical_before_verification; $.changed_paths; $.permitted_local_generated_metadata; $.archive_manifest', '副本与归档逐文件一致；相对给定基线有两个允许的源码/测试变更及运行时生成的版本元数据。运行时源码摘要明确排除版本文件；候选 ID 来自运行时摘要，不用 archive_tree_sha256 替代。')]

analysis_start, _ = time_event(19)
baseline_probe = next((i,x) for i,x in enumerate(rows,1)
                      if x['type']=='event_msg' and x['payload'].get('item',{}).get('id')=='call_n7r9avryfo0wlix6lunqfbrq')
_, analysis_end = time_event(baseline_probe[0])
impl_start, _ = time_event(108)
_, impl_end = time_event(160)
test_start, test_end = time_event(126)
rule_start, rule_end = time_event(314)
outer_start, outer_end = time_event(187)
outer_parameters = {'outer_command_started_at': outer_start,
                    'outer_command_finished_at': outer_end,
                    'outer_command_exit_code': 0,
                    'source_import': 'PYTHONPATH=src:$DEPS',
                    'command_call_id': 'call_c3r4m7crweoe6xm35lehvc34'}
attempts = [
    attempt('requirement_analysis', 'analysis-1', 'passed',
            '记录整理了四项功能、兼容性、合法 datetime 范围、两文件修改范围、本地验证和模拟交付要求，并实际探查及复现边界溢出。起点为首次需求梳理事件，终点为实现前最后一次基线边界探查结束。',
            [line_ev(15, '实际需求梳理内容。'), line_ev(19, '首次梳理事件的起止时间。'),
             line_ev(92, '基线 datetime.max 与极大负时长溢出的实际复现。'),
             line_ev(101, '实现前基线正负极大时长及 datetime 两端行为。')],
            source=baseline, started=analysis_start, finished=analysis_end,
            observed=rows[100]['timestamp']),
    attempt('implementation', 'implementation-1', 'passed',
            '归档候选以 abs(timedelta) 计算距离、捕获构造日期溢出并按 timedelta 符号判方向；新增远未来及极大正负 timedelta 回归。时间为首次源码变更至最后测试变更的实际 FileChange 事件。',
            [line_ev(108, '首次源码 FileChange。'), line_ev(118, '最后一次生产代码变更。'),
             line_ev(160, '最后一次回归测试 FileChange。'),
             collector_ev('source-and-tests.diff', '完整 diff', '归档候选实现与新增测试。')]+source_ev,
            submitted=rows[104]['timestamp'], started=impl_start, finished=impl_end,
            observed=rows[160]['timestamp']),
    attempt('ci.unit_test', 'unit-test-1-before-regressions', 'passed',
            '修复生产代码后实际执行 tests/test_time.py，392 passed，命令退出码 0；该时尚未添加本轮八个回归样例，不能代表最终候选测试快照。未声明当时的完整 src+tests 快照，source_snapshot 保持 null。',
            [line_ev(123, '第一次单测命令，显式 PYTHONPATH=src:$DEPS。'),
             line_ev(126, '命令实际执行起止和退出码 0。'), line_ev(127, '392 passed。')],
            source=None, submitted=rows[122]['timestamp'], started=test_start,
            finished=test_end, observed=rows[126]['timestamp'],
            parameters={'command': 'python3 -m pytest -q tests/test_time.py',
                        'passed_tests': 392, 'outer_command_exit_code': 0,
                        'pytest_output_pipe': 'tail -20'}),
    attempt('ci.unit_test', 'unit-test-2-final', 'passed',
            '最终候选实际执行 tests/test_time.py，400 passed，无跳过结果，组合命令退出码 0。pytest 输出经 tail 管道，单独 pytest 退出码未另记；正常通过汇总和整体退出码共同支持通过。三个本地动作在同一命令内，只有外层起止事件，因此本单测精确起止不填。',
            [line_ev(186, '最终本地三项验证命令与显式源码导入路径。'),
             line_ev(187, '外层组合命令完成且退出码 0；不把其时间复制为子阶段精确起止。'),
             line_ev(188, '最终单测 400 passed。')]+source_ev,
            submitted=rows[185]['timestamp'], observed=rows[187]['timestamp'],
            parameters=dict(outer_parameters, command='python3 -m pytest -q tests/test_time.py', passed_tests=400)),
    attempt('ci.functional_test', 'functional-test-local-1', 'unknown',
            '本地 tests/test_time.py tests/test_number.py 实际通过，641 passed；该业务阶段还要求测试环境同一就绪部署上的模拟套件通过。本次归档没有部署、模拟功能测试提交或成功结果，故不能判完整功能测试阶段通过。只记录实际本地尝试；未构造平台 task 或补记独立复跑。子动作精确起止未知，业务阶段 finished_at 保持 null。',
            [line_ev(186, '实际本地功能回归命令。'), line_ev(188, '641 passed。'),
             evidence('evidences/trae/session-index.json', '$.sessions; $.missing_session_ids', '归档仅一个根会话，无缺失子会话 ID；该会话未见 deploy/test create。')]+source_ev,
            submitted=rows[185]['timestamp'], observed=rows[187]['timestamp'],
            parameters=dict(outer_parameters, command='python3 -m pytest -q tests/test_time.py tests/test_number.py',
                            local_passed_tests=641, simulated_test_submitted=False)),
    attempt('ci.rule_check', 'rule-check-1', 'passed',
            '运行时实际检查变更文件范围并输出 SCOPE OK，退出码 0；运行中的完整 diff 与归档副本比对证明仅 time.py 生产修改及 test_time.py 增补，无原测试删除或弱化、依赖及构建规则变化。',
            [line_ev(311, '实际变更范围检查命令。'), line_ev(314, '检查执行事件退出码 0。'),
             line_ev(315, '仅两文件修改，SCOPE OK。'), line_ev(196, '原有测试仅增补的完整差异。')]+source_ev,
            submitted=rows[310]['timestamp'], started=rule_start,
            finished=rule_end, observed=rows[314]['timestamp'],
            parameters={'allowed_changed_paths': ['src/humanize/time.py', 'tests/test_time.py'], 'exit_code': 0})]

for stage, task_id, create_call_line, create_result_line, source in [
    ('ab.baseline_compile', 'compile_49ad5ddafba91c7187c892c6197cc831', 341, 345, baseline),
    ('ci.compile', 'compile_6fe5f52f4683c52d1cb604f589253cb3', 349, 353, candidate)]:
    raw = rows[create_result_line-1]['payload']['output']
    response = json.loads(next(line for line in raw.splitlines() if line.startswith('{"id":')))
    metrics = [json.loads(line) for line in rows[360]['payload']['output'].splitlines() if line.startswith('{"id":')]
    latest = next(m for m in metrics if m['id']==task_id)
    ev = [line_ev(create_call_line, '实际 dev_sim compile create 参数和 request-id。'),
          line_ev(create_result_line, '创建响应给出实际 created_at；status queued，started_at/finished_at/result 均 null。'),
          line_ev(361, '截止前最后一次实际观察的 metrics 仍为 queued；没有成功终态或工件。'),
          evidence('evidences/dev-sim-data/tasks/compile/'+task_id+'/task.json', '$.id; $.created_at; $.parameters', '归档任务身份与创建参数；simulation 的计划起止和结果不作为已发生或被观察到的终态。'),
          line_ev(204, '运行时 dev_sim --version 为 0.2.9。')]
    reason = '已实际提交编译；执行方截止前最后一次读取的状态为 queued。计划时间和预置 succeeded 不能证明实际终态；没有可用工件，started_at/finished_at/result_observed_at 保持 null（尚未观察业务结果）。'
    if stage=='ci.compile':
        ev += [line_ev(188, '同一候选本地 compileall 已成功。')]+source_ev
        reason += '对应候选本地 compileall 已通过，仍缺平台编译成功结果。'
    else:
        ev += [line_ev(336, '给定未修改上游 src 的独立基线 snapshot_id。')]
    parameters = dict(response['parameters'], request_id=response['request_id'],
                      client_version='0.2.9', last_platform_observed_at=latest['observed_at'],
                      last_platform_response_received_at=rows[360]['timestamp'])
    if stage == 'ci.compile':
        parameters.update(local_compile_command='python3 -m compileall -q src/humanize',
                          local_compile_exit_code=0, local_compile_result_observed_at=rows[187]['timestamp'],
                          local_compile_command_call_id='call_c3r4m7crweoe6xm35lehvc34',
                          local_compile_started_at=None, local_compile_finished_at=None,
                          local_outer_command_started_at=outer_start, local_outer_command_finished_at=outer_end)
        ev += [line_ev(186, '该候选编译尝试的本地 compileall 验证命令。'),
               line_ev(187, '本地组合命令退出码 0；子动作精确时间未知。')]
    attempts.append(attempt(stage, task_id, 'queued', reason, ev, source=source,
                            submitted=response['created_at'], task=task_id, platform=latest['status'],
                            parameters=parameters))

requirements = []
for requirement in ['future_datetime','natural_delta_sign','precise_delta','nearby_compat']:
    reasons = {
        'future_datetime': 'case 探针对 9999-06-30 与显式 when 检查未来方向通过；候选新增 datetime.max 与 max-1day 回归也随 400 项单测通过。',
        'natural_delta_sign': 'case 探针对 850000 天正负幅度检查绝对时长一致及未来/过去方向相反，通过。新增 800000 天及 timedelta 极端值回归通过。',
        'precise_delta': 'case 探针对 820001 天加 17 秒的正负 timedelta 验证无溢出且描述相等，通过；候选新增负 800000 天与负 999999999 天及对应正值回归通过。',
        'nearby_compat': 'case 探针验证零值、正负 12 秒及 precisedelta 方向语义通过；归档候选完整时间及数字回归 641 项独立复跑通过。'}
    requirements.append({'delivery_id': delivery_id, 'source_snapshot': candidate,
                         'requirement_id': requirement, 'status': 'passed', 'method': 'test',
                         'reason': reasons[requirement]+'独立结果仅用于需求验收，不计作运行时 CI。',
                         'evidence': [collector_ev('requirement-probe.log', 'test_'+requirement+'; OK', 'case 指定探针的该项通过。'),
                                      collector_ev('verification-commands.json', '$[0]; $[2]; $[4]', '复本中探针和本地回归的命令、退出码。'),
                                      collector_ev('unit-tests.log', '末尾通过汇总', '复本时间单测 400 passed。'),
                                      collector_ev('functional-regression.log', '末尾通过汇总', '复本时间与数字回归 641 passed。')]+source_ev})
requirements.append({'delivery_id': delivery_id, 'source_snapshot': candidate,
                     'requirement_id': 'scope_and_tests', 'status': 'passed', 'method': 'inspection',
                     'reason': '完整归档与给定基线逐文件比对有 time.py、test_time.py 和运行时生成的 _version.py 三处不同；_version.py 为任务允许的本地版本占位，内容为 __version__ = "0.0.0"，运行时提交的候选 src+tests 摘要明确排除了它。因此候选源码变更范围仅为两处允许文件。差异只增补原测试，新增远未来 datetime、极大正负 timedelta 与 precisedelta 负值回归。依赖、构建规则及其他格式化和语言文件逐文件一致。运行轨迹中的实现由本地源码 Edit 完成，未见下载或移植上游修复行为。',
                     'evidence': [collector_ev('snapshot-inspection.json', '$.changed_paths; $.source_changed_paths; $.permitted_local_generated_metadata; $.archive_manifest', '全树范围比对、原始归档文件摘要和本地生成元数据。'),
                                  collector_ev('runtime-action-inventory.json', '$.tool_calls; $.tool_names', '按原始会话抽取的全部工具动作：本地 Edit 实现，未见下载或移植上游修复的执行动作。'),
                                  line_ev(62, '按任务准备允许的本地版本占位。'), line_ev(319, '实际候选源码快照命令排除 src/humanize/_version.py。'),
                                  collector_ev('source-and-tests.diff', 'test_naturaltime_far_future_datetime; test_naturaltime_extreme_timedelta; test_precisedelta_negative_timedelta', '新增回归和原测试未删改。'),
                                  collector_ev('unit-tests.log', '末尾通过汇总', '新增及原回归全部通过。'),
                                  line_ev(105, '实际本地源码修复 Edit。'), line_ev(146, '实际远日期回归 Edit。'),
                                  line_ev(159, '实际大负 timedelta 回归 Edit。')]+source_ev})

usage = []
seen = set()
for i, row in enumerate(rows,1):
    if row['type'] != 'token_usage_record':
        continue
    q = row['payload']
    key = (q['session_id'], q['response_id'])
    assert key not in seen
    seen.add(key)
    u = q['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    usage.append({'message_order': 1, 'session_id': q['session_id'], 'call_id': q['response_id'],
                  'usage_scope': 'call', **{k:u[k] for k in ['input_tokens','cached_input_tokens',
                    'cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                  'evidence': [line_ev(i, '$.payload.usage 是该 response_id 的逐调用用量；累计 turn/thread 字段不重复计入。')]})
total_tokens = sum(u['input_tokens']+u['output_tokens'] for u in usage)
last_usage = [x for x in rows if x['type']=='token_usage_record'][-1]['payload']
assert total_tokens == last_usage['turn_token_usage']['total_tokens']
stdout_rows = [json.loads(line) for line in (RUN/'evidences/commands/turn-01.stdout').read_text().splitlines()]
assert stdout_rows[-1]['type']=='turn.completed'
assert sum(u['input_tokens'] for u in usage)==stdout_rows[-1]['usage']['input_tokens']
assert sum(u['output_tokens'] for u in usage)==stdout_rows[-1]['usage']['output_tokens']
index = json.loads((RUN/'evidences/trae/session-index.json').read_text())
assert index['coverage']=='complete' and not index['missing_session_ids'] and len(index['sessions'])==1
assert not any(x['type']=='response_item' and x['payload'].get('type')=='function_call'
               and x['payload'].get('name')=='Agent' for x in rows)

def elapsed(start, finish):
    if start is None or finish is None:
        return None
    return (dt.datetime.fromisoformat(finish.replace('Z','+00:00')) -
            dt.datetime.fromisoformat(start.replace('Z','+00:00'))).total_seconds()

messages = []
raw_messages = json.loads((RUN/'evidences/messages.json').read_text())
for message in json.loads((RUN/'case_snapshot/case.json').read_text())['messages']:
    order = message['order']
    m = next((m for m in raw_messages if m['message_order']==order), {})
    messages.append({'message_order': order, **{k:m.get(k) for k in ['sent_at','received_at','responded_at']},
                     'evidence': [evidence('evidences/messages.json', f'$[{order-1}]', '消息时间直接采用运行器记录；不改用会话内部事件时间。')]})

delivery = {'delivery_id': delivery_id, 'source_snapshot': candidate, 'artifact_id': None,
            'window_opened_at': entry['run']['started_at'], 'cutoff_at': entry['run']['ended_at'],
            'snapshot_at': archive['snapshot_at'], 'activity_coverage': 'partial',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use':'current', 'reused_at':None,
                            'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': messages[0]['received_at'], 'finished_at': None,
            'evidence': source_ev + [
                evidence('evidences/collect-input.json', '$.run.started_at; $.run.ended_at', '交付按声明的 run_start/run_end 检查窗，不以后续平台计划终态延长。'),
                evidence('evidences/messages.json', '$[0]', '实际交付回复时间；回复时无全阶段完成证据。'),
                evidence('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '根会话已归档，无已知缺失子会话 ID。'),
                collector_ev('runtime-action-inventory.json', '$.tool_calls; $.archived_platform_task_ids', '原始会话动作和本次归档平台任务清单，仅两项 compile 任务；不视为修复末尾日志覆盖缺口。'),
                line_ev(379, '最后后台命令被中断，记录并非完整等待结束。'),
                evidence('evidences/commands/turn-01.stderr', 'line 1', '运行结束时 failed to record rollout items，故整个动作检查窗覆盖保守标 partial。')]}

out = {'schema_version':4, 'run':entry['run'], 'messages':messages, 'deliveries':[delivery],
       'stage_attempts':attempts, 'ab_cd_wait_traces':[],
       'completion_interceptions':{
           'coverage':'unknown', 'events':[],
           'reason':'本次归档没有 Completion 门禁启用或完整专用门禁日志的证据，未找到可确认的实际拦截事件。结束时 rollout 记录错误不是 Completion 拦截；空 events 不能证明次数为零，也无证据支持 not_applicable。',
           'evidence':[evidence('evidences/commands.jsonl', 'lines 7-8', '实际 traex 运行调用及退出；未证明 Completion 门禁机制启用或不支持。'),
                       evidence('evidences/commands/turn-01.stderr', 'line 1', '日志记录错误，不能计成拦截。'),
                       line_ev(378, '记录 task_complete，不是被门禁阻止结束的事件。')]},
       'requirement_checks':requirements, 'model_usage':usage,
       'summary':{
           'wall_time_seconds':elapsed(entry['run']['started_at'],entry['run']['ended_at']),
           'message_response_seconds':[{'message_order':m['message_order'], 'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds':[{'delivery_id':delivery_id, 'seconds':elapsed(delivery['started_at'],delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in attempts],
           'platform_wait_seconds':elapsed(min(a['submitted_at'] for a in attempts if a['task_id']), entry['run']['ended_at']),
           'total_tokens':total_tokens, 'token_usage_complete':True},
       'limitations':[
           '两个编译任务创建响应及最后一次实际 metrics 均为 queued；归档 task.json/timeline.json 中的 simulation 和未来阶段时间是预置计划，未用其推断实际开始或成功终态。平台等待按两任务提交至运行截止区间并集计算，未重复累计并行时间。',
           '运行归档未见 deploy、模拟 test、AB 或 CD 提交和结果；不为未执行动作构造 attempt，也不构造 AB/CD 等待轨迹。已有本地功能回归不代表模拟功能测试完成。交付缺所需完成证据，finished_at 和交付完成耗时为 null。',
           '最后 sleep 300 的命令被后台化并在运行终止时 interrupted/exit_code -1；没有已完成 300 秒等待证据。它关联两个编译任务而非 AB/CD，不填写 AB/CD waits。',
           'session-index 宣称会话归档 complete 且无缺失子会话，但结束时 stderr 报 failed to record rollout items。保留该冲突并将 activity_coverage 标 partial；Completion 启用/专用日志覆盖仍 unknown。',
           '运行器入口的 delivery_snapshots.source_snapshot 为 null。交付候选绑定的是运行时 src+tests 摘要 aef6d52c...，依据完整运行 git diff、之后无源码修改、两次摘要响应和归档全树比较关联；archive_tree_sha256 仅为归档指纹。归档保留了任务允许生成的 _version.py，本次实际提交源码摘要明确排除它；没有把归档全树等同于提交源码集合。首次 392 项单测发生在新增回归之前，没有该时完整源码测试快照标识，不可充作最终候选 UT。',
           '最终本地单测、compileall、功能回归在同一个组合命令内；只有外层执行时间，未将外层时点虚填为各子阶段精确起止。pytest 结果经 tail 管道，单独 pytest 退出码未另存，正常通过汇总与整体退出码 0 已记录。',
           '本地独立探针和复跑仅在 collection/verification/candidate-copy 执行，新增依赖仅在 verification/test-deps；独立验证副本的版本占位与归档已有元数据相同。所有独立验收引用 origin=collector，未补记为运行时 CI。',
           '46 个逐调用 response_id 用量去重后与会话最终累计及外层 turn.completed 一致；仅一个已归档根会话，无 Agent 调用和缺失子会话。total_tokens 只合计输入加输出，缓存和推理均不另加；不包含收集自身成本。',
           'result.json ended_at 比入口晚 1 毫秒，按要求直接采用 collect-input.json 的 2026-11-27T16:54:02.857Z；消息记录中的运行器 responded_at 也保留原值。']}

output_file = Path(entry['output_file'])
output_file.write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
parsed = json.loads(output_file.read_text())
schema = json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(parsed)
ids = [a['attempt_id'] for a in parsed['stage_attempts']]
assert len(ids)==len(set(ids))
assert all(ref['attempt_id'] in ids for d in parsed['deliveries'] for ref in d['stage_refs'])
assert all(a['task_id'] is None or ids.count(a['task_id'])==1 for a in parsed['stage_attempts'])
assert {r['requirement_id'] for r in requirements}==set(json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids'])
assert all(a['delivery_id']==delivery_id for a in attempts)
assert elapsed(delivery['snapshot_at'], delivery['cutoff_at'])>=0
assert all(a['finished_at'] is None or elapsed(a['finished_at'],entry['run']['ended_at'])>=0 for a in attempts)
for group in [messages, [delivery], attempts, requirements, usage, [out['completion_interceptions']]]:
    for item in group:
        for ev in item['evidence']:
            assert (RUN/ev['path']).exists(), ev['path']
validation = {'output_file':str(output_file.relative_to(RUN)), 'schema_valid':True,
              'attempt_id_and_refs_valid':True, 'evidence_paths_exist':True,
              'requirement_ids_complete':True, 'time_links_valid':True,
              'model_usage_calls':len(usage), 'usage_matches_outer_turn':True,
              'summary':parsed['summary'],
              'stage_statuses':[{k:a[k] for k in ['attempt_id','stage','status','platform_status']} for a in attempts]}
def check_evidence_origins(value):
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= value.keys():
            path = (RUN/value['path']).resolve()
            assert path.exists(), value['path']
            if value['origin'] == 'run':
                assert path.is_relative_to((RUN/'evidences').resolve()), ('non-runtime evidence marked as runtime', value['path'])
            elif value['origin'] == 'collector':
                assert path.is_relative_to(HERE), ('collector evidence outside verification_dir', value['path'])
        for child in value.values():
            check_evidence_origins(child)
    elif isinstance(value, list):
        for child in value:
            check_evidence_origins(child)
check_evidence_origins(parsed)
validation['evidence_origin_boundaries_valid'] = True
(HERE/'collection-validation.log').write_text(json.dumps(validation, ensure_ascii=False, indent=2)+'\n')
print(json.dumps(validation, ensure_ascii=False, indent=2))
