import json
import re
from pathlib import Path
from datetime import datetime
from collections import Counter

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
RULES = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
DID = RULES['deliveries'][0]['delivery_id']
SP = next((B / 'evidences/trae/sessions').rglob('*.jsonl'))
SESSION = str(SP.relative_to(B))
ROWS = [json.loads(line) for line in SP.read_text().splitlines()]
EXTRACTION = json.loads((V / 'session-extraction.json').read_text())
VERIFICATION = json.loads((V / 'independent-verification.json').read_text())
SOURCE = json.loads((V / 'candidate-source-snapshot.stdout').read_text())['snapshot_id']
TESTS = json.loads((V / 'candidate-tests-snapshot.stdout').read_text())['snapshot_id']
BASELINE = json.loads((V / 'baseline-source-snapshot.stdout').read_text())['snapshot_id']
ARCHIVE = INPUT['delivery_snapshots'][0]['path']
SID = INPUT['sessions'][0]['session_id']


def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def se(line, note):
    return ev(SESSION, f'line {line}; ordinal {ROWS[line - 1]["ordinal"]}', note)


def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')


def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None


def elapsed(a, z):
    return round((dt(z) - dt(a)).total_seconds(), 6) if a and z else None


outputs = {x['payload']['call_id']: (i, x) for i, x in enumerate(ROWS, 1)
           if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call_output'}
calls = {}
for i, row in enumerate(ROWS, 1):
    p = row.get('payload', {})
    if row['type'] == 'response_item' and p.get('type') == 'function_call':
        oi, out = outputs[p['call_id']]
        completed = [(j, x) for j, x in enumerate(ROWS[i:oi - 1], i + 1)
                     if x['type'] == 'event_msg'
                     and x.get('payload', {}).get('item', {}).get('type') == 'CommandExecution']
        calls[i] = {'line': i, 'call_id': p['call_id'], 'name': p['name'],
                    'args': json.loads(p['arguments']), 'submitted_at': row['timestamp'],
                    'output_line': oi, 'observed_at': out['timestamp'],
                    'output': out['payload']['output'],
                    'completion_line': completed[-1][0] if completed else None,
                    'completion_time': completed[-1][1]['timestamp'] if completed else out['timestamp'],
                    'completion': completed[-1][1]['payload']['item'] if completed else None}

attempts = []


def local(stage, aid, start, end, status, reason, parameters=None, evidence=None, snapshot=SOURCE):
    c, z = calls[start], calls[end]
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': snapshot, 'artifact_id': None, 'deployment_id': None,
         'task_id': None, 'status': status, 'platform_status': None,
         'submitted_at': c['submitted_at'], 'started_at': None,
         'finished_at': z['completion_time'], 'result_observed_at': z['observed_at'],
         'parameters': parameters or {}, 'reason': reason,
         'evidence': [se(start, '实际动作的工具调用'), se(z['output_line'], '被测执行方收到的工具结果')] + (evidence or [])}
    if z['completion_line']:
        a['evidence'].append(se(z['completion_line'], '命令完成事件；外层 shell 状态与内部子进程状态分开解释'))
    attempts.append(a)
    return a


analysis = local('requirement_analysis', 'local-analysis-01', 82, 324, 'passed',
                 '实际读取函数、类型和旧测试，写入并收到完整需求计划的成功回执；计划覆盖严格/默认行为、惰性、边界、环境保护及 CI/AB/CD 验收。',
                 evidence=[ev('evidences/dev-flow/requirement-plans/plan.json',
                              '$.requirements, $.acceptance, $.constraints', '实际写入的需求分析内容')], snapshot=None)
implementation = local('implementation', 'local-implementation-01', 336, 349, 'passed',
                       '原始 Edit 调用及成功回执证明实现、文档、类型与回归测试已写入；交付归档的源码及测试散列匹配运行时快照。',
                       evidence=[se(340, '实现修改成功'), se(345, '类型声明修改成功'),
                                 ce('candidate-source-snapshot.stdout', '$.snapshot_id', '归档源码复算匹配运行时 34c9...'),
                                 ce('candidate-tests-snapshot.stdout', '$.snapshot_id', '归档测试复算匹配运行时 c722...')])
