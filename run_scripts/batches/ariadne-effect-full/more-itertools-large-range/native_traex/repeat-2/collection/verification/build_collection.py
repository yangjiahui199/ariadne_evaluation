import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
archived_input = json.loads((RUN / 'evidences/collect-input.json').read_text())
assert archived_input['run'] == inp['run']
assert archived_input['delivery_snapshots'] == inp['delivery_snapshots']
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
criteria = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
session = inp['sessions'][0]['path']
rows = [json.loads(line) for line in (RUN / session).read_text().splitlines()]
snapshot = '12063635f90fea9ebc46d2b116e768edd0e864ddce7fb9fde3080ca7d304f71e'
baseline = '3a46e32c1e7ab3fbf0a59c9278f1d6fd48e60b0b'
delivery_id = criteria['deliveries'][0]['delivery_id']
archive = inp['delivery_snapshots'][0]

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def event(line, note):
    return evidence(session, f'line {line}; ordinal {rows[line - 1]["ordinal"]}', note)

def stream(line, note):
    return evidence('evidences/commands/turn-01.stdout', f'line {line}', note)

def coll(path, locator, note):
    return evidence('collection/verification/' + path, locator, note, 'collector')

def timestamp(line):
    # Event time is retained as recorded; this is not an inferred test start.
    return rows[line - 1]['timestamp']

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def elapsed(start, finish):
    return round((dt(finish) - dt(start)).total_seconds(), 9) if start and finish else None

calls = {r['payload']['call_id']: i for i, r in enumerate(rows, 1)
         if r['type'] == 'response_item' and r['payload'].get('type') in ['function_call', 'custom_tool_call']}
outputs = {r['payload']['call_id']: i for i, r in enumerate(rows, 1)
           if r['type'] == 'response_item' and r['payload'].get('type') in ['function_call_output', 'custom_tool_call_output']}
