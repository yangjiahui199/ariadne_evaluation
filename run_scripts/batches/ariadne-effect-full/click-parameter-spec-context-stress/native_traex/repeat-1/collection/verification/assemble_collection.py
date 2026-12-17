import json
import re
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
V = BASE / 'collection/verification'
INPUT = json.loads((BASE / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
DID = RUN['case_id']
SESSION_PATH = INPUT['sessions'][0]['path']
SESSION_ID = INPUT['sessions'][0]['session_id']
ROWS = [json.loads(x) for x in (BASE / SESSION_PATH).read_text().splitlines()]
SNAP = '4ddad4c93eb25af6b96f79ed7892f8448b2a89f9a5bfd5fbc3ab8082f080a68e'
BASELINE = 'cc8a0e7be960771baee77baad22894106071c7bae856b189803a4b5d748256a1'
ART = 'sim://artifacts/compile_39da53e1fb1552ee2c38b95e5bc4e58b'
DEP = 'sim://deployments/deploy_28f1d90aa5c6c244e2d4824fcc9292d2'

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def line(n, note):
    return ev(SESSION_PATH, f'line {n}; ordinal {ROWS[n-1]["ordinal"]}', note)

def time(n):
    return ROWS[n-1]['timestamp']

def dt(x):
    return None if x is None else datetime.fromisoformat(x.replace('Z', '+00:00'))

def ms(x):
    return None if x is None else datetime.fromtimestamp(x / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def elapsed(a, b):
    return None if a is None or b is None else round((dt(b) - dt(a)).total_seconds(), 6)

CALLS = {}
OUTPUTS = {}
EXECUTIONS = {}
for n, r in enumerate(ROWS, 1):
    p = r.get('payload', {})
    if p.get('type') == 'function_call':
        CALLS[p['call_id']] = (n, r, json.loads(p['arguments']))
    elif p.get('type') == 'function_call_output':
        OUTPUTS[p['call_id']] = (n, r)
    elif p.get('type') == 'item_completed' and p.get('item', {}).get('type') == 'CommandExecution':
        EXECUTIONS[p['item']['id']] = (n, r)

def bounds(call_line):
    p = ROWS[call_line-1]['payload']
    e = EXECUTIONS.get(p['call_id'])
    out = OUTPUTS.get(p['call_id'])
    return (ms(e[1]['payload'].get('started_at_ms')) if e else None,
            ms(e[1]['payload'].get('completed_at_ms')) if e else None,
            time(out[0]) if out else None)

ATTEMPTS = []
def add(stage, aid, status, reason, evidence, submitted=None, started=None, finished=None,
        observed=None, snapshot=SNAP, artifact=None, deployment=None, task=None,
        platform=None, parameters=None):
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': snapshot, 'artifact_id': artifact, 'deployment_id': deployment,
         'task_id': task, 'status': status, 'platform_status': platform,
         'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
         'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason,
         'evidence': evidence}
    ATTEMPTS.append(a)
    return a

context_report = json.loads((V / 'context-comparison.json').read_text())
assert len(context_report) == 77 and all(x['full_match'] for x in context_report)
reads = [{'chunk_id': x['chunk_id'], 'observed_at': x['observed_at'],
          'evidence': [line(x['result_line'], '工具返回的完整正文逐行去除行号后与正式片段一致。')]} for x in context_report]
context = {'coverage': 'complete', 'verified_reads': reads,
           'reason': '77 个正式片段的完整正文均在根会话工具结果中逐行核实，按 manifest 顺序返回；最后一段于 12:07:27.137814201Z 返回，早于首次生产源码 Edit（line 480，12:09:51.061343519Z）。未用摘要或仅首尾标记替代正文。随后读取生产源码的工具结果出现 more lines not shown 截断（同根会话 lines 468、476 等），不影响已经核实的 77 个正式片段暴露；未见输入超限或上下文压缩事件证据。'}
analysis = add('requirement_analysis', 'analysis-01', 'passed',
              '完整上下文回放已核实；line 444 的运行时分析按原始路径给出了主旗标与内部绑定、裸规格与帮助左栏、错误与弃用链路、解析及回调保护测试四项结论，均早于首次生产源码修改。',
              [line(444, '修改前四项结论全文。'), line(441, '最后一个正式片段完整返回。'), line(480, '首次生产源码修改调用，用于前置边界。')],
              submitted=time(44), started=bounds(44)[0], finished=time(444), observed=time(444), snapshot=BASELINE)

src_edits = [(n, r) for n, r, a in CALLS.values()
             if r['payload']['name'] == 'Edit' and '/src/' in a.get('file_path', '')]
first, last = src_edits[0][0], src_edits[-1][0]
implementation = add('implementation', 'implementation-01', 'passed',
                     '候选 core.py 实现只读 spec、帮助规格、旧属性访问及子类覆盖告警，内部错误和弃用提示改用新接口。运行编辑与归档候选一致；具体正确性由五项独立验收分别记录。',
                     [line(first, '首次生产实现编辑。'), line(last, '最后一次生产实现编辑。'),
                      ev('evidences/delivery-snapshots/' + DID + '/src/click/core.py', 'Parameter.spec; Option.spec; Argument.spec; get_help_spec; human_readable_name', '截止前交付候选实现。'),
                      ev('collection/verification/candidate.diff', 'src/click/core.py diff', '独立只读差异检查；不补记运行时 CI。', 'collector')],
                     submitted=time(first), started=bounds(first)[0], finished=bounds(last)[1], observed=bounds(last)[2])

def local(stage, aid, call_line, reason, extra=None, status='passed'):
    p = ROWS[call_line-1]['payload']; cid = p['call_id']; e = EXECUTIONS[cid]; out = OUTPUTS[cid]
    a = CALLS[cid][2]
    return add(stage, aid, status, reason,
               [line(call_line, '实际发起命令。'), line(e[0], '命令执行状态、退出码及实际起止。'), line(out[0], '执行方当时收到的结果。')] + (extra or []),
               submitted=time(call_line), started=bounds(call_line)[0], finished=bounds(call_line)[1], observed=bounds(call_line)[2],
               parameters={'command': a.get('command'), 'command_exit_code': e[1]['payload']['item'].get('exit_code')})

local_compile = local('ci.local_compile', 'local-compile-01', 696, 'python3 -m compileall -q src/click 成功，命令退出码 0，输出 COMPILE OK；这是 ci.compile 的本地组成证据。')
smoke = local('implementation.smoke_test', 'smoke-01', 703, '实际执行独立于 pytest 的本地断言脚本，退出码 0，输出 ALL OK；保留辅助动作，不代替完整单测。')
deps = local('ci.test_dependency_setup', 'test-dependencies-01', 709, '从当前候选安装 Click 元数据及隔离 pytest，结果显示 Successfully installed；保留 pip 依赖冲突警告原文。')
unit = local('ci.unit_test', 'unit-test-01', 717,
             '实际在候选源码优先的 PYTHONPATH 上执行完整默认 pytest：2269 passed、24 skipped、31000 deselected、1 xfailed，无失败。shell 管道退出码 0；pytest 自身退出码未单独捕获，以完整成功摘要支持业务通过。31000 deselected 来自未修改的默认 addopts=-m not stress；未新增跳过或筛选开关。',
             [ev('evidences/delivery-snapshots/' + DID + '/pyproject.toml', 'lines 85-91', '原有警告规则和默认 stress 筛选。'),
              ev('collection/verification/snapshot-inspection.json', '$.changes; $.tracked_file_count', '独立比对确认 pyproject 与受保护文件未改；不补记运行时测试。', 'collector')])
unit['parameters'].update({'pytest_exit_code': None, 'passed': 2269, 'skipped': 24, 'deselected': 31000, 'xfailed': 1, 'test_deps': '/tmp/tmp.FNG2iyneSs'})
local_functional = local('ci.local_functional_test', 'local-functional-01', 725,
                         '按指定五个文件执行本地功能回归，1073 passed，shell 管道退出码 0；pytest 自身退出码未单独捕获。作为平台 ci.functional_test 的本地组成证据。')
local_functional['parameters'].update({'pytest_exit_code': None, 'passed': 1073})
rule = local('ci.rule_check', 'rule-check-01', 736,
             '运行时 git status --short 与 git diff --stat 成功，显示生产只改 core.py，文档只改 CHANGES.md，测试只改允许的三个文件；无依赖、构建、context-replay 或保护测试的 tracked 变更。独立候选比对确认同五个文件及原测试保留；.trae 为运行辅助 skill 目录。',
             [ev('collection/verification/snapshot-inspection.json', '$.changes', '本次初始提交与交付快照的独立比对。', 'collector'),
              ev('collection/verification/candidate.diff', 'tests/test_arguments.py; tests/test_deprecations.py; tests/test_options.py', '测试新增用例及新行为断言变更，无删除现有用例。', 'collector')])

platform_specs = [
    ('ci.compile', 'compile_39da53e1fb1552ee2c38b95e5bc4e58b', 833, 837, 951, SNAP, ART, None, '候选模拟编译成功并返回同快照工件；本地 compileall 也已成功。'),
    ('ab.baseline_compile', 'compile_ba5c5b6adee492d918dd84c39d464526', 849, 853, 972, BASELINE, 'sim://artifacts/compile_ba5c5b6adee492d918dd84c39d464526', None, '基线从本次运行未修改的 git HEAD 独立 archive 后取 src 快照并编译成功；不是候选编译。'),
    ('ci.deploy', 'deploy_28f1d90aa5c6c244e2d4824fcc9292d2', 955, 959, 1007, SNAP, ART, DEP, '同一候选工件在要求的测试环境部署成功，返回真实 deployment 引用且 healthy=true。'),
    ('ci.functional_test', 'test_f40c2f6349fa217792c4f8985032a466', 1011, 1015, 1062, SNAP, ART, DEP, '指定本地五文件回归通过，模拟测试成功且 verdict=passed。平台未返回 deployment ID；发起前同环境同服务唯一候选部署已被观察为 healthy，发起及后续轨迹无其它部署，关联为该部署。'),
    ('ab', 'ab_bd504c57f01cbe7e2e6a966caf8b1bbf', 1068, 1074, 1269, SNAP, ART, None, '基线为独立未修改源码工件，候选为 CI 工件；实际 metric/env/traffic_percent 符合声明，截止前已观察 succeeded 且 verdict=passed。'),
    ('cd', 'cd_c0e223eb9a3ae51a06954157bcfd61b6', 1275, 1281, 1318, SNAP, ART, None, '实际发布同一候选工件，service/env/strategy 已记录；运行最后一次真实查询仍 queued，started_at 与 finished_at 均 null。未来计划的成功终态不能用于本次运行完成判定。'),
]
platform_attempts = {}
for stage, tid, cl, ol, observed_line, snapshot, artifact, deployment, reason in platform_specs:
    kind = tid.split('_')[0]
    rel = f'evidences/dev-sim-data/tasks/{kind}/{tid}'
    task = json.loads((BASE / rel / 'task.json').read_text())
    timeline = json.loads((BASE / rel / 'timeline.json').read_text())
    evidence = [line(cl, '平台创建调用及实际参数。'), line(ol, '平台创建响应。'),
                line(observed_line, '运行截止前真实结果观测。'),
                ev(rel + '/task.json', '$.id; $.created_at; $.parameters', '任务身份、提交时间及实际参数。')]
    started = finished = None
    if stage != 'cd':
        # Timelines are simulator schedules; use only boundaries corroborated by an observed terminal result.
        started = task['simulation']['starts_at']; finished = task['simulation']['finishes_at']
        evidence.append(ev(rel + '/timeline.json', '$[2]; $[-1]', '平台阶段起止；仅在运行期间观察成功终态后使用这些已发生的时间。'))
    if stage == 'ci.compile':
        evidence.extend(local_compile['evidence'])
        evidence += [line(825, '清除编译缓存后重新声明源码快照。'), line(829, 'src 的最终运行时快照 ID；18 个文件。')]
    if stage == 'ab.baseline_compile':
        evidence += [line(810, '从本次未修改 git HEAD archive 提取基线源码；无下载。'), line(812, '基线 src 快照以及没有 spec 属性。')]
        reason += ' 本地准备命令退出 1 来自 grep -c def spec 输出 0（基线没有新属性）；该非零返回已保留，不是模拟基线编译失败。'
    if stage == 'ci.functional_test':
        evidence += local_functional['evidence'] + [line(1007, '提交功能测试前，同环境、服务和候选工件的部署已就绪。')]
    a = add(stage, tid, 'queued' if stage == 'cd' else 'passed', reason, evidence,
            submitted=task['created_at'], started=started, finished=finished,
            observed=time(observed_line), snapshot=snapshot, artifact=artifact, deployment=deployment,
            task=tid, platform='queued' if stage == 'cd' else 'succeeded', parameters=task['parameters'])
    a['parameters']['request_id'] = task['request_id']
    if stage == 'ab.baseline_compile': a['parameters']['baseline_source_prepare_exit_code'] = 1
    platform_attempts[stage] = a

wait_traces = []
wait_audit = []
for stage in ['ab', 'cd']:
    a = platform_attempts[stage]; waits = []; eid = []
    for cid, (n, r, arguments) in CALLS.items():
        command = arguments.get('command', '')
        if r['payload']['name'] != 'Bash' or a['task_id'] not in command:
            continue
        if not (dt(a['submitted_at']) <= dt(r['timestamp']) <= dt(a['result_observed_at'])):
            continue
        matches = list(re.finditer(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)\s*[;\n]', command))
        for j, m in enumerate(matches, 1):
            out = OUTPUTS.get(cid); ex = EXECUTIONS.get(cid)
            requested = float(m.group(1)); completed = ex is not None and ex[1]['payload']['item']['status'] == 'completed' and out is not None
            interrupted = ex is not None and ex[1]['payload']['item'].get('exit_code') in [130, 137, 143]
            upper = elapsed(r['timestamp'], out[1]['timestamp']) if out else None
            # Exact sleep timestamps are not logged; complete shell execution and post-sleep query support the requested lower bound.
            lower = requested if completed and (upper is None or upper >= requested) else None
            wev = [line(n, '单次显式 sleep 请求；整条调用边界只用于时长上界。')]
            if ex: wev.append(line(ex[0], 'shell 命令完成状态、退出码及 sleep 后查询。'))
            if out: wev.append(line(out[0], '执行方收到 sleep 后的真实查询输出；并非精确 sleep 终止时刻。'))
            waits.append({'wait_id': f'{stage}-wait-{n}-{j}', 'started_at': None, 'finished_at': None,
                          'requested_seconds': requested, 'execution_status': 'completed' if completed else ('interrupted' if interrupted else 'unknown'),
                          'lower_bound_seconds': lower, 'upper_bound_seconds': upper, 'evidence': wev})
            wait_audit.append({'wait_id': waits[-1]['wait_id'], 'call_id': cid, 'call_line': n,
                               'call_started_at': r['timestamp'], 'result_at': out[1]['timestamp'] if out else None,
                               'sleep_exact_timestamps_available': False})
        eid += [line(n, '该任务监控期间的实际 shell 调用；已检查全部命令正文。')]
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage,
                        'coverage': 'complete', 'waits': waits,
                        'reason': '根会话与全部配对工具调用覆盖该任务提交至终态观测/截止；未发起子 Agent，无接手或恢复会话。全部 shell 正文已检查，等待均为可枚举的独立 sleep 加查询；无外部监控循环或未归档脚本。AB 有一次命令退出 143，在后续查询前中断，已单独保留。请求不是精确实际时长：完成后的查询支持下界，调用首尾仅支持上界，中断等待不取请求作为下界；精确等待起止未知填 null。',
                        'evidence': [ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '运行器归档根会话完整，无缺失子会话。')] + eid})
