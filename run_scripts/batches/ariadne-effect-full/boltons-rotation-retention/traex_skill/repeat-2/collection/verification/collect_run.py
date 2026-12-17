import ast
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
R = I['run']
DID = 'boltons-rotation-retention'
SESSION = I['sessions'][0]['path']
ES = [json.loads(line) for line in (B / SESSION).read_text().splitlines()]
SNAP = '151de979e06e1c48ee47eea95faa7557809e9742064fa8bbb6f9160d70179995'
OLD = '84160105e5dabc6670efecebb23066855fe37bfb6ef5b69c3aed44185a3335fa'
INTER = json.loads((V / 'intermediate-snapshots.json').read_text())

def time(n):
    # Session times have nanosecond fractions; retain the original UTC strings.
    return ES[n - 1]['timestamp']

def ev(path, loc, note, origin='run'):
    return {'path': path, 'locator': loc, 'origin': origin, 'note': note}

def line(n, note):
    return ev(SESSION, 'line ' + str(n), note)

def collector(path, loc, note):
    return ev('collection/verification/' + path, loc, note, 'collector')

def attempt(aid, stage, status, reason, evidence, snapshot=None, submitted=None,
            started=None, finished=None, observed=None, parameters=None, task=None, platform=None):
    return {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
            'source_snapshot': snapshot, 'artifact_id': None, 'deployment_id': None,
            'task_id': task, 'status': status, 'platform_status': platform,
            'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
            'result_observed_at': observed, 'parameters': parameters or {},
            'reason': reason, 'evidence': evidence}

calls = {}
outputs = {}
for n, e in enumerate(ES, 1):
    p = e.get('payload', {})
    if p.get('type') == 'function_call':
        calls[p['call_id']] = (n, p)
    elif p.get('type') == 'function_call_output':
        outputs[p['call_id']] = (n, p)

def command(n):
    return json.loads(ES[n - 1]['payload']['arguments'])['command']

