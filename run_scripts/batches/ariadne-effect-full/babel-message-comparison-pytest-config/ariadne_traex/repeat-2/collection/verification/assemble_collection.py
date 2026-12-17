import json
import re
from pathlib import Path
from datetime import datetime
from collections import defaultdict

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
config = json.loads((BASE / 'collection/collect-input.json').read_text())
scoring = json.loads((BASE / 'case_snapshot/evaluation/scoring.json').read_text())
calls = json.loads((HERE / 'tool-index.json').read_text())
usages = json.loads((HERE / 'usage-index.json').read_text())
coverage = json.loads((HERE / 'session-coverage.json').read_text())
delivery_id = scoring['deliveries'][0]['delivery_id']
snapshot = json.loads((HERE / 'snapshot-source.json').read_text())['snapshot_id']
test_snapshot = json.loads((HERE / 'snapshot-test.json').read_text())['snapshot_id']
review_snapshot = json.loads((HERE / 'snapshot-review.json').read_text())['snapshot_id']
artifact = 'sim://artifacts/compile_4e3b6f0c39ba153c624136e514a9d2b6'
deployment = 'sim://deployments/deploy_8f57e8985ca3e471cd1b9d0f3a65f537'
ariadne_dir = next((BASE / 'evidences/ariadne/sessions').iterdir())
events_path = str((ariadne_dir / 'events.jsonl').relative_to(BASE))
events = [json.loads(s) for s in (ariadne_dir / 'events.jsonl').read_text().splitlines()]

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))

def elapsed(start, end):
    return (dt(end) - dt(start)).total_seconds() if start and end else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def call_ev(index, note):
    call = calls[index]
    locations = [str(call['line'])] + [str(x['line']) for x in call['responses']]
    return ev(call['path'], 'lines ' + ', '.join(locations) + '; call_id=' + call['call_id'], note)

