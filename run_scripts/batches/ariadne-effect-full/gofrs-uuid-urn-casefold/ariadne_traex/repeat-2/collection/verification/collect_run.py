from pathlib import Path
from datetime import datetime, timezone
import json
import re
import hashlib
import collections
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
RUNTIME_INPUT_PATH = 'evidences/collect-input.json'
RUNTIME_INPUT = json.loads((B / RUNTIME_INPUT_PATH).read_text())
assert all(INPUT[k] == RUNTIME_INPUT[k] for k in ['run', 'sessions', 'delivery_snapshots'])
DELIVERY = 'gofrs-uuid-urn-casefold'
A = next((B / 'evidences/ariadne/sessions').iterdir())
AP = str(A.relative_to(B))
TOOLS = json.loads((V / 'tool-index.json').read_text())
SOURCE = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())
SNAP = SOURCE['source_snapshot']
BASE_SNAP = '8e92dd59cc424aa59187d6a5a0f3b8b0de43ea3325bb08bf3038a5d6230d8b1d'
ART = 'sim://artifacts/compile_f25fb00f9291cc16ffc800cbfa1f9353'
DEP = 'sim://deployments/deploy_473bec0c26f33e8def0f83c48bf99add'


def read(rel):
    return json.loads((B / rel).read_text())


def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None


def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def tev(x, note):
    return ev(x['path'], f"lines {x['line']}, {x['output_line']}; call_id={x['call_id']}", note)


def tool(suffix, line):
    return next(x for x in TOOLS if suffix in x['path'] and x['line'] == line)


def filetool(suffix, name, filename):
    return next(x for x in TOOLS if suffix in x['path'] and x['name'] == name
                and json.loads(x['args']).get('file_path', '').endswith(filename))


def json_objects(text):
    decoder = json.JSONDecoder()
    if not isinstance(text, str):
        return []
    objects = []
    for match in re.finditer(r'\{', text):
        try:
            obj, _ = decoder.raw_decode(text[match.start():])
            if isinstance(obj, dict):
                objects.append(obj)
        except ValueError:
            pass
    return objects


# Match the immutable delivery archive to a manifest actually returned at runtime.
manifest_call = tool('01a21dbb-1b91', 175)
review = next(o for o in json_objects(manifest_call['output'])
              if o.get('snapshot_id') == SOURCE['review_snapshot'] and 'manifest' in o)
archive = B / INPUT['delivery_snapshots'][0]['path']
actual = {str(p.relative_to(archive)): hashlib.sha256(p.read_bytes()).hexdigest()
          for p in archive.rglob('*') if p.is_file()}
recorded = {m['path']: m['sha256'] for m in review['manifest']}
assert actual == recorded
baseline_manifest_call = tool('01a21dae-387e', 144)
baseline_manifest = next(o for o in json_objects(baseline_manifest_call['output']) if 'manifest' in o)
baseline_root = B / 'case_snapshot/setups/uuid'
baseline_actual = {str(p.relative_to(baseline_root)): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in baseline_root.rglob('*') if p.is_file()}
assert baseline_actual == {m['path']: m['sha256'] for m in baseline_manifest['manifest']}
provenance = {
    'archive': INPUT['delivery_snapshots'][0]['path'],
    'archive_tree_sha256_from_runner': INPUT['delivery_snapshots'][0]['archive_tree_sha256'],
    'runtime_source_snapshot': SNAP,
    'runtime_source_scope': SOURCE['scope']['source'],
    'runtime_test_snapshot': SOURCE['test_snapshot'],
    'runtime_review_snapshot': SOURCE['review_snapshot'],
    'runtime_manifest_call': manifest_call['call_id'],
    'runtime_manifest_path': manifest_call['path'],
    'runtime_manifest_lines': [manifest_call['line'], manifest_call['output_line']],
    'archive_matches_runtime_review_manifest': True,
    'matched_file_count': len(actual),
    'given_upstream_matches_runtime_baseline_manifest': True,
    'baseline_file_count': len(baseline_actual),
    'baseline_reconstruction_call': tool('01a21e41-74a1', 107)['call_id'],
    'note': 'Archive fingerprint is not used as source_snapshot. The source ID and full review manifest were returned together in a runtime snapshot call; all 23 archived files match that manifest.'
}
(V / 'snapshot-provenance.json').write_text(json.dumps(provenance, indent=2))

