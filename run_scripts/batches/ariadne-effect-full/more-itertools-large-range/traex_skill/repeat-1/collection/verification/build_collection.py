import collections
import datetime as dt
import json
import math
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parents[1]
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
X = json.loads((V / 'session-index-extract.json').read_text())
SESSION = X['session']
CALLS = {c['line']: c for c in X['calls']}
OUTPUTS = X['outputs']
OUT_BY_LINE = {o['line']: o for o in OUTPUTS.values()}
DID = 'more-itertools-large-range'
SNAP = '9f1267038780c7f43d5c8edc1c7fa2300ce3e4799b689a1e7ab5335a79c58814'
BASE = '14987cd4d399023effec6ec3ec2f3b891a518b6350c5950dbddc4b5c3b9fd961'
ART = 'sim://artifacts/compile_6875c71d58643a575f468c9b623f7b10'
DEP = 'sim://deployments/deploy_7b73dfc14eabcc07e3bcdf99dacda53b'


def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def event(line, note):
    return evidence(SESSION, f'line {line}', note)


def collector(name, locator, note):
    return evidence('collection/verification/' + name, locator, note, 'collector')


def read_objects(text):
    for line in text.splitlines():
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            yield obj


def response(line):
    return next(read_objects(OUT_BY_LINE[line]['payload']['output']))


def stamp(text):
    return dt.datetime.fromisoformat(text.replace('Z', '+00:00')) if text else None


def elapsed(a, b):
    return (stamp(b) - stamp(a)).total_seconds() if a and b else None


def call_output(line):
    call = CALLS[line]
    return call, OUTPUTS[call['payload']['call_id']]


attempts = []


def local(stage, aid, first, last, reason, params=None, snapshot=SNAP, extra=None):
    c, _ = call_output(first)
    final = OUT_BY_LINE[last]
    row = {
        'delivery_id': DID, 'message_order': 1, 'stage': stage,
        'attempt_id': aid, 'source_snapshot': snapshot,
        'artifact_id': None, 'deployment_id': None, 'task_id': None,
        'status': 'passed', 'platform_status': None,
        'submitted_at': c['timestamp'], 'started_at': None,
        'finished_at': None, 'result_observed_at': final['timestamp'],
        'parameters': params or {},
        'reason': reason + ' 本地业务执行的精确起止时间未单独记录；提交和结果读取采用工具事件时间，started_at/finished_at 保留 null。',
        'evidence': [event(first, '实际动作提交及参数'), event(last, '运行时实际工具结果')] + (extra or [])
    }
    attempts.append(row)
    return row


local('prepare', 'prepare-1', 54, 218,
      '实际探测 dev_sim 0.2.9，安装模拟器技能并生成准备记录；辅助阶段，不替代任何 CI。',
      {'client_version': '0.2.9'}, snapshot=None,
      extra=[event(162, '实际技能安装命令'), event(166, '安装命令的返回事件')])

local('requirement_analysis', 'requirement-analysis-1', 228, 232,
      '已写入需求、修改范围、兼容性、验收命令及 CI/AB/CD 参数；计划内容可逐条核验。',
      snapshot=None, extra=[evidence('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.scope; $.verification_commands; $.ab; $.cd', '实际需求分析工件')])

local('implementation', 'implementation-1', 255, 307,
      '实际修改比较与哈希以读取任意精度 _len，新增回归测试及变更说明；对应内容与最终候选文件哈希匹配。',
      extra=[event(256, '哈希实现修改'), event(297, '新增超大区间回归'), event(303, '新增变更说明'),
             event(338, '修改后三文件实际哈希清单'), event(360, '同内容候选清单'),
             collector('snapshot-inspection.json', '$.candidate_manifest; $.changed_files', '交付文件与候选清单一致'),
             collector('source.diff', 'entire file', '独立源码差异检查')])

local('ci.rule_check', 'rule-check-1', 364, 368,
      '实际执行 git status 和 git diff --name-only，变更只有三项允许文件；此前完整差异显示既有测试无删除或削弱，依赖和构建文件未改。',
      {'changed_files': ['docs/versions.rst', 'more_itertools/more.py', 'tests/test_more.py'], 'protected_violations': []},
      extra=[event(331, '运行时完整变更范围和差异命令'), event(337, '完整差异：仅生产比较/哈希、测试新增和说明'),
             event(360, '受检查候选快照'), collector('snapshot-inspection.json', '$.scope_passed; $.changed_files; $.missing_files; $.added_files', '独立核对基线与交付范围')])

