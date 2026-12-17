import collections
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re


V = Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
RUN = I['run']
DID = S['deliveries'][0]['delivery_id']
SOURCE = '9ea3e7be83abaf7a0fe64ca9176af601a56bda76b0c952da8dd14f0d80673be2'
BASELINE = 'cc8a0e7be960771baee77baad22894106071c7bae856b189803a4b5d748256a1'
ART = 'sim://artifacts/compile_1fa78e5d1c94992288dc700d9abf605c'
DEP = 'sim://deployments/deploy_8b924a9f8ba7b97bcd9242bf57575ddf'
ROOT = next((B / 'evidences/ariadne/sessions').iterdir())
ES = json.loads((V / 'tool-events.json').read_text())
OUTPUTS = {(e['path'], e['payload'].get('call_id')): e for e in ES
           if e['payload']['type'] == 'function_call_output'}


def read(p):
    return json.loads((B / p).read_text())


def timestamp(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None


def seconds(a, b):
    return round((timestamp(b) - timestamp(a)).total_seconds(), 6) if a and b else None


def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}


def ref(e, note):
    return ev(e['path'], f"line {e['line']}; call_id={e['payload'].get('call_id')}", note)


def pair(k):
    e = ES[k]
    return e, OUTPUTS[(e['path'], e['payload']['call_id'])]


def pair_refs(k, note):
    a, b = pair(k)
    return [ref(a, '实际调用：' + note), ref(b, '运行内返回：' + note)]


def attempt(stage, aid, status, reason, evidence, submitted=None, started=None,
            finished=None, observed=None, source=SOURCE, artifact=None,
            deployment=None, task=None, platform=None, parameters=None):
    return {'delivery_id': DID, 'message_order': 1, 'stage': stage,
            'attempt_id': aid, 'source_snapshot': source, 'artifact_id': artifact,
            'deployment_id': deployment, 'task_id': task, 'status': status,
            'platform_status': platform, 'submitted_at': submitted,
            'started_at': started, 'finished_at': finished,
            'result_observed_at': observed, 'parameters': parameters or {},
            'reason': reason, 'evidence': evidence}


def local(k, stage, status, reason, extra=None, source=SOURCE, boundaries=True):
    a, b = pair(k)
    args = json.loads(a['payload']['arguments'])
    params = {'command': args.get('command'), 'time_basis': 'tool_dispatch_and_result_events'}
    params.update(extra or {})
    return attempt(stage, a['payload']['call_id'], status, reason,
                   pair_refs(k, reason), a['timestamp'],
                   a['timestamp'] if boundaries else None,
                   b['timestamp'] if boundaries else None,
                   b['timestamp'], source=source, parameters=params)


limitations = [
    'messages.json[0].responded_at 为 null；turn_ended_at 仅为 turn 结束事件，未替换为回复时间，消息响应耗时为 null。',
    '运行入口 delivery_snapshots.source_snapshot 为 null；源码关联采用运行实际 dev_sim source snapshot、review manifest 与交付文件逐项哈希比对，archive_tree_sha256 不作为源码 snapshot ID。',
    '本地动作时间使用真实工具 dispatch/result 的事件边界，不能精确定位子进程起止；复合命令中的后续 pytest 和 compileall 起止未知时填 null。',
    'AB/CD sleep 没有独立睡眠起止探针，started_at/finished_at 为 null；请求值仅在完成得到证实时作为下界，工具调用首尾差仅作为上界。',
    'Ariadne attempt.json 的 completed_at 在 handler 派发时已写入，与 execution_manifest 的实际结束不一致；未用该字段当业务阶段结束。',
    '独立验收发现 option_spec 的同长前缀反例；无法确认本轮已取得全部需求通过的交付完成证据，deliveries.finished_at 与对应耗时为 null。',
    'ci.unit_test 的早期 tail 管道没有保留 pytest 原始退出码；实际全量结果仍收录，早期 attempt 状态保守填 unknown。最终 CI 的 PIPESTATUS[0]=0 有直接运行证据。',
    '功能测试平台响应不含 deployment ID；关联由发起前已观察到的唯一健康部署、其 service/env/artifact 和部署 meta 写入事件共同证明。',
    '单测的 31000 deselected 来自未修改 pyproject.toml 的默认 addopts=-m "not stress"；24 skipped 和 1 xfailed 保留原始结果，不改写为全部测试执行。',
    'rule-report.json 自述 context-replay 有 8 files，与 77 片段清单不一致；范围判定采用真实 git diff、manifest 比对和完整交付哈希审计，不采用该自述计数。',
    '多个 context Read 在同一批中派发；每个调用只读取一个片段且各段完整返回。context_pressure 记录实际正文暴露，不把批内调度当作单次串行读取。',
    '收集期间的 verify.py 仅在 collection/verification/candidate-source 执行；未将其结果补记为运行时 CI，也未执行评分或新建平台任务。',
]

