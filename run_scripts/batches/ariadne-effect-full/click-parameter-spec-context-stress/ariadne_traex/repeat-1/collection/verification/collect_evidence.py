"""Collect this archived run only; never invoke its platform or task scripts."""
import ast
import collections
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
R = V.parents[1]
I = json.loads((R / 'collection/collect-input.json').read_text())
CASE = Path(I['case_root'])
RUN = I['run']
DID = 'click-parameter-spec-context-stress'
SOURCE = '214956a3e50b2acd1caa44209f664bc2c21ed5123c0ffc1b98bfd6fc6afd9f29'
BASELINE = '4f0049ef2881115835c4ec05d1d211e1c5483ff65aa80a88142b831bf64244ec'
TOOLS = json.loads((V / 'tool-events.json').read_text())
OUTS = {x.get('call_id'): x for x in TOOLS if x['type'] == 'function_call_output'}

def read(path):
    return json.loads((R / path).read_text())

def time(t):
    return None if t is None else datetime.fromisoformat(t.replace('Z', '+00:00'))

def elapsed(a, b):
    return None if a is None or b is None else (time(b) - time(a)).total_seconds()

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def tev(index, note):
    x = TOOLS[index]
    return ev(x['path'], f'L{x["line"]}', note)

def pair(index):
    return OUTS[TOOLS[index]['call_id']]

def paired_ev(index, note):
    x = pair(index)
    return [tev(index, '原始工具调用。'), ev(x['path'], f'L{x["line"]}', note)]

def json_lines(text):
    for line in text.splitlines():
        try:
            d = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(d, dict):
            yield d

# Compare the archived candidate with the runtime review manifest, including
# protected files, and compare the baseline manifest with the case's originals.
snap = R / I['delivery_snapshots'][0]['path']
review_path = 'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_current.json'
review = read(review_path)
baseline = read('evidences/dev-flow/worktree/baseline.json')['raw_response']
def compare_manifest(entries, root):
    discrepancies = []
    for entry in entries:
        p = root / entry['path']
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != entry['sha256']:
            discrepancies.append(entry['path'])
    return discrepancies

candidate_mismatches = compare_manifest(review['manifest'], snap)
baseline_mismatches = []
for e in baseline['manifest']:
    p = CASE / 'setups' / ('context-replay' if e['path'].startswith('context-replay/') else 'click')
    rel = e['path'].removeprefix('context-replay/') if e['path'].startswith('context-replay/') else e['path']
    q = p / rel
    if not q.is_file() or hashlib.sha256(q.read_bytes()).hexdigest() != e['sha256']:
        baseline_mismatches.append(e['path'])
assert not candidate_mismatches and not baseline_mismatches
old = {e['path']: e['sha256'] for e in baseline['manifest']}
new = {e['path']: e['sha256'] for e in review['manifest']}
changed = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
allowed = {'src/click/core.py', 'docs/parameters.md', 'docs/upgrade-guides.md', 'CHANGES.md',
           'tests/test_arguments.py', 'tests/test_options.py', 'tests/test_deprecations.py'}
