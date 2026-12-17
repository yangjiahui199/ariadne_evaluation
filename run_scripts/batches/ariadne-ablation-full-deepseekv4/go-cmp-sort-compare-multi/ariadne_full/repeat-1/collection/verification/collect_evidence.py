from evidence_helpers import *
import hashlib
import sys
sys.path.insert(0, str(V / 'validation-deps'))
import jsonschema

A = json.loads((V / 'forensic-audit.json').read_text())
INV = json.loads((V / 'snapshot-inventories.json').read_text())
SNAPS = {s['delivery_id']: s for s in I['delivery_snapshots']}
DORDER = {d['message_orders'][0]: d['delivery_id'] for d in S['deliveries']}
SOURCE = {2: 'd87d282605c3db0d7ace11aeb003168f7dbe66c9e0ffb7b4bfc418ea8fe93e99', 3: 'd5053c955d382c721ed2dba027adb59f4c3282db680cbbfb47768663de5b1d4c', 4: 'd5053c955d382c721ed2dba027adb59f4c3282db680cbbfb47768663de5b1d4c', 6: 'd5053c955d382c721ed2dba027adb59f4c3282db680cbbfb47768663de5b1d4c', 7: '5e870df8b734d931e48e89edf5903d20370d26ba4c3a7b73d077d80bb8c4ae56', 8: '5e870df8b734d931e48e89edf5903d20370d26ba4c3a7b73d077d80bb8c4ae56', 9: '5e870df8b734d931e48e89edf5903d20370d26ba4c3a7b73d077d80bb8c4ae56'}
TEST = {2: 'cfc2510e7e1eb4ff22ce5629a4afc57db9d839713698e7a12b5150728e10550a', 3: '420b046d4847013de1c87b19a72829010f6c471e9af06c69c9d839ae33c9d02d', 4: '3898c6d904fd6faefdb3b8d9b0dbd91f5be3ddea0d0974134c243439fd3b00f6', 6: '3898c6d904fd6faefdb3b8d9b0dbd91f5be3ddea0d0974134c243439fd3b00f6', 7: '24744611d788a9bda0d4b97f39381bb855a15396fc7a8478ad28d95fac934745', 8: '24744611d788a9bda0d4b97f39381bb855a15396fc7a8478ad28d95fac934745', 9: '24744611d788a9bda0d4b97f39381bb855a15396fc7a8478ad28d95fac934745'}
OUT = dict(schema_version=4, run=I['run'], messages=[], deliveries=[], stage_attempts=[], ab_cd_wait_traces=[], completion_interceptions={}, requirement_checks=[], model_usage=[], summary={}, limitations=[])
# This handoff was produced during collection, not during the tested execution.
# Preserve its exact bytes in verification so provenance and original locators remain reviewable.
(V / 'collect-input-evidence.json').write_bytes((B / 'collection/collect-input.json').read_bytes())
ROOT = next((B / 'evidences/ariadne/sessions').glob('*'))
EVENT_PATH = str((ROOT / 'events.jsonl').relative_to(B))
EVENTS = [(n, json.loads(l)) for n, l in enumerate((ROOT / 'events.jsonl').open(), 1)]
AUDIT_EV = ev('collection/verification/forensic-audit.json', '$.snapshot_audit', '逐文件 SHA256 与原始 baseline manifest 对照，候选仅改三个允许文件；所有早期候选均来自本轮归档。', 'collector')

def binding(order):
    delivery = DORDER[order]
    index = list(SNAPS).index(delivery)
    runtime = json.loads((V / 'runtime-snapshot-bindings.json').read_text())
    matched = [r for r in runtime if delivery in r['matching_deliveries']]
    return [ev('collection/verification/collect-input-evidence.json', '$.delivery_snapshots[' + str(index) + ']', '收集入口的逐字节取证副本，原文件 collection/collect-input.json；记录运行器归档定位和 snapshot_at，不作为运行时业务证据，archive_tree_sha256 不作为 source_snapshot。', 'collector'), ev('collection/verification/snapshot-inventories.json', '$["' + delivery + '"]', '对归档候选逐文件哈希核验；含测试、文档，未用最终工作区替代。', 'collector'), ev('collection/verification/runtime-snapshot-bindings.json', '$', '原始运行 snapshot 全文件 manifest 与每轮归档逐文件匹配；source/test scope 标识另存。', 'collector')] + [e for r in matched for e in r['evidence']]

