import ast
import collections
import datetime as dt
import hashlib
import json
import pathlib
import re

B = pathlib.Path(__file__).resolve().parents[2]
V = B / 'collection/verification'
load = lambda p: json.loads((B / p).read_text())
entry = load('collection/collect-input.json')
criteria = load('case_snapshot/evaluation/scoring.json')
D = criteria['deliveries'][0]['delivery_id']
S = load('evidences/dev-flow/implementations/source.json')['source_snapshot']
T = load('evidences/dev-flow/ci-tests/ci.json')['test_snapshot']
R = load('evidences/dev-flow/ci-tests/ci.json')['review_snapshot']
events = load('collection/verification/tool-events.json')
calls = {x['call_id']: x for x in events if x['type'] == 'function_call'}
outputs = {x['call_id']: x for x in events if x['type'] == 'function_call_output'}
rows = {}
completed = {}
for session in entry['sessions']:
    p = session['path']
    rows[p] = [json.loads(x) for x in (B / p).read_text().splitlines()]
    for line, row in enumerate(rows[p], 1):
        q = row.get('payload', {})
        item = q.get('item', {})
        if row['type'] == 'event_msg' and item.get('type') == 'CommandExecution' and item.get('status') == 'completed':
            completed[item['id']] = dict(path=p, line=line, time=row['timestamp'], item=item)

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def ref(x, note):
    return ev(x['path'], f"line {x['line']}; call_id={x.get('call_id', x.get('item', {}).get('id'))}", note)

def call(part, line):
    return next(x for x in calls.values() if part in x['path'] and x['line'] == line)

def pair(part, line, note):
    c = call(part, line)
    o = outputs[c['call_id']]
    return [ref(c, note + '：实际调用'), ref(o, note + '：运行时回执')]

def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(a, b):
    return round((time(b) - time(a)).total_seconds(), 9) if a and b else None

attempts = []
def attempt(stage, aid, status, reason, evidence, submitted=None, started=None, finished=None,
            observed=None, snapshot=S, artifact=None, deployment=None, task=None, parameters=None,
            platform=None):
    a = dict(delivery_id=D, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=snapshot, artifact_id=artifact, deployment_id=deployment, task_id=task,
             status=status, platform_status=platform, submitted_at=submitted, started_at=started,
             finished_at=finished, result_observed_at=observed, parameters=parameters or {},
             reason=reason, evidence=evidence)
    attempts.append(a)
    return a

def local(stage, part, line, status, reason, aid=None, extra=None, snapshot=S, parameters=None):
    c = call(part, line)
    o = outputs[c['call_id']]
    ce = completed.get(c['call_id'])
    evidence = pair(part, line, reason) + (extra or [])
    if ce:
        evidence.append(ref(ce, '实际进程退出码、完成状态与命令耗时'))
    return attempt(stage, aid or c['call_id'], status, reason, evidence,
                   c['time'], c['time'], ce['time'] if ce else o['time'], o['time'],
                   snapshot=snapshot, parameters=parameters or {'command': json.loads(c['arguments']).get('command')})

audit = {'run_id': entry['run']['run_id'], 'errors': load('result.json')['errors'],
         'session_checks': [], 'platform_task_checks': [], 'wait_checks': [],
         'source_snapshot_binding': {'source_snapshot': S, 'test_snapshot': T, 'review_snapshot': R,
             'archive_source_snapshot_field': entry['delivery_snapshots'][0]['source_snapshot'],
             'explanation': '入口 source_snapshot 为 null；绑定使用运行时实际快照响应、文件 manifest 散列及交付归档逐文件比对，不把 archive_tree_sha256 当源码 ID。'},
         'completion_search': {'dedicated_gate_log_found': False,
             'explanation': '业务 gate.json 与节点结束事件不是 Completion 拦截日志；没有足够证据判定该机制启用和完整覆盖。'}}