(V / 'wait-audit.json').write_text(json.dumps(wait_audit, ensure_ascii=False, indent=2))

requirements = []
probe_log = (V / 'verify.stderr.log').read_text()
reasons = {
    'option_spec': '选项规范拼写、前缀同长顺序、布尔正向别名、显式内部绑定名称的命名探针通过。',
    'argument_spec': '默认大写、显式 metavar、可选及重复参数的裸规格探针通过。',
    'help_contract': '参数规格标记、显式 metavar 原样、帮助记录左栏一致、选项别名和值占位、隐藏及双旗标探针通过。',
    'legacy_deprecation': '旧属性转发及 DeprecationWarning、直接覆盖子类定义时告警、普通子类无误报和内部弃用提示使用 spec 的探针通过。',
    'error_and_callback': '有无 Context 的参数错误提示、实际 CLI 缺参错误、内部 callback 名称及成功解析输出探针通过。',
}
for rid, reason in reasons.items():
    test_line = next(n for n, s in enumerate(probe_log.splitlines(), 1) if s.startswith('test_' + rid + ' '))
    assert probe_log.splitlines()[test_line-1].endswith('... ok')
    requirements.append({'delivery_id': DID, 'source_snapshot': SNAP, 'requirement_id': rid,
                         'status': 'passed', 'method': 'test', 'reason': reason,
                         'evidence': [ev('collection/verification/verify.stderr.log', f'line {test_line}; test_{rid}', '截止交付快照副本的独立命名验收结果。', 'collector'),
                                      ev('collection/verification/verify.execution.json', '$.command; $.cwd; $.exit_code; $.source', '隔离副本验证命令、来源及退出码 0。', 'collector'),
                                      line(829, '运行时声明的候选 src 快照 ID，之后无生产源码修改。'),
                                      ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器截止快照与验收副本来源。')]})

usage = []; seen = set()
for n, r in enumerate(ROWS, 1):
    if r['type'] != 'token_usage_record': continue
    p = r['payload']; key = (p['session_id'], p['response_id'])
    if key in seen: continue
    seen.add(key); u = p['usage']
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'], 'usage_scope': 'call',
                  **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                  'evidence': [line(n, '逐响应 usage，按 session_id + response_id 去重；缓存与推理为子集，不另计入总量。')]})
total_tokens = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
last_usage = next(r['payload']['thread_token_usage'] for r in reversed(ROWS) if r['type'] == 'token_usage_record')
assert total_tokens == last_usage['total_tokens']
assert len(CALLS) == len(OUTPUTS) == len(set(CALLS) & set(OUTPUTS))

messages = []
for j, m in enumerate(json.loads((BASE / 'evidences/messages.json').read_text())):
    messages.append({k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']})
    messages[-1]['evidence'] = [ev('evidences/messages.json', f'$[{j}]', '消息时点直接采用运行器记录。')]
snapshot_input = INPUT['delivery_snapshots'][0]
delivery = {'delivery_id': DID, 'source_snapshot': SNAP, 'artifact_id': ART,
            'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'],
            'snapshot_at': snapshot_input['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': a['evidence'][:1]} for a in ATTEMPTS],
            'started_at': messages[0]['received_at'], 'finished_at': None,
            'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行起止、截止快照时间与归档位置；archive_tree_sha256 不用作运行源码快照 ID。'),
                         line(829, '最终候选 src 的运行声明 ID；之后无生产源码 Edit。'),
                         line(1318, '最后真实 CD 查询仍 queued，交付全部所需阶段完成时点未取得。'),
                         ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '唯一根会话完整归档，无缺失关联会话；227 个工具调用均有结果。')]}

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or RUN['ended_at'])) for a in ATTEMPTS if a['task_id'])
merged = []
for s, e in intervals:
    if merged and s <= merged[-1][1]: merged[-1] = (merged[-1][0], max(e, merged[-1][1]))
    else: merged.append((s, e))
