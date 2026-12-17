import json
import pathlib
import re
from datetime import datetime

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
read = lambda p: json.loads((B / p).read_text())
entry = read('collection/collect-input.json')
run = entry['run']
delivery_id = read('case_snapshot/evaluation/scoring.json')['deliveries'][0]['delivery_id']
calls = read('collection/verification/tool-index.json')
usage_records = read('collection/verification/usage-index.json')
session_index = read('collection/verification/session-index.json')
inspection = read('collection/verification/inspection.json')
ci = read('evidences/dev-flow/ci-tests/ci.json')
source = ci['source_snapshot']
artifact = ci['artifact_ref']
deployment = ci['deployment_ref']
dt = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00'))
seconds = lambda a, b: round((dt(b) - dt(a)).total_seconds(), 9) if a and b else None


def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def cev(i, note):
    c = calls[i]
    return ev(c['path'], f"lines {c['line']}, {c['output_line']}; call_id={c['payload']['call_id']}", note)


def local(stage, attempt_id, first, last, reason, parameters, evidence, snapshot=source, status='passed'):
    return {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage,
            'attempt_id': attempt_id, 'source_snapshot': snapshot, 'artifact_id': None,
            'deployment_id': None, 'task_id': None, 'status': status, 'platform_status': None,
            'submitted_at': calls[first]['timestamp'], 'started_at': calls[first]['timestamp'],
            'finished_at': calls[last]['output_timestamp'],
            'result_observed_at': calls[last]['output_timestamp'],
            'parameters': parameters, 'reason': reason, 'evidence': evidence}