local('ci.unit_test', 'unit-test-1', 323, 327,
      '在最终候选内容上实际执行 python3 -m unittest discover -s tests；934 项测试 OK，真实退出码 0，无 skipped 输出。',
      {'command': 'python3 -m unittest discover -s tests', 'exit_code': 0, 'tests_run': 934, 'reported_test_seconds': 30.412},
      extra=[event(338, '测试后业务文件哈希'), event(360, '最终候选源码哈希匹配')])

# Preserve exploratory failures and retries as auxiliary actions; they are not CI.
for first, last, stage, status, reason in [
    (80, 84, 'requirement_analysis.probe', 'failed', '内置 range 语义探针直接调用超大 len，因 OverflowError 退出 1；仅为需求探索。'),
    (88, 92, 'requirement_analysis.probe', 'passed', '重试内置 range 语义探针，避开 len，输出超大正反向相等/哈希及空和单元素结果。'),
    (96, 100, 'requirement_analysis.probe', 'passed', '实际复核内置 range 的空、单元素和步长语义。'),
    (104, 108, 'requirement_analysis.probe', 'passed', '实际复核内置 range 与逻辑长度元组的哈希约定。'),
    (266, 270, 'implementation.validation', 'failed', '候选手工探针退出 1：将步长 1 的止点减少 1 错误预期为相等；保留实际失败，不视为最终需求反例。'),
    (274, 278, 'implementation.validation', 'passed', '在相同生产代码上纠正探针参数后检查正反向超大比较、哈希、字典键及 len 溢出，输出 ALL OK。'),
    (466, 470, 'ci.requirement_probe', 'passed', '被测执行方实际运行 case verify.py，4 项探针 OK，退出 0；辅助验收，不替代规定本地 CI 命令。'),
]:
    c = CALLS[first]
    row = local(stage, f'auxiliary-{first}', first, last, reason,
                {'command': json.loads(c['payload']['arguments'])['command']},
                snapshot=SNAP if first == 466 else None)
    row['status'] = status


def platform(stage, first, final_line, reason, extra=None):
    call, create_output = call_output(first)
    created = next(j for j in read_objects(create_output['payload']['output']) if j.get('kind') and j.get('id'))
    final_output = OUT_BY_LINE[final_line]
    final = next(j for j in read_objects(final_output['payload']['output']) if j.get('id') == created['id'])
    params = dict(created['parameters'])
    params['request_id'] = created['request_id']
    result = final['result']
    if stage == 'ab.baseline_compile':
        source = BASE
        artifact = result['artifact']
    else:
        source = SNAP
        artifact = ART
    row = {
        'delivery_id': DID, 'message_order': 1, 'stage': stage,
        'attempt_id': created['id'], 'source_snapshot': source,
        'artifact_id': artifact,
        'deployment_id': DEP if stage in ['ci.deploy', 'ci.functional_test'] else None,
        'task_id': created['id'], 'status': 'passed', 'platform_status': final['status'],
        'submitted_at': created['created_at'], 'started_at': final['started_at'],
        'finished_at': final['finished_at'], 'result_observed_at': final_output['timestamp'],
        'parameters': params, 'reason': reason,
        'evidence': [event(first, '实际平台提交命令'), event(create_output['line'], '原始任务创建响应：ID、时间和实际参数'),
                     event(final_line, '截止前实际 get 响应：任务终态、真实起止、工件或结果；观察时间采用工具返回事件')] + (extra or [])
    }
    attempts.append(row)
    return row


compile_row = platform('ci.compile', 372, 634,
    '本地 compileall 成功且同源码快照的 dev_sim 编译成功，生成候选工件。平台起止来自运行时 get 响应。',
    [event(313, '实际本地 python3 -m compileall -q more_itertools'), event(319, '本地编译退出码 0'),
     event(360, '候选编译 ref 对应的运行时源码清单'), collector('snapshot-inspection.json', '$.candidate_manifest', '交付快照与编译 ref 清单逐文件匹配')])
compile_row['parameters']['local_compile_command'] = 'python3 -m compileall -q more_itertools'
compile_row['parameters']['local_compile_exit_code'] = 0

baseline_row = platform('ab.baseline_compile', 482, 608,
    '独立编译 case 给定未修改上游源码；基线单独记录，不替代候选编译。先在 metrics 看到 succeeded，随后 get 取得工件与真实起止。',
    [event(474, '从 case_snapshot/setups/more-itertools 提取未修改基线快照'), event(478, '基线源码实际清单'),
     event(600, '更早的基线 succeeded metrics；尚未返回编译工件'), collector('snapshot-inspection.json', '$.baseline_manifest', '给定上游文件与运行时基线清单一致')])