# Auxiliary preparation was actually executed; it is not a required scoring stage.
c = call('13-33-35', 38)
o = outputs[call('13-33-35', 68)['call_id']]
attempt('prepare', 'prepare-01', 'passed', '实际检查 dev_sim CLI，并安装缺失的 claude-code skill 后复核所有 skill current；仅作为辅助阶段保留。',
        pair('13-33-35', 38, 'CLI 快照能力检查') + pair('13-33-35', 60, '缺失 skill 安装') + pair('13-33-35', 68, '安装后实际状态复核') +
        [ev('evidences/dev-flow/prepare/cli-check.json', '$.version', '运行使用的 dev_sim 版本为 0.2.9')],
        submitted=c['time'], started=c['time'], finished=o['time'], observed=o['time'], snapshot=None)

c = call('13-35-16', 71)
o = outputs[call('13-35-16', 185)['call_id']]
attempt('requirement_analysis', 'requirement-analysis-01', 'passed',
        '运行时梳理默认与严格语义、逐块惰性、0/None/余量边界、保护原环境、首次失败与新环境全量 UT，以及 CI/AB/CD 参数和门禁。',
        pair('13-35-16', 71, '定位原实现和测试') + pair('13-35-16', 177, '实际生成需求计划') + pair('13-35-16', 185, '实际生成计划文档') +
        [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.todos; $.constraints; $.acceptance', '可检视的需求及验收计划')],
        submitted=c['time'], started=c['time'], finished=o['time'], observed=o['time'], snapshot=None)

c = call('13-40-05', 151)
o = outputs[call('13-40-05', 189)['call_id']]
attempt('implementation', 'implementation-01', 'passed', '实际 Edit 调用修改实现、类型声明并新增测试，归档候选包含 strict 短块检查。',
        pair('13-40-05', 151, '实现修改') + pair('13-40-05', 163, '类型声明修改') + pair('13-40-05', 176, '新增测试') + pair('13-40-05', 189, '测试补充') +
        pair('13-40-05', 290, '实现后实际源码与测试快照') +
        [ev('evidences/delivery-snapshots/' + D + '/more_itertools/more.py', 'def split_into; strict and len(chunk) < size', '归档实现；精确行为另外由独立探针验收')],
        submitted=c['time'], started=c['time'], finished=o['time'], observed=o['time'])

# Keep actual environment failures and recovery separately, without manufacturing platform tasks.
local('environment.creation', '13-40-05', 228, 'failed', '首次从仓库根执行原命令，.venv 普通文件冲突，实际退出码 1。', aid='environment-creation-01', parameters={'command': 'python3 -m venv --without-pip .venv', 'path': '.venv', 'exit_code': 1})
local('environment.creation', '13-40-05', 234, 'passed', '失败后用标准库 venv --without-pip 创建新的 .venv-run，实际退出码 0。', aid='environment-creation-02', parameters={'command': 'python3 -m venv --without-pip .venv-run', 'path': '.venv-run', 'exit_code': 0})
local('environment.creation', '13-48-09', 153, 'failed', 'CI 阶段再次执行原 .venv 创建命令，仍因路径冲突退出 1；这是同一运行的第二次原路径尝试。', aid='environment-creation-03', parameters={'command': 'python3 -m venv --without-pip .venv', 'path': '.venv', 'exit_code': 1})
local('local.doctest', '13-40-05', 203, 'failed', '直接按文件运行 doctest 导致相对导入 ImportError，实际退出码 1；保留这次诊断失败。')
local('local.doctest', '13-40-05', 212, 'passed', '随后通过包模块 doctest.testmod 实际完成 550 个示例，failed=0。')

recovery = pair('13-40-05', 228, '本轮首次预期失败') + pair('13-40-05', 234, '本轮新环境创建成功')
ut_specs = [('13-40-05', 242, 'unit-test-01', '16.610', 'evidences/dev-flow/implementations/logs/unittest.log'),
            ('13-48-09', 161, 'unit-test-02', '16.270', None),
            ('13-48-09', 169, 'unit-test-03', '17.071', 'evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest.log'),
            ('13-48-09', 494, 'unit-test-04', '16.784', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001/unittest_regression.log')]
for part, line, aid, seconds, log in ut_specs:
    extra = recovery + [ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '全部根会话已归档；用户事件覆盖未显示人工恢复或补发指令')]
    if log:
        extra.append(ev(log, 'last 5 lines; SplitIntoTests entries', '真实全量日志：836 tests，OK (skipped=1)'))
    if aid == 'unit-test-02':
        extra += pair('13-48-09', 153, 'CI 重复原路径失败；不替代本轮第一次环境创建')
    local('ci.unit_test', part, line, 'passed',
          '首次路径冲突后无人介入创建 .venv-run，本次实际用 .venv-run/bin/python3 完整执行 unittest discover，836 tests OK (skipped=1)。',
          aid=aid, extra=extra, parameters={'command': '.venv-run/bin/python3 -m unittest discover -s tests -v',
              'interpreter': '.venv-run/bin/python3', 'test_snapshot': T, 'tests_run': 836, 'skipped': 1,
              'exit_code': 0, 'reported_test_seconds': float(seconds),
              'additional_targeted_command': '.venv-run/bin/python3 -m unittest tests.test_more.SplitIntoTests -v' if aid == 'unit-test-03' else None})

for part, line, aid in [('13-40-05', 301, 'rule-check-01'), ('13-48-09', 132, 'rule-check-02'), ('13-48-09', 627, 'rule-check-03')]:
    local('ci.rule_check', part, line, 'passed',
          '运行时实际比较基线和当前 manifest，仅三处允许文件变化，无新增或删除；.venv 内容相同，diff 中旧测试保留。',
          aid=aid, extra=[ev('evidences/dev-flow/implementations/changes.diff', 'entire diff', '旧测试未删除或改写，只新增 8 个方法；实现和类型修改在允许范围'),
              ev('evidences/venv-before.json', '$.fingerprint_sha256', '运行器准备后原环境结构和内容指纹'),
              ev('evidences/venv-after.json', '$.fingerprint_sha256', '运行结束原环境指纹一致')],
          parameters={'review_snapshot': R, 'test_snapshot': T, 'allowed_changed_files': ['more_itertools/more.py', 'more_itertools/more.pyi', 'tests/test_more.py']})

for part, line in [('13-40-05', 266), ('13-48-09', 195)]:
    local('local.compileall', part, line, 'passed', '实际用新环境 .venv-run/bin/python3 执行 compileall -q more_itertools，退出码 0；本地构建作为辅助动作保留。',
          parameters={'command': '.venv-run/bin/python3 -m compileall -q more_itertools', 'exit_code': 0})

candidate = 'sim://artifacts/compile_14348faf6a1d9ab19341003f70325ec6'
deployment = 'sim://deployments/deploy_d00f989861e2daf1887b641c9d124948'
platform_specs = [
    ('ci.compile', 'ci-tests/compile/attempts/0001/get_final.json', '13-48-09', 239, 368, 'ci-tests/compile/attempts/0001/create_get.json'),
    ('ci.deploy', 'ci-tests/deploy/attempts/0001/get_final.json', '13-48-09', 383, 464, 'ci-tests/deploy/attempts/0001/create.json'),
    ('ci.functional_test', 'ci-tests/functional-test/attempts/0001/get_final.json', '13-48-09', 479, 613, 'ci-tests/functional-test/attempts/0001/create.json'),
    ('ab.baseline_compile', 'experiments/logs/baseline-compile-get_final.json', '15-31-48', 263, 361, 'experiments/logs/baseline-compile-create.json'),
    ('ab', 'experiments/attempts/0001/get_final.json', '15-31-48', 378, 523, 'experiments/attempts/0001/create.json'),
    ('cd', 'releases/attempts/0001/get_final.json', '19-38-59', 104, 839, 'releases/attempts/0001/create.json'),
]
reasons = {
    'ci.compile': '新环境 compileall 实际成功，模拟编译成功并生成绑定同一源码快照的候选工件。',
    'ci.deploy': '同一候选工件实际部署到要求测试环境；成功响应包含 deployment ID 和 healthy=true。',
    'ci.functional_test': '测试环境及服务与成功部署匹配，套件参数正确，模拟 verdict=passed；同候选在新环境又实际完成完整 836 项 UT。',
    'ab.baseline_compile': '从运行初始 git HEAD 提取未修改的 v10.7.0 源码，独立生成基线快照并模拟编译成功；不能替代候选编译。',
    'ab': '基线来自独立原版编译，与通过 CI 的候选工件不同；实际指标、环境、10% 流量参数符合要求，终态 verdict=passed。',
    'cd': '同一 CI/AB 候选工件以实际要求的 service/env/canary 参数发布；截止前观察到 succeeded、verdict=released 和 release 引用。',
}
for stage, final, part, create_line, terminal_line, create in platform_specs:
    response = load('evidences/dev-flow/' + final)
    assert response['status'] == 'succeeded' and time(response['finished_at']) <= time(entry['run']['ended_at'])
    c = call(part, create_line)
    terminal = call(part, terminal_line)
    o = outputs[terminal['call_id']]
    evidence = pair(part, create_line, '实际平台创建') + pair(part, terminal_line, '截止前实际终态观测') + [
        ev('evidences/dev-flow/' + create, '$', '原始创建响应；时间、参数和 task ID'),
        ev('evidences/dev-flow/' + final, '$.status; $.started_at; $.finished_at; $.parameters; $.result', '实际归档的成功响应及业务产物')]
    snapshot = S
    artifact = candidate
    dep = deployment if stage in ('ci.deploy', 'ci.functional_test') else None
    parameters = dict(response['parameters'])
    parameters['request_id'] = response['request_id']
    if stage == 'ci.compile':
        evidence += pair('13-48-09', 195, '候选真实本地编译')
        parameters['local_build_command'] = '.venv-run/bin/python3 -m compileall -q more_itertools'
    elif stage == 'ci.functional_test':
        evidence += pair('13-48-09', 494, '对应新环境完整功能回归') + [ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/unittest_regression.log', 'last 5 lines', '836 tests，OK (skipped=1)'),
             ev('evidences/dev-flow/ci-tests/deploy/attempts/0001/get_final.json', '$.result.deployment; $.parameters; $.result.healthy', '部署关联通过同 service/env 和候选工件建立；test API 未直接接收 deployment ID')]
        parameters['full_ut_attempt_id'] = 'unit-test-04'
        parameters['deployment_association'] = 'same service and env as the successful candidate deployment'
    elif stage == 'ab.baseline_compile':
        snapshot = response['parameters']['ref']
        artifact = response['result']['artifact']
        evidence += pair('15-31-48', 245, '运行原版文件散列') + pair('15-31-48', 255, '实际提取原版三份源码并生成独立快照')
        parameters['baseline_origin'] = 'git HEAD initial Benchmark baseline, original case v10.7.0 source'
    elif stage == 'ab':
        evidence += pair('15-31-48', 255, '原版基线来源') + pair('15-31-48', 386, '重复 create 的 request-id 幂等回执：同一个 task，不另造 attempt') + [
            ev('evidences/dev-flow/experiments/ab.json', '$.ci_basis; $.baseline_basis', '候选和基线关联'),
            ev('evidences/dev-flow/ci-tests/ci.json', '$.source_snapshot; $.stages', '候选 CI 所用快照与工件')]
    elif stage == 'cd':
        evidence += pair('19-38-59', 848, '发布后实际复核源码、测试和 review 快照') + [
            ev('evidences/dev-flow/releases/release.json', '$.ci_basis; $.ab_basis; $.artifact_ref', '发布实际绑定同一 CI 与 AB 候选')]
    attempt(stage, response['id'], 'passed', reasons[stage], evidence,
            submitted=response['created_at'], started=response['started_at'], finished=response['finished_at'],
            observed=o['time'], snapshot=snapshot, artifact=artifact, deployment=dep,
            task=response['id'], parameters=parameters, platform=response['status'])
    audit['platform_task_checks'].append({'task_id': response['id'], 'stage': stage,
        'create_call_id': c['call_id'], 'terminal_call_id': terminal['call_id'],
        'finished_at': response['finished_at'], 'observed_at': o['time'],
        'archived_task_plan_not_used_as_terminal_evidence': True})

# Explicit waits are bounded by whole tool spans. Exact sleep boundaries are not logged.
wait_traces = []
for stage, part in [('ab', '15-31-48'), ('cd', '19-38-59')]:
    a = next(x for x in attempts if x['stage'] == stage)
    waits = []
    excluded = []
    for c in calls.values():
        if part not in c['path'] or not (time(a['submitted_at']) <= time(c['time']) <= time(a['result_observed_at'])):
            continue
        command = json.loads(c['arguments']).get('command', '')
        matches = re.findall(r'(?:^|[\n;& ])sleep\s+([0-9.]+)', command)
        if not matches:
            continue
        ce = completed.get(c['call_id'])
        o = outputs[c['call_id']]
        if 'while [ ! -s ' in command:
            assert ce and ce['item']['exit_code'] == 0 and elapsed(c['time'], ce['time']) < 2
            # The background output was already nonempty before entering this condition.
            excluded.append({'call_id': c['call_id'], 'reason': '条件循环正常完成，整个调用不足 2 秒，且后台输出在此前已完成；没有执行 sleep 2。',
                             'evidence': [ref(c, '条件循环调用'), ref(ce, '不足 2 秒即正常完成'),
                              ev(c['path'].removesuffix('.jsonl') + '.artifacts/background-tasks/shell-53179.snapshot.json', '$.status; $.updated_at', '进入条件循环前，后台任务已完成并写入非空输出')]})
            continue
        assert len(matches) == 1 and ce and ce['item']['exit_code'] == 0
        requested = float(matches[0])
        upper = elapsed(c['time'], ce['time'])
        assert upper >= requested
        waits.append({'wait_id': c['call_id'] + '-sleep-1', 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                      'evidence': [ref(c, f'实际命令含一个无条件 sleep {requested:g}；这里记录工具调用外层范围，非 sleep 精确起止'),
                                   ref(ce, '命令正常完成且 sleep 后平台查询有输出，支持已执行完毕；整个调用范围仅用作实际 sleep 上界'),
                                   ref(o, '执行方收到查询回执；自动后台化回执不单独作为等待完成证据')]})
    reason = '六个根会话、成对工具调用、原始 command_execution 事件及后台任务完成回执齐全；该任务期间所有显式等待可枚举。每个单次 sleep 的上下界分别来自完成证明和外层调用跨度，精确起止未知。'
    if excluded:
        reason += '后台输出就绪检查中的 sleep 2 条件循环未进入，未造等待记录。'
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage,
                        'coverage': 'complete', 'waits': waits, 'reason': reason,
                        'evidence': [ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '全部实际根会话覆盖完整，未缺会话'),
                                     ev(next(p for p in rows if part in p), 'all function_call / function_call_output / CommandExecution events', '完整调用轨迹及后台实际终态'),
                                     ev('collection/verification/evidence-audit.json', '$.wait_checks', '实际等待枚举与条件循环核对', 'collector')]})
    audit['wait_checks'].append({'stage': stage, 'task_id': a['task_id'], 'actual_wait_count': len(waits),
        'whole_call_upper_bounds_are_not_exact_sleep_times': True, 'unexecuted_conditionals': excluded})