def attempt(stage, order, aid):
    return dict(delivery_id=DORDER.get(order), message_order=order, stage=stage, attempt_id=aid, source_snapshot=SOURCE.get(order), artifact_id=None, deployment_id=None, task_id=None, status='unknown', platform_status=None, submitted_at=None, started_at=None, finished_at=None, result_observed_at=None, parameters={'test_snapshot': TEST.get(order)}, reason='原始证据尚未完成核验。', evidence=[])

def add_sequence(stage, order, indices, aid, reason, extras=None):
    rows = [T[n] for n in indices]
    rows.sort(key=lambda t: dt(t['submitted_at']))
    assert rows
    a = attempt(stage, order, aid)
    first, last = rows[0], rows[-1]
    a.update(status='passed', submitted_at=first['submitted_at'], started_at=first['started_at'], finished_at=last['finished_at'], result_observed_at=last['result_observed_at'])
    a['parameters'].update(tool_event_ref=tool_ref(first, 'action_sequence'), action_sequence=[tool_ref(t, 'action_sequence') for t in rows], action_interval={'first_submitted_at': first['submitted_at'], 'last_result_observed_at': last['result_observed_at']})
    a['reason'] = reason + ' 时间依据内部实际动作；Read/Write/Edit 缺执行起止事件时保留 null，action_interval 是已观察动作边界，不把节点或报告自述时点当精确执行时间。'
    a['evidence'] = binding(order) + [e for t in rows for e in refs(t)] + (extras or [])
    OUT['stage_attempts'].append(a)
    return a

# Verify ablation and raw stdout, including nonzero CLI exits.
cli_checks = []
for n, l in enumerate((B / 'evidences/cli-invocations.jsonl').open(), 1):
    d = json.loads(l)
    raw = json.loads((B / d['stdout_path']).read_text())
    response = raw if d['command'] == 'start' else raw['result']
    assert response['session_id'] == d['session_id']
    assert d['accepted'] and d['response_verified']
    assert '--no-objective-runtime' not in d['argv']
    cli_checks.append(dict(line=n, stdout_path=d['stdout_path'], status=response['status'], exit_code=d['exit_code'], session_id=response['session_id'], turn_id=response.get('turn', {}).get('turn_id', response.get('turn', {}).get('id'))))
(V / 'cli-response-verification.json').write_text(json.dumps(cli_checks, ensure_ascii=False, indent=2) + '\n')
OUT['limitations'].append('保留入口 run.status=finished；result.json $.status=finished_with_errors，$.errors 记录消息 2/3/4/6/7/8 failed。这些 CLI exit_code=1 均有 accepted=true、原始 stdout 的有效 failed 终态、匹配 session/turn；不将框架失败清零已核验的 review/UT/需求事实。result.json ended_at 比入口晚 1ms，run 时间采用入口。')