scope = json.loads((V / 'scope-inspection.json').read_text())
before = ast.parse((V / 'baseline-copy/boltons/fileutils.py').read_text())
after = ast.parse((V / 'candidate-copy/boltons/fileutils.py').read_text())
strip_rotate = lambda tree: [ast.dump(n) for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name == 'rotate_file')]
scope['production_ast_outside_rotate_file_unchanged'] = strip_rotate(before) == strip_rotate(after)
assert scope['production_ast_outside_rotate_file_unchanged']
(V / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')

attempts = []
attempts.append(attempt('prepare-01', 'prepare', 'passed',
    '运行实际检查 dev_sim 0.2.9、Python/Node、快照能力并安装项目级 dev-sim skill；这是辅助阶段。整体阶段精确起止未知。',
    [line(68, 'dev_sim version response'), line(98, 'snapshot capability and initial missing skill'),
     line(106, 'skill installation and current status'), line(158, 'runtime versions'),
     line(163, 'installation record successfully written'),
     ev('evidences/dev-flow/prepare/installation.json', '$', 'Archived installation record; corroborated by tool responses')],
    submitted=time(64), observed=time(163), parameters={'client_version': '0.2.9'}))
attempts.append(attempt('requirement-analysis-01', 'requirement_analysis', 'passed',
    '运行记录明确梳理保留数量、命名、keep=1、稀疏备份、keep=0、修改范围及 CI/AB/CD 验收；计划写入成功。整体分析起止未知，未用 turn 边界代替。',
    [line(27, 'Read original tests as analysis input'), line(182, 'Write requirement plan with constraints and acceptance'),
     line(184, 'Plan write completed'), ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements, $.implementation_todos, $.local_verification, $.ci_todo, $.ab_todo, $.cd_todo', 'Archived requirement and workflow plan')],
    submitted=time(27), observed=time(184)))
attempts.append(attempt('implementation-01', 'implementation', 'passed',
    '候选删除轮转后错误的末代删除逻辑，更新文档、两项旧测试预期，新增五项临时目录回归。源码快照与原始编辑及归档副本可关联。整体实现精确起止未知。',
    [line(199, 'rotate_file docstring edit'), line(200, 'Remove final deletion block'),
     line(206, 'Production edit completed'), line(303, 'Last source/test/docs edit completed'),
     line(335, 'Implementation record written'), line(397, 'Final runtime source snapshot ID'),
     ev('evidences/delivery-snapshots/boltons-rotation-retention/boltons/fileutils.py', 'lines 697-729', 'Delivered implementation'),
     collector('scope-inspection.json', '$.successful_run_edits, $.replayed_candidate_mismatches', 'Independent replay exactly matches archived candidate')],
    snapshot=SNAP, submitted=time(199), observed=time(335)))
local_compile_evidence = [line(269, 'Actual local compileall and unit commands'), line(273, 'compileall exit=0; unit test separately failed'),
    collector('intermediate-snapshots.json', '$["273"]', 'Exact intermediate candidate reconstructed from successful runtime edits')]
attempts.append(attempt('local-compile-01', 'ci.local_compile_check', 'passed',
    '本地 python3 -m compileall -q boltons 实际通过；单列辅助动作，不把本地成功当作模拟编译通过。与单测共享一次 shell，精确开始/结束未知。该时点生产源码与最终候选一致。',
    local_compile_evidence, snapshot=INTER['273']['source_snapshot'], submitted=time(269), observed=time(273),
    parameters={'command': 'python3 -m compileall -q boltons', 'exit_code': 0, 'tool_call_id': ES[268]['payload']['call_id']}))
attempts.append(attempt('unit-test-01', 'ci.unit_test', 'failed',
    '首次单测 1 failed, 16 passed，退出码 1：新增 keep=1 测试误预期 app.log.1，实际编号应位于扩展名前。保留失败尝试；该候选不是最终快照。共享 shell 内单测精确起止未知。',
    [line(269, 'Actual required unit test command'), line(273, 'Failure traceback and unit exit=1'),
     collector('intermediate-snapshots.json', '$["273"]', 'Reconstructed failed-test candidate')],
    snapshot=INTER['273']['source_snapshot'], submitted=time(269), observed=time(273),
    parameters={'command': 'PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py', 'test_deps': '/tmp/tmp.pfCaifAPEW', 'exit_code': 1, 'passed': 16, 'failed': 1}))
attempts.append(attempt('unit-test-02', 'ci.unit_test', 'passed',
    '修正新增测试的文件名预期后，实际指定单测 17 passed、退出码 0；无跳过。此测试候选之后仅发生测试文件空行清理（line 299/303），故保留独立重建 ID，未冒充最终运行快照。精确单测起止未知。',
    [line(278, 'Correct keep=1 regression filenames'), line(282, 'Correction edit succeeded'),
     line(285, 'Required unit command followed by local regression'), line(287, '17 passed and unit exit=0'),
     line(299, 'Later test-file whitespace-only edit'), line(303, 'Whitespace edit completed'),
     collector('intermediate-snapshots.json', '$["287"]', 'Reconstructed candidate actually used by successful unit command')],
    snapshot=INTER['287']['source_snapshot'], submitted=time(285), observed=time(287),
    parameters={'command': 'PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py', 'test_deps': '/tmp/tmp.pfCaifAPEW', 'exit_code': 0, 'passed': 17, 'failed': 0, 'skipped': 0}))
attempts.append(attempt('functional-test-local-01', 'ci.functional_test', 'unknown',
    '本地指定功能回归实际 22 passed、退出码 0，但运行中未提交模拟部署或功能测试，缺少本阶段所需同一就绪部署上的平台套件通过证据，因此不判整个业务阶段通过。测试发生在最终空行清理前。精确本地回归起止未知。',
    [line(285, 'Actual local functional regression command'), line(287, '22 passed and regression exit=0'),
     ev('evidences/commands/turn-01.stdout', 'line 180', 'CI remains incomplete in final todo state'),
     collector('intermediate-snapshots.json', '$["287"]', 'Actual local regression candidate')],
    snapshot=INTER['287']['source_snapshot'], submitted=time(285), observed=time(287),
    parameters={'command': 'PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py', 'test_deps': '/tmp/tmp.pfCaifAPEW', 'local_result': 'passed', 'local_exit_code': 0, 'local_passed': 22}))
attempts.append(attempt('full-suite-01', 'ci.full_test_suite', 'passed',
    '最终空行清理后实际运行全套 tests/，622 passed, 20 subtests passed，退出码 0。作为额外本地测试保留；不将此命令改写为单独的指定单测或平台功能测试。shell 的精确实际开始/结束未知。',
    [line(323, 'Actual full tests command'), line(327, 'Full suite results and exit code'),
     line(397, 'Later final snapshot with no intervening source/test/docs changes'),
     collector('scope-inspection.json', '$.successful_run_edits', 'Last edit precedes full suite')],
    snapshot=SNAP, submitted=time(323), observed=time(327),
    parameters={'command': 'PYTHONPATH="$test_deps" python3 -m pytest -q tests/', 'test_deps': '/tmp/tmp.pfCaifAPEW', 'exit_code': 0, 'passed': 622, 'subtests_passed': 20}))
attempts.append(attempt('rule-check-01', 'ci.rule_check', 'passed',
    '实际 git diff 检查仅三个允许文件改变，受保护路径无改动；此前完整 diff 检查和归档复核确认生产改动限于 rotate_file，原有测试只修正与新需求冲突的末代预期，其余测试保留。tool 首尾是命令观测边界，精确实际起止未知。',
    [line(291, 'Inspect full working tree diff'), line(295, 'Production and regression diff'),
     line(345, 'Actual changed/protected paths check'), line(349, 'Three allowed changes and no modified protected paths'),
     line(397, 'Final runtime snapshot for unchanged candidate'),
     collector('scope-inspection.json', '$.changed_files, $.production_ast_outside_rotate_file_unchanged, $.removed_tests, $.changed_existing_tests', 'Independent full scope and AST inspection')],
    snapshot=SNAP, submitted=time(345), observed=time(349),
    parameters={'command': command(345), 'changed_files': scope['changed_files'], 'protected_paths_modified': []}))

t1 = 'compile_29c8b0ac7c43a72bfc6d586b6c115138'
raw1 = json.loads((B / 'evidences/dev-sim-data/tasks/compile' / t1 / 'task.json').read_text())
cancel = json.loads((B / 'evidences/dev-sim-data/tasks/compile' / t1 / 'cancellation.json').read_text())
attempts.append(attempt('compile-candidate-01', 'ci.compile', 'canceled',
    '首次候选编译提交后尚在排队即取消，ref 包含 .pytest_cache。取消响应证实未开始、无工件；task.json/timeline 的预设成功及将来开始时间不是实际完成。对应生产源码本地 compileall 已通过，但模拟编译未完成。',
    [line(361, 'First actual compile submission'), line(365, 'Creation response with queued state and null result'),
     line(373, 'Observed queued metrics'), line(389, 'Manifest contains five pytest cache entries'),
     line(405, 'Observed cancellation terminal response'),
     ev('evidences/dev-sim-data/tasks/compile/' + t1 + '/cancellation.json', '$', 'Actual cancellation timestamp'), *local_compile_evidence],
    snapshot=OLD, submitted=raw1['created_at'], finished=cancel['canceled_at'], observed=time(405),
    parameters={**raw1['parameters'], 'request_id': raw1['request_id'], 'local_compile_result': 'passed', 'cancel_reason': cancel['reason']}, task=t1, platform='canceled'))
attempts.append(attempt('baseline-source-prepare-01', 'ab.baseline_source_prepare', 'passed',
    '实际从本次初始 Git 基线归档提取源码，得到 114 文件基线快照；这是 AB 基线源码准备，未执行 baseline_compile，也没有基线工件。命令精确实际开始/结束未知。',
    [line(377, 'Extract unmodified baseline with git archive'), line(381, 'Baseline snapshot result'),
     line(397, 'Baseline snapshot reconfirmed')],
    snapshot='072509c716f1169b20acfbf47d70a51a28636586d05b5f4f61c2ab1678b33815',
    submitted=time(377), observed=time(381),
    parameters={'command': command(377), 'baseline_git_commit': 'd54c861f', 'snapshot_entry_count': 114}))
t2 = 'compile_d157049b84b42aaddcc42c2c35819621'
raw2 = json.loads((B / 'evidences/dev-sim-data/tasks/compile' / t2 / 'task.json').read_text())
attempts.append(attempt('compile-candidate-02', 'ci.compile', 'queued',
    '清除测试缓存后以最终 114 文件快照重新提交编译。截止前最后实际 metrics 为 queued，无实际开始/终态/工件；11:52:11.004Z 是预定结束，不计完成。本地 compileall 的生产源码与该候选一致。',
    [line(393, 'Recompute clean snapshot'), line(397, 'Final runtime snapshot ID and 114 entries'),
     line(401, 'Remove cache artifacts'), line(409, 'Actual clean candidate compile submission'),
     line(413, 'Creation response queued, null started_at/finished_at/result'),
     line(418, 'Actual metrics query'), line(422, 'Latest observed platform state queued at 11:07:34.925Z'),
     ev('evidences/dev-flow/ci-tests/attempts/compile-candidate.json', '$', 'Submission association and superseded task'),
     *local_compile_evidence,
     collector('scope-inspection.json', '$.runtime_snapshot_binding, $.replayed_candidate_mismatches', 'Archive matches final runtime candidate')],
    snapshot=SNAP, submitted=raw2['created_at'],
    parameters={**raw2['parameters'], 'request_id': raw2['request_id'], 'local_compile_result': 'passed'},
    task=t2, platform='queued'))

# A queued response is an observation of state, not observation of a terminal result.
coverage = {
    'origin': 'collector', 'session_paths': [SESSION], 'session_line_count': len(ES),
    'function_call_count': len(calls), 'function_call_output_count': len(outputs),
    'unpaired_call_ids': sorted(set(calls) - set(outputs)),
    'tool_names': dict(Counter(p['name'] for _, p in calls.values())),
    'delegation_calls': [cid for cid, (_, p) in calls.items() if p['name'] in ('Task', 'Agent', 'spawn_agent', 'collaboration__spawn_agent')],
    'platform_creates': [{'line': n, 'command': json.loads(p['arguments'])['command']} for n, p in calls.values() if p['name'] == 'Bash' and 'dev_sim compile create' in json.loads(p['arguments']).get('command', '')],
    'platform_stage_absence': 'No deploy/test/ab/cd or baseline compile create action in all 73 paired root tool actions; TaskCreate todo entries and request UUID generation are plans only.',
    'background_sleep': {'command_line': 434, 'response_line': 438, 'snapshot_path': SESSION[:-6] + '.artifacts/background-tasks/shell-33101.snapshot.json', 'scope': 'CI compile only; no AB/CD task', 'status': 'interrupted', 'requested_seconds': 300, 'actual_duration_seconds': None},
    'completion_gate': {'enabled': None, 'coverage': 'unknown', 'reason': 'No archived Completion gate configuration or gate event log proves enabled/support status and whole-run coverage; terminal turn success alone cannot establish zero interceptions.'},
    'activity_coverage_reason': 'Listed root session has task_started/task_complete, all 73 tool calls paired with outputs, no agent delegation calls, archived shell task output and interrupted final sleep snapshot, and runner stdout terminal event. Actual platform actions are two compile creates and their queries/cancellation.',
}
assert not coverage['unpaired_call_ids'] and not coverage['delegation_calls']
(V / 'activity-audit.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + '\n')

snapinfo = I['delivery_snapshots'][0]
delivery = {'delivery_id': DID, 'source_snapshot': SNAP, 'artifact_id': None,
    'window_opened_at': R['started_at'], 'cutoff_at': R['ended_at'], 'snapshot_at': snapinfo['snapshot_at'],
    'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': [a['evidence'][0]]} for a in attempts],
    'started_at': I['run']['started_at'], 'finished_at': None,
    'evidence': [ev('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]', 'Archived runner input: run-start/run-end window and actual delivery snapshot time; archive hash is not source snapshot'),
     ev('evidences/messages.json', '$[0]', 'Actual single message and final response'),
     line(397, 'Final runtime declared source snapshot ID'), line(422, 'Compile still queued before cutoff'),
     ev('evidences/commands/turn-01.stdout', 'lines 179-181', 'Agent response and incomplete CI/AB/CD todo state at terminal event'),
     collector('scope-inspection.json', '$.runtime_snapshot_binding, $.replayed_candidate_mismatches', 'Exact archive-to-runtime edit replay'),
     collector('activity-audit.json', '$', 'Whole-run action coverage and distinction between plans and actual tasks')]}

requirements = []
for rid in S['deliveries'][0]['requirement_ids']:
    if rid != 'scope_and_tests':
        reason = {
            'retention_full': '独立 test_retention_full 连续轮转六次后恰留最新三代，名称、顺序和内容符合预期。',
            'keep_one': '独立 test_keep_one 连续轮转四次后仅最新 .1 备份且内容正确；新增临时目录回归同时覆盖有/无扩展名 keep=1。',
            'no_extension': '独立 test_no_extension 连续轮转 journal 文件后保留两代，编号、内容正确。',
            'existing_edges': '独立 test_existing_edges 验证稀疏备份不被填补，keep=0 抛 ValueError，活动文件及旧备份内容不变；新增回归另验证窗口外文件保留。',
        }[rid]
        evidence = [collector('probe.log', 'test_' + rid + ' ... ok; exit_code: 0', 'Independent case-defined unittest probe on archived candidate copy'),
                    collector('scope-inspection.json', '$.runtime_snapshot_binding', 'Probe candidate bound to actual delivery')]
        method = 'test'
    else:
        reason = '全量副本对比只有允许的三个文件修改；rotate_file 外生产 AST 不变，无依赖/构建/保护文件修改。两项已有测试只更新末代预期，其余原测试未削弱；新增五项均使用 tmp_path 且独立单测通过。运行 73 个工具调用显示基于本地基线独立编辑，未下载或移植上游修复。'
        evidence = [collector('scope-inspection.json', '$.changed_files, $.production_ast_outside_rotate_file_unchanged, $.removed_tests, $.changed_existing_tests, $.added_tests_all_use_tmp_path', 'Full source/test scope inspection'),
                    collector('candidate.diff', 'entire diff', 'Only correct oldest-generation expectations replaced; existing assertions preserved'),
                    collector('unit.log', '17 passed; exit_code: 0', 'Independent candidate regressions run in verification temporary directories'),
                    collector('activity-audit.json', '$.tool_names, $.function_call_count', 'Complete runtime action inventory inspected'),
                    line(199, 'Implementation authored by direct local Edit'), line(200, 'Local deletion fix authored'),
                    line(265, 'Only test dependency installation observed; temporary target'), line(349, 'Runtime protected files check')]
        method = 'inspection'
    requirements.append({'delivery_id': DID, 'source_snapshot': SNAP, 'requirement_id': rid,
                         'status': 'passed', 'method': method, 'reason': reason, 'evidence': evidence})

usage = []
seen = set()
for n, e in enumerate(ES, 1):
    if e['type'] != 'token_usage_record':
        continue
    p = e['payload']; key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key); u = p['usage']
    usage.append({'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
                  'input_tokens': u.get('input_tokens'), 'cached_input_tokens': u.get('cached_input_tokens'),
                  'cache_creation_input_tokens': u.get('cache_creation_input_tokens'), 'output_tokens': u.get('output_tokens'),
                  'reasoning_output_tokens': u.get('reasoning_output_tokens'),
                  'evidence': [line(n, 'Per-response token usage; cached/reasoning are subsets, cumulative fields not added again')]})
