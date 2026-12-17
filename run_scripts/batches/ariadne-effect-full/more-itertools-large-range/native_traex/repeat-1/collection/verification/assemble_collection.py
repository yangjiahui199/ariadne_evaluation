import json
import re
from pathlib import Path
from datetime import datetime, timedelta
import hashlib
import subprocess

HERE = Path(__file__).resolve().parent
BASE = HERE.parent.parent
inp = json.loads((BASE / 'collection/collect-input.json').read_text())
RUN = inp['run']
DID = 'more-itertools-large-range'
SNAP = '953ef9775dbf08f446be1b10a483254ca948f0341f4f77f98ef97205920f2b5d'
BASE_REF = 'daa899a1c51639c5aee1b7bbf7b1d70fc3ad0585'
SESSION_PATH = inp['sessions'][0]['path']
SESSION_ID = inp['sessions'][0]['session_id']
rows = [json.loads(line) for line in (BASE / SESSION_PATH).read_text().splitlines()]
tools = json.loads((HERE / 'session-tools.json').read_text())
calls = {t['call_id']: t for t in tools if t['type'] == 'function_call'}
outputs = {t['call_id']: t for t in tools if t['type'] == 'function_call_output'}
byline = {t['line']: t for t in tools}
stdout = [json.loads(line) for line in (BASE / 'evidences/commands/turn-01.stdout').read_text().splitlines()]

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def sev(line, note):
    return ev(SESSION_PATH, 'line ' + str(line), note)

def cev(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

scope = json.loads((HERE / 'scope-inspection.json').read_text())
assert scope['allowed_scope'] and all(scope['replayed_edits_match_archive'].values())
verification = json.loads((HERE / 'verification-results.json').read_text())
assert all(v['exit_code'] == 0 for v in verification)

# Inspect the original run's Git baseline without updating its index or workspace.
baseline_paths = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', BASE_REF],
                                       cwd=inp['workspace'], text=True).splitlines()
baseline_match = {}
for name in baseline_paths:
    content = subprocess.check_output(['git', 'show', BASE_REF + ':' + name], cwd=inp['workspace'])
    baseline_match[name] = hashlib.sha256(content).hexdigest() == scope['baseline_manifest'].get(name)
assert all(baseline_match.values())
(HERE / 'baseline-inspection.json').write_text(json.dumps({
    'run_baseline_commit': BASE_REF,
    'tracked_paths_match_case_setup': baseline_match,
    'same_tracked_path_set': set(baseline_paths) == set(scope['baseline_manifest']),
    'source': 'read-only git ls-tree and git show on this run workspace'}, indent=2) + '\n')

# Structured response decoding is inspection only; no archived command is executed.
observations = {}
decoder = json.JSONDecoder()
for t in outputs.values():
    text = t['output'].lstrip()
    while text.startswith('{'):
        try:
            obj, n = decoder.raw_decode(text)
        except json.JSONDecodeError:
            break
        text = text[n:].lstrip()
        if isinstance(obj, dict) and obj.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and obj.get('id'):
            observations.setdefault(obj['id'], []).append((t, obj))

stages = []
def local(stage, aid, first_line, final_line, reason, evidence, parameters=None, snapshot=SNAP):
    first, final = rows[first_line - 1], rows[final_line - 1]
    stages.append({'delivery_id': DID, 'message_order': 1, 'stage': stage,
                   'attempt_id': aid, 'source_snapshot': snapshot,
                   'artifact_id': None, 'deployment_id': None, 'task_id': None,
                   'status': 'passed', 'platform_status': None,
                   'submitted_at': first['timestamp'], 'started_at': first['timestamp'],
                   'finished_at': final['timestamp'], 'result_observed_at': final['timestamp'],
                   'parameters': parameters or {}, 'reason': reason, 'evidence': evidence})

local('requirement_analysis', 'analysis-01', 15, 111,
      '记录分析了超大区间比较/哈希溢出的原因、保留 len 协议、普通/空/单元素兼容性和范围限制，并用实际 Python 探查验证语义。时间是可见分析事件的边界。',
      [sev(15, '初始需求理解'), sev(39, '定位 len 溢出原因'), sev(55, '验证相等性算法和兼容性'),
       sev(111, '列出实现范围与边界行为'), sev(56, '实际验证空和单元素语义'), sev(59, '探查返回结果')],
      {'diagnostic_failed_call_id': 'call_fn8cl8xti31u7cjybc19qiau',
       'diagnostic_failed_output_line': 44,
       'diagnostic_reason': '探查脚本调用超大内置 range 的 len，实际 OverflowError，退出 1；后续探查修正。'}, None)