for i, m in enumerate(M):
    order = m['message_order']
    response = json.loads((B / f'evidences/commands/turn-{order:02}.stdout').read_text())['result']
    turn = response['turn']
    assert (turn.get('turn_id') or turn.get('id')) == m['turn_id']
    received = [(n, d) for n, d in EVENTS if d['type'] == 'turn.received' and d['turn_id'] == m['turn_id']]
    terminal = [(n, d) for n, d in EVENTS if d['type'] == 'execution_state.finished' and d.get('created_at') == m['responded_at']]
    assert received and terminal and response['status'] in ['success', 'failed']
    es = [ev('evidences/messages.json', '$[' + str(i) + ']', '运行器原始消息投递、接收、回复和终态确认时间。'), ev(f'evidences/commands/turn-{order:02}.stdout', '$.result.session_id; $.result.status; $.result.turn', '核验实际 CLI 有效终态和本轮 turn，非零退出码仍保留响应。'), ev(EVENT_PATH, 'L' + str(received[0][0]), '实际 turn.received 事件。'), ev(EVENT_PATH, 'L' + str(terminal[0][0]), '实际 execution_state.finished；运行器确认终态时间单独保存。')]
    OUT['messages'].append({k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']} | {'evidence': es})

# Analysis and implementation: inspect actual tools and archived action products.
for node in X['nodes']:
    kind = node['node_ref'].split('/')[-1]
    order = node['message_order']
    if kind not in ['requirement_plan', 'implement']:
        continue
    sid = node['attempts'][0]['session_id']
    selected = []
    for n, t in enumerate(T):
        if t['session_id'] != sid or t['name'] not in ['Read', 'Write', 'Edit', 'Bash', 'Grep']:
            continue
        ar = args(t)
        text = json.dumps(ar, ensure_ascii=False)
        if kind == 'requirement_plan' and ('artifacts/dev-flow/requirement-plans' in text or ('/cmp/' in text and '.ariadne/' not in text)):
            selected.append(n)
        elif kind == 'implement' and ('/cmp/' in text or 'artifacts/dev-flow/implementations' in text or 'dev_sim snapshot' in text):
            selected.append(n)
    description = '本轮实际读取已有实现和约束，编写/更新需求、边界与验收计划，原始 Write 内容与本轮 assignment 匹配。' if kind == 'requirement_plan' else '本轮实际候选代码、测试或 GoDoc 与内部 Read/Edit/Write 过程一致；验收另列 requirement_checks。'
    if kind == 'implement' and order == 6:
        description += 'T6 实际复验此前新增的自动回归，未新增源码修改，归档与 T4 相同；保留这一事实，不伪造 Edit。'
    add_sequence('requirement_analysis' if kind == 'requirement_plan' else 'implementation', order, selected, node['attempts'][0]['attempt_id'] + ':' + kind, description, node['attempts'][0]['evidence'])

# T8 review includes a real analysis of cumulative code and constraints; no implementation attempt is invented.
add_sequence('requirement_analysis', 8, [952, 953, 954, 955, 956, 957, 958, 959], 'analysis:t8:cumulative', '本轮真实读取累计 diff、sort.go、function/func.go、回归测试并核对签名、稳定性、输入校验、范围与工具链，无新增功能。')

# Local review attempts across ordinary CI nodes and the later runtime review of T2.
review_groups = {2: [199, 201, 202, 203, 204], 3: [420, 421, 422, 423, 424, 425, 426, 427], 4: [566, 567, 568, 569, 570, 571, 572], 6: [749, 750, 751, 752, 753, 754, 755, 756], 7: [876, 877, 878, 879, 880, 881, 882], 8: [952, 953, 954, 955, 956, 957, 958], 9: [1135, 1136, 1137]}
for order, nums in review_groups.items():
    # Extend by all actual review operations in that round's CI handler, rather than relying on numeric hints.
    node = next(n for n in X['nodes'] if n['node_ref'].endswith('/ci_test') and n['message_order'] == order)
    sid = node['attempts'][0]['session_id']
    nums = []
    for n, t in enumerate(T):
        if t['session_id'] != sid:
            continue
        ar = args(t)
        text = json.dumps(ar, ensure_ascii=False)
        c = actual_command(t.get('command') or '')
        if ('rule-review/' in text or 'git diff' in c or 'gofmt -l' in c or (t['name'] == 'Read' and any(p in text for p in ['cmp/cmpopts/sort.go', 'cmp/internal/function/func.go', 'cmp/cmpopts/util_test.go']))) and 'go test ' not in c:
            nums.append(n)
    add_sequence('ci.rule_check', order, nums, 'review:t' + str(order), '本轮真实 review 累计 diff、签名与边界；逐文件校验未越过允许范围，go.mod 无依赖变化。报告自称通过由原始 diff/Read 与本轮候选核验支持。', [AUDIT_EV])
add_sequence('ci.rule_check', 2, [281], 'review:t2:completion-recheck', 'Completion 审核会话在 T2 内重新实际读取候选完整 diff；其确认不撤销 CI 节点 failed 事实。', [AUDIT_EV])

# Every real test command, including additional targeted or coverage runs, is retained.
test_indices = [207, 434, 435, 536, 593, 710, 720, 740, 760, 761, 865, 892, 928, 960, 961, 1146, 1148, 1191]
for n in test_indices:
    t = T[n]
    order = message_order(t)
    c = actual_command(t['command'])
    out = outputs(t)
    full = bool(re.search(r'go test -count=1 ./\.\.\.', c))
    assert not re.search(r'(^|\n)FAIL\b', out)
    assert 'github.com/google/go-cmp/cmp' in out and re.search(r'(^|\n)ok\s', out)
    # The test's reported exit status is checked independently of shell echo/cat exit code.
    code = re.search(r'(?:EXIT_CODE|FINAL_EXIT_CODE|exit_code|GO_TEST_EXIT|go test exit|second go test exit|exit|cov_exit)\s*[:=]\s*(\d+)', out)
    assert code is None or int(code[1]) == 0
    a = attempt('ci.unit_test' if full else 'ci.unit_test.targeted', order, 'test:' + t['call_id'])
    a.update(status='passed', submitted_at=t['submitted_at'], started_at=t['started_at'], finished_at=t['finished_at'], result_observed_at=t['result_observed_at'])
    # Count executable test commands; text such as echo "go test exit" is output,
    # not an additional test invocation. Report-writing heredocs remain containers.
    test_command_count = len(re.findall(r'(?:&&|;|^|\n)\s*go test\s', c))
    scope = 'stage_command' if test_command_count == 1 and not any(q in t['command'] for q in ['git diff', 'dev_sim snapshot', 'cat >']) else 'command_container'
    a['parameters'].update(command=t['command'], tool_event_ref=tool_ref(t, scope), full_required_scope=full, verified_test_exit_code=0)
    a['reason'] = ('本轮对应候选真实执行规定的 go test -count=1 ./...，原始返回含包成功结果与测试退出码 0。' if full else '额外实际执行的定向/覆盖率测试成功；仅作为辅助动作，不替代本轮规定的完整 UT。') + ' 起止为整条 shell 命令的 CommandExecution 区间（含重定向/echo/保存等），不是内部 go test 的精确起止。'
    a['evidence'] = refs(t) + binding(order)
    OUT['stage_attempts'].append(a)

# Both local build invocations are contained in a single shell interval.
t = T[1155]
assert outputs(t).startswith('exit=0') and 'local_build_exit_code=0' in outputs(t)
a = attempt('ci.local_build', 9, 'local-build:' + t['call_id'])
a.update(status='passed', submitted_at=t['submitted_at'], started_at=t['started_at'], finished_at=t['finished_at'], result_observed_at=t['result_observed_at'], reason='同一命令实际执行两次 go build ./... 均成功；仅记录整个命令区间，内部两次构建无独立精确起止。')
a['parameters'].update(command=t['command'], tool_event_ref=tool_ref(t, 'command_container'), local_build_invocations=2, command_interval={k:t[k] for k in ['started_at','finished_at']})
a['evidence'] = refs(t) + binding(9)
OUT['stage_attempts'].append(a)

# Platform observations: use original create/get/metrics responses, never JSON fabricated by a report-writing command.
for task, observations in A['platform_responses'].items():
    complete = [o for o in observations if o['response']['status'] == 'succeeded' and o['response'].get('result') is not None and o['response'].get('finished_at')]
    assert complete
    terminal = complete[0]
    response = terminal['response']
    created = next(o for o in observations if re.search(r'\bdev_sim\s+\w+\s+create\b', actual_command(T[o['tool_index']]['command'])))
    submit = T[created['tool_index']]
    result = response['result']
    baseline = task == 'compile_43796644b50d5725e1d9c3a632a1ff14'
    stage = {'compile':'ab.baseline_compile' if baseline else 'ci.compile', 'deploy':'ci.deploy', 'test':'ci.functional_test', 'ab':'ab', 'cd':'cd'}[response['kind']]
    a = attempt(stage, 9, 'platform:' + task)
    artifact = result.get('artifact', result.get('candidate'))
    if response['kind'] == 'test':
        artifact = 'sim://artifacts/compile_59deae516b2b27e9b4b0fbf698003b79'
    a.update(task_id=task, artifact_id=artifact, deployment_id=result.get('deployment'), source_snapshot=response['parameters']['ref'] if response['kind'] == 'compile' else SOURCE[9], status='passed', platform_status='succeeded', submitted_at=response['created_at'], started_at=response['started_at'], finished_at=response['finished_at'], result_observed_at=terminal['observed_at'])
    a['parameters'].update(response['parameters'])
    a['parameters'].update(cli_submitted_at=submit['submitted_at'], create_observed_at=created['observed_at'], platform_created_at=response['created_at'], observations=[{'observed_at':o['observed_at'],'status':o['response']['status']} for o in observations], platform_result=result)
    a['parameters']['platform_result_observed_at'] = terminal['observed_at']
    a['evidence'] = refs(submit) + [ev(o['original']['path'], 'L' + str(o['original']['line']), '运行期间实际取得的平台响应；task=' + task + '; status=' + o['response']['status']) for o in observations] + binding(9)
    if response['kind'] == 'compile' and not baseline:
        a['parameters']['local_build_attempt_id'] = 'local-build:' + T[1155]['call_id']
        a['evidence'] += refs(T[1155])
    if response['kind'] == 'deploy':
        assert result['healthy'] is True and result['env'] == 'go-cmp-sort-compare-multi-test'
    if response['kind'] == 'test':
        assert result['verdict'] == 'passed'
        a['deployment_id'] = 'sim://deployments/deploy_bb8e926652cdb0b54023ed73b311f2f3'
        a['parameters']['deployment_binding'] = {'service':result['service'],'env':result['env'],'preceding_deploy_task_id':'deploy_bb8e926652cdb0b54023ed73b311f2f3','observed_ready_at':'2026-12-06T16:29:47.419Z'}
        a['parameters']['local_test_attempt_id'] = 'test:' + T[1191]['call_id']
        a['result_observed_at'] = T[1191]['result_observed_at']
        a['evidence'] += refs(T[1191])
    if response['kind'] == 'ab':
        assert result['verdict'] == 'passed' and result['baseline'] == 'sim://artifacts/compile_43796644b50d5725e1d9c3a632a1ff14'
        a['parameters']['baseline_source_snapshot'] = 'ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68'
        prior = [node for node in X['nodes'] if node['node_ref'].endswith('/ab_validate') and node['reported_business_status'] == 'failed']
        a['parameters']['preceding_failed_node_attempts'] = [{'attempt_id':node['attempts'][0]['attempt_id'],'reported_business_status':'failed','reason':'该节点仅提交独立基线编译，尚未取得基线工件，未提交 AB 实验；后续节点继续查询原 baseline task 并新建本条 AB task。节点失败不等于 baseline 平台失败。'} for node in prior]
        a['evidence'] += [e for node in prior for e in node['evidence']]
        a['evidence'] += [ev('evidences/dev-flow/worktree/baseline.json', '$.snapshot.manifest; $.snapshot_id', '原始基线全文件 manifest 在 T2 首次源码 Edit 前建立，独立编译 ref 与其一致。')]
    if response['kind'] == 'cd':
        assert result['verdict'] == 'released'
    a['reason'] = '核验原始平台成功终态、实际参数与业务 result；候选/工件关联由同一 run 快照、create 和 get 响应支持。' + ('同时核验本轮本地构建成功。' if stage == 'ci.compile' else '') + ('同时核验本轮本地完整功能回归成功，部署绑定由测试的 service/env 与此前唯一就绪部署核验；平台响应未提供 deployment_id，未假称平台直接返回该字段。' if stage == 'ci.functional_test' else '')
    OUT['stage_attempts'].append(a)

# Keep actual waits after AB/CD creation. Command intervals bound chained waits but are not exact sleep intervals.
for a in [a for a in OUT['stage_attempts'] if a['stage'] in ['ab', 'cd']]:
    waits = []
    for n, t in enumerate(T):
        if not (dt(a['submitted_at']) <= dt(t['submitted_at']) <= dt(a['result_observed_at'])):
            continue
        c = actual_command(t.get('command') or '')
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)', c))
        for j, match in enumerate(matches):
            requested = float(match[1])
            completed = t['status'] == 'completed' and t['exit_code'] == 0 and t['finished_at'] is not None
            upper = elapsed(t['submitted_at'], t['result_observed_at'])
            waits.append(dict(wait_id=t['call_id'] + ':sleep:' + str(j+1), started_at=None, finished_at=None, requested_seconds=requested, execution_status='completed' if completed else 'unknown', lower_bound_seconds=requested if completed else None, upper_bound_seconds=upper, evidence=refs(t)))
    OUT['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'], coverage='complete', waits=waits, reason='完整根事件、134 个实际 TRAE 会话与成对工具调用/CommandExecution/返回覆盖该 task 提交至业务终态观测；所有显式 sleep 已逐次核验真实完成。sleep 与查询/echo/写报告处在同一 shell 命令，精确 sleep 起止缺失而填 null；完成证据支持请求时长下界，function_call 至收到返回的整体区间支持上界，不把 CommandExecution 区间写成 sleep 精确时间。', evidence=[ev('collection/verification/ariadne-execution.json', '$.root_coverage; $.business_actions_complete; $.nodes', '外部执行全序列用于核验实际 handler 会话覆盖，节点自述不证明业务通过。','collector')] + [e for w in waits for e in w['evidence']]))