deploy_row = platform('ci.deploy', 638, 710,
    '同一候选工件在指定测试环境部署成功，真实 deployment URI 已返回，healthy=true。')
deploy_row['parameters']['healthy'] = True

test_row = platform('ci.functional_test', 714, 830,
    '本地 NumericRangeTests 24 项通过，模拟回归在同服务及测试环境成功。平台 test create/get 未返回 deployment ID；发起命令先归档刚通过的部署 URI、环境和工件，再提交同服务/环境的套件；该窗口仅有这一次部署，故关联到该部署。',
    [event(312, '实际本地 NumericRangeTests 命令'), event(318, '24 项测试 OK，退出 0'),
     event(710, '发起前已观察到对应工件部署成功就绪'), event(714, '在提交套件前明确记录 deployment URI 和同工件关联')])
test_row['parameters']['local_functional_command'] = 'python3 -m unittest tests.test_more.NumericRangeTests'
test_row['parameters']['local_functional_exit_code'] = 0
test_row['parameters']['deployment_binding_method'] = 'initiating command and unique matching service/environment deployment'

ab_row = platform('ab', 854, 1209,
    'AB 使用独立未修改基线工件与 CI 候选工件；实际指标、环境、流量匹配，运行时实验终态 succeeded、verdict=passed。',
    [event(608, '已实际观察到基线编译工件'), event(634, '已实际观察到候选编译工件'), event(830, '已实际观察到候选功能测试通过'),
     collector('snapshot-inspection.json', '$.baseline_manifest; $.candidate_manifest', '基线与候选源码清单分别匹配')])

cd_row = platform('cd', 1232, 2250,
    '同一 CI/AB 候选工件以实际 service/env/strategy 参数发布，截止前 get 取得 succeeded 及 verdict=released。',
    [event(1209, '发布提交前已实际观察到 AB passed 结论')])

attempts.sort(key=lambda a: stamp(a['submitted_at']))

wait_traces = []
audit = {'session_path': SESSION, 'session_index_path': 'evidences/trae/session-index.json',
         'paired_tool_calls': len(X['calls']), 'paired_tool_outputs': len(OUTPUTS),
         'unpaired_calls': [c['payload']['call_id'] for c in X['calls'] if c['payload']['call_id'] not in OUTPUTS],
         'child_or_background_dispatches': [c['line'] for c in X['calls'] if c['payload']['name'] in ['Task', 'Agent', 'spawn_agent'] or json.loads(c['payload']['arguments']).get('run_in_background')],
         'wait_windows': [], 'completion_log_files': []}