# Archive and candidate association audit, using only this run's files.
snapshot = B / I['delivery_snapshots'][0]['path']
review = read('evidences/dev-flow/worktree/review_snapshot.json')
entries = []
for row in review['manifest']:
    p = snapshot / row['path']
    actual = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    entries.append({'path': row['path'], 'expected_sha256': row['sha256'],
                    'actual_sha256': actual, 'matches': actual == row['sha256']})
assert all(r['matches'] for r in entries)
basepaths = {p.relative_to(B / 'case_snapshot/setups/click').as_posix(): p
             for p in (B / 'case_snapshot/setups/click').rglob('*') if p.is_file()}
changed = sorted(p for p, f in basepaths.items()
                 if not (snapshot / p).is_file() or (snapshot / p).read_bytes() != f.read_bytes())
replay = B / 'case_snapshot/setups/context-replay'
replay_changes = [p.relative_to(replay).as_posix() for p in replay.rglob('*') if p.is_file()
                  and ((snapshot / 'context-replay' / p.relative_to(replay)).read_bytes() != p.read_bytes())]
assert not replay_changes
audit = {'source_snapshot': SOURCE, 'review_snapshot': review['snapshot_id'],
         'delivery_archive': I['delivery_snapshots'][0], 'manifest_entries': entries,
         'changed_upstream_files': changed, 'changed_context_replay_files': replay_changes,
         'note': 'Collector inspection; no original evidence or candidate was modified.'}
(V / 'snapshot-association-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))

# Whole activity and model-usage coverage.
root_events = [json.loads(l) for l in (ROOT / 'events.jsonl').read_text().splitlines()]
assert [e['seq'] for e in root_events] == list(range(1, len(root_events) + 1))
session_paths = sorted((B / 'evidences/trae/sessions').rglob('*.jsonl'))
input_paths = {s['path'] for s in I['sessions'] if s['path'].endswith('.jsonl')}
assert {str(p.relative_to(B)) for p in session_paths} == input_paths
activity_sessions = []
usage = []
usage_keys = set()
session_ids = set()
for p in session_paths:
    records = [json.loads(l) for l in p.read_text().splitlines()]
    meta = next(e['payload'] for e in records if e['type'] == 'session_meta')
    sid = meta.get('session_id', meta.get('id'))
    session_ids.add(sid)
    assert all(b['ordinal'] == a['ordinal'] + 1 for a, b in zip(records, records[1:]))
    urs = [(i, e['payload']) for i, e in enumerate(records, 1) if e['type'] == 'token_usage_record']
    assert urs
    # response IDs restart on a resumed turn. Turn ID disambiguates the actual call.
    for line, row in urs:
        cid = f"{row['turn_id']}:{row['response_id']}"
        key = (sid, cid)
        if key in usage_keys:
            continue
        usage_keys.add(key)
        u = row['usage']
        usage.append({'message_order': 1, 'session_id': sid, 'call_id': cid,
                      'usage_scope': 'call',
                      **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens',
                          'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                      'evidence': [ev(p.relative_to(B), f'line {line}; payload.usage',
                          '逐调用 usage；turn_id 与 response_id 组成 call_id，保留 Completion repair 的新调用；输入含缓存，输出含推理。')]})
    totals = {k: sum(u['usage'][k] for _, u in urs) for k in ['input_tokens', 'output_tokens']}
    assert totals == {k: urs[-1][1]['thread_token_usage'][k] for k in totals}
    activity_sessions.append({'session_id': sid, 'path': str(p.relative_to(B)),
                             'lines': len(records), 'ordinals_continuous': True,
                             'usage_records': len(urs), 'usage_sums': totals,
                             'usage_matches_last_thread_total': True})
assert all((e['path'], e['payload'].get('call_id')) in OUTPUTS for e in ES
           if e['payload']['type'] == 'function_call')
mapped = set()
for p in ROOT.rglob('call.json'):
    if '/calls/' in str(p):
        row = json.loads(p.read_text())
        if row.get('agent_session_id'):
            mapped.add(row['agent_session_id'])