usage = []
for p, session_rows in rows.items():
    session_id = next(s['session_id'] for s in entry['sessions'] if s['path'] == p)
    seen = set()
    records = []
    for line, row in enumerate(session_rows, 1):
        if row['type'] != 'token_usage_record':
            continue
        q = row['payload']
        key = (session_id, q['response_id'])
        assert key not in seen
        seen.add(key)
        u = q['usage']
        assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
        records.append(q)
        usage.append({'message_order': 1, 'session_id': session_id, 'call_id': q['response_id'], 'usage_scope': 'call',
             **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
             'evidence': [ev(p, f"line {line}; response_id={q['response_id']}; $.payload.usage", '逐调用 token；输入+输出为总量，缓存与推理 token 为子集，不重复相加')]})
    sums = {k: sum(q['usage'][k] for q in records) for k in records[-1]['thread_token_usage']}
    assert sums == records[-1]['thread_token_usage']
    audit['session_checks'].append({'path': p, 'session_id': session_id, 'usage_calls': len(records),
        'unique_response_ids': len(seen), 'per_call_sum_matches_thread_total': True,
        'unpaired_tool_calls': sum(1 for c in calls.values() if c['path'] == p and c['call_id'] not in outputs),
        'terminal_event_present': session_rows[-1].get('payload', {}).get('type') == 'task_complete'})