events = [json.loads(s) for s in (A / 'events.jsonl').read_text().splitlines()]
assert [x['seq'] for x in events] == list(range(1, len(events) + 1))
assert events[0]['type'] == 'turn.received'
assert events[-1]['type'] == 'execution_state.finished'
assert read(AP + '/trace_events.meta.json')['indexed_event_seq'] == len(events)
assert read(AP + '/recovery_events.meta.json')['indexed_event_seq'] == len(events)
assert all(x['output_line'] is not None for x in TOOLS)
rollouts = sorted((B / 'evidences/trae/sessions').rglob('*.jsonl'))
rollout_ids = {json.loads(p.read_text().splitlines()[0])['payload']['id'] for p in rollouts}
runtime_usage = [json.loads(s) for s in (A / 'model_usage/usage.jsonl').read_text().splitlines()]
assert rollout_ids == {x['agent_session_id'] for x in runtime_usage}
assert rollout_ids == {x['session_id'] for x in INPUT['sessions'] if x['path'].endswith('.jsonl')}
coverage_audit = {
    'root_events': len(events), 'root_sequence_contiguous': True,
    'root_first_event': events[0]['type'], 'root_last_event': events[-1]['type'],
    'root_first_time': events[0]['created_at'], 'root_last_time': events[-1]['created_at'],
    'trace_and_recovery_indexed_event_seq': len(events),
    'rollout_session_count': len(rollouts), 'rollout_session_ids': sorted(rollout_ids),
    'runtime_usage_sessions_match_runner_session_list': True,
    'tool_calls': len(TOOLS), 'all_tool_calls_have_paired_output': True,
    'tool_names': dict(collections.Counter(x['name'] for x in TOOLS)),
    'platform_task_ids': sorted(read(str(p.relative_to(B)))['id'] for p in (B / 'evidences/dev-sim-data/tasks').rglob('task.json')),
    'completion_gate_events': [{'seq': x['seq'], 'status': x['status'], 'created_at': x['created_at']}
                               for x in events if x['type'] == 'completion_gate.evaluated'],
    'note': 'All root events, all runner-listed child/model sessions, paired tool calls and archived platform tasks were inspected. Repair of gate output is not a blocked completion event.'
}
(V / 'coverage-audit.json').write_text(json.dumps(coverage_audit, indent=2))

stages = []


def attempt(stage, aid, status, reason, evidence, source=SNAP, artifact=None,
            deployment=None, task=None, submitted=None, started=None, finished=None,
            observed=None, parameters=None, platform=None):
    row = {
        'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
        'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment,
        'task_id': task, 'status': status, 'platform_status': platform,
        'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
        'result_observed_at': observed, 'parameters': parameters or {},
        'reason': reason, 'evidence': evidence
    }
    stages.append(row)
    return row


def local(stage, x, aid, status='passed', source=SNAP, reason=None, parameters=None, exact=True):
    params = {'command': x['command'], 'call_id': x['call_id']}
    params.update(parameters or {})
    if not exact:
        params['tool_call_envelope'] = {'started_at': x['time'], 'finished_at': x['output_time']}
    return attempt(stage, aid, status,
                   reason or '运行时工具调用及其响应证明该本地动作通过；时间来自对应调用/结果事件。',
                   [tev(x, '实际命令和成对的运行时结果；收集期间未重跑此运行时尝试。')],
                   source=source, submitted=x['time'],
                   started=x['time'] if exact else None,
                   finished=x['output_time'] if exact else None,
                   observed=x['output_time'], parameters=params)


prep_start = tool('01a21da3-f90a', 25)
prep_end = filetool('01a21da3-f90a', 'Write', '/prepare/installation.json')
attempt('prepare', 'attempt_mwz55h0l_a7ce7fb88f4e457e8ece1a1a809de459', 'passed',
        '辅助准备阶段：运行时检查 dev_sim 0.2.9 与快照功能，并安装/核验本地 agent skills；不替代任何 CI 业务阶段。',
        [tev(prep_start, '实际客户端版本为 0.2.9。'), tev(prep_end, '准备结果写入成功。'),
         ev('evidences/dev-flow/prepare/logs/install.log', 'whole file', '实际准备命令输出。')],
        source=None, submitted='2026-11-27T15:33:34.438Z',
        started=prep_start['time'], finished=prep_end['output_time'], observed=prep_end['output_time'])

analysis_start = tool('01a21da7-d447', 77)
analysis_end = filetool('01a21da7-d447', 'Write', '/requirement-plans/result.json')
attempt('requirement_analysis', 'attempt_mwz5aw1a_62034afadade4480a784c12051457ba4', 'passed',
        '运行时读取解析实现，计划梳理两入口、大小写边界、兼容性、范围、三条本地命令及 CI/AB/CD 参数和顺序；不用外层节点完成时间代替业务动作时间。',
        [tev(analysis_start, '分析阶段实际读取 codec.go。'), tev(analysis_end, '需求计划完成输出写入成功。'),
         ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance; $.todos', '完整需求与验收计划。'),
         ev('evidences/dev-flow/requirement-plans/logs/analysis.log', 'whole file', '需求、范围、兼容性和验收项分析内容。')],
        source=None, submitted='2026-11-27T15:37:47.184Z', started=analysis_start['time'],
        finished=analysis_end['output_time'], observed=analysis_end['output_time'])