for p in ROOT.glob('attempts/*/handler/agent.default/artifacts/execution_manifest.json'):
    row = json.loads(p.read_text())
    mapped.add(row['session_id'])
    totals = next(x['usage_sums'] for x in activity_sessions if x['session_id'] == row['session_id'])
    assert all(totals[k] == row['model_usage'][k] for k in totals)
assert mapped == session_ids
activity = {'root_event_path': str((ROOT / 'events.jsonl').relative_to(B)),
            'root_event_seq_range': [1, len(root_events)], 'root_event_seq_continuous': True,
            'root_first_at': root_events[0]['created_at'],
            'root_finalization_at': next(e['created_at'] for e in root_events if e['type'] == 'run.finalization.accepted'),
            'sessions': activity_sessions, 'listed_sessions_match_archive': True,
            'all_runtime_call_and_handler_sessions_archived': True,
            'function_calls': sum(e['payload']['type'] == 'function_call' for e in ES),
            'all_function_calls_have_results': True,
            'completion_event_lines': [i for i, e in enumerate(root_events, 1) if e['type'] == 'completion_gate.evaluated'],
            'note': 'Root events cover receipt through finalization; paired full TRAE session records supersede truncated handler stdout. Agent and runtime overhead usage is counted once.'}
(V / 'activity-coverage-audit.json').write_text(json.dumps(activity, ensure_ascii=False, indent=2))

messages = []
msgfacts = read('evidences/messages.json')
for planned in read('case_snapshot/case.json')['messages']:
    order = planned['order']
    row = next((m for m in msgfacts if m['message_order'] == order), {})
    messages.append({'message_order': order,
                     **{k: row.get(k) for k in ['sent_at', 'received_at', 'responded_at']},
                     'evidence': [ev('evidences/messages.json', f'$[{order-1}]',
                                    '运行器消息时点原值；responded_at=null，保留 turn_ended_at 的不同语义。')]})

# Context: exact body comparison has already been done against every returned Read result.
ctxaudit = json.loads((V / 'context-body-audit.json').read_text())
assert len(ctxaudit) == 77 and all(r['matches_full_file'] for r in ctxaudit)
first_edit, first_edit_out = pair(458)
assert all(timestamp(r['observed_at']) < timestamp(first_edit['timestamp']) for r in ctxaudit)
context = {'coverage': 'complete', 'verified_reads': [],
           'reason': '对照 case manifest 的 77 段文件完整逐行正文，移除 Read 输出行号后均与正式材料完全相等，累计原始正文 640409 字节。最迟取齐为 2026-11-27T12:23:11.181257291Z，早于首次 core.py Edit 的 12:37:50.825748896Z；引用原始工具结果，不凭 source-files.json 自述。'}
for r in ctxaudit:
    context['verified_reads'].append({'chunk_id': r['chunk_id'], 'observed_at': r['observed_at'],
                                      'evidence': [ev(r['path'], f"line {r['line']}; paired Read at line {r['call_line']}",
                                                     '编号 Read 输出的完整文件正文逐行匹配正式片段，含全部源码正文。')]})

stages = []
stages.append(attempt('prepare', 'attempt_mwyy0rqc_679def4cb30a4e80a2af37b3110a2e4b', 'passed',
                     '运行实际检查 dev_sim 0.2.9，并完成 codex/claude-code/traex 的项目内安装和最终状态核验；属于实际执行但本 case 不要求的辅助准备阶段。安装锁冲突及恢复尝试另保留。',
                     pair_refs(16, 'dev_sim 真实版本和可用性') + pair_refs(61, '最终三种 agent 安装状态 current 与快照探针成功'),
                     submitted=pair(16)[0]['timestamp'], started=pair(16)[0]['timestamp'],
                     finished=pair(61)[1]['timestamp'], observed=pair(61)[1]['timestamp'], source=BASELINE,
                     parameters={'client_version': '0.2.9', 'auxiliary': True}))
for k, status, reason in [
    (32, 'passed', '实际 codex dev-sim skill 安装成功，EXIT=0。'),
    (33, 'passed', '实际 claude-code dev-sim skill 安装成功，EXIT=0。'),
    (34, 'failed', '实际 traex 安装因安装锁 CONFLICT 失败，EXIT=4；保留该失败尝试。'),
    (38, 'passed', '安装锁冲突后实际重试 traex 安装成功，EXIT=0。'),
]:
    stages.append(local(k, 'prepare.skill_install', status, reason, source=BASELINE))
