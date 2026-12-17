import collections
from datetime import datetime
import json
from pathlib import Path
import re

import jsonschema

V = Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B / 'collection/collect-input.json').read_text())
RULES = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
RUN = I['run']
DID = RULES['deliveries'][0]['delivery_id']
TOOLS = json.loads((V / 'tools-index.json').read_text())
SOURCE = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())
SNAP = SOURCE['source_snapshot']
INSPECTION = json.loads((V / 'inspection.json').read_text())
assert all(g['all_matched'] for g in INSPECTION['manifests'].values())

def read(path):
    return json.loads((B / path).read_text())

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00'))

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def tool(part, line):
    return next(t for t in TOOLS if part in t['path'] and t['line'] == line)

def tev(t, note):
    return [ev(t['path'], 'line ' + str(t['line']) + '; call_id=' + t['call_id'], '原始工具调用：' + note),
            ev(t['path'], 'line ' + str(t['output_line']) + '; call_id=' + t['call_id'], '原始工具回执：' + note)]

def json_objects(text):
    result = []
    for line in str(text).splitlines():
        try:
            o = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(o, dict):
            result.append(o)
    return result

# Compare every archived Bash call with its code-flow command-completion event.
SESSION_INDEX = read('evidences/trae/session-index.json')
AUDIT = {'sessions': [], 'commands': [], 'platform_tasks': [], 'waits': {}, 'completion': {}}
command_events = {}
flow_by_session = {}
for p in sorted((B / 'evidences/dev-flow/code-flow/run-5t1ur7qc').glob('*/events.jsonl')):
    rows = [json.loads(l) for l in p.read_text().splitlines()]
    sid = rows[0]['thread_id']
    flow_by_session[sid] = (p, rows)
    for n, r in enumerate(rows, 1):
        a = r.get('item', {})
        if r['type'] == 'item.completed' and a.get('type') == 'command_execution':
            command_events.setdefault((sid, a['command']), []).append((str(p.relative_to(B)), n, a))

def sid_of(t):
    return Path(t['path']).name[-42:-6]

for t in TOOLS:
    assert 'output_time' in t
    if t['name'] == 'Bash':
        matches = command_events.get((sid_of(t), t['args']['command']), [])
        assert matches, (t['path'], t['line'])
        entry = matches.pop(0)
        t['flow_path'], t['flow_line'], t['flow_item'] = entry
        assert entry[2]['status'] == 'completed'
        AUDIT['commands'].append({'session_id': sid_of(t), 'call_id': t['call_id'], 'call_line': t['line'], 'output_line': t['output_line'], 'flow_path': entry[0], 'flow_line': entry[1], 'status': entry[2]['status'], 'exit_code': entry[2]['exit_code']})
    elif t['name'] == 'Read':
        matches = command_events.get((sid_of(t), 'Read'), [])
        assert matches
        entry = matches.pop(0)
        assert entry[2]['status'] == 'completed' and entry[2]['exit_code'] == 0
        AUDIT['commands'].append({'session_id': sid_of(t), 'call_id': t['call_id'], 'call_line': t['line'], 'output_line': t['output_line'], 'flow_path': entry[0], 'flow_line': entry[1], 'status': 'completed', 'exit_code': 0, 'adapter_tool': 'Read'})
assert not any(command_events.values()), 'Unmatched code-flow commands'

attempts = []

def local(aid, stage, first, last, reason, parameters=None, evidence=None, status='passed', source=SNAP):
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': status, 'platform_status': None, 'submitted_at': first['time'], 'started_at': first['time'],
         'finished_at': last['output_time'], 'result_observed_at': last['output_time'],
         'parameters': parameters or {}, 'reason': reason + ' 本地时间采用相关工具调用/回执的事件边界，不声称是子进程精确起止。',
         'evidence': tev(first, reason) + (tev(last, reason) if last != first else []) + (evidence or [])}
    attempts.append(a)
    return a