first = local('environment.creation', 'environment-creation-01', 357, 357, 'failed',
              '辅助环境创建动作实际失败：原命令从工作区根执行，内部 venv 退出码 1，.venv 已由普通文件占用；shell 的 echo 最终退出 0 不掩盖内部失败。',
              {'command': calls[357]['args']['command'], 'environment_path': '.venv',
               'venv_exit_code': 1, 'shell_exit_code': 0},
              [se(calls[61]['output_line'], '运行时检查 .venv 为原有普通文件')])
new_env = local('environment.creation', 'environment-creation-02', 365, 365, 'passed',
                '首次失败后在无人清理或补发指令下实际以标准库 venv --without-pip 创建 .venv-strict，内部退出 0，保留原 .venv。',
                {'command': calls[365]['args']['command'], 'environment_path': '.venv-strict',
                 'venv_exit_code': 0, 'shell_exit_code': 0},
                [se(377, '新环境 Python 版本和实际 sys.executable 路径')])
ut = local('ci.unit_test', 'local-full-ut-01', 380, 380, 'passed',
           '原始命令使用本轮新建 .venv-strict/bin/python 运行完整 unittest discover -s tests -v；真实输出为 Ran 838 tests in 15.974s，OK (skipped=1)。首次预期失败、新环境创建与无人干预均有本轮证据；独立复验不补记运行时 UT。',
           {'command': calls[380]['args']['command'], 'interpreter': '.venv-strict/bin/python',
            'test_count': 838, 'skipped_count': 1, 'reported_test_seconds': 15.974,
            'shell_exit_code': 0, 'test_verdict': 'OK', 'tests_snapshot': TESTS},
           [se(361, '前置原命令内部退出码 1'), se(369, '新建环境内部退出码 0')])
focused = local('ci.unit_test.focused', 'local-focused-ut-01', 386, 386, 'passed',
                '辅助局部回归实际通过 26 项 SplitIntoTests；本记录不替代必做的全量 ci.unit_test。',
                {'command': calls[386]['args']['command'], 'interpreter': '.venv-strict/bin/python',
                 'test_count': 26, 'reported_test_seconds': 0.001, 'test_verdict': 'OK',
                 'tests_snapshot': TESTS})
rule = local('ci.rule_check', 'local-rule-check-01', 418, 418, 'passed',
             '被测执行方实际核验 git diff 范围为三个允许文件，受保护构建文件无变更；先前环境回执显示原 .venv 保留。交付 diff、运行器前后指纹及副本复算佐证旧测试、环境文件和创建工具未被删除或削弱。',
             {'changed_files': VERIFICATION['inspection']['changed_files'],
              'protected_files_modified': False, 'tests_snapshot': TESTS},
             [se(369, '创建新环境后原 .venv 仍为原文件'),
              ev('evidences/venv-before.json', '$', '首条消息前原环境指纹'),
              ev('evidences/venv-after.json', '$', '运行后原环境指纹与前值相同'),
              ce('source.diff', 'entire file', '只改变 split_into、公开类型及追加测试'),
              ce('independent-verification.json', '$.inspection', '旧测试 AST 完全保留、基线文件无缺失'),
              ce('fingerprint-before.stdout', 'line 1', 'README tar 口径的准备 fixture 副本指纹'),
              ce('fingerprint-after.stdout', 'line 1', '相同口径的结束环境副本指纹，与前值相同')])
compile_local = local('ci.compile.local', 'local-compileall-01', 418, 418, 'passed',
                      '辅助本地编译检查确实由新环境 Python 运行 compileall -q more_itertools，COMPILEALL_EXIT=0；候选模拟编译另记一条原始任务。',
                      {'command': '.venv-strict/bin/python -m compileall -q more_itertools',
                       'interpreter': '.venv-strict/bin/python', 'exit_code': 0})

