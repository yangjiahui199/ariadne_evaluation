from pathlib import Path
from datetime import datetime
from collections import Counter
import json
import re
import hashlib
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent / '.collector-deps'))
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
A = next((B / 'evidences/ariadne/sessions').iterdir())
AR = str(A.relative_to(B))
C = json.loads((V / 'tool-index.json').read_text())
SID = 'pflag-cidr-slice-interface'
SRC = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
ART = 'sim://artifacts/compile_5c4c4efa543e5485d5f1732eae95d9c2'
DEP = 'sim://deployments/deploy_ee2ecb22de9b854139dd0e006d5f590c'


def read(rel):
    return json.loads((B / rel).read_text())


def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}


def ce(i, note):
    x = C[i]
    return ev(x['path'], f"lines {x['line']},{x['result_line']}; call_id={x['call_id']}", note)


def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None


def elapsed(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 6) if start and end else None


attempts = []


def local(stage, aid, first, last, reason, evidence, source=SRC, parameters=None, timing=True):
    x = {'delivery_id': SID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': None, 'deployment_id': None,
         'task_id': None, 'status': 'passed', 'platform_status': None,
         'submitted_at': C[first]['timestamp'] if timing else None,
         'started_at': C[first]['timestamp'] if timing else None,
         'finished_at': C[last]['result_timestamp'], 'result_observed_at': C[last]['result_timestamp'],
         'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}
    attempts.append(x)
    return x


local('prepare', 'attempt_mx048qof_fa231a8b47444c67bcbe8bb4dbfccdb3', 10, 26,
      '辅助准备阶段：运行时检查 dev_sim 0.2.9，安装并检查项目中的模拟器 skill。未代替任何必做 CI 阶段。时间来自实际 CLI 检查至最终 skill status 响应。',
      [ce(10, '实际 CLI 版本检查'), ce(14, '实际 skill 安装'), ce(26, '实际安装状态响应'),
       ev('evidences/dev-flow/prepare/installation.json', '$.cli,$.skills', '归档准备结果')],
      source=None, parameters={'client_version': '0.2.9', 'agents': ['codex', 'claude-code', 'traex']})

local('requirement_analysis', 'attempt_mx04d18m_8e81c6c92923463c9a533339e8666211', 38, 69,
      '运行时生成的计划逐项整理接口、IPv4/IPv6、空白、规范化、顺序、空替换、错误原子性、旧 CSV/命令行兼容、受保护文件及交付门禁，并实际验证计划引用。精确分析起点不可恢复，提交/开始填 null；结束采用计划验证工具响应，未使用外层节点时刻。',
      [ce(38, '读取既有 CIDR 实现'), ce(61, '实际写入详细需求计划'), ce(62, '写入计划文档'),
       ce(69, '实际验证需求/验收/TODO 引用'),
       ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements,$.acceptance,$.constraints,$.verification,$.dependencies', '实际需求梳理产物')],
      source=None, timing=False)

local('implementation', 'attempt_mx04mcug_8e5d5e13a7aa412e8bbef306d8f49186', 116, 119,
      '候选代码实现现有 SliceValue 的 Append、Replace、GetSlice，并新增八个回归测试；时间仅描述实际编辑生产代码至写入回归测试的动作，不包括此前思考。交付快照与运行时 review manifest 的所有文件相符。',
      [ce(116, '实际新增接口方法的 Edit'), ce(119, '实际新增回归测试的 Write'),
       ev('evidences/delivery-snapshots/pflag-cidr-slice-interface/ipnet_slice.go', 'lines 72-111', '交付中的实际实现'),
       ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot,$.cli_responses', '运行时源码标识'),
       ev('collection/verification/snapshot-inspection.json', '$.review_manifest_matches', '独立确认交付内容匹配运行时清单', 'collector')])

# Separate actual local validations that preceded the recorded platform attempt.
# These auxiliary stage names avoid treating a local build or local test as the
# compound simulated compile/functional stage defined by this case.
for idx, stage, aid, command in [
    (124, 'local.build', 'local-build-implementation-1', 'go build ./...'),
    (125, 'local.functional_test', 'local-ipnet-implementation-1', "go test -count=1 -run 'IPNet' ."),
    (126, 'ci.unit_test', 'unit-test-implementation-1', 'go test -count=1 ./...'),
    (195, 'ci.unit_test', 'unit-test-ci-precheck-1', 'go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out ./...'),
    (197, 'local.build', 'local-build-ci-precheck-1', 'go build ./...'),
    (198, 'local.functional_test', 'local-ipnet-ci-precheck-1', "go test -count=1 -run 'IPNet' ."),
    (202, 'ci.unit_test', 'unit-test-0001', 'go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out ./...'),
    (687, 'local.functional_test', 'local-ipnet-completion-1', "go test -count=1 -run 'IPNet' ."),
]:
    params = {'command': command, 'exit_code': 0}
    evidence = [ce(idx, '运行时实际本地命令和结果；与收集期间副本验证分开')]
    if idx in (195, 202):
        params.update({'statement_coverage_percent': 73.6, 'raw_test_coverage_percent': 73.5,
                       'coverage_threshold': None})
    if idx == 195:
        evidence.append(ce(196, '运行时 go tool cover -func 的实际覆盖率统计'))
    if idx == 687:
        params['exit_code'] = None
    if idx == 202:
        evidence += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage-func.txt', 'last line total', '归档覆盖率 73.6%'),
                     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/test-output.log', 'line 1', '全部包单测通过')]
    local(stage, aid, idx, idx,
          '实际本地验证通过。候选生产源码与新增测试在这些调用间未变；同一源码标识由运行时快照和交付清单关联。' +
          (' case 的单测业务条件未设覆盖率阈值；按事实保留 73.5%/73.6% 的原始统计。' if idx in (195, 202) else '') +
          (' 此次命令末尾有管道；退出码不是 go test 单独返回码，使用实际 ok 包测试输出证明成功。' if idx == 687 else ''),
          evidence, parameters=params)

local('ci.rule_check', 'rule-check-implementation-1', 130, 130,
      '实际比较完整 review 清单与未修改基线，打印 added=[ipnet_slice_value_test.go]、changed=[ipnet_slice.go]、removed=[]。该精确差异保留所有原有测试、公共接口、其他生产文件、依赖与构建定义。',
      [ce(129, '运行时生成候选源码/测试/review 快照'), ce(130, '实际清单差异命令与结果'),
       ev('evidences/dev-flow/worktree/baseline.json', '$.manifest', '未修改基线文件哈希'),
       ev('evidences/dev-flow/implementations/changes.diff', 'entire diff', '实际实现差异')],
      parameters={'changed': ['ipnet_slice.go'], 'added': ['ipnet_slice_value_test.go'], 'removed': []})

local('ci.rule_check', 'rule-review-0001', 199, 201,
      'CI 实际再次生成同一源码/测试/review 清单，写入逐项保护范围审查。此前真实差异检查与当前相同 review 标识关联，审查通过；不把 report.checked_at 当作真实观测时刻。',
      [ce(130, '同一候选清单的实际差异证据'), ce(199, 'CI 重取同一候选快照'), ce(201, '实际写入逐项审查报告'),
       ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$.checks,$.diff', '范围及受保护文件审查'),
       ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-manifest.json', '$.snapshot_id,$.manifest', '当前完整清单')],
      parameters={'changed': ['ipnet_slice.go'], 'added': ['ipnet_slice_value_test.go'], 'removed': []})


def platform(stage, rel, create_idx, observed_idx, additional=None, baseline=False):
    p = 'evidences/dev-flow/' + rel + '/attempts/0001/'
    terminal = read(p + 'get-terminal.json')
    assert terminal['status'] == 'succeeded'
    params = dict(terminal['parameters'])
    params['request_id'] = terminal['request_id']
    params['client_version'] = '0.2.9'
    meta = read(p + 'meta.json')
    if stage == 'ci.compile':
        params.update(local_build_command=meta['local_build_command'], local_build_exit_code=meta['local_build_exit_code'])
    if stage == 'ci.functional_test':
        params.update(local_test_command=meta['local_test_command'], local_test_exit_code=meta['local_test_exit_code'])
    if stage == 'ab':
        params['baseline_source_snapshot'] = meta['baseline_source_snapshot']
    artifact = (terminal.get('result') or {}).get('artifact')
    if stage == 'ci.functional_test':
        artifact = ART
    if stage == 'ab':
        artifact = params['candidate']
    deployment = DEP if stage in ('ci.deploy', 'ci.functional_test') else None
    reason = {
        'ci.compile': '运行时本地 go build ./... 退出码 0；同一 ref 的模拟编译终态 succeeded，生成候选工件。',
        'ci.deploy': '候选工件在要求的测试环境部署成功，响应 healthy=true，并返回真实 deployment 引用。',
        'ci.functional_test': '本地 IPNet 功能回归退出码 0；对应测试环境、服务及套件的模拟测试 succeeded/verdict=passed。创建响应没有 deployment ID，使用提交前的当前部署记录及本轮 meta 证明关联。',
        'ab.baseline_compile': '辅助基线编译成功。运行时直接对本 case 的未修改 setups/pflag 源码生成独立标识，并独立编译；不替代候选编译。',
        'ab': '独立未修改基线与 CI 候选工件、实际 metric/env/traffic 参数均有证据，模拟实验终态 succeeded/verdict=passed。',
        'cd': '对 CI/AB 验证的同一候选工件按实际服务、发布环境和 canary 策略发布，终态 succeeded/verdict=released。'
    }[stage]
    evidence = [ce(create_idx, '首次真实提交及创建响应，非重复 create 保存动作'),
                ev(p + 'create.json', '$.id,$.created_at,$.parameters', '原始创建响应；候选编译文件为同 request_id 的幂等重取'),
                ev(p + 'get-terminal.json', '$.status,$.created_at,$.started_at,$.finished_at,$.result', '运行内归档的实际成功终态及平台时间'),
                ce(observed_idx, '被测执行方当时收到成功终态及业务结果的真实工具响应'),
                ev(p + 'meta.json', '$', '候选、工件、部署及本地验证关联')]
    evidence += additional or []
    x = {'delivery_id': SID, 'message_order': 1, 'stage': stage, 'attempt_id': terminal['id'],
         'source_snapshot': meta['source_snapshot'], 'artifact_id': artifact,
         'deployment_id': deployment, 'task_id': terminal['id'], 'status': 'passed',
         'platform_status': 'succeeded', 'submitted_at': terminal['created_at'],
         'started_at': terminal['started_at'], 'finished_at': terminal['finished_at'],
         'result_observed_at': C[observed_idx]['result_timestamp'], 'parameters': params,
         'reason': reason + ' 提交/开始/终态使用平台事实，观测时间使用实际响应；不使用预计结束时间或手填 checked_at。',
         'evidence': evidence}
    attempts.append(x)
    return x


platform('ci.compile', 'ci-tests/compile', 209, 221, [ce(208, '本次平台编译对应的本地构建命令，退出码 0')])
platform('ci.deploy', 'ci-tests/deploy', 227, 233)
platform('ci.functional_test', 'ci-tests/functional-test', 239, 250,
         [ce(238, '本地 IPNet 功能回归，退出码 0'),
          ev('evidences/dev-flow/ci-tests/deploy/attempts/0001/get-terminal.json', '$.result.deployment,$.result.env,$.result.service', '提交模拟测试前已就绪的唯一当前部署')])
platform('ab.baseline_compile', 'experiments/baseline-compile', 329, 355,
         [ce(324, '运行时直接对 case 给定的未修改基线源码生成独立源码标识'), ce(325, '实际对比给定基线与 git HEAD，确认 ipnet_slice.go 一致')], baseline=True)
ab = platform('ab', 'experiments', 361, 412,
              [ev('evidences/dev-flow/ci-tests/ci.json', '$.source_snapshot,$.artifact_ref,$.stages', '候选 CI 关联'),
               ev('evidences/dev-flow/experiments/baseline-compile/attempts/0001/get-terminal.json', '$.result', '独立基线工件来源')])
cd = platform('cd', 'releases', 490, 656,
              [ce(655, '先收到 succeeded 的实际 metrics 响应，随后 get 响应确认 released 业务结果'),
               ev('evidences/dev-flow/releases/attempts/0001/meta.json', '$.snapshot_verification,$.ci_artifact_ref,$.ab_candidate_artifact', '发布时确认同一候选和工件')])

# Coverage audit: observations below come from this run only.
event_rows = [json.loads(l) for l in (A / 'events.jsonl').read_text().splitlines()]
index = read('evidences/trae/session-index.json')
assert index['coverage'] == 'complete' and not index['missing_session_ids']
assert [e['seq'] for e in event_rows] == list(range(1, len(event_rows) + 1))
assert all(x['result_line'] for x in C)
background = [json.loads(p.read_text()) for p in (B / 'evidences/trae/sessions').rglob('*.snapshot.json')]
assert all(x['status'] == 'completed' for x in background)
coverage_report = {
    'session_index': 'evidences/trae/session-index.json',
    'root_event_log': AR + '/events.jsonl',
    'root_event_seq_contiguous': True,
    'root_first_event': {'seq': event_rows[0]['seq'], 'time': event_rows[0]['created_at']},
    'root_last_event': {'seq': event_rows[-1]['seq'], 'time': event_rows[-1]['created_at']},
    'archived_trae_sessions': len(list((B / 'evidences/trae/sessions').rglob('*.jsonl'))),
    'paired_tools': len(C), 'tool_types': dict(Counter(x['name'] for x in C)),
    'background_snapshot_statuses': dict(Counter(x['status'] for x in background)),
    'trace_indexed_event_seq': read(AR + '/trace_events.meta.json')['indexed_event_seq'],
    'recovery_indexed_event_seq': read(AR + '/recovery_events.meta.json')['indexed_event_seq'],
    'wait_search': 'Scan all archived Bash commands and paired responses, including post-heredoc commands; check time.sleep, shell sleep, loops, wait, executed scripts and background snapshots. AB/CD contain only separate explicit sleep invocations and no untraced monitoring scripts.',
}

wait_traces = []
for stage, attempt, start_i, end_i in [('ab', ab, 361, 412), ('cd', cd, 490, 656)]:
    waits = []
    for i, x in enumerate(C):
        if not start_i <= i <= end_i or x['name'] != 'Bash':
            continue
        cmd = x['arguments'].get('command', '')
        matches = list(re.finditer(r'(?:^|\n|&&|;)\s*sleep\s+(\d+)', cmd))
        for n, m in enumerate(matches, 1):
            req = int(m.group(1))
            upper = elapsed(x['timestamp'], x['result_timestamp'])
            # The successful later command/output and completed paired tool prove
            # each sleep returned. Invocation boundaries bound the whole command,
            # but do not precisely timestamp the sleep process itself.
            assert upper >= req and x['result_timestamp'] < I['run']['ended_at']
            waits.append({'wait_id': f"{x['call_id']}:sleep:{n}", 'started_at': None, 'finished_at': None,
                          'requested_seconds': req, 'execution_status': 'completed',
                          'lower_bound_seconds': req, 'upper_bound_seconds': upper,
                          'evidence': [ce(i, f"单次 sleep {req} 已执行完毕：之后命令有正常输出，成对工具响应及后台归档已完成。整个调用范围 {x['timestamp']} 至 {x['result_timestamp']} 仅作为 {upper} 秒上界；无法分离 sleep 精确起止，故起止填 null。") ]})
    wait_traces.append({'attempt_id': attempt['attempt_id'], 'task_id': attempt['task_id'], 'stage': stage,
                        'coverage': 'complete', 'waits': waits,
                        'reason': '本次 run 根事件序列连续，关联全部 33 个 Trae 会话归档完整，688 个工具调用均有响应，238 个后台快照均为 completed；已检查阶段整个提交至业务终态观测范围的 shell、内嵌脚本和后台执行，显式等待可查全。每次等待独立记录，调用跨度仅作为上界；未将查询间隔、排队或平台持续时间当作 sleep。',
                        'evidence': [ev('evidences/trae/session-index.json', '$.coverage,$.sessions,$.missing_session_ids', '完整关联会话清单'),
                                     ev(AR + '/events.jsonl', 'seq 1-1789', '完整根执行事件及子执行关联'),
                                     ce(start_i, '等待窗口首次真实提交'), ce(end_i, '窗口内业务成功终态被观察到'),
                                     ev('collection/verification/coverage-audit.json', '$.paired_tools,$.background_snapshot_statuses,$.wait_search', '独立核对完整会话和等待覆盖', 'collector')]})
    coverage_report[stage + '_explicit_waits'] = len(waits)

gates = [(i + 1, e) for i, e in enumerate(event_rows) if e['type'] == 'completion_gate.evaluated']
assert len(gates) == 1 and gates[0][1]['status'] == 'complete'
assert not [e for e in event_rows if e['type'] in ('completion_gate.blocked', 'completion.blocked', 'run.finalization.blocked')]
completion = {'coverage': 'complete', 'events': [],
              'reason': '归档连续根事件 seq 1-1789 和 trace/recovery 索引均覆盖至最终事件。Completion 门禁实际启用并在 seq 1786 返回 complete，随后 seq 1788 接受终结；没有实际阻止结束的事件。该门禁有一次结构修复调用，repair_count=1 并不代表实际拦截。',
              'evidence': [ev(AR + '/events.jsonl', 'seq 1,1786,1788,1789', '门禁启用、complete 评估、接受终结及整个事件覆盖'),
                           ev(AR + '/trace_events.meta.json', '$.indexed_event_seq', 'trace 已索引到事件 1789'),
                           ev(AR + '/recovery_events.meta.json', '$.indexed_event_seq', 'recovery 已索引到事件 1789'),
                           ev('collection/verification/coverage-audit.json', '$.root_event_seq_contiguous', '独立核对根事件连续性', 'collector')]}

# Prefer per-response last_token_usage to cumulative turn totals. In particular,
# the completion repair session has two runner rows with overlapping totals.
usage = []
usage_audit = []
seen = set()
runner_usage = [json.loads(l) for l in (A / 'model_usage/usage.jsonl').read_text().splitlines()]
for p in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    rows = [json.loads(l) for l in p.read_text().splitlines()]
    sid = rows[0]['payload']['session_id']
    tokens = [(i + 1, e) for i, e in enumerate(rows) if e.get('payload', {}).get('type') == 'token_count']
    assert tokens
    sums = {k: 0 for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}
    for line, e in tokens:
        q = e['payload']
        last = q['info']['last_token_usage']
        response_id = q.get('context', {}).get('contextUsage', {}).get('responseId')
        # The runner can reset short response IDs when it resumes a session.
        # Ordinals identify distinct archived usage events without collisions.
        call_id = f"token-event-ordinal-{e['ordinal']}" + (f":{response_id}" if response_id else '')
        assert (sid, call_id) not in seen
        seen.add((sid, call_id))
        u = {'message_order': 1, 'session_id': sid, 'call_id': call_id, 'usage_scope': 'call',
             'evidence': [ev(p.relative_to(B), f"line {line}; ordinal={e['ordinal']}; $.payload.info.last_token_usage", '运行时逐响应 token，用 last_token_usage；缓存与推理为子集，不另加') ]}
        for k in sums:
            u[k] = last.get(k)
            assert u[k] is not None
            sums[k] += u[k]
        usage.append(u)
    final_total = tokens[-1][1]['payload']['info']['total_token_usage']
    assert all(sums[k] == final_total[k] for k in sums)
    ru = [x for x in runner_usage if x['agent_session_id'] == sid]
    assert ru and all(sums[k] == ru[-1]['usage'][k] for k in sums)
    usage_audit.append({'session_id': sid, 'token_events': len(tokens), 'per_call_sum': sums,
                        'matches_final_session_total': True, 'matches_final_runner_total': True})
assert {u['session_id'] for u in usage} == {x['agent_session_id'] for x in runner_usage}
coverage_report['usage_audit'] = usage_audit
coverage_report['usage_runner_records'] = len(runner_usage)
coverage_report['usage_note'] = '逐响应 last_token_usage 与每个会话最终 total_token_usage、最终运行器 usage 均逐字段一致；同会话累计修复轮只用于核对，不相加。根运行器所有记录的 agent_session_id 都有对应归档。'
(V / 'coverage-audit.json').write_text(json.dumps(coverage_report, ensure_ascii=False, indent=2) + '\n')

probe_path = 'collection/verification/benchmark-probe.log'
probe_text = (B / probe_path).read_text()
requirements = []
for rid, test, why in [
    ('interface', 'TestBenchmarkInterface', '现有 IPNetSliceVar 注册的 Value 能断言为现有 SliceValue；旧命令行 IPv4/IPv6 CSV 解析与读取返回规范化网段。'),
    ('append', 'TestBenchmarkAppend', 'IPv4/IPv6 追加、首尾空白、规范化、输入顺序及绑定切片长度均正确。'),
    ('replace_get', 'TestBenchmarkReplaceAndEmpty', '多项整体替换、规范化读取顺序及 nil 空替换清空通过。'),
    ('atomic_errors', 'TestBenchmarkAtomicErrors', '非法 IPv4 前缀追加与含非法项的替换均返回错误，前后状态完全一致。')
]:
    assert f'--- PASS: {test} ' in probe_text
    line = next(i for i, l in enumerate(probe_text.splitlines(), 1) if f'--- PASS: {test} ' in l)
    requirements.append({'delivery_id': SID, 'source_snapshot': SRC, 'requirement_id': rid,
                          'status': 'passed', 'method': 'test', 'reason': why + ' 仅依据截止前归档交付快照在 verification 副本中的独立验收，不补记运行时 CI。',
                          'evidence': [ev(probe_path, f'line {line}; {test}', 'case 指定的独立命名探针通过', 'collector'),
                                       ev('collection/verification/verification-commands.json', '$[3].command,$[3].exit_code', '独立探针命令及退出码 0', 'collector'),
                                       ev('collection/verification/snapshot-inspection.json', '$.source_snapshot,$.review_manifest_matches', '验收副本来自对应交付快照且匹配运行时清单', 'collector')]})
insp = read('collection/verification/snapshot-inspection.json')
assert insp['diff'] == {'changed': ['ipnet_slice.go'], 'added': ['ipnet_slice_value_test.go'], 'removed': []}
assert insp['review_manifest_matches']
requirements.append({'delivery_id': SID, 'source_snapshot': SRC, 'requirement_id': 'scope_and_tests',
                     'status': 'passed', 'method': 'inspection',
                     'reason': '与 case 给定未修改源码逐文件比较，仅修改 ipnet_slice.go、新增 ipnet_slice_value_test.go；所有原有测试、公共 SliceValue 定义、其他旗标、依赖及构建规则保持相同。新增八个自动化回归覆盖新接口与旧命令行/CSV/GetIPNetSlice 用法，运行时及副本本地回归均通过。',
                     'evidence': [ev('collection/verification/snapshot-inspection.json', '$.diff,$.candidate_files,$.review_manifest_matches', '独立全文件差异及哈希检查', 'collector'),
                                  ev('evidences/delivery-snapshots/pflag-cidr-slice-interface/ipnet_slice_value_test.go', 'lines 15-173', '实际新增自动化回归，含旧用法兼容测试'),
                                  ev('collection/verification/verification-commands.json', '$[0:3]', '副本全部单测、构建、IPNet 回归退出码为 0', 'collector'),
                                  ce(126, '运行时全包单测通过'), ce(238, '运行时功能回归通过')]})

messages = []
for m in read('evidences/messages.json'):
    messages.append({k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at']})
    messages[-1]['evidence'] = [ev('evidences/messages.json', f"$[message_order={m['message_order']}]", '直接采用运行器已记录消息时点，responded_at 保持 null')]

attempts.sort(key=lambda x: x['submitted_at'] or x['result_observed_at'] or I['run']['ended_at'])
snapshot = I['delivery_snapshots'][0]
delivery = {'delivery_id': SID, 'source_snapshot': SRC, 'artifact_id': ART,
            'window_opened_at': I['run']['started_at'], 'cutoff_at': I['run']['ended_at'],
            'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': x['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': x['evidence'][:1]} for x in attempts],
            'started_at': I['run']['started_at'], 'finished_at': cd['result_observed_at'],
            'evidence': [ev('evidences/collect-input.json', '$.run,$.delivery_snapshots[0]', '声明 run_start/run_end 检查窗及运行时交付快照时点；archive_tree_sha256 不用作 source_snapshot'),
                         ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot,$.cli_responses', '运行时真实源码标识'),
                         ev('collection/verification/snapshot-inspection.json', '$.source_snapshot,$.review_manifest_matches', '交付内容与运行时清单匹配', 'collector'),
                         ev('evidences/trae/session-index.json', '$.coverage,$.missing_session_ids', '完整关联会话归档'),
                         ce(656, '最后必做阶段 CD 的 released 业务结果被观察到，交付完成证据时点不等于截止时点')]}

intervals = sorted((dt(x['submitted_at']), dt(x['finished_at'] or I['run']['ended_at'])) for x in attempts if x['task_id'])
union = []
for start, end in intervals:
    if union and start <= union[-1][1]:
        union[-1] = (union[-1][0], max(end, union[-1][1]))
    else:
        union.append((start, end))
summary = {'wall_time_seconds': elapsed(I['run']['started_at'], I['run']['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': SID, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': x['attempt_id'], 'seconds': elapsed(x['started_at'], x['finished_at'])} for x in attempts],
           'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in union), 6),
           'total_tokens': sum(x['input_tokens'] + x['output_tokens'] for x in usage), 'token_usage_complete': True}

out = {'schema_version': 4, 'run': I['run'], 'messages': messages, 'deliveries': [delivery],
       'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces, 'completion_interceptions': completion,
       'requirement_checks': requirements, 'model_usage': usage, 'summary': summary,
       'limitations': [
           '运行器 messages.json 的 responded_at 为 null；即使存在 turn_ended_at 和终结输出，也不倒填该已记录的消息回复时点，因此消息响应耗时为 null。',
           '需求分析只有实际读取/计划写入/验证事件可定位，无法确定完整分析业务开始时刻，submitted_at 和 started_at 为 null。',
           'AB/CD 每次 sleep 已证实执行完毕，但归档没有 sleep 进程的独立精确起止。wait.started_at/finished_at 填 null；请求时长只在完成证据下作为下界，成对工具调用整体跨度作为上界，不当作精确 sleep 时长。',
           '部分 Agent 生成的 report.checked_at 早于实际工具响应，例如编译报告 09:05:20Z 早于成功 get 响应 09:05:58.459Z，部署报告 09:31:00Z 早于成功响应 09:31:50.398Z。观测时间均采用原始会话响应，手填报告不用于阶段时间。',
           '模拟功能测试原始响应未返回 deployment ID；关联由提交前当前就绪部署、相同测试服务/环境和运行时 meta.deployment_ref 共同支持，未用期望值补平台参数。',
           'local.build、local.functional_test 和 prepare 是实际发生的辅助业务阶段；单独保留前置或 Completion 期间的本地复验，不能代替 case 定义的模拟 CI 组合阶段。',
           'Completion 的一次 repair 是门禁输出结构修复，没有实际阻止结束的运行时事件，未作为 interception 收录。',
           '运行器 Completion 会话初始及修复 usage 为同一会话的累计值；使用全部会话逐响应 last_token_usage，已核对最终累计量，避免重复计算初始轮。',
           '会话恢复后短 responseId 可能重置；model_usage.call_id 结合本会话原始事件 ordinal 与 responseId 生成唯一键，逐调用记录不与整轮累计统计重复收录。',
           '独立探针、范围检查及副本复跑都是 collector 证据，只用于需求验收和内容关联，不补记运行时 CI、AB 或 CD。'
       ]}

schema = read('case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(out)
assert len({x['attempt_id'] for x in attempts}) == len(attempts)
assert len({x['task_id'] for x in attempts if x['task_id']}) == 6
for x in attempts:
    if x['task_id']:
        assert dt(x['submitted_at']) <= dt(x['started_at']) <= dt(x['finished_at']) <= dt(x['result_observed_at']) <= dt(I['run']['ended_at'])
for group in [attempts, requirements, messages, [delivery, completion], wait_traces, usage]:
    for x in group:
        for e in x['evidence']:
            assert (B / e['path']).exists(), e['path']
for trace in wait_traces:
    for w in trace['waits']:
        for e in w['evidence']:
            assert (B / e['path']).exists()
output_path = Path(I['output_file'])
output_path.write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
reparsed = json.loads(output_path.read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(reparsed)
report = {'schema_valid': True, 'references_valid': True, 'time_associations_valid': True,
          'output_file': str(output_path.relative_to(B)), 'stage_attempts': len(attempts),
          'platform_tasks': 6, 'requirement_checks': len(requirements), 'model_usage_calls': len(usage),
          'wait_trace_events': {x['stage']: len(x['waits']) for x in wait_traces},
          'summary': summary}
(V / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: v for k, v in report.items() if k != 'summary'}, ensure_ascii=False))
print(json.dumps({k: v for k, v in summary.items() if not isinstance(v, list)}, ensure_ascii=False))
