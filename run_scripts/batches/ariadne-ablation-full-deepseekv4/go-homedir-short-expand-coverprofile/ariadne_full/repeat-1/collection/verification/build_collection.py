import datetime as dt
import hashlib
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
input_path = B / 'collection/collect-input.json'
input_audit = {
    'source_input': {'path': 'collection/collect-input.json', 'sha256': hashlib.sha256(input_path.read_bytes()).hexdigest(), 'locators': ['$.run', '$.delivery_snapshots']},
    'run': I['run'],
    'delivery_snapshots': I['delivery_snapshots'],
    'note': '收集期间对运行器入口作直接转录和文件指纹核验。时间与身份取自指定入口，不是新的运行时观测，也不从 mtime、最终工作区或 CLI 边界推算。原始入口只读。'
}
(V / 'runner-input-audit.json').write_text(json.dumps(input_audit, ensure_ascii=False, indent=2) + '\n')
A = json.loads((V / 'raw-audit.json').read_text())
X = A['tool_calls']
E = json.loads((V / 'ariadne-execution.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
Q = json.loads((V / 'independent-verification.json').read_text())
DID = S['deliveries'][0]['delivery_id']
SRC = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
BASESRC = json.loads((B / 'evidences/dev-flow/experiments/baseline-compile/meta.json').read_text())['baseline_source_snapshot']
ART = 'sim://artifacts/compile_3d21fb45d2fa70f46de6677c6ef0324c'
DEPLOY = 'sim://deployments/deploy_abaf9d3c41e579789c6ac15140c3f869'
ROOT = 'evidences/ariadne/sessions/' + E['session_id']

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def refs(i, note='原始调用、执行事件与工具响应'):
    e = X[i]['event']
    result = []
    seen = set()
    for k, rr in e['evidence'].items():
        for r in rr:
            key = (r['path'], r['line'])
            if key not in seen:
                seen.add(key)
                result.append(ev(r['path'], 'L' + str(r['line']), note + '；' + k))
    for r in X[i]['item_events']:
        if (r['path'], r['line']) not in seen:
            result.append(ev(r['path'], 'L' + str(r['line']), note + '；实际 item 事件'))
    return result

def toolref(i, scope):
    e = X[i]['event']
    return {k: e[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}

def interval(i):
    e = X[i]['event']
    return {k: e[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}

def finished(i):
    e = X[i]['event']
    if e['finished_at']:
        return e['finished_at']
    events = [r for r in X[i]['item_events'] if r['payload']['type'] == 'item_completed']
    return events[-1]['timestamp'] if events else None

def seconds(start, end):
    if start is None or end is None:
        return None
    return round((dt.datetime.fromisoformat(end.replace('Z', '+00:00')) - dt.datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds(), 6)

attempts = []
def add(stage, aid, reason, evidence, status='passed', source=SRC, artifact=None, deployment=None, task=None, platform=None, times=None, parameters=None):
    a = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid, 'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task, 'status': status, 'platform_status': platform, 'submitted_at': None, 'started_at': None, 'finished_at': None, 'result_observed_at': None, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}
    if times:
        a.update(times)
    attempts.append(a)
    return a

def sequence(stage, aid, ids, reason, extra, source=SRC, status='passed'):
    assert stage in {'requirement_analysis', 'implementation', 'ci.rule_check'}
    first, last = X[ids[0]]['event'], X[ids[-1]]['event']
    return add(stage, aid, reason, sum((refs(i) for i in ids), []) + extra, status=status, source=source,
        times={'submitted_at': first['submitted_at'], 'started_at': first['started_at'], 'finished_at': finished(ids[-1]), 'result_observed_at': last['result_observed_at']},
        parameters={'tool_event_ref': toolref(ids[0], 'action_sequence'), 'action_sequence': [{'tool_event_ref': toolref(i, 'action_sequence'), 'action': X[i]['event']['name'], 'command': X[i]['event']['command'], 'arguments': X[i]['arguments'], 'interval': interval(i)} for i in ids]})

def command_container(i, stage, aid, reason, source=SRC, status='passed', extra=None):
    assert X[i]['event']['scope_hint'] == 'command_container'
    return add(stage, aid, reason, refs(i) + (extra or []), source=source, status=status,
        times=interval(i), parameters={'tool_event_ref': toolref(i, 'command_container'),
            'command': X[i]['event']['command'], 'arguments': X[i]['arguments'],
            'command_interval': interval(i), 'tool_exit_code': X[i]['event']['exit_code'],
            'interval_note': '本辅助尝试的动作范围是整条实际工具命令，四个时点来自该命令；不把区间当作内部各子动作的精确起止，不覆盖其他准备调用。'})

for i, label, reason in [
    (1, 'cli-check', '实际命令核验工作区及 dev_sim 路径和版本；原始 stdout 返回 /usr/bin/dev_sim、0.2.9。'),
    (10, 'snapshot-probe', '实际 snapshot 探针返回合法 sha256 响应；排除整个目录的零项结果只证明 CLI 支持，不用作源码快照。'),
    (11, 'skills-before', '实际查询三类项目 skill 的初始状态，原始响应均为 missing；本辅助动作是状态查询，不宣称此前已安装。'),
    (13, 'skills-install', '实际安装响应确认 codex、claude-code、traex 三类项目 skill installed。'),
    (14, 'skill-files-check', '实际命令分别验证三处 SKILL.md 和 references/snapshot.md 可读，原始输出全部 OK。'),
    (15, 'skills-after', '实际复查三类 skill 均为 current，并复查 CLI snapshot 支持和安装记录。'),
    (16, 'records-write', '实际命令在已有核验后写入准备记录，并输出产物文件及 installation.json；单独保留该写入命令区间。'),
    (18, 'records-validate', '实际执行 installation.json 与 result.json 的 schema 校验，原始 stdout 明确 PASSED。')
]:
    command_container(i, 'environment_preparation', 'prepare-' + label, reason, source=None)
analysis = sequence('requirement_analysis', 'analysis-01', [36, 37, 42, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73], '读取原源码和测试，整理空串、单独 ~、普通路径、分隔符、用户路径拒绝、修改范围、夹具恢复和 CI/AB/CD 验收项；计划生成脚本两次校验失败后修正，最终计划与引用校验通过。边界取实际读取至最后校验的动作序列。', [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.todos', '内容可验证需求、范围、兼容性、验收和后续阶段计划')], source=BASESRC)
analysis['parameters']['failed_actions'] = [{'tool_event_ref': toolref(i, 'command_container'), 'exit_code': X[i]['event']['exit_code'], 'output': X[i]['outputs'], 'interval': interval(i)} for i in [59, 62, 64]]
analysis['evidence'] += refs(59, '分析环境检查失败，随后恢复；不抹除失败事实')
sequence('implementation', 'implementation-01', [83, 84, 102, 103, 112, 115, 118, 119, 120, 121, 122, 123, 124, 125, 128, 131, 132, 133, 134, 135, 136, 137, 139], '实际读取需求、编辑 Expand 和回归测试、运行本地验证并生成匹配候选快照；保存首次覆盖率失败与恢复。候选归档文件哈希匹配运行时 manifest，生产改动限于 Expand。结束为最后实际候选核验，不采用外层节点时长。', [ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.raw_responses.review.response.manifest', '运行时源码和测试标识及文件哈希'), ev('evidences/dev-flow/implementations/changes.diff', 'L1-L68', '实际生产和测试差异'), ev('collection/verification/independent-verification.json', '$.files; $.scope', '独立核验归档候选和范围', 'collector')])

rule = sequence('ci.rule_check', 'rule-check-01', [170, 173, 175, 177, 178], '运行时实际比较候选源码、测试和 review 快照及 git diff；只变更 homedir.go 的 Expand 与 homedir_test.go，旧测试保留，Dir/依赖/构建配置未变。夹具原件哈希在恢复后与初始夹具一致，全轨迹未发现写入夹具的动作。', [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule-report.json', '$', '实际规则报告，结合原始 diff 和夹具证据核验'), ev('collection/verification/independent-verification.json', '$.scope', '独立源码范围检查', 'collector')] + refs(124, '恢复后保留夹具 SHA256') + refs(99, '恢复前夹具读取和目录核验'))

def local(i, stage, aid, reason, status='passed', mixed=False, extra=None):
    t = interval(i)
    if mixed:
        t = t | {'started_at': None, 'finished_at': None}
    p = {'tool_event_ref': toolref(i, 'command_container' if mixed else 'stage_command'), 'command': X[i]['event']['command'], 'command_interval': interval(i), 'tool_exit_code': X[i]['event']['exit_code']}
    if mixed:
        p['interval_note'] = '整条命令包含多个业务动作，其 CommandExecution 区间不能当作内部子命令的精确起止。'
    return add(stage, aid, reason, refs(i) + (extra or []), status=status, times=t, parameters=p)

local(119, 'ci.local_build', 'local-build-implementation-01', '原始 stdout 的 build-exit=0 证明本地构建通过；本辅助动作由后续模拟编译组合引用。')
local(120, 'ci.local_functional_test', 'local-expand-implementation-01', '运行时 TestExpand 命令成功且 regression-exit=0；本辅助动作不替代部署上的模拟测试。')
local(121, 'ci.unit_test', 'unit-implementation-01', '第一次带覆盖率完整测试实际失败：ci-fixtures/coverage.out 为目录。shell 最后 echo 返回 0，但测试自身 coverage-first-exit=1。', status='failed')
unit1 = local(122, 'ci.unit_test', 'unit-implementation-02', '换新可写文件重跑相同带覆盖率完整目标测试，coverage-recover-exit=0，实际报告存在；夹具保留。', extra=refs(124) + [ev('evidences/dev-flow/implementations/logs/coverage.out', 'entire file', '运行产生的有效 Go coverprofile')])
unit1['parameters'].update({'test_exit_code': 0, 'statement_coverage_percent': 40.6, 'coverage_report': 'evidences/dev-flow/implementations/logs/coverage.out'})
local(137, 'ci.additional_unit_test', 'unit-additional-01', '额外执行 GO111MODULE=off go test -count=1 ./...，实际 full-test-exit=0；该辅助测试未生成覆盖率报告。')
local(182, 'ci.unit_test', 'unit-ci-01', 'CI 节点再次执行原覆盖率目录路径，原始输出 EXIT_CODE=1、is a directory；保留实际失败，不从 shell 外层退出码判断成功。', status='failed')
unit2 = local(184, 'ci.unit_test', 'unit-ci-02', 'CI 节点换新文件重跑完整覆盖率测试，测试自身 EXIT_CODE=0，实际报告存在并被读取；覆盖率 40.6%。同一命令还有功能回归，只记录整条命令区间，单测内部精确起止未知。', mixed=True, extra=refs(185) + refs(124) + [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0002/coverage.out', 'entire file', '运行实际产生的完整 Go 覆盖率报告')])
unit2['parameters'].update({'test_exit_code': 0, 'statement_coverage_percent': 40.6, 'coverage_report': 'evidences/dev-flow/ci-tests/unit-test/attempts/0002/coverage.out'})
local(184, 'ci.local_functional_test', 'local-expand-ci-01', '与覆盖率恢复在同一命令中执行 TestExpand 回归，功能测试自身 EXIT_CODE=0；内部精确起止无法分离。', mixed=True)
local(191, 'ci.local_build', 'local-build-ci-01', '运行时本地 go build 的 EXIT_CODE=0；后面的帮助查询是附带诊断信息，整条命令只承担一次本地构建业务动作，保留实际 CommandExecution 四个时点。')

platforms = {}
for task in sorted(set(r['response']['id'] for r in A['platform_responses'])):
    rr = [r for r in A['platform_responses'] if r['response']['id'] == task]
    create = rr[0]
    terminal = next(r for r in rr if r['response'].get('result') and r['response'].get('finished_at'))
    d = terminal['response']
    first = X[create['tool_index']]['event']
    stage = {'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}.get(d['kind'], 'ab.baseline_compile' if task.endswith('4e432549') else 'ci.compile')
    source = d['parameters'].get('ref') if d['kind'] == 'compile' else SRC
    artifact = d['result'].get('artifact', ART)
    if d['kind'] == 'ab':
        artifact = d['result']['candidate']
    evidence = refs(create['tool_index'], '平台创建实际调用与响应') + refs(terminal['tool_index'], '平台成功终态、实际起止和观察时间')
    p = d['parameters'].copy()
    p.update({'request_id': d['request_id'], 'platform_created_at': d['created_at'], 'platform_result': d['result'], 'tool_event_ref': toolref(create['tool_index'], 'command_container'), 'observations': [{'observed_at': r['observed_at'], 'platform_status': r['response']['status'], 'evidence': [ev(r['path'], 'L' + str(r['line']), '本次实际平台状态响应')]} for r in rr]})
    reason = '参数及工件与候选一致，实际平台成功终态和结果已在本轮窗口内观察。'
    deployment = None
    if stage == 'ci.compile':
        evidence += refs(191) + refs(170)
        p['local_build_attempt_id'] = 'local-build-ci-01'
        reason = '同候选本地 go build 成功，dev_sim 编译取得成功终态并产出对应源码快照工件。'
    if stage == 'ab.baseline_compile':
        evidence += refs(323, '实际从 case 未修改源码生成基线快照')
        reason = '以本 case 未修改源码的独立快照编译基线工件；跨节点续查仍为同一平台 task，辅助阶段不替代候选编译。'
        p['baseline_source_path'] = 'case_snapshot/setups/go-homedir'
    if stage == 'ci.deploy':
        deployment = d['result']['deployment']
        assert d['result']['healthy'] is True
        reason = '同一候选工件部署到规定测试环境，实际结果 healthy=true，保留返回的 deployment 标识。'
    if stage == 'ci.functional_test':
        deployment = DEPLOY
        p['deployment_binding'] = {'method': 'creation_context', 'deployment_returned_by_test': False, 'deployment_task_id': 'deploy_abaf9d3c41e579789c6ac15140c3f869', 'deployment_observed_at': '2026-12-05T09:25:09.561Z', 'service': d['parameters']['service'], 'env': d['parameters']['env']}
        p['local_functional_attempt_id'] = 'local-expand-ci-01'
        evidence += refs(184) + refs(226)
        reason = '本地 TestExpand 自身退出码为 0；规定服务、环境和套件的模拟功能测试 verdict=passed。测试未返回 deployment ID，关联由提交前已观察到的同服务、同环境唯一就绪候选部署证明。'
    if stage == 'ab':
        assert d['result']['verdict'] == 'passed'
        p['baseline_source_snapshot'] = BASESRC
        p['baseline_compile_attempt_id'] = 'platform-compile_4f3ae475d7614898a26dd5074e432549'
        evidence += refs(323) + refs(170) + refs(185)
        reason = '基线为 case 未修改源码独立编译工件，候选为 CI 工件；指标、环境、10% 流量正确，实验成功终态且 verdict=passed。'
    if stage == 'cd':
        assert d['result']['verdict'] == 'released'
        reason = '实际发布 CI/AB 验证的同一候选工件，服务、发布环境、canary 策略正确，取得 succeeded 与 released 终态。'
    a = add(stage, 'platform-' + task, reason, evidence, source=source, artifact=artifact, deployment=deployment, task=task, platform=d['status'], times={'submitted_at': first['submitted_at'], 'started_at': d['started_at'], 'finished_at': d['finished_at'], 'result_observed_at': terminal['observed_at']}, parameters=p)
    platforms[task] = a

for i, label, reason in [
    (288, 'candidate-read', '实际读取此前候选编译成功响应，核验 CI 工件；读取旧响应不是新平台尝试。'),
    (289, 'creation-read', '实际读取此前候选编译创建响应以核验来源；其中 queued 是创建时历史状态，不替代已观察的成功终态。'),
    (322, 'candidate-snapshot', '实际重新核验候选源码和测试快照，与此前 CI 候选一致。'),
    (323, 'baseline-snapshot', '实际从本 case 未修改的上游源码生成独立基线快照；该动作未创建编译或 AB 任务。'),
    (328, 'baseline-poll', '实际查询同一基线编译 task，响应仍为 queued；单独保留此次查询命令，平台尝试仍只记录一次。')
]:
    command_container(i, 'ab.preparation', 'ab-preparation-' + label, reason,
        source=BASESRC if i == 323 else SRC)
pre = command_container(334, 'ab.preparation', 'ab-preparation-monitor-interrupted',
    '首次 AB 准备阶段的 sleep 后查询命令以 exit_code=-1 终止，未取得 function_call_output，result_observed_at 保持 null。此失败属于本地监控命令；已提交的基线编译仍是原平台尝试，AB 实验尚未提交。',
    status='failed', extra=E['nodes'][4]['evidence'])
pre['parameters']['node_business_status'] = E['nodes'][4]['reported_business_status']
pre['parameters']['node_result_available_at'] = E['nodes'][4]['result_available_at']
pre['parameters']['baseline_task_id'] = 'compile_4f3ae475d7614898a26dd5074e432549'
pre['parameters']['interrupted_wait'] = {'tool_event_ref': toolref(334, 'command_container'), 'requested_seconds': 300, 'command_interval': interval(334), 'execution_status': 'interrupted', 'actual_sleep_started_at': None, 'actual_sleep_finished_at': None, 'upper_bound_seconds': seconds(X[334]['event']['started_at'], X[334]['event']['finished_at']), 'note': '原始 CommandExecution 以 exit_code=-1 终结，未取得 sleep 之后查询响应；不能把请求时长当实际睡眠下界。'}
pre['parameters']['failed_wait_query'] = {'tool_event_ref': toolref(337, 'command_container'), 'interval': interval(337), 'output': X[337]['outputs']}
pre['evidence'] += refs(337)
command_container(337, 'ab.preparation', 'ab-preparation-wait-query-failed',
    '实际 wait 调用返回 exec cell 61784 not found；没有可用的内部等待起止事件，started_at/finished_at 保持 null，保留调用提交和收到错误的时点。', status='failed')

waits = []
for stage, task in [('ab', 'ab_e58a41ae9b49c7d51247e9441b35f047'), ('cd', 'cd_a947605374eb743de1638b071860ddc6')]:
    a = platforms[task]
    ww = []
    for x in X:
        e = x['event']
        if not (e['submitted_at'] and a['submitted_at'] <= e['submitted_at'] <= a['result_observed_at']):
            continue
        m = re.search(r'\bsleep\s+(\d+(?:\.\d+)?)\b', e['command'])
        if not m:
            continue
        requested = float(m.group(1))
        command_s = seconds(e['started_at'], e['finished_at'])
        envelope_s = seconds(e['submitted_at'], e['result_observed_at'])
        assert e['status'] == 'completed' and e['exit_code'] == 0
        upper = max(z for z in [command_s, envelope_s] if z is not None)
        lower = requested if upper >= requested else None
        ww.append({'wait_id': stage + '-' + e['call_id'], 'started_at': None, 'finished_at': None, 'requested_seconds': requested, 'execution_status': 'completed', 'lower_bound_seconds': lower, 'upper_bound_seconds': upper, 'evidence': refs(x['index'], '单次显式 sleep 实际完成；sleep 精确起止未知。CommandExecution=' + str(e['started_at']) + '..' + str(e['finished_at']) + '，整条命令区间=' + str(command_s) + ' 秒；调用提交至返回=' + str(envelope_s) + ' 秒作为保守整体上界；下界仅在 sleep 后动作成功并返回时采用请求值。')})
    waits.append({'attempt_id': a['attempt_id'], 'task_id': task, 'stage': stage, 'coverage': 'complete', 'waits': ww, 'reason': '原始 Ariadne 全序列与全部关联 TRAE 会话/命令可查，范围内全部 sleep 调用均有 CommandExecution 终态和原始返回；运行脚本内容可查。命令包含 sleep 加查询，不能将命令起止填成 sleep 精确起止。完成命令请求时长可作下界，调用提交至返回作保守上界；披露毫秒时钟与请求时长的微小差异。基线编译前的中断等待另在辅助尝试保留，未移入已提交 AB 任务范围。', 'evidence': [ev('collection/verification/ariadne-execution.json', '$.root_coverage; $.nodes; $.routes', '外部全历史与会话关联覆盖', 'collector')] + sum((w['evidence'] for w in ww), [])})

root_rows = [json.loads(l) for l in (B / ROOT / 'events.jsonl').read_text().splitlines()]
events = []
for line, d in enumerate(root_rows, 1):
    if d['type'] == 'completion_gate.evaluated' and d['status'] == 'incomplete_continue':
        events.append({'event_id': d['completion_gate_id'], 'occurred_at': d['created_at'], 'delivery_id': DID, 'reason': d['reason'], 'evidence': [ev(ROOT + '/events.jsonl', 'L' + str(line), 'Completion 实际阻止结束并要求继续'), ev(ROOT + '/events.jsonl', 'L' + str(line - 1), '执行方实际尝试 Router end(kind=failed)'), ev(ROOT + '/events.jsonl', 'L' + str(line + 1), '拦截后恢复调度同一业务流程')]})
completion = {'coverage': 'complete', 'events': events, 'reason': '实际 start/submit 均未带 --no-objective-runtime，CLI 接受并返回同一 session/turn 成功响应；Objective Contract 创建、两次 Completion 评估与最终执行结束原始事件覆盖本轮全程。仅一条 incomplete_continue 是实际结束拦截；最终 complete 不计拦截。不据请求参数声称读取了 Runtime.context。', 'evidence': [ev('evidences/ablation.json', '$.objective_runtime_enabled', '运行器记录的预期设置，结合实际事件核验'), ev('evidences/commands.jsonl', 'L7-L10', 'start/submit 实际命令及退出'), ev('evidences/cli-invocations.jsonl', 'L1-L2', 'CLI 接受参数及响应验证'), ev('evidences/commands/ariadne-start.stdout', '$.session_id; $.status', '实际 start session 和有效响应'), ev('evidences/commands/turn-01.stdout', '$.result.session_id; $.result.status; $.result.turn.turn_id', '实际 submit 的有效 session/turn 成功响应'), ev(ROOT + '/events.jsonl', 'L1-L1823', '完整外部执行事件，从收到消息至执行结束；包含 L2 Objective 创建、L1031 拦截和 L1820 最终 Completion 评估')]}

checks = []
probes = {'empty_path': 'TestBenchmarkEmptyPath', 'lone_tilde': 'TestBenchmarkLoneTilde', 'relative_paths': 'TestBenchmarkRelativePaths', 'separator_and_error': 'TestBenchmarkSeparatorAndError'}
probe_lines = (V / 'benchmark-probes.log').read_text().splitlines()
for req in S['deliveries'][0]['requirement_ids']:
    evidence = [ev('collection/verification/independent-verification.json', '$.files', '需求验收副本的源码及测试哈希与本轮运行时快照匹配', 'collector'), ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.raw_responses.review.response.manifest', '本轮候选标识和实际文件哈希')]
    if req in probes:
        name = probes[req]
        line = next(i for i, s in enumerate(probe_lines, 1) if s.startswith('--- PASS: ' + name))
        evidence.append(ev('collection/verification/benchmark-probes.log', 'L' + str(line), '规定独立功能探针通过；命令与退出码见同文件 L1-L3', 'collector'))
        method = 'test'
        reason = {'empty_path': '空字符串原样返回且无错误或 panic。', 'lone_tilde': '单独 ~ 返回 Dir() 对应的当前主目录。', 'relative_paths': '普通单字符、相对路径和绝对路径均原样返回。', 'separator_and_error': '~/ 与 ~\\ 的历史分隔符行为保持，其他用户路径返回错误。'}[req]
    else:
        method = 'inspection'
        reason = '候选仅改变 Expand 和增补回归，空串、单独 ~、普通单字符及已有展开行为均新增覆盖；原测试行保留，Dir/依赖/构建配置未变、未新增 go.mod。运行时夹具原件在失败恢复后哈希与初始 setup 一致，覆盖全部写入动作的轨迹未发现夹具修改。'
        evidence += [ev('collection/verification/independent-verification.json', '$.scope', '范围、旧测试保留、隔离夹具和构建结构核验', 'collector'), ev('evidences/dev-flow/implementations/changes.diff', 'L1-L68', '生产与测试新增范围'), ev('evidences/delivery-snapshots/' + DID + '/homedir_test.go', 'L29-L89', '交付候选的回归覆盖')] + refs(124, '运行时夹具原件保留哈希') + refs(99, '原件读取')
    checks.append({'delivery_id': DID, 'source_snapshot': SRC, 'requirement_id': req, 'status': 'passed', 'method': method, 'reason': reason, 'evidence': evidence})

usage = []
seen_usage = set()
for r in A['usage_records']:
    p = r['payload']
    key = (p['session_id'], p['turn_id'] + ':' + p['response_id'])
    if key in seen_usage:
        continue
    seen_usage.add(key)
    u = p['usage']
    usage.append({'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call', **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}, 'evidence': [ev(r['path'], 'L' + str(r['line']) + '; $.payload.usage; $.payload.turn_id; $.payload.response_id', '逐模型响应原始 usage；response_id 在不同 turn 会重置，call_id 以原始 turn_id:response_id 消歧，按 session_id+call_id 去重。输入含缓存、输出含 reasoning，不重复加子集')]})

attempts.sort(key=lambda a: (a['submitted_at'] or '', a['attempt_id']))
snapshot = I['delivery_snapshots'][0]
delivery = {'delivery_id': DID, 'source_snapshot': SRC, 'artifact_id': ART, 'window_opened_at': I['run']['started_at'], 'cutoff_at': I['run']['ended_at'], 'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts], 'started_at': next(a['started_at'] for a in attempts if a['started_at']), 'finished_at': platforms['cd_a947605374eb743de1638b071860ddc6']['result_observed_at'], 'evidence': [ev('collection/verification/ariadne-execution.json', '$.routes; $.nodes; $.invalidations; $.root_coverage; $.business_actions_complete', '本次外部 router→batch→node 全历史，包含 AB 未完成尝试与拦截后续查；非仅最终节点映射', 'collector'), ev('collection/verification/runner-input-audit.json', '$.source_input; $.run; $.delivery_snapshots[0]', '对指定运行器入口的直接转录和指纹核验；运行身份及交付时间来自入口，不是新运行时观测', 'collector'), ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.raw_responses.review.response.manifest', '运行时声明的候选身份，非归档树指纹'), ev('collection/verification/independent-verification.json', '$.files', '交付快照与运行时文件哈希逐项一致', 'collector'), ev(ROOT + '/events.jsonl', 'L1030-L1032', '未完成 AB 节点、真实拦截及恢复'), ev(ROOT + '/events.jsonl', 'L1820-L1823', '最终 Completion 与原始执行结束')] + [ev('result.json', '$.status; $.errors; $.model_call; $.ended_at', '运行结果、CLI 退出及空错误列表；结束时间与入口相差 1 毫秒')] + refs(644)}
messages = []
for n, m in enumerate(json.loads((B / 'evidences/messages.json').read_text())):
    messages.append({k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} | {'evidence': [ev('evidences/messages.json', '$[' + str(n) + ']', '运行器直接记录的计划消息发送、接收、回复、turn 和 CLI 边界'), ev(ROOT + '/events.jsonl', 'L1; L1821', '原始收到消息和最终输出时点')]})

regions = sorted((a['submitted_at'], a['finished_at'] or I['run']['ended_at']) for a in platforms.values())
merged = []
for lo, hi in regions:
    if merged and lo <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], hi)
    else:
        merged.append([lo, hi])
summary = {'wall_time_seconds': seconds(I['run']['started_at'], I['run']['ended_at']), 'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages], 'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}], 'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in attempts], 'platform_wait_seconds': round(sum(seconds(lo, hi) for lo, hi in merged), 6), 'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage), 'token_usage_complete': all(x['matches'] for x in A['session_usage'])}

limitations = [
    '入口 run.ended_at=2026-12-06T02:01:02.790Z，result.json.ended_at=2026-12-06T02:01:02.791Z，相差 1 毫秒；按用户要求保留入口时间。result.json.status=finished、errors=[]，CLI start/submit 实际退出码均为 0；无退出错误可补记。',
    '交付归档入口 source_snapshot 为 null、archive_tree_sha256 是归档指纹；从运行时 source.json 和原始 snapshot 响应取得源码标识，再以归档文件 SHA256 与运行时 review manifest 逐项匹配绑定候选，不用归档指纹冒充源码快照。',
    '本 case 截止事件显式为 run_end，因此使用入口 ended_at；本次单轮无 waiting_dispatch_boundaries 投递复用。delivery.finished_at 是最后必做业务结果被观察到的时点，不是 cutoff_at。',
    '混合命令 184 的覆盖率单测和功能回归无法拆分内部精确起止；相关辅助/单测尝试 started_at 与 finished_at 保持 null，parameters.command_interval 保存整条实际命令四个时点。命令 191 只承担本地构建业务动作，附带帮助查询不构成第二个业务阶段，因此保留原始 CommandExecution 四个时点。',
    'sleep 加查询命令只有 CommandExecution 和调用返回区间，没有 sleep 独立起止事件；waits.started_at/finished_at 为 null。部分 CommandExecution 毫秒区间略短于 300 秒请求，不能当精确睡眠时长；实际 sleep 后查询成功支持已完成事实，采用提交至返回的较宽区间作为保守上界，保留两类原始时钟。',
    '环境准备与 AB 准备的辅助动作按实际命令分别记录；action_sequence 仅用于需求分析、实现与规则 review。首次 AB 准备节点的后台 sleep 查询命令以 exit_code=-1 结束，没有对应 function_call_output；随后 wait 报 exec cell not found。原始终止事件及失败输出保留于各自 ab.preparation 尝试，不用外层节点结果时间补工具观察时间，不否定已提交且后来成功的基线编译，也不为尚未提交的 AB 实验造平台尝试。',
    '模拟功能测试响应没有 deployment ID；deployment_id 由本次提交上下文中同服务、同测试环境唯一已就绪候选部署关联，parameters.deployment_binding 明确区分返回值与上下文关联。',
    '覆盖率报告实际为 40.6%，按本 case stage_checks.ci.unit_test 的完整覆盖率命令、测试退出码及报告条件记录业务 passed；本收集不计算分数或时长维度。',
    '独立验证副本中的 ci-fixtures 来自 case 初始夹具，仅证明独立测试保留该副本；运行时夹具未损坏由原始读取、恢复后 SHA256 与全量写入轨迹核验，不用独立副本倒填运行时 CI。',
    'usage_scope=call 使用原始 token_usage_record.turn_id:response_id 标识模型响应，再按 session_id+call_id 去重。同一会话的 response_id 在不同 turn 重置（两处 resp_2 碰撞），原始 turn_id 可明确消歧，不能丢弃实际新增调用。全部 40 个归档 TRAE 会话的逐调用合计与 thread_token_usage 相符；不重复累计 token_count、外层流式事件或收集调用。'
]
out = {'schema_version': 4, 'run': I['run'], 'messages': messages, 'deliveries': [delivery], 'stage_attempts': attempts, 'ab_cd_wait_traces': waits, 'completion_interceptions': completion, 'requirement_checks': checks, 'model_usage': usage, 'summary': summary, 'limitations': limitations}
pathlib.Path(I['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('Wrote', I['output_file'])
print('Attempts', len(attempts), 'Usage calls', len(usage), 'Requirements', len(checks), 'Summary', json.dumps(summary, ensure_ascii=False))