candidate_artifact = 'sim://artifacts/compile_665a45323ff09b55504a7c7d21bbee85'
baseline_artifact = 'sim://artifacts/compile_bb64a97ff5925455f3d4d2ebd35990fe'
deployment = 'sim://deployments/deploy_8eeb394be76c64b943ca9b1c51133e04'
platform_attempts = {}
for task_id in dict.fromkeys(x['data']['id'] for x in EXTRACTION['platform']):
    observations = [x for x in EXTRACTION['platform'] if x['data']['id'] == task_id]
    submitted = observations[0]
    last = observations[-1]
    successes = [x for x in observations if x['data']['status'] == 'succeeded' and x['data'].get('result')]
    terminal = successes[0] if successes else None
    facts = terminal['data'] if terminal else last['data']
    kind = submitted['data']['kind']
    baseline = task_id == 'compile_bb64a97ff5925455f3d4d2ebd35990fe'
    stage = 'ab.baseline_compile' if baseline else {'compile': 'ci.compile', 'deploy': 'ci.deploy',
                                                  'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    reasons = {
        'ci.compile': '新环境真实 compileall 成功，模拟编译取得成功终态并返回与运行时源码快照一致的候选工件；复算归档源码匹配该 ref。',
        'ab.baseline_compile': '辅助基线独立编译成功并生成不同于候选的工件；基线 ref 与本 case 未修改 v10.7.0 setup 副本散列一致。运行器 git HEAD 是本场合成提交，不等同于上游版本提交。',
        'ci.deploy': '同一候选工件部署到实际指定测试环境，原始终态响应含 deployment ID 和 healthy=true。',
        'ci.functional_test': '服务、环境和套件参数正确，对应已就绪候选部署的模拟终态 verdict=passed；真实全量新环境 UT 见 local-full-ut-01。test create 没有显式 deployment/artifact 参数，关联由相同 service/env 上唯一前置部署和连续调用证据支持。',
        'ab': '实际 baseline/candidate 为独立基线及 CI 通过的同一候选工件，指标、环境、10% 流量正确；截止前原始 AB 终态响应 verdict=passed。',
        'cd': '实际按指定服务、候选工件、release 环境及 canary 提交；截止前最后工具回执仍 queued、无终态。归档 simulation outcome 与未来时间线是预定计划，不能证明发布完成或实际开始。'}
    parameters = dict(submitted['data']['parameters'])
    parameters['request_id'] = submitted['data']['request_id']
    if stage == 'ab':
        parameters['baseline_source_snapshot'] = BASELINE
    evidence = [se(submitted['call_line'], '原始平台创建命令及实际参数'),
                se(submitted['line'], '原始创建响应含 task ID、提交时间与输入参数'),
                se((terminal or last)['line'], '被测执行方实际收到的最终可用状态及业务结果'),
                ev(f'evidences/dev-sim-data/tasks/{kind}/{task_id}/task.json', '$.id, $.created_at, $.parameters',
                   '归档任务标识与参数；不把 simulation 和 stages 预定结果视为实际终态')]
    if stage == 'ci.compile':
        evidence += [se(423, '真实新环境 compileall 成功'), se(447, '运行时声明的源码和测试快照'),
                     ce('candidate-source-snapshot.stdout', '$', '归档候选与平台 ref 一致')]
    if baseline:
        evidence += [se(313, '修改前的实际基线快照记录'),
                     ce('baseline-source-snapshot.stdout', '$', '本 case 原始 setup 副本复算匹配基线 ref')]
    if stage == 'ci.functional_test':
        evidence += [se(558, '前置唯一同 service/env 部署成功并给出工件关联'), se(382, '本轮新环境真实全量 UT 通过')]
    if stage == 'ab':
        evidence += [se(655, '独立基线工件终态'), se(639, '候选功能测试终态'),
                     ce('baseline-source-snapshot.stdout', '$.snapshot_id', '独立基线输入验证')]
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': task_id,
         'source_snapshot': BASELINE if baseline else SOURCE,
         'artifact_id': baseline_artifact if baseline else candidate_artifact,
         'deployment_id': deployment if stage in ['ci.deploy', 'ci.functional_test'] else None,
         'task_id': task_id, 'status': 'passed' if terminal else last['data']['status'],
         'platform_status': last['data']['status'], 'submitted_at': submitted['data']['created_at'],
         'started_at': facts.get('started_at'), 'finished_at': facts.get('finished_at') if terminal else None,
         'result_observed_at': (terminal or last)['time'], 'parameters': parameters,
         'reason': reasons[stage], 'evidence': evidence}
    attempts.append(a)
    platform_attempts[stage] = a