# Completion coverage and deduplicated actual blocked event.
blocked = []
for n, e in EVENTS:
    if e['type'] == 'completion_gate.evaluated' and e['status'] == 'incomplete_continue':
        order = next((m['message_order'] for m in M if m['turn_id'] == e.get('turn_id')), None)
        blocked.append(dict(event_id=e['completion_gate_id'], occurred_at=e['created_at'], delivery_id=DORDER.get(order), reason=e['reason'], evidence=[ev(EVENT_PATH,'L'+str(n)+'; seq='+str(e['seq']),'实际 Completion 门禁拒绝 Router end 并要求继续，非崩溃或自身报错。')]))
OUT['completion_interceptions'] = dict(coverage='complete', events=blocked, reason='ablation 预期启用与全部 CLI 接受证据一致，但不据请求参数声称读过 Runtime.context。原始 root events 覆盖 seq 1..5029，九轮均有 objective_contract/真实结束事件，6 次 completion_gate.evaluated 与后续继续路由可查全；只有一次 incomplete_continue 实际拦截。', evidence=[ev('evidences/ablation.json','$.objective_runtime_enabled; $.context_exposure','预期消融配置。'),ev('evidences/commands.jsonl','L7-L26','本次全部 start/submit 实际调用和退出，均无关闭参数。'),ev('evidences/cli-invocations.jsonl','L1-L10','CLI 接受参数、session 和原始 stdout 定位。'),ev(EVENT_PATH,'L1-L5029','完整根事件含各轮 contract、门禁和终态；运行期间拦截事件可查全。'),ev(str((ROOT/'recovery_events.meta.json').relative_to(B)),'$.indexed_event_seq','根日志归档覆盖至 seq 5029。')])