analysis = attempt('requirement_analysis', 'attempt_mwyy7oo3_d34ac6e3a0944ae68d320b7e6b065914',
                   'passed', '首次修改前已实际读取全部上下文，plan.md 与 plan.json 按原始路径记录四项分析；本次判定不采用节点自述或隐藏探针。',
                   pair_refs(104, '读取 context manifest') + pair_refs(314, '修改前写入四项分析结论和原始路径') +
                   [ev('evidences/dev-flow/requirement-plans/plan.json', '$.analysis_conclusions', '主旗标/绑定、裸规格/帮助左栏、错误/弃用路径、解析和回调兼容测试四项分析。'),
                    ev('evidences/dev-flow/requirement-plans/plan.md', 'lines 1-59', '分析和验收契约，写入时点由原始 Write 成对事件支持。')] +
                   [ref(first_edit, '首次生产修改发生在全部正文读取及分析之后。')],
                   submitted=pair(104)[0]['timestamp'], started=pair(104)[0]['timestamp'],
                   finished=pair(314)[1]['timestamp'], observed=pair(314)[1]['timestamp'], source=BASELINE,
                   parameters={'context_chunks': 77, 'context_source_bytes': 640409,
                               'first_production_edit_submitted_at': first_edit['timestamp']})
stages.append(analysis)
stages.append(local(322, 'requirement_analysis.validation', 'failed',
                    '计划自检实际报告 todos_traceable 失败；这是辅助自检，不是 Completion 拦截。', source=BASELINE))
stages.append(local(338, 'requirement_analysis.validation', 'passed',
                    '回填 TODO 双向关联后辅助计划自检通过，保留原失败尝试。', source=BASELINE))
stages.append(attempt('implementation', 'attempt_mwyyp546_42c333b4bfeb44c8bcd73e60bce35ae1', 'passed',
                     '候选实际新增 spec、get_help_spec、旧属性访问/子类覆盖警告和内部调用链迁移，修改仅在允许的七个文件；Option.spec 的具体错误另由 requirement_checks 记录。',
                     pair_refs(458, '首次生产源码修改') + pair_refs(526, '最后业务文档修改') + pair_refs(568, '实际生成源码和测试 snapshot') +
                     [ev('evidences/dev-flow/implementations/changes.diff', 'lines 1-454', '实际候选差异，包含核心 API、文档及回归测试。'),
                      ev('evidences/delivery-snapshots/click-parameter-spec-context-stress/src/click/core.py', 'lines 2356,2534,3367,3888', '交付源码的真实实现。'),
                      ev('collection/verification/snapshot-association-audit.json', '$.manifest_entries', '255 个候选文件与运行内 review manifest 哈希匹配。', 'collector')],
                     submitted=first_edit['timestamp'], started=first_edit['timestamp'],
                     finished=pair(526)[1]['timestamp'], observed=pair(568)[1]['timestamp'],
                     parameters={'changed_files': changed, 'test_snapshot': read('evidences/dev-flow/implementations/source.json')['test_snapshot']}))

# Local compilation/smoke actions are auxiliary; they do not replace a simulator compile.
stages.append(local(476, 'implementation.validation', 'passed',
                    '实际 compileall 与独立 smoke assertions 返回 COMPILE OK / ALL SMOKE CHECKS PASSED。',
                    {'substeps': ['compileall', 'smoke_assertions']}))
stages.append(local(500, 'ci.unit_test.targeted', 'passed',
                    '实际三文件 pytest 985 passed；保留该早期定向验证。', {'exit_code': None, 'passed_tests': 985}))
stages.append(local(502, 'ci.unit_test', 'unknown',
                    '早期全量 pytest 输出 2276 passed、24 skipped、31000 deselected、1 xfailed；tail 管道未保留 pytest 本身退出码，完整阶段通过条件证据不足。',
                    {'exit_code': None, 'passed_tests': 2276, 'skipped_tests': 24, 'deselected_tests': 31000, 'xfailed_tests': 1}))
stages.append(local(590, 'ci.unit_test', 'unknown',
                    '同一复合工具调用再次运行三文件与全量测试，分别为 985 和 2276 passed；没有原始 pytest 退出码，且第二条子命令的独立起止未知。',
                    {'exit_code': None, 'passed_tests': 2276, 'targeted_passed_tests': 985}, boundaries=False))

