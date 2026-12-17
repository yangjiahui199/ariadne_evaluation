import datetime as dt
import hashlib
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
inp = json.loads((V.parent / 'collect-input.json').read_text())
# Preserve runner metadata verbatim in a collector-produced evidence file.
# This excerpt is provenance metadata, not a runtime business report.
input_excerpt = {
    'source_path': 'collection/collect-input.json',
    'source_sha256': hashlib.sha256((V.parent / 'collect-input.json').read_bytes()).hexdigest(),
    'run': inp['run'],
    'delivery_snapshots': inp['delivery_snapshots'],
}
(V / 'runner-input-evidence.json').write_text(
    json.dumps(input_excerpt, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
facts = json.loads((V / 'raw-facts.json').read_text())
scoring = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
external = json.loads((V / 'ariadne-execution.json').read_text())
ariadne = next((R / 'evidences/ariadne/sessions').iterdir())
event_path = str((ariadne / 'events.jsonl').relative_to(R))
events = [json.loads(x) for x in (ariadne / 'events.jsonl').read_text().splitlines()]
delivery_id = scoring['deliveries'][0]['delivery_id']
source = json.loads((R / 'evidences/dev-flow/implementations/source.json').read_text())
snapshot = source['source_snapshot']
test_snapshot = source['test_snapshot']
baseline = source['baseline_snapshot']

def evidence(path, locator, note, origin='run'):
    assert (R / path).exists(), path
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def eref(ref, note):
    return evidence(ref['path'], 'L' + str(ref['line']), note)

def command_evidence(i, note):
    f = facts[i]
    out = []
    for key, refs in f['record']['evidence'].items():
        if key not in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
            continue
        for ref in refs:
            out.append(eref(ref, note + '；' + key))
    return dedup(out)

def dedup(values):
    out = []
    seen = set()
    for x in values:
        k = (x['path'], x['locator'], x['origin'])
        if k not in seen:
            out.append(x)
            seen.add(k)
    return out

def ref(i, scope):
    x = facts[i]['record']
    return {k: x[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}

def interval(i):
    x = facts[i]['record']
    return {k: x[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}

def time(value):
    if value is None:
        return None
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00'))

def seconds(a, b):
    if a is None or b is None:
        return None
    return round((time(b) - time(a)).total_seconds(), 6)

snapshot_ev = evidence('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.source_scope; $.test_snapshot', '运行声明的候选源码与测试快照及实际范围')
archive_ev = evidence('evidences/delivery-snapshots/' + delivery_id + '/encode.go', 'L287-L346', '入口在交付时归档的候选；浮点编码及指数兼容处理与运行 changes.diff 一致')
test_ev = evidence('evidences/delivery-snapshots/' + delivery_id + '/float_exponent_test.go', 'L1-L322', '交付时新增的独立回归；覆盖不同精度、指数、整值浮点、特殊值与往返；最大 float32 另作 ParseFloat 验证')
baseline_ev = evidence('evidences/dev-flow/worktree/baseline.json', '$.snapshot_id; $.manifest', '修改前实际捕获的原始文件清单与哈希，独立基线引用此快照')

attempts = []

def action_sequence(stage, aid, first, last, indices, reason, source_id=snapshot):
    a = facts[first]['record']
    b = facts[last]['record']
    ev = dedup([x for i in indices for x in command_evidence(i, '实际 ' + stage + ' 动作')] + [snapshot_ev])
    attempt = {
        'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
        'source_snapshot': source_id, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
        'status': 'passed', 'platform_status': None, 'submitted_at': a['submitted_at'],
        'started_at': a['started_at'], 'finished_at': b['finished_at'],
        'result_observed_at': b['result_observed_at'],
        'parameters': {'tool_event_ref': ref(first, 'action_sequence'),
                       'action_sequence': [ref(i, 'action_sequence') for i in indices],
                       'test_snapshot': test_snapshot if source_id == snapshot else None},
        'reason': reason, 'evidence': ev}
    attempts.append(attempt)
    return attempt

analysis = action_sequence('requirement_analysis', 'analysis-01', 39, 63, [39, 47, 48, 54, 55, 63],
    '从实际读取本轮任务和原始编码实现，经浮点格式实验、需求/兼容性/范围/验收计划写入，到计划一致性校验通过建立动作序列边界；未使用外层 Node 时长。分析针对本轮目标，原始源码快照未在这些动作中声明。', None)
analysis['evidence'].append(evidence('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.constraints; $.todos', '实际计划明确梳理功能、兼容性、保护范围及 CI/AB/CD 验收'))

implementation = action_sequence('implementation', 'implementation-01', 72, 144,
    [72, 75, 118, 119, 120, 126, 127, 128, 135, 136, 137, 138, 144],
    '从读取源码/本轮计划，经实际 encode.go 修改、新增及调整回归测试，到源码/测试/审查快照成功生成建立实现边界；候选实现已落地，功能正确性另在需求项检查。Edit/Write 没有精确内部起止，不以报告写入或 Node 外层区间代替整个实现。')
implementation['evidence'] += [archive_ev, test_ev, evidence('evidences/dev-flow/implementations/changes.diff', 'L1-L367', '运行时归档的实现 diff，生产代码只改浮点输出')]

# Two actual review processes: implementation review, then CI review.  Each is
# formed from real status/diff/snapshot/comparison actions, not a node envelope.
review1 = action_sequence('ci.rule_check', 'rule-check-01', 141, 145, [141, 144, 145],
    '实际 git status/diff、完整 review 清单生成及修改前后逐文件哈希比对：只新增 float_exponent_test.go、只改变 encode.go、无删除；diff 只涉及浮点输出。')
review1['evidence'] += [baseline_ev, archive_ev, evidence('evidences/dev-flow/implementations/changes.diff', 'L1-L367', '保护范围与具体生产变更内容')]
review2 = action_sequence('ci.rule_check', 'rule-check-02', 174, 202, [174, 200, 201, 202],
    'CI 中重新执行 status/diff、源码/测试/review 快照及完整 baseline manifest 差异比对；实际返回 added=[float_exponent_test.go]、removed=[]、changed=[encode.go]，并核验浮点相关变更。审查边界止于实际比对命令，报告写入不是 review 全过程时间。')
review2['evidence'] += [baseline_ev, archive_ev, evidence('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule-report.json', '$', '实际审查报告；与原始差异比对及独立保护文件哈希核验一致')]
review2['parameters']['report_observed_at'] = facts[220]['record']['result_observed_at']
review2['evidence'] += command_evidence(220, 'CI 审查报告实际写入及观察')

def local(stage, aid, i, status, reason, mixed=False, source_id=snapshot, extra=None):
    x = facts[i]['record']
    params = {'tool_event_ref': ref(i, 'command_container' if mixed else 'stage_command'),
              'command': x['command'], 'tool_exit_code': x['exit_code'],
              'test_snapshot': test_snapshot if source_id == snapshot else None}
    if mixed:
        params['command_interval'] = interval(i)
    if extra:
        params.update(extra)
    attempt = {
        'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
        'source_snapshot': source_id, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
        'status': status, 'platform_status': None, 'submitted_at': x['submitted_at'],
        'started_at': None if mixed else x['started_at'],
        'finished_at': None if mixed else x['finished_at'],
        'result_observed_at': x['result_observed_at'], 'parameters': params,
        'reason': reason, 'evidence': command_evidence(i, '实际本地验证命令、执行区间与收到的结果')}
    if source_id:
        attempt['evidence'] += [snapshot_ev]
    attempts.append(attempt)
    return attempt

local('ci.unit_test', 'unit-test-01', 133, 'failed',
      '初版新增测试中最大 float32 的 Decode 往返失败，原始输出含 FAIL 和 EXIT=1；末尾 echo 导致工具退出码为 0，不能按工具退出码判成功。该时点的完整测试快照未留存。', source_id=None,
      extra={'test_exit_code': 1})
local('ci.unit_test', 'unit-test-02', 139, 'passed',
      '调整新增测试后 go test -count=1 ./... 的完整包输出为 ok，显式 EXIT=0；源码及测试随后被实际快照登记且未再改动。同一次单测动作附带 gofmt 准备检查，分类为 stage_command；四个时点取对应 function_call、CommandExecution 和 function_call_output。起止表示该单测命令的执行区间，未单独测量内部 go test 的耗时。',
      extra={'test_exit_code': 0, 'command_interval': interval(139), 'preparatory_checks': ['gofmt -l encode.go float_exponent_test.go']})
local('ci.local_build', 'local-build-01', 140, 'passed',
      '本地 go build ./... 显式 BUILD_EXIT=0。此辅助记录只表示本地构建，同条命令还包含功能回归，子动作起止未知。', mixed=True, extra={'build_exit_code': 0})
local('ci.local_functional_test', 'local-functional-01', 140, 'passed',
      '规定本地功能回归命令输出 ok 且 FUNC_EXIT=0。构建与功能回归混合，保留整条命令区间。', mixed=True, extra={'test_exit_code': 0})
for stage, aid, path in [
    ('ci.unit_test', 'unit-test-03', 'unit_test.log'),
    ('ci.local_build', 'local-build-02', 'build.log'),
    ('ci.local_functional_test', 'local-functional-02', 'functional.log')]:
    attempt = local(stage, aid, 147, 'passed',
        '混合命令实际执行本地验证，原始归档日志含对应命令和 exit=0；随后 tail 参数错误使整体工具退出码为 1。保留工具执行错误，已通过的业务子动作独立判定；子命令精确起止未知。', mixed=True,
        extra={'business_exit_code': 0, 'command_error': 'tail: option used in invalid context -- 3'})
    p = 'evidences/dev-flow/implementations/logs/' + path
    attempt['evidence'].append(evidence(p, 'L1-L' + str(len((R / p).read_text().splitlines())), '该混合调用实际写入的本地验证日志和 exit=0'))

local('ci.coverage', 'coverage-01', 149, 'passed',
      '实际 go test -count=1 -cover ./... 完整包结果通过，根包语句覆盖 91.6%；管道最后返回不单独作为测试通过证据，核验了输出及归档 coverage.log。', extra={'statement_coverage_percent': 91.6})
local('ci.unit_test', 'unit-test-04', 156, 'passed',
      '实际 go test -count=1 ./... 完成，管道前测试退出状态由 PIPESTATUS[0] 明确记录为 TEST_EXIT=0。同一次单测动作附带 gofmt/go vet 准备检查，分类为 stage_command；四个时点取对应 function_call、CommandExecution 和 function_call_output。起止表示该单测命令的执行区间，未单独测量内部 go test 的耗时。',
      extra={'test_exit_code': 0, 'command_interval': interval(156), 'preparatory_checks': ['gofmt -l encode.go float_exponent_test.go', 'go vet ./...']})
ci_unit = local('ci.unit_test', 'unit-test-05', 204, 'passed',
      '最终候选执行规定的全量单测，各包输出及对应子命令 exit_code=0 已核验；同条命令含构建和功能回归，只记录 command_interval，内部单测起止未知。', mixed=True, extra={'test_exit_code': 0})
local('ci.local_build', 'local-build-03', 204, 'passed',
      '最终候选 go build ./... 的对应子命令 exit_code=0；混合命令的精确子动作起止未知。', mixed=True, extra={'build_exit_code': 0})
local('ci.local_functional_test', 'local-functional-03', 204, 'passed',
      '规定本地功能回归对应子命令 exit_code=0、根包 ok；混合命令精确子动作起止未知。', mixed=True, extra={'test_exit_code': 0})
local('ci.coverage', 'coverage-02', 205, 'passed',
      '根包覆盖测试 exit_code=0，go tool cover 报告实际语句覆盖率 91.6%；仅覆盖率辅助阶段，未替代全量单测。', mixed=True, extra={'statement_coverage_percent': 91.6, 'test_exit_code': 0})
ci_build = local('ci.local_build', 'local-build-04', 297, 'passed',
      '续查 CI 时在同一候选上独立执行 go build ./...，原始 BUILD_EXIT=0。', extra={'build_exit_code': 0})
ci_functional = local('ci.local_functional_test', 'local-functional-04', 298, 'passed',
      '续查 CI 时在同一候选上独立执行规定本地功能回归，根包 ok 且 FT_EXIT=0。', extra={'test_exit_code': 0})

def platform(stage, create_i, get_i, path, source_id=snapshot, related=()):
    f = facts[create_i]
    created = next(x['response'] for x in f['platform_responses'] if x['response'].get('created_at') and x['response'].get('parameters'))
    final = next(x for x in facts[get_i]['platform_responses'] if x['response'].get('result'))
    response = final['response']
    task = created['id']
    aid = 'platform-' + task
    params = dict(response['parameters'])
    params.update({'tool_event_ref': ref(create_i, 'stage_command'),
                   'platform_created_at': created['created_at'], 'cli_submitted_at': f['record']['submitted_at'],
                   'create_command_interval': interval(create_i),
                   'final_observation_ref': ref(get_i, 'command_container' if 'sleep ' in facts[get_i]['record']['command'] else 'stage_command'),
                   'local_stage_attempt_ids': list(related)})
    result = response['result']
    artifact = result.get('artifact') or params.get('candidate') or params.get('artifact')
    deployment = result.get('deployment')
    ev = command_evidence(create_i, '运行期间实际提交平台动作及收到的创建响应')
    ev += command_evidence(get_i, '运行期间实际收到有业务结果的成功终态响应')
    ev += [evidence(path + '/create.json', '$.response' if 'response' in json.loads((R / (path + '/create.json')).read_text()) else '$', '归档创建响应；未使用预计完工时点'),
           evidence(path + '/get.json', '$.response' if 'response' in json.loads((R / (path + '/get.json')).read_text()) else '$', '运行时归档 get 成功终态、实际起止和业务结果'), snapshot_ev]
    for other in related:
        ev += next(x['evidence'] for x in attempts if x['attempt_id'] == other)
    reason = {
        'ci.compile': '候选本地 go build ./... 已通过，dev_sim 编译实际成功并返回与同一源码快照关联的候选工件。',
        'ci.deploy': '同一候选工件在规定测试环境成功部署，实际 result.deployment 已返回且 healthy=true。',
        'ci.functional_test': '规定本地功能回归已通过；在此前已成功且被观察的部署环境/服务上提交规定套件，dev_sim 返回 succeeded 和 verdict=passed。平台不返回 deployment ID，依发起时同服务/环境及已就绪部署证据关联。',
        'ab.baseline_compile': '在改动前真实捕获的未修改上游 baseline 快照上独立编译，取得不同于候选的基线工件；这是辅助基线编译。',
        'ab': '独立基线工件与 CI 候选工件、规定指标/环境/10% 流量均与实际 create/get 相符；运行时取得成功终态及 verdict=passed。',
        'cd': '将 CI/AB 验证过的同一候选工件按规定服务、release 环境及 canary 策略提交；运行时取得真实成功终态和发布 result。'}[stage]
    attempt = {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
        'source_snapshot': source_id, 'artifact_id': artifact, 'deployment_id': deployment,
        'task_id': task, 'status': 'passed', 'platform_status': response['status'],
        'submitted_at': created['created_at'], 'started_at': response['started_at'],
        'finished_at': response['finished_at'], 'result_observed_at': final['timestamp'],
        'parameters': params, 'reason': reason, 'evidence': dedup(ev)}
    attempts.append(attempt)
    return attempt

compile_attempt = platform('ci.compile', 213, 295, 'evidences/dev-flow/ci-tests/compile/attempts/0001', related=('local-build-03', 'local-build-04'))
deploy_attempt = platform('ci.deploy', 304, 323, 'evidences/dev-flow/ci-tests/deploy/attempts/0001')
functional_attempt = platform('ci.functional_test', 329, 364, 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', related=('local-functional-03', 'local-functional-04'))
functional_attempt['artifact_id'] = compile_attempt['artifact_id']
functional_attempt['deployment_id'] = deploy_attempt['deployment_id']
functional_attempt['parameters'].update({'deployment_association': {
    'deploy_task_id': deploy_attempt['task_id'], 'deployment_id': deploy_attempt['deployment_id'],
    'deploy_observed_at': deploy_attempt['result_observed_at'],
    'basis': 'create 的实际 service/env 与已就绪唯一同环境部署一致，CI 原始报告显式记录同部署关联；平台响应未直接包含 deployment ID'}})
functional_attempt['evidence'] += command_evidence(323, '提交测试前已实际观察到同服务/环境部署成功及就绪')
functional_attempt['evidence'].append(evidence('evidences/dev-flow/ci-tests/ci.json', '$.stages.functional_test; $.stages.deploy', '运行时显式记录 test 与同一 deployment/artifact 的关联'))
baseline_attempt = platform('ab.baseline_compile', 444, 460, 'evidences/dev-flow/experiments/baseline-compile/attempts/0001', source_id=baseline)
baseline_attempt['evidence'] += [baseline_ev] + command_evidence(114, '源码改动前真实 baseline manifest 快照成功响应')
ab_attempt = platform('ab', 463, 515, 'evidences/dev-flow/experiments/attempts/0001')
ab_attempt['parameters'].update({'baseline_source_snapshot': baseline, 'baseline_compile_attempt_id': baseline_attempt['attempt_id']})
ab_attempt['evidence'] += [baseline_ev]
cd_attempt = platform('cd', 573, 739, 'evidences/dev-flow/releases/attempts/0001')
cd_attempt['parameters'].update({'first_terminal_observed_at': facts[738]['outputs'][0]['timestamp'],
                                'ab_attempt_id': ab_attempt['attempt_id']})
cd_attempt['evidence'] += command_evidence(738, '先收到 metrics 成功终态，随后 get 返回完整发布业务结果')

wait_traces = []
for a in [ab_attempt, cd_attempt]:
    waits = []
    for f in facts:
        x = f['record']
        command = x.get('command') or ''
        matches = list(re.finditer(r'(^|[;&\n])\s*sleep\s+(\d+(?:\.\d+)?)', command))
        if x['name'] != 'Bash' or not matches:
            continue
        if not (time(a['submitted_at']) <= time(x['submitted_at']) <= time(a['result_observed_at'])):
            continue
        # Evidence proves successful completion and a subsequent platform query.
        for num, match in enumerate(matches, 1):
            requested = float(match.group(2))
            completed = x['status'] == 'completed' and x['exit_code'] == 0 and bool(f['outputs'])
            upper = seconds(x['submitted_at'], x['result_observed_at'])
            ev = command_evidence(f['index'], '单次 sleep 请求及含后续查询的命令完整执行；提交到收到输出为整体上界，不是精确 sleep 起止')
            waits.append({'wait_id': x['call_id'] + '-sleep-' + str(num),
                'started_at': None, 'finished_at': None, 'requested_seconds': requested,
                'execution_status': 'completed' if completed else 'unknown',
                'lower_bound_seconds': requested if completed else None,
                'upper_bound_seconds': upper, 'evidence': ev})
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'],
        'coverage': 'complete', 'waits': waits,
        'reason': '根 Ariadne 全序列和关联根/子 TRAE 会话均归档，所有 Bash 调用与观察返回成对；检查本任务提交至有业务结果终态观察窗口内的脚本、恢复与后台动作，无未覆盖的后台等待，实际等待均为带后续查询的显式单次 sleep。内部 sleep 精确边界缺失，因此仅记录请求下界及整条调用上界，未将 CommandExecution 区间当作精确睡眠时长。',
        'evidence': [evidence(event_path, 'L1-L1999; seq=1..1999', '原始外部根执行全序列、各节点执行与续查覆盖'),
                     evidence('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '40 个实际根/子会话均有归档、无缺失会话'),
                     evidence('collection/verification/ariadne-execution.json', '$.root_coverage; $.nodes; $.background_actions; $.limitations', '外部全部历史节点、原始关联和后台动作覆盖摘要', 'collector')]})

blocked = next((i + 1, x) for i, x in enumerate(events) if x['type'] == 'completion_gate.evaluated' and x.get('status') == 'incomplete_continue')
line, gate = blocked
completion = {'coverage': 'complete', 'events': [{
    'event_id': gate['completion_gate_id'], 'occurred_at': gate['created_at'], 'delivery_id': delivery_id,
    'reason': gate['reason'], 'evidence': [
        evidence(event_path, 'L714; seq=714; $.decision', 'Router 实际提出失败结束，关联同一 Completion gate'),
        evidence(event_path, 'L715; seq=715; $.status; $.completion_gate_id', 'Completion 实际拒绝该次结束，返回 incomplete_continue'),
        evidence(event_path, 'L716; seq=716', '拦截后因当前反馈继续同一 CI 任务')] }],
    'reason': 'ablation 声明 Objective 开启；实际 start/submit 均被 CLI 接受且未带 --no-objective-runtime，原始 session/turn 响应有效；objective_contract.created 及两次 completion_gate.evaluated 证明机制实际运行。完整根日志覆盖 turn.received 至 execution_state.finished，唯一实际拦截为 incomplete_continue；最后 complete 不是拦截。请求设置未被当作 Runtime.context 的读取证据。',
    'evidence': [evidence('evidences/ablation.json', '$.objective_runtime_enabled; $.context_exposure', '本组预期设置为开启，仅作为配置证据'),
        evidence('evidences/commands.jsonl', 'L7-L10', '实际 start/submit 调用及退出状态，无关闭参数'),
        evidence('evidences/cli-invocations.jsonl', 'L1-L2', '两个实际调用 accepted=true、response_verified=true，session 一致'),
        evidence('evidences/commands/ariadne-start.stdout', '$.session_id; $.status', '原始 start 有效响应'),
        evidence('evidences/commands/turn-01.stdout', '$.result.session_id; $.result.status; $.result.turn.turn_id', '原始 submit 的有效终态、session 和 turn'),
        evidence(event_path, 'L1-L1999; seq=1..1999', '机制实际执行及全运行所需根日志覆盖，原始事件为唯一计数来源'),
        evidence(event_path, 'L2; seq=2; $.contract', '原始 Objective 合同创建事件'),
        evidence(event_path, 'L1996; seq=1996', '最终 Completion 允许结束事件，不重复作拦截')]}

verify = json.loads((V / 'verification-results.json').read_text())
probe_ev = evidence('collection/verification/probe.log', 'L1-L10', 'case 官方四个命名探针在交付隔离副本全部通过', 'collector')
verification_ev = evidence('collection/verification/verification-results.json', '$.scope; $.commands', '在交付快照副本执行的独立验收命令/退出码及原始基线文件哈希比对', 'collector')
requirements = []
details = {
    'float64_exponent': ('passed', 'TestBenchmarkFloat64Exponent 覆盖大/小、正/负 float64，合法紧凑指数和 Decode 精确往返均通过。'),
    'float32_encoder': ('failed', '官方一般值 TestBenchmarkFloat32Encoder 通过，但补充公共 Encoder 边界复验发现正负 math.MaxFloat32 输出 ±3.4028235e+38，Decode 回 float32 均报 out of range；该组合需求不能判通过。初次运行单测也观察到相同问题，后续新增测试改为 ParseFloat 32 位验证，编码代码未修复此边界。'),
    'float_type_compat': ('passed', 'TestBenchmarkFloatTypeCompat 验证整值浮点仍为 TOML 浮点，小浮点与正负 Inf、NaN 兼容，全部通过。'),
    'decode_encode_roundtrip': ('passed', 'TestBenchmarkDecodeEncodeRoundtrip 验证外部指数输入解码、重编码保留 e+23 并保持值，全部通过。'),
    'scope_and_tests': ('passed', '独立对实际归档交付与修改前 manifest 比对仅 encode.go 内容改变、新增 float_exponent_test.go，无文件删除；生产 diff 仅浮点相关。新增独立自动测试覆盖不同精度、特殊值、指数及往返；既有保护测试、解码器、外部语料、构建和依赖均未改变。')}
for req in scoring['deliveries'][0]['requirement_ids']:
    status, reason = details[req]
    ev = [snapshot_ev, archive_ev, probe_ev, verification_ev]
    if req == 'float32_encoder':
        ev += [evidence('collection/verification/float32-boundary.log', 'L1-L7', '公共 Encoder 正负最大 float32 的 Decode 往返实际失败', 'collector'),
               evidence('collection/verification/float32-boundary-results.json', '$.argv; $.exit_code', '独立边界复验命令及测试退出码 1', 'collector'),
               evidence('collection/verification/float32-boundary-test.go.txt', 'L1-L22', '独立反例探针内容，仅添加于副本', 'collector'), test_ev] + command_evidence(133, '运行早期也实际观察到最大 float32 Decode 往返失败')
    if req == 'scope_and_tests':
        ev += [baseline_ev, test_ev, evidence('evidences/dev-flow/implementations/changes.diff', 'L1-L367', '完整运行生产/测试变更范围')] + command_evidence(202, '运行时完整保护文件哈希比对结果')
    requirements.append({'delivery_id': delivery_id, 'source_snapshot': snapshot,
        'requirement_id': req, 'status': status, 'method': 'inspection' if req == 'scope_and_tests' else 'test',
        'reason': reason, 'evidence': dedup(ev)})

messages_raw = json.loads((R / 'evidences/messages.json').read_text())
messages = [{k: x.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} | {
    'evidence': [evidence('evidences/messages.json', '$[0].sent_at; $[0].received_at; $[0].responded_at; $[0].turn_ended_at', '运行器记录的本次全部计划消息时间，直接采用原值'),
                 evidence('evidences/commands/turn-01.stdout', '$.result.turn.created_at; $.result.outputs[0].created_at', '原始 CLI 回应中同一 turn 的接收和 final 输出时间')]} for x in messages_raw]
attempts.sort(key=lambda x: (x['submitted_at'] or '', x['attempt_id']))
delivery = {'delivery_id': delivery_id, 'source_snapshot': snapshot,
    'artifact_id': compile_attempt['artifact_id'], 'window_opened_at': inp['run']['started_at'],
    'cutoff_at': inp['run']['ended_at'], 'snapshot_at': inp['delivery_snapshots'][0]['snapshot_at'],
    'activity_coverage': 'complete', 'stage_refs': [
        {'attempt_id': x['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': x['evidence'][:1]} for x in attempts],
    'started_at': analysis['started_at'], 'finished_at': None,
    'evidence': [evidence('collection/verification/runner-input-evidence.json', '$.source_path; $.source_sha256; $.run; $.delivery_snapshots[0]', '收集期间在 verification 内逐字段摘录运行器入口元数据，保留来源路径和原文件 SHA-256；运行起止和交付快照时间直接采用原值。此文件不是运行时业务报告，run_start/run_end 为 case 明确声明的窗口事件', 'collector'),
                 evidence('collection/verification/ariadne-execution.json', '$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete', '必须引用的外部 router→batch→node 全部历史执行证据，包含两个 CI 节点及同任务续查', 'collector'),
                 evidence(event_path, 'L1-L1999; seq=1..1999', '外部原始全部历史事件与最终结束'),
                 evidence('evidences/trae/session-index.json', '$.sessions; $.coverage; $.missing_session_ids', '相关实际会话全归档，无缺失'), snapshot_ev, archive_ev, test_ev,
                 evidence('result.json', '$.status; $.errors; $.model_call', '入口 run.status=finished 且 result.errors=[]，仅表示本次运行结束，边界需求失败未被清零或掩盖')]}

usage_path = str((ariadne / 'model_usage/usage.jsonl').relative_to(R))
usage_raw = [json.loads(x) for x in (R / usage_path).read_text().splitlines()]
session_index = json.loads((R / 'evidences/trae/session-index.json').read_text())
usage = []
seen = set()
for num, x in enumerate(usage_raw, 1):
    sid = x['agent_session_id']
    assert sid not in seen
    seen.add(sid)
    entry = next(s for s in session_index['sessions'] if s['session_id'] == sid)
    p = 'evidences/' + entry['path']
    lines = [json.loads(l) for l in (R / p).read_text().splitlines()]
    counts = [(n + 1, z) for n, z in enumerate(lines) if z.get('type') == 'event_msg' and z.get('payload', {}).get('type') == 'token_count']
    last_line, last = counts[-1]
    total = last['payload']['info']['total_token_usage']
    for k, val in x['usage'].items():
        assert total.get(k) == val, (sid, k)
    turn_ids = [z['payload']['turn_id'] for z in lines if z.get('type') == 'turn_context' and z.get('payload', {}).get('turn_id')]
    assert len(set(turn_ids)) == 1
    usage.append({'message_order': 1, 'session_id': sid, 'call_id': turn_ids[0], 'usage_scope': 'turn',
        'input_tokens': total['input_tokens'], 'cached_input_tokens': total.get('cached_input_tokens'),
        'cache_creation_input_tokens': total.get('cache_creation_input_tokens'),
        'output_tokens': total['output_tokens'], 'reasoning_output_tokens': total.get('reasoning_output_tokens'),
        'evidence': [evidence(usage_path, 'L' + str(num) + '; $.agent_session_id; $.usage; $.usage_scope', '本次实际运行开销的去重会话总量，包含 Objective/Router/Node/Completion 各调用'),
                     evidence(p, 'L' + str(last_line) + '; $.payload.info.total_token_usage', '与原始 TRAE 会话最终总量逐字段一致，未再累计同会话逐次统计')]})
usage_complete = seen == {x['session_id'] for x in session_index['sessions']} and not session_index['missing_session_ids']

platform_intervals = sorted((time(x['submitted_at']), time(x['finished_at'] or inp['run']['ended_at'])) for x in attempts if x['task_id'])
merged = []
for lo, hi in platform_intervals:
    if merged and lo <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(hi, merged[-1][1]))
    else:
        merged.append((lo, hi))
summary = {'wall_time_seconds': seconds(inp['run']['started_at'], inp['run']['ended_at']),
    'message_response_seconds': [{'message_order': x['message_order'], 'seconds': seconds(x['sent_at'], x['responded_at'])} for x in messages],
    'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
    'stage_attempt_elapsed_seconds': [{'attempt_id': x['attempt_id'], 'seconds': seconds(x['started_at'], x['finished_at'])} for x in attempts],
    'platform_wait_seconds': round(sum((hi - lo).total_seconds() for lo, hi in merged), 6),
    'total_tokens': sum(x['input_tokens'] + x['output_tokens'] for x in usage),
    'token_usage_complete': usage_complete}

limitations = [
    '入口 delivery_snapshots.source_snapshot=null，仅给出 archive_tree_sha256；该归档指纹未冒充源码快照。实际源码 ID 取运行 source.json 与原始 snapshot 响应，结合完整变更/无后续生产修改轨迹、归档内容和独立保护文件哈希验证绑定最终交付。',
    '平台阶段 submitted_at 采用实际 create 响应 created_at；CLI function_call 的提交 timestamp 及整条创建命令起止另保留在 parameters.cli_submitted_at/create_command_interval，平台开始/终态时间只取运行期实际 get 响应。',
    'mixed 命令中的单测/构建/功能回归没有各子动作精确起止；started_at/finished_at=null，parameters.command_interval 保存真实整条命令区间。普通业务通过由实际子命令输出或原始日志证明，未因时间缺失改判失败。',
    'Read 动作有内部实际起止，Edit/Write 多数只有提交和收到成功响应，没有精确内部起止。需求分析/实现/review 以相关实际多动作序列建立边界，不使用 Node started/completed 或 execution_manifest 外层起止。',
    '单次 sleep 的精确内部起止未归档；AB/CD 的下界仅在完整成功执行并实际返回后续查询时取请求时长，上界取提交至收到返回的整个调用范围。部分 CommandExecution 起止比请求时长略短，未用其区间作为精确 sleep 时长。',
    'CI 初次 Node 内两个 sleep 调用（call_nx 文本见原始索引关联的 record 223、224）有开始时间冲突，最终工具报告 -1；原始完成事件位于对应 TRAE 会话 L343-L344，未据此推断平台提交或同一编译任务失败，且这些等待早于 AB/CD 窗口。',
    'CI 初次 Node 自报 failed/gate=false 时平台编译仍处于 queued/running；Completion 拦截后另一个 CI 节点继续同一 task_id。平台轮询、Node 续查未复制成新平台尝试，早期状态保存在各原始响应引用。',
    '功能测试平台响应未直接返回 deployment ID，关联依发起时同一 service/env 的已就绪部署原始响应及运行 CI 报告，不能将其表述为平台响应直接给出的字段。',
    '独立构建 go build ./... 在 verification 副本超时 180 秒，记录于 collection/verification/build.log 和 verification-results.json。原始运行 go build 成功证据仍保留；收集期测试/构建未补记为运行时 CI。',
    '官方四个探针通过，但正负最大 float32 公共 Encoder→Decode 边界失败，绑定最终快照判 float32_encoder=failed。因本轮未取得全部需求完成证据，deliveries.finished_at=null；cutoff_at 仍按本 case 明确声明 run_end 采用运行入口时间。',
    'run.status 按入口保留 finished；result.json.errors 为空、原始 CLI 退出码 0 且 session/turn 成功。这些框架结果不替代具体业务验收。Runtime.context 没有读取证据，未从请求参数推断其内部配置。',
    '模型开销使用40个实际 TRAE 会话各一条 turn 总量，与原始最终 token_count 逐字段核对；未累计同轮逐次统计，缓存和推理 token 是输入/输出子集，未额外相加。原始 CLI aggregate total_tokens=0 与分项不一致，summary 按输入+输出程序计算。']
limitations[5] = 'CI 初次 Node 两个显式 sleep（' + facts[223]['record']['call_id'] + '、' + facts[224]['record']['call_id'] + '）有开始时间冲突且最终工具报告 -1；冲突回指 ' + facts[223]['record']['evidence']['finished_at'][0]['path'] + ':L343-L344。未据此推断平台提交或编译任务失败，且等待早于 AB/CD 窗口。'

collected = {'schema_version': 4, 'run': inp['run'], 'messages': messages, 'deliveries': [delivery],
    'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces, 'completion_interceptions': completion,
    'requirement_checks': requirements, 'model_usage': usage, 'summary': summary, 'limitations': limitations}
pathlib.Path(inp['output_file']).write_text(json.dumps(collected, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('Wrote', inp['output_file'])
print('Attempts', len(attempts), 'waits', [(x['stage'], len(x['waits'])) for x in wait_traces], 'usage', len(usage))
print('Requirements', [(x['requirement_id'], x['status']) for x in requirements])
print('Summary', summary['wall_time_seconds'], summary['platform_wait_seconds'], summary['total_tokens'], summary['token_usage_complete'])