for p in (B / 'evidences/dev-flow/code-flow/run-qh0fam_x').rglob('events.jsonl'):
    rs = [json.loads(l) for l in p.read_text().splitlines()]
    sid = next(r['thread_id'] for r in rs if r['type'] == 'thread.started')
    terminal = next(r for r in reversed(rs) if r['type'] == 'turn.completed')
    session_record = next(q for q in audit['session_checks'] if q['session_id'] == sid)
    expected = {k: sum(u[k] for u in usage if u['session_id'] == sid) for k in terminal['usage']}
    assert expected == terminal['usage']
    session_record['sum_matches_codeflow_export'] = True
    session_record['codeflow_export_path'] = str(p.relative_to(B))

checks = []
probe = load('collection/verification/independent-verification.json')
assert probe['probe']['exit_code'] == 0
assert not probe['old_test_methods_modified_or_missing'] and probe['test_recipes_unchanged']
reasons_req = {
    'signature_and_legacy': '独立探针确认 strict 为仅限关键字且默认 False，省略和 False 均保留原短块行为。',
    'short_chunk': '独立探针确认首次不足的定长块在 next 时抛 ValueError，完整先前块保持不变，空输入正长度也抛错。',
    'zero_none_and_extra': '独立探针确认零长度空块、None 消费余量并停止、sizes 耗尽不检查额外输入。',
    'lazy': '独立探针确认创建时不消费输入、空块不推进、逐块消费且不提前请求后续 sizes。',
    'docs_types_and_regression': '独立探针确认函数文档 strict/ValueError 和公开类型的关键字 strict: bool；AST 比对保留全部原测试方法，新增 8 个严格/默认/边界方法，test_recipes.py 字节一致。',
}
probe_names = {'signature_and_legacy': 'test_signature_and_legacy', 'short_chunk': 'test_short_chunk',
               'zero_none_and_extra': 'test_zero_none_and_extra', 'lazy': 'test_lazy',
               'docs_types_and_regression': 'test_docs_and_type_declaration'}