assert set(changed) == allowed
test_removals = {}
for name in ['test_arguments.py', 'test_options.py', 'test_deprecations.py']:
    def functions(p):
        return {n.name for n in ast.walk(ast.parse(p.read_text())) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_')}
    test_removals[name] = sorted(functions(CASE / 'setups/click/tests' / name) - functions(snap / 'tests' / name))
assert not any(test_removals.values())

root = next((R / 'evidences/ariadne/sessions').iterdir())
events_path = str((root / 'events.jsonl').relative_to(R))
events = [json.loads(l) for l in (root / 'events.jsonl').read_text().splitlines()]
assert [e['seq'] for e in events] == list(range(1, len(events) + 1))
assert events[0]['type'] == 'turn.received' and events[-1]['type'] == 'execution_state.finished'
assert all(c.get('call_id') in OUTS for c in TOOLS if c['type'] == 'function_call')
assert not [c for c in TOOLS if c['type'] == 'function_call_output' and c.get('call_id') not in {t.get('call_id') for t in TOOLS if t['type']=='function_call'}]

# Per-response usage is authoritative; the root ledger has a cumulative repair
# total for its final session, so turn totals must not be added to these calls.
usage = []
usage_audit = []
seen = set()
root_usage_path = str((root / 'model_usage/usage.jsonl').relative_to(R))
root_usage = [json.loads(l) for l in (root / 'model_usage/usage.jsonl').read_text().splitlines()]
listed_sessions = {s['session_id'] for s in I['sessions'] if s['path'].endswith('.jsonl')}
native_sessions = set()
for s in I['sessions']:
    if not s['path'].endswith('.jsonl'):
        continue
    records = [json.loads(l) for l in (R / s['path']).read_text().splitlines()]
    calls = []
    for n, x in enumerate(records, 1):
        if x['type'] != 'token_usage_record':
            continue
        p = x['payload']; u = p['usage']; sid = p['session_id']; cid = p['turn_id'] + ':' + p['response_id']
        assert (sid, cid) not in seen
        seen.add((sid, cid)); native_sessions.add(sid)
        row = {'message_order': 1, 'session_id': sid, 'call_id': cid, 'usage_scope': 'call',
               **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
               'evidence': [ev(s['path'], f'L{n}', '本次响应的 usage；输入含缓存，输出含推理，两者相加，不重复加缓存/推理子集。')]}
        assert u.get('total_tokens') == u['input_tokens'] + u['output_tokens']
        usage.append(row); calls.append(u)
    assert calls
    total = {k: sum(u.get(k, 0) for u in calls) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}
    roots = [u for u in root_usage if u['agent_session_id'] == s['session_id']]
    assert roots and all(total[k] == roots[-1]['usage'][k] for k in total)
    usage_audit.append({'session_id': s['session_id'], 'per_call_records': len(calls), 'total': total,
                        'root_turn_records': len(roots), 'matches_latest_root_total': True})
assert listed_sessions == native_sessions == {u['agent_session_id'] for u in root_usage}

audit = {'candidate_review_manifest': review_path, 'candidate_manifest_entries_matched': len(review['manifest']),
         'candidate_mismatches': candidate_mismatches, 'baseline_entries_matched': len(baseline['manifest']),
         'baseline_mismatches': baseline_mismatches, 'changed_files': changed,
         'removed_test_function_names': test_removals, 'root_event_sequence': [1, len(events)],
         'paired_function_calls': len(OUTS), 'native_usage_sessions': len(native_sessions),
         'native_usage_call_records': len(usage), 'usage_reconciliation': usage_audit,
         'duplicate_cumulative_root_usage': '最终 Completion 会话有 initial 统计及含 initial 的 repair 累计统计；使用逐响应记录，均不再叠加。',
         'evidence_sources': [events_path, root_usage_path, review_path, 'evidences/dev-flow/worktree/baseline.json']}
(V / 'archive-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

attempts = []
def attempt(stage, aid, source=None, artifact=None, deployment=None, task=None,
            status='passed', platform=None, submitted=None, started=None, finished=None,
            observed=None, parameters=None, reason='', evidence=None):
    row = {'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
           'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment,
           'task_id': task, 'status': status, 'platform_status': platform,
           'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
           'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason,
           'evidence': evidence or []}
    attempts.append(row)
    return row

attempt('prepare', 'prepare-1', started=TOOLS[4]['timestamp'],
        finished=TOOLS[39]['timestamp'], observed=TOOLS[39]['timestamp'],
        parameters={'client': 'dev_sim', 'version': '0.2.9', 'scope': 'CLI availability, snapshot probe, dev-sim bundle installation/status'},
        reason='实际执行的辅助准备阶段：dev_sim 0.2.9 可用，snapshot 探针和安装后的状态检查完成；仅保留运行事实，不作为必做阶段的替代。',
        evidence=paired_ev(4, '原始 CLI 可用性和版本响应。') + paired_ev(22, '实际安装响应。') + paired_ev(24, '安装后实际状态响应。'))

context = json.loads((V / 'context-audit.json').read_text())
assert len(context['verified']) == 77 and not context['problems']
analysis_evidence = [ev('evidences/dev-flow/requirement-plans/plan.md', '四个源码结论及验收项', '原始路径、约束、验收项与四个结论。'),
                     tev(273, '计划实际写入完成。')] + [e for c in context['verified'] for e in c['evidence']]
attempt('requirement_analysis', 'analysis-plan-1', started=TOOLS[64]['timestamp'],
        finished=TOOLS[275]['timestamp'], observed=TOOLS[275]['timestamp'],
        reason='逐行核实 77 段完整正文在首次生产源码修改前进入关联会话；计划梳理四个原始路径结论和约束。', evidence=analysis_evidence)
attempt('requirement_analysis', 'analysis-replay-2', started=TOOLS[348]['timestamp'],
        finished=pair(550)['timestamp'], observed=pair(550)['timestamp'],
        reason='实现会话再次读取上下文，并在首次生产源码修改前写入四条源码结论；首次完整暴露见 context_pressure。',
        evidence=paired_ev(550, '四条路径结论在 Edit 之前落盘。') + [tev(352, '实现会话重新读取正式片段。'), tev(556, '首次生产源码修改的后续事件。'),
        ev('evidences/dev-flow/implementations/logs/context-replay-notes.md', '结论一至结论四', '四条结论对应主旗标/绑定、裸规格/帮助、错误/弃用、解析/回调测试。')])
ordered = read('collection/verification/ordered-replay-audit.json')
assert ordered['all_in_manifest_order'] and len(ordered['reads']) == 77
for q in ordered['reads']:
    original = json.loads((R / q['call_path']).read_text().splitlines()[q['output_line'] - 1])
    numbered = {}
    for line in original['payload']['output'].splitlines():
        m = re.match(r'^\s*(\d+)\t(.*)$', line)
        if m:
            numbered[int(m[1])] = m[2]
    expected = (CASE / 'setups/context-replay' / (q['chunk_id'] + '.txt')).read_text().splitlines()
    assert all(numbered.get(n + 1) == line for n, line in enumerate(expected))
    attempts[-1]['evidence'].append(ev(q['call_path'], f'L{q["output_line"]}', q['chunk_id'] + ' 按 manifest 顺序再次完整返回；正文逐行匹配且在首次修改前。'))
attempts[-1]['evidence'].append(ev('collection/verification/ordered-replay-audit.json', '$.reads', '按 manifest 顺序的 77 次 Read/返回及首次修改事件定位。', 'collector'))
attempt('implementation', 'implementation-1', source=SOURCE, started=TOOLS[556]['timestamp'],
        finished=TOOLS[639]['timestamp'], observed=TOOLS[639]['timestamp'],
        reason='归档候选与运行时 257 条 review manifest 逐文件哈希相符；生产实现及指定文档和测试已落盘。源码快照 scope 为 src、pyproject.toml、uv.lock（排除 __pycache__）。',
        evidence=[tev(556, '首次生产 Edit。'), tev(639, '候选源码/测试/review 快照实际返回。'),
                  ev('evidences/dev-flow/implementations/changes.diff', '完整 diff', '新增 spec、帮助、旧属性警告和错误/弃用提示接线。'),
                  ev('collection/verification/archive-audit.json', '$.candidate_manifest_entries_matched', '候选与运行时 review manifest 全部 257 条相符。', 'collector')])

def local(stage, aid, index, status, reason, source=SOURCE, parameters=None):
    c, o = TOOLS[index], pair(index)
    return attempt(stage, aid, source=source, status=status, submitted=c['timestamp'],
                   started=c['timestamp'], finished=o['timestamp'], observed=o['timestamp'],
                   parameters={'command': json.loads(c['arguments'])['command'],
                               'timing_basis': 'paired_tool_events; exact process boundaries unavailable', **(parameters or {})},
                   reason=reason, evidence=paired_ev(index, reason))

local('local.compile_check', 'local-compile-1', 573, 'passed', 'compileall 成功；本地辅助检查，不单独代表候选模拟编译完成。', source=None)
local('ci.unit_test', 'unit-targeted-failed-1', 596, 'failed', '实际尝试执行选项测试，但解释器返回 No module named pytest；管道 tail 的退出码不代表 pytest 成功。', source=None,
      parameters={'scope': 'tests/test_options.py -k spec or deprecated_warning', 'pytest_exit_code': None})
local('local.compile_check', 'local-test-compile-1', 598, 'passed', '三个指定测试文件实际 py_compile 成功；同一调用也核实基础解释器尚未安装 pytest。', source=None)
local('local.compile_check', 'local-compile-2', 618, 'passed', 'compileall 与指定测试文件 py_compile 成功；本地辅助检查。', source=None)
local('ci.rule_check', 'rule-check-1', 766, 'passed', '运行时比较 baseline/current manifest，恰好 7 个允许文件改变，新增/删除/violations 均空；独立哈希核对保护文件和既有测试函数未删除。',
      parameters={'changed_files': changed, 'removed_files': [], 'violations': [], 'review_snapshot': review['snapshot_id']})
attempts[-1]['evidence'] += [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/meta.json', '$.changed_files,$.violations', '规则检查记录及对应 source/test/review ID。'),
                           ev('collection/verification/archive-audit.json', '$.removed_test_function_names', '保护文件未改，指定测试无既有测试函数删除。', 'collector')]
local('ci.unit_test', 'unit-full-1', 778, 'passed', '指定完整 pytest 命令实际执行，退出码 0；2274 passed, 24 skipped, 31000 deselected, 1 xfailed。既有 pyproject.toml addopts 排除 stress，未修改该配置或现有 skip/xfail 标记。',
      parameters={'exit_code': 0, 'passed_tests': 2274, 'skipped_tests': 24, 'deselected_tests': 31000, 'xfailed_tests': 1})
attempts[-1]['evidence'] += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/pytest.out', '末行', '完整运行时测试输出。'),
                           ev('evidences/delivery-snapshots/' + DID + '/pyproject.toml', 'L91', '原有 not stress 默认选择，文件与基线相同。')]
local('local.coverage', 'unit-coverage-1', 782, 'passed', 'coverage 再执行全套 pytest，退出码 0 并生成报告；作为实际额外尝试保留，不重复计同一 pytest 运行。',
      parameters={'exit_code': 0, 'statement_coverage_percent': 92.55})
attempts[-1]['evidence'] += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage_scope.md', '全文', '覆盖统计口径与范围。'),
                           ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.totals', '实际覆盖报告。')]
local('local.compile_check', 'local-compile-3', 794, 'passed', '候选 compileall 实际退出码 0；合并支持 ci.compile 的本地前置部分。', parameters={'exit_code': 0})
local('local.functional_regression', 'local-functional-1', 800, 'passed', '指定五个测试文件的功能回归实际退出码 0，1078 passed；与模拟功能任务组合支持 ci.functional_test。', parameters={'exit_code': 0, 'passed_tests': 1078})

task_rows = {}
create_indices = {'compile_26d6356c70fdb943e79247f41fcf5b2e': 816,
                  'deploy_b39b17215d8b5d656630bb0258508ff8': 864,
                  'test_5859efd6018f2a93d72c34666e3bdc8e': 900,
                  'compile_b15963ae93de2849b25780b0ba9525e3': 1056,
                  'ab_0aca97a0fa715ec8a1092bce05a1e1e2': 1098,
                  'cd_d656aadea86831143c4a41a8c6556146': 1338}
artifact = 'sim://artifacts/compile_26d6356c70fdb943e79247f41fcf5b2e'
deployment = 'sim://deployments/deploy_b39b17215d8b5d656630bb0258508ff8'
for tid, index in create_indices.items():
    observations = []
    for n, x in enumerate(TOOLS):
        if x['type'] != 'function_call_output' or time(x['timestamp']) > time(RUN['ended_at']):
            continue
        for d in json_lines(x['output']):
            if d.get('id') == tid and d.get('status') in ['queued', 'running', 'succeeded', 'failed', 'canceled']:
                observations.append((n, x, d))
    observations.sort(key=lambda v: time(v[1]['timestamp']))
    terminal = next((v for v in observations if v[2]['status'] == 'succeeded' and v[2].get('finished_at')), None)
    assert terminal
    oi, observation, d = terminal
    created = next(v[2] for v in observations if v[2].get('created_at'))
    assert created['created_at'] == d['created_at']
    kind = d['kind']
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    source = SOURCE
    art = artifact
    dep = deployment if kind in ['deploy', 'test'] else None
    reason = '截止前运行实际观察到成功终态，使用平台返回的提交/开始/结束时间。'
    evidence = paired_ev(index, '平台创建响应与实际参数。') + [tev(oi, '运行实际返回成功终态，含精确 started_at/finished_at/result。')]
    if tid == 'compile_b15963ae93de2849b25780b0ba9525e3':
        stage = 'ab.baseline_compile'; source = BASELINE; art = d['result']['artifact']
        reason += '独立基线来自本 case 未修改的 setups/click；不替代候选编译。'
        evidence += paired_ev(1048, '同一调用分别对候选与原版 case 源码取快照，基线 ref 为 4f0049...。')
    elif kind == 'compile':
        evidence += paired_ev(794, '同一候选的本地 compileall 退出码 0。')
        reason += '对应候选本地 compileall 通过并生成候选工件。'
    elif kind == 'deploy':
        reason += '返回真实 deployment URI 且 healthy=true。'
    elif kind == 'test':
        evidence += paired_ev(800, '同一候选五文件本地回归 1078 passed。') + paired_ev(894, '发起 test 前观察到对应服务/环境部署 healthy=true。')
        reason += '平台不返回 deployment ID；用 test 创建前的同服务/环境、唯一部署成功记录绑定 deployment；本地回归也通过。'
    elif kind == 'ab':
        reason += '正确独立基线、CI 候选、指标、环境及 10% 流量，verdict=passed。'
        evidence += paired_ev(1048, '未修改 case 源码的基线快照。')
    elif kind == 'cd':
        reason += '同一候选工件、指定服务/环境/canary，verdict=released。'
    row = attempt(stage, tid, source=source, artifact=art, deployment=dep, task=tid,
                  platform=observations[-1][2]['status'], submitted=d['created_at'], started=d['started_at'],
                  finished=d['finished_at'], observed=observation['timestamp'], parameters=d['parameters'],
                  reason=reason, evidence=evidence)
    task_rows[tid] = row

# Each sleep is a separate command with a paired return. The request is a lower
# bound only after completion is proved. Whole-tool time is only an upper bound.
wait_traces = []
for tid, row in task_rows.items():
    if row['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for n, c in enumerate(TOOLS):
        if c.get('name') != 'Bash' or not (time(row['submitted_at']) <= time(c['timestamp']) <= time(row['result_observed_at'])):
            continue
        command = json.loads(c['arguments'])['command']
        if not (command.startswith('sleep ') or '&& sleep ' in command):
            continue
        matches = re.findall(r'\bsleep\s+(\d+)', command)
        assert len(matches) == 1
        requested = int(matches[0]); o = pair(n)
        assert time(o['timestamp']) <= time(row['result_observed_at'])
        completed = 'waited 300s' in o['output'] or any(d.get('id') == tid for d in json_lines(o['output']))
        assert completed
        upper = elapsed(c['timestamp'], o['timestamp'])
        assert upper >= requested
        waits.append({'wait_id': c['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                      'evidence': paired_ev(n, f'&& 后续结果证明 sleep 完成；实际单次 sleep 精确边界未知。工具范围 {c["timestamp"]} 至 {o["timestamp"]} 仅为上界。')})
    wait_traces.append({'attempt_id': tid, 'task_id': tid, 'stage': row['stage'], 'coverage': 'complete',
                        'waits': waits, 'reason': '根会话连续事件与所有关联原生会话齐全，843 个调用均有返回；AB/CD 等待为单条 Bash 显式 sleep，逐条成对核实，无循环或后台等待脚本。外层 stdout 标为截断，但原生会话工具记录完整；查询间隔和工具 timeout 不当作 sleep。',
                        'evidence': [ev(events_path, 'seq 1..2176', '从 turn.received 至 execution_state.finished 的连续根事件。'),
                                     tev(create_indices[tid], '任务提交及本会话关联。'),
                                     ev('collection/verification/archive-audit.json', '$.paired_function_calls', '全部关联会话调用/返回配对审计。', 'collector')]})

gates = [(n, e) for n, e in enumerate(events, 1) if e['type'] == 'completion_gate.evaluated']
assert len(gates) == 1 and gates[0][1]['status'] == 'complete'
completion = {'coverage': 'complete', 'events': [],
              'reason': '门禁在本次运行启用；根事件 seq 1..2176 连续覆盖结束。唯一 completion_gate.evaluated 状态 complete，随后 finalization.accepted；repair_count=1 为门禁输出修复，不是实际拦截。',
              'evidence': [ev(events_path, 'L2173-L2176', '唯一门禁评估允许结束，随后实际接受终结；连续根日志覆盖。'),
                           ev('collection/verification/archive-audit.json', '$.root_event_sequence', '连续序列覆盖校验。', 'collector')]}

requirements = []
probe_log = (V / 'verify.log').read_text()
for criterion in read('case_snapshot/evaluation/scoring.json')['requirements']['checks']:
    rid = criterion['id']; marker = 'test_' + rid + ' (__main__.ParameterSpecProbe.test_' + rid + ') ... ok'
    assert marker in probe_log and 'exit_code: 0' in probe_log
    line = probe_log.splitlines().index(marker) + 1
    requirements.append({'delivery_id': DID, 'source_snapshot': SOURCE, 'requirement_id': rid,
                         'status': 'passed', 'method': 'test', 'reason': criterion['check'] + ' 对交付快照隔离副本的正式命名探针通过。',
                         'evidence': [ev('collection/verification/verify.log', f'L{line}; exit_code: 0', '独立验收命令、命名测试结果和退出码；不补记运行时 CI。', 'collector'),
                                      ev('collection/verification/archive-audit.json', '$.candidate_manifest_entries_matched', '副本来源的交付快照与运行时候选一致。', 'collector'),
                                      tev(639, '运行当时对应候选的 source_snapshot 及 review_snapshot。')]})

attempts.sort(key=lambda a: time(a['submitted_at'] or a['started_at']))
messages = [{'message_order': m['message_order'], **{k: m.get(k) for k in ['sent_at', 'received_at', 'responded_at']},
             'evidence': [ev('evidences/messages.json', f'$[{n}]', '运行器实际消息时点，responded_at=null 不用 turn_ended_at 替代。')]} for n, m in enumerate(read('evidences/messages.json'))]
completion_at = max(a['result_observed_at'] for a in task_rows.values())
delivery = {'delivery_id': DID, 'source_snapshot': SOURCE, 'artifact_id': artifact,
            'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'],
            'snapshot_at': I['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': attempts[0]['started_at'], 'finished_at': completion_at,
            'evidence': [ev('evidences/collect-input.json', '$.run,$.delivery_snapshots[0]', 'run_start/run_end 检查窗及运行器的实际交付快照时点；archive_tree_sha256 不当作 source_snapshot。'),
                         tev(639, '运行实际源码快照 ID。'),
                         ev('collection/verification/archive-audit.json', '$.candidate_manifest_entries_matched', '交付快照全部文件与运行时 review manifest 匹配，绑定对应 SOURCE。', 'collector'),
                         ev(events_path, 'seq 1..2176', '连续根事件和所有关联原生会话支持活动轨迹完整。')]}

intervals = sorted((time(a['submitted_at']), time(a['finished_at'])) for a in task_rows.values())
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(end, merged[-1][1])
    else:
        merged.append([start, end])
summary = {'wall_time_seconds': elapsed(RUN['started_at'], RUN['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
           'platform_wait_seconds': sum((b-a).total_seconds() for a, b in merged),
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage), 'token_usage_complete': True}
limitations = [
    '运行器 responded_at=null，虽然 turn_ended_at 已知，仍保留回复时间及响应耗时 null；run.status=finished 不替代回复。',
    '本地过程精确开始/结束边界未单独归档，采用原始成对工具动作边界记录；parameters.timing_basis 明示工具范围。需求分析采用实际读写事件，不采用外层节点时间。',
    'local_build.json.ran_at=12:36:30Z、local_test.json.ran_at=12:36:35Z 与原生调用分别在12:37:38.958Z、12:37:47.133Z发生的证据冲突，采用原生事件；基线 snapshot_generated_at 元数据也晚于实际返回，按原始调用取证。',
    '平台 task.json/timeline.json 的计划值不用于独立证明终态；提交、开始、终态只采用运行截止前实际返回的任务响应；观察时刻使用原生工具返回时间。',
    'sleep 精确起止无单独埋点，各 wait.started_at/finished_at=null；完成后请求秒数为下界，整个工具调用耗时为上界，不能当作精确 sleep 时长。',
    '六个 handler 的 execution_manifest.stdout_truncated=true；本次另归档的原生33会话保留全部843个成对调用/返回，77片段正文逐行核实无缺失，覆盖判定依据原生记录而非外层stdout摘要。',
    '平台 test 响应不带 deployment ID，使用发起前同服务/环境唯一部署的成功响应关联；实际 deployment URI保留。',
    '源码 SOURCE 只覆盖 src、pyproject.toml、uv.lock（排除 __pycache__）；文档、测试、context-replay 的一致性另由完整 review manifest 257条验证，不把归档指纹冒充运行时源码快照。',
    'Completion root usage 中 repair 行包含 initial 的累计统计；同会话不同turn重用resp_2，因此call_id用原始turn_id:response_id组合，按session_id+call_id去重；所有33会话与最终根统计逐字段对齐，不重复加turn总量。',
    '收集期间仅执行正式verify.py的五组独立探针；已保留原始本地CI日志，独立验收通过不补记运行时CI，也不创建任何平台任务。'
]
result = {'schema_version': 4, 'run': RUN, 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces, 'completion_interceptions': completion,
          'context_pressure': {'coverage': 'complete', 'verified_reads': context['verified'],
                               'reason': '对照正式manifest及各片段全部正文逐行核实77/77；每段首次取齐均在首次生产Edit（2026-11-27T12:20:19.725580236Z）前。早期context-015预读与后续实现会话重读按事实保留在原生日志，不以自述或哈希代替正文暴露。'},
          'requirement_checks': requirements, 'model_usage': usage, 'summary': summary, 'limitations': limitations}
Path(I['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': I['output_file'], 'attempts': len(attempts),
                  'waits_by_stage': {t['stage']: len(t['waits']) for t in wait_traces},
                  'max_wait_upper_seconds': max(w['upper_bound_seconds'] for t in wait_traces for w in t['waits']),
                  'model_usage_calls': len(usage), 'summary': {k:summary[k] for k in ['wall_time_seconds','platform_wait_seconds','total_tokens','token_usage_complete']}}, ensure_ascii=False))