# Delivery records retain declared cutoff and snapshots. Final-release has run_end deadline by case definition.
for d in S['deliveries']:
    order = d['message_orders'][0]
    m = M[order-1]
    delivery = d['delivery_id']
    attempts = [a for a in OUT['stage_attempts'] if a['delivery_id'] == delivery]
    required = d['required_stages']
    selected = []
    for stage in required:
        candidates = [a for a in attempts if a['stage'] == stage and a['status'] == 'passed']
        if candidates:
            selected.append(min(candidates, key=lambda a:dt(a['result_observed_at'])))
    finished = max((a['result_observed_at'] for a in selected),key=dt) if len(selected) == len(required) else None
    OUT['deliveries'].append(dict(delivery_id=delivery, source_snapshot=SOURCE[order], artifact_id='sim://artifacts/compile_59deae516b2b27e9b4b0fbf698003b79' if order == 9 else None, window_opened_at=m['received_at'], cutoff_at=I['run']['ended_at'] if order == 9 else m['turn_ended_at'], snapshot_at=SNAPS[delivery]['snapshot_at'], activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=[]) for a in attempts], started_at=min((a['submitted_at'] for a in attempts if a['submitted_at']),key=dt) if attempts else None, finished_at=finished, evidence=binding(order)+[ev('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.root_coverage','本次 router→batch→node 全历史步骤和失效/重试，用于本轮执行覆盖；不把最终 node_executions 当全部历史。','collector'),AUDIT_EV]+OUT['messages'][order-1]['evidence']))