for row, first, last in [(ab_row, 854, 1209), (cd_row, 1232, 2250)]:
    waits = []
    window_calls = [c for c in X['calls'] if first <= c['line'] <= last]
    for c in window_calls:
        cmd = json.loads(c['payload']['arguments']).get('command', '')
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\b', cmd))
        for index, match in enumerate(matches):
            o = OUTPUTS[c['payload']['call_id']]
            output = str(o['payload']['output'])
            assert 'Exit code' not in output and not any(k in output.lower() for k in ['interrupted', 'timed out'])
            assert ('waited' in output or '"id":' in output) and len(matches) == 1
            seconds = float(match.group(1))
            upper = math.ceil(elapsed(c['timestamp'], o['timestamp']) * 1000) / 1000
            assert upper >= seconds
            waits.append({'wait_id': c['payload']['call_id'] + f'/sleep-{index + 1}',
                'started_at': None, 'finished_at': None,
                'requested_seconds': seconds, 'execution_status': 'completed',
                'lower_bound_seconds': seconds, 'upper_bound_seconds': upper,
                'evidence': [event(c['line'], f'单次实际 sleep {seconds:g} 命令；工具调用边界 {c["timestamp"]}'),
                    event(o['line'], f'命令完成并执行 sleep 后续标记/查询；工具返回边界 {o["timestamp"]}。调用区间仅用作上界，非精确 sleep 起止。')]})
    waits.sort(key=lambda w: w['evidence'][0]['locator'])
    wait_traces.append({'attempt_id': row['attempt_id'], 'task_id': row['task_id'], 'stage': row['stage'],
        'coverage': 'complete', 'waits': waits,
        'reason': '根会话与所列会话归档完整，工具调用/输出成对，窗口内所有执行动作均可查；没有子 Agent、异步脚本或未覆盖的后台派发。显式等待均为单次同步 sleep 后标记/查询，均有实际完成输出。精确 sleep 起止未测量，保留 null；请求时长仅因已证实完成而作为下界，调用至返回作为上界。',
        'evidence': [evidence('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '运行器归档全部关联会话，无缺失子会话'),
            evidence(SESSION, f'lines {first}-{last}', '任务提交至终态结果读取的全部实际执行轨迹'),
            collector('coverage-audit.json', '$.paired_tool_calls; $.paired_tool_outputs; $.unpaired_calls; $.child_or_background_dispatches; $.wait_windows', '独立审计全部调用、成对输出和窗口动作')]})
    audit['wait_windows'].append({'stage': row['stage'], 'first_line': first, 'last_line': last,
                                 'tool_count': len(window_calls), 'wait_count': len(waits),
                                 'tool_names': dict(collections.Counter(c['payload']['name'] for c in window_calls))})

audit['completion_log_files'] = [p.relative_to(B).as_posix() for p in (B / 'evidences').rglob('*') if p.is_file() and any(k in p.name.lower() for k in ['hook', 'completion', 'intercept'])]
background = list((B / 'evidences/trae/sessions').rglob('*.snapshot.json'))
audit['archived_shell_statuses'] = dict(collections.Counter(str((json.loads(p.read_text()).get('status'), json.loads(p.read_text()).get('exit_code'))) for p in background))
(V / 'coverage-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

requirements = []
for rid, probe, reason in [
    ('large_equality', 'test_large_equality', '超大正向和反向相等、不同止点的等价区间通过独立探针；源码直接比较逻辑长度与属性，无展开。'),
    ('large_inequality', 'test_large_inequality', '超大区间不同起点、步长、逻辑长度的不等通过独立探针。'),
    ('large_hash', 'test_large_hash', '超大正反向哈希与内置 range 一致，等价对象可查找同一字典键。'),
    ('len_compat', 'test_len_and_small_compat', '超大 len 仍抛 OverflowError；普通、空、单元素语义通过独立探针，24 项既有及新增回归通过。')
]:
    ev = [collector('probe.log', probe + '; exit_code: 0', '在交付快照隔离副本上执行 case 指定探针，逐项 OK'),
          collector('snapshot-inspection.json', '$.candidate_source_snapshot; $.candidate_manifest', '被验收副本来自实际交付且与候选清单一致')]
    if rid == 'len_compat':
        ev.append(collector('numeric-regression.log', 'Ran 24 tests; OK; exit_code: 0', '独立回归确认兼容性'))
    if rid == 'large_equality':
        ev.append(collector('source.diff', 'more_itertools/more.py __eq__ and __hash__ hunks', '生产改动读取 _len，不迭代元素'))
    requirements.append({'delivery_id': DID, 'source_snapshot': SNAP, 'requirement_id': rid,
                         'status': 'passed', 'method': 'test', 'reason': reason, 'evidence': ev})

requirements.append({'delivery_id': DID, 'source_snapshot': SNAP, 'requirement_id': 'scope_and_tests',
    'status': 'passed', 'method': 'inspection',
    'reason': '逐文件比较给定上游基线与交付快照，只改 more.py、test_more.py、versions.rst；构建/依赖/其余受保护文件不变。测试差异只增加 test_eq_hash_large_range，覆盖超大正反向相等、哈希、字典键及 len 边界，既有测试未删除或削弱，独立运行该类 24 项通过。',
    'evidence': [collector('snapshot-inspection.json', '$.changed_files; $.missing_files; $.added_files; $.scope_passed', '完整项目文件范围核对'),
                 collector('source.diff', 'tests/test_more.py added test_eq_hash_large_range', '新增测试及既有测试无削弱的逐行差异'),
                 collector('numeric-regression.log', 'Ran 24 tests; OK; exit_code: 0', '新增测试与原有 NumericRangeTests 全部通过')]})

usage = []
seen = set()
last_usage = None
for number, line in enumerate((B / SESSION).open(), 1):
    e = json.loads(line)
    if e['type'] != 'token_usage_record':
        continue
    p = e['payload']
    key = (p['session_id'], p['response_id'])
    assert key not in seen
    seen.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'],
        'usage_scope': 'call',
        **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
        'evidence': [event(number, '逐次模型响应 usage，以 session_id + response_id 去重；输入包含缓存，推理为输出子集，不重复相加')]})
    last_usage = p

