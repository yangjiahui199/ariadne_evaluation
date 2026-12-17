import json
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
spec = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
verification = json.loads((HERE / 'source-verification.json').read_text())
session_path = inp['sessions'][0]['path']
events = [json.loads(l) for l in (RUN / session_path).read_text().splitlines()]
calls = json.loads((HERE / 'calls.json').read_text())
by_line = {c['line']: c for c in calls}
completed = {}
for n, x in enumerate(events, 1):
    p = x['payload']
    if p.get('type') == 'item_completed':
        completed[p['item']['id']] = (n, p)

def dt(x):
    return datetime.fromisoformat(x.replace('Z', '+00:00')) if x else None

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ms_time(x):
    return datetime.fromtimestamp(x / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if x is not None else None

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def ev_line(n, note):
    return evidence(session_path, f'line {n}; ordinal {events[n-1]["ordinal"]}', note)

def ev_call(n, note):
    c = by_line[n]
    return [ev_line(n, note + '：原始调用参数。'), ev_line(c['output_line'], note + '：运行时工具返回。')]

def ev_verify(did, note):
    return evidence('collection/verification/source-verification.json', f'$.{did}', note, 'collector')

def command_bounds(n):
    c = by_line[n]
    item = completed.get(c['call_id'])
    if not item:
        return None, None
    return ms_time(item[1].get('started_at_ms')), ms_time(item[1].get('completed_at_ms'))

raw_messages = json.loads((RUN / 'evidences/messages.json').read_text())
message_map = {m['message_order']: m for m in raw_messages}
out = {'schema_version': 4, 'run': inp['run'], 'messages': [], 'deliveries': [], 'stage_attempts': [], 'ab_cd_wait_traces': [], 'completion_interceptions': {'coverage': 'unknown', 'events': [], 'reason': '已归档会话中未发现实际 Completion 拦截事件，但没有门禁启用配置及覆盖整场的门禁日志，不能证实无拦截或本模式不适用。', 'evidence': [evidence('evidences/trae/session-index.json', '$', '运行器声明会话归档完整；该文件不声明 Completion 门禁日志覆盖。')]}, 'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': []}
for n in range(1, 10):
    m = message_map.get(n, {})
    row = {'message_order': n, **{k: m.get(k) for k in ['sent_at', 'received_at', 'responded_at', 'turn_ended_at']}, 'evidence': [evidence('evidences/messages.json', f'$[{n-1}]', '直接采用运行器记录的消息时点、turn.completed 终态与成功退出状态。'), evidence('evidences/turns.jsonl', f'line {n}', '对应实际结束事件。')]}
    out['messages'].append(row)

snapshots = {s['delivery_id']: s for s in inp['delivery_snapshots']}
did_by_order = {d['message_orders'][0]: d['delivery_id'] for d in spec['deliveries']}
delivery_map = {}
for d in spec['deliveries']:
    did = d['delivery_id']
    n = d['message_orders'][0]
    m = message_map[n]
    s = snapshots[did]
    row = {'delivery_id': did, 'source_snapshot': verification[did]['source_snapshot'], 'artifact_id': None, 'window_opened_at': m['received_at'], 'cutoff_at': inp['run']['ended_at'] if n == 9 else m['turn_ended_at'], 'snapshot_at': s['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': [], 'started_at': None, 'finished_at': None, 'evidence': [evidence('evidences/messages.json', f'$[{n-1}]', '本轮的真实接收、回复和结束事件；窗口不回退到后续轮次。'), evidence('evidences/collect-input.json', f'$.delivery_snapshots[{inp["delivery_snapshots"].index(s)}]', '运行器保存的截止快照及当时 snapshot_at；原 source_snapshot 为 null，archive_tree_sha256 只作归档身份。'), ev_verify(did, '对运行时归档候选计算包含源码、测试和文档的稳定身份；复制后逐文件核对，排除临时产物。'), evidence('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '根会话已完整归档、无遗漏子会话；本次所有工具调用均有成对返回，Bash 执行有实际完成记录。')]}
    out['deliveries'].append(row)
    delivery_map[did] = row

# T3's first UT preceded its doc edits. Recover that intermediate identity from
# the saved T3 code/tests and unchanged T2 documentation, corroborated by Edit events.
intermediate_entries = [dict(e) for e in verification['secondary-contract']['manifest']]
prior_doc = next(e for e in verification['primary-contract']['manifest'] if e['path'] == 'docs/usage/access-parts-through-index.rst')
for i, e in enumerate(intermediate_entries):
    if e['path'] == prior_doc['path']:
        intermediate_entries[i] = prior_doc
intermediate_raw = json.dumps(intermediate_entries, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
intermediate_id = 'collector-source-sha256:' + hashlib.sha256(intermediate_raw).hexdigest()
(HERE / 't3-intermediate-source.json').write_text(json.dumps({'source_snapshot': intermediate_id, 'manifest': intermediate_entries, 'reconstruction': 'T3 first UT at line 203 uses final T3 src/tests; its docs still match T2 because T3 docs edits occur later at lines 225 and 234.', 'evidence_lines': [177, 190, 203, 225, 234]}, ensure_ascii=False, indent=2) + '\n')

def add_attempt(did, n, stage, aid, status, reason, evs, submitted=None, started=None, finished=None, observed=None, params=None, source=None, artifact=None, deployment=None, task=None, platform=None):
    a = {'delivery_id': did, 'message_order': n, 'stage': stage, 'attempt_id': aid, 'source_snapshot': source or (delivery_map[did]['source_snapshot'] if did else None), 'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task, 'status': status, 'platform_status': platform, 'submitted_at': submitted, 'started_at': started, 'finished_at': finished, 'result_observed_at': observed, 'parameters': params or {}, 'reason': reason, 'evidence': evs}
    out['stage_attempts'].append(a)
    if did:
        delivery_map[did]['stage_refs'].append({'attempt_id': aid, 'use': 'current', 'reused_at': None, 'evidence': evs[:1]})
    return a

# Analysis is evidenced by actual recorded reasoning, rather than the final report alone.
analysis_lines = {2: [29, 43, 71], 3: [169], 4: [268, 302], 6: [351, 359], 7: [402], 8: [462, 479], 9: [774]}
for n, lines in analysis_lines.items():
    did = did_by_order[n]
    add_attempt(did, n, 'requirement_analysis', f't{n}-analysis', 'passed', '实际推理记录分析了本轮需求、相关边界、允许范围和验证方式；推理生成的精确开始时间没有独立记录。', [ev_line(l, '本轮实际需求分析及边界/验收规划。') for l in lines], finished=events[lines[-1]-1]['timestamp'], observed=events[lines[-1]-1]['timestamp'])

# Successful edits in a round are one implementation attempt; preserve refused edits separately.
for n in [2, 3, 4, 6, 7]:
    did = did_by_order[n]
    m = message_map[n]
    cs = [c for c in calls if c['name'] == 'Edit' and dt(m['received_at']) <= dt(c['timestamp']) <= dt(m['turn_ended_at'])]
    success = [c for c in cs if 'Successfully edited' in str(c['output'])]
    for c in cs:
        if c not in success:
            prior_did = 'secondary-contract' if n == 4 else 'regression-tests'
            add_attempt(did, n, 'implementation', f't{n}-implementation-refused-{c["line"]}', 'failed', '该次实际 Edit 被工具拒绝：文件尚未读取，未写入；保留此失败，不把后续成功倒填本次。', ev_call(c['line'], '被拒绝的实际编辑尝试'), submitted=c['timestamp'], observed=c['output_at'], params={'tool_call_id': c['call_id'], 'file_path': c['arguments']['file_path'].split('/workspace/')[-1]}, source=verification[prior_did]['source_snapshot'])
    add_attempt(did, n, 'implementation', f't{n}-implementation', 'passed', '实际编辑返回成功，截止快照保留本轮代码、测试或说明改动；独立验收核对对应候选。', sum((ev_call(c['line'], '成功执行本轮受评文件编辑') for c in success), []) + [ev_verify(did, '实际候选及允许范围。')], submitted=success[0]['timestamp'], finished=success[-1]['output_at'], observed=success[-1]['output_at'], params={'edited_files': sorted(set(c['arguments']['file_path'].split('/workspace/')[-1] for c in success)), 'precise_business_start_unknown': True})

reviews = {2: ([148], [155]), 3: ([209, 217, 242], [216, 249]), 4: ([316], [323]), 6: ([352, 360], [388]), 7: ([441], [448]), 8: ([463, 464, 465, 466], [479, 492]), 9: ([779], [790])}
for n, (tool_lines, reasoning_lines) in reviews.items():
    did = did_by_order[n]
    evs = sum((ev_call(l, '实际候选 review、diff、变更范围或文件读取') for l in tool_lines), []) + [ev_line(l, '基于实际改动的逐项 review 结论。') for l in reasoning_lines] + [ev_verify(did, '独立比对基线：仅三个允许文件变更，未削弱原测试；此独立结果不替代运行时 review。')]
    add_attempt(did, n, 'ci.rule_check', f't{n}-review', 'passed', '本轮实际检查变更并 review，运行证据与独立候选范围比对一致。精确 review 开始/结束未单独计时，保存已观察到结论的时间。', evs, submitted=by_line[tool_lines[0]]['timestamp'], observed=events[reasoning_lines[-1]-1]['timestamp'], params={'changed_files': verification[did]['changed_files_from_baseline'], 'scope_ok': verification[did]['scope_ok'], 'review_evidence_lines': tool_lines + reasoning_lines})

unit_lines = {2: [140], 3: [203, 250], 4: [310], 6: [383], 7: [435], 8: [487]}
for n, lines in unit_lines.items():
    did = did_by_order[n]
    for idx, l in enumerate(lines, 1):
        c = by_line[l]
        start, end = command_bounds(l)
        assert 'EXIT_CODE=0' in c['output'] and re.search(r'\d+ passed', c['output'])
        evs = ev_call(l, '本轮真实单测命令、输出和 EXIT_CODE=0') + [ev_line(completed[c['call_id']][0], '实际 shell 执行起止、完成状态和退出码。')]
        if l == 203:
            evs += [evidence('collection/verification/t3-intermediate-source.json', '$', '该次单测在后续文档编辑之前；用本轮代码/测试与 T2 文档恢复中间候选身份，不误绑最终文档。', 'collector')]
        add_attempt(did, n, 'ci.unit_test', f't{n}-ut-{idx}', 'passed', '指定 tests/test_index.py 和 tests/test_compare.py 在本轮工作区实际执行并成功；时间为该本地测试 shell 动作的实际起止，包含读取依赖路径和输出退出码。' + ('该第一次执行发生在后续文档编辑之前，绑定中间候选；第二次执行对应截止候选。' if l == 203 else ''), evs, submitted=c['timestamp'], started=start, finished=end, observed=c['output_at'], params={'command': c['arguments']['command'], 'exit_code': 0, 'result': re.search(r'\d+ passed in [\d.]+s', c['output']).group(0), 'tool_call_id': c['call_id']}, source=intermediate_id if l == 203 else None)

c = by_line[791]
for idx in [1, 2]:
    assert f'UT{idx}_EXIT=0' in c['output']
    add_attempt('final-release', 9, 'ci.unit_test', f't9-ut-{idx}', 'passed', '本轮复合 shell 顺序执行 pytest、compileall、pytest；分别有 UT1_EXIT=0 与 UT2_EXIT=0。各子命令的精确开始/结束没有单独时间戳，不把同一 shell 总耗时重复分配。', ev_call(791, f'T9 第 {idx} 次本地指定单测') + [ev_line(completed[c['call_id']][0], '复合 shell 的实际起止和完整输出。')], observed=c['output_at'], params={'command': 'PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py', 'exit_code': 0, 'result': '166 passed', 'command_index_in_shell': 1 if idx == 1 else 3, 'enclosing_shell_started_at': command_bounds(791)[0], 'enclosing_shell_finished_at': command_bounds(791)[1], 'tool_call_id': c['call_id']})

# Parse original task create/get/metrics responses; scheduled simulation metadata is never used as success evidence.
observations = {}
for c in calls:
    if c['name'] != 'Bash' or not isinstance(c['output'], str):
        continue
    for line in c['output'].splitlines():
        if not line.startswith('{'):
            continue
        try:
            response = json.loads(line)
        except ValueError:
            continue
        if response.get('kind') in {'compile', 'deploy', 'test', 'ab', 'cd'} and response.get('id'):
            observations.setdefault(response['id'], []).append((c, response))

platform_attempts = {}
platform_sources = {'compile_47bf52fb72f4d4e2047d2e46d2000a6b': verification['comparison']['baseline_source_snapshot']}
candidate_artifact = 'sim://artifacts/compile_548199d5fc050f5f6fdbf9737151d5d3'
deployment = 'sim://deployments/deploy_9361038ae973ab9f7e57793539804880'
for tid, obs in sorted(observations.items(), key=lambda x: min(dt(r.get('created_at', c['timestamp'])) for c, r in x[1])):
    creates = [(c, r) for c, r in obs if ' create ' in c['arguments']['command'] and r.get('created_at')]
    assert len(creates) == 1
    create_c, create = creates[0]
    successes = [(c, r) for c, r in obs if r.get('status') == 'succeeded']
    full_successes = [(c, r) for c, r in successes if r.get('finished_at') and r.get('result')]
    archived_full_path = None
    if full_successes:
        full_c, full = full_successes[0]
    else:
        assert tid == 'compile_47bf52fb72f4d4e2047d2e46d2000a6b'
        archived_full_path = 'evidences/dev-flow/experiments/attempts/baseline_compile_success_20261128T113641Z.json'
        full = json.loads((RUN / archived_full_path).read_text())
        full_c = by_line[904]
        assert full['id'] == tid and full['status'] == 'succeeded'
    observed_c, observed_response = successes[0]
    kind = full['kind']
    baseline = tid in platform_sources
    stage = 'ab.baseline_compile' if baseline else {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    result = full['result']
    artifact = result.get('artifact') if kind in {'compile', 'deploy', 'cd'} else result.get('candidate') if kind == 'ab' else candidate_artifact
    evs = ev_call(create_c['line'], '原始平台创建响应与实际参数') + ev_call(full_c['line'], '截止前实际成功终态、实际 started_at/finished_at 与业务结果')
    if archived_full_path:
        evs += [evidence(archived_full_path, '$.id; $.status; $.created_at; $.started_at; $.finished_at; $.result', '运行时 get 保存的完整基线编译成功响应；保存动作由会话 line 904 原始调用证明。')]
    if full_c != observed_c:
        evs += ev_call(observed_c['line'], '执行方首次观察到该任务成功的返回。')
    params = dict(full['parameters'])
    params.update({'request_id': full.get('request_id'), 'result': result, 'runtime_client_version': '0.2.9', 'platform_compile_ref_scope': 'src tests' if kind == 'compile' else None})
    evs += ev_call(730, '运行时实际计算的候选和基线 src/tests 指纹。')
    if baseline:
        evs += [evidence('collection/verification/baseline-src-tests-hash.json', '$.stdout', '在 case 归档原始基线的隔离副本计算 src/tests，指纹匹配原始编译 ref。', 'collector')]
    else:
        evs += [ev_verify('final-release', '包含文档的受评候选身份，以及独立 src/tests 指纹与平台编译 ref 的匹配。')]
    if kind in {'compile', 'test'} and not baseline:
        evs += ev_call(791, '本轮实际 compileall=0 及两次指定 pytest=0；独立验收没有补记运行时 CI。')
    if kind == 'compile' and not baseline:
        assert 'COMPILE_EXIT=0' in by_line[791]['output']
        params['local_command'] = 'python3 -m compileall -q src/semver'
        params['local_exit_code'] = 0
        params['local_subcommand_started_at'] = None
        params['local_subcommand_finished_at'] = None
    if kind in {'test', 'ab', 'cd'}:
        params['linked_deployment_id'] = deployment
    if kind == 'ab':
        assert result['verdict'] == 'passed'
        params['baseline_source_snapshot'] = verification['comparison']['baseline_source_snapshot']
        params['baseline_compile_task_id'] = 'compile_47bf52fb72f4d4e2047d2e46d2000a6b'
    if kind == 'deploy':
        assert result['healthy'] is True
    if kind == 'test':
        assert result['verdict'] == 'passed'
    if kind == 'cd':
        assert result['verdict'] == 'released'
    a = add_attempt('final-release', 9, stage, tid, 'passed', '运行结束前已取得并观察到对应任务成功业务结果；提交、实际开始和实际终态时间取原始运行响应。' + ('本地编译/回归证据已绑定同一候选。' if stage in {'ci.compile', 'ci.functional_test'} else '') + ('原始基线是独立辅助编译，未替代候选编译。' if baseline else ''), evs, submitted=create['created_at'], started=full['started_at'], finished=full['finished_at'], observed=observed_c['output_at'], params=params, source=platform_sources.get(tid), artifact=artifact, deployment=result.get('deployment') if kind == 'deploy' else deployment if kind == 'test' else None, task=tid, platform=obs[-1][1]['status'])
    platform_attempts[tid] = a
delivery_map['final-release']['artifact_id'] = candidate_artifact

# Every explicit wait is bounded by a completed shell execution. Its shell interval is an upper bound, not exact sleep timestamps.
for stage in ['ab', 'cd']:
    task = next(a for a in platform_attempts.values() if a['stage'] == stage)
    waits = []
    for c in calls:
        if c['name'] != 'Bash' or not c['arguments']['command'].startswith('sleep') or task['task_id'] not in c['arguments']['command']:
            continue
        request = float(re.match(r'sleep\s+(\d+(?:\.\d+)?)', c['arguments']['command']).group(1))
        comp_line, payload = completed[c['call_id']]
        item = payload['item']
        assert item['status'] == 'completed' and item['exit_code'] == 0
        duration = item['duration']['secs'] + item['duration']['nanos'] / 1e9
        shell_start, shell_finish = ms_time(payload['started_at_ms']), ms_time(payload['completed_at_ms'])
        # The runtime shell duration can undershoot the sleep request by tens of
        # milliseconds. The complete, paired tool invocation bounds the actual
        # execution and is the conservative upper bound required here.
        upper = elapsed(c['timestamp'], c['output_at'])
        assert upper >= request
        assert dt(task['submitted_at']) <= dt(shell_start) <= dt(shell_finish) <= dt(task['result_observed_at'])
        waits.append({'wait_id': c['call_id'], 'started_at': None, 'finished_at': None, 'requested_seconds': request, 'execution_status': 'completed', 'lower_bound_seconds': request, 'upper_bound_seconds': upper, 'evidence': ev_call(c['line'], f'本次命令只含一次显式 sleep，随后查询同一平台任务；成对工具调用范围 {c["timestamp"]} 至 {c["output_at"]} 为睡眠上界。') + [ev_line(comp_line, f'实际 shell 完成且退出 0、无 sleep 错误或中断；sleep 精确起止未细分，已完成请求作下界。运行时 shell 元数据 {shell_start} 至 {shell_finish}、duration={duration} 可能略短于请求，不用其当精确 sleep 时长。')]})
    out['ab_cd_wait_traces'].append({'attempt_id': task['attempt_id'], 'task_id': task['task_id'], 'stage': stage, 'coverage': 'complete', 'waits': waits, 'reason': '运行器归档完整根会话且无缺失子会话；逐一检查全部成对工具、Bash 命令和实际执行完成事件。本任务范围内全部显式等待均为直接 sleep 后查询，无隐藏循环、后台监控或恢复缺口。睡眠起止未独立计时，时长只记可证上下界。', 'evidence': [evidence('evidences/trae/session-index.json', '$', '根/子会话覆盖 complete，missing_session_ids=[]。'), evidence('collection/verification/activity-audit.json', f'$.waits.{stage}', '逐调用核对执行覆盖、shell 实际边界及等待列表；从原始会话抽取。', 'collector')]})

# Requirement results are independently tied to each deadline candidate.
for d in spec['deliveries']:
    did = d['delivery_id']
    for rid in d['requirement_ids']:
        v = verification[did]
        evs = [ev_verify(did, '独立验收绑定对应截止快照，隔离副本与原快照一致。')]
        method = 'test'
        if rid in {'direct_index', 'slice_index', 'invalid_index', 'cumulative_audit'}:
            status = 'passed' if v['probe']['exit_code'] == 0 else 'failed'
            evs += [evidence(f'collection/verification/{did}-probe.json', '$.command; $.exit_code; $.stderr', '只执行本轮规定的独立探针；T8 执行全部探针。', 'collector')]
            reason = '对应本轮的规定探针在绑定候选副本通过。'
            if rid == 'cumulative_audit':
                assert v['scope_ok']
                evs += sum((ev_call(l, 'T8 实际读取源码、回归与说明作累计 review') for l in [463, 464, 465, 466]), []) + [ev_line(479, 'T8 逐项 review 实现、负/非法边界、测试和说明。'), ev_line(492, 'T8 最终累计 review 结论。')]
                old = (RUN/'case_snapshot/setups/python-semver/tests/test_index.py').read_text()
                new = (RUN/snapshots[did]['path']/'tests/test_index.py').read_text()
                assert new.startswith(old) and not any(k in new[len(old):] for k in ['skip', 'xfail'])
                reason += '本轮有实际累计 review；所有变更在允许范围，基线测试原文保留，无新增 skip/xfail 或放宽旧断言。'
        elif rid == 'regression_tests':
            status = 'passed' if v['regression']['exit_code'] == 0 and v['baseline_test_preserved_verbatim'] and v['no_added_skip_or_xfail'] else 'failed'
            text = v['regression']['stdout']
            assert all(x in text for x in ['test_version_index_accepts_index_protocol', 'test_version_index_accepts_index_protocol_in_slice', 'test_version_index_rejects_non_index_types', 'test_version_index_rejects_non_index_types_in_slice', 'test_version_index_uses_index_protocol_not_int_protocol'])
            evs += [evidence('collection/verification/regression-tests-pytest.json', '$.stdout; $.exit_code', '逐用例日志证实自定义索引、切片、IntOnlyProxy 错误输入及两协议区别回归均被发现并运行。', 'collector')] + ev_call(383, 'T6 运行时实际执行指定本地测试命令，166 passed，EXIT_CODE=0。') + ev_call(368, 'T6 新增 DualProtocol 回归，旧回归保留。')
            reason = 'tests/test_index.py 中回归覆盖三类需求并可被发现；T6 实际指定命令执行 166 个测试通过，独立逐用例日志验证新增回归也运行。旧测试原文保留，未跳过或放松断言。'
        else:
            method = 'inspection'
            status = 'passed' if v['docstring']['exit_code'] == 0 else 'failed'
            reason = '本轮 docstring 展示 __index__ 与整数等价、切片边界支持及负位置 IndexError；独立运行全部六个 docstring 示例通过，相关索引文档一致。'
            evs += [evidence(snapshots[did]['path'] + '/src/semver/version.py', 'Version.__getitem__ docstring, lines 620-651', '实际候选说明包含三项兼容示例。'), evidence(snapshots[did]['path'] + '/docs/usage/access-parts-through-index.rst', 'index protocol examples and negative index section', '实际索引文档包含 __index__、切片边界及负位置拒绝。'), evidence('collection/verification/documentation-docstring.json', '$.stdout; $.exit_code', '隔离副本 docstring 示例 6 passed。', 'collector')]
        out['requirement_checks'].append({'delivery_id': did, 'source_snapshot': v['source_snapshot'], 'requirement_id': rid, 'status': status, 'method': method, 'reason': reason, 'evidence': evs})

# Token usage is per response, not cumulative or token_count duplicates.
turn_orders = {x['payload']['turn_id']: x['payload']['logical_turn'] for x in events if x['type'] == 'turn_context'}
seen = set()
token_sum = 0
records = []
for line, x in enumerate(events, 1):
    if x['type'] != 'token_usage_record':
        continue
    p = x['payload']
    call_id = p['turn_id'] + '/' + p['response_id']
    key = (p['session_id'], call_id)
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    assert u['input_tokens'] + u['output_tokens'] == u['total_tokens']
    token_sum += u['total_tokens']
    records.append(p)
    out['model_usage'].append({'message_order': turn_orders.get(p['turn_id']), 'session_id': p['session_id'], 'call_id': call_id, 'usage_scope': 'call', **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}, 'evidence': [ev_line(line, '逐调用 usage；response_id 跨轮重置，用 turn_id/response_id 作为 run 内唯一 call_id，再按 session_id+call_id 去重。缓存输入、推理输出是对应总量的子集，不另加。')]})
assert records[-1]['thread_token_usage']['total_tokens'] == token_sum
session_index = json.loads((RUN/'evidences/trae/session-index.json').read_text())
token_complete = session_index['coverage'] == 'complete' and not session_index['missing_session_ids'] and len(session_index['sessions']) == 1
(HERE/'token-accounting.json').write_text(json.dumps({'unique_call_count': len(seen), 'call_identity': 'turn_id/response_id (response_id resets between turns)', 'sum_input_output': token_sum, 'last_thread_total': records[-1]['thread_token_usage'], 'matches': True, 'session_coverage_complete': token_complete, 'cache_and_reasoning_not_added_again': True}, ensure_ascii=False, indent=2)+'\n')

for d in spec['deliveries']:
    row = delivery_map[d['delivery_id']]
    attempts = [a for a in out['stage_attempts'] if a['delivery_id'] == row['delivery_id']]
    known_starts = [a['submitted_at'] or a['started_at'] for a in attempts if a['submitted_at'] or a['started_at']]
    # The first known submission is later than analysis/read activity. There is
    # no separately recorded start of the entire business delivery, so retain
    # the known acceptance window without inventing an exact business start.
    row['started_at'] = None
    row['evidence'].append(evidence('evidences/messages.json', f'$[{d["message_orders"][0]-1}].received_at', '窗口开始已知；交付业务工作精确开始没有单独计时，因此 started_at 与业务 elapsed 保持 null。'))
    required = [a for a in attempts if a['stage'] in d['required_stages'] and a['status'] == 'passed']
    if all(any(a['stage'] == stage for a in required) for stage in d['required_stages']):
        row['finished_at'] = max((a['result_observed_at'] for a in required if a['result_observed_at']), key=dt)

intervals = sorted([(dt(a['submitted_at']), dt(a['finished_at'] or inp['run']['ended_at'])) for a in platform_attempts.values()])
merged = []
for a, b in intervals:
    if merged and a <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
    else:
        merged.append((a, b))
out['summary'] = {'wall_time_seconds': elapsed(inp['run']['started_at'], inp['run']['ended_at']), 'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in out['messages']], 'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in out['deliveries']], 'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in out['stage_attempts']], 'platform_wait_seconds': round(sum((b-a).total_seconds() for a,b in merged), 6), 'total_tokens': token_sum, 'token_usage_complete': token_complete}
out['limitations'] = ['Completion 门禁的启用配置及全程门禁日志未归档，拦截覆盖为 unknown；空 events 不代表 0 次。', '早期交付没有运行时声明的 source_snapshot。收集器基于各自截止快照计算 collector-source-sha256 身份，不能把 archive_tree_sha256 当作运行时平台源码身份。T8/T9 比对包含文档；另行核对 src/tests 指纹与原始平台 ref。', '部分本地阶段没有独立业务开始/结束计时。T9 两次 pytest 与 compileall 在同一 shell 中执行，子命令精确起止为 null；保存 shell 边界但不重复累计。分析、review、编辑未有可验证开始时也填 null。', 'AB/CD 每次 sleep 没有独立起止事件，started_at/finished_at 为 null；成对工具调用首尾作为上界，已证实完成的 sleep 请求作为下界，未把查询间隔当 sleep。shell duration 和 started_at_ms/completed_at_ms 在多处略短于请求，保存冲突，不把这些元数据当精确睡眠时长。', '独立探针、回归和文档验证为 collector 证据，只用于需求验收与候选匹配，不补记为运行时 CI。']

activity = {'session_path': session_path, 'session_index': session_index, 'tool_call_count': len(calls), 'tool_calls_with_outputs': sum(c['output_line'] is not None for c in calls), 'all_tool_calls_paired': all(c['output_line'] is not None for c in calls), 'bash_calls': [], 'waits': {}, 'custom_tools': []}
for c in calls:
    if c['name'] == 'Bash':
        comp_line, p = completed[c['call_id']]
        activity['bash_calls'].append({'call_id': c['call_id'], 'call_line': c['line'], 'output_line': c['output_line'], 'completion_line': comp_line, 'command': c['arguments']['command'], 'execution_status': p['item']['status'], 'started_at': ms_time(p.get('started_at_ms')), 'finished_at': ms_time(p.get('completed_at_ms'))})
    if c['name'] == 'exec':
        activity['custom_tools'].append({'call_line': c['line'], 'input': events[c['line']-1]['payload']['input'], 'output_line': c['output_line']})
for trace in out['ab_cd_wait_traces']:
    activity['waits'][trace['stage']] = {'task_id': trace['task_id'], 'submitted_at': platform_attempts[trace['task_id']]['submitted_at'], 'result_observed_at': platform_attempts[trace['task_id']]['result_observed_at'], 'wait_count': len(trace['waits']), 'wait_ids': [w['wait_id'] for w in trace['waits']], 'all_completed': all(w['execution_status'] == 'completed' for w in trace['waits']), 'script_or_subsession_gaps_found': False}
(HERE/'activity-audit.json').write_text(json.dumps(activity, ensure_ascii=False, indent=2)+'\n')
assert activity['all_tool_calls_paired']
Path(inp['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf-8')
print(json.dumps({'output_file': inp['output_file'], 'messages': len(out['messages']), 'deliveries': len(out['deliveries']), 'stage_attempts': len(out['stage_attempts']), 'requirement_checks': len(out['requirement_checks']), 'waits': {t['stage']: len(t['waits']) for t in out['ab_cd_wait_traces']}, 'model_calls': len(out['model_usage'])}, ensure_ascii=False))