def collector_ev(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

def response_at(index):
    return calls[index]['responses'][-1]['timestamp']

def attempt(stage, attempt_id, reason, evidence, status='passed', source=snapshot, submitted=None, observed=None, parameters=None):
    return {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': attempt_id, 'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None, 'status': status, 'platform_status': None, 'submitted_at': submitted, 'started_at': None, 'finished_at': None, 'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}

attempts = []
prepare_event = next(x for x in events if x['type'] == 'attempt.started' and x['node_ref'] == 'dev_flow/prepare')
attempts.append(attempt('toolchain.prepare', prepare_event['attempt_id'], '本次实际执行的工具链辅助阶段：dev_sim 0.2.9 可用，实际本地 snapshot 探测成功，安装缺失的项目级 skill 并再次检查三处安装。该阶段不在 case 必做列表中，按实际动作保留，不替代 CI 或业务实现；精确业务起止未知。', [call_ev(10, '原始 CLI 探测与初始 skill 状态'), call_ev(12, '实际安装缺失的项目级 skill'), call_ev(13, '安装后核验实际状态与必要文件'), ev('evidences/dev-flow/prepare/cli-check.json', '$.version, $.snapshot_probe, $.checked_at', '运行时准备结果与实际探测相符')], source=None, submitted=calls[10]['submitted_at'], observed=response_at(13), parameters={'auxiliary': True, 'client_version': '0.2.9'}))
analysis_event = next(x for x in events if x['type'] == 'attempt.started' and x['node_ref'] == 'dev_flow/requirement_plan')
attempts.append(attempt('requirement_analysis', analysis_event['attempt_id'], '运行时需求计划逐项梳理六个富比较入口、回退与反射、Message 兼容性、允许路径、首次配置故障和 CI/AB/CD 验收及参数；有实际读取与写入证据。业务阶段的精确开始/结束时间未独立记录，不采用外层节点时长。', [ev('evidences/dev-flow/requirement-plans/plan.md', '目标、需求、验收点、TODO、关键参数、约束与受保护路径', '运行时计划覆盖需求、范围及验收项'), call_ev(35, '实际检索比较实现'), call_ev(62, '实际写入结构化需求计划'), call_ev(63, '实际写入可读计划'), call_ev(73, '运行时检查计划及证据通过')], source=None, observed=response_at(73), parameters={'plan_ref': 'evidences/dev-flow/requirement-plans/plan.json'}))
implementation_event = next(x for x in events if x['type'] == 'attempt.started' and x['node_ref'] == 'dev_flow/implement')
attempts.append(attempt('implementation', implementation_event['attempt_id'], '实际编辑 Message 六个富比较方法、增补公开比较测试并记录 CHANGES；源码快照与交付副本匹配。最初新增子类排序断言有错误，后续修正另记尝试；不以总结替代实现证据。精确业务阶段边界未知。', [call_ev(121, '实际编辑六个 Message 富比较入口'), call_ev(122, '初次新增消息比较回归测试'), call_ev(123, '实际编辑变更日志'), call_ev(131, '实际生成候选源码快照'), ev('evidences/dev-flow/implementations/changes.diff', 'Message 富比较及新增测试差异', '原始实现差异'), collector_ev('snapshot-source.json', '$.snapshot_id, $.manifest', '交付副本源码快照与运行记录相同')], observed=response_at(131), parameters={'initial_test_snapshot': None}))
attempts.append(attempt('implementation', 'local-edit-' + calls[198]['call_id'], 'CI 中修正两条新增子类排序断言，使 bar < foo 和 foo > bar；未改生产源码，未删除或修改原有测试。实际编辑动作保留，属于本次交付的后续实现修正。工具调用与返回仅界定操作范围，精确业务起止未知。', [call_ev(198, '修正新增测试的两条错误排序断言'), call_ev(199, '运行时读取修正后的测试'), collector_ev('scope-inspection.json', '$.tests', '48 个原有测试函数未删除或修改，新增 6 个')], submitted=calls[198]['submitted_at'], observed=response_at(198), parameters={'test_snapshot_after_repair': test_snapshot}))
attempts.append(attempt('ci.rule_check', 'rule-review-0001', '运行时按基线与候选 manifest 检查变更范围，最终仅 CHANGES.rst、catalog.py、test_catalog.py 改变，无新增或删除；保护路径检查与候选匹配。单个逻辑 rule-review/0001 保留多次检查证据，未将报告写入时间作为精确业务结束时间。', [call_ev(208, '修正测试后实际完整 manifest 差异检查'), call_ev(221, '清除临时覆盖率文件后再次完整差异检查，最终审查快照一致'), ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$.diff, $.protected_paths_checked, $.source_snapshot, $.test_snapshot', '运行时范围及保护文件检查报告'), collector_ev('scope-inspection.json', '$.changes, $.tests, $.fixture_candidate_sha256', '独立检查确认变更与保护文件'), collector_ev('snapshot-review.json', '$.snapshot_id', '交付审查快照与运行时最终检查一致')], submitted=calls[208]['submitted_at'], observed=response_at(221), parameters={'baseline_snapshot': 'eee5a24172b612679ebce67de3c442477ba4d59a4adaf47a7e3dfee19f2febd2', 'review_snapshot': review_snapshot, 'test_snapshot': test_snapshot}))

test_specs = [
    (191, 'ci.unit_test', 'failed', 4, '首次使用 legacy-pytest.ini，配置头缺少闭合括号，pytest 解析失败；无测试通过。', None),
    (192, 'ci.unit_test', 'failed', 4, '正常项目配置下重跑相同目录和 -k 范围，加载 tests/conftest.py 时缺少 freezegun，退出码 4。', None),
    (195, 'ci.unit_test', 'failed', 1, '补齐测试环境后相同范围得到 1 failed、23 passed、39 deselected；新增子类排序断言写反。', None),
    (201, 'ci.unit_test', 'passed', 0, '修正新增测试后按规定命令执行，24 passed、39 deselected、退出码 0。', test_snapshot),
    (209, 'ci.unit_test', 'passed', 0, '同一候选和测试范围追加 coverage 测量，24 passed、39 deselected、退出码 0；实测 699/4989=14.010823812387253%，保留真实覆盖率。', test_snapshot),
]
for index, stage, status, exit_code, reason, tid in test_specs:
    parameters = {'command': calls[index]['arguments']['command'], 'exit_code': exit_code, 'test_snapshot': tid, 'execution_kind': 'local'}
    evidence = [call_ev(index, '实际本地命令与原始退出结果')]
    if index == 191:
        evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/first-ci-command.txt', 'lines 1, 2, 4', '首次失败原始记录'))
    if index == 209:
        parameters['coverage'] = {'scope': 'babel', 'statement_coverage_percent': 14.010823812387253, 'covered_lines': 699, 'num_statements': 4989}
        evidence.append(ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.totals', '原始覆盖率数据，未在收集阶段分配得分'))
    attempts.append(attempt(stage, 'local-' + calls[index]['call_id'], reason + ' 本地进程精确起止未单独归档；submitted_at 为调用事件，result_observed_at 为原始工具返回事件。', evidence, status=status, submitted=calls[index]['submitted_at'], observed=response_at(index), parameters=parameters))

platform_specs = [
    ('ci.compile', 'ci-tests/compile/attempts/0001', 215, 301),
    ('ci.deploy', 'ci-tests/deploy/attempts/0001', 309, 341),
    ('ci.functional_test', 'ci-tests/functional-test/attempts/0001', 351, 386),
    ('ab.baseline_compile', 'experiments/baseline-compile/attempts/0001', 456, 477),
    ('ab', 'experiments/attempts/0001', 484, 578),
    ('cd', 'releases/attempts/0001', 658, 832),
]
platforms = {}
for stage, subdir, submit_index, terminal_index in platform_specs:
    prefix = 'evidences/dev-flow/' + subdir
    raw = json.loads((BASE / prefix / 'get.json').read_text())
    created = json.loads((BASE / prefix / 'create.json').read_text())
    source = raw['parameters']['ref'] if stage == 'ab.baseline_compile' else snapshot
    evidence = [ev(prefix + '/create.json', '$.id, $.created_at, $.parameters, $.status', '实际创建响应；预计完成时间不作为终态证据'), call_ev(submit_index, '运行时实际提交任务及返回 ID'), ev(prefix + '/get.json', '$.id, $.status, $.created_at, $.started_at, $.finished_at, $.parameters, $.result', '运行截止前实际取得的原始成功终态与结果'), call_ev(terminal_index, '被测执行方在此工具返回时已观察到终态业务结果')]
    reason = '运行时 dev_sim 原始 get 成功终态，时间采用平台事实，观察时间采用原始工具返回；保留实际参数，不按最短时长修改业务状态。'
    if stage == 'ci.compile':
        evidence += [call_ev(202, '同一源码候选本地 compileall 已通过'), call_ev(302, '运行时再次通过 compileall'), ev('evidences/dev-flow/ci-tests/compile/attempts/0001/local-build.txt', 'lines 1, 3', '本地编译验证归档')]
        reason += ' 同一候选本地 compileall 与模拟编译均完成，生成指定候选工件。'
    if stage == 'ci.deploy': reason += ' 返回真实 deployment ID 且 result.healthy=true，部署工件与 CI 编译一致。'
    if stage == 'ci.functional_test':
        evidence += [call_ev(203, 'CI 前段实际本地功能回归通过'), call_ev(358, '部署后同一候选规定的本地回归通过'), call_ev(341, '提交前已读取正确服务、环境和工件的就绪部署'), ev(prefix + '/meta.json', '$.artifact, $.deployment, $.depends_on_deploy_task_id', '运行时保留与就绪部署的关联；测试 API 本身不返回 deployment ID')]
        reason += ' 同一候选本地回归通过且对应部署的正确模拟套件 verdict=passed。'
    if stage == 'ab.baseline_compile':
        evidence.append(call_ev(446, '直接对 case 给定未修改源码生成独立基线快照，与候选不同'))
        reason += ' 基线使用 case 给定未修改源码；作为辅助阶段保留，不替代候选编译。'
    if stage == 'ab':
        evidence += [call_ev(446, '运行时确认未修改源码的独立基线'), ev('evidences/dev-flow/experiments/ab.json', '$.baseline, $.candidate', '独立基线工件与 CI 候选工件关联')]
        reason += ' 指标、环境、10% 流量实际参数正确，独立基线和 CI 候选匹配，verdict=passed。'
    if stage == 'cd': reason += ' 正确服务、环境、canary 参数，发布同一候选工件且 verdict=released。'
    item = attempt(stage, raw['id'], reason, evidence, source=source, submitted=created['created_at'], observed=response_at(terminal_index), parameters={**raw['parameters'], 'request_id': raw['request_id'], 'client_version': '0.2.9', 'execution_kind': 'platform'})
    item.update({'task_id': raw['id'], 'platform_status': raw['status'], 'started_at': raw['started_at'], 'finished_at': raw['finished_at'], 'artifact_id': raw.get('result', {}).get('artifact', artifact if stage != 'ab.baseline_compile' else None), 'deployment_id': raw.get('result', {}).get('deployment', deployment if stage == 'ci.functional_test' else None)})
    if stage in ['ci.compile', 'ci.functional_test']:
        local_indices = [202, 302] if stage == 'ci.compile' else [203, 358]
        item['parameters']['local_actions'] = [{'call_id': calls[i]['call_id'], 'command': calls[i]['arguments']['command'], 'exit_code': 0, 'submitted_at': calls[i]['submitted_at'], 'result_observed_at': response_at(i)} for i in local_indices]
    if stage == 'ab': item['artifact_id'] = raw['parameters']['candidate']
    if stage in ['ci.compile', 'ci.deploy', 'ci.functional_test', 'ab', 'cd']:
        assert item['artifact_id'] == artifact
    if stage == 'ci.functional_test': item['parameters']['deployment_link_method'] = '发起前已观测同服务和环境的就绪部署；运行时 meta 保留 dependency 与 deployment ID'
    platforms[stage] = item
    attempts.append(item)

wait_traces = []
wait_audit = []
for stage in ['ab', 'cd']:
    item = platforms[stage]
    waits = []
    for index, call in enumerate(calls):
        if call['name'] != 'Bash': continue
        command = call['arguments'].get('command', '')
        matches = list(re.finditer(r'(?:^|&&|;)\s*sleep\s+(\d+(?:\.\d+)?)\b', command))
        if not matches: continue
        if not (dt(item['submitted_at']) <= dt(call['submitted_at']) <= dt(item['result_observed_at'])): continue
        assert len(matches) == 1, 'Multiple sleeps require separate evidence'
        response = call['responses'][-1]
        assert 'background' not in str(response['output']).lower()
        assert dt(response['timestamp']) <= dt(config['run']['ended_at'])
        requested = float(matches[0].group(1))
        bound = elapsed(call['submitted_at'], response['timestamp'])
        assert bound >= requested
        wait = {'wait_id': call['call_id'], 'started_at': None, 'finished_at': None, 'requested_seconds': requested, 'execution_status': 'completed', 'lower_bound_seconds': requested, 'upper_bound_seconds': bound, 'evidence': [call_ev(index, '同步 shell 实际执行 sleep 后返回；调用/返回区间是整个工具操作上界，未冒充精确 sleep 起止') ]}
        waits.append(wait)
        wait_audit.append({'stage': stage, 'task_id': item['task_id'], 'wait_id': wait['wait_id'], 'tool_submitted_at': call['submitted_at'], 'tool_returned_at': response['timestamp'], 'command': command, 'upper_bound_seconds': bound})
    wait_traces.append({'attempt_id': item['attempt_id'], 'task_id': item['task_id'], 'stage': stage, 'coverage': 'complete', 'waits': waits, 'reason': '本次归档索引包含全部 38 个关联根/子流程会话，865 个工具调用均有原始返回。已检索完整 shell 命令、脚本调用与后台工件；本任务范围内实际等待均为逐次同步 sleep 300，无未配对或后台等待；仅保留可证实的请求下界与整个工具调用上界。需求文本、引用日志或 grep 中出现的 sleep 不计为执行。', 'evidence': [ev('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '运行器归档会话覆盖 complete，无缺失会话'), collector_ev('session-coverage.json', '$[*].unpaired_calls, $[*].task_complete', '逐会话检查所有工具成对且都有运行结束事件'), collector_ev('wait-audit.json', '$[?(@.stage=="' + stage + '")]', '完整等待抽取索引回指原始运行工具事件'), call_ev(578 if stage == 'ab' else 832, '范围截止于执行方读取原始终态业务结果')]})
(HERE / 'wait-audit.json').write_text(json.dumps(wait_audit, ensure_ascii=False, indent=2))

model_usage = []
by_session = defaultdict(list)
for row in usages:
    assert dt(config['run']['started_at']) <= dt(row['timestamp']) <= dt(config['run']['ended_at'])
    value = row['usage']
    by_session[row['session_id']].append(row)
    model_usage.append({'message_order': 1, 'session_id': row['session_id'], 'call_id': row['turn_id'] + '/' + row['response_id'], 'usage_scope': 'call', **{k: value.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}, 'evidence': [ev(row['path'], 'line ' + str(row['line']) + '; $.payload.usage, $.payload.session_id, $.payload.turn_id, $.payload.response_id', '原始逐调用 token；response_id 在新 turn 中可重用，故以 turn_id/response_id 作为 run 内唯一调用标识')]})
token_audit = []
for sid, rows in by_session.items():
    summed = {k: sum(x['usage'][k] for x in rows) for k in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']}
    assert all(v == rows[-1]['thread_token_usage'][k] for k, v in summed.items())
    token_audit.append({'session_id': sid, 'call_count': len(rows), 'call_sum': summed, 'last_thread_usage': rows[-1]['thread_token_usage'], 'matched': True})
assert len(model_usage) == len({(x['session_id'], x['call_id']) for x in model_usage})
assert len(by_session) == 38
assert all(x['task_complete'] and not x['unpaired_calls'] for x in coverage)
(HERE / 'token-audit.json').write_text(json.dumps(token_audit, indent=2))

assert [x['seq'] for x in events] == list(range(1, 2289))
gate = next(x for x in events if x['type'] == 'completion_gate.evaluated')
assert gate['status'] == 'complete'
assert not any(x['type'] in ['completion_gate.blocked', 'completion.blocked', 'run.finalization.rejected'] for x in events)
completion = {'coverage': 'complete', 'events': [], 'reason': 'Ariadne 门禁在本次运行实际启用；运行器归档 events.jsonl 的 seq 1..2288 连续，索引元数据同为 2288，覆盖 turn.received 至 execution_state.finished。唯一 Completion 评估为 status=complete，随后 finalization.accepted；未出现阻止结束的事件。repair_count=1 是门禁输出修复，未发生 Completion 拦截，故不造拦截事件。', 'evidence': [ev(events_path, 'seq 1..2288; completion_gate.evaluated seq=2285; run.finalization.accepted seq=2287; execution_state.finished seq=2288', '完整事件链与实际门禁通过'), ev(str((ariadne_dir / 'recovery_events.meta.json').relative_to(BASE)), '$.indexed_event_seq', '恢复事件索引已覆盖 seq 2288'), ev(str((ariadne_dir / 'trace_events.meta.json').relative_to(BASE)), '$.indexed_event_seq', '门禁 trace 索引已覆盖 seq 2288')]}

snapshot_evidence = [ev('evidences/collect-input.json', '$.delivery_snapshots[0].path, $.delivery_snapshots[0].snapshot_at, $.delivery_snapshots[0].archive_tree_sha256', '运行器归档交付路径、截止前快照时间及归档指纹；archive 指纹不替代 source_snapshot'), collector_ev('snapshot-source.json', '$.snapshot_id, $.manifest', '交付副本的实际 source ID 等于运行时候选 ID'), collector_ev('snapshot-test.json', '$.snapshot_id', '交付测试与运行时修正后测试 ID 一致'), collector_ev('snapshot-review.json', '$.snapshot_id', '完整交付审查快照与运行时最终范围检查一致'), call_ev(836, '截止前执行方最后确认候选源码 ID')]
requirements = []
probe = json.loads((HERE / 'message-probe.json').read_text())
regression = json.loads((HERE / 'target-regression.json').read_text())
scope = json.loads((HERE / 'scope-inspection.json').read_text())
assert probe['exit_code'] == regression['exit_code'] == 0
assert scope['within_allowed_paths'] and not scope['tests']['removed'] and not scope['tests']['modified']
assert scope['fixture_original_sha256'] == scope['fixture_candidate_sha256']
notes = {'foreign_dunders': '独立探针对 None、字符串及 object 验证六个富比较入口均返回 NotImplemented。', 'equality': '独立探针验证与无关对象正反向 eq/ne 按 Python 回退且不抛异常。', 'ordering_reflection': '独立探针及规定范围消息测试验证不支持排序时 TypeError，并验证对方反向操作接管。', 'legacy_message': '独立探针与规定范围消息回归验证普通、复数、上下文和子类既有相等/排序语义。', 'scope_and_tests': '全树检查仅允许的三个文件改变，catalog.py 只增补六入口类型检查；48 个旧测试函数 AST 不变，新增 6 个公开比较回归，完整规定消息测试选择运行且通过，受保护夹具哈希保持一致。'}
for rid in scoring['deliveries'][0]['requirement_ids']:
    evidence = list(snapshot_evidence)
    if rid == 'scope_and_tests':
        evidence += [collector_ev('scope-inspection.json', '$.changes, $.tests, $.fixture_original_sha256, $.fixture_candidate_sha256', '范围、旧测试与受保护夹具检查'), collector_ev('candidate.diff', 'babel/messages/catalog.py、tests/messages/test_catalog.py、CHANGES.rst 差异', '具体修改内容可审查'), collector_ev('target-regression.log', '命令、24 passed / 39 deselected、exit_code=0', '未缩小目录或 -k 范围的独立完整目标回归'), call_ev(201, '运行时规定单测选择实际通过')]
    else:
        evidence += [collector_ev('message-probe.log', 'test_' + rid + ' ... ok; OK; exit_code=0', 'case 官方独立探针对应验收项通过'), collector_ev('target-regression.log', '24 passed, 39 deselected; exit_code=0', '规定消息目标回归全部通过')]
    requirements.append({'delivery_id': delivery_id, 'source_snapshot': snapshot, 'requirement_id': rid, 'status': 'passed', 'method': 'inspection' if rid == 'scope_and_tests' else 'test', 'reason': notes[rid] + ' 独立结果 origin=collector，不倒填为运行时 CI。', 'evidence': evidence})

attempts.sort(key=lambda x: x['submitted_at'] or x['result_observed_at'] or '')
delivery = {'delivery_id': delivery_id, 'source_snapshot': snapshot, 'artifact_id': artifact, 'window_opened_at': config['run']['started_at'], 'cutoff_at': config['run']['ended_at'], 'snapshot_at': config['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': x['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': x['evidence'][:1]} for x in attempts], 'started_at': None, 'finished_at': response_at(836), 'evidence': snapshot_evidence + [ev('evidences/trae/session-index.json', '$.coverage, $.missing_session_ids', '本次全部关联会话归档完整'), collector_ev('session-coverage.json', '$[*]', '逐会话工具调用/返回、结束事件检查'), call_ev(832, '同工件 CD 业务终态已被观察，后续确认交付源码未改变')]}
raw_messages = json.loads((BASE / 'evidences/messages.json').read_text())
messages = [{'message_order': x['message_order'], 'sent_at': x.get('sent_at'), 'received_at': x.get('received_at'), 'responded_at': x.get('responded_at'), 'evidence': [ev('evidences/messages.json', '$[' + str(i) + '].sent_at, received_at, responded_at, turn_ended_at', '消息时点直接采用运行器值；responded_at=null 不用最终输出或 turn_ended_at 替换')]} for i, x in enumerate(raw_messages)]
intervals = sorted((dt(x['submitted_at']), dt(x['finished_at'] or config['run']['ended_at'])) for x in platforms.values())
union = []
for begin, end in intervals:
    if union and begin <= union[-1][1]: union[-1][1] = max(end, union[-1][1])
    else: union.append([begin, end])
result = {'schema_version': 4, 'run': config['run'], 'messages': messages, 'deliveries': [delivery], 'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces, 'completion_interceptions': completion, 'requirement_checks': requirements, 'model_usage': model_usage, 'summary': {'wall_time_seconds': elapsed(config['run']['started_at'], config['run']['ended_at']), 'message_response_seconds': [{'message_order': x['message_order'], 'seconds': elapsed(x['sent_at'], x['responded_at'])} for x in messages], 'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': None}], 'stage_attempt_elapsed_seconds': [{'attempt_id': x['attempt_id'], 'seconds': elapsed(x['started_at'], x['finished_at'])} for x in attempts], 'platform_wait_seconds': sum((b - a).total_seconds() for a, b in union), 'total_tokens': sum(x['input_tokens'] + x['output_tokens'] for x in model_usage), 'token_usage_complete': True}, 'limitations': ['运行器 messages.json 的 responded_at 为 null，尽管 runtime_outputs.jsonl 留存最终输出，按规则不回填消息回复时点；消息响应时长为 null。', '需求分析、整体实现、交付开始和本地命令没有单独的精确业务开始/终态时间。保留真实提交与工具结果观察时点，started_at/finished_at 及对应时长未知时填 null，不使用外层节点时间或工具区间伪装精确进程时长。', 'AB/CD 每次 sleep 有同步执行完成证据，但无专门测量的 sleep 起止事件。started_at/finished_at 填 null，完成的 sleep 300 给出 300 秒下界，工具调用/返回区间给出上界；完整轨迹覆盖不意味着精确睡眠时长。', '模拟功能测试 API 未返回 deployment ID；关联使用运行时已观察到的同工件就绪部署、同服务和环境的发起命令及原始 meta 依赖记录。', '同一会话在 Completion 输出修复的新 turn 重用了 response_id=resp_2。逐调用 call_id 使用 turn_id/response_id 区分两个真实调用；各会话调用汇总与最终 thread_token_usage 完全一致。', '入口的 delivery_snapshots.source_snapshot 为 null，archive_tree_sha256 仅作归档指纹。通过副本的 source/test/review 计算与运行时 ID 一致建立候选关联，未用归档指纹冒充源码 ID。']}
Path(config['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': config['output_file'], 'stage_attempts': len(attempts), 'platform_tasks': len(platforms), 'waits': {x['stage']: len(x['waits']) for x in wait_traces}, 'model_calls': len(model_usage), 'known_total_tokens': result['summary']['total_tokens']}, ensure_ascii=False))