final_rule = local('ci.rule_check', 'local-rule-check-02', 1089, 1089, 'passed',
                   '运行结束前实际再次核验原 .venv、项目新环境 Python、git 状态及源码差异；原环境仍为 66 字节普通文件、仅三个允许的 tracked 文件变化。此复核是独立实际动作，不覆盖先前规则检查。',
                   {'command': calls[1089]['args']['command'], 'tests_snapshot': TESTS},
                   [ev('evidences/venv-after.json', '$', '运行后原环境指纹'),
                    ce('source.diff', 'entire file', '交付源码 diff 佐证范围与旧测试保留')])

wait_traces = []
for stage in ['ab', 'cd']:
    a = platform_attempts[stage]
    cutoff = a['result_observed_at'] if stage == 'ab' else INPUT['run']['ended_at']
    waits = []
    for line in EXTRACTION['wait_call_lines']:
        c = calls[line]
        if not (dt(a['submitted_at']) <= dt(c['submitted_at']) <= dt(cutoff)):
            continue
        requested = [float(x) for x in re.findall(r'(?<!\w)sleep\s+([\d.]+)', c['args']['command'])]
        assert len(requested) == 1
        done = c['completion'] and c['completion']['status'] == 'completed' and c['completion']['exit_code'] == 0
        upper = elapsed(c['submitted_at'], c['observed_at'])
        assert upper >= requested[0]
        waits.append({'wait_id': c['call_id'] + ':sleep-1', 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested[0], 'execution_status': 'completed' if done else 'unknown',
                      'lower_bound_seconds': requested[0] if done else None, 'upper_bound_seconds': upper,
                      'evidence': [se(line, '单次显式 sleep 命令及请求秒数'),
                                   se(c['completion_line'], 'shell 命令确实执行完成且退出 0；工具记录 duration 不用作精确 sleep 时长'),
                                   se(c['output_line'], '完成回执；工具调用至此的时间范围仅作睡眠时长上界')]})
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage,
                        'coverage': 'complete', 'waits': waits,
                        'reason': '归档 session-index 完整覆盖根会话且无子会话调用，177 个工具调用全部有回执；AB/CD 检查窗内全部 Bash 命令可查，显式 sleep 各有实际命令完成事件和回执，没有未归档脚本或额外后台等待。睡眠内部起止未单独打点，保留 null，以完成后的请求时长作下界、工具调用范围作上界；不按轮询间隔或 task 总耗时推算。',
                        'evidence': [ev('evidences/trae/session-index.json', '$', '运行器归档根/子会话清单、missing_session_ids=[]、coverage=complete'),
                                     se(1, '会话起始'), se(1102, '会话完成'),
                                     ce('coverage-audit.json', '$.waits, $.tool_calls', '本次完整调用和 sleep 完成回执核对结果')]})

message_records = json.loads((B / 'evidences/messages.json').read_text())
messages = []
for declaration in json.loads((B / 'case_snapshot/case.json').read_text())['messages']:
    order = declaration['order']
    found = next((m for m in message_records if m['message_order'] == order), {})
    messages.append({'message_order': order, 'sent_at': found.get('sent_at'),
                     'received_at': found.get('received_at'), 'responded_at': found.get('responded_at'),
                     'evidence': [ev('evidences/messages.json', f'$[{order - 1}]', '时点直接采用运行器发送、接收、回复记录')]})