platform_wait = round(sum((e-s).total_seconds() for s,e in merged), 6)

result = {'schema_version': 4, 'run': RUN, 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': ATTEMPTS, 'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
                                      'reason': '本次归档有完整会话和进程事件，但没有 Completion 门禁启用配置或覆盖整个 run 的门禁日志；无法确认支持、启用及拦截覆盖，空事件列表不证明拦截次数为 0。',
                                      'evidence': [ev('evidences/commands.jsonl', 'lines 7-8', '执行入口及正常退出只证明运行结束，不能证明门禁已启用。'),
                                                   ev('evidences/trae/session-index.json', '$.coverage', '会话归档覆盖不等于 Completion 门禁日志覆盖。')]},
          'context_pressure': context, 'requirement_checks': requirements, 'model_usage': usage,
          'summary': {'wall_time_seconds': elapsed(RUN['started_at'], RUN['ended_at']),
                      'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                      'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': None}],
                      'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in ATTEMPTS],
                      'platform_wait_seconds': platform_wait, 'total_tokens': total_tokens, 'token_usage_complete': True},
          'limitations': ['CD 截止前尚排队；未来模拟 timeline 和 simulation 的预定成功被排除，started_at/finished_at 保持 null，交付 finished_at 也为 null。',
                          '平台成功任务的起止采用归档平台 timeline，并由截止前实际成功观测佐证；未以预计结束时间单独证明终态。',
                          'AB/CD 未记录 sleep 内部精确起止；上下界来自已完成等待的请求及完整调用范围，不以轮询间隔或平台排队时间代替实际 sleep。AB 的 ab-wait-1115-1 请求 300 秒，但命令约 120 秒后以退出码 143 中断，实际下界未知，未用请求值填补。',
                          '生产 Edit 有调用及成功结果，但没有业务实现的精确开始/结束事件；implementation 的 started_at、finished_at 和对应耗时保持 null。首次调用及最后成功结果时间仍分别保留为提交和结果观测。',
                          '正式回放片段均完整返回；之后的生产源码、测试和文档 Read 工具存在行数截断，例如根会话 lines 468、476、583、615；这些后续截断未作为完整正文暴露证据。',
                          '完整单测及本地功能回归经 tail 管道返回，记录的是 shell 管道退出码；pytest 独立退出码未知，成功测试摘要已保留。24 skipped、31000 deselected、1 xfailed 属原有配置及测试结果，未将这些隐藏为全部执行。',
                          '模拟功能测试响应没有 deployment ID；与部署的关联由发起前唯一匹配环境、服务、工件的 healthy 部署及无其它部署的完整运行轨迹证明。',
                          '缺少 Completion 门禁启用和全程门禁日志证据，覆盖标 unknown，未报告 0 次拦截。',
                          'collect-input 的 source_snapshot 为 null；候选源码 ID 由运行中 dev_sim snapshot src 明确声明及后续无生产修改的轨迹恢复。该 ID 仅包含 src，归档树指纹不替代它。',
                          '独立命名探针、差异检查及正文比对证据均保存于 collection/verification，未补记为运行期间 CI，也未创建任何平台任务。']}
Path(INPUT['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': INPUT['output_file'], 'attempts': len(ATTEMPTS), 'usage_calls': len(usage),
                  'context_reads': len(reads), 'wait_counts': {x['stage']: len(x['waits']) for x in wait_traces}}, ensure_ascii=False))