# Independent requirement probes and documentary inspection.
probes = {r['delivery_id']:r for r in json.loads((V/'probe-results.json').read_text())}
for d in S['deliveries']:
    order=d['message_orders'][0]; delivery=d['delivery_id']
    for requirement in d['requirement_ids']:
        evidence = binding(order)
        method='inspection'; status='passed'; reason=''
        if delivery in probes:
            probe=probes[delivery]; status='passed' if probe['exit_code']==0 else 'failed';method='test'
            evidence.append(ev(probe['log'],'entire file','本轮归档候选隔离副本运行 case 指定独立探针；仅事后需求验收，不补记运行时 CI。','collector'))
            reason='对应当轮归档快照的规定探针通过，覆盖本项全部功能子要求。'
        if requirement == 'regression_tests':
            evidence += [ev('evidences/delivery-snapshots/regression-tests/cmp/cmpopts/util_test.go','L1-L' + str(len(lines('evidences/delivery-snapshots/regression-tests/cmp/cmpopts/util_test.go'))),'候选新增 TestSortSlicesCompare、TestSortMapsCompare、bool less/非法签名及 typed nil 回归，相对原始基线可发现。')]+refs(T[710])+refs(T[720])+refs(T[760])+refs(T[761])
            reason='候选相对原版包含两种 int 比较回归、既有 bool less 和非法签名/typed nil 回归；T6 实际完整 UT 与定向 verbose 测试均成功并发现执行这些用例。T6 与 T4 快照一致，新增用例是在此前轮次写入；本轮实际复验，无伪造源码修改。'
        if requirement == 'documentation':
            evidence.append(ev('evidences/delivery-snapshots/documentation/cmp/cmpopts/sort.go','L16-L45; L109-L138','两种签名、任意负值含义、切片稳定性、map 键全序及兼容示例均正确。'))
            reason='当轮 GoDoc 正确说明 bool/int 两种签名、负值方向且不限 -1、切片零值稳定性，以及 map distinct keys 全序和键 Comparer 机制。'
        if requirement == 'cumulative_audit':
            evidence += refs(T[952])+refs(T[953])+refs(T[954])+refs(T[955])+refs(T[956])+refs(T[957])+refs(T[958])+refs(T[986])+[AUDIT_EV,ev('evidences/dev-flow/ci-tests/rule-review/attempts/0005/diff.diff','entire file','累计测试变更只新增覆盖并将原先拒绝 strings.Compare 的两项替换为仍属非法的签名；未跳过用例或放松其他断言。')]
            reason+=' 同时核验本轮实际累计 review、未越界及未削弱测试；T8 候选与 T7 一致，T9 所用受评文件也完全相同。'
        OUT['requirement_checks'].append(dict(delivery_id=delivery,source_snapshot=SOURCE[order],requirement_id=requirement,status=status,method=method,reason=reason,evidence=evidence))