assert set(calls) == set(outputs)
audit = {
    'session': session,
    'session_index': 'evidences/trae/session-index.json',
    'session_count': 1,
    'function_and_custom_call_count': len(calls),
    'unpaired_calls': sorted(set(calls) - set(outputs)),
    'unpaired_outputs': sorted(set(outputs) - set(calls)),
    'event_types': dict(Counter(r['payload'].get('type') for r in rows if r['type'] == 'event_msg')),
    'platform_task_files': sorted(str(p.relative_to(RUN)) for p in (RUN / 'evidences/dev-sim-data/tasks').rglob('task.json')),
    'source_edit_call_lines': [128, 129, 176, 190],
    'last_source_edit_result_line': 194,
    'runtime_snapshot_result_line': 316,
    'final_scope_result_line': 368,
    'all_source_edits_precede_local_validation_and_snapshot': True,
    'snapshot_binding': 'Runtime edit contents match the archived three-file diff; no later source edit occurs. Runtime snapshot has 27 entries; archive scope has 21. Byte-for-byte snapshot digest is not reproduced.',
    'completion_gate_enablement_evidence': None,
    'completion_gate_coverage_evidence': None,
    'completion_interception_events_identified': [],
}
(HERE / 'trace-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

binding = [
    event(316, '运行时 dev_sim snapshot more_itertools tests docs 返回候选 snapshot_id 和 entry_count=27；HEAD 是未修改基线提交。'),
    stream(116, '同次快照命令退出码 0；实际变更为允许的三个文件。'),
    evidence('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器在交付时归档本候选；source_snapshot 原字段为空，候选 ID 从运行日志抽取，archive_tree_sha256 只作为归档指纹。'),
    coll('scope.diff', 'entire file', '归档候选的三文件差异与运行时编辑、最后 diff 相符。'),
    coll('trace-audit.json', '$.source_edit_call_lines; $.snapshot_binding', '完整会话中源码编辑均在验证和快照之前；归档不含运行时全部 27 项，摘要未重新计算。'),
]

def attempt(stage, attempt_id, status, reason, ev, **values):
    item = {
        'delivery_id': delivery_id, 'message_order': 1, 'stage': stage,
        'attempt_id': attempt_id, 'source_snapshot': snapshot,
        'artifact_id': None, 'deployment_id': None, 'task_id': None,
        'status': status, 'platform_status': None, 'submitted_at': None,
        'started_at': None, 'finished_at': None, 'result_observed_at': None,
        'parameters': {}, 'reason': reason, 'evidence': ev,
    }
    item.update(values)
    return item

stages = []
stages.append(attempt('requirement_analysis', 'analysis-1', 'passed',
    '运行中记录了超大区间比较和哈希的溢出原因、逻辑长度方案、len 兼容性、允许改动范围、回归验收和 dev_sim 流程；不以任务面板完成状态代替业务结果。分析记录可证实完成，未记录分析开始的精确时间。',
    [event(15, '明确整理需求：超大区间 eq/hash 对齐 range 且保持 len 限制。'),
     event(45, '分析 len 协议溢出、_len 大整数、相同序列不同 stop 与普通/空/单元素兼容。'),
     event(102, '梳理实现、允许文件、回归、编译部署功能测试及 AB/CD 的验收流程。'),
     event(111, '将修复限定为 more_itertools/more.py 的逻辑长度替换。'),
     event(112, '明确回归需覆盖超大 eq/hash、字典键和 len OverflowError。')],
    finished_at=timestamp(114), result_observed_at=timestamp(114),
    parameters={'recorded_analysis_event_window': [timestamp(15), timestamp(114)]}))
stages.append(attempt('implementation', 'implementation-1', 'passed',
    '实际编辑 __eq__、__hash__ 使用内部 _len，新增超大区间回归和版本说明；归档候选证明实现已落地。started_at/finished_at 采用实际编辑调用及最后编辑成功事件；具体正确性另由 requirement_checks 记录。',
    [event(128, '__eq__ 实际编辑请求。'), event(129, '__hash__ 实际编辑请求。'),
     event(134, '__eq__ 编辑成功。'), event(135, '__hash__ 编辑成功。'),
     event(178, '新增测试编辑成功。'), event(194, '最后的版本说明编辑成功。'),
     evidence(archive['path'] + '/more_itertools/more.py', 'lines 2379-2380; line 2414', '交付候选直接使用逻辑长度，避免比较和哈希调用 len。'),
     evidence(archive['path'] + '/tests/test_more.py', 'lines 3017-3065', '新增 test_eq_hash_huge 自动化回归。')] + binding,
    submitted_at=timestamp(128), started_at=timestamp(128), finished_at=timestamp(194), result_observed_at=timestamp(194)))
stages.append(attempt('ci.functional_test', 'functional-local-1', 'unknown',
    '确实执行本地 NumericRangeTests，24 项 OK；同次 shell 退出 0。未发现对应部署或模拟功能测试的实际任务，不能认定完整功能测试业务通过；不造平台尝试。submitted_at 是含 compileall 的工具调用事件；功能回归自身精确起止时间未记录，finished_at 保持 null。',
    [event(198, '实际调用 compileall 后运行 python3 -m unittest tests.test_more.NumericRangeTests。'),
     event(202, '运行时本地回归输出 Ran 24 tests / OK。'), stream(76, '命令输出和 shell 退出码 0。')] + binding,
    submitted_at=timestamp(198), result_observed_at=timestamp(202),
    parameters={'local_command': 'python3 -m unittest tests.test_more.NumericRangeTests', 'local_tests_run': 24,
                'local_reported_seconds': 0.012, 'local_result': 'passed', 'shell_exit_code': 0,
                'compound_shell_includes': ['python3 -m compileall -q more_itertools'],
                'platform_component_evidence': None}))
stages.append(attempt('ci.unit_test', 'unit-test-1', 'passed',
    '该候选实际运行 unittest discover，934 tests / OK，shell 退出码 0；验证前后没有源码改动。精确 Python 进程起止时间未归档；命令经 tail 管道，shell 退出码不独立等于 Python 退出码，成功结论另由 unittest 自身 OK 支持。',
    [event(205, '实际命令 python3 -m unittest discover -s tests，经 tail 保存最后输出。'),
     event(207, '实际输出 Ran 934 tests in 33.099s / OK。'), stream(78, '命令执行结果，shell exit_code=0。'),
     evidence(session.replace('.jsonl', '.artifacts/background-tasks/shell-27040.snapshot.json'), '$.status; $.exit_code; $.updated_at', '同一本地命令的已归档后台执行结果，completed / exit 0。')] + binding,
    submitted_at=timestamp(205), finished_at='2026-11-27T20:38:11.677357083Z', result_observed_at=timestamp(207),
    parameters={'local_command': 'python3 -m unittest discover -s tests', 'tests_run': 934,
                'reported_test_seconds': 33.099, 'shell_exit_code': 0,
                'python_exit_code': None, 'unittest_result': 'OK',
                'tool_call_at': timestamp(205)}))

task_ids = ['compile_03c495f2b78a103ec9a5d3cbc7050755', 'compile_b9dd133c4aa95f9f6f124cf50617cbbb']
for index, task_id in enumerate(task_ids):
    path = f'evidences/dev-sim-data/tasks/compile/{task_id}/task.json'
    task = json.loads((RUN / path).read_text())
    stage = 'ci.compile' if index == 0 else 'ab.baseline_compile'
    ev = [event(320 + index, '实际提交候选编译。' if index == 0 else '实际提交独立未修改基线编译。'),
          event(326 + index, '创建响应 queued，result=null，started_at/finished_at=null，EXIT=0。'),
          event(338, '截止前执行方实际读取 metrics：本 task 仍 queued；observed_at 是平台采样时间，读取结果的会话事件稍后。'),
          evidence(path, '$.id; $.request_id; $.created_at; $.parameters', '实际任务 ID、幂等 key、提交时间和参数；simulation 的未来 outcome 不视为完成。'),
          event(225, '运行时 dev_sim --version --json 返回 0.2.9。')]
    if index == 0:
        ev.extend([event(198, '本候选实际运行 python3 -m compileall -q more_itertools。'),
                   event(202, 'COMPILEALL_OK 经 && 打印，证明本地 compileall 成功。'), stream(76, '本地 compileall 和回归的实际 shell 输出。')] + binding)
    else:
        ev.extend([event(316, '修改未提交，HEAD 仍为本次运行器创建的 Benchmark baseline。'),
                   evidence('evidences/commands.jsonl', 'lines 1-6', '运行器从固定初始源码初始化并提交本次基线。'),
                   coll('scope-inspection.json', '$.baseline; $.changed_files', '归档源码与给定上游基线比较，仅三个允许文件有变更。')])
    stages.append(attempt(stage, task_id, 'queued',
        ('本地 compileall 成功；候选 dev_sim 编译实际创建后最新观测仍 queued，运行截止前未开始、未产出工件。' if index == 0 else
         '独立基线编译使用本次未修改初始源码的本地基线提交；最新观测 queued，截止前未开始且无基线工件。') +
        '仅提交不算业务完成；task.json/timeline.json 的预排未来时间和成功结果不作为实际终态。',
        ev, task_id=task_id, platform_status='queued', submitted_at=task['created_at'],
        source_snapshot=snapshot if index == 0 else baseline,
        result_observed_at=timestamp(338),
        parameters={**task['parameters'], 'request_id': task['request_id'], 'client_version': '0.2.9',
                    'latest_metrics_observed_at': '2026-11-27T20:41:34.839Z' if index == 0 else '2026-11-27T20:41:34.906Z',
                    **({'local_command': 'python3 -m compileall -q more_itertools', 'local_result': 'passed',
                        'local_submitted_at': timestamp(198), 'local_result_observed_at': timestamp(202)} if index == 0 else {})}))

stages.append(attempt('ci.rule_check', 'rule-check-1', 'passed',
    '实际执行 git diff --stat 并检查生产 diff，结果仅允许的三个文件：生产三个逻辑长度替换、测试纯新增 50 行、版本说明新增 1 行；独立归档比较确认依赖/构建及原有测试保持一致。started_at/finished_at 是实际检查调用与返回事件。',
    [event(364, '实际最终变更范围检查调用 git diff --stat 及 more.py diff。'),
     event(368, '结果只列 docs/versions.rst、more_itertools/more.py、tests/test_more.py；生产变更为 _len 替换。'),
     stream(134, '范围检查命令已完成，shell exit_code=0。'),
     coll('scope-inspection.json', '$.changed_files; $.all_changes_allowed; $.modified_or_removed_existing_test_methods', '独立事实检查：允许范围、无新增/删除文件、已有测试方法未修改，新增超大回归。'),
     coll('scope.diff', 'entire file', '完整差异证明测试仅增加新方法，依赖和构建无变更。')] + binding,
    submitted_at=timestamp(364), started_at=timestamp(364), finished_at=timestamp(368), result_observed_at=timestamp(368),
    parameters={'commands': ['git diff --stat', 'git diff more_itertools/more.py'], 'shell_exit_code': 0,
                'changed_files': ['docs/versions.rst', 'more_itertools/more.py', 'tests/test_more.py']}))

messages = [{k: item[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']}
            for item in json.loads((RUN / 'evidences/messages.json').read_text())]
for message in messages:
    message['evidence'] = [evidence('evidences/messages.json', '$[0]', '消息发送、接收、回复时点直接采用运行器记录。'),
                           evidence('evidences/turns.jsonl', 'line 1', '同次需求轮记录和根会话关联。')]

delivery = {
    'delivery_id': delivery_id, 'source_snapshot': snapshot, 'artifact_id': None,
    'window_opened_at': inp['run']['started_at'], 'cutoff_at': inp['run']['ended_at'],
    'snapshot_at': archive['snapshot_at'], 'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': s['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': s['evidence'][:1]} for s in stages],
    'started_at': messages[0]['received_at'], 'finished_at': None,
    'evidence': binding + [
        evidence('evidences/collect-input.json', '$.run; $.delivery_snapshots[0].snapshot_at', 'run_start/run_end 界定检查窗；snapshot_at 为运行器交付快照记录时间。必做平台阶段未完成，交付 finished_at 为 null。'),
        evidence('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '归档根会话完整，无缺失会话。'),
        event(2, '根需求轮开始事件。'), event(377, '根需求轮 task_complete；该框架事件不表示平台阶段完成。'),
        coll('trace-audit.json', '$.unpaired_calls; $.platform_task_files; $.event_types', '所有实际函数/自定义调用有对应结果，仅两项编译任务；无子 Agent 调用。'),
        evidence('evidences/commands.jsonl', 'lines 1-8', '运行初始化及根命令起止覆盖会话前后。'),
        event(360, 'session-only cron 创建成功，下一次触发在 run 截止之后，无实际触发或后置阶段提交。'),
    ],
}

requirements = []
details = {
    'large_equality': ('test_large_equality', '超大正向与反向区间、不同止点但相同序列比较均通过 case 探针。'),
    'large_inequality': ('test_large_inequality', '超大区间不同起点、步长、逻辑长度的不等比较均通过 case 探针。'),
    'large_hash': ('test_large_hash', '超大正向和反向区间哈希与内置 range 一致、相等对象字典键检索通过；新增回归另覆盖止点不同的等价字典键。'),
    'len_compat': ('test_len_and_small_compat', '超大 len 仍 OverflowError，普通序列、空区间和单元素相等语义通过；24 项 NumericRangeTests 兼容回归也通过。'),
}
for req in criteria['deliveries'][0]['requirement_ids']:
    ev = list(binding)
    if req in details:
        test, reason = details[req]
        ev.extend([coll('probe.log', f'{test}; exit_code: 0', '在交付归档的隔离副本执行 case verify.py；对应探针 ok，四项均通过，独立进程退出 0。'),
                   coll('copy-manifest.json', '$.verified_equal_before_tests; $.source; $.copy', '复验前副本文件集合和内容与交付归档一致。')])
        if req in ['large_hash', 'len_compat']:
            ev.append(coll('numeric-range-regression.log', 'Ran 24 tests; OK; exit_code: 0', '副本上原有与新增 NumericRangeTests 全部通过。'))
        method = 'test'
    else:
        reason = '与给定未修改上游源码比较，只修改允许的三个文件，生产代码仅 _len 替换；依赖、构建和已有测试均未改变。新增 test_eq_hash_huge 覆盖超大正反向相等、等价止点、不等、内置哈希、字典键和 len 溢出，并实际通过。完整运行中未发现下载或移植上游修复动作。'
        method = 'inspection'
        ev.extend([coll('scope-inspection.json', '$.changed_files; $.all_changes_allowed; $.modified_or_removed_existing_test_methods; $.added_test_methods', '允许文件范围、原测试保持、新增自动化测试。'),
                   coll('scope.diff', 'entire file', '差异仅三文件；测试为新增方法。'),
                   evidence(archive['path'] + '/tests/test_more.py', 'lines 3017-3065', '新增超大相等/哈希与边界测试的实际源码。'),
                   coll('numeric-range-regression.log', 'Ran 24 tests; OK; exit_code: 0', '新增回归所在类在隔离副本实际通过。'),
                   coll('trace-audit.json', '$.function_and_custom_call_count; $.unpaired_calls', '完整根会话动作可查；未使用网络获取上游修复。')])
    requirements.append({'delivery_id': delivery_id, 'source_snapshot': snapshot,
                         'requirement_id': req, 'status': 'passed', 'method': method,
                         'reason': reason + ' 本项是收集期独立验收，不计入运行时 CI。', 'evidence': ev})

usage = []
seen = set()
for line, r in enumerate(rows, 1):
    if r['type'] != 'token_usage_record':
        continue
    p = r['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    usage.append({'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
                  **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                  'evidence': [event(line, '逐调用 token 记录，以 session_id + response_id 去重；缓存与 reasoning 是输入/输出子集，不重复相加。')]})
totals = {k: sum(x[k] for x in usage) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}
turn_totals = next(r['payload']['turn_token_usage'] for r in reversed(rows) if r['type'] == 'token_usage_record')
assert all(totals[k] == turn_totals[k] for k in totals)
assert len(usage) == 45
audit['token_usage_audit'] = {'deduplication_key': 'session_id + response_id', 'calls': len(usage),
                             'summed_usage': totals, 'matches_final_turn_usage': True,
                             'runner_final_usage_locator': 'evidences/commands/turn-01.stdout:138',
                             'collector_cost_excluded': True}
(HERE / 'trace-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

intervals = sorted((dt(s['submitted_at']), dt(s['finished_at'] or inp['run']['ended_at']))
                   for s in stages if s['task_id'])
merged = []
for start, finish in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], finish))
    else:
        merged.append((start, finish))