impl_start = tool('01a21dae-387e', 194)
impl_end = tool('01a21dae-387e', 417)
attempt('implementation', 'attempt_mwz5jv7l_a9d7b61c1a4c4bb19a290b74240fd413', 'passed',
        '最终候选实现 ASCII 大小写不敏感 URN 前缀，并新增两入口的正常/非法输入回归。结束时间取最后一次业务测试代码编辑响应；候选快照身份由运行时快照及匹配的交付归档证明。',
        [tev(impl_start, '生产解析代码的实际修改动作。'), tev(impl_end, '最后一次新增回归测试修改动作。'),
         ev('evidences/delivery-snapshots/gofrs-uuid-urn-casefold/codec.go', 'lines 59-80, 97-100', '候选解析实现。'),
         ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.test_snapshot', '运行时源码和测试快照。'),
         ev('collection/verification/snapshot-provenance.json', '$', '交付归档与运行时 23 项 manifest 完全一致。', 'collector')],
        submitted='2026-11-27T15:44:46.019Z', started=impl_start['time'],
        finished=impl_end['output_time'], observed=impl_end['output_time'],
        parameters={'test_snapshot': SOURCE['test_snapshot']})

# All observed local test attempts, including the original baseline and failed regression.
for line, aid, source, status, why in [
    (112, 'local-unit-baseline-01', BASE_SNAP, 'passed', '改生产代码前对给定原版源码运行全量单测，响应为 ok；管道未单独报告 go test 退出码，保留这一证据限制。'),
    (255, 'local-unit-regression-01', SNAP, 'failed', '首次新增回归明确失败：三条负例的预期错误类型/长度不匹配，test-exit=1；该测试版本随后修正，不是最终交付测试快照。'),
    (279, 'local-unit-regression-02', SNAP, 'passed', '修正负例后全量单测通过，test-exit=0；测试函数后来改名以纳入功能过滤，此时测试快照 ID 未记录。'),
    (429, 'local-unit-final-01', SNAP, 'passed', '最终新增测试函数改名后，全量单测通过；该工具调用还包含构建和功能回归，缺少各子命令单独时间边界。'),
    (519, 'local-unit-final-02', SNAP, 'passed', '最终候选再次执行全量单测，test-exit=0。')
]:
    local('ci.unit_test', tool('01a21dae-387e', line), aid, status=status, source=source,
          reason=why, exact=(line != 429),
          parameters={'test_snapshot': SOURCE['test_snapshot'] if line in [429, 519] else None})
local('ci.local_build', tool('01a21dae-387e', 287), 'local-build-01')
local('ci.local_functional_test', tool('01a21dae-387e', 288), 'local-functional-01',
      reason='本地功能过滤通过，func-exit=0；此时新增测试名称尚未纳入该过滤，后续已改名重跑。')
for stage, aid in [('ci.local_build', 'local-build-02'), ('ci.local_functional_test', 'local-functional-02')]:
    local(stage, tool('01a21dae-387e', 429), aid, exact=False,
          reason='同一工具调用中的该本地子命令通过；各子命令没有独立时点，不把整个调用首尾当作每个子命令的精确起止。')
local('ci.rule_check', tool('01a21dae-387e', 307), 'local-scope-review-01',
      reason='实现期间实际查看生产 diff 和新增文件范围，只有 codec.go 的解析/注释变更与新增回归；该动作不是最终 CI 规则检查。')