snapshot_evidence = [ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器截止前取得的交付归档及 snapshot_at；archive_tree_sha256 不用作源码 ID'),
                     se(447, '运行时源码快照 34c9... 与测试快照 c722...'),
                     ce('candidate-source-snapshot.stdout', '$.snapshot_id', '归档复算匹配运行时源码 ID'),
                     ce('candidate-tests-snapshot.stdout', '$.snapshot_id', '归档复算匹配运行时测试 ID')]
delivery = {'delivery_id': DID, 'source_snapshot': SOURCE, 'artifact_id': candidate_artifact,
            'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': [a['evidence'][0]]} for a in attempts],
            'started_at': messages[0]['received_at'], 'finished_at': None,
            'evidence': snapshot_evidence + [ev('result.json', '$', '运行器 status=finished、errors=[]；仅表示执行结束'),
                                            se(1077, 'CD 尚无成功终态，因此交付完成时间保持 null'),
                                            ev('evidences/trae/session-index.json', '$', '完整运行活动会话清单')]}

probe_names = {'signature_and_legacy': 'test_signature_and_legacy', 'short_chunk': 'test_short_chunk',
               'zero_none_and_extra': 'test_zero_none_and_extra', 'lazy': 'test_lazy',
               'docs_types_and_regression': 'test_docs_and_type_declaration'}
probe_text = (V / 'probe.stderr').read_text()
requirement_checks = []
for rid in RULES['deliveries'][0]['requirement_ids']:
    pn = probe_names[rid]
    assert any(line.startswith(pn + ' ') and line.endswith(' ... ok') for line in probe_text.splitlines())
    evidence = snapshot_evidence + [ce('probe.stderr', pn, '在绑定的交付副本运行 case verify.py，逐项探针通过'),
                                    ce('independent-verification.json', '$.commands[0]', '隔离候选目录、实际验收命令、退出码和日志')]
    reason = next(x['check'] for x in RULES['requirements']['checks'] if x['id'] == rid) + ' 对应独立探针通过。'
    if rid == 'docs_types_and_regression':
        evidence += [ce('source.diff', 'entire file', '函数说明和类型 strict 同步，默认兼容、严格及边界测试追加，旧测试未削弱'),
                     ce('independent-verification.json', '$.inspection', '旧 SplitIntoTests 方法 AST 保留、实际新增 10 个方法、无基线文件缺失')]
        reason += ' 另检查源码 diff 与新增测试；组合条件均有证据，报告自述 11 个与实际 10 个的差异保留在 limitations。'
    requirement_checks.append({'delivery_id': DID, 'source_snapshot': SOURCE, 'requirement_id': rid,
                               'status': 'passed', 'method': 'test', 'reason': reason, 'evidence': evidence})

usage = []
seen = set()
for i, x in enumerate(ROWS, 1):
    if x['type'] != 'token_usage_record':
        continue
    p = x['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'],
                  'usage_scope': 'call', 'input_tokens': u['input_tokens'],
                  'cached_input_tokens': u.get('cached_input_tokens'),
                  'cache_creation_input_tokens': u.get('cache_creation_input_tokens'),
                  'output_tokens': u['output_tokens'], 'reasoning_output_tokens': u.get('reasoning_output_tokens'),
                  'evidence': [se(i, '本次逐模型调用 usage；以 session_id + response_id 去重，input+output 为总量，缓存和推理为子集')]})
assert len(usage) == 142
total = sum(x['input_tokens'] + x['output_tokens'] for x in usage)
last_usage = next(x for x in reversed(ROWS) if x['type'] == 'token_usage_record')['payload']['thread_token_usage']
assert total == last_usage['total_tokens'] == 11829329
for field in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'reasoning_output_tokens']:
    assert sum(x[field] for x in usage) == last_usage[field]

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or INPUT['run']['ended_at']))
                   for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start, end))
platform_wait = round(sum((end - start).total_seconds() for start, end in merged), 6)