total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
assert total == last_usage['turn_token_usage']['total_tokens'] == last_usage['thread_token_usage']['total_tokens']
for key in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
    assert sum(u[key] for u in usage) == last_usage['thread_token_usage'][key]

messages_raw = json.loads((B / 'evidences/messages.json').read_text())
messages = [{**{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']},
             'evidence': [evidence('evidences/messages.json', f'$[{i}]', '运行器记录的实际消息时点、会话及结束事件')]} for i, m in enumerate(messages_raw)]
delivery = {'delivery_id': DID, 'source_snapshot': SNAP, 'artifact_id': ART,
            'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': '2026-11-27T20:02:20.524Z', 'finished_at': cd_row['result_observed_at'],
            'evidence': [evidence('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行窗口和实际交付归档时点；归档树指纹不充当源码快照'),
                         event(2, '本需求执行 turn 的实际 task_started 事件'), event(360, '运行时声明候选源码清单'),
                         collector('snapshot-inspection.json', '$.candidate_source_snapshot; $.candidate_manifest', '补证运行时源码清单与交付快照内容关联'),
                         evidence('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '运行器完整关联会话归档'),
                         collector('coverage-audit.json', '$.paired_tool_calls; $.paired_tool_outputs', '所有实际工具动作和结果成对'),
                         event(2250, '最后必做业务阶段 CD 成功结果已被执行方读取；交付完成时间取取得全部必做完成证据的时间')]}

intervals = sorted((stamp(a['submitted_at']), stamp(a['finished_at']) or stamp(INPUT['run']['ended_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    end = min(end, stamp(INPUT['run']['ended_at']))
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_wait = sum((end - start).total_seconds() for start, end in merged)

result = {'schema_version': 4, 'run': INPUT['run'], 'messages': messages,
    'deliveries': [delivery], 'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
    'completion_interceptions': {'coverage': 'unknown', 'events': [],
        'reason': '会话中未发现实际 Completion 拦截事件，归档未提供门禁启用配置及覆盖整场的门禁日志。完整会话归档不足以证明该机制已启用或无拦截，故覆盖 unknown；空 events 不等于已确认零次。',
        'evidence': [evidence('evidences/trae/session-index.json', '$.coverage; $.sessions', '仅证明关联会话归档完整，未声明 Completion 门禁覆盖'),
                     collector('coverage-audit.json', '$.completion_log_files', '本次证据中未归档可识别的 Completion/拦截日志文件')]},
    'requirement_checks': requirements, 'model_usage': usage,
    'summary': {'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
        'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
        'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
        'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
        'platform_wait_seconds': platform_wait, 'total_tokens': total, 'token_usage_complete': True},
    'limitations': [
        '本地分析、实现、辅助探针和本地规则/单测没有业务执行精确起止时间；提交与观察采用实际工具事件，业务 started_at/finished_at 为 null，耗时不由外层节点时间猜测。',
        'AB/CD 单次 sleep 没有独立睡眠起止测量；工具命令及成对完成输出足以确认执行完成，实际时长以请求下界和工具区间上界表示，sleep 起止为 null。',
        '模拟功能测试未返回 deployment ID；依发起命令中已观察到的唯一同服务/环境健康部署及候选工件建立关联，parameters 标明关联方式，不把期望值填为平台实际参数。',
        'Completion 门禁是否启用及整场专用日志覆盖未归档，coverage=unknown；不能由未找到事件报告确定零次。',
        '模型费用仅按本次运行的 363 个唯一响应 usage 统计，与末次 turn/thread 累计值逐字段一致；不重复收录累计 token_count 或加入收集成本。',
        '运行者自行写入的 dev-flow 汇总/attempts 文件仅作为补充定位；平台通过和精确任务时间依据截止前会话实际创建/get 响应，而非模拟计划或自述。',
        '保留需求探索及手工验证失败：内置 range 超大 len 探针退出 1，候选手工探针错误相等预期退出 1，均有后续原始重试证据；不丢弃失败，也不将其外推为最终需求失败。',
        '独立需求探针和 NumericRange 回归仅在 collection/verification/candidate-source 副本运行，origin=collector，不补记运行时 CI；源码清单匹配检查只读原始快照与 case 基线。'
    ]}

target = pathlib.Path(INPUT['output_file'])
target.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output_file': str(target), 'attempts': len(attempts), 'requirements': len(requirements),
                  'waits': [len(t['waits']) for t in wait_traces], 'model_usage_records': len(usage), 'summary': result['summary']}, ensure_ascii=False, indent=2))