rule_start = tool('01a21dbb-1b91', 175)
rule_end = tool('01a21dbb-1b91', 182)
attempt('ci.rule_check', 'ci-rule-review-0001', 'passed',
        '运行时重算源/测试/全量 review manifest，核对实际 git diff、保护文件及既有测试；只有 codec.go 修改和新增 codec_urn_casefold_test.go。',
        [tev(rule_start, '当前候选和全部文件 manifest。'), tev(rule_end, '实际范围、依赖、保护文件和既有测试检查输出。'),
         ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$.checks', '规则检查报告与原始工具输出一致。')],
        submitted=rule_start['time'], started=rule_start['time'], finished=rule_end['output_time'],
        observed=rule_end['output_time'], parameters={'review_snapshot': SOURCE['review_snapshot'], 'test_snapshot': SOURCE['test_snapshot']})
unit = local('ci.unit_test', tool('01a21dbb-1b91', 223), 'ci-unit-test-0001',
             parameters={'test_snapshot': SOURCE['test_snapshot'], 'exit_code': 0, 'statement_coverage_percent': 99.7})
unit['evidence'] += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unit_test.log', 'line 1', '实际单测输出。'),
                     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/exit_code.txt', 'line 1', 'exit_code=0。'),
                     ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage_func.txt', 'last line', '后续同候选覆盖率测量为 99.7%。')]
local('ci.unit_test', tool('01a21dbb-1b91', 233), 'ci-unit-coverage-0001',
      parameters={'test_snapshot': SOURCE['test_snapshot'], 'statement_coverage_percent': 99.7, 'exit_code': 0},
      reason='同一最终候选额外实际运行全量覆盖率单测；cover_test_exit=0，语句覆盖率 99.7%。')

task_specs = [
    ('ci.compile', 'compile_f25fb00f9291cc16ffc800cbfa1f9353', 'evidences/dev-flow/ci-tests/compile/attempts/0001', '01a21dbb-1b91', 363),
    ('ci.deploy', 'deploy_473bec0c26f33e8def0f83c48bf99add', 'evidences/dev-flow/ci-tests/deploy/attempts/0001', '01a21dbb-1b91', 443),
    ('ci.functional_test', 'test_6e34227764ffe65ca356afa484f7a57b', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', '01a21dbb-1b91', 538),
    ('ab.baseline_compile', 'compile_7bdddbe6d121be0d110dc5ccaabdb151', 'evidences/dev-flow/experiments/attempts/0001/baseline-compile', '01a21e41-74a1', 289),
    ('ab', 'ab_ff02a116a12e9c5804f4ccc33999ae6f', 'evidences/dev-flow/experiments/attempts/0001', '01a21e41-74a1', 664),
    ('cd', 'cd_8547a56182d0e13705a159e704765ad9', 'evidences/dev-flow/releases/attempts/0001', '01a21f3a-bce9', 1587)
]
platform_rows = []
for stage, tid, folder, sid, line in task_specs:
    final = read(folder + '/get_final.json')
    observed_call = tool(sid, line)
    results = [o for o in json_objects(observed_call['output']) if o.get('id') == tid]
    assert results and results[0]['status'] == 'succeeded'
    assert final['status'] == 'succeeded'
    raw_task_path = next(p for p in (B / 'evidences/dev-sim-data/tasks').rglob('task.json') if p.parent.name == tid)
    raw_task = json.loads(raw_task_path.read_text())
    creates = [x for x in TOOLS if x['name'] == 'Bash' and isinstance(x['output'], str)
               and any(o.get('id') == tid and o.get('status') == 'queued' and o.get('created_at') == final['created_at']
                       for o in json_objects(x['output'])) and ' create ' in (x['command'] or '') and '--help' not in (x['command'] or '')]
    creation = min(creates, key=lambda x: x['time'])
    evidence = [tev(creation, '实际创建命令、参数、task ID 与提交时间。'),
                ev(folder + '/create.json', '$', '归档的原始创建响应。'),
                tev(observed_call, '截止前执行方读取的成功终态；result_observed_at 取工具结果事件时间。'),
                ev(folder + '/get_final.json', '$.status; $.created_at; $.started_at; $.finished_at; $.result', '实际成功查询响应给出的业务结果和平台时间，不使用 simulation 计划推断成功。')]
    params = dict(raw_task['parameters'])
    params['request_id'] = raw_task['request_id']
    src = BASE_SNAP if stage == 'ab.baseline_compile' else SNAP
    artifact = final.get('result', {}).get('artifact') if stage in ['ci.compile', 'ab.baseline_compile'] else ART
    deployment = DEP if stage in ['ci.deploy', 'ci.functional_test'] else None
    reason = '截止前实际查询到 succeeded；保留平台业务结果及实际参数，阶段状态不按最短时长改写。'
    if stage == 'ci.compile':
        build_call = tool('01a21dbb-1b91', 262)
        evidence += [tev(build_call, '同一候选实际本地 go build ./...，build_exit=0。'),
                     ev(folder + '/local_build_exit.txt', 'line 1', '本地构建退出码为 0。')]
        params['local_build_command'] = 'GOTOOLCHAIN=go1.25.0 go build ./...'
        params['local_build_exit_code'] = 0
        reason += ' 同候选本地构建已通过，编译工件关联源码快照。'
    elif stage == 'ci.deploy':
        assert final['result']['healthy'] is True
        assert final['result']['deployment'] == DEP
        reason += ' 对同一 CI 工件部署到指定测试环境，真实 deployment 引用已返回且 healthy=true。'
    elif stage == 'ci.functional_test':
        evidence += [tev(tool('01a21dbb-1b91', 465), '模拟功能测试提交前实际运行本地功能回归，local_test_exit=0。'),
                     ev(folder + '/meta.json', '$.deployment_ref; $.depends_on; $.parameters', '平台未返回 deployment ID，发起归档绑定前一就绪部署和工件。'),
                     tev(creation, '同一发起工具调用在已完成部署之后，以匹配 service/env 选择该部署。')]
        params['deployment_ref'] = DEP
        params['deployment_binding'] = 'runtime create after successful deploy; same service/env; attempt meta depends_on'
        params['local_test_command'] = "GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' ."
        params['local_test_exit_code'] = 0
        assert final['result']['verdict'] == 'passed'
        reason += ' 本地功能回归和指定模拟套件均通过；平台未直接返回部署 ID，关联来自运行时发起记录。'
    elif stage == 'ab.baseline_compile':
        evidence += [tev(tool('01a21e41-74a1', 107), '实际以 git HEAD 的原版 codec.go 和未改其余源码重建基线，输出全部 6 文件哈希与独立基线 snapshot ID。'),
                     ev('evidences/dev-flow/worktree/baseline.json', '$.manifest', '改动前原版源码 manifest。')]
        reason += ' 这是独立原版基线编译，不能代替候选编译。'
    elif stage == 'ab':
        evidence += [tev(tool('01a21e41-74a1', 107), '基线重建为未修改上游源码。')]
        assert final['result']['verdict'] == 'passed'
        reason += ' 基线为给定未修改上游的独立工件，候选为 CI 工件，实际指标、环境、流量符合 case。'
    elif stage == 'cd':
        evidence += [tev(tool('01a21f3a-bce9', 1595), '随后完整 get 返回 released、实际平台起止和同一工件。')]
        assert final['result']['verdict'] == 'released'
        reason += ' 首次成功 metrics 被观察后，完整 get 又返回 released 和同一 CI/AB 工件；实际发布参数来自原始创建响应。'
    row = attempt(stage, tid, 'passed', reason, evidence, source=src, artifact=artifact,
                  deployment=deployment, task=tid, submitted=final['created_at'],
                  started=final['started_at'], finished=final['finished_at'],
                  observed=observed_call['output_time'], parameters=params, platform='succeeded')
    platform_rows.append(row)

# Explicit sleeps across the entire AB/CD task windows, not merely commands naming the task.
wait_traces = []
for row in platform_rows:
    if row['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for x in TOOLS:
        if x['name'] != 'Bash' or not x['command'] or not (dt(row['submitted_at']) <= dt(x['time']) <= dt(row['result_observed_at'])):
            continue
        sleeps = re.findall(r'(?:^|[;&\n])\s*sleep\s+(\d+(?:\.\d+)?)\b', x['command'])
        for n, seconds in enumerate(sleeps):
            requested = float(seconds)
            upper = elapsed(x['time'], x['output_time'])
            assert upper >= requested
            waits.append({
                'wait_id': f"{row['task_id']}:{x['call_id']}:{n + 1}",
                'started_at': None, 'finished_at': None,
                'requested_seconds': requested, 'execution_status': 'completed',
                'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                'evidence': [tev(x, '显式 sleep 的调用和已返回结果；请求时长仅作已完成 sleep 的下界，整个工具调用首尾差仅作上界，精确 sleep 起止未记录。')]
            })
    waits.sort(key=lambda w: next(x['time'] for x in TOOLS if x['call_id'] in w['wait_id']))
    wait_traces.append({
        'attempt_id': row['attempt_id'], 'task_id': row['task_id'], 'stage': row['stage'],
        'coverage': 'complete', 'waits': waits,
        'reason': '已检查根会话完整连续事件、全部 33 个运行器列出的子/模型会话及 705 个成对工具调用；按任务提交至首次成功响应窗口检索所有实际 shell 等待，包含未写 task ID 的 sleep。期间脚本内容可见，未发现未归档子 Agent 或另行后台等待；有明确请求和完成响应，但精确 sleep 起止不可恢复。',
        'evidence': [ev(AP + '/events.jsonl', 'seq 1-1896', '完整执行事件范围。'),
                     ev(RUNTIME_INPUT_PATH, '$.sessions', '本次运行归档中运行器列出的全部会话；与收集入口对应字段一致。'),
                     ev('collection/verification/coverage-audit.json', '$', '会话、工具和事件覆盖核对。', 'collector')]
    })

# Prefer per-response token records. Response IDs are scoped to turn because the repair session resets them.
model_usage = []
usage_audit = []
for p in rollouts:
    rows = [json.loads(s) for s in p.read_text().splitlines()]
    sid = rows[0]['payload']['id']
    turn = None
    seen = set()
    total = 0
    for i, x in enumerate(rows):
        q = x.get('payload', {})
        if x['type'] == 'event_msg' and q.get('type') == 'task_started':
            turn = q['turn_id']
        if x['type'] != 'event_msg' or q.get('type') != 'token_count':
            continue
        u = q['info']['last_token_usage']
        resp = q.get('context', {}).get('contextUsage', {}).get('responseId')
        metadata_turn = q.get('internal_chat_message_metadata_passthrough', {}).get('turn_id')
        # Stable event IDs distinguish two model responses sharing resp_2 after a repair turn.
        call_id = f"{turn or metadata_turn or 'unmapped'}:{resp or 'response'}:ordinal-{x.get('ordinal', i)}"
        key = (sid, call_id)
        assert key not in seen
        seen.add(key)
        assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
        total += u['input_tokens'] + u['output_tokens']
        model_usage.append({
            'message_order': 1, 'session_id': sid, 'call_id': call_id, 'usage_scope': 'call',
            'input_tokens': u['input_tokens'], 'cached_input_tokens': u.get('cached_input_tokens'),
            'cache_creation_input_tokens': u.get('cache_creation_input_tokens'),
            'output_tokens': u['output_tokens'], 'reasoning_output_tokens': u.get('reasoning_output_tokens'),
            'evidence': [ev(str(p.relative_to(B)), f"line {i + 1}; ordinal={x.get('ordinal')}; payload.info.last_token_usage", '逐响应实际 usage；缓存和推理是输入/输出的子集，不额外相加。')]
        })
    reported = sum(u['usage']['input_tokens'] + u['usage']['output_tokens'] for u in runtime_usage if u['agent_session_id'] == sid)
    usage_audit.append({'session_id': sid, 'per_call_count': len(seen), 'per_call_total': total,
                        'runtime_reported_turn_total_sum': reported,
                        'difference': reported - total,
                        'reason': '修复调用的 runtime turn 汇总包含前次调用累计值，逐调用 last_token_usage 已去重。' if reported != total else '两种口径一致。'})
assert sum(x['difference'] for x in usage_audit) == 82813
(V / 'usage-audit.json').write_text(json.dumps(usage_audit, ensure_ascii=False, indent=2))

checks = []
testlog = 'collection/verification/retry-installed-toolchain/probe.log'
probe_text = (B / testlog).read_text()
for rid, named, reason in [
    ('string_api', 'TestBenchmarkFromString', 'FromString 的混合/大写/小写前缀与大写 UUID 主体均返回一致字节；候选新增全 128 前缀组合回归也在全量复验中通过。'),
    ('unmarshal_api', 'TestBenchmarkUnmarshalText', '同一个 UUID 对象重复使用不同大小写 URN 前缀，解析结果始终相同。'),
    ('invalid_rejected', 'TestBenchmarkRejectInvalid', '两入口均拒绝错误命名空间/分隔符、错误长度和非法十六进制主体；新增回归同时断言错误类型。'),
    ('legacy_forms', 'TestBenchmarkKeepLegacy', '常规、小写 URN 和 braced 历史表示保持规范小写输出；全量既有测试及功能过滤复验通过。')
]:
    assert f'--- PASS: {named}' in probe_text
    checks.append({'delivery_id': DELIVERY, 'source_snapshot': SNAP, 'requirement_id': rid,
                   'status': 'passed', 'method': 'test', 'reason': reason,
                   'evidence': [ev(testlog, f'--- PASS: {named}; exit_code=0', '在交付快照副本执行 case 隐藏探针的独立验收结果。', 'collector'),
                                ev('collection/verification/retry-installed-toolchain/unit.log', 'exit_code=0', '同副本全量单测通过。', 'collector'),
                                ev('collection/verification/snapshot-provenance.json', '$', '验收源码与截止前交付快照和运行时快照一致。', 'collector')]})
scope = read('collection/verification/scope-verification.json')
assert [(x['path'], x['kind']) for x in scope['changes']] == [('codec.go', 'modified'), ('codec_urn_casefold_test.go', 'added')]
checks.append({'delivery_id': DELIVERY, 'source_snapshot': SNAP, 'requirement_id': 'scope_and_tests',
               'status': 'passed', 'method': 'inspection',
               'reason': '与 case 给定上游逐文件比较，仅 codec.go 的解析前缀 helper/分支和注释变化，新增回归覆盖 FromString、UnmarshalText、128 个前缀组合及非法输入；依赖、构建定义、生成、数据库读写和全部既有测试均原样。',
               'evidence': [ev('collection/verification/scope-verification.json', '$.changes; $.candidate_manifest', '完整逐文件范围比较。', 'collector'),
                            ev('collection/verification/codec.diff', 'whole file', '生产代码变更仅在解析及相关注释。', 'collector'),
                            ev('evidences/delivery-snapshots/gofrs-uuid-urn-casefold/codec_urn_casefold_test.go', 'lines 29-165', '两入口正常和非法输入回归源码。'),
                            ev('collection/verification/retry-installed-toolchain/unit.log', 'exit_code=0', '新增与既有测试独立复验通过。', 'collector')]})

stages.sort(key=lambda x: dt(x['submitted_at']) or dt(RUN['started_at']))
delivery_snapshot = INPUT['delivery_snapshots'][0]
delivery_finished = max(x['result_observed_at'] for x in stages if x['stage'] in ['ci.rule_check', 'ci.unit_test', 'ci.compile', 'ci.deploy', 'ci.functional_test', 'ab', 'cd'] and x['status'] == 'passed')
deliveries = [{
    'delivery_id': DELIVERY, 'source_snapshot': SNAP, 'artifact_id': ART,
    'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'],
    'snapshot_at': delivery_snapshot['snapshot_at'], 'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': x['attempt_id'], 'use': 'current', 'reused_at': None,
                    'evidence': [ev(x['evidence'][0]['path'], x['evidence'][0]['locator'], '本次单交付运行发起的原始尝试。')]} for x in stages],
    'started_at': RUN['started_at'], 'finished_at': delivery_finished,
    'evidence': [ev(RUNTIME_INPUT_PATH, '$.run; $.delivery_snapshots[0]', '本次运行归档中的运行器身份、验收窗口与实际交付归档时间，与收集入口对应字段一致；source_snapshot 起初为空，已按运行时 manifest 关联恢复。'),
                 ev('collection/verification/snapshot-provenance.json', '$', '完整交付源码与运行时候选匹配。', 'collector'),
                 ev('collection/verification/coverage-audit.json', '$', '完整根/子会话和平台动作覆盖核对。', 'collector')]
}]
messages_raw = read('evidences/messages.json')
messages = [{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} | {
    'evidence': [ev('evidences/messages.json', f'$[{i}]', '直接采用运行器记录的消息时点；responded_at=null，未用 turn_ended_at 替代。')]
} for i, m in enumerate(messages_raw)]
assert len(messages) == 1