local('implementation', 'implementation-01', 112, 195,
      '生产 __eq__/__hash__ 使用任意精度 _len；新增超大区间回归和文档。完整候选由五次成功编辑形成。一次文档编辑因未先 Read 被工具拒绝，随后读取并重试成功；该开发阶段完成不由 TaskUpdate 自述判定。',
      [sev(112, '比较逻辑编辑'), sev(119, '哈希逻辑编辑'), sev(156, '新增测试'),
       sev(185, '文档编辑被拒绝的原始结果'), sev(195, '文档重试成功'),
       cev('source-diff.patch', 'entire diff', '候选改动可检查'),
       cev('scope-inspection.json', '$.replayed_edits_match_archive', '成功编辑逐项重建，与交付快照一致')],
      {'failed_edit_call_id': 'call_4ozkwec70gpbl79gn6nuu79y',
       'successful_retry_call_id': 'call_rd1ff1q5m8cgarbj6q5bifrn'})

local('ci.unit_test', 'unit-test-01', 199, 203,
      '本次候选实际执行 unittest discover -s tests，输出 Ran 935 tests / OK；运行器记录整个管道退出码 0。没有跳过测试的输出；候选测试改动均为新增。',
      [sev(199, '运行时单测命令'), sev(203, '935 tests / OK'),
       ev('evidences/commands/turn-01.stdout', 'line 74; item_44', '命令完成，exit_code=0'),
       cev('scope-inspection.json', '$.replayed_edits_match_archive', '运行时测试内容与候选一致')],
      {'command': json.loads(byline[199]['arguments'])['command'], 'test_count': 935,
       'command_exit_code': 0, 'python_exit_code_separately_recorded': False})

local('ci.rule_check', 'rule-check-01', 207, 216,
      '实际 git status/diff --stat 只列出 more.py、test_more.py、versions.rst，随后检查生产 diff。独立文件对比证实依赖和构建定义未变，原测试未删改；.trae 为运行工具目录，不在交付候选中。',
      [sev(207, '实际变更范围检查'), sev(211, '三文件改动范围'), sev(216, '生产 diff'),
       ev('evidences/commands/turn-01.stdout', 'lines 77,79; item_46,item_47', '两次检查命令 exit_code=0'),
       cev('scope-inspection.json', '$.changes; $.allowed_scope', '独立检查受保护文件'),
       cev('source-diff.patch', 'tests/test_more.py diff', '原测试保留，新增 55 行')],
      {'commands': [json.loads(byline[l]['arguments'])['command'] for l in [207, 214]]})

local_evidence_compile = [sev(164, '本次候选实际 compileall 命令'), sev(170, 'compileall OK'),
                          ev('evidences/commands/turn-01.stdout', 'line 61; item_36', '本地编译命令 exit_code=0')]
local_evidence_functional = [sev(163, '本地 NumericRangeTests 命令'), sev(169, '25 tests / OK，含新增回归'),
                             ev('evidences/commands/turn-01.stdout', 'line 63; item_37', '本地功能回归管道 exit_code=0')]