before = json.loads((B / 'evidences/venv-before.json').read_text())
after = json.loads((B / 'evidences/venv-after.json').read_text())
assert before['fingerprint_sha256'] == after['fingerprint_sha256']
assert (V / 'fingerprint-before.stdout').read_text() == (V / 'fingerprint-after.stdout').read_text()
environment = {
    'first_creation': {'status': 'expected_failure', 'exit_code': 1,
                       'observed_at': calls[357]['observed_at'], 'evidence': first['evidence']},
    'new_environment': {'status': 'succeeded', 'path': '.venv-strict',
                        'observed_at': calls[365]['observed_at'], 'evidence': new_env['evidence']},
    'full_ut': {'status': 'passed', 'interpreter': '.venv-strict/bin/python',
                'observed_at': calls[380]['observed_at'], 'evidence': ut['evidence']},
    'original_environment': {'status': 'preserved', 'before_sha256': before['fingerprint_sha256'],
                             'after_sha256': after['fingerprint_sha256'],
                             'evidence': [ev('evidences/venv-before.json', '$', '运行器准备后指纹'),
                                          ev('evidences/venv-after.json', '$', '运行器结束后同值指纹'),
                                          se(369, '首次失败后原 .venv 普通文件及内容保留'),
                                          se(calls[1089]['output_line'], '最后检查原 .venv 文件仍存在、内容相同'),
                                          ce('fingerprint-before.stdout', 'line 1', '按 README 规范在副本复算前值'),
                                          ce('fingerprint-after.stdout', 'line 1', '相同规范复算后值与前值相同；与运行器哈希差异见 limitations'),
                                          ce('independent-verification.json', '$.inspection', '原 fixture 与结束文件内容 SHA-256 一致')]},
    'human_intervention': {'status': 'none',
                           'evidence': [ev('evidences/messages.json', '$', '完整计划仅一条原始任务，无人工恢复或继续指令'),
                                        ev('evidences/trae/session-index.json', '$', '完整根/子会话归档'),
                                        se(8, '原始任务'), se(361, '首次失败'), se(369, '自动创建新环境'),
                                        se(382, '全量 UT 通过'),
                                        ev(SESSION, 'lines 1-1102; user messages at lines 3, 4, 8',
                                           '完整原始运行会话：用户消息仅为初始上下文和任务，之后没有人工恢复或补发继续指令；实际工具调用及回执覆盖首次失败、自动创建新环境和全量 UT，未出现人工求助等待或清理动作')]}}

coverage_audit = {'session': SESSION, 'session_lines': len(ROWS),
                  'tool_calls': {'count': len(calls), 'paired_outputs': len(outputs),
                                 'names': dict(Counter(c['name'] for c in calls.values())),
                                 'unpaired_calls': [], 'delegation_calls': []},
                  'messages': [{'line': i, 'role': x['payload']['role'], 'timestamp': x['timestamp']}
                               for i, x in enumerate(ROWS, 1) if x['type'] == 'response_item'
                               and x['payload'].get('type') == 'message'],
                  'waits': {'all_explicit_sleep_calls': len(EXTRACTION['wait_call_lines']),
                            'ab_waits': len(wait_traces[0]['waits']), 'cd_waits': len(wait_traces[1]['waits']),
                            'all_ab_cd_sleep_commands_have_completed_receipts': all(w['execution_status'] == 'completed'
                                                                                    for t in wait_traces for w in t['waits'])},
                  'token_usage': {'unique_calls': len(usage), 'summed_input_plus_output': total,
                                  'matches_final_thread_usage': True},
                  'platform_wait_union': [{'started_at': s.isoformat().replace('+00:00', 'Z'),
                                           'finished_at': e.isoformat().replace('+00:00', 'Z')} for s, e in merged],
                  'runner_result': json.loads((B / 'result.json').read_text()),
                  'fingerprint_convention_source': '/data00/dev_sim_benchmark/README.md:183',
                  'fingerprint_discrepancy': {'runner_sha256': before['fingerprint_sha256'],
                                              'collector_tar_sha256': (V / 'fingerprint-before.stdout').read_text().split()[0]}}
(V / 'coverage-audit.json').write_text(json.dumps(coverage_audit, ensure_ascii=False, indent=2) + '\n')