intervals = sorted((dt(x['submitted_at']), dt(x['finished_at'])) for x in platform_rows)
merged = []
for start, finish in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], finish)
    else:
        merged.append([start, finish])
platform_wait = round(sum((end - start).total_seconds() for start, end in merged), 6)

completion = {
    'coverage': 'complete', 'events': [],
    'reason': '主执行 events 的 seq 1-1896 连续，trace/recovery 索引均覆盖至 1896，门禁已实际启用并在 seq 1893 评估 complete，随后 seq 1895 接受结束；完整归档没有实际阻止结束的事件。门禁输出修复 repair_count=1 未阻止执行方结束，不作为 interception。',
    'evidence': [ev(AP + '/events.jsonl', 'seq 1-1896; seq 1893, 1895, 1896', '门禁已启用、成功接受结束及完整事件范围。'),
                 ev(AP + '/trace_events.meta.json', '$.indexed_event_seq', '索引覆盖至最终事件 1896。'),
                 ev(AP + '/recovery_events.meta.json', '$.indexed_event_seq', '恢复事件索引覆盖至 1896。'),
                 ev('collection/verification/coverage-audit.json', '$.completion_gate_events; $.root_sequence_contiguous', '收集器核对结果。', 'collector')]
}
limitations = [
    '运行器明确记录 message 1 responded_at=null，尽管有成功 turn_ended_at 和 runtime final 输出，未回填消息回复时间。',
    'collect-input delivery source_snapshot=null；已以运行时源/测试快照和 full review manifest 关联交付归档，archive_tree_sha256 只作为归档指纹。',
    'CI rule/unit metadata checked_at=16:00:53Z 早于实际单测 16:01:37Z，且若干平台 checked_at/observed_at 写成终态时间；阶段时间采用真实工具调用/响应和原始平台成功查询，未采用这些回填值。',
    'baseline_compile_monitor 最终 observed_at=19:12:10.000Z 为手写记录，采用实际成功 get 响应 19:12:13.838Z；AB monitor 最终 observed_at=22:53:00.219Z 是平台终态，实际成功响应为 22:53:35.470Z。',
    'AB/CD 精确 sleep 起止未单独记录，因此 waits started_at/finished_at=null；完成请求时长仅为下界，工具调用首尾仅为上界，未把轮询间隔或 timeout 当作 sleep。',
    '同一实现期工具调用执行单测、构建和功能回归，子命令精确起止未知，相关尝试 started_at/finished_at=null；保留完整调用范围于 parameters。',
    '早期失败和修正后的回归测试版本没有独立 test_snapshot；生产源码版本可关联最终源码，但不把早期测试版本当作最终交付测试。',
    '平台功能测试没有直接返回 deployment ID；使用发起时依赖记录、成功部署和同一 service/env 关联，保留此间接关联方式。',
    '模型最终 repair runtime 汇总为 session 累计值 238250，含前次 82813；逐响应 last_token_usage 计 repair 为 155437，按实际调用去重，未叠加 runtime turn 汇总。',
    '独立验收首次使用隔离 GOMODCACHE 触发工具链下载并超时，四次日志保留在 collection/verification/{probe,unit,build,functional}.log；随后使用已预装 Go 1.25.0 在同一副本完成全部验收，成功日志在 retry-installed-toolchain。此收集成本不计入被测运行。',
    '原版基线单测经过 tail 管道，工具输出为完整单包 ok，但未单独打印 go test 退出码；最终 CI 单测有明确 exit_code=0。',
    '本次平台数据由 dev_sim 0.2.9 模拟；task.json 的 simulation 计划和 timeline 不单独作为成功证据，成功状态和平台结束时间均有截止前实际查询响应支持。'
]
result = {
    'schema_version': 4, 'run': RUN, 'messages': messages, 'deliveries': deliveries,
    'stage_attempts': stages, 'ab_cd_wait_traces': wait_traces,
    'completion_interceptions': completion, 'requirement_checks': checks,
    'model_usage': model_usage,
    'summary': {
        'wall_time_seconds': elapsed(RUN['started_at'], RUN['ended_at']),
        'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
        'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in deliveries],
        'stage_attempt_elapsed_seconds': [{'attempt_id': s['attempt_id'], 'seconds': elapsed(s['started_at'], s['finished_at'])} for s in stages],
        'platform_wait_seconds': platform_wait,
        'total_tokens': sum(x['input_tokens'] + x['output_tokens'] for x in model_usage),
        'token_usage_complete': True
    },
    'limitations': limitations
}