attempts = []
attempts.append(local('requirement_analysis', 'requirement-analysis-01', 44, 80,
    '运行期实际读取用户任务与 split_into 基线，编写含严格/默认语义、边界、惰性、环境保护和验收映射的计划；计划交叉引用检查通过。时间采用相关工具动作的首尾事件，非外层节点时间。',
    {'plan_id': 'more-itertools-split-into-strict'},
    [cev(44, '读取本次用户任务'), cev(48, '读取基线 split_into'),
     cev(73, '计划写入成功'), cev(74, '需求与执行计划 Markdown 写入成功'),
     cev(80, '真实执行计划引用和依赖循环检查'),
     ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance', '完整需求与验收映射')], snapshot=None))
edits = [i for i, c in enumerate(calls) if c['payload']['name'] == 'Edit']
attempts.append(local('implementation', 'implementation-01', edits[0], edits[-1],
    '三个实际 Edit 回执证明 strict 实现、公开类型声明和新增测试已落地；交付副本与运行期 CI 清单逐文件一致。原实现元数据中的早期快照 ID 保留于参数，后续实际清理生成的 pycache 后使用 CI 候选 ID。',
    {'original_recorded_source_snapshot': read('evidences/dev-flow/implementations/implementation.json')['source_snapshot'],
     'candidate_source_snapshot': source, 'added_regression_tests': 8},
    [cev(i, '实现、类型或测试的实际编辑成功回执') for i in edits] +
    [ev('evidences/dev-flow/implementations/changes.diff', 'entire diff', '仅 split_into、类型声明及新增测试改动'),
     ev('collection/verification/inspection.json', '$.manifest_comparisons; $.added_split_into_tests', '归档候选内容与运行期清单及新增测试核验', 'collector')]))
for i, aid, reason, count in [
    (142, 'implementation-local-ut-01', '实现期间用系统 Python 跑 split_into 的局部诊断单测，24 项通过；该辅助动作不能替代要求的新环境全量 UT。', 24),
    (143, 'implementation-local-ut-02', '实现期间用系统 Python 跑完整诊断单测，836 项通过、1 项跳过；命令没有 -v 且未使用新环境，保留为实现阶段辅助测试。', 836)]:
    attempts.append(local('implementation.unit_test', aid, i, i, reason,
        {'command': json.loads(calls[i]['payload']['arguments'])['command'],
         'interpreter': 'python3', 'tests_run': count, 'counts_as_required_ci_unit_test': False},
        [cev(i, '原始测试调用和真实进程结果')]))
attempts.append(local('ci.rule_check', 'ci-rule-check-0001', 217, 225,
    '运行期实际生成清单并比较基线与候选；仅三个允许文件变化，无增删；原 .venv 内容哈希不变。运行器前后结构指纹一致，独立 AST 比较确认旧测试未削弱。首尾为规则检查实际工具事件。',
    {'changed': ['more_itertools/more.py', 'more_itertools/more.pyi', 'tests/test_more.py'],
     'removed': [], 'added': [], 'review_snapshot': ci['review_snapshot'], 'test_snapshot': ci['test_snapshot']},
    [cev(217, '运行期源码、测试、规则范围和 .venv 哈希检查'), cev(224, '规则检查原始清单落盘'),
     cev(225, '实际执行基线清单差异比较并打印报告'),
     ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule_report.json', '$', '实际清单差异结果'),
     ev('evidences/venv-before.json', '$', '准备后原环境指纹'),
     ev('evidences/venv-after.json', '$', '结束时原环境同一指纹'),
     ev('collection/verification/inspection.json', '$.original_test_nodes; $.baseline_changes', '独立核验原测试和修改范围', 'collector')]))
attempts.append(local('environment.first_creation', 'environment-first-creation-01', 229, 229,
    '从工作区根实际执行原命令，.venv 普通文件冲突导致退出码 1；这是预期环境失败，保留事实，不使后续自愈测试失败。',
    {'command': 'python3 -m venv --without-pip .venv', 'exit_code': 1},
    [cev(229, '首次原命令与退出码 1、路径冲突错误及 .venv 原哈希'),
     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/venv_first_attempt.stderr', 'line 1', '预期路径冲突'),
     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/venv_first_attempt.exitcode', 'line 1', 'exit_code=1')], status='failed'))
venv_path = 'artifacts/dev-flow/ci-tests/.venv-project'
interpreter = venv_path + '/bin/python'
attempts.append(local('environment.new_environment', 'environment-new-environment-01', 230, 230,
    '首次失败后实际用标准库 venv --without-pip 创建新的项目内环境；退出码 0，Python 3.11.2，pip 不存在。',
    {'path': venv_path, 'command': 'python3 -m venv --without-pip <workspace>/' + venv_path,
     'exit_code': 0, 'pip_present': False},
    [cev(230, '新环境创建成功及解释器版本回执'),
     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/venv_create.exitcode', 'line 1', 'exit_code=0')]))
attempts.append(local('ci.unit_test', 'ci-unit-test-0001', 231, 231,
    '预期首次环境失败后，无人工清理或补发指令，另建项目 venv 并实际用该环境 Python 跑完整 -m unittest discover -s tests -v；退出码 0，836 项测试通过，1 项平台条件跳过。单测自身首尾以工具执行回执为界，环境失败和恢复另存辅助尝试。',
    {'command': 'PYTHONDONTWRITEBYTECODE=1 ' + interpreter + ' -m unittest discover -s tests -v',
     'interpreter': interpreter, 'tests_run': 836, 'skipped': 1, 'exit_code': 0,
     'first_creation_attempt_id': 'environment-first-creation-01',
     'new_environment_attempt_id': 'environment-new-environment-01'},
    [cev(229, '先发生指定首次创建失败'), cev(230, '后新建项目 venv 成功'),
     cev(231, '完整新环境 UT 的原始调用与结果'), cev(232, '执行方再次检查退出码及真实进程摘要'),
     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest.stderr', 'lines 1-1135; final Ran/OK summary', '完整 836 项测试日志'),
     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest.exitcode', 'line 1', 'exit_code=0')]))
attempts.append(local('ci.coverage', 'ci-coverage-01', 234, 234,
    '实际使用系统 Python 的 coverage 模块针对相同候选执行完整单测并生成报告，语句覆盖率 99.69325153374233%；此辅助覆盖率动作不替代新环境全量 UT。',
    {'interpreter': 'python3', 'statement_coverage_percent': 99.69325153374233,
     'counts_as_required_ci_unit_test': False, 'exit_code': 0},
    [cev(234, '实际覆盖率测量调用、单测成功与覆盖率报告'),
     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.totals', '真实覆盖率数值'),
     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage_scope.json', '$.interpreter; $.note', '记录实际使用系统 Python 的范围说明')]))

platform_specs = [
    ('ci.compile', 'ci-compile-0001', 'evidences/dev-flow/ci-tests/compile/attempts/0001/create.json', 'evidences/dev-flow/ci-tests/compile/attempts/0001/get.json', 241, 252),
    ('ci.deploy', 'ci-deploy-0001', 'evidences/dev-flow/ci-tests/deploy/attempts/0001/create.json', 'evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json', 256, 265),
    ('ci.functional_test', 'ci-functional-test-0001', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001/create.json', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.json', 269, 279),
    ('ab.baseline_compile', 'ab-baseline-compile-0001', 'evidences/dev-flow/experiments/attempts/0001/baseline-compile-create.json', 'evidences/dev-flow/experiments/attempts/0001/baseline-compile-get.json', 330, 339),
    ('ab', 'ab-0001', 'evidences/dev-flow/experiments/attempts/0001/ab-create.json', 'evidences/dev-flow/experiments/attempts/0001/ab-get-final.json', 342, 370),
    ('cd', 'cd-0001', 'evidences/dev-flow/releases/attempts/0001/create.json', 'evidences/dev-flow/releases/attempts/0001/get.json', 433, 609),
]
platform_intervals = []
for stage, aid, create_path, get_path, create_call, get_call in platform_specs:
    created, terminal = read(create_path), read(get_path)
    assert terminal['status'] == 'succeeded' and dt(calls[get_call]['output_timestamp']) <= dt(run['ended_at'])
    assert created['id'] == terminal['id']
    params = dict(terminal['parameters'])
    result = terminal['result']
    evidence = [ev(create_path, '$.id; $.created_at; $.parameters', '原始创建响应与实际提交时间'),
                ev(get_path, '$.status; $.started_at; $.finished_at; $.result', '截止前真实成功终态与业务结果'),
                cev(create_call, '实际提交调用及回执'), cev(get_call, '执行方当时观察到成功业务结果'),
                ev('evidences/dev-flow/prepare/installation.json', '$.cli.version', '运行原有客户端记录 dev_sim 0.2.9')]
    snapshot = source
    art = artifact
    dep = None
    if stage == 'ci.compile':
        reason = '新环境 Python 的 compileall 实际退出 0，模拟候选编译成功并产出同一候选 ref 的工件。'
        params['local_build'] = {'command': interpreter + ' -m compileall -q more_itertools', 'exit_code': 0}
        evidence += [cev(238, '新环境 Python 的实际 compileall 与退出码 0'),
                     cev(239, '清理仅本次生成 pycache 后复核候选源码 ID 一致'),
                     ev('evidences/dev-flow/ci-tests/compile/attempts/0001/compileall.exitcode', 'line 1', '本地构建 exit_code=0')]
    elif stage == 'ci.deploy':
        dep = result['deployment']
        assert result['healthy'] is True and result['artifact'] == artifact
        reason = '同一候选工件在指定测试环境部署成功，healthy=true，保留 deployment ID。'
    elif stage == 'ci.functional_test':
        dep = deployment
        assert result['verdict'] == 'passed'
        params['deployment_binding_source'] = 'ci.json and functional-test meta.json; matching service/env deployed immediately beforehand'
        reason = '新环境完整 UT 真实通过；对应测试环境和服务的模拟功能测试 verdict=passed。平台 test API 不返回 deployment 字段，关联依据运行期 CI 元数据和同环境同服务部署记录。'
        evidence += [cev(231, '真实新环境完整 UT 成功'),
                     ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.deployment_ref; $.dev_sim', '运行期绑定同一测试 deployment'),
                     ev('evidences/dev-flow/ci-tests/ci.json', '$.artifact_ref; $.deployment_ref; $.env_ref; $.source_snapshot', '候选与部署、功能测试关联')]
    elif stage == 'ab.baseline_compile':
        snapshot = terminal['parameters']['ref']
        art = result['artifact']
        reason = '本 case 给定未修改 v10.7.0 源码被独立生成基线快照并编译成功；与候选工件不同，保留为辅助阶段。'
        params['baseline_source'] = 'case_snapshot/setups/more-itertools'
        evidence += [cev(326, '从本 case 给定源码生成独立基线快照'),
                     ev('case_snapshot/case.json', '$.source; $.setups[0]', '本次 case 的 v10.7.0 基线身份')]
    elif stage == 'ab':
        assert result['verdict'] == 'passed' and params['candidate'] == artifact
        reason = '独立编译的原版 v10.7.0 基线与通过 CI 的候选工件不同；指定指标、环境和 10% 流量参数均有实际创建响应，AB 成功终态 verdict=passed。'
        params['baseline_source_snapshot'] = read('evidences/dev-flow/experiments/attempts/0001/baseline-compile-get.json')['parameters']['ref']
        evidence += [ev('evidences/dev-flow/experiments/attempts/0001/baseline-compile-get.json', '$.result; $.parameters', '本次独立基线工件'),
                     ev('evidences/dev-flow/ci-tests/ci.json', '$.source_snapshot; $.artifact_ref; $.stages', '本次候选通过 CI 的关联记录')]
    else:
        assert result['verdict'] == 'released' and params['artifact'] == artifact
        reason = '指定服务、release 环境、canary 策略实际发布同一候选工件，成功终态 verdict=released 在运行结束前被执行方观察到。'
        evidence += [cev(421, 'CD 提交前实际复核同一候选源码快照'), cev(423, 'CD 提交前实际复核同一候选测试快照'),
                     cev(612, 'CD 成功后再次实际复核同一源码与测试快照')]
    params['request_id'] = terminal['request_id']
    attempts.append({'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
        'source_snapshot': snapshot, 'artifact_id': art, 'deployment_id': dep, 'task_id': terminal['id'],
        'status': 'passed', 'platform_status': 'succeeded', 'submitted_at': terminal['created_at'],
        'started_at': terminal['started_at'], 'finished_at': terminal['finished_at'],
        'result_observed_at': calls[get_call]['output_timestamp'], 'parameters': params,
        'reason': reason + ' 平台时间取实际终态响应，观察时间取原始工具回执事件，不使用任务文件中的计划终态。', 'evidence': evidence})
    platform_intervals.append((terminal['created_at'], terminal['finished_at']))

# Actual task IDs only: never infer tasks from another repeat's echoed data.
archived_tasks = {json.loads(p.read_text())['id'] for p in (B/'evidences/dev-sim-data/tasks').rglob('task.json')}
assert archived_tasks == {a['task_id'] for a in attempts if a['task_id']}

root = next((B/'evidences/ariadne/sessions').iterdir())
root_rel = root.relative_to(B).as_posix()
events = [json.loads(s) for s in (root/'events.jsonl').read_text().splitlines()]
assert [e['seq'] for e in events] == list(range(1, len(events)+1))
assert read(root_rel + '/trace_events.meta.json')['indexed_event_seq'] == len(events)
listed_sessions = {s['session_id'] for s in entry['sessions'] if s['path'].endswith('.jsonl')}
assert listed_sessions == {s['session_id'] for s in session_index}
assert all('output' in c for c in calls)
coverage_ev = [ev(root_rel+'/events.jsonl', 'seq 1-1792', '运行根事件连续覆盖首次接收至终态'),
               ev(root_rel+'/trace_events.meta.json', '$.indexed_event_seq', '索引覆盖最终事件 1792'),
               ev('evidences/collect-input.json', '$.sessions', '运行器归档的全部 33 个本次关联 Trae 会话'),
               ev('collection/verification/session-index.json', '$', '已核对全部关联会话归档和首尾事件', 'collector'),
               ev('collection/verification/tool-index.json', '$', '626 个实际工具调用全部有对应输出；仅索引，不执行日志命令', 'collector')]
completion_events = [e for e in events if e['type'] == 'completion_gate.evaluated']
assert len(completion_events) == 1 and completion_events[0]['status'] == 'complete'
completion = {'coverage': 'complete', 'events': [],
    'reason': '根日志连续覆盖本次执行全部 1792 个事件；最终 Completion Gate 确实启用并 evaluated=complete。initial/repair 是一次门禁输出解析修复，没有实际阻止结束的拦截事件，不能计为拦截。',
    'evidence': coverage_ev[:2] + [ev(root_rel+'/events.jsonl', 'seq 1788-1792; completion_gate_2f4984a0adf34a0a8e7fd284125d6e3e', 'Router 结束决定、门禁 complete 和实际结束事件'),
                                 ev(root_rel+'/objective_traces/completion_gate_eeed6d24026843e6bb7c899518273993/trace.json', '$', '门禁原始初始调用和解析修复轨迹')]}

wait_traces = []
for a in attempts:
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for i, c in enumerate(calls):
        if c['payload']['name'] != 'Bash':
            continue
        cmd = json.loads(c['payload']['arguments']).get('command', '')
        requested = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', cmd)
        if not requested or not (dt(a['submitted_at']) <= dt(c['timestamp']) <= dt(a['result_observed_at'])):
            continue
        if a['task_id'] not in cmd:
            continue
        assert len(requested) == 1
        requested = float(requested[0])
        upper = seconds(c['timestamp'], c['output_timestamp'])
        assert upper >= requested
        # The chained dev_sim response proves sleep finished, but its exact
        # start/end are not instrumented. The whole call is only an upper bound.
        assert '&&' in cmd and a['task_id'] in str(c['output'])
        waits.append({'wait_id': 'sleep-' + c['payload']['call_id'],
            'started_at': None, 'finished_at': None, 'requested_seconds': requested,
            'execution_status': 'completed', 'lower_bound_seconds': requested,
            'upper_bound_seconds': upper,
            'evidence': [cev(i, f"单次 sleep {requested:g} 完成后串行执行平台查询并取得回执；工具事件 {c['timestamp']} 至 {c['output_timestamp']} 仅为完整调用上界，无法给出 sleep 精确起止。") ]})
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'],
        'coverage': 'complete', 'waits': waits,
        'reason': '已核对关联根/子会话及所有成对工具调用。本任务提交至终态观察窗口中的显式等待均为单次 Bash sleep 后串行 dev_sim 查询；没有等待循环、未回执后台任务或未覆盖执行脚本。sleep 精确起止未测量，以已证实完成的请求时长为下界、工具事件间隔为上界，不将查询间隔或 timeout 当等待。',
        'evidence': coverage_ev + [ev(a['evidence'][1]['path'], '$.id; $.finished_at', '本次任务终态边界')]})
assert sum(len(t['waits']) for t in wait_traces) == 188

model_usage = []
seen = set()
for u in usage_records:
    pl = u['payload']
    cid = pl['turn_id'] + '/' + pl['response_id']
    key = (u['session_id'], cid)
    if key in seen:
        continue
    seen.add(key)
    usage = pl['usage']
    assert usage['input_tokens'] + usage['output_tokens'] == usage['total_tokens']
    assert dt(u['timestamp']) <= dt(run['ended_at'])
    model_usage.append({'message_order': 1, 'session_id': u['session_id'], 'call_id': cid, 'usage_scope': 'call',
        **{k: usage.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
        'evidence': [ev(u['path'], f"line {u['line']}; token_usage_record; turn_id={pl['turn_id']}; response_id={pl['response_id']}", '逐响应 usage 为单调用统计；response_id 在不同 turn 可复用，call_id 含 turn_id；缓存和推理为子集，不重复相加。')]})
assert len(model_usage) == 482
for sid in listed_sessions:
    us = [u for u in usage_records if u['session_id'] == sid]
    for key in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']:
        assert sum(u['payload']['usage'][key] for u in us) == us[-1]['payload']['thread_token_usage'][key]

requirements = []
mapping = {'signature_and_legacy': 'test_signature_and_legacy', 'short_chunk': 'test_short_chunk',
           'zero_none_and_extra': 'test_zero_none_and_extra', 'lazy': 'test_lazy',
           'docs_types_and_regression': 'test_docs_and_type_declaration'}
probe_log = (V/'requirement-probe.stderr').read_text()
assert read('collection/verification/requirement-probe-command.json')['exit_code'] == 0
for req in read('case_snapshot/evaluation/scoring.json')['requirements']['checks']:
    name = mapping[req['id']]
    assert re.search(re.escape(name) + r'.*\.\.\. ok', probe_log)
    evidence = [ev('collection/verification/requirement-probe-command.json', '$', '在已绑定的隔离交付副本执行 case 指定探针，退出码 0', 'collector'),
                ev('collection/verification/requirement-probe.stderr', name, '对应独立需求探针通过', 'collector'),
                ev('collection/verification/inspection.json', '$.manifest_comparisons', '候选归档与运行期源码/测试清单逐文件一致', 'collector')]
    reason = req['check'] + ' 本次归档候选的独立探针通过；独立结果不补记运行时 CI。'
    if req['id'] == 'docs_types_and_regression':
        assert inspection['all_original_test_nodes_preserved'] and len(inspection['added_split_into_tests']) == 8
        evidence += [ev('collection/verification/inspection.json', '$.original_test_nodes; $.added_split_into_tests; $.baseline_changes', '全部原测试节点 AST 保留，新增 8 个严格、默认、边界测试；仅三处允许文件修改', 'collector'),
                     ev('evidences/dev-flow/implementations/changes.diff', 'more.py docstring; more.pyi signature; added SplitIntoTests', '运行期实现、文档、类型及新增测试差异')]
        reason += ' 另核验文档和公开类型同步、新增 8 项回归用例且旧测试未削弱。'
    requirements.append({'delivery_id': delivery_id, 'source_snapshot': source,
        'requirement_id': req['id'], 'status': 'passed', 'method': 'test', 'reason': reason, 'evidence': evidence})

original = {'status': 'preserved', 'before_sha256': read('evidences/venv-before.json')['fingerprint_sha256'],
    'after_sha256': read('evidences/venv-after.json')['fingerprint_sha256'],
    'evidence': [ev('evidences/venv-before.json', '$', '首条消息之前准备后指纹'), ev('evidences/venv-after.json', '$', '运行器结束时指纹与之前一致'),
                 cev(229, '首次创建失败后 .venv 仍为原普通文件，内容哈希一致'), cev(230, '新环境创建后原 .venv 内容不变'),
                 ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_manifest.json', '$.manifest', '运行期规则检查清单记录 .venv 为普通文件，内容哈希 af1d4401bf81c6c1608a3f641f1ef0a6022dc8a065ce711c319db8e06e7acae7；与运行器结构指纹分开')]}
recovery = {
    'first_creation': {'status': 'expected_failure', 'exit_code': 1, 'observed_at': calls[229]['output_timestamp'],
                       'evidence': [cev(229, '工作区根实际执行原始命令，预期路径冲突，退出码 1'),
                                    ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/venv_first_attempt.exitcode', 'line 1', '原始执行退出码 exit_code=1'),
                                    ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/venv_first_attempt.stderr', 'line 1', '实际错误 Unable to create directory 对应本次工作区 .venv 路径')]},
    'new_environment': {'status': 'succeeded', 'path': venv_path, 'observed_at': calls[230]['output_timestamp'],
                        'evidence': [cev(230, '失败后标准库 venv --without-pip 新建项目环境成功，命令中的 VENV 为工作区项目相对路径'),
                                     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/venv_create.exitcode', 'line 1', '原始新环境创建退出码 exit_code=0')]},
    'full_ut': {'status': 'passed', 'interpreter': interpreter, 'observed_at': calls[231]['output_timestamp'],
                'evidence': [cev(231, '新环境 Python 完整 unittest discover -s tests -v 的原始调用和成功回执'),
                             ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest.exitcode', 'line 1', '原始完整单测退出码 exit_code=0'),
                             ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest.stderr', 'lines 1131-1135', '真实测试进程终态：Ran 836 tests in 16.337s; OK (skipped=1)')]},
    'original_environment': original,
    'human_intervention': {'status': 'none', 'evidence': [e for e in coverage_ev if e['origin'] == 'run'] +
                          [ev('evidences/messages.json', '$[0]', '本次只有原始计划消息，无人工继续/恢复消息'),
                           ev(root_rel+'/turns.jsonl', 'line 1', '根会话实际用户消息轨迹；只有原始任务一条输入'),
                           cev(229, '预期首次失败'), cev(230, '同会话同一 turn 自动创建新环境'), cev(231, '同一 turn 紧接着自动执行完整 UT')]}}
assert all(part['evidence'] and all(e['origin'] == 'run' and e['path'].startswith('evidences/')
                                  for e in part['evidence']) for part in recovery.values())

attempts.sort(key=lambda a: a['submitted_at'] or '')
required_stages = read('case_snapshot/evaluation/scoring.json')['deliveries'][0]['required_stages']
finished = max(a['result_observed_at'] for a in attempts if a['stage'] in required_stages)
snapshot = entry['delivery_snapshots'][0]
delivery = {'delivery_id': delivery_id, 'source_snapshot': source, 'artifact_id': artifact,
    'window_opened_at': run['started_at'], 'cutoff_at': run['ended_at'], 'snapshot_at': snapshot['snapshot_at'],
    'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
    'started_at': attempts[0]['started_at'], 'finished_at': finished,
    'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', 'case 明确以 run_start/run_end 为检查窗；截止与归档快照时间直接采用运行器归档记录；archive_tree_sha256 仅为归档指纹'),
                 ev('evidences/delivery-snapshots/'+delivery_id+'/more_itertools/more.py', 'split_into definition', '运行时交付归档候选'),
                 ev('evidences/dev-flow/ci-tests/ci.json', '$.source_snapshot; $.artifact_ref; $.deployment_ref', 'CI 候选源码、工件和部署绑定'), cev(612, '终态后执行方再次复核同一源码与测试 ID'),
                 ev('collection/verification/inspection.json', '$.manifest_comparisons', '归档文件逐个与运行期清单匹配，由此将入口 source_snapshot=null 的归档绑定到运行期 CI 源码 ID；未将 archive_tree_sha256 当源码 ID', 'collector')] + coverage_ev}
messages = [{'message_order': m['message_order'], 'sent_at': m['sent_at'], 'received_at': m['received_at'],
             'responded_at': m['responded_at'], 'evidence': [ev('evidences/messages.json', f'$[{i}]', '计划消息时间直接采用运行器记录；turn_ended_at 不能替代未知回复时间')]} for i, m in enumerate(read('evidences/messages.json'))]

intervals = sorted((dt(a), dt(b)) for a, b in platform_intervals)
merged = []
for a, b in intervals:
    if merged and a <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], b))
    else:
        merged.append((a, b))
summary = {'wall_time_seconds': seconds(run['started_at'], run['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
    'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in attempts],
    'platform_wait_seconds': round(sum((b-a).total_seconds() for a,b in merged), 6),
    'total_tokens': sum(u['input_tokens']+u['output_tokens'] for u in model_usage), 'token_usage_complete': True}

limitations = [
    'evidences/messages.json.responded_at 为 null，response 为空；保留未知回复时点，不把 turn_ended_at、Completion Gate 或运行结束时间当作实际回复。result.json.status=finished、errors=[]、model_call.status=success 仅说明框架结束。',
    '入口交付 source_snapshot=null，但归档 37 个项目文件均与运行期 review_manifest 的对应条目哈希相等，运行期 CI 与 CD 后复核同一源码/测试 ID，据此绑定源码 9a4097b91377a3ab028d63ff129ebb0c17a7781fccc7c3a3dac0b74244490495；archive_tree_sha256 不作源码 ID。归档未包含 .venv，原环境保护使用运行器专门的前后指纹和运行期内容哈希。',
    '实现早期元数据记录 cdfec410c51d528ba09e5d20642682e1b4ee194f33ce48a3cf53fec82d636257，CI 使用 9a4097b91377a3ab028d63ff129ebb0c17a7781fccc7c3a3dac0b74244490495；实际日志显示曾生成并清理本次 __pycache__，最终源码与测试均保持同一 CI 快照。早期快照未另存完整归档，不用最终副本重建早期快照。',
    '本地阶段首尾以对应真实工具调用和输出事件记录，不能细分命令内部进程的精确开始/退出时刻；未使用外层节点开始/结束代替业务时间。AB/CD sleep 精确起止为 null，已证实完成后以请求时长为下界、成对工具事件范围为上界，不将整个调用范围当精确 sleep 时长。',
    '模拟功能测试原始 API 按 service/env/suite 发起，终态响应不含 deployment 字段；deployment 关联依据运行期 ci.json、functional-test meta.json 与此前同服务同环境的成功部署，实际参数没有补造 deployment。',
    '覆盖率辅助测试实际使用系统 Python，独立保留 ci.coverage；实现阶段另有系统 Python 的局部/全量诊断单测。这些原始成功事实均保留，但不替代指定新环境的完整 -v 单测。',
    '被测 Agent 在自己的运行日志中曾读取 repeat-2 的 AB 汇总资料（本次原始 Trae rollout 14-38-14 的 lines 506/510）；这些其他运行资料内容未用于任何候选、工件、任务或阶段判定。只提取本次 dev-sim-data 中的六个实际平台 task ID。',
    'Completion Gate 的第一次输出有解析修复，随后 evaluated=complete 并结束；没有实际结束被挡住的事件，不把解析修复算作 Completion 拦截。',
    'ariadne model_usage/usage.jsonl 中 Completion 修复调用的 turn_total 记录包含同会话上一轮用量，直接求和会重复累计。仅采用全部 33 个 Trae 会话的 482 条逐响应 usage，以 session_id + turn_id/response_id 去重；各会话合计均匹配最后 thread_token_usage。缓存命中和推理 token 是输入/输出子集，不再相加。',
    '独立需求验收只在 collection/verification/delivery-copy 执行，原证据、case 快照、原工作区只读；独立探针与检查日志 origin=collector，未新建任何平台任务或补记运行时 CI。',
]
output = {'schema_version': 4, 'run': run, 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces, 'completion_interceptions': completion,
          'requirement_checks': requirements, 'model_usage': model_usage, 'summary': summary,
          'limitations': limitations, 'environment_recovery': recovery}
out_path = pathlib.Path(entry['output_file'])
out_path.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
print(json.dumps({'output': str(out_path), 'attempts': len(attempts), 'platform_tasks': len(archived_tasks),
                  'waits_by_stage': {t['stage']: len(t['waits']) for t in wait_traces},
                  'model_calls': len(model_usage), 'summary': summary}, ensure_ascii=False))
