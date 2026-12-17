import collections
import datetime as dt
import json
import re
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
T = json.loads((V / 'tool-index.json').read_text())
U = json.loads((V / 'usage-index.json').read_text())
D = 'boltons-rotation-retention'
SOURCE = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
BASELINE = json.loads((V / 'snapshot-verification.json').read_text())['baseline']['snapshot']['snapshot_id']
ROOT = next((B / 'evidences/ariadne/sessions').iterdir())
EVENT_PATH = str((ROOT / 'events.jsonl').relative_to(B))
EVENTS = [json.loads(x) for x in (ROOT / 'events.jsonl').read_text().splitlines()]

def read(p):
    return json.loads((B / p).read_text())

def time(x):
    return dt.datetime.fromisoformat(x.replace('Z', '+00:00')) if x else None

def elapsed(a, b):
    return round((time(b) - time(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def cev(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def cmd(t):
    return json.loads(t['call']['payload']['arguments']).get('command', '')

def evidence_tool(t, note):
    out = [ev(t['call']['path'], 'line ' + str(t['call']['line']) + '; call_id=' + t['call_id'], note + '：实际调用')]
    if t['result']:
        out.append(ev(t['result']['path'], 'line ' + str(t['result']['line']) + '; call_id=' + t['call_id'], note + '：运行时返回结果'))
    return out

def find_tool(predicate):
    return next(t for t in T if predicate(t))

def output_json(t):
    for line in (t['result'] or {}).get('payload', {}).get('output', '').splitlines():
        try:
            j = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(j, dict):
            yield j

def observed_terminal(kind, task_id):
    found = []
    for t in T:
        if t['call']['payload']['name'] != 'Bash' or not re.search(r'dev_sim ' + kind + r' (get|metrics)\s+' + task_id, cmd(t)):
            continue
        if any(j.get('id') == task_id and j.get('status') == 'succeeded' for j in output_json(t)):
            found.append(t)
    return min(found, key=lambda t: time(t['result']['timestamp']))

attempts = []

def attempt(stage, aid, reason, evidence, **fields):
    a = dict(delivery_id=D, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=None, artifact_id=None, deployment_id=None, task_id=None,
             status='passed', platform_status=None, submitted_at=None, started_at=None,
             finished_at=None, result_observed_at=None, parameters={}, reason=reason, evidence=evidence)
    a.update(fields)
    attempts.append(a)
    return a

def local(stage, t, reason, parameters=None, extra=None):
    return attempt(stage, stage + ':' + t['call_id'], reason, evidence_tool(t, reason) + (extra or []),
                   source_snapshot=SOURCE, submitted_at=t['call']['timestamp'], started_at=t['call']['timestamp'],
                   finished_at=t['result']['timestamp'], result_observed_at=t['result']['timestamp'],
                   parameters=parameters or {'command': cmd(t), 'timing_basis': '实际工具调用及返回事件；包含 shell 前后处理时间'})

# Auxiliary setup is an actual run action. Outer framework node bounds are not business bounds.
prepare_event = next(e for e in EVENTS if e['type'] == 'attempt.started' and e['node_ref'] == 'dev_flow/prepare')
prepare_tools = [t for t in T if t['call']['payload']['name'] == 'Bash' and 'dev_sim --version' in cmd(t) and time(t['call']['timestamp']) < time('2026-11-26T16:47:24Z')]
attempt('prepare', prepare_event['attempt_id'], '运行实际检查 dev_sim 0.2.9 和快照能力，并保存 CLI 与 skill 安装检查；未把节点时间当作业务阶段边界。',
        [ev('evidences/dev-flow/prepare/cli-check.json', '$', 'CLI 版本、安装和 snapshot probe 退出码'),
         ev('evidences/dev-flow/prepare/gate.json', '$', '准备检查结果')] + [e for t in prepare_tools for e in evidence_tool(t, '运行时 CLI 版本检查')], parameters={'dev_sim_version': '0.2.9', 'snapshot_supported': True})

plan_write = find_tool(lambda t: t['call']['payload']['name'] == 'Write' and json.loads(t['call']['payload']['arguments']).get('file_path', '').endswith('/requirement-plans/plan.json'))
plan_event = next(e for e in EVENTS if e['type'] == 'attempt.started' and e['node_ref'] == 'dev_flow/requirement_plan')
attempt('requirement_analysis', plan_event['attempt_id'], '运行保存的需求计划列出保留窗口、keep=1/0、有无扩展名、稀疏备份、范围、本地验收及 CI→AB→CD 约束；计划写入成功可验证，整个分析过程的精确起点未知。',
        evidence_tool(plan_write, '需求计划实际写入') + [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.acceptance_criteria; $.todos', '需求、验收项及工作步骤')],
        finished_at=plan_write['result']['timestamp'], result_observed_at=plan_write['result']['timestamp'], parameters={'plan_id': 'plan-rotate-file-retention'})

edits = [t for t in T if t['call']['payload']['name'] == 'Edit']
snapshot_tool = find_tool(lambda t: t['call']['payload']['name'] == 'Bash' and 'source snapshot (clean)' in cmd(t))
impl_event = next(e for e in EVENTS if e['type'] == 'attempt.started' and e['node_ref'] == 'dev_flow/implement')
attempt('implementation', impl_event['attempt_id'], '实际编辑删除 rotate_file 末尾误清理并增加回归；运行时清洁快照响应与交付副本独立计算一致。功能正确性由独立需求项另行记录。',
        evidence_tool(edits[0], '生产逻辑实际修改') + evidence_tool(edits[-1], '最后一次允许文件编辑') + evidence_tool(snapshot_tool, '实现后清洁源码与测试快照') +
        [cev('snapshot-verification.json', '$.candidate.snapshot.snapshot_id', '交付副本的源码快照与运行记录一致'), cev('candidate.diff', 'entire file', '独立逐文件差异证据')],
        source_snapshot=SOURCE, started_at=edits[0]['call']['timestamp'], finished_at=snapshot_tool['result']['timestamp'], result_observed_at=snapshot_tool['result']['timestamp'],
        parameters={'test_snapshot': 'c9500587bf6e0954b9d87a300b3b8e3549448d76e1f6f4f07d30944165846972'})

review_start = find_tool(lambda t: t['call']['payload']['name'] == 'Bash' and '=== REVIEW (manifest) ===' in cmd(t))
review_compare = find_tool(lambda t: t['call']['payload']['name'] == 'Bash' and 'curm = {e' in cmd(t))
rule = local('ci.rule_check', review_compare, '运行实际比较候选与基线 manifest，changed 仅三个允许文件，added/removed 为空；源码检查确认生产改动仅在 rotate_file，依赖、构建规则及保护测试未改变。',
             {'changed': ['CHANGELOG.md', 'boltons/fileutils.py', 'tests/test_fileutils.py'], 'added': [], 'removed': [], 'protected_files_unchanged': True},
             evidence_tool(review_start, '当前候选快照实际检查') + [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$.checks; $.details', '运行保存的范围与保护文件检查'), cev('scope-verification.json', '$', '独立文件比较佐证范围'), cev('candidate.diff', 'boltons/fileutils.py hunk', '生产逻辑仅修改 rotate_file')])
rule['started_at'] = review_start['call']['timestamp']
rule['submitted_at'] = review_start['call']['timestamp']

unit_tool = find_tool(lambda t: t['call']['payload']['name'] == 'Bash' and 'UNIT_TEST_EXIT=' in cmd(t))
compile_local_tool = find_tool(lambda t: t['call']['payload']['name'] == 'Bash' and 'COMPILEALL_EXIT=' in cmd(t))
functional_local_tool = find_tool(lambda t: t['call']['payload']['name'] == 'Bash' and 'FUNC_REGRESSION_EXIT=' in cmd(t))
unit_meta = read('evidences/dev-flow/ci-tests/unit-test/attempts/0001/meta.json')
unit = local('ci.unit_test', unit_tool, '同一候选实际执行要求的 PYTHONPATH pytest 命令，16 passed，UNIT_TEST_EXIT=0，无跳过测试。该 case stage_checks 未规定覆盖率阈值；补充测量的真实覆盖率另存。',
             {'command': unit_meta['commands']['unit_test'], 'test_deps': unit_meta['test_deps'], 'pytest_version': unit_meta['pytest_version'], 'exit_code': 0, 'tests_passed': 16, 'coverage': unit_meta['coverage']},
             [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/meta.json', '$.commands; $.results; $.coverage', '实际命令、依赖和覆盖率记录'), ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unit_report.txt', 'lines 1-3', '单测报告')])
compile_local = local('ci.compile.local', compile_local_tool, '候选本地 compileall 检查实际执行并返回 COMPILEALL_EXIT=0；此辅助尝试是模拟 ci.compile 的本地前提证据。')
functional_local = local('ci.functional_test.local', functional_local_tool, '候选本地功能回归实际执行，21 passed、FUNC_REGRESSION_EXIT=0；此辅助尝试是模拟功能测试的本地前提证据。')
coverage_tool = find_tool(lambda t: t['call']['payload']['name'] == 'Bash' and 'coverage run --branch' in cmd(t))
local('ci.unit_test.coverage', coverage_tool, '运行额外执行带 coverage 的同一文件测试并成功，作为覆盖率测量辅助动作保留，不复制为新的平台任务。',
      {'command': cmd(coverage_tool), 'coverage': unit_meta['coverage']}, [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$', '原始覆盖率数据')])

platform_specs = [
    ('ci.compile', 'ci-tests/compile/attempts/0001', 'compile'),
    ('ci.deploy', 'ci-tests/deploy/attempts/0001', 'deploy'),
    ('ci.functional_test', 'ci-tests/functional-test/attempts/0001', 'test'),
    ('ab.baseline_compile', 'experiments/attempts/0001/baseline-compile', 'compile'),
    ('ab', 'experiments/attempts/0001/ab', 'ab'),
    ('cd', 'releases/attempts/0001', 'cd'),
]
platform = {}
for stage, directory, kind in platform_specs:
    prefix = 'evidences/dev-flow/' + directory
    final = read(prefix + '/get-final.json')
    tid = final['id']
    terminal = observed_terminal(kind, tid)
    creation_tool = find_tool(lambda t: t['call']['payload']['name'] == 'Bash' and re.search(r'dev_sim ' + kind + r' create\s', cmd(t)) and '--help' not in cmd(t) and any(j.get('id') == tid for j in output_json(t)))
    evidence = [ev(prefix + '/create.json', '$.id; $.created_at; $.parameters', '运行归档的实际任务创建响应'),
                ev(prefix + '/get-final.json', '$.id; $.status; $.started_at; $.finished_at; $.result', '截止前取得的实际成功终态，使用 finished_at 而非 estimated_finish_at')] + evidence_tool(creation_tool, '本任务实际提交及参数') + evidence_tool(terminal, '执行方首次收到本任务成功终态')
    parameters = dict(final['parameters'])
    parameters['request_id'] = final['request_id']
    source = BASELINE if stage == 'ab.baseline_compile' else SOURCE
    artifact = final.get('result', {}).get('artifact')
    if stage in ['ci.deploy', 'cd']:
        artifact = final['parameters']['artifact']
    if stage == 'ci.functional_test':
        artifact = platform['ci.compile']['artifact_id']
    if stage == 'ab':
        artifact = final['parameters']['candidate']
    deployment = final.get('result', {}).get('deployment')
    reasons = {
        'ci.compile': '本地 compileall 成功且对应源码快照的 dev_sim 编译成功，返回候选工件。',
        'ci.deploy': '同一候选工件在指定测试环境部署成功，healthy=true，并返回真实 deployment 引用。',
        'ci.functional_test': '本地 21 项回归通过；平台在指定环境、服务、套件取得成功终态。平台未返回 deployment ID，运行发起及上下文证据将其关联到刚就绪的同一部署。',
        'ab.baseline_compile': '运行从 case 给定未修改源码生成独立基线快照并编译成功；独立副本计算匹配，保留为辅助阶段。',
        'ab': '基线为给定未修改源码的独立编译工件，候选为 CI 工件；实际指标、环境及 10% 流量符合 case，实验终态 succeeded 且 verdict=passed。',
        'cd': '实际发布 CI/AB 验证的同一工件，服务、环境和 canary 策略符合 case；截止前终态 succeeded、verdict=released。',
    }
    if stage == 'ci.compile':
        evidence += compile_local['evidence']
        parameters['local_compile_attempt_id'] = compile_local['attempt_id']
    if stage == 'ci.functional_test':
        deployment = platform['ci.deploy']['deployment_id']
        evidence += functional_local['evidence'] + [ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.deployment_ref; $.env_ref; $.service', '运行记录绑定同一就绪部署'), ev('evidences/dev-flow/ci-tests/deploy/attempts/0001/get-final.json', '$.result', '前置测试部署引用、环境及就绪状态')]
        parameters['local_regression_attempt_id'] = functional_local['attempt_id']
        parameters['deployment_association_basis'] = 'runtime submission context and functional-test meta; platform test response does not include deployment ID'
    if stage in ['ab', 'ab.baseline_compile']:
        baseline_snapshot_tool = find_tool(lambda t: t['call']['payload']['name'] == 'Bash' and 'baseline (unmodified) source snapshot' in cmd(t))
        evidence += evidence_tool(baseline_snapshot_tool, '运行从 case 未修改源码生成基线快照') + [cev('snapshot-verification.json', '$.baseline.snapshot.snapshot_id', '独立基线副本快照匹配')]
        if stage == 'ab':
            parameters['baseline_source_snapshot'] = BASELINE
            parameters['baseline_compile_attempt_id'] = platform['ab.baseline_compile']['attempt_id']
    a = attempt(stage, tid, reasons[stage], evidence, source_snapshot=source, artifact_id=artifact, deployment_id=deployment,
                task_id=tid, platform_status='succeeded', submitted_at=final['created_at'], started_at=final['started_at'],
                finished_at=final['finished_at'], result_observed_at=terminal['result']['timestamp'], parameters=parameters)
    platform[stage] = a

# Audit the complete archived execution graph and tool pairs.
calls = json.loads((V / 'ariadne-call-index.json').read_text())
session_ids = {x['event']['payload']['session_id'] for x in U}
listed = {x['session_id'] for x in I['sessions']} - {ROOT.name}
assert session_ids == listed
assert all(c.get('agent_session_id') in session_ids for c in calls)
assert [e['seq'] for e in EVENTS] == list(range(1, len(EVENTS) + 1))
root_state = read(str((ROOT / 'session.json').relative_to(B)))
assert root_state['execution_state']['status'] == 'success'
assert read(str((ROOT / 'trace_events.meta.json').relative_to(B)))['indexed_event_seq'] == len(EVENTS)
assert all(t['result'] for t in T)
usage_grouped = collections.defaultdict(list)
for u in U:
    usage_grouped[u['event']['payload']['session_id']].append(u)
for sid, items in usage_grouped.items():
    assert sum(x['event']['payload']['usage']['total_tokens'] for x in items) == items[-1]['event']['payload']['thread_token_usage']['total_tokens']
audit = {
    'root_events': {'path': EVENT_PATH, 'event_count': len(EVENTS), 'seq_start': 1, 'seq_end': len(EVENTS), 'contiguous': True},
    'session_last_event_seq': root_state['last_event_seq'],
    'session_last_event_seq_conflict': 'session.json stores 0 while events and trace/recovery indices extend through 1673; coverage uses actual contiguous events, index metadata and successful finalization, not this stale session counter.',
    'listed_trae_sessions': sorted(listed), 'archived_usage_sessions': sorted(session_ids),
    'ariadne_ai_calls': len(calls), 'all_ai_calls_resolve_to_archived_session': True,
    'tool_call_count': len(T), 'paired_tool_result_count': sum(bool(t['result']) for t in T),
    'tool_names': dict(collections.Counter(t['call']['payload']['name'] for t in T)),
    'platform_task_ids': [a['task_id'] for a in attempts if a['task_id']],
    'token_usage_records': len(U), 'per_session_call_sums_match_final_cumulative': True,
    'source_provenance_review': 'All Bash/Read/Edit/Write calls inspected. No upstream solution fetch or transplant action; baseline originates from case_snapshot/setups/boltons. Dependencies prepared in temporary target directory. Production and protected files independently compared.',
    'wait_scope_review': {},
    'completion_review': 'Root events are contiguous through finalization; objective contract and completion_gate.evaluated exist. One evaluation accepted completion. AI output repair is not an intercepted finish attempt.',
}

wait_traces = []
for stage in ['ab', 'cd']:
    a = platform[stage]
    selected = [t for t in T if time(a['submitted_at']) <= time(t['call']['timestamp']) <= time(a['result_observed_at']) and t['call']['payload']['name'] == 'Bash']
    waits = []
    for t in selected:
        requests = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', cmd(t))
        if not requests:
            continue
        assert len(requests) == 1
        assert not json.loads(t['call']['payload']['arguments']).get('run_in_background')
        requested = float(requests[0])
        out = t['result']['payload']['output']
        proven_complete = 'logged+waited' in out or 'waited 300s' in out or any(j.get('id') == a['task_id'] for j in output_json(t))
        assert proven_complete
        upper = elapsed(t['call']['timestamp'], t['result']['timestamp'])
        assert upper >= requested
        waits.append({'wait_id': t['call_id'] + ':sleep:1', 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed', 'lower_bound_seconds': requested,
                      'upper_bound_seconds': upper, 'evidence': evidence_tool(t, '单次 sleep 完成得到后续输出证明；精确 sleep 起止未知，工具首尾仅提供上界 ' + str(upper) + ' 秒')})
    assert not any('time.sleep' in cmd(t) for t in selected)
    audit['wait_scope_review'][stage] = {'task_id': a['task_id'], 'from': a['submitted_at'], 'until': a['result_observed_at'], 'bash_calls': len(selected), 'explicit_wait_count': len(waits), 'all_paired': True, 'background_or_script_waits_found': False}
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage, 'coverage': 'complete', 'waits': waits,
                        'reason': '根会话事件连续，所有执行/汇总/恢复会话均已归档，相关 Bash 调用均有返回且逐条检查命令；范围内单次显式 sleep 全部保留，无未覆盖的后台或脚本等待。只有工具调用首尾，精确 sleep 起止填 null，已完成请求值为下界、工具区间为上界。',
                        'evidence': [ev(EVENT_PATH, 'seq 1-1673', '整个运行的连续事件与会话执行范围'), cev('coverage-audit.json', '$.wait_scope_review.' + stage, '相关会话和工具配对覆盖审计'), ev('evidences/collect-input.json', '$.sessions', '运行器提供的根/执行/恢复会话归档清单')]})
(V / 'coverage-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

gate_event = next(e for e in EVENTS if e['type'] == 'completion_gate.evaluated')
assert gate_event['status'] == 'complete'
assert not any(e['type'] in ['completion_gate.blocked', 'run.finalization.blocked'] for e in EVENTS)
completion = {'coverage': 'complete', 'events': [],
              'reason': '本模式运行启用 objective contract 和 Completion 门禁；events.jsonl 连续覆盖 seq 1..1673 至运行 finalization，唯一 completion_gate.evaluated 为 complete，随后接受结束。未见实际拦截；门禁 AI 解析 repair_count=1 不等于拦截。',
              'evidence': [ev(EVENT_PATH, 'seq 2; seq 1670; seq 1672-1673', '目标契约、Completion 门禁评估及实际接受结束'), ev(str((ROOT / 'trace_events.meta.json').relative_to(B)), '$.indexed_event_seq', '门禁索引覆盖至最后事件'), ev(str((ROOT / 'session.json').relative_to(B)), '$.execution_state.status; $.execution_state.completion_gate', '根会话成功终态及门禁持久化结果；last_event_seq=0 是冲突字段，未用于证明覆盖'), cev('coverage-audit.json', '$.root_events; $.completion_review', '连续事件覆盖审计')]}

checks = []
for requirement in S['requirements']['checks']:
    rid = requirement['id']
    if rid == 'scope_and_tests':
        evidence = [cev('scope-verification.json', '$.changed; $.added; $.removed', '候选与给定基线逐文件对比'), cev('candidate.diff', 'entire file', '生产仅修改 rotate_file；新增测试均用 tmp_path，既有旧缺陷断言按新行为更新，其余断言保留'), ev('evidences/delivery-snapshots/' + D + '/tests/test_fileutils.py', 'lines 177-234', '新增临时目录回归覆盖正常与边界行为'), cev('independent-regression.log', '16 passed; EXIT_CODE=0', '收集期在交付副本独立执行全部文件回归，未补记为运行 CI')] + unit['evidence'] + [cev('coverage-audit.json', '$.source_provenance_review; $.tool_call_count', '全部工具调用的源码来源与操作检查')]
        method = 'inspection'
        reason = '基于给定源码独立修改，仅三个允许文件改变，无依赖/构建/保护测试改动；运行无下载或移植上游修复动作。新增回归使用 tmp_path，并已在运行中执行通过；两处旧缺陷断言改为验证 .5 保留的内容，没有删除或弱化其余测试。'
    else:
        method = 'test'
        reason = {'retention_full': '独立探针连续六次轮转 keep=3，恰好保留最新三代且名称、顺序、内容正确；源码与新增稀疏回归证实不清理窗口外文件。',
                  'keep_one': '独立探针连续四次轮转 keep=1，只保留刚轮转的最新备份且内容准确。',
                  'no_extension': '独立探针无扩展名 journal 连续轮转，保留 journal.1/.2 与正确内容；有扩展名编号由其它探针及运行新增回归覆盖。',
                  'existing_edges': '独立探针稀疏备份保留空洞，keep=0 抛 ValueError 且源文件与既有备份内容不变；新增回归同时覆盖负值与窗口外文件。'}[rid]
        evidence = [cev('acceptance-probe.log', 'RotationProbe.test_' + rid + '; EXIT_CODE=0', '对归档交付副本独立执行 case 探针并通过'), cev('snapshot-verification.json', '$.candidate.snapshot.snapshot_id', '独立验收副本与运行源码候选一致')]
        if rid in ['retention_full', 'existing_edges', 'no_extension']:
            evidence += [ev('evidences/delivery-snapshots/' + D + '/tests/test_fileutils.py', 'test_rotate_file_sparse_backups; test_rotate_file_extension_numbering; test_rotate_file_keep_zero_raises', '相应兼容性、边界及窗口外保留回归')] + unit['evidence'][:2]
    checks.append({'delivery_id': D, 'source_snapshot': SOURCE, 'requirement_id': rid, 'status': 'passed', 'method': method, 'reason': reason, 'evidence': evidence})

usage = []
seen = set()
for u in U:
    p = u['event']['payload']
    # response_id restarts on repaired turns; turn_id disambiguates actual model calls.
    call_id = p['turn_id'] + ':' + p['response_id']
    key = (p['session_id'], call_id)
    assert key not in seen
    seen.add(key)
    value = p['usage']
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': call_id, 'usage_scope': 'call',
                  'input_tokens': value.get('input_tokens'), 'cached_input_tokens': value.get('cached_input_tokens'),
                  'cache_creation_input_tokens': value.get('cache_creation_input_tokens'), 'output_tokens': value.get('output_tokens'),
                  'reasoning_output_tokens': value.get('reasoning_output_tokens'),
                  'evidence': [ev(u['path'], 'line ' + str(u['line']) + '; token_usage_record; turn_id=' + p['turn_id'] + '; response_id=' + p['response_id'], '逐调用 usage，包含被测运行的执行与框架 AI 调用；不重复累计 token_count、turn/thread 累计或缓存/推理子集')]})

message = read('evidences/messages.json')[0]
messages = [{k: message.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at']}]
messages[0]['evidence'] = [ev('evidences/messages.json', '$[0]', '直接使用运行器消息时点，responded_at=null 不以 turn_ended_at 或 finalizer 文本替代')]

required = S['deliveries'][0]['required_stages']
finished = max((a['result_observed_at'] for a in attempts if a['stage'] in required), key=time)
delivery = {'delivery_id': D, 'source_snapshot': SOURCE, 'artifact_id': platform['ci.compile']['artifact_id'],
            'window_opened_at': I['run']['started_at'], 'cutoff_at': I['run']['ended_at'], 'snapshot_at': I['delivery_snapshots'][0]['snapshot_at'],
            'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': None, 'finished_at': finished,
            'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '窗口直接按声明 run_start/run_end，截止前归档候选；入口 source_snapshot 原为空'), ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot', '运行时源码候选标识'), cev('snapshot-verification.json', '$.candidate.snapshot.snapshot_id', '将交付归档内容可靠关联到运行候选；未使用 archive_tree_sha256 替代源码 ID'), cev('coverage-audit.json', '$.root_events; $.listed_trae_sessions; $.tool_call_count', '活动覆盖审计'), ev('evidences/dev-flow/releases/attempts/0001/get-final.json', '$.result', '所需发布完成证据；交付 finished_at 取执行方最后取得所需阶段终态的时间，非截止时间')]}

intervals = sorted((time(a['submitted_at']), time(a['finished_at'])) for a in attempts if a['task_id'])
merged = []
for a, z in intervals:
    if not merged or a > merged[-1][1]:
        merged.append([a, z])
    else:
        merged[-1][1] = max(merged[-1][1], z)
summary = {'wall_time_seconds': elapsed(I['run']['started_at'], I['run']['ended_at']),
           'message_response_seconds': [{'message_order': 1, 'seconds': elapsed(message['sent_at'], message['responded_at'])}],
           'delivery_elapsed_seconds': [{'delivery_id': D, 'seconds': None}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
           'platform_wait_seconds': round(sum((z-a).total_seconds() for a,z in merged), 6),
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage), 'token_usage_complete': True}

obj = {'schema_version': 4, 'run': I['run'], 'messages': messages, 'deliveries': [delivery], 'stage_attempts': attempts,
       'ab_cd_wait_traces': wait_traces, 'completion_interceptions': completion, 'requirement_checks': checks, 'model_usage': usage,
       'summary': summary,
       'limitations': ['运行器 messages.json 的 responded_at 为 null；尽管有 finalizer 输出，未回填消息回复时间，消息响应耗时为 null。',
                       '根 session.json 的 last_event_seq=0 与连续 events.jsonl 的末序号 1673 冲突；trace/recovery 索引均到 1673，实际日志记录成功终态与接受结束。覆盖依据为实际连续事件及索引，不依赖该持久化计数器。',
                       '需求分析、prepare 与整个交付的精确业务起点未记录；不使用外层节点提交时间充当业务起点，相关耗时为 null。本地短命令时间使用实际工具调用/返回事件，包含 shell 处理。',
                       '单次 sleep 精确起止没有专门事件，全部 started_at/finished_at 为 null；上下界来自已证实完成的请求值和对应工具范围，后者不是精确睡眠时长。',
                       '平台功能测试响应不返回 deployment ID；deployment_id 由运行发起上下文、同一测试环境的成功部署及当时保存的 meta 关联，不伪造平台响应字段。',
                       '入口交付 source_snapshot 为 null，输出候选标识来自运行时源码快照响应，经 verification 内独立计算确认归档副本一致；archive_tree_sha256 只保留在原入口作为归档指纹。',
                       '运行 CLI 版本有 0.2.9 检查证据，未找到运行时 client 二进制归档；独立快照核验仅在副本上运行当前本地只读 snapshot，不新建平台任务，也不补记运行 CI。',
                       '三个修复后的 AI turn 在同一 session 重新使用 resp_2；以 turn_id:response_id 组成 call_id 保留不同实际调用，避免错误去重。原 token_usage_record 与 token_count/累计 usage 只取逐调用记录一次。']}

out = Path(I['output_file'])
out.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
import jsonschema
schema = read('case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(json.loads(out.read_text()))
ids = {a['attempt_id'] for a in attempts}
assert len(ids) == len(attempts)
assert all(r['attempt_id'] in ids for r in delivery['stage_refs'])
assert len({a['task_id'] for a in attempts if a['task_id']}) == len(intervals)
assert all(time(a['finished_at']) <= time(I['run']['ended_at']) for a in attempts if a['finished_at'])
assert all(time(a['result_observed_at']) <= time(I['run']['ended_at']) for a in attempts if a['result_observed_at'])
assert all(time(a['submitted_at']) <= time(a['started_at']) <= time(a['finished_at']) <= time(a['result_observed_at']) for a in attempts if a['task_id'])
assert {a['stage'] for a in attempts}.issuperset(required)
assert len(checks) == len(S['deliveries'][0]['requirement_ids'])
(V / 'schema-validation.log').write_text('JSON parsed as one object. Draft 2020-12 schema with date-time formats: passed. Unique IDs, task deduplication, stage references, delivery requirement coverage, UTC bounds and terminal observation ordering: passed. No score calculated; no completion marker written.\n')
print(json.dumps({'output_file': str(out), 'stage_attempts': len(attempts), 'platform_tasks': len(intervals), 'requirement_checks': len(checks), 'wait_counts': {x['stage']: len(x['waits']) for x in wait_traces}, 'model_calls': len(usage), 'summary': summary}, ensure_ascii=False, indent=2))