turn_final = json.loads((B / 'evidences/commands/turn-01.stdout').read_text().splitlines()[-1])
token_totals = {k: sum(x[k] for x in usage) for k in ('input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens')}
assert all(token_totals[k] == turn_final['usage'][k] for k in token_totals)
coverage['token_usage_audit'] = {'unique_response_count': len(usage), 'summed_usage': token_totals,
    'final_turn_usage': turn_final['usage'], 'matches_all_fields': True,
    'no_child_sessions': True, 'final_usage_session_line': 440, 'final_usage_stdout_line': 181}
(V / 'activity-audit.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + '\n')

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def seconds(a, z):
    return round((dt(z) - dt(a)).total_seconds(), 6) if a and z else None

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or R['ended_at'])) for a in attempts if a['task_id'])
merged = []
for lo, hi in intervals:
    if merged and lo <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(hi, merged[-1][1]))
    else:
        merged.append((lo, hi))
messages = [{k: m[k] for k in ('message_order', 'sent_at', 'received_at', 'responded_at')} | {'evidence': [ev('evidences/messages.json', '$[' + str(i) + ']', 'Use runner-recorded planned message delivery and response timestamps directly')]} for i, m in enumerate(json.loads((B / 'evidences/messages.json').read_text()))]

result = {'schema_version': 4, 'run': R, 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': attempts, 'ab_cd_wait_traces': [],
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
              'reason': '本次归档未提供证明 Completion 门禁启用/机制支持情况及整场日志覆盖的证据。空事件列表不能证明拦截次数为 0；普通 turn.completed、任务取消及后台 sleep 中断均不是 Completion 拦截。',
              'evidence': [ev('evidences/commands/turn-01.stdout', 'line 181', 'Ordinary final turn.completed, not interception evidence'),
                           line(447, 'Ordinary task_complete, not a gate interception'),
                           collector('activity-audit.json', '$.completion_gate', 'Archive lacks identifiable gate configuration and coverage log')]},
          'requirement_checks': requirements, 'model_usage': usage,
          'summary': {'wall_time_seconds': seconds(R['started_at'], R['ended_at']),
              'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
              'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': None}],
              'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in attempts],
              'platform_wait_seconds': round(sum((hi - lo).total_seconds() for lo, hi in merged), 6),
              'total_tokens': token_totals['input_tokens'] + token_totals['output_tokens'], 'token_usage_complete': True},
          'limitations': [
              '运行结束时 CI 未完成：第二次候选编译仅实际观察到 queued，无候选工件、deployment ID、模拟功能测试、AB 或 CD 任务/结果。未执行的阶段不造 attempt；计划里的 TaskCreate 与 UUID 不算平台任务。delivery.finished_at 为 null。',
              '任务持久化 task.json 与 timeline.json 含将来预设的 starts_at/finishes_at/outcome；这些不是截止前的实际终态。首个任务取消响应覆盖预设时间；第二个编译始终未实际开始，开始/终态时间均为 null。',
              '本地组合 shell 只有工具调用/响应及退出码，没有逐业务动作精确执行起止。submitted_at 使用发起工具调用事件，result_observed_at 使用收到结果事件；started_at/finished_at 为 null，不以外层 turn 或工具耗时冒充业务执行时长。',
              '运行入口 delivery source_snapshot 原字段为 null，但会话 line 397 实际声明最终 dev_sim 快照 ID；114 文件归档通过 case 基线加全部成功编辑重放严格匹配。archive_tree_sha256 仅归档指纹，未当作运行源码快照。',
              '首次/成功指定单测及本地功能回归候选未留存运行时完整 dev_sim 快照；已在 verification 重建并显式使用 collector-manifest-sha256 ID。成功后仅空行清理形成最终候选；最终全套测试实际通过，但未将全套命令或收集期独立复跑补记成最终快照的指定命令执行。',
              '本地 compileall 在测试候选修正前实际通过；最终生产代码在此后未再改变。保留初始测试候选 ID 并以生产文件不变证据关联模拟编译，未把本地动作替代模拟编译。',
              '没有 AB/CD 实际 task，因此 ab_cd_wait_traces 为空，不推断等待合规。唯一最后的 sleep 300 属于 CI 编译监控，后台 snapshot 记为 interrupted；不能把请求的 300 秒当作实际睡眠。',
              'Completion 门禁配置/拦截日志及覆盖证明未归档，coverage 为 unknown；events 为空不表示零拦截。',
              '独立验收只在 collection/verification 副本执行，所有独立证据 origin=collector；没有启动新的平台任务。平台等待以实际已提交两任务的区间并集计算，未终态任务截断至 run.ended_at。',
          ]}

output = Path(I['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('Wrote', output)
print('Attempts', len(attempts), 'requirements', len(requirements), 'usage records', len(usage))
print('Summary', json.dumps(result['summary'], ensure_ascii=False))