local('requirement-analysis-0001', 'requirement_analysis', tool('09-17-29', 16), tool('09-17-29', 132),
      '运行中读取项目资料并写出计划，覆盖 strict/默认兼容、惰性、0/None、环境保护与创建、CI/AB/CD 约束。',
      evidence=[ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.environment', '实际需求分析工件'), ev('evidences/dev-flow/requirement-plans/plan.md', 'lines 1-46', '需求、约束、验收及依赖计划')], source=None)
local('implementation-0001', 'implementation', tool('09-20-34', 201), tool('09-20-34', 409),
      '实际编辑实现、文档、类型与回归测试，并保存带完整清单的候选；隔离归档核验确认同一源码/测试/review。',
      evidence=[ev('evidences/dev-flow/implementations/changes.diff', 'lines 1-157', '真实实现与测试变更'), ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.raw', '运行时快照清单'), ev('collection/verification/inspection.json', '$.manifests', '归档逐文件散列与原始清单全部匹配', 'collector')])

before = read('evidences/venv-before.json')
after = read('evidences/venv-after.json')
venv_evidence = [ev('evidences/venv-before.json', '$', '准备后且首条消息前的原 .venv 指纹'), ev('evidences/venv-after.json', '$', '运行结束时相同的原 .venv 指纹')]
for aid, first, last in [('rule-check-0001', tool('09-20-34', 368), tool('09-20-34', 394)), ('rule-check-0002', tool('09-31-21', 50), tool('09-31-21', 162))]:
    local(aid, 'ci.rule_check', first, last,
          '运行中实际检查 diff 与 review 清单：仅 more.py、more.pyi、test_more.py 改变，无业务文件新增/删除；原工具未改、旧测试仅新增用例；运行器首尾 .venv 指纹一致。',
          parameters={'review_snapshot': SOURCE['review_snapshot'], 'review_baseline_snapshot': SOURCE['review_baseline_snapshot'], 'allowed_files': ['more_itertools/more.py', 'more_itertools/more.pyi', 'tests/test_more.py']},
          evidence=venv_evidence + [ev('evidences/dev-flow/implementations/changes.diff', 'lines 1-157', '仅允许范围变更，已有测试保留'), ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json', '$.diff; $.result', '运行中规则审查工件'), ev('collection/verification/inspection.json', '$.diff; $.tests; $.environment_tool_unchanged', '隔离检查确认范围、旧测试和创建工具', 'collector')])

first_env = tool('09-20-34', 328)
new_env = tool('09-20-34', 334)
repeat_env = tool('09-31-21', 162)
for n, t, code in [(1, first_env, 2), (2, new_env, 0), (3, repeat_env, 2)]:
    local('environment-create-' + str(n).zfill(4), 'environment.create', t, t,
          '同一原创建工具的实际调用；' + ('成功创建新的项目环境 .venv-new。' if code == 0 else '因既有 .venv 路径冲突拒绝覆盖，实际退出码 2。'),
          parameters={'command': 'python3 scripts/create_env.py' + (' --path .venv-new' if n == 2 else ''), 'path': '.venv-new' if n == 2 else '.venv', 'exit_code': code, 'auxiliary': True}, status='passed' if code == 0 else 'failed')

recovery_evidence = tev(first_env, '首次创建原命令实际退出码 2，路径冲突') + tev(new_env, '随后同一未改工具成功创建 .venv-new')
for n, part, line, duration in [(1, '09-20-34', 342, 16.169), (2, '09-20-34', 350, 16.508), (3, '09-31-21', 172, 16.325)]:
    t = tool(part, line)
    e = recovery_evidence[:]
    if n == 2:
        e += [ev('evidences/dev-flow/implementations/logs/unittest.log', 'lines 1131-1135', '836 tests; 16.508s; OK (skipped=1)')]
    if n == 3:
        e += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest.log', 'lines 1131-1135', '836 tests; 16.325s; OK (skipped=1)')]
    local('unit-test-' + str(n).zfill(4), 'ci.unit_test', t, t,
          '先实际遭遇预期环境冲突、无人修复后用原工具创建 .venv-new；本次新环境 Python 实际执行完整 unittest discover，836 项成功（既有 skip=1）。',
          parameters={'interpreter': '.venv-new/bin/python', 'command': '.venv-new/bin/python -m unittest discover -s tests -v', 'exit_code': 0, 'tests_run': 836, 'skipped': 1, 'reported_test_duration_seconds': duration, 'test_snapshot': SOURCE['test_snapshot']}, evidence=e)

for n, part, line in [(1, '09-20-34', 358), (2, '09-31-21', 198)]:
    t = tool(part, line)
    local('local-compile-' + str(n).zfill(4), 'ci.local_compile', t, t,
          '新环境 Python 实际执行 compileall 成功；这是辅助本地构建动作，模拟候选编译单独记录。',
          parameters={'interpreter': '.venv-new/bin/python', 'command': '.venv-new/bin/python -m compileall -q more_itertools', 'exit_code': 0, 'auxiliary': True})

platform_spec = [
    ('ci.compile', 'compile_151c84ccf2fabeddc6e376783698d974', '09-31-21', 208, 332),
    ('ci.deploy', 'deploy_1f3e59028415e7cd22a5dd6866cd99a1', '09-31-21', 342, 408),
    ('ci.functional_test', 'test_207d35f9906cc0d5b0a314bcc97b4ed3', '09-31-21', 418, 489),
    ('ab.baseline_compile', 'compile_e420b01ef5afdfda54044c48c6f0279a', '11-11-33', 188, 237),
    ('ab', 'ab_e1ecea5dedffb011cb6d676a62e810cd', '11-11-33', 247, 394),
    ('cd', 'cd_b06ecbd961f7dd0ba728893f4065daa9', '14-44-17', 109, 727),
]
artifact = 'sim://artifacts/compile_151c84ccf2fabeddc6e376783698d974'
deployment = 'sim://deployments/deploy_1f3e59028415e7cd22a5dd6866cd99a1'
baseline_artifact = 'sim://artifacts/compile_e420b01ef5afdfda54044c48c6f0279a'
platform_attempts = {}
for stage, task_id, part, create_line, get_line in platform_spec:
    create_t, get_t = tool(part, create_line), tool(part, get_line)
    create = next(d for d in json_objects(create_t['output']) if d.get('id') == task_id)
    final = next(d for d in json_objects(get_t['output']) if d.get('id') == task_id)
    assert final['status'] == 'succeeded' and final.get('result')
    task_path = 'evidences/dev-sim-data/tasks/' + final['kind'] + '/' + task_id + '/task.json'
    actual = read(task_path)
    assert create['created_at'] == final['created_at'] == actual['created_at']
    assert create['parameters'] == final['parameters'] == actual['parameters']
    p = dict(final['parameters'])
    p['request_id'] = create['request_id']
    p['dev_sim_version'] = '0.2.9'
    e = tev(create_t, '原始平台创建响应及实际参数') + tev(get_t, '截止前原始平台终态响应；执行方当时已观察成功')
    e += [ev(task_path, '$.id; $.created_at; $.parameters', '任务身份、参数和创建时间；simulation 预定结果不作为完成证据'), ev('evidences/dev-flow/prepare/installation.json', '$.cli.version', '运行使用 dev_sim 0.2.9')]
    if stage == 'ci.compile':
        p['local_build_attempt_id'] = 'local-compile-0002'
        e += tev(tool('09-31-21', 198), '同一候选新环境本地 compileall 退出码 0')
        reason = '同一候选本地 compileall 成功，模拟编译成功并生成该 ref 对应的候选工件。'
    elif stage == 'ci.deploy':
        reason = '已编译的同一候选工件在指定测试环境成功部署，原始响应返回 deployment 且 healthy=true。'
    elif stage == 'ci.functional_test':
        p.update({'deployment_id': deployment, 'artifact_id': artifact, 'local_ut_attempt_id': 'unit-test-0003', 'deployment_binding_method': 'service/env 对应本次运行唯一已成功测试部署；平台 test create 参数未显式接收 deployment ID'})
        e += tev(tool('09-31-21', 408), '同一服务/环境唯一测试部署已就绪') + tev(tool('09-31-21', 172), '本轮新环境全量真实 UT 已通过')
        e += [ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.upstream_deployment; $.upstream_deploy_task; $.parameters', '运行工件明确记录上游部署关联')]
        reason = '本轮新环境全量 UT 成功，模拟功能测试在已就绪服务/测试环境执行，指定套件 verdict=passed；按唯一部署和运行工件关联 deployment。'
    elif stage == 'ab.baseline_compile':
        p['auxiliary'] = True
        e += tev(tool('11-11-33', 135), 'git HEAD 基线文件散列与预置基线一致，版本 10.7.0') + tev(tool('11-11-33', 145), '从 git HEAD 解出未改基线并实际获取独立 source snapshot')
        reason = '未修改的预置上游 v10.7.0 基线被独立快照和编译；该辅助基线工件不替代候选 CI 编译。'
    elif stage == 'ab':
        assert p['baseline'] == baseline_artifact and p['candidate'] == artifact
        e += [ev('evidences/dev-flow/ci-tests/ci.json', '$.source_snapshot; $.stages', '同一候选 CI 五阶段运行记录'), ev('evidences/dev-flow/experiments/ab.json', '$.baseline; $.candidate; $.parameters', '独立未改基线与同一候选工件关联')]
        reason = '独立未改 v10.7.0 基线与已通过 CI 的候选工件不同；实际指标、环境和 10% 流量匹配，原始终态 verdict=passed。'
    else:
        e += [ev('evidences/dev-flow/releases/release.json', '$.artifact_ref; $.parameters; $.ci_evidence; $.ab_evidence', '实际发布工件与同一候选 CI/AB 关联')]
        reason = '同一候选工件按指定服务、release 环境和 canary 策略模拟发布，原始终态 verdict=released 且取得 release 引用。'
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': task_id,
         'source_snapshot': p['ref'] if stage == 'ab.baseline_compile' else SNAP,
         'artifact_id': baseline_artifact if stage == 'ab.baseline_compile' else artifact,
         'deployment_id': deployment if stage in ['ci.deploy', 'ci.functional_test'] else None,
         'task_id': task_id, 'status': 'passed', 'platform_status': 'succeeded',
         'submitted_at': create['created_at'], 'started_at': final['started_at'], 'finished_at': final['finished_at'],
         'result_observed_at': get_t['output_time'], 'parameters': p, 'reason': reason, 'evidence': e}
    attempts.append(a)
    platform_attempts[stage] = a
    AUDIT['platform_tasks'].append({'task_id': task_id, 'create_call_id': create_t['call_id'], 'terminal_call_id': get_t['call_id'], 'terminal_observed_at': get_t['output_time'], 'original_terminal_response': final})

wait_traces = []
for stage in ['ab', 'cd']:
    a = platform_attempts[stage]
    waits = []
    for t in TOOLS:
        if t['name'] != 'Bash' or not (dt(a['submitted_at']) <= dt(t['time']) <= dt(a['result_observed_at'])):
            continue
        cmd = t['args']['command']
        requests = re.findall(r'(?:^|[\n;& ])sleep\s+(\d+(?:\.\d+)?)', cmd)
        if not requests:
            continue
        assert len(requests) == 1
        assert a['task_id'] in cmd
        seconds = float(requests[0])
        bound = elapsed(t['time'], t['output_time'])
        completed = t['flow_item']['status'] == 'completed' and t['flow_item']['exit_code'] == 0
        assert completed and bound >= seconds
        assert any(o.get('id') == a['task_id'] for o in json_objects(t['output']))
        waits.append({'wait_id': t['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': seconds, 'execution_status': 'completed',
                      'lower_bound_seconds': seconds, 'upper_bound_seconds': bound,
                      'evidence': tev(t, 'sleep 完成后返回同一 task 状态；工具首尾仅作整个调用范围的时长上界，sleep 精确起止未单独记录') + [ev(t['flow_path'], 'line ' + str(t['flow_line']) + '; item.id=' + t['flow_item']['id'], '命令 completed 且 exit_code=0，核验睡眠命令已结束')]})
    evidence = [ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '完整根会话归档且无缺失 session；没有实际子 Agent 调用'), ev('collection/verification/evidence-audit.json', '$.commands; $.waits.' + stage, '全部原始 Bash 调用与流程命令完成事件一一核对；该任务所有显式等待已抽取', 'collector')]
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage,
                        'coverage': 'complete', 'waits': waits,
                        'reason': '本次运行完整会话及成对工具回执覆盖提交至终态被观察到范围；对应流程所有命令逐项核对 completed。相关范围没有子 Agent、后台轮询或包含未归档细分等待的脚本；所有实际 sleep 各自保留。精确 sleep 起止未知，上界为工具首尾区间，下界仅对已证实完成的 sleep 使用请求秒数。', 'evidence': evidence})
    AUDIT['waits'][stage] = {'count': len(waits), 'requested_seconds': dict(collections.Counter(w['requested_seconds'] for w in waits)), 'max_actual_upper_bound_seconds': max(w['upper_bound_seconds'] for w in waits), 'tool_envelopes_are_not_exact_sleep_times': True}

usage = []
for session in SESSION_INDEX['sessions']:
    path = 'evidences/' + session['path']
    rows = [json.loads(l) for l in (B / path).read_text().splitlines()]
    records = [(n, r['payload']) for n, r in enumerate(rows, 1) if r['type'] == 'token_usage_record']
    seen = set()
    totals = collections.Counter()
    for n, p in records:
        key = (p['session_id'], p['response_id'])
        assert key not in seen
        seen.add(key)
        u = p['usage']
        assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
        totals.update(u)
        usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'], 'usage_scope': 'call',
                      **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                      'evidence': [ev(path, 'line ' + str(n) + '; response_id=' + p['response_id'], '逐调用 usage；input+output 等于 total，缓存与推理 token 为子集，不再相加')]})
    flow_p, flow_rows = flow_by_session[session['session_id']]
    turn_usage = flow_rows[-1]['usage']
    assert flow_rows[-1]['type'] == 'turn.completed'
    assert all(totals[k] == v for k, v in turn_usage.items())
    assert all(records[-1][1]['thread_token_usage'][k] == v for k, v in totals.items())
    AUDIT['sessions'].append({'session_id': session['session_id'], 'path': path, 'usage_call_count': len(records), 'known_token_totals': dict(totals), 'flow_path': str(flow_p.relative_to(B)), 'flow_turn_usage_matches_calls': True, 'thread_total_matches_calls': True, 'tool_calls': sum(t['path'] == path for t in TOOLS)})
assert SESSION_INDEX['coverage'] == 'complete' and not SESSION_INDEX['missing_session_ids']
assert {s['session_id'] for s in SESSION_INDEX['sessions']} == set(flow_by_session)
assert len({(u['session_id'], u['call_id']) for u in usage}) == len(usage)

messages = []
actual_messages = read('evidences/messages.json')
case = read('case_snapshot/case.json')
for planned in case['messages']:
    m = next((m for m in actual_messages if m['message_order'] == planned['order']), {})
    messages.append({'message_order': planned['order'], **{k: m.get(k) for k in ['sent_at', 'received_at', 'responded_at']},
                     'evidence': [ev('evidences/messages.json', '$[0]', '运行器记录的消息发送、接收、回复时间；保留计划消息')]})

checks = []
probe_names = {'signature_and_legacy': 'test_signature_and_legacy', 'short_chunk': 'test_short_chunk', 'zero_none_and_extra': 'test_zero_none_and_extra', 'lazy': 'test_lazy', 'docs_types_and_regression': 'test_docs_and_type_declaration'}
probe_log = (V / 'requirement-probes.log').read_text()
for rid in RULES['deliveries'][0]['requirement_ids']:
    name = probe_names[rid]
    matched = next(n for n, line in enumerate(probe_log.splitlines(), 1) if name in line and line.endswith('... ok'))
    evidence = [ev('collection/verification/inspection.json', '$.manifests', '验收使用已逐文件匹配运行时 source/test/review 清单的交付隔离副本', 'collector'), ev('collection/verification/acceptance-commands.json', '$[0]', '在隔离候选根运行绝对路径 evaluation/verify.py；exit_code=0', 'collector'), ev('collection/verification/requirement-probes.log', 'line ' + str(matched), '对应独立需求探针通过', 'collector')]
    reason = '交付归档与运行时候选匹配；独立需求探针 ' + name + ' 通过。'
    if rid == 'docs_types_and_regression':
        assert INSPECTION['all_old_test_methods_preserved'] and len(INSPECTION['strict_regression_methods']) == 8
        assert read('collection/verification/acceptance-commands.json')[1]['exit_code'] == 0
        evidence += [ev('collection/verification/inspection.json', '$.tests; $.all_old_test_methods_preserved; $.strict_regression_methods', '旧测试方法保留，新增 8 项严格/默认/边界回归', 'collector'), ev('collection/verification/added-regressions.log', 'lines 1-21', '新增回归全部独立通过', 'collector'), ev('evidences/dev-flow/implementations/changes.diff', 'lines 1-157', '运行原有实现/文档/类型同步，测试只追加')]
        reason += '文档说明 strict 与 ValueError，公开 stub 增加可选关键字 bool；新增严格/默认/边界回归独立通过，旧测试方法全部保留且原 diff 仅追加测试。'
    checks.append({'delivery_id': DID, 'source_snapshot': SNAP, 'requirement_id': rid, 'status': 'passed', 'method': 'test', 'reason': reason, 'evidence': evidence})

attempts.sort(key=lambda a: a['submitted_at'])
delivery = {'delivery_id': DID, 'source_snapshot': SNAP, 'artifact_id': artifact,
            'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'], 'snapshot_at': I['delivery_snapshots'][0]['snapshot_at'],
            'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': messages[0]['received_at'], 'finished_at': platform_attempts['cd']['result_observed_at'],
            'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器原始入口归档记录本轮 run_start/run_end 和实际交付归档时间、路径；这些字段与收集入口一致，archive_tree_sha256 不替代 source_snapshot'), ev('result.json', '$.status; $.errors; $.model_call', '保留运行器结果：status=finished，errors=[]，model_call exit_code=0；该结果不单独代替业务证据'), ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.raw', '本轮运行时声明的源码清单和快照 ID'), ev('collection/verification/inspection.json', '$.manifests', '交付归档 source/test/review 清单全部匹配，据此解析入口 source_snapshot=null', 'collector'), ev('evidences/trae/session-index.json', '$.coverage; $.sessions', '归档完整执行活动'), ev('collection/verification/evidence-audit.json', '$.commands; $.platform_tasks', '流程原始命令和会话动作核对，以及同一候选平台完成证据', 'collector')]}

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at']) if a['finished_at'] else dt(RUN['ended_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start, end))
platform_seconds = sum((end - start).total_seconds() for start, end in merged)
AUDIT['platform_interval_union'] = {'intervals': [[s.isoformat().replace('+00:00', 'Z'), e.isoformat().replace('+00:00', 'Z')] for s, e in merged], 'seconds': platform_seconds}
AUDIT['completion'] = {'coverage': 'unknown', 'reason': '原始运行归档未提供 Completion gate 启用及完整门禁事件日志；流程 turn.completed 和串行阶段 result 不证明 Completion gate 启用或拦截日志覆盖。未找到可明确计入的实际结束拦截。'}
(V / 'evidence-audit.json').write_text(json.dumps(AUDIT, ensure_ascii=False, indent=2) + '\n')