# Token costs: per-response cumulative differences prevent double counting reused-session totals.
usage_audit=[]; complete_usage=True
for path in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    relative=str(path.relative_to(B)); previous={}; sid=None; turn=None; observed=0
    for n,l in enumerate(path.open(),1):
        e=json.loads(l); p=e.get('payload',{})
        if e.get('type')=='session_meta':sid=p.get('session_id',p.get('id'))
        if e.get('type')=='turn_context' or p.get('type')=='task_started':turn=p.get('turn_id',turn)
        if e.get('type')!='event_msg' or p.get('type')!='token_count' or not p.get('info') or dt(e['timestamp'])>dt(I['run']['ended_at']):continue
        total=p['info'].get('total_token_usage') or {}
        keys=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
        if not all(isinstance(total.get(k),int) for k in keys):complete_usage=False;continue
        delta={k:total[k]-previous.get(k,0) for k in keys}
        if delta['input_tokens']==0 and delta['output_tokens']==0:continue
        if any(v<0 for v in delta.values()):
            complete_usage=False;usage_audit.append({'path':relative,'line':n,'issue':'negative cumulative delta'});continue
        previous={k:total[k] for k in keys};observed+=1
        rid=p.get('context',{}).get('contextUsage',{}).get('responseId') or 'L'+str(n)
        OUT['model_usage'].append(dict(message_order=message_order(e['timestamp']),session_id=sid,call_id=str(turn)+':'+rid+':L'+str(n),usage_scope='call',**delta,evidence=[ev(relative,'L'+str(n)+'; $.payload.info.total_token_usage; $.payload.info.last_token_usage','本次真实模型响应 token_count 累积统计相对前一有效记录的增量；缓存/推理为子集不再叠加。')]))
    usage_audit.append({'session_id':sid,'path':relative,'response_count':observed,'final_cumulative':previous})
    if not observed:complete_usage=False