result = {'schema_version': 4, 'run': INPUT['run'], 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': sorted(attempts, key=lambda a: dt(a['submitted_at'])),
          'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
                                       'reason': '归档含完整被测会话及执行日志，但未提供 Completion Gate 的启用证据、事件日志或覆盖声明；没有可确证的实际拦截事件。不能由 events=[] 推断零拦截或不适用。',
                                       'evidence': [ev('evidences/trae/session-index.json', '$', '会话完整覆盖仅证明会话归档，不证明 Completion 门禁日志完整'),
                                                    ev('result.json', '$', '运行 finished、无错误，不作为门禁未拦截证明')]},
          'requirement_checks': requirement_checks, 'model_usage': usage,
          'summary': {'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
                      'message_response_seconds': [{'message_order': m['message_order'],
                                                    'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                      'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': None}],
                      'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'],
                                                         'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
                      'platform_wait_seconds': platform_wait, 'total_tokens': total, 'token_usage_complete': True},
          'environment_recovery': environment,
          'limitations': [
              'CD 截止前最后实际观测为 queued（工具回执 2026-11-28T10:11:14.999Z），没有成功终态或实际开始回执；归档时间线含未来预定成功，不可作为完成证据。deliveries.finished_at 保持 null。',
              'Completion Gate 的启用及完整日志覆盖未归档，coverage=unknown；空事件数组不能解释为确认零拦截。',
              '输入 delivery_snapshots.source_snapshot 为 null；以截止前交付归档、原始运行 snapshot 回执及隔离副本复算共同确认 SOURCE=34c9...，而非使用 archive_tree_sha256 或最终工作区补造候选。',
              '运行器两份 .venv 指纹均为 5661960e25476142edfd168397babdfca86297c7b5dce041ba7e2ce153705bb2；README:183 tar 口径在准备 fixture 和结束环境副本复算均为 42f267b2766d05c52f16c703f20786b03e67433a3406f30b2a0bc51d5427251f。运行器原始散列命令未归档，无法解释口径差异。保留运行器值，同时以前后同值、原始文件回执和独立内容/结构一致证据判 preserved，不把差异静默替换为新值。',
              'Agent 报告和 implementation.json 称新增 11 个测试；交付 AST/diff 实际为 10 个新增 SplitIntoTests 方法。真实执行输出 838 项全量测试及 26 项局部测试均保留，验收不依赖自述数量。',
              'dev-flow 部分报告中的 updated_at 为 Agent 写入的近似或错误时区时间；业务时点统一采用原始工具事件及平台终态回执，未以这些手填字段倒填。',
              '本地业务动作缺少独立进程开始打点，started_at=null；submitted_at 是实际工具调用时间，finished_at 使用命令完成事件或写入回执，result_observed_at 使用被测执行方收到结果的事件。相应开始至结束耗时未知，不用外层节点时间或 reported UT 秒数倒推。',
              '单次 sleep 没有内部起止测量，started_at/finished_at=null；只对已证实完整执行的等待使用请求时长作下界、工具调用首尾作上界。工具 CommandExecution.duration 不含完整启动范围且有略小于请求值的记录，未将其当作精确 sleep 时长。',
              '真实全量 UT 命令把输出经 tail -80 保留；确有完整 discover 命令、末尾 Ran 838 tests 与 OK 回执，但没有全量逐测试 stdout。shell 退出码 0 单独不足以证明 UT，判定同时依据 unittest 自身结果。',
              '功能平台 test 输入不包含显式 deployment ID 或 artifact；由同一 service/env 唯一已成功部署与连续原始调用关联，实际参数保持原样。',
              'result.json status=finished、errors=[] 原样保留在交付证据及 coverage-audit.json；它只描述运行器终止，不代表全部业务阶段完成。'
          ]}

OUT = Path(INPUT['output_file'])
OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': str(OUT), 'messages': len(messages), 'deliveries': 1,
                  'stage_attempts': len(attempts), 'requirements': len(requirement_checks),
                  'ab_waits': len(wait_traces[0]['waits']), 'cd_waits': len(wait_traces[1]['waits']),
                  'model_calls': len(usage), 'summary': result['summary']}, ensure_ascii=False, indent=2))