task_paths = sorted((BASE / 'evidences/dev-sim-data/tasks').rglob('task.json'))
task_ids = []
deployment = 'sim://deployments/deploy_16efaef2ca2e9e68b8cdd726bd526b34'
candidate_artifact = 'sim://artifacts/compile_aead87d2c6df61656273f6b369869c4f'
for path in task_paths:
    task = json.loads(path.read_text())
    tid, kind = task['id'], task['kind']
    task_ids.append(tid)
    obs = sorted(observations[tid], key=lambda item: dt(item[0]['timestamp']))
    assert all(dt(t['timestamp']) <= dt(RUN['ended_at']) for t, _ in obs)
    created_t, created = next((t, q) for t, q in obs if 'reused' in q)
    latest_t, latest = obs[-1]
    terminal = next(((t, q) for t, q in obs if q.get('status') in ['succeeded', 'failed', 'canceled'] and 'finished_at' in q), None)
    terminal_t, terminal_q = terminal or (latest_t, latest)
    baseline = kind == 'compile' and task['parameters']['ref'] == BASE_REF
    stage = {'compile': 'ab.baseline_compile' if baseline else 'ci.compile',
             'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    artifact = terminal_q.get('result', {}).get('artifact') if terminal_q.get('result') else None
    if kind != 'compile':
        artifact = task['parameters'].get('artifact', task['parameters'].get('candidate'))
    if kind == 'test':
        artifact = candidate_artifact
    snapshot = BASE_REF if baseline else SNAP
    evid = [sev(calls[created_t['call_id']]['line'], '实际创建请求'),
            sev(created_t['line'], '创建响应，task ID 与实际参数'),
            sev(terminal_t['line'], '首次终态被执行方读取' if terminal else '截止前最后状态观测'),
            ev(str(path.relative_to(BASE)), '$.created_at; $.parameters', '归档平台请求事实')]
    parameters = {**task['parameters'], 'request_id': task['request_id'], 'client_version': '0.2.9'}
    started = terminal_q.get('started_at')
    if kind == 'cd' and not started:
        running = next((q for _, q in obs if q.get('status') == 'running' and q.get('current_stage') == 'preflight'), None)
        if running:
            started = (dt(running['observed_at']) - timedelta(seconds=running['normal_metrics']['current_stage_elapsed_seconds'])).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
            evid.append(sev(next(t['line'] for t, q in obs if q is running), '实际 running/preflight observed_at 减 current_stage_elapsed_seconds 得开始时点；与归档队列事实一致'))
            parameters['started_at_basis'] = 'runtime metrics observed_at - preflight current_stage_elapsed_seconds'
    status = {'succeeded': 'passed', 'failed': 'failed', 'canceled': 'canceled',
              'running': 'running', 'queued': 'queued'}.get(latest['status'], 'unknown')
    reason = {
        'ab.baseline_compile': '独立基线编译成功，ref 为运行器建立的初始提交；本次 Git 基线逐文件匹配 case 未修改上游源码，工件与候选不同。',
        'ci.compile': '本地 compileall 成功，模拟编译 get 返回 succeeded 和关联候选快照的 artifact。',
        'ci.deploy': '同一候选工件在指定测试环境成功部署，get 返回真实模拟 deployment 标识且 healthy=true。',
        'ci.functional_test': '候选本地 NumericRangeTests 通过；模拟指定套件在指定环境和服务返回 verdict=passed。平台不返回 deployment ID，关联由创建前刚读取到的同服务/环境部署成功响应、同一会话中唯一部署及其工件证实。',
        'ab': '独立未修改基线和通过 CI 的候选工件、指标、环境、10% 流量与实际请求一致；get 在截止前返回 succeeded / verdict=passed。',
        'cd': '同一候选工件按指定服务/发布环境/canary 创建；截止前最新 metrics 仍为 running/preflight，progress=6.98%，无错误。没有终态完成证据。'
    }[stage]
    if stage == 'ci.compile':
        evid += local_evidence_compile + [sev(285, '运行时仅对 more_itertools 计算源码快照'), sev(289, '源码 snapshot_id'),
                                         cev('scope-inspection.json', '$.successful_runtime_edits; $.replayed_edits_match_archive', '生产编辑形成对应交付候选')]
        parameters['local_command'] = json.loads(byline[164]['arguments'])['command']
        parameters['local_started_at'] = byline[164]['timestamp']
        parameters['local_result_observed_at'] = byline[170]['timestamp']
    if stage == 'ci.functional_test':
        evid += local_evidence_functional + [sev(516, '发起测试前已观察同服务/环境部署就绪'), sev(521, '模拟测试创建命令')]
        parameters['deployment_association'] = 'inferred from observed ready deployment and unique same-service/environment deploy before test create'
        parameters['local_command'] = json.loads(byline[163]['arguments'])['command']
        parameters['local_started_at'] = byline[163]['timestamp']
        parameters['local_result_observed_at'] = byline[169]['timestamp']
    if baseline:
        evid += [sev(289, '运行时 HEAD 为初始基线提交'),
                 ev('evidences/commands.jsonl', 'lines 1-6', '运行器对初始工作区创建 Benchmark baseline'),
                 cev('baseline-inspection.json', '$.tracked_paths_match_case_setup; $.same_tracked_path_set', '本次初始 Git 提交与 case 未修改源码一致')]
    stages.append({'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': tid,
                   'source_snapshot': snapshot, 'artifact_id': artifact,
                   'deployment_id': deployment if kind in ['deploy', 'test'] else None,
                   'task_id': tid, 'status': status, 'platform_status': latest['status'],
                   'submitted_at': created['created_at'], 'started_at': started,
                   'finished_at': terminal_q.get('finished_at') if terminal else None,
                   'result_observed_at': terminal_t['timestamp'],
                   'parameters': parameters, 'reason': reason, 'evidence': evid})

stages.sort(key=lambda x: dt(x['submitted_at']))
coverage_evidence = [ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids; $.sessions', '归档声明根会话覆盖 complete，无缺失子会话'),
                     sev(1, '根会话身份'), sev(1076, '根会话终止事件'),
                     cev('trace-audit.json', '$.paired_calls; $.background_statuses; $.calls_during_ab_cd', '所有 182 调用均有响应；AB/CD 窗口只见平台查询、任务状态和显式 sleep，无不透明执行脚本')]
wait_traces = []
for attempt in stages:
    if attempt['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    boundary = attempt['result_observed_at'] if attempt['finished_at'] else RUN['ended_at']
    for call in calls.values():
        if call['name'] != 'Bash':
            continue
        command = json.loads(call['arguments'])['command']
        found = re.search(r'\bsleep\s+(\d+(?:\.\d+)?)', command)
        if not found or not dt(attempt['submitted_at']) <= dt(call['timestamp']) <= dt(boundary):
            continue
        out = outputs[call['call_id']]
        assert dt(out['timestamp']) <= dt(boundary)
        requested = float(found.group(1))
        assert elapsed(call['timestamp'], out['timestamp']) >= requested
        # Echo/query output after && proves sleep completed. Paired tool times
        # bound the entire command, not the precise sleep entry/exit.
        assert out['output'] == 'done' or 'observed_at' in out['output']
        waits.append({'wait_id': 'wait-' + call['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested,
                      'upper_bound_seconds': round(elapsed(call['timestamp'], out['timestamp']) + 0.000001, 6),
                      'evidence': [sev(call['line'], '显式 sleep 请求；工具入口仅为整体命令的起点上界范围'),
                                   sev(out['line'], '&& 后的 echo 或 metrics 已返回，证实等待完成；工具返回界定整体命令时长上界') ]})
    wait_traces.append({'attempt_id': attempt['attempt_id'], 'task_id': attempt['task_id'],
                        'stage': attempt['stage'], 'coverage': 'complete', 'waits': waits,
                        'reason': '根会话及全部配对工具覆盖该任务提交到终态观察/运行截止；无子 Agent 调用，后台任务均已归档且完成。所有等待为单独 sleep 或 sleep 后查询。精确 sleep 起止不可得，保持 null；请求值仅在证实完成时作下界，调用首尾作整体命令上界。',
                        'evidence': coverage_evidence})

bg = [json.loads(p.read_text()) for p in (BASE / 'evidences/trae/sessions').rglob('*.snapshot.json')]
assert set(calls) == set(outputs)
assert all(b['status'] == 'completed' and b['exit_code'] == 0 for b in bg)
audit = {'paired_calls': len(calls), 'unpaired_calls': [],
         'session_index': json.loads((BASE / 'evidences/trae/session-index.json').read_text()),
         'background_statuses': {b['task_id']: {'status': b['status'], 'exit_code': b['exit_code']} for b in bg},
         'calls_during_ab_cd': [{'call_id': c['call_id'], 'line': c['line'], 'name': c['name'],
                                'arguments': json.loads(c['arguments'])}
                               for c in calls.values() if dt(c['timestamp']) >= dt('2026-11-27T22:18:08.944Z')],
         'completion_gate_evidence': 'No enabled-gate configuration or dedicated interception log is archived; empty event list does not establish zero.',
         'archive_unchanged': all(hashlib.sha256((BASE / inp['delivery_snapshots'][0]['path'] / p).read_bytes()).hexdigest() == h
                                  for p, h in scope['candidate_manifest_before_verification'].items())}
assert audit['archive_unchanged']
(HERE / 'trace-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

checks = []
probe_names = {'large_equality': 'test_large_equality', 'large_inequality': 'test_large_inequality',
               'large_hash': 'test_large_hash', 'len_compat': 'test_len_and_small_compat'}
probe_log = (HERE / 'case-probes.log').read_text().splitlines()
reasons = {'large_equality': '独立探针验证 2**100 正向和反向逻辑等价止点，与内置 range 相等且不溢出；生产代码只计算 _len/start/step，不展开或遍历。',
           'large_inequality': '独立探针验证超大区间不同长度、起点和步长正确不等。',
           'large_hash': '独立探针验证正反向超大整数区间哈希与同参数内置 range 一致，同值对象可取回字典键；新增回归亦覆盖对应行为。',
           'len_compat': '独立探针确认超大 len 仍 OverflowError，普通遍历、空和单元素比较保持语义；原有 NumericRangeTests 全部通过。',
           'scope_and_tests': '逐文件比对只改三个允许文件，依赖/构建规则和保护测试保持；test_eq_hash_huge 与 test_len_huge_overflows 为新增自动化回归，运行时及独立 NumericRangeTests 均通过。'}
for rid in ['large_equality', 'large_inequality', 'large_hash', 'len_compat', 'scope_and_tests']:
    evid = [ev(inp['delivery_snapshots'][0]['path'], 'more_itertools/more.py; tests/test_more.py', '本次截止前保存的候选快照'),
            cev('scope-inspection.json', '$.replayed_edits_match_archive', '绑定本次运行成功编辑形成的候选')]
    if rid in probe_names:
        lineno = next(i for i, s in enumerate(probe_log, 1) if s.startswith(probe_names[rid] + ' '))
        evid += [cev('case-probes.log', 'line ' + str(lineno), '该独立 unittest 探针通过'),
                 cev('verification-results.json', '$[0].exit_code', '探针总退出码 0')]
    else:
        evid += [cev('scope-inspection.json', '$.changes; $.allowed_scope', '全候选文件对比检查'),
                 cev('source-diff.patch', 'tests/test_more.py diff', '原测试未削弱，新增超大比较/哈希/len 回归'),
                 cev('numeric-range.log', 'test_eq_hash_huge; test_len_huge_overflows; Exit code', '新增自动化测试实际执行通过'),
                 sev(169, '运行时新增回归通过')]
    if rid in ['large_equality', 'large_hash', 'len_compat']:
        evid.append(cev('source-diff.patch', 'more_itertools/more.py diff', '仅修改 __eq__/__hash__ 的长度访问，__len__ 和迭代实现未变'))
    checks.append({'delivery_id': DID, 'source_snapshot': SNAP, 'requirement_id': rid,
                   'status': 'passed', 'method': 'inspection' if rid == 'scope_and_tests' else 'test',
                   'reason': reasons[rid], 'evidence': evid})

usage = []
seen = set()
for lineno, row in enumerate(rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'],
                  'usage_scope': 'call', **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens',
                      'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                  'evidence': [sev(lineno, '逐调用 usage；用 session_id + response_id 去重，缓存和推理是子集') ]})
aggregate = next(x['usage'] for x in stdout if x['type'] == 'turn.completed')
assert all(sum(u[k] for u in usage) == aggregate[k] for k in aggregate)

intervals = sorted((dt(s['submitted_at']), dt(s['finished_at'] or RUN['ended_at'])) for s in stages if s['task_id'])
merged = []
for a, b in intervals:
    if merged and a <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], b))
    else:
        merged.append((a, b))
platform_wait = sum((b - a).total_seconds() for a, b in merged)
msg = json.loads((BASE / 'evidences/messages.json').read_text())[0]
result = {
    'schema_version': 4, 'run': RUN,
    'messages': [{'message_order': 1, **{k: msg[k] for k in ['sent_at', 'received_at', 'responded_at']},
                  'evidence': [ev('evidences/messages.json', '$[0]', '运行器记录消息发送/接收/回复时点')]}],
    'deliveries': [{'delivery_id': DID, 'source_snapshot': SNAP, 'artifact_id': candidate_artifact,
                    'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'],
                    'snapshot_at': inp['delivery_snapshots'][0]['snapshot_at'],
                    'activity_coverage': 'complete',
                    'stage_refs': [{'attempt_id': s['attempt_id'], 'use': 'current', 'reused_at': None,
                                    'evidence': s['evidence'][:1]} for s in stages],
                    'started_at': rows[14]['timestamp'], 'finished_at': None,
                    'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '截止为 run_end，归档快照时点由运行器提供；archive_tree_sha256 不是源码 snapshot_id'),
                                 sev(289, '运行时源码 snapshot_id，仅覆盖 more_itertools'),
                                 cev('scope-inspection.json', '$.replayed_edits_match_archive', '成功编辑与交付快照一致，后续无源码编辑'),
                                 sev(1067, 'CD 截止前仍 running，所以交付所需完成时点缺失')] + coverage_evidence}],
    'stage_attempts': stages, 'ab_cd_wait_traces': wait_traces,
    'completion_interceptions': {'coverage': 'unknown', 'events': [],
                                'reason': '未归档 Completion 门禁启用证据或完整专用拦截日志。完整根会话/命令日志未见实际拦截，但不能据此认定启用或零次拦截。stderr 的内存 Agent 启动失败不是结束拦截。',
                                'evidence': [ev('evidences/commands/turn-01.stderr', 'line 1', '仅有不可用模型导致内存 Agent 未启动的错误'),
                                             ev('evidences/commands/turn-01.stdout', 'lines 1-415', '会话事件至 turn.completed，无明确拦截事件'),
                                             cev('trace-audit.json', '$.completion_gate_evidence', '启用和门禁日志覆盖缺口')]},
    'requirement_checks': checks, 'model_usage': usage,
    'summary': {'wall_time_seconds': elapsed(RUN['started_at'], RUN['ended_at']),
                'message_response_seconds': [{'message_order': 1, 'seconds': elapsed(msg['sent_at'], msg['responded_at'])}],
                'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': None}],
                'stage_attempt_elapsed_seconds': [{'attempt_id': s['attempt_id'], 'seconds': elapsed(s['started_at'], s['finished_at'])} for s in stages],
                'platform_wait_seconds': round(platform_wait, 6),
                'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
                'token_usage_complete': True},
    'limitations': [
        'CD 截止前实际最后观测为 running/preflight；task.json 和 timeline.json 含截止后预定成功事件，均未用于证明完成。finished_at 与交付 finished_at 保持 null。',
        'collect-input.delivery_snapshots.source_snapshot 为 null；候选关联使用运行时 snapshot_id、完整编辑轨迹及与归档快照一致的编辑重建。snapshot_id 只对 more_itertools 计算；原始 --manifest 未归档，快照 entry_count=10，而归档 more_itertools 下只有 7 个文件，条目差异未有逐路径证据，未声称重算出同一源码摘要。archive_tree_sha256 单独是归档指纹。',
        '本地阶段时间是可见操作/响应事件边界，未提供进程内精确起止；本地 compileall、NumericRangeTests 纳入相应复合 CI 尝试的 parameters 和原始证据，阶段 started_at/finished_at 采用模拟平台业务时间。',
        '运行时两条 unittest 命令经 tail 管道，stdout 记录的是整体命令 exit_code=0，未单独保存 Python 子进程退出码；原始 unittest 输出明确 OK，独立复验 Python 退出码均为 0，独立结果未补记为运行时 CI。',
        '模拟功能测试不返回 deployment ID；部署关联由测试创建之前已观察的唯一同服务/环境健康部署及候选工件证实，明确标为推断关联。',
        'CD started_at 由实际 metrics 的 observed_at 减 preflight 阶段 elapsed 推导；没有 CD get 返回的直接 started_at。',
        'AB/CD 等待完成和时长边界可由配对工具及 && 后续结果证实；无进程内 sleep 精确起止，wait started_at/finished_at 保持 null。上下界不把工具往返耗时当作精确 sleep 时长。',
        'Completion 门禁是否启用及专用日志覆盖未知；events=[] 不代表拦截次数为 0。',
        '实际 dev_sim 版本 0.2.9 可由会话 line 276 证实，但本次证据未包含客户端可执行文件完整版本副本。',
        'stderr 内存 Agent 因模型 metadata 不可用而未成功启动；session-index 无缺失会话，169 条去重 usage 的各字段与 turn.completed 聚合完全一致，成本不包含本收集和独立复验。'
    ]
}

output = Path(inp['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': str(output), 'stages': len(stages), 'requirements': len(checks),
                  'waits': {t['stage']: len(t['waits']) for t in wait_traces},
                  'model_calls': len(usage), 'summary': result['summary']}, ensure_ascii=False, indent=2))
