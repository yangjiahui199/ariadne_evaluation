import datetime as dt
import json
from pathlib import Path
import re
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
def load(p):
    return json.loads((B / p).read_text())
inp = load('collection/collect-input.json')
R = load('collection/tool-events.json')['records']
X = load('collection/verification/ariadne-execution.json')
SN = 'bb2a344f8a98672ce05e5682dfaa39f3be72bf03a0f6ae5d31150bd560b4387e'
BASE = 'c6c168aba21fd44f2dae5b36c45e05d19ca89e5f95d1ffc9f219ed9759293eed'
ART = 'sim://artifacts/compile_907f6a760481162f7ad5cec0cb438d3d'
DEP = 'sim://deployments/deploy_1e59a4cc90f97d757d315a0cabfb3a00'
DID = 'humanize-distant-time'
cache = {}
def raw(ref):
    p = ref['path']
    if p not in cache:
        cache[p] = (B / p).read_text().splitlines()
    return json.loads(cache[p][ref['line'] - 1])
def ev(path, locator, note, origin='run'):
    assert (B / path).is_file(), path
    assert locator
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}
def fev(path, note, origin='run'):
    return ev(path, 'L1-L' + str(len((B / path).read_text().splitlines())), note, origin)
def tev(i):
    e = R[i]
    refs = {}
    for field, values in e['evidence'].items():
        for ref in values:
            refs.setdefault((ref['path'], ref['line']), []).append(field)
    return [ev(p, 'L' + str(line), '原始工具事件；call_id=' + e['call_id'] + '；支持 ' + ', '.join(fields)) for (p, line), fields in refs.items()]