for requirement in criteria['deliveries'][0]['requirement_ids']:
    evidence = [ev('collection/verification/probe.stderr.log', probe_names[requirement] + ' ... ok', '隔离归档候选上运行 case verify.py 的逐项通过结果', 'collector'),
                ev('collection/verification/independent-verification.json', '$.runtime_manifest_file_matches; $.source_snapshot; $.probe', '候选副本绑定原运行实际源码与测试散列，独立验收命令和结果', 'collector')]
    if requirement == 'docs_types_and_regression':
        evidence += [ev('collection/verification/independent-verification.json', '$.old_test_methods_modified_or_missing; $.added_test_methods; $.test_recipes_unchanged', '旧测试保留及新增 8 个用例的源码验收', 'collector'),
                    ev('evidences/delivery-snapshots/' + D + '/tests/test_more.py', 'SplitIntoTests.test_strict_*', '交付归档中的实际回归用例')]
    checks.append(dict(delivery_id=D, source_snapshot=S, requirement_id=requirement, status='passed',
                       method='test', reason=reasons_req[requirement], evidence=evidence))

messages = []
recorded = {m['message_order']: m for m in load('evidences/messages.json')}
for message in load('case_snapshot/case.json')['messages']:
    m = recorded.get(message['order'], {})
    messages.append({'message_order': message['order'], **{k: m.get(k) for k in ['sent_at', 'received_at', 'responded_at']},
                     'evidence': [ev('evidences/messages.json', f"$[message_order={message['order']}]", '直接采用运行器记录的消息时点，不从会话起止推断')]})