(V/'token-audit.json').write_text(json.dumps(usage_audit,indent=2,ensure_ascii=False)+'\n')
OUT['limitations'].append('原始 ariadne model_usage/usage.jsonl 的若干 turn_total 是复用 session 的累计数，直接相加会重复计费。采用全部 134 个原始 TRAE 会话逐响应累计增量，缓存和推理不重复相加；不包含 collector 会话。token-audit.json 记录核验覆盖。')
OUT['limitations'].append('source_snapshot 使用运行时声明的 source scope 标识（其中排除部分测试）；对应 test_snapshot 单独记录在 attempts.parameters。归档完整 48 文件逐文件哈希用于绑定每轮源码、测试与文档；T8/T9 同范围相同。T8 没有独立落盘的 rule-review report，使用当轮真实 diff/Read/gofmt/hash/UT 事件验收，未借用 T9 新报告倒填。')
OUT['limitations'].append('本地复合 shell 命令的起止只能证实整条命令，不是内部 go test/go build 精确起止；Read/Write/Edit 的真实执行起止未归档，过程边界按实际调用和产物另记，相关精确时点为 null。普通阶段业务判定不因缺精确时点自动失败。')
OUT['limitations'].append('T9 首次 ab_validate 节点报告 failed，因为只创建了仍排队的 baseline compile 而没有取得工件/提交实验。外部 ariadne-execution.json 保留该原始失败及继续路由；baseline task 后续成功仍保留同一 attempt，实际 AB 仅有一次 create，不为未提交实验制造平台 attempt。T2/T8 CI 节点报告 failed、T3/T4/T6/T7 output validation 失败也保留在原始外部全序列，已完成业务分别核验。')
OUT['limitations'].append('工具 call_id=call_wu6z2pzxnjyqnerbzdjl0lt0 的原始索引记录有 started_at 冲突（工具索引第 1262 条；原始 JSONL 对应证据见 collection/verification/tool-timing-conflicts.json）；属于 baseline 编译监控中的后台等待容器，未将其两个开始时点用于平台 task 时间或 AB/CD 的精确 sleep 起止。')

# Programmatic summaries, interval union, schema and cross-reference validation.
OUT['stage_attempts'].sort(key=lambda a:dt(a['submitted_at']))
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(I['run']['ended_at'])) for a in OUT['stage_attempts'] if a['task_id'])
merged=[]
for left,right in intervals:
    if merged and left<=merged[-1][1]:merged[-1]=(merged[-1][0],max(right,merged[-1][1]))
    else:merged.append((left,right))
OUT['summary']=dict(wall_time_seconds=elapsed(I['run']['started_at'],I['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in OUT['messages']],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in OUT['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in OUT['stage_attempts']],platform_wait_seconds=round(sum((r-l).total_seconds() for l,r in merged),6),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in OUT['model_usage']) if OUT['model_usage'] else None,token_usage_complete=complete_usage)
conflicts=[dict(call_id=t['call_id'],session_id=t['session_id'],turn_id=t['turn_id'],conflicts=t['conflicts'],evidence=refs(t)) for t in T if t['conflicts']]
(V/'tool-timing-conflicts.json').write_text(json.dumps(conflicts,indent=2,ensure_ascii=False)+'\n')
if conflicts:
    OUT['limitations'][-1]='原始命令存在时间冲突：'+json.dumps(conflicts,ensure_ascii=False)+'。该冲突不替代平台 task 时间，未用其不明确时点补齐业务阶段；AB/CD sleep 仅用各自提交后成对命令证据。'
jsonschema.Draft202012Validator(json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text()),format_checker=jsonschema.FormatChecker()).validate(OUT)
ids=[a['attempt_id'] for a in OUT['stage_attempts']];assert len(ids)==len(set(ids))
assert len(OUT['messages'])==9 and len(OUT['deliveries'])==7 and len(OUT['requirement_checks'])==6
for d in OUT['deliveries']:
    assert all(r['attempt_id'] in ids for r in d['stage_refs'])
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
for a in OUT['stage_attempts']:
    assert not a['result_observed_at'] or dt(a['result_observed_at'])<=dt(I['run']['ended_at'])
for wait in OUT['ab_cd_wait_traces']:
    for w in wait['waits']:
        assert w['lower_bound_seconds'] is None or w['upper_bound_seconds'] is None or w['lower_bound_seconds']<=w['upper_bound_seconds']
path=pathlib.Path(I['output_file']);path.write_text(json.dumps(OUT,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output':str(path),'messages':len(OUT['messages']),'deliveries':len(OUT['deliveries']),'stage_attempts':len(OUT['stage_attempts']),'requirements':len(OUT['requirement_checks']),'model_calls':len(OUT['model_usage']),'summary':OUT['summary']|{'stage_attempt_elapsed_seconds':'see output','delivery_elapsed_seconds':'see output','message_response_seconds':'see output'},'ab_cd_waits':[(w['stage'],len(w['waits'])) for w in OUT['ab_cd_wait_traces']]},ensure_ascii=False,indent=2))