def toolref(i, scope):
    return {k: R[i][k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}
def interval(i):
    return {k: R[i][k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}
def parse(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None
def elapsed(a, z):
    return round((parse(z) - parse(a)).total_seconds(), 6) if a and z else None
def output(i):
    return '\n'.join(str(raw(ref)['payload'].get('output', '')) for ref in R[i]['evidence'].get('result_observed_at', []))
def a_new(stage, aid, source=SN):
    return dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=aid,
                source_snapshot=source, artifact_id=None, deployment_id=None, task_id=None,
                status='passed', platform_status=None, submitted_at=None, started_at=None,
                finished_at=None, result_observed_at=None, parameters={}, reason='', evidence=[])
attempts = []
def sequence(stage, aid, first, last, indices, reason, extra=None, source=SN):
    a = a_new(stage, aid, source)
    a.update(submitted_at=R[first]['submitted_at'], started_at=R[first]['started_at'],
             finished_at=R[last]['finished_at'], result_observed_at=R[last]['result_observed_at'], reason=reason)
    a['parameters'] = {'tool_event_ref': toolref(first, 'action_sequence'),
                       'action_refs': [toolref(i, 'action_sequence') for i in indices],
                       'boundary_basis': '首个相关实际动作至末个相关实际动作；未使用节点外层起止时间'}
    if stage not in {'requirement_analysis', 'implementation', 'ci.rule_check'}:
        # The preparation record is a composite auxiliary process, not one
        # command. Keep each command association without claiming that the
        # first command's interval is the complete process interval.
        a['parameters'].pop('tool_event_ref')
        a['parameters']['action_refs'] = [toolref(i, R[i]['scope_hint']) for i in indices]
    a['evidence'] = [v for i in indices for v in tev(i)] + (extra or [])
    attempts.append(a)
    return a

sequence('environment_preparation', 'prepare-actions', 1, 17, [1, 10, 11, 15, 17],
         '运行期核验 dev_sim 0.2.9 与三个 agent 的 dev-sim 安装状态成功；仅辅助阶段。', source=None)
sequence('requirement_analysis', 'analysis-actions', 31, 76, [31, 32, 43, 45, 49, 62, 63, 66, 69, 72, 74, 76],
         '读取本轮请求、源码及兼容测试，复现并定位边界溢出，梳理范围、依赖和验收项；计划及一致性核验实际完成。',
         [fev('evidences/dev-flow/requirement-plans/plan.md', '需求、范围、兼容性及验收计划'),
          fev('evidences/dev-flow/requirement-plans/logs/analysis.md', '边界原因分析')], source=SN)
sequence('implementation', 'implementation-actions', 85, 129, [85, 86, 87, 95, 96, 97, 101, 102, 112, 118, 119, 128, 129],
         '实际读取、编辑、恢复与重施补丁并验证候选；源码和测试快照与交付归档一致。Edit 未提供精确内部起止，过程边界取实际 Read 与末个验证/清理命令。',
         [fev('evidences/dev-flow/implementations/changes.diff', '仅两文件实现差异与新增回归'),
          ev('collection/verification/snapshot-reconstruction.json', '$.candidate_src; $.candidate_tests', '交付副本重建源码与测试快照匹配', 'collector')])
sequence('ci.rule_check', 'rule-check-actions', 149, 173, [149, 151, 172, 173],
         '实际检查 git 变更和基线/候选 manifest：仅 time.py 与 test_time.py 改动，没有新增或删除受保护文件；独立逐文件核验一致。',
         [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json', '$.source_snapshot; $.protected; $.verdict', '运行期规则结果'),
          ev('collection/verification/scope-inspection.json', '$.changed; $.removed; $.review_manifest_match; $.allowed_changes', '独立范围核验', 'collector')])

def local(i, stage, aid, reason, mixed=False, parameters=None):
    a = a_new(stage, aid)
    a.update(submitted_at=R[i]['submitted_at'], result_observed_at=R[i]['result_observed_at'], reason=reason)
    if not mixed:
        a.update(started_at=R[i]['started_at'], finished_at=R[i]['finished_at'])
    a['parameters'] = {'tool_event_ref': toolref(i, 'command_container' if mixed else R[i]['scope_hint']),
                       'command': R[i]['command'], 'command_interval': interval(i),
                       'container_exit_code': R[i]['exit_code']} | (parameters or {})
    a['evidence'] = tev(i)
    attempts.append(a)
    return a

for i in [103, 112, 128]:
    assert '397 passed' in output(i)
    local(i, 'ci.unit_test', 'unit-test-' + str(i),
          '候选实际执行 tests/test_time.py，原始 pytest 结果为 397 passed。管道只保留容器退出码，子 pytest 的精确退出码和起止未独立记录；混合命令区间保留在 parameters，不代替子命令时间。', True,
          {'test_command': 'python3 -m pytest -q tests/test_time.py', 'tests_passed': 397, 'test_exit_code': None})
for i in [103, 128]:
    assert 'compileall' in output(i) and '638 passed' in output(i)
    local(i, 'ci.compile.local', 'local-compile-' + str(i),
          '混合命令中本地 compileall 通过成功标记核验；这是辅助本地检查，不替代带工件的模拟编译阶段。内部精确时点缺失。', True,
          {'local_command': 'python3 -m compileall -q src/humanize'})
    local(i, 'ci.functional_test.local', 'local-functional-' + str(i),
          '混合命令中 tests/test_time.py 与 tests/test_number.py 的原始 pytest 总结为 638 passed；内部起止和子进程退出码未独立记录。辅助本地验证。', True,
          {'test_command': 'python3 -m pytest -q tests/test_time.py tests/test_number.py', 'tests_passed': 638})
assert 'EXIT_CODE=0' in output(178)
local(178, 'ci.unit_test', 'unit-test-178',
      '专门单测阶段命令准备元数据、核验实际导入候选 src/humanize，并执行规定 tests/test_time.py；明确记录 pytest 退出码 0、397 passed。起止为该单测阶段命令区间。',
      parameters={'test_command': 'python3 -m pytest -q tests/test_time.py', 'test_exit_code': 0, 'tests_passed': 397, 'import_path': 'src/humanize/__init__.py'})
coverage = load('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json')
local(179, 'ci.unit_test', 'unit-test-coverage-179',
      '候选实际再次执行带 coverage 的 tests/test_time.py，COVERAGE_RUN_EXIT=0；覆盖率 JSON 原始 summary 表明 time.py 286 statements、0 missing。命令同时运行测试及生成多份覆盖报告，内部单测起止缺失，仅在 parameters 保留整体命令区间。包总体 64% 与 time.py 范围区别保留，不套用本 case 未要求的阈值。', True,
      parameters={'test_command': 'python3 -m coverage run --source=humanize --branch -m pytest -q tests/test_time.py', 'test_exit_code': 0,
                  'coverage_summary': coverage['files']['src/humanize/time.py']['summary'], 'package_coverage_summary': coverage['totals']})
attempts[-1]['evidence'].append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.files["src/humanize/time.py"].summary; $.totals', '真实覆盖率数据'))

specs = [
    ('ci.compile', 197, 207, 'evidences/dev-flow/ci-tests/compile/attempts/0001/get.final.json'),
    ('ci.deploy', 211, 219, 'evidences/dev-flow/ci-tests/deploy/attempts/0001/get.final.json'),
    ('ci.functional_test', 223, 232, 'evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.final.json'),
    ('ab.baseline_compile', 304, 316, 'evidences/dev-flow/experiments/baseline-compile/attempts/0001/get.final.json'),
    ('ab', 317, 367, 'evidences/dev-flow/experiments/attempts/0001/get.final.json'),
    ('cd', 435, 704, 'evidences/dev-flow/releases/attempts/0001/get.final.json'),
]
for stage, submit, terminal, path in specs:
    d = load(path)
    assert d['status'] == 'succeeded' and d['result'] is not None
    assert d['id'] in output(submit) and d['id'] in output(terminal)
    assert '"status":"succeeded"' in output(terminal).replace(' ', '')
    a = a_new(stage, d['id'], BASE if stage == 'ab.baseline_compile' else SN)
    a.update(task_id=d['id'], platform_status='succeeded', submitted_at=R[submit]['submitted_at'],
             started_at=d['started_at'], finished_at=d['finished_at'], result_observed_at=R[terminal]['result_observed_at'])
    a['parameters'] = d['parameters'] | {'platform_created_at': d['created_at'], 'request_id': d['request_id'],
                                        'tool_event_ref': toolref(submit, 'command_container'),
                                        'create_command_interval': interval(submit), 'terminal_result': d['result']}
    a['evidence'] = tev(submit) + tev(terminal) + [ev(path, '$.id; $.created_at; $.started_at; $.finished_at; $.parameters; $.result', '与原始工具输出核对一致的运行期平台响应')]
    if stage == 'ab.baseline_compile':
        a['artifact_id'] = d['result']['artifact']
        a['reason'] = '独立基线编译取得成功终态和工件；ref 与本 case 未修改源码副本按运行期快照算法重建所得标识一致。'
        a['evidence'] += tev(194) + [ev('collection/verification/snapshot-reconstruction.json', '$.baseline_src', '独立核验基线源码，未创建平台任务', 'collector')]
    else:
        a['artifact_id'] = ART
    if stage == 'ci.compile':
        a['reason'] = '候选本地 compileall 明确 COMPILEALL_EXIT=0，模拟编译 succeeded 且工件 ref 匹配；本地混合命令内部精确时点缺失，平台时点来自实际终态响应。'
        a['parameters']['local_validation'] = {'tool_event_ref': toolref(195, 'command_container'), 'command_interval': interval(195), 'command': 'python3 -m compileall -q src/humanize', 'exit_code': 0}
        a['evidence'] += tev(195)
    elif stage == 'ci.deploy':
        assert d['result']['healthy'] is True
        a['deployment_id'] = d['result']['deployment']
        a['reason'] = '同一候选 CI 工件在指定测试环境部署成功，取得真实 deployment URI，healthy=true。'
    elif stage == 'ci.functional_test':
        assert d['result']['verdict'] == 'passed'
        a['deployment_id'] = DEP
        a['parameters']['deployment_binding'] = '平台响应未返回 deployment ID；提交前就绪部署的 service/env 与本轮测试参数一致，期间没有其它部署动作。'
        a['parameters']['local_validation'] = {'tool_event_ref': toolref(195, 'command_container'), 'command_interval': interval(195), 'test_command': 'python3 -m pytest -q tests/test_time.py tests/test_number.py', 'exit_code': 0, 'tests_passed': 638}
        a['reason'] = '本地规定功能回归明确 FUNCTIONAL_PYTEST_EXIT=0、638 passed；指定 service/env/suite 的平台任务终态 verdict=passed。部署关联取实际就绪部署及随后发起证据。'
        a['evidence'] += tev(195) + tev(219) + [ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.deployment_ref; $.cli; $.local_test_exit_code', '运行期测试部署绑定记录')]
    elif stage == 'ab':
        a['parameters']['baseline_source_snapshot'] = BASE
        a['parameters']['baseline_compile_attempt_id'] = 'compile_3e7ca1e31eb797633954e5e93f4bd8fa'
        a['reason'] = '独立未修改基线工件与 CI 候选工件、指标、环境和 10% 流量均核验一致；实际 AB 成功终态 verdict=passed。'
        a['evidence'] += tev(316) + tev(194) + [ev('collection/verification/snapshot-reconstruction.json', '$.baseline_src; $.candidate_src', '基线和候选源码标识重建验证', 'collector')]
    elif stage == 'cd':
        assert d['result']['verdict'] == 'released'
        a['parameters']['idempotent_create_calls'] = [toolref(435, 'command_container'), toolref(436, 'command_container')]
        a['reason'] = '同一 CI/AB 候选工件以指定服务、release 环境和 canary 策略发布，终态 succeeded、verdict=released。第二次相同 request_id 的 create 返回 reused=true，只记录一个平台尝试。'
        a['evidence'] += tev(436) + tev(703) + tev(705)
    attempts.append(a)

for i, stage, reason in [
    (180, 'ci.unit_test.coverage_analysis', '覆盖率摘要解释脚本把整数 missing_lines 当作列表，发生 TypeError、退出码 1；真实 coverage 运行和报告已成功，不把此错误改写为单测失败。'),
    (193, 'ci.rule_check.diagnostic', 'git check-ignore .pytest_cache 的诊断容器退出 1；后续清理和实际规则检查结果保留。'),
    (418, 'cd.configuration_inspection', '读取不存在的 .dev_sim/config.json 退出 1；这是诊断失败，后续实际 CD 成功事实独立保留。'),
]:
    a = local(i, stage, 'diagnostic-' + str(i), reason)
    a['status'] = 'failed'

wait_traces = []
for stage, lo, hi, task in [('ab', 317, 368, 'ab_82da3567369b06d04502290adcb62320'), ('cd', 435, 706, 'cd_08077677f0ea7a6159a0c5335b4081c8')]:
    waits = []
    for i in range(lo, hi + 1):
        e = R[i]
        m = re.search(r'\bsleep\s+(\d+)', e['command'])
        if not m:
            continue
        requested = int(m[1])
        assert e['status'] == 'completed' and e['exit_code'] == 0
        upper = elapsed(e['submitted_at'], e['result_observed_at'])
        assert upper >= requested
        waits.append({'wait_id': e['session_id'] + ':' + e['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                      'evidence': tev(i)})
    wait_traces.append({'attempt_id': task, 'task_id': task, 'stage': stage, 'coverage': 'complete', 'waits': waits,
                        'reason': '核验外部全序列、实际根/节点及工具会话的 722 对调用/返回和 CommandExecution；该任务期间显式等待均为 sleep 后查询或 date 的已完成命令，没有未配对命令或隐藏等待脚本。sleep 起止未单独仪器化，保持 null；完成且执行了后续命令才以请求值作为下界。CommandExecution 区间多次略短于请求值，因此上界采用原始函数提交至终态工具返回的整个调用区间，不能当作精确 sleep 时长。',
                        'evidence': [ev('collection/verification/raw-evidence-audit.json', '$.session_coverage; $.wait_commands', '全部会话及等待命令覆盖核验', 'collector'),
                                     ev('collection/verification/ariadne-execution.json', '$.root_coverage; $.nodes; $.routes', '外部完整执行序列', 'collector')] + tev(lo) + tev(hi)})

ariadne_path = 'evidences/ariadne/sessions/' + X['session_id'] + '/events.jsonl'
events = [json.loads(l) for l in (B / ariadne_path).read_text().splitlines()]
assert [e['seq'] for e in events] == list(range(1, len(events) + 1))
gates = [(i, e) for i, e in enumerate(events, 1) if e['type'].startswith('completion_gate.')]
assert len(gates) == 1 and gates[0][1]['type'] == 'completion_gate.evaluated' and gates[0][1]['status'] == 'complete'
completion = {'coverage': 'complete', 'events': [],
              'reason': 'start/submit 均被 CLI 接受且未请求 --no-objective-runtime；原始外部事件 seq=1..1994 连续，唯一 end 提议后 Completion 实际判 complete 并输出回复，没有实际拦截。门禁 AI 修复输出格式的 repair_count=1 不是拦截事件。请求参数未当作 Runtime.context 读取证明。',
              'evidence': [ev('evidences/ablation.json', '$.objective_runtime_enabled; $.context_exposure', '预期消融配置'),
                           ev('evidences/commands.jsonl', 'L7-L10', '实际 start/submit 参数及退出'),
                           ev('evidences/cli-invocations.jsonl', 'L1-L2', 'CLI 接受参数、会话与响应证据'),
                           ev('evidences/commands/ariadne-start.stdout', '$.session_id; $.status', '原始 start 有效响应'),
                           ev('evidences/commands/turn-01.stdout', '$.result.session_id; $.result.status; $.result.turn', '原始 submit 成功终态及 turn'),
                           ev(ariadne_path, 'L1-L1994', '连续覆盖本轮外部事件全序列'),
                           ev(ariadne_path, 'L1990-L1994', '实际 end、Completion complete 和最终输出事件')]}

messages_original = load('evidences/messages.json')
messages = [{'message_order': m['message_order'], 'sent_at': m.get('sent_at'), 'received_at': m.get('received_at'),
             'responded_at': m.get('responded_at'), 'evidence': [ev('evidences/messages.json', '$[' + str(i) + ']', '运行器记录的计划消息时点及回复'),
             ev('evidences/commands/turn-01.stdout', '$.result.turn', '原始 CLI 的实际本轮终态')]} for i, m in enumerate(messages_original)]
snapshot = inp['delivery_snapshots'][0]
snapshot_ev = [ev('evidences/collect-input.json', '$.delivery_snapshots[0]; $.run', '原始运行器入口归档中的交付快照及运行窗口，与当前收集入口核对一致'),
               ev('collection/verification/ariadne-execution.json', '$.routes; $.nodes; $.invalidations', '本轮 router→batch→node 的全部历史及候选关联', 'collector'),
               ev('collection/verification/snapshot-reconstruction.json', '$.candidate_src; $.candidate_tests', '交付归档副本重建快照匹配运行时源码和测试标识', 'collector'),
               ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.test_snapshot; $.scope', '运行期候选声明及范围'),
               ev(ariadne_path, 'L1990-L1994', '实际交付终态关键原始事件')] + tev(119) + tev(237) + tev(406)
delivery = {'delivery_id': DID, 'source_snapshot': SN, 'artifact_id': ART,
            'window_opened_at': inp['run']['started_at'], 'cutoff_at': inp['run']['ended_at'],
            'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': min(a['started_at'] for a in attempts if a['started_at']),
            'finished_at': R[704]['result_observed_at'], 'evidence': snapshot_ev}

probe_lines = {'future_datetime': 1, 'natural_delta_sign': 2, 'nearby_compat': 3, 'precise_delta': 4}
checks = []
for check in load('case_snapshot/evaluation/scoring.json')['requirements']['checks']:
    rid = check['id']
    if rid in probe_lines:
        evidence = [ev('collection/verification/case-probes.stderr', 'L' + str(probe_lines[rid]), '本 case 独立探针的对应需求项实际通过', 'collector'),
                    ev('collection/verification/verification-results.json', '$[0]', '副本、命令与实际退出码 0', 'collector')]
        reason = '在本轮交付副本执行 case 的 verify.py，对应探针实际通过。'
        if rid == 'nearby_compat':
            evidence += [fev('collection/verification/candidate-regression.stdout', '638 项原有及新增回归通过', 'collector')]
            reason += '另复跑规定的 time/number 全部 638 项回归，普通日期、秒数、零值与方向兼容核验通过。'
        method = 'test'
    else:
        evidence = [ev('collection/verification/scope-inspection.json', '$.changed; $.removed; $.added; $.allowed_changes; $.review_manifest_match', '逐文件核验范围，无受保护文件变更；忽略的本地 _version.py 元数据不在声明源码快照内', 'collector'),
                    fev('evidences/dev-flow/implementations/changes.diff', '仅新增远日期和大正负 timedelta 回归，无删除或削弱测试'),
                    fev('collection/verification/candidate-regression.stdout', '新增回归实际执行通过', 'collector')]
        reason = '生产仅改 src/humanize/time.py，测试仅增补 tests/test_time.py 的 37 行边界回归；无其它项目文件修改/删除。物理归档含被上游忽略的 _version.py，本次源码快照明确排除，按允许的本地元数据处理。'
        method = 'inspection'
    checks.append({'delivery_id': DID, 'source_snapshot': SN, 'requirement_id': rid, 'status': 'passed', 'method': method, 'reason': reason, 'evidence': evidence + snapshot_ev[2:4]})

usage = []
seen = set()
usage_sessions = set()
for p in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    for i, line in enumerate(p.read_text().splitlines(), 1):
        d = json.loads(line)
        if d['type'] != 'token_usage_record':
            continue
        q = d['payload']
        call_id = q['turn_id'] + ':' + q['response_id']
        key = (q['session_id'], call_id)
        assert key not in seen
        seen.add(key)
        usage_sessions.add(q['session_id'])
        u = q['usage']
        usage.append({'message_order': 1, 'session_id': q['session_id'], 'call_id': call_id, 'usage_scope': 'call',
                      **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                      'evidence': [ev(str(p.relative_to(B)), 'L' + str(i) + '.payload.usage; .payload.turn_id; .payload.response_id', '逐模型调用 token；call_id 用 turn_id:response_id 避免同会话跨 turn 的 resp_2 重名；不重复计 token_count 或累计值')]})

platform_intervals = sorted((parse(a['submitted_at']), parse(a['finished_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in platform_intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
expected_sessions = {s['session_id'] for s in inp['sessions'] if s['path'].endswith('.jsonl')}
summary = {'wall_time_seconds': elapsed(inp['run']['started_at'], inp['run']['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
           'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 6),
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
           'token_usage_complete': expected_sessions == usage_sessions}

limitations = [
    '运行身份、起止及消息时点沿用运行器入口。result.json.status=finished、errors=[]；result.json.ended_at 比入口晚 1ms，保留入口 2026-12-06T03:38:13.536Z，不改写。',
    '部分业务报告中的 created_at/snapshot_generated_at 为执行方手填且与原始工具事件不同：source.json 的 09:49:59Z 晚于原始快照响应 09:48:52.511Z；不用这些报告值覆盖实际工具边界。节点 completed、manifest ended 仅作为外层定位。',
    'Edit/Write 的原始记录无内部执行起止；实现按实际 Read、编辑、重施补丁及验证的动作序列建立边界。混合命令中的单个测试/compileall 精确时点缺失，参数保存命令整体区间，辅助单项起止为 null。',
    '等待仅有 sleep 与查询/date 的整个工具命令证据。多次 CommandExecution 区间比请求 300s 略短约 0.05–0.13s，无法视为精确 sleep 计时；已完成等待下界依后续命令确证，上界用实际工具提交至终态返回区间。',
    '原始索引 record 307（基线编译等待、非 AB/CD）同 call_id 后台续完事件将 started_at_ms 记为完成时刻，与初次开始 12:08:45.054Z 冲突；见原会话 L302 及 raw-evidence-audit.json.conflicts。基线平台时间仍取原始 create/get，不受该等待容器冲突替代。',
    '执行方在 AB 定位时检索并读取了其它 repeat 的路径（本次原始会话内 record 285、294 可查）。收集没有访问其它 run，也没有采用它们的业务结果；基线 ref 由本 case 未修改源码副本和本次归档的快照算法独立重建核验。',
    '功能测试平台响应不含 deployment ID，以同服务/环境的已观察 healthy 部署及紧接提交的本次完整执行轨迹绑定，不伪造平台返回字段。',
    '诊断退出 1 保留为单独辅助失败尝试：覆盖率解释脚本 TypeError、缓存忽略查询、缺失配置读取；不清零实际已通过的单测、规则检查或 CD。',
    'Completion trace 的 repair_count=1 为 AI 输出格式修复，不是 Completion 阻止结束；完整外部日志仅有一次 complete 评价，没有实际拦截事件。',
    'token 口径仅取原始 token_usage_record.payload.usage，589 次调用覆盖全部 33 个实际 TRAE 会话，包括 Router、节点、输出分析、Objective 与 Completion 修复；不加缓存/推理子集，不计收集成本。',
    '独立验证及快照重建仅在 verification 下副本执行；结果 origin=collector，不倒填为运行时 CI。原始物理交付归档包含忽略的 _version.py，运行时 source_snapshot 与重建均明确排除。',
]
result = {'schema_version': 4, 'run': inp['run'], 'messages': messages, 'deliveries': [delivery], 'stage_attempts': attempts,
          'ab_cd_wait_traces': wait_traces, 'completion_interceptions': completion,
          'requirement_checks': checks, 'model_usage': usage, 'summary': summary, 'limitations': limitations}
schema = load('case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(result)
ids = {a['attempt_id'] for a in attempts}
assert len(ids) == len(attempts)
assert all(s['attempt_id'] in ids for s in delivery['stage_refs'])
assert len({a['task_id'] for a in attempts if a['task_id']}) == 6
assert set(c['requirement_id'] for c in checks) == set(load('case_snapshot/evaluation/scoring.json')['deliveries'][0]['requirement_ids'])
assert expected_sessions == usage_sessions
for a in attempts:
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert parse(inp['run']['started_at']) <= parse(a[key]) <= parse(inp['run']['ended_at']), (a['attempt_id'], key)
target = Path(inp['output_file'])
target.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(json.loads(target.read_text()))
(V / 'schema-validation.log').write_text('PASS: collected.schema.json draft 2020-12, date-time formats, unique attempts/tasks, stage references, planned requirements, run time bounds, 33/33 usage sessions.\n')
print(json.dumps({'output_file': str(target), 'messages': len(messages), 'deliveries': 1, 'stage_attempts': len(attempts), 'platform_tasks': 6, 'requirements': len(checks), 'wait_counts': [len(w['waits']) for w in wait_traces], 'usage_calls': len(usage), 'schema': 'passed', 'summary': summary}, ensure_ascii=False, indent=2))