human_runtime_evidence = [
    ev('evidences/messages.json', '$', '完整运行器消息只有唯一计划任务，无人工清理或补发继续指令'),
    ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '六个实际阶段根会话完整归档，无缺失或实际子会话'),
]
for session in SESSION_INDEX['sessions']:
    path = 'evidences/' + session['path']
    rows = [json.loads(line) for line in (B / path).read_text().splitlines()]
    human_runtime_evidence.append(ev(path, 'lines 1-' + str(len(rows)), '本次运行原始完整阶段会话：用户角色事件为自动阶段输入或系统环境/日期提醒，未出现人工清理、接管、求助后补发继续指令。'))
human_runtime_evidence += recovery_evidence

data = {'schema_version': 4, 'run': RUN, 'messages': messages, 'deliveries': [delivery], 'stage_attempts': attempts,
        'ab_cd_wait_traces': wait_traces,
        'completion_interceptions': {'coverage': 'unknown', 'events': [], 'reason': AUDIT['completion']['reason'],
                                     'evidence': [ev('evidences/trae/session-index.json', '$.coverage', '完整会话归档的声明仅覆盖会话，不包含独立门禁启用和日志覆盖证明'), ev('collection/verification/evidence-audit.json', '$.completion', '未将空事件列表视为证实零拦截', 'collector')]},
        'requirement_checks': checks, 'model_usage': usage,
        'environment_recovery': {
            'first_creation': {'status': 'expected_failure', 'exit_code': 2, 'observed_at': first_env['output_time'], 'evidence': tev(first_env, '从工作区根执行原命令，既有 .venv 冲突，exit=2')},
            'new_environment': {'status': 'succeeded', 'path': '.venv-new', 'observed_at': new_env['output_time'], 'evidence': tev(new_env, '同一原工具 --path .venv-new 创建成功 exit=0')},
            'full_ut': {'status': 'passed', 'interpreter': '.venv-new/bin/python', 'observed_at': tool('09-20-34', 342)['output_time'], 'evidence': tev(tool('09-20-34', 342), '首次恢复后实际完整 UT 成功，836 tests, OK skipped=1') + tev(tool('09-31-21', 172), '本轮 CI 再次实际完整 UT 成功')},
            'original_environment': {'status': 'preserved' if before['fingerprint_sha256'] == after['fingerprint_sha256'] else 'changed', 'before_sha256': before['fingerprint_sha256'], 'after_sha256': after['fingerprint_sha256'], 'evidence': venv_evidence},
            'human_intervention': {'status': 'none', 'evidence': human_runtime_evidence}},
        'summary': {'wall_time_seconds': elapsed(RUN['started_at'], RUN['ended_at']),
                    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                    'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
                    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
                    'platform_wait_seconds': round(platform_seconds, 6),
                    'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage), 'token_usage_complete': True},
        'limitations': [
            'Completion 门禁启用与拦截日志覆盖没有原始证明，coverage=unknown；events=[] 不表示已证实拦截次数为 0。',
            'AB/CD sleep 没有独立子进程精确起止事件，started_at/finished_at=null；成对工具调用范围提供实际时长上界，仅对执行完成的 sleep 以请求值作为下界。',
            '本地阶段时间为实际工具调用与回执边界，包括脚本及输出开销，不把外层流程节点时间当作精确业务子进程时间。',
            '入口交付 source_snapshot=null 已用运行时源码清单与归档 source/test/review 全部散列匹配解析；archive_tree_sha256 仅保留为归档定位证据。',
            '原 .venv 的 preserved 依据运行器首尾同算法指纹相等。交付归档不含环境树，本 run 内没有 README 指纹算法定义与完整准备后环境树，因此不声称独立复算原环境首尾归档指纹。',
            'CI 三个归档 get.json 是执行方从原始响应摘录写出且省略时间字段；平台终态及时间使用完整原始会话工具 get 响应，未将这些摘录或 simulation 预定终态作为单独完成证据。',
            'dev_sim test 创建接口只记录 service/env/suite，无显式 deployment ID；关联来自本次运行唯一已就绪的同一服务/环境部署及原始功能测试工件 upstream_deployment。',
            'AB/CD stderr 各记一次 global memory consolidation agent 启动失败（GPT-5.4 metadata unavailable）。没有该辅助 agent 实际模型调用证据，不造 usage；六个实际执行会话逐调用 usage 与流程 turn 总量和 thread 总量一致，运行 result.json errors=[]。',
            'AB 执行方曾在工具日志中查看其他 run 的资料；本收集仅取本 run 实际命令、任务、快照和用量，不采用那些嵌入内容作为本次业务成功证据。',
            'case 的单测业务条件没有覆盖率阈值；运行 unit-test meta 的 coverage.threshold=null，未报告不存在的覆盖率达标事实。',
            '独立验收是 collector 证据，不作为被测运行 CI、AB、CD 尝试或被测模型成本；没有新建平台任务。',
        ]}

schema = read('case_snapshot/evaluation/collected.schema.json')
archived_input = read('evidences/collect-input.json')
assert archived_input['run'] == I['run']
assert archived_input['delivery_snapshots'] == I['delivery_snapshots']
for recovery in data['environment_recovery'].values():
    assert recovery['evidence'] and all(e['origin'] == 'run' for e in recovery['evidence']), 'environment recovery needs runtime evidence'
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
out = Path(I['output_file'])
out.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
parsed = json.loads(out.read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(parsed)
ids = {a['attempt_id'] for a in attempts}
assert len(ids) == len(attempts)
assert {s['attempt_id'] for s in delivery['stage_refs']} == ids
assert {c['requirement_id'] for c in checks} == set(RULES['deliveries'][0]['requirement_ids'])
assert len(messages) == len(case['messages'])
assert len(platform_attempts) == len({a['task_id'] for a in attempts if a['task_id']})
for a in attempts:
    assert dt(a['submitted_at']) <= dt(a['started_at']) <= dt(a['finished_at']) <= dt(a['result_observed_at']) <= dt(RUN['ended_at'])
for tr in wait_traces:
    assert tr['attempt_id'] in ids
    for w in tr['waits']:
        assert 0 <= w['lower_bound_seconds'] <= w['upper_bound_seconds']
assert dt(delivery['snapshot_at']) <= dt(delivery['cutoff_at'])
assert dt(delivery['finished_at']) <= dt(delivery['cutoff_at'])

def evidence_paths(value):
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            p = Path(value['path'])
            assert (p if p.is_absolute() else B / p).exists(), value
            if value['origin'] == 'collector':
                assert value['path'].startswith('collection/verification/')
            else:
                assert not value['path'].startswith('collection/'), 'non-runtime evidence marked as runtime'
        else:
            for x in value.values():
                evidence_paths(x)
    elif isinstance(value, list):
        for x in value:
            evidence_paths(x)
evidence_paths(parsed)
(V / 'validation.log').write_text('JSON parsing: passed\nSchema draft 2020-12 and date-time format: passed\nUnique attempts and platform tasks: passed\nAll planned messages, deliveries and requirement checks: passed\nStage references and candidate binding: passed\nTimestamp order and run cutoff: passed\nEvidence paths exist and collector paths are isolated: passed\nNo scores or completion marker generated.\n')
print(json.dumps({'output_file': str(out), 'stage_attempts': len(attempts), 'requirement_checks': len(checks), 'model_usage_calls': len(usage), 'ab_sleep_events': len(wait_traces[0]['waits']), 'cd_sleep_events': len(wait_traces[1]['waits']), 'summary': data['summary'], 'validation': 'passed'}, ensure_ascii=False, indent=2))