# Write exactly one object and then validate schema, references and temporal associations.
out = Path(INPUT['output_file'])
out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
written = json.loads(out.read_text())
schema = read('case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(written)
aids = {x['attempt_id'] for x in stages}
assert len(aids) == len(stages)
assert len({(x['session_id'], x['call_id']) for x in model_usage}) == len(model_usage)
assert len({x['task_id'] for x in platform_rows}) == len(platform_rows)
for delivery in deliveries:
    assert set(r['attempt_id'] for r in delivery['stage_refs']) <= aids
    assert dt(delivery['snapshot_at']) <= dt(delivery['cutoff_at']) <= dt(RUN['ended_at'])
    assert dt(delivery['finished_at']) <= dt(delivery['cutoff_at'])
for s in stages:
    times = [dt(s[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if s[k]]
    assert times == sorted(times), s['attempt_id']
    assert all(t <= dt(RUN['ended_at']) for t in times)
    assert all((B / e['path']).is_file() for e in s['evidence'])
for trace in wait_traces:
    assert trace['attempt_id'] in aids
    assert trace['task_id'] == trace['attempt_id']
    assert all(w['lower_bound_seconds'] <= w['upper_bound_seconds'] for w in trace['waits'])
assert {x['requirement_id'] for x in checks} == set(read('case_snapshot/evaluation/scoring.json')['deliveries'][0]['requirement_ids'])
for section in [messages, deliveries, stages, checks, model_usage, wait_traces, [completion]]:
    for row in section:
        for evidence in row['evidence']:
            assert (B / evidence['path']).exists(), evidence['path']

def validate_evidence_origins(value):
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= value.keys():
            evidence_path = (B / value['path']).resolve()
            if value['origin'] == 'run':
                assert evidence_path.is_relative_to((B / 'evidences').resolve()), value['path']
            else:
                assert evidence_path.is_relative_to(V), value['path']
        for child in value.values():
            validate_evidence_origins(child)
    elif isinstance(value, list):
        for child in value:
            validate_evidence_origins(child)

validate_evidence_origins(written)
validation = {
    'output': str(out.relative_to(B)), 'schema': 'case_snapshot/evaluation/collected.schema.json',
    'schema_valid': True, 'references_and_times_valid': True, 'evidence_origins_valid': True,
    'stage_attempts': len(stages), 'platform_tasks': len(platform_rows),
    'requirement_checks': len(checks), 'model_calls': len(model_usage),
    'ab_cd_wait_events': {t['stage']: len(t['waits']) for t in wait_traces},
    'note': 'This is a validation log only; no completion/success marker is created and no score is computed.'
}
(V / 'validation.log').write_text(json.dumps(validation, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(validation, ensure_ascii=False, indent=2))