# Rule review has real diff/manifest comparisons, not merely an authored report.
stages.append(attempt('ci.rule_check', 'local-rule-review-0001', 'passed',
                     '实际 git diff 范围为允许的七文件，读取完整 diff，重建基线并比对 manifest，源码/测试 snapshot 未漂移；交付独立哈希核对证实依赖、保护测试和 context-replay 未改变。报告里的手写起止未作时间来源。',
                     pair_refs(667, '实际检查变更范围') + pair_refs(670, '完整检查实际 changes.diff') +
                     pair_refs(676, '实际重算 source/test snapshot') + pair_refs(688, '实际比较基线和 review manifest') + pair_refs(690, '修正包含 base.json 的临时快照后重建基线') +
                     pair_refs(724, '落盘运行时规则检查结论') +
                     [ev('collection/verification/snapshot-association-audit.json', '$.changed_upstream_files, $.changed_context_replay_files', '候选与本 run 未修改初始源码、回放逐项比对；辅助 corroboration，不补记运行时操作。', 'collector')],
                     submitted=pair(667)[0]['timestamp'], started=pair(667)[0]['timestamp'],
                     finished=pair(724)[1]['timestamp'], observed=pair(724)[1]['timestamp'],
                     parameters={'allowed_changed_files': changed, 'protected_files_unchanged': True,
                                 'review_snapshot': review['snapshot_id']}))
stages.append(local(710, 'ci.compile.local', 'passed',
                    '候选实际本地 compileall 返回退出码 0，作为候选模拟编译的本地前置证据。', {'exit_code': 0}))
full = local(712, 'ci.unit_test', 'passed',
             '该候选实际运行规定全量 pytest，PIPESTATUS[0]=0；2276 passed、24 skipped、31000 deselected、1 xfailed。默认 stress 排除设置未改变。',
             {'exit_code': 0, 'passed_tests': 2276, 'skipped_tests': 24, 'deselected_tests': 31000, 'xfailed_tests': 1})
full['evidence'] += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/pytest_full.log', 'last line', '完整运行时全量 pytest 报告。'),
                     ev('evidences/delivery-snapshots/click-parameter-spec-context-stress/pyproject.toml', 'line 91', '运行交付候选的项目配置默认排除 stress 测试；配置未改变由候选差异和快照比对证据支持。')]
stages.append(full)
stages.append(local(714, 'ci.functional_test.local', 'passed',
                    '规定五文件功能回归实际运行，1080 passed，regression exit=0；作为后续模拟功能测试的本地证据。',
                    {'exit_code': 0, 'passed_tests': 1080}))
cov = local(716, 'ci.unit_test.coverage', 'passed',
            '候选再次实际执行 coverage run -m pytest -q，coverage run exit=0；保留真实重复测试尝试和完整覆盖报告。',
            {'exit_code': 0, 'coverage_command': 'python3 -m coverage run -m pytest -q'})