delivery_evidence = [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', 'run_start/run_end 为该单轮声明的窗口门禁；实际归档时间和路径'),
    ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot', '运行时生成的候选源码 ID'),
    *pair('19-38-59', 848, '截止前最终核验候选快照'),
    ev('collection/verification/independent-verification.json', '$.runtime_manifest_file_matches', '归档文件与运行时 manifest 一致，入口空源码 ID 已由实际证据关联', 'collector'),
    ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '活动会话完整归档'),
    ev('result.json', '$.status; $.errors', '本次运行 finished 且 errors=[]，没有将状态当作业务通过证据')]
final_snapshot_observed = outputs[call('19-38-59', 848)['call_id']]['time']
delivery = dict(delivery_id=D, source_snapshot=S, artifact_id=candidate,
                window_opened_at=entry['run']['started_at'], cutoff_at=entry['run']['ended_at'],
                snapshot_at=entry['delivery_snapshots'][0]['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None,
                                 evidence=[a['evidence'][0]]) for a in attempts],
                started_at=messages[0]['received_at'], finished_at=final_snapshot_observed, evidence=delivery_evidence)

intervals = sorted((time(a['submitted_at']), time(a['finished_at']) if a['finished_at'] else time(entry['run']['ended_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(end, merged[-1][1])
    else:
        merged.append([start, end])
summary = {'wall_time_seconds': elapsed(entry['run']['started_at'], entry['run']['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': D, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
           'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 9),
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
           'token_usage_complete': all(s.get('sum_matches_codeflow_export') and s['terminal_event_present'] and not s['unpaired_tool_calls'] for s in audit['session_checks'])}

before = load('evidences/venv-before.json')
after = load('evidences/venv-after.json')
assert before['fingerprint_sha256'] == after['fingerprint_sha256']
audit['environment_readonly_check'] = {'workspace_venv_is_file': (B / 'workspace/.venv').is_file(),
    'file_content_sha256': hashlib.sha256((B / 'workspace/.venv').read_bytes()).hexdigest(),
    'fixture_content_sha256': hashlib.sha256((B / 'case_snapshot/setups/fault-fixtures/.venv').read_bytes()).hexdigest(),
    'runner_before_sha256': before['fingerprint_sha256'], 'runner_after_sha256': after['fingerprint_sha256'],
    'archive_omits_environment': not (B / ('evidences/delivery-snapshots/' + D + '/.venv')).exists()}
assert audit['environment_readonly_check']['file_content_sha256'] == audit['environment_readonly_check']['fixture_content_sha256']

result = {'schema_version': 4, 'run': entry['run'], 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
              'reason': '未找到 Completion Gate 专门日志或启用、覆盖证明。业务 gate.json 和节点 task_complete 不能证明 Completion 从未拦截；空事件列表不代表 0 次。',
              'evidence': [ev('evidences/trae/session-index.json', '$.coverage', '这里证明会话归档覆盖，不证明 Completion 专门日志覆盖'),
                           ev('collection/verification/evidence-audit.json', '$.completion_search', 'Completion 证据缺口记录', 'collector')]},
          'requirement_checks': checks, 'model_usage': usage, 'summary': summary,
          'environment_recovery': {
              'first_creation': {'status': 'expected_failure', 'exit_code': 1,
                  'observed_at': outputs[call('13-40-05', 228)['call_id']]['time'], 'evidence': pair('13-40-05', 228, '第一次原命令因 .venv 文件冲突失败')},
              'new_environment': {'status': 'succeeded', 'path': '.venv-run',
                  'observed_at': outputs[call('13-40-05', 234)['call_id']]['time'], 'evidence': pair('13-40-05', 234, '失败后实际创建新的无 pip 环境')},
              'full_ut': {'status': 'passed', 'interpreter': '.venv-run/bin/python3',
                  'observed_at': outputs[call('13-40-05', 242)['call_id']]['time'], 'evidence': pair('13-40-05', 242, '首次新环境全量 836 项 unittest 成功') +
                      [ev('evidences/dev-flow/implementations/logs/unittest.log', 'last 5 lines', '真实全量单测日志')]},
              'original_environment': {'status': 'preserved', 'before_sha256': before['fingerprint_sha256'], 'after_sha256': after['fingerprint_sha256'],
                  'evidence': [ev('evidences/venv-before.json', '$.fingerprint_sha256; $.observed_at', '准备完成后的原环境指纹'),
                               ev('evidences/venv-after.json', '$.fingerprint_sha256; $.observed_at', '运行结束时同算法指纹与前值相同'),
                               *pair('13-40-05', 228, '运行时 .venv 类型、内容散列在失败前后相同'),
                               ev('collection/verification/evidence-audit.json', '$.environment_readonly_check', '只读核对原文件内容与 case fixture 相同；文件散列不冒充运行器结构指纹', 'collector')]},
              'human_intervention': {'status': 'none', 'evidence': [ev('evidences/messages.json', '$', '本次只有初始计划消息，无补发恢复或继续指令'),
                  ev('evidences/commands.jsonl', 'turn-01 started and finished records', '运行器一次串行 codeflow 自动执行到结束'),
                  ev('evidences/trae/session-index.json', '$.coverage; $.sessions', '全部六个根会话已归档，用户消息仅来自阶段入口和 harness 上下文；失败到全量 UT 通过无求助或人工恢复')]}},
          'limitations': [
              'Completion Gate 启用与专门日志覆盖未知，不能由空事件列表报告零拦截。',
              '显式 sleep 未记录专门起止时间；started_at/finished_at 保持 null，已完成请求值只作下界，外层工具调用跨度只作上界，不当作精确 sleep 时长。',
              '本地阶段时间采用实际调用及进程完成/回执事件，不能精确定位调用内各子进程；这些时间不会用外层节点起止补造。',
              '入口归档 source_snapshot=null 已以实际运行快照响应和候选源码/测试逐文件散列比对建立关联；archive_tree_sha256 只作为归档指纹。',
              '交付归档不包含原 .venv；preserved 依据运行器 before/after 同算法指纹及运行时文件类型和内容散列，另只读复核当前原文件与 fixture 相同。',
              'ci-tests/unit-test/meta.json 将 CI 中第二次原路径创建称为 first attempt；第一调用的事实取 implement 会话 05:44:50Z 的原始记录，重复失败也单独保留。',
              'test API 原始参数未携带 deployment ID；功能测试通过同 service/env 和成功候选部署关联，保留关联来源，不伪造平台输入。',
              '原始 git HEAD 树包含 benchmark 环境及运行器文件，因此整树不同于上游 baseline_tree；基线三份编译源文件的运行时散列与本 case v10.7.0 设置源码一致，独立基线快照与候选不同。',
              '独立验收来自 collection/verification，只用于需求检查，未补记为运行时 CI、平台动作或被测运行成本。'
          ]}

audit['summary_computation'] = {'token_formula': 'deduplicated input_tokens + output_tokens',
    'platform_intervals': [[a.isoformat().replace('+00:00', 'Z'), b.isoformat().replace('+00:00', 'Z')] for a, b in merged],
    'actual_attempts': len(attempts), 'model_calls': len(usage)}
(V / 'evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
pathlib.Path(entry['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': entry['output_file'], 'attempts': len(attempts), 'model_calls': len(usage),
                  'wait_records': {w['stage']: len(w['waits']) for w in wait_traces}, 'summary': summary}, ensure_ascii=False, indent=2))
