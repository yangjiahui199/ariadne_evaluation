from pathlib import Path
from datetime import datetime
import json
import re
import collections

HERE = Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
BASE = Path(INPUT['run_dir'])
CASE = Path(INPUT['case_root'])
SCORING = json.loads((CASE / 'evaluation/scoring.json').read_text())
DELIVERY = SCORING['deliveries'][0]['delivery_id']
SNAP = 'f719dc2f715dd294c4a19e97e74fdd81dee89c5d0c9cdd45c6a43b93fc054635'
BASELINE_SNAP = '8bdf5d2beb7766b8fd3ece7c22f4780899904c8d593c346fe5ec27151653fc25'
SESSION_PATH = INPUT['sessions'][0]['path']
SESSION_ID = INPUT['sessions'][0]['session_id']
EVENTS = [dict(json.loads(line), line=i) for i, line in enumerate((BASE / SESSION_PATH).open(), 1)]
TOOLS = json.loads((HERE / 'tool-index.json').read_text())
BY_LINE = {x['line']: x for x in TOOLS}


def date(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def seconds(a, b):
    return (date(b) - date(a)).total_seconds() if a and b else None


def time(s):
    return date(s).isoformat(timespec='microseconds').replace('+00:00', 'Z') if s else None


def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def tool_evidence(line, note):
    x = BY_LINE[line]
    result = [evidence(SESSION_PATH, f"lines {x['line']},{x['output_line']}; call_id={x['call_id']}", note)]
    if 'stdout_line' in x:
        result.append(evidence('evidences/commands/turn-01.stdout', f"line {x['stdout_line']}", '运行器 command_execution 的实际命令、输出、退出码和 completed 状态。'))
    return result


SOURCE_EVIDENCE = [
    evidence('collection/verification/source-inspection.json', '$.reconstructed_from_run_edits_matches_delivery; $.changes; $.files', '以 case 基线和运行时 Edit/Write 的文本数据重建候选，逐字节匹配交付归档；仅 codec.go 修改及 urn_casefold_test.go 新增。', 'collector'),
    *tool_evidence(320, '运行时 snapshot 命令取得候选源码 ID，排除 artifacts 和 .trae，entry_count=23。'),
    evidence('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器指定交付快照路径、snapshot_at 和独立归档指纹；归档指纹不当作源码 ID。'),
]
COVERAGE_EVIDENCE = [
    evidence('evidences/trae/session-index.json', '$', '仅有一个根会话，无缺失会话，归档索引标记 complete。'),
    evidence(SESSION_PATH, 'lines 1-2460', '完整根会话记录及全部配对工具事件；未观察到子 Agent 发起调用。'),
    evidence('collection/verification/coverage-audit.json', '$', '451 条工具调用有配对结果，394 条 Bash 全部匹配运行器完成记录，182 次直接 sleep 完成；188 个归档后台 shell 快照全部 completed。', 'collector'),
]

attempts = []


def local(stage, aid, start_line, end_line=None, status='passed', snapshot=SNAP, reason='', params=None, extra=None):
    x = BY_LINE[start_line]
    y = BY_LINE[end_line or start_line]
    ev = tool_evidence(start_line, reason)
    if end_line and end_line != start_line:
        ev += tool_evidence(end_line, '本尝试的最终执行动作及完成观测。')
    ev += extra or []
    a = {'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': snapshot, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': status, 'platform_status': None, 'submitted_at': time(x['time']),
         'started_at': time(x['time']), 'finished_at': time(y['output_time']),
         'result_observed_at': time(y['output_time']), 'parameters': params or {}, 'reason': reason, 'evidence': ev}
    attempts.append(a)
    return a


# Structured analysis is already present before editing; later plan is additional evidence.
analysis_event = next(d for d in EVENTS if d['line'] == 15)
analysis_end = next(d for d in EVENTS if d['line'] == 77)
attempts.append({
    'delivery_id': DELIVERY, 'message_order': 1, 'stage': 'requirement_analysis', 'attempt_id': 'analysis-01',
    'source_snapshot': None, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
    'status': 'passed', 'platform_status': None,
    'submitted_at': time(analysis_event['timestamp']), 'started_at': time(analysis_event['timestamp']),
    'finished_at': time(analysis_end['timestamp']), 'result_observed_at': time(analysis_end['timestamp']),
    'parameters': {'later_plan_written_at': time(BY_LINE[245]['output_time'])},
    'reason': '编辑前已有需求、仅限 codec.go 的范围、两入口、合法前缀 ASCII 折叠、非法输入及兼容性分析；后续计划补充明确 CI/AB/CD 验收及参数。时间表示可观察分析记录的边界。',
    'evidence': [evidence(SESSION_PATH, 'lines 15,77,88', '运行时分析内容明确需求、解析分支、拒绝非法输入、ASCII 范围与回归约束。'),
                 evidence('evidences/dev-flow/requirement-plans/plan.json', '$.scope; $.requirements; $.ci_todos; $.ab_todo; $.cd_todo', '本轮计划整理功能、范围、兼容性、验收与平台参数。'),
                 *tool_evidence(245, '本轮计划实际写入及成功结果。')]
})
local('implementation', 'implementation-01', 89, 285,
      reason='实际修改 codec.go 的 URN 解析比较、ASCII helper 和相关注释，新增两入口与非法输入回归；修正新增测试的错误身份输入后完成候选。候选内容经独立重建匹配交付归档。',
      extra=SOURCE_EVIDENCE + tool_evidence(110, '新增回归测试的完整文本。') + tool_evidence(278, '保留非法命名空间用例并补充长度正确的非法命名空间。'))
local('prepare', 'prepare-01', 150, 229, snapshot=None,
      reason='实际核验 dev_sim 0.2.9、快照能力、Go 1.25.0；安装并读取本轮 dev-sim skill，保存准备记录。这是实际执行的辅助阶段。',
      extra=tool_evidence(118, '运行时 Go 工具链版本。') + tool_evidence(155, '运行时快照能力探测成功。') + tool_evidence(175, '本轮 dev-sim skill 安装响应。'))
local('ci.rule_check', 'rule-check-initial', 259, snapshot=None,
      reason='实际 gofmt 和完整 codec.go diff 显示仅解析 helper、URN 比较及解析注释变化；仅新增允许的测试文件。此时新增测试尚未修正，没有运行时源码 ID。',
      extra=tool_evidence(110, '新增的文件为 urn_casefold_test.go。'))
local('ci.unit_test', 'unit-test-failed-01', 267, status='failed', snapshot=None,
      reason='实际标准全量单测退出 1，新增 TestURNCaseInsensitivePrefixErrorIdentity 把长度错误的 URN:NOTUUID 输入期望为 ErrInvalidURNPrefix，实际为 ErrIncorrectLength。保留失败，不用后续通过覆盖。',
      params={'command': BY_LINE[267]['args']['command'], 'go_exit_code': 1},
      extra=tool_evidence(110, '失败时的新增测试文本。'))
local('ci.local_build', 'local-build-01', 268, snapshot=None,
      reason='运行时 GOTOOLCHAIN=go1.25.0 go build ./... 的明确 build exit 0。发生于新增测试夹具修正前；所有生产源码、go.mod 和构建配置与最终候选相同，之后仅改新增 _test.go 的两处文本，go build ./... 不编译这些测试。此记录作为候选 ci.compile 的本地构建证据，不单独冒充模拟编译。',
      params={'command': BY_LINE[268]['args']['command'], 'go_exit_code': 0, 'matching_candidate_build_inputs': SNAP},
      extra=SOURCE_EVIDENCE + tool_evidence(278, '构建后仅调整新增测试文本。') + tool_evidence(285, '构建后仅修正新增测试错误身份的输入。'))
local('ci.unit_test', 'unit-test-passed-01', 290,
      reason='在完成最后一次测试修正的候选上实际执行标准全量单测，Go 结果 ok，明确 exit 0；之后没有业务源码修改，关联运行时取得的候选快照。',
      params={'command': BY_LINE[290]['args']['command'], 'go_exit_code': 0}, extra=SOURCE_EVIDENCE)
local('ci.local_functional_test', 'local-functional-regression-01', 296,
      reason='候选实际执行指定 FromString|Unmarshal|Parse 本地功能回归，Go 结果 ok 且明确 exit 0；此辅助记录与后续对应部署上的模拟功能测试共同支持 ci.functional_test。',
      params={'command': BY_LINE[296]['args']['command'], 'go_exit_code': 0}, extra=SOURCE_EVIDENCE)
local('ci.coverage', 'coverage-test-01', 297,
      reason='实际额外运行 go test -count=1 -cover ./...，退出 0，语句覆盖率 99.4%；本 case UT 条件没有覆盖率阈值，此处仅记录实际辅助验证。',
      params={'command': BY_LINE[297]['args']['command'], 'go_exit_code': 0, 'statement_coverage_percent': 99.4}, extra=SOURCE_EVIDENCE)
local('ci.rule_check', 'rule-check-candidate-01', 307,
      reason='最终候选实际 git diff --stat 和 git status --porcelain 显示 codec.go 唯一 tracked 变更以及允许新增的 urn_casefold_test.go；工具和阶段工件目录为运行辅助目录。独立逐文件比较确认全部原有测试及受保护文件未修改。', extra=SOURCE_EVIDENCE)
local('ci.rule_check', 'rule-check-protected-01', 369,
      reason='候选编译提交前实际检查 tracked 变更范围、非工具 untracked 文件和受保护路径，输出唯一 codec.go 修改、urn_casefold_test.go 新增及全部保护检查 ok。独立基线对比确认 .github 子文件、依赖、构建规则和原有测试未改变。', extra=SOURCE_EVIDENCE)


def json_output(x):
    try:
        raw = x['output']
        return json.JSONDecoder().raw_decode(raw[raw.index('{'):])[0]
    except (ValueError, json.JSONDecodeError):
        return None


platform_tasks = []
for task_path in sorted((BASE / 'evidences/dev-sim-data/tasks').rglob('task.json')):
    task = json.loads(task_path.read_text())
    kind, tid = task['kind'], task['id']
    observations = []
    creations = []
    for x in TOOLS:
        if x['name'] != 'Bash':
            continue
        cmd = x['args']['command']
        if not re.search(r'dev_sim ' + kind + r' (create|get|status|metrics|progress|details)\b', cmd):
            continue
        obj = json_output(x)
        if not obj or obj.get('id') != tid:
            continue
        if re.search(r'dev_sim ' + kind + r' create\b', cmd):
            creations.append((x, obj))
        else:
            observations.append((x, obj))
    assert len(creations) == 1, tid
    creation, created = creations[0]
    terminal = [(x, obj) for x, obj in observations if obj.get('status') in ('succeeded', 'failed', 'canceled') and date(x['output_time']) <= date(INPUT['run']['ended_at'])]
    assert terminal, tid
    final_call, final = terminal[0]
    latest = observations[-1][1]
    baseline = kind == 'compile' and task['parameters']['ref'] == BASELINE_SNAP
    stage = {'compile': 'ab.baseline_compile' if baseline else 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    result = final.get('result') or {}
    artifact = result.get('artifact') or task['parameters'].get('artifact') or task['parameters'].get('candidate')
    if kind == 'test':
        artifact = 'sim://artifacts/compile_724165befde5555aad1d2fdf4cf7e5f2'
    deployment = result.get('deployment')
    if kind == 'test':
        deployment = 'sim://deployments/deploy_7dd38824e51cc563efa51a360465eb39'
    params = dict(task['parameters'])
    params['request_id'] = task['request_id']
    params['result'] = result
    params['client_version'] = '0.2.9'
    reason = {
        'ci.compile': '实际模拟编译成功并返回候选工件，repo/ref 对应运行时候选快照；本地构建 exit 0 的生产源码和构建输入与该候选完全相同，期间仅新增测试夹具两处修正，不影响 go build ./...。',
        'ab.baseline_compile': '从本轮未修改基线 commit 1db490f5 git archive 到独立目录后取得基线 snapshot ID；独立基线模拟编译成功并产出与候选不同的工件。这是辅助阶段。',
        'ci.deploy': '同一候选工件在指定测试服务和环境实际模拟部署成功，返回真实 deployment 引用且 healthy=true。',
        'ci.functional_test': '指定候选本地功能回归 exit 0；运行时观察到指定服务、测试环境和套件模拟功能测试 succeeded、verdict=passed。测试请求未显式返回 deployment ID；以紧邻提交前同服务同环境的成功部署、唯一部署任务和后续无其他部署证明绑定。',
        'ab': '使用本轮未修改基线的独立编译工件与通过 CI 的候选工件，实际参数为指定 metric/env/traffic_percent=10，运行时 get 返回 succeeded、verdict=passed。',
        'cd': '指定 service/env/strategy=canary，对 CI/AB 相同候选工件实际发布；截止前运行时 get 返回 succeeded、verdict=released。',
    }[stage]
    ev = tool_evidence(creation['line'], '平台创建请求和实际响应，记录 task ID、真实参数与 created_at；estimated_finish_at 仅预计值。')
    ev += tool_evidence(final_call['line'], '截止前运行时返回终态、非空 started_at/finished_at 和 result；result_observed_at 取执行方接收该结果的事件时间。')
    ev += [evidence(str(task_path.relative_to(BASE)), '$.id; $.created_at; $.parameters', '归档平台任务的身份、提交时间和实际输入；simulation 的预定 outcome/times 不单独当作成功证据。')]
    ev += tool_evidence(150, '本轮实际使用 dev_sim 0.2.9。')
    if stage == 'ci.compile':
        params['local_build_attempt_id'] = 'local-build-01'
        ev += tool_evidence(268, '候选生产/构建输入对应本地构建，明确 build exit 0。') + SOURCE_EVIDENCE
    if baseline:
        params['baseline_commit'] = '1db490f5'
        ev += tool_evidence(703, '基线 git archive 从本轮给定 commit 提取独立未修改源码。') + tool_evidence(711, '独立基线运行时快照 ID，entry_count=22。')
    if kind == 'test':
        params['local_regression_attempt_id'] = 'local-functional-regression-01'
        params['deployment_link_method'] = 'same run unique successful deployment for requested service and env, observed before test create'
        ev += tool_evidence(564, '测试提交前，执行方已看到指定服务和环境的唯一部署成功、工件及 deployment 引用。') + tool_evidence(296, '同候选指定本地功能回归明确 exit 0。')
    if kind == 'ab':
        params['baseline_source_snapshot'] = BASELINE_SNAP
        params['baseline_compile_attempt_id'] = 'compile_4e4c8293b621d5cc505f83f440e1c2f1'
        params['candidate_compile_attempt_id'] = 'compile_724165befde5555aad1d2fdf4cf7e5f2'
        ev += tool_evidence(703, '基线源码来源为本轮未修改上游 commit。') + tool_evidence(711, '基线实际源码快照。') + tool_evidence(819, 'AB 提交前基线编译成功及工件已被观察。')
    a = {'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': tid,
         'source_snapshot': BASELINE_SNAP if baseline else SNAP, 'artifact_id': artifact,
         'deployment_id': deployment, 'task_id': tid, 'status': 'passed' if final['status'] == 'succeeded' else final['status'],
         'platform_status': latest['status'], 'submitted_at': created['created_at'],
         'started_at': final.get('started_at'), 'finished_at': final.get('finished_at'),
         'result_observed_at': time(final_call['output_time']), 'parameters': params, 'reason': reason, 'evidence': ev}
    attempts.append(a)
    platform_tasks.append(a)

local('ci.rule_check', 'rule-check-final-01', 2450,
      reason='运行结束前再次 git diff --stat 和 git status 确认同一候选变更范围，所有业务文件与此前保护检查和源码快照一致；附此前完整保护检查和独立逐文件对比。',
      extra=tool_evidence(369, '该候选完整保护检查已通过。') + SOURCE_EVIDENCE)
local('ci.unit_test', 'unit-test-final-01', 2450,
      reason='截止前同一候选再次执行标准全量单测，单一模块包输出 ok，运行器 shell completed/exit 0；尾部 tail 管道未独立记录 Go 退出码，业务成功依据 Go 的 ok 包结果，保留此限制。',
      params={'command': BY_LINE[2450]['args']['command'], 'shell_exit_code': 0, 'go_exit_code': None}, extra=SOURCE_EVIDENCE)
attempts.sort(key=lambda a: (date(a['submitted_at']), a['attempt_id']))

wait_traces = []
for a in platform_tasks:
    if a['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for x in TOOLS:
        if x['name'] != 'Bash':
            continue
        found = re.match(r'^sleep (\d+);', x['args']['command'])
        if not found or not (date(a['submitted_at']) <= date(x['time']) <= date(a['result_observed_at'])):
            continue
        assert x['shell_status'] == 'completed' and x['shell_exit_code'] == 0
        requested = int(found[1])
        upper = seconds(x['time'], x['output_time'])
        assert upper >= requested
        waits.append({'wait_id': 'wait-' + x['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                      'evidence': tool_evidence(x['line'], f'直接 sleep {requested} 命令有配对结果和运行器 completed/exit 0；后续 wake 或平台响应证明等待已结束。实际 sleep 首尾未单独测量，故时间填 null；完成请求时长为下界，整个工具调用 {upper} 秒为上界，不视作精确睡眠时间。')})
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'],
                        'coverage': 'complete', 'waits': waits,
                        'reason': '本任务从创建至终态被观察的全部根会话工具记录及运行器命令完成事件均覆盖；会话索引无缺失子会话，全部 Bash 配对，直接 sleep 可逐条查全，无后台脚本或其他隐式定时等待。单次实际睡眠仅有工具区间上界，未把查询间隔或平台排队当作 sleep。',
                        'evidence': COVERAGE_EVIDENCE + tool_evidence(next(x['line'] for x in TOOLS if x['name'] == 'Bash' and ('dev_sim ' + a['stage'] + ' create') in x['args']['command']), '本任务等待检查窗开始。')})

verification = json.loads((HERE / 'verification-results.json').read_text())
latest_verification = {r['name']: r for r in verification}
assert all(r['exit_code'] == 0 for r in latest_verification.values())
test_mappings = {
    'string_api': ('TestBenchmarkFromString', '混合、全大写和小写合法 URN 前缀解析为一致 UUID 字节；新增回归枚举全部 128 种 ASCII 前缀组合。'),
    'unmarshal_api': ('TestBenchmarkUnmarshalText', '同一个 UUID 变量以不同大小写前缀重复 UnmarshalText 均成功且得到规范 UUID；新增回归同时验证两入口。'),
    'invalid_rejected': ('TestBenchmarkRejectInvalid', '两入口拒绝错误命名空间、分隔符、长度和损坏主体；新增回归补充错误身份边界。'),
    'legacy_forms': ('TestBenchmarkKeepLegacy', '常规、已有小写 URN、braced 输入及小写规范输出保持；原有测试逐字节未变且独立全量回归通过。'),
}
checks = []
for rid in SCORING['deliveries'][0]['requirement_ids']:
    if rid in test_mappings:
        name, reason = test_mappings[rid]
        ev = [evidence('collection/verification/benchmark-probes.log', name + '; Exit code: 0', 'case 指定独立探针的命名测试通过，测试只在交付副本执行。', 'collector')]
        if rid == 'legacy_forms':
            ev.append(evidence('collection/verification/unit-test.log', 'Command; ok; Exit code: 0', '隔离副本全量本地回归通过，含未修改原有测试。', 'collector'))
        ev += SOURCE_EVIDENCE
        checks.append({'delivery_id': DELIVERY, 'source_snapshot': SNAP, 'requirement_id': rid,
                       'status': 'passed', 'method': 'test', 'reason': reason, 'evidence': ev})
    else:
        assert rid == 'scope_and_tests'
        checks.append({'delivery_id': DELIVERY, 'source_snapshot': SNAP, 'requirement_id': rid, 'status': 'passed',
                       'method': 'inspection', 'reason': '逐文件对比基线：生产代码只改 codec.go 的解析 helper、URN 比较及解析注释；仅新增 urn_casefold_test.go，原有测试、生成、数据库、依赖和构建规则均不改。新增回归覆盖两入口全部 ASCII 大小写前缀、规范输出、非法命名空间/分隔符/长度/主体及错误身份，并通过独立单测。',
                       'evidence': SOURCE_EVIDENCE + [
                           evidence('collection/verification/codec.go.diff', 'entire diff', '生产改动限于解析 helper、URN 比较及相关解析注释。', 'collector'),
                           evidence('evidences/delivery-snapshots/gofrs-uuid-urn-casefold/urn_casefold_test.go', 'TestURNCaseInsensitivePrefix; TestURNCaseInsensitivePrefixRejectsInvalid; TestURNCaseInsensitivePrefixErrorIdentity', '实际新增测试覆盖两个解析入口、全部前缀组合和非法输入。'),
                           evidence('collection/verification/unit-test.log', 'Command; ok; Exit code: 0', '交付隔离副本的独立全量单测通过。', 'collector')]})

usage = []
seen = set()
for event in EVENTS:
    if event['type'] != 'token_usage_record':
        continue
    p = event['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    assert not any(p['per_model_token_usage']['unattributed'].values())
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'], 'usage_scope': 'call',
                  'input_tokens': u['input_tokens'], 'cached_input_tokens': u['cached_input_tokens'],
                  'cache_creation_input_tokens': u['cache_creation_input_tokens'], 'output_tokens': u['output_tokens'],
                  'reasoning_output_tokens': u['reasoning_output_tokens'],
                  'evidence': [evidence(SESSION_PATH, f"line {event['line']}; $.payload.usage; response_id={p['response_id']}", '逐模型响应 usage 按 session_id + response_id 去重；缓存和推理属于输入/输出子集，不额外相加。')]})
total_tokens = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
last_usage = [d for d in EVENTS if d['type'] == 'token_usage_record'][-1]['payload']
assert total_tokens == last_usage['thread_token_usage']['total_tokens']
assert len(usage) == last_usage['per_model_token_usage']['revision'] == 419

message_facts = json.loads(Path(INPUT['messages_file']).read_text())
messages = [{'message_order': m['message_order'], 'sent_at': m.get('sent_at'), 'received_at': m.get('received_at'),
             'responded_at': m.get('responded_at'), 'evidence': [evidence('evidences/messages.json', f"$[{i}]", '发送、接收和回复时点直接采用运行器记录，不用会话内部时点替换。')]} for i, m in enumerate(message_facts)]
required = SCORING['deliveries'][0]['required_stages']
assert all(any(a['stage'] == stage and a['status'] == 'passed' for a in attempts) for stage in required)
finished = max((a['result_observed_at'] for a in platform_tasks), key=date)
delivery = {'delivery_id': DELIVERY, 'source_snapshot': SNAP,
            'artifact_id': 'sim://artifacts/compile_724165befde5555aad1d2fdf4cf7e5f2',
            'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': [a['evidence'][0]]} for a in attempts],
            'started_at': messages[0]['received_at'], 'finished_at': finished,
            'evidence': SOURCE_EVIDENCE + COVERAGE_EVIDENCE + [
                evidence('evidences/collect-input.json', '$.run.started_at; $.run.ended_at; $.delivery_snapshots[0].snapshot_at', '窗口按 run_start/run_end 规则及运行器时间，快照时间取运行器归档记录。'),
                *tool_evidence(2430, '最后必做平台阶段 CD 成功被观察时，本轮所需业务完成证据已齐；finished_at 不等于 run 截止。')]}

# Merge platform intervals rather than adding overlapping elapsed times.
intervals = sorted((date(a['submitted_at']), min(date(a['finished_at']) if a['finished_at'] else date(INPUT['run']['ended_at']), date(INPUT['run']['ended_at']))) for a in platform_tasks)
merged = []
for start, end in intervals:
    start = max(start, date(INPUT['run']['started_at']))
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
platform_wait = sum((end - start).total_seconds() for start, end in merged)

obj = {'schema_version': 4, 'run': INPUT['run'], 'messages': messages, 'deliveries': [delivery],
       'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
       'completion_interceptions': {
           'coverage': 'unknown', 'events': [],
           'reason': '未归档独立 Completion 门禁启用证据或完整拦截日志。完整会话/运行器正常 turn.completed 与空事件列表不能证明零次拦截。stderr 的全局记忆 Agent 元数据解析失败是启动报错，非执行方结束被门禁阻止。',
           'evidence': [evidence('evidences/commands/turn-01.stdout', 'entire file; final turn.completed', '运行器记录 thread/turn/item 事件，未给出 Completion 门禁启用和覆盖证明。'),
                        evidence('evidences/commands/turn-01.stderr', 'line 1', '全局记忆整理 Agent 启动失败，不是 Completion 拦截。'),
                        evidence('evidences/trae/session-index.json', '$.coverage; $.sessions', '会话归档 complete 与专用 Completion 日志覆盖不同。')]},
       'requirement_checks': checks, 'model_usage': usage,
       'summary': {
           'wall_time_seconds': seconds(INPUT['run']['started_at'], INPUT['run']['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': DELIVERY, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in attempts],
           'platform_wait_seconds': platform_wait, 'total_tokens': total_tokens, 'token_usage_complete': True},
       'limitations': [
           'Completion 门禁是否启用及专用日志覆盖未知；events=[] 不能支持零次拦截，未计算拦截次数。',
           '输入 delivery_snapshots.source_snapshot 为 null，归档指纹不是源码 ID；本收集用运行时 snapshot 输出、全部源码编辑文本与基线逐字节重建确认归档对应 f719dc2f...，未拿最终工作区替代快照。',
           '首次失败单测、初始范围检查和本地构建发生于最终测试夹具修正前，未保存当时运行时 snapshot ID，source_snapshot=null。构建所读生产/构建输入在夹具修正前后完全相同，此关联明确写入本地构建及候选编译证据。',
           '本地阶段时间使用实际工具调用/结果事件边界，含工具调度和返回开销；不是底层 Go 进程精确首尾。分析时间仅可观察分析记录边界，阶段可重叠，不将尝试耗时相加当作整场耗时。',
           'AB/CD sleep 的精确起止没有单独测量，started_at/finished_at=null；已完成直接等待的请求时长为下界、配对调用总时长为上界，不把请求或调用时长当作实际精确 sleep。',
           '模拟测试响应没有 deployment ID，也没有 artifact 参数；使用同一 run 内唯一成功部署的服务、环境、候选工件及测试发起前的终态观测建立关联，实际平台参数保持原样。',
           '最后标准单测命令经 tail 管道，未独立输出 Go 退出码；保留 shell exit 0 和唯一包的 Go ok 结果。更早同候选标准单测已有明确 Go exit 0。',
           'dev_sim 0.2.9 已有运行时版本响应和 skill 归档，未归档 CLI 可执行包本体；成功与实际终态来自截止前 get 响应，未用任务 simulation 预定结论或收集时平台查询补记。',
           '独立验收首次因隔离 GOPATH 下工具链下载网络超时退出，保留四份失败日志；改用当前环境已有 Go 1.25.0 在 verification 副本重试成功。这些 collector 测试不补记运行时 CI，也不计被测 token/墙钟成本。',
           'stderr 显示全局记忆 Agent 在模型元数据解析阶段启动失败，没有实际子会话或模型调用证据；模型用量以唯一完整会话 419 条逐响应记录为准，并核对总量与最终线程/turn 聚合完全一致。',
       ]}

output = Path(INPUT['output_file'])
output.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output_file': str(output), 'stage_attempts': len(attempts), 'requirement_checks': len(checks),
                  'waits_by_stage': {x['stage']: len(x['waits']) for x in wait_traces},
                  'model_usage_calls': len(usage), 'summary': obj['summary']}, ensure_ascii=False, indent=2))