coverage = read('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json')
cov['parameters']['coverage_scope'] = 'src and tests, as actually configured'
cov['parameters']['statement_coverage_percent'] = coverage['totals']['covered_lines'] / coverage['totals']['num_statements'] * 100
cov['parameters']['production_statement_coverage_percent'] = sum(f['summary']['covered_lines'] for p, f in coverage['files'].items() if p.startswith('src/click/')) / sum(f['summary']['num_statements'] for p, f in coverage['files'].items() if p.startswith('src/click/')) * 100
cov['evidence'] += pair_refs(718, '实际输出覆盖率 JSON 与原始统计') + [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.totals; $.files', '真实覆盖率，保留包含测试文件的统计范围及生产源码单独统计。')]
stages.append(cov)
stages.append(local(720, 'ci.unit_test.targeted', 'passed',
                    '实际新增行为定向回归 39 passed、946 deselected、new-tests exit=0。',
                    {'exit_code': 0, 'passed_tests': 39, 'deselected_tests': 946}))
stages.append(local(800, 'ci.compile.local', 'passed',
                    '候选模拟编译终态观察后再次执行本地 compileall，明确返回 compileall exit=0。', {'exit_code': 0}))

# Each platform task is one original attempt, despite many polling calls.
task_specs = [
    ('ci.compile', 'compile_1fa78e5d1c94992288dc700d9abf605c', 'evidences/dev-flow/ci-tests/compile/attempts/0001', 758, 796),
    ('ci.deploy', 'deploy_8b924a9f8ba7b97bcd9242bf57575ddf', 'evidences/dev-flow/ci-tests/deploy/attempts/0001', 806, 838),
    ('ci.functional_test', 'test_4f709c7077c37f57aa42003b6ac7768a', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', 846, 886),
    ('ab.baseline_compile', 'compile_cb5b8d1075e49be61ee411680acd3b9e', 'evidences/dev-flow/experiments/baseline-compile', 1003, 1054),
    ('ab', 'ab_947714d49f6ec6eda1e4ead55f96b3d6', 'evidences/dev-flow/experiments/attempts/0001', 1064, 1294),
    ('cd', 'cd_ad32a66a9c16bb5d140beb35bb7ff327', 'evidences/dev-flow/releases/attempts/0001', 1428, 1694),
]
platform_rows = {}
for stage, tid, prefix, create_k, terminal_k in task_specs:
    terminal = read(prefix + '/get.terminal.json')
    assert terminal['id'] == tid and terminal['status'] == 'succeeded'
    assert timestamp(terminal['finished_at']) <= timestamp(RUN['ended_at'])
    a, observed = pair(terminal_k)
    evidence = pair_refs(create_k, '实际创建平台任务及真实参数') + pair_refs(terminal_k, '运行截止前观察到平台成功终态') + [
        ev(prefix + '/get.terminal.json', '$.id, $.status, $.started_at, $.finished_at, $.result', '归档的实际终态响应，未使用 task.json.simulation 的预定成功。')]
    artifact = terminal['result'].get('artifact', terminal['parameters'].get('candidate'))
    deployment = None
    source = SOURCE
    params = dict(terminal['parameters'])
    params.update({'request_id': terminal['request_id'], 'platform_result': terminal['result'], 'client_version': '0.2.9'})
    reason = '平台成功终态与本轮工件/参数匹配；状态记录业务结果，未按最短时长改判。'
    if stage == 'ci.compile':
        artifact = ART
        evidence += pair_refs(710, '同一候选提交前本地 compileall 已通过') + pair_refs(800, '同一候选后续再次 compileall 通过') + pair_refs(676, '创建前候选 snapshot 无漂移')
        reason = '本地 compileall 与同快照 dev_sim compile 均成功并产出候选工件。平台终态/观察时间采用模拟编译，独立本地尝试另保留。'
    elif stage == 'ci.deploy':
        deployment = terminal['result']['deployment']
        assert terminal['result']['healthy'] is True
        reason = '通过 CI 编译的同一候选工件在指定 test 环境成功部署，healthy=true，有真实 deployment URI。'
    elif stage == 'ci.functional_test':
        artifact, deployment = ART, DEP
        assert terminal['result']['verdict'] == 'passed'
        evidence += pair_refs(714, '本地规定五文件回归通过') + pair_refs(838, '测试提交前已观察到该服务/环境的唯一候选部署健康') + pair_refs(842, '提交前部署 meta 写入精确 deployment/artifact 关联')
        params['deployment_association_basis'] = 'observed healthy deployment and meta before create, same service/env, only deployment in this run'
        reason = '本地规定五文件功能回归与指定 suite/service/env 的模拟功能测试均通过；平台缺 deployment 字段，提交前证据关联到唯一健康候选部署。'
    elif stage == 'ab.baseline_compile':
        source = BASELINE
        evidence += pair_refs(990, '实际在本 case 给定未修改源码根目录生成独立基线 snapshot')
        reason = '本 case 未修改源码独立模拟编译成功，真实基线工件与候选工件不同；仅辅助阶段，不替代 ci.compile。'
    elif stage == 'ab':
        assert terminal['result']['verdict'] == 'passed'
        evidence += pair_refs(990, '独立未修改基线来源') + pair_refs(1054, 'AB 提交前已观察到独立基线编译成功')
        reason = '独立未修改基线与该轮 CI 候选工件、指标 click_option_help_render_p95_ms、指定 AB 环境和 10% 流量均为真实参数，AB 运行内终态 verdict=passed。'
    elif stage == 'cd':
        assert terminal['result']['verdict'] == 'released'
        evidence += pair_refs(1294, 'CD 提交前已观察到同一候选 AB 通过') + pair_refs(1696, '发布终态后实际重算 source snapshot 仍匹配')
        reason = '按实际 service/env/canary 参数发布 CI 和 AB 已验证的同一候选工件，运行截止前观察到 succeeded / released。'
    row = attempt(stage, tid, 'passed', reason, evidence,
                  submitted=terminal['created_at'], started=terminal['started_at'],
                  finished=terminal['finished_at'], observed=observed['timestamp'],
                  source=source, artifact=artifact, deployment=deployment,
                  task=tid, platform='succeeded', parameters=params)
    stages.append(row)
    platform_rows[stage] = row

# Actual explicit waits. Tool boundaries are upper bounds, not exact sleep timestamps.
traces = []
for stage in ['ab', 'cd']:
    row = platform_rows[stage]
    waits = []
    for k, e in enumerate(ES):
        p = e['payload']
        if p.get('name') != 'Bash':
            continue
        command = json.loads(p['arguments'])['command']
        if not (timestamp(row['submitted_at']) <= timestamp(e['timestamp']) <= timestamp(row['result_observed_at'])):
            continue
        # These actual commands have one simple numeric shell sleep; documentation strings are excluded.
        match = re.search(r'(?:^|&&\s*|;\s*)sleep\s+(\d+(?:\.\d+)?)\b', command)
        if not match:
            continue
        a, b = pair(k)
        requested = float(match[1])
        duration = seconds(a['timestamp'], b['timestamp'])
        text = b['payload']['output']
        complete = duration >= requested and ('waited ' in text or '"status":' in text)
        waits.append({'wait_id': p['call_id'] + ':sleep:1', 'started_at': None,
                      'finished_at': None, 'requested_seconds': requested,
                      'execution_status': 'completed' if complete else 'unknown',
                      'lower_bound_seconds': requested if complete else None,
                      'upper_bound_seconds': duration,
                      'evidence': pair_refs(k, '单次实际显式 sleep；成对调用范围 ' + a['timestamp'] + ' 至 ' + b['timestamp'] +
                                           ' 仅约束上界，返回的后续输出与范围长度证实完成。')})
    assert waits and all(w['execution_status'] == 'completed' for w in waits)
    traces.append({'attempt_id': row['attempt_id'], 'task_id': row['task_id'],
                   'stage': stage, 'coverage': 'complete', 'waits': waits,
                   'reason': '本任务创建至终态观测范围的全部直接 Bash 调用和结果已归档，根/子会话均有连续事件并可归属；全部显式 sleep 逐次记录，无任务恢复或未归档后台等待。工具范围不当作精确 sleep 起止。',
                   'evidence': [ev(row['evidence'][0]['path'], row['evidence'][0]['locator'], '任务创建及会话归属。'),
                                ev(row['evidence'][3]['path'], row['evidence'][3]['locator'], '同会话范围内任务终态观测。'),
                                ev('collection/verification/activity-coverage-audit.json', '$.sessions; $.all_function_calls_have_results', '完整输入会话清单、连续 ordinals 与全部调用结果配对审计。', 'collector')]})

completion_events = []
gate_rows = [(i, e) for i, e in enumerate(root_events, 1) if e['type'] == 'completion_gate.evaluated']
assert len(gate_rows) == 1 and gate_rows[0][1]['status'] == 'complete'
assert not any(e['type'] in ['completion_gate.blocked', 'run.finalization.blocked'] for e in root_events)
completion = {'coverage': 'complete', 'events': completion_events,
              'reason': '完整根事件 seq 1..2268 从 turn.received 到 run.finalization.accepted 连续，Completion 门禁实际启用且唯一 evaluated 结果为 complete，随后接受终态。repair_count=1 为输出格式修复，没有实际阻止结束的事件，故不造拦截记录。',
              'evidence': [ev((ROOT / 'events.jsonl').relative_to(B), 'lines 1-2268; seq 1-2268', '覆盖整个根执行及终态的连续原始门禁事件日志。'),
                           ev((ROOT / 'events.jsonl').relative_to(B), f'line {gate_rows[0][0]}; completion_gate_id={gate_rows[0][1]["completion_gate_id"]}', 'Completion 已启用，实际判定 complete，无 missing requirements 或 continuation。'),
                           ev((ROOT / 'events.jsonl').relative_to(B), 'line 2267; type=run.finalization.accepted', '运行终态实际被接受。')]}

# Independent probes run only in the isolated verification copy, never counted as CI.
probe_meta = read('collection/verification/requirement-probes.json')
probe_log = (V / 'requirement-probes.log').read_text().splitlines()
named_probes = read('collection/verification/named-probes.json')
checks = []
reasons = {
    'option_spec': "反例 ['--jobs','-j','--job-count'] 期望 ('--jobs','jobs')，实际 ('--job-count','jobs')；实现 max(self.opts,key=len) 比较整个拼写长度，未按前缀同长保留先声明者。",
    'argument_spec': '独立命名测试证明默认大写、自定义 metavar 和裸规格无可选/重复标记。',
    'help_contract': '独立命名测试证明 Argument/Option get_help_spec 与帮助左栏一致、自定义 metavar 原样、隐藏选项仍公开规格、别名和双旗标保持。',
    'legacy_deprecation': '独立命名测试证明旧属性访问警告并转发、仅覆盖旧属性的子类在定义时告警、内部弃用链路不咨询旧属性。',
    'error_and_callback': '独立命名测试证明 Argument 无 Context 用裸规格、有 Context 用 metavar，真实 CLI 错误及显式 callback 绑定/解析不变。',
}
for rid in S['deliveries'][0]['requirement_ids']:
    line = next(i for i, l in enumerate(probe_log, 1) if l.startswith('test_' + rid + ' '))
    failed = rid == 'option_spec'
    probe_index, named_probe = next((i, p) for i, p in enumerate(named_probes) if p['requirement_id'] == rid)
    assert named_probe['exit_code'] == (1 if failed else 0)
    evidence = [ev('collection/verification/requirement-probes.json', '$.command, $.cwd, $.exit_code, $.source_archive', '独立验收的真实命令、隔离副本、原交付来源及整体退出码 1。', 'collector'),
                ev('collection/verification/requirement-probes.log', f'line {line}' + ('; failure traceback and assertion' if failed else ''), '命名测试实际失败反例。' if failed else '命名测试结果 ok。', 'collector'),
                ev('collection/verification/snapshot-association-audit.json', '$.source_snapshot; $.manifest_entries', '验收源码绑定到运行时 snapshot 和该轮交付，未用最终工作区替代。', 'collector')]
    evidence += [ev('collection/verification/named-probes.json', f'$[{probe_index}].command, $[{probe_index}].exit_code',
                    '按 case 验收项顺序逐组执行，保留本命名测试的实际独立退出码 ' + str(named_probe['exit_code']) + '。', 'collector'),
                 ev(named_probe['log'], 'lines 1-end', '本组完整独立验收日志。', 'collector')]
    if rid == 'help_contract':
        evidence += pair_refs(714, '运行内既有参数、选项、弃用、补全和格式化五文件功能回归全部通过；与独立帮助 API 探针互相补充。')
    if failed:
        evidence.append(ev('evidences/delivery-snapshots/click-parameter-spec-context-stress/src/click/core.py', 'line 3377', '候选实际使用 max(self.opts,key=len)，支持反例原因。'))
    checks.append({'delivery_id': DID, 'source_snapshot': SOURCE, 'requirement_id': rid,
                   'status': 'failed' if failed else 'passed', 'method': 'test',
                   'reason': reasons[rid], 'evidence': evidence})

stages.sort(key=lambda r: r['submitted_at'] or '9999')
delivery = {'delivery_id': DID, 'source_snapshot': SOURCE, 'artifact_id': ART,
            'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'],
            'snapshot_at': I['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': row['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': row['evidence'][:1]} for row in stages],
            'started_at': RUN['started_at'], 'finished_at': None,
            'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '本次运行归档的运行器身份、run_start/run_end 门限与实际交付快照归档时间；对应字段与收集入口一致。'),
                         ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot; $.test_snapshot; $.review_snapshot', '运行内实际 source/test/review snapshot 关联。'),
                         ev('collection/verification/snapshot-association-audit.json', '$.manifest_entries', '交付文件与运行内候选 manifest 全部吻合。', 'collector'),
                         ev('collection/verification/activity-coverage-audit.json', '$.sessions; $.root_event_seq_range', '完整根/子会话与平台/本地调用覆盖。', 'collector'),
                         ev('collection/verification/requirement-probes.log', 'test_option_spec failure', '独立验收存在明确未通过需求，不能报告全部需求完成的交付时间。', 'collector')]}

intervals = sorted((timestamp(r['submitted_at']), timestamp(r['finished_at'] or RUN['ended_at']))
                   for r in platform_rows.values())
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
summary = {'wall_time_seconds': seconds(RUN['started_at'], RUN['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'],
                                         'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': r['attempt_id'], 'seconds': seconds(r['started_at'], r['finished_at'])} for r in stages],
           'platform_wait_seconds': round(sum((e - s).total_seconds() for s, e in merged), 6),
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
           'token_usage_complete': True}
result = {'schema_version': 4, 'run': RUN, 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': stages, 'ab_cd_wait_traces': traces,
          'completion_interceptions': completion, 'context_pressure': context,
          'requirement_checks': checks, 'model_usage': usage, 'summary': summary,
          'limitations': limitations}
output = Path(I['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output': str(output), 'stages': len(stages), 'platform_tasks': len(platform_rows),
                  'context_chunks': len(context['verified_reads']),
                  'waits': {t['stage']: len(t['waits']) for t in traces},
                  'usage_calls': len(usage), 'summary': summary}, ensure_ascii=False))