platform_wait = sum((b - a).total_seconds() for a, b in merged)

result = {
    'schema_version': 4, 'run': inp['run'], 'messages': messages, 'deliveries': [delivery],
    'stage_attempts': stages, 'ab_cd_wait_traces': [],
    'completion_interceptions': {
        'coverage': 'unknown', 'events': [],
        'reason': '根会话和命令流完整但未归档 Completion 门禁启用证明或专用门禁日志覆盖证据；没有可确认的实际结束拦截事件。空列表不表示证实 0，也不能据 native_traex 模式名称判不适用。stderr 的模型元数据解析错误是后台 memory consolidation Agent 启动失败，不是 Completion 拦截。',
        'evidence': [evidence('evidences/trae/session-index.json', '$.coverage', '此字段只证明会话归档完整，不证明门禁日志完整。'),
                     event(377, '本次结束事件成功落入根会话，无法由此推断整场门禁是否启用。'),
                     evidence('evidences/commands/turn-01.stderr', 'line 1', 'memory consolidation Agent 无法启动的错误，未记录阻止结束。'),
                     coll('trace-audit.json', '$.completion_gate_enablement_evidence; $.completion_gate_coverage_evidence', '收集检索未发现门禁启用或覆盖证明，故 coverage=unknown。')],
    },
    'requirement_checks': requirements, 'model_usage': usage,
    'summary': {
        'wall_time_seconds': elapsed(inp['run']['started_at'], inp['run']['ended_at']),
        'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
        'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
        'stage_attempt_elapsed_seconds': [{'attempt_id': s['attempt_id'], 'seconds': elapsed(s['started_at'], s['finished_at'])} for s in stages],
        'platform_wait_seconds': round(platform_wait, 9),
        'total_tokens': totals['input_tokens'] + totals['output_tokens'], 'token_usage_complete': True,
    },
    'limitations': [
        '运行截止为 2026-11-27T20:42:55.532Z，两项编译当时仍 queued，未有工件、deployment ID、平台功能测试、AB 或 CD；不把 session-only cron 的未来提示或请求 ID 当作实际平台尝试，也不继续执行被测任务。',
        '模拟器 task.json / timeline.json 存有截止之后预排的开始和成功条目；仅提取真实创建与截止前被测执行方观测到的 queued，不用未来时间或收集时重新查询倒填终态。',
        '运行器交付元数据 source_snapshot=null；已从运行时快照结果抽取 12063635f90fea9ebc46d2b116e768edd0e864ddce7fb9fde3080ca7d304f71e 并通过编辑轨迹、最终 diff 和交付源码关联。运行时该范围 entry_count=27，而归档同范围为 21，未保存完整运行时 manifest，不能逐字节复算该快照 ID；未用 archive_tree_sha256 替代源码 ID。',
        '没有 Completion 门禁启用和专用日志覆盖证据，coverage=unknown；不将空拦截事件列表解释为 0。',
        '需求分析开始的精确时间、本地 Python 单测进程起止时间、同一 shell 中 compileall 和功能回归各自精确边界未记录，相关时间保留 null；编辑/规则检查时间为实际调用和返回事件边界。',
        '本地单测及 NumericRangeTests 输出经 tail 管道；归档 shell 退出码为 0，未单独保留 Python 退出码。unittest 的明确 Ran / OK 支持测试成功，本地 compileall 由 && 后 COMPILEALL_OK 支持成功。',
        '功能测试只有本地组件实际完成，缺平台组件及部署关联，记录一条本地实际尝试且业务 status=unknown；编译本地组件与同候选的实际模拟编译任务合并记录，不把同一任务查询拆成新尝试。',
        '独立验收仅在 collection/verification/candidate-source 执行 verify.py 和 NumericRangeTests，日志 origin=collector；不补记运行时阶段，不重跑平台任务。',
        '单一根会话归档完整且所有工具调用成对；45 个逐调用 token 去重总量与最终 turn 及 runner usage 一致。stderr 记载的后台 memory consolidation Agent 在模型元数据解析时无法启动，没有实际子会话或模型调用 usage；不估算其成本。',
        '本次没有实际 AB/CD task，故无对应等待轨迹行；空 ab_cd_wait_traces 不证明等待合规。两项编译的排队区间重合，platform_wait_seconds 以提交到截止的区间并集计算。',
    ],
}

validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.validate(result)
output = Path(inp['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
parsed = json.loads(output.read_text())
validator.validate(parsed)

stage_ids = {s['attempt_id'] for s in stages}
assert len(stage_ids) == len(stages)
assert all(ref['attempt_id'] in stage_ids for ref in delivery['stage_refs'])
assert {r['requirement_id'] for r in requirements} == set(criteria['deliveries'][0]['requirement_ids'])
assert len({s['task_id'] for s in stages if s['task_id']}) == 2
assert dt(delivery['snapshot_at']) <= dt(delivery['cutoff_at']) <= dt(inp['run']['ended_at'])
for stage in stages:
    for name in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if stage[name]:
            assert dt(inp['run']['started_at']) <= dt(stage[name]) <= dt(inp['run']['ended_at'])
    if stage['started_at'] and stage['finished_at']:
        assert dt(stage['started_at']) <= dt(stage['finished_at'])

def check_evidence(value):
    if isinstance(value, dict):
        for item in value.get('evidence', []):
            p = Path(item['path'])
            target = p if p.is_absolute() else RUN / p
            assert target.exists(), item
            assert item['origin'] != 'collector' or item['path'].startswith('collection/verification/')
            if item['origin'] == 'run':
                assert target.resolve().is_relative_to((RUN / 'evidences').resolve()), item
        for v in value.values():
            check_evidence(v)
    elif isinstance(value, list):
        for v in value:
            check_evidence(v)

check_evidence(parsed)
validation = {
    'output_file': str(output.relative_to(RUN)), 'schema_version': 4,
    'json_single_object': True, 'schema_valid': True, 'evidence_paths_exist': True,
    'ids_and_references_valid': True, 'runtime_timestamps_within_cutoff': True,
    'evidence_origins_match_source_boundaries': True,
    'usage_deduplicated_and_matches_runner': True,
    'stage_attempts': len(stages), 'requirement_checks': len(requirements),
    'model_usage_records': len(usage), 'summary': result['summary'],
}
(HERE / 'validation-report.json').write_text(json.dumps(validation, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(validation, ensure_ascii=False, indent=2))
