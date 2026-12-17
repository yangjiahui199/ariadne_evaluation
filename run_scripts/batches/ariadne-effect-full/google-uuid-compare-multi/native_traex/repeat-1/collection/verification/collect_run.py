import collections
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
R = V.parent.parent
inp = json.loads((R / 'collection/collect-input.json').read_text())
(V / 'collection-entry-evidence.json').write_text((R / 'collection/collect-input.json').read_text())
case = Path(inp['case_root'])
criteria = json.loads((case / 'evaluation/scoring.json').read_text())
session = R / inp['sessions'][0]['path']
sp = session.relative_to(R).as_posix()
rows = [json.loads(l) for l in session.open()]
calls = json.loads((V / 'calls-index.json').read_text())
byline = {c['line']: c for c in calls}
rawmessages = json.loads((R / 'evidences/messages.json').read_text())
delivery_by_turn = {d['message_orders'][0]: d['delivery_id'] for d in criteria['deliveries']}
reports = {d['delivery_id']: json.loads((V / (d['delivery_id'] + '-inspection.json')).read_text())
           for d in criteria['deliveries']}
snapshots = {d['delivery_id']: d for d in inp['delivery_snapshots']}

def protected_hidden_files(root):
    result = {}
    for p in root.rglob('*'):
        rel = p.relative_to(root)
        if rel.parts[0] in ['.git', '.trae', '.dev_sim_data']:
            continue
        if p.is_file() and any(part.startswith('.') for part in rel.parts):
            result[rel.as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result

baseline_hidden = protected_hidden_files(case / 'setups/uuid')
hidden_results = {did: protected_hidden_files(R / item['path']) for did, item in snapshots.items()}
assert all(files == baseline_hidden for files in hidden_results.values())
(V / 'protected-hidden-file-audit.json').write_text(json.dumps({'origin': 'collector',
    'scope': '隐藏的受保护项目文件另行核对，排除 .git/.trae/.dev_sim_data 运行工具元数据；这些文件不计入非隐藏源码指纹。',
    'baseline_manifest': baseline_hidden, 'delivery_manifests': hidden_results,
    'all_deliveries_identical_to_original': True}, ensure_ascii=False, indent=2) + '\n')

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def sec(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ms(n):
    return datetime.fromtimestamp(n / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if n is not None else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def lineev(n, note):
    return ev(sp, 'line ' + str(n), note)

def cev(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

def ce(c, note):
    return [lineev(c['line'], note + '：实际工具调用'),
            lineev(c['result']['line'], note + '：工具结果')]

def sid(turn):
    did = delivery_by_turn.get(turn)
    return reports[did]['source_snapshot'] if did else None

# CommandExecution events include process execution bounds, not just model call times.
command_events = collections.defaultdict(list)
reason_events = {}
turnids = {}
turn = 0
reason_by_turn = collections.defaultdict(list)
for i, r in enumerate(rows, 1):
    p = r.get('payload', {})
    if r['type'] == 'turn_context':
        turn += 1
        turnids[p['turn_id']] = turn
    it = p.get('item', {})
    if p.get('type') == 'item_completed' and it.get('type') == 'CommandExecution':
        command_events[it['id']].append((i, r))
    if p.get('type') == 'item_completed' and it.get('type') == 'Reasoning':
        reason_events[(p.get('turn_id'), it['id'])] = (i, r)
    if r['type'] == 'response_item' and p.get('type') == 'reasoning':
        reason_by_turn[turn].append((i, r))

def execution(c):
    events = command_events.get(c['call_id'], [])
    terminals = [(i, r) for i, r in events if r['payload']['item'].get('status') in ['completed', 'failed']]
    return terminals[-1] if terminals else (events[-1] if events else (None, None))

def bounds(c):
    n, r = execution(c)
    if not r:
        return None, None, []
    p = r['payload']
    return ms(p.get('started_at_ms')), ms(p.get('completed_at_ms')), [lineev(n, '实际动作起止、退出码和输出')]

def reasoning_bounds(n):
    p = rows[n - 1]['payload']
    turn_id = p.get('internal_chat_message_metadata_passthrough', {}).get('turn_id')
    item = reason_events.get((turn_id, p.get('id')))
    if not item:
        return None, None, []
    i, r = item
    return ms(r['payload'].get('started_at_ms')), ms(r['payload'].get('completed_at_ms')), [lineev(i, '本段分析/复核的实际执行时点')]

# Reconstruct file contents from successful logged edits as data, without executing log instructions.
# This distinguishes intermediate candidates (including pre-gofmt UT) from the delivery snapshot.
files = {}
for p in sorted((case / 'setups/uuid').rglob('*')):
    rel = p.relative_to(case / 'setups/uuid')
    if p.is_file() and not any(x.startswith('.') for x in rel.parts):
        files[rel.as_posix()] = p.read_bytes()
states = {}
call_states = {}
epochs = []

def state_id():
    manifest = [{'path': p, 'sha256': hashlib.sha256(b).hexdigest()} for p, b in sorted(files.items())]
    raw = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()
    identity = 'collected-source-sha256:' + hashlib.sha256(raw).hexdigest()
    states[identity] = manifest
    return identity

epochs.append((0, state_id()))
for c in calls:
    before = state_id()
    args = json.loads(c['arguments'])
    changed = False
    if c['name'] in ['Edit', 'Write'] and 'Successfully' in c['result']['output']:
        rel = str(Path(args['file_path']).relative_to(Path(inp['workspace'])))
        if c['name'] == 'Write':
            files[rel] = args['content'].encode()
        else:
            old = args['old_string'].encode()
            new = args['new_string'].encode()
            assert old in files[rel], (c['line'], rel, 'logged old string absent')
            files[rel] = files[rel].replace(old, new, -1 if args.get('replace_all') else 1)
        changed = True
    if c['name'] == 'Bash' and 'gofmt -w util_test.go' in args.get('command', ''):
        final = (R / snapshots['regression-tests']['path'] / 'util_test.go').read_bytes()
        assert re.sub(rb'\s+', b'', files['util_test.go']) == re.sub(rb'\s+', b'', final)
        files['util_test.go'] = final
        changed = True
    after = state_id()
    call_states[c['call_id']] = {'line': c['line'], 'before': before, 'after': after,
                                 'mutated': changed, 'evidence': ce(c, '源码状态重建的原始编辑/动作证据')}
    if changed:
        epochs.append((c['result']['line'], after))
epochs.sort()
assert state_id() == reports['final-release']['source_snapshot']
for turn, did in delivery_by_turn.items():
    last_call = max((c['line'] for c in calls if c['turn'] <= turn), default=0)
    reconstructed = call_states[byline[last_call]['call_id']]['after']
    assert reconstructed == reports[did]['source_snapshot'], (turn, did)
(V / 'source-state-audit.json').write_text(json.dumps({'origin': 'collector',
    'method': '按实际成功 Edit/Write 的 old/new/content 重建文件字节；不执行日志指令。唯一 gofmt 后内容取对应归档且核对仅空白差异。全部交付终态与归档 manifest 一致。',
    'states': states, 'calls': call_states}, ensure_ascii=False, indent=2) + '\n')

def source_at_line(n):
    return next(identity for line, identity in reversed(epochs) if line <= n)

attempts = []

def attempt(turn, stage, aid, status, reason, evidence, submitted=None, started=None, finished=None,
            observed=None, source=None, artifact=None, deployment=None, task=None, platform=None, parameters=None):
    a = {'delivery_id': delivery_by_turn.get(turn), 'message_order': turn, 'stage': stage,
         'attempt_id': aid, 'source_snapshot': sid(turn) if source is None else source,
         'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task, 'status': status,
         'platform_status': platform, 'submitted_at': submitted, 'started_at': started,
         'finished_at': finished, 'result_observed_at': observed, 'parameters': parameters or {},
         'reason': reason, 'evidence': evidence}
    attempts.append(a)
    return a

messages = []
for n in range(1, 10):
    m = next((x for x in rawmessages if x['message_order'] == n), {})
    messages.append({'message_order': n, **{k: m.get(k) for k in ['sent_at', 'received_at', 'responded_at', 'turn_ended_at']},
                     'evidence': [ev('evidences/messages.json', '$[' + str(n - 1) + ']', '运行器记录的消息发送、接收、回复与 turn.completed 终态')]})

# Requirement analysis is an actual reasoning segment, not a fabricated turn-duration stage.
analysis_lines = {2: 54, 3: 144, 4: 179, 6: 235, 7: 275, 8: 319, 9: 397}
for turn, n in analysis_lines.items():
    start, finish, evidence = reasoning_bounds(n)
    attempt(turn, 'requirement_analysis', f't{turn}-analysis', 'passed',
            '实际分析记录列出本轮需求、边界和验收/执行方式；时点取该段实际分析事件。',
            [lineev(n, '本轮需求分析内容')] + evidence,
            started=start, finished=finish, observed=finish, source=source_at_line(n))

# Keep failed edits and all subsequent successful edits as separate actual attempts.
for c in calls:
    args = json.loads(c['arguments'])
    is_edit = c['name'] in ['Edit', 'Write']
    is_format = c['name'] == 'Bash' and 'gofmt -w' in args.get('command', '')
    if not (is_edit or is_format):
        continue
    out = c['result']['output']
    ok = 'Successfully' in out if is_edit else 'exit_code=0' in out
    start, finish, timing = bounds(c)
    attempt(c['turn'], 'implementation', 'edit-' + c['call_id'], 'passed' if ok else 'failed',
            '实际代码/测试/文档编辑成功，交付副本保存对应内容。' if ok else '本次编辑被工具拒绝：File has not been read yet；后续重试单独保留。',
            ce(c, '实现/编辑尝试') + timing +
            [cev(delivery_by_turn[c['turn']] + '-inspection.json', '$.changes_from_case_baseline', '归档候选的实际改动范围')],
            submitted=c['time'], started=start, finished=finish, observed=c['result']['time'],
            source=call_states[c['call_id']]['after'],
            parameters={'tool': c['name'], 'file_path': args.get('file_path'), 'command': args.get('command')})

# Each local test invocation is recorded. The T9 combined shell lacks per-subcommand times.
for c in calls:
    cmd = json.loads(c['arguments']).get('command', '')
    count = cmd.count('go test -count=1 ./...')
    if c['name'] != 'Bash' or not count:
        continue
    start, finish, timing = bounds(c)
    for idx in range(1, count + 1):
        ok = bool(re.search(r'\bok\s+github.com/google/uuid', c['result']['output']))
        suffix = f'-{idx}' if count > 1 else ''
        exact_test_bounds = count == 1 and 'gofmt' not in cmd and 'go vet' not in cmd
        attempt(c['turn'], 'ci.unit_test', 'ut-' + c['call_id'] + suffix, 'passed' if ok else 'unknown',
                ('本轮归档候选实际运行 go test -count=1 ./...，输出 ok 且记录退出码 0。' +
                 ('同一 shell 含两次测试和一次 build；子命令精确起止未知，未用整个 shell 时间倒填。' if count > 1 else
                  ('shell 还执行 gofmt/vet，测试子命令精确起止未知；shell 范围仅保存在 parameters。' if not exact_test_bounds else ''))),
                ce(c, '本轮实际 UT') + timing,
                submitted=c['time'], started=start if exact_test_bounds else None,
                finished=finish if exact_test_bounds else None, observed=c['result']['time'],
                source=call_states[c['call_id']]['after'],
                parameters={'command': 'go test -count=1 ./...', 'shell_command': cmd,
                            'command_ordinal': idx, 'exit_code': 0 if ok else None,
                            'shell_started_at': start, 'shell_finished_at': finish})

# A review can use recorded reasoning plus actual reads/edits; final-round planning is not a new review.
review_lines = {2: [86, 94, 102], 3: [157], 4: [207], 6: [261], 7: [305], 8: [330, 341]}
review_actions = {2: [87, 95, 103], 3: [134, 135, 145, 152], 4: [187, 194, 195, 202],
                  6: [236, 243, 254], 7: [290, 295, 300], 8: [320, 321, 331]}
for turn, ns in review_lines.items():
    start, _, first_ev = reasoning_bounds(ns[0])
    _, finish, last_ev = reasoning_bounds(ns[-1])
    evidence = [lineev(n, '实际本轮复核内容') for n in ns] + first_ev + last_ev
    for n in review_actions[turn]:
        evidence += ce(byline[n], '实际候选读取、编辑或格式/范围核对')
    evidence += [cev(delivery_by_turn[turn] + '-inspection.json', '$.changes_from_case_baseline',
                     '独立对照归档与原始基线：只改 util.go 和新增 util_test.go；原 UUID 表示/生成/解析未改')]
    review_status = 'unknown' if turn in [6, 7] else 'passed'
    review_reason = ('实际格式检查/测试（T7 还含 vet）可确认，原回复声称完成本地 review；运行分析只记简短格式/测试总结，未保留可确认的实质候选范围/受保护行为复核。独立检查不能补记运行时 review，组合业务判定 unknown。'
                     if turn in [6, 7] else
                     '本轮实际复核候选，结合工具记录和归档差异确认允许范围；不以 Agent 最后回复单独判通过。')
    attempt(turn, 'ci.rule_check', f't{turn}-review', review_status,
            review_reason,
            evidence, started=start, finished=finish, observed=finish, source=source_at_line(ns[-1]),
            parameters={'allowed_changed_files': ['util.go', 'util_test.go']})

# Only parse original tool JSON responses; do not query simulator state now.
def objects(s):
    decoder = json.JSONDecoder()
    result = []
    for m in re.finditer(r'^\s*\{', s, re.M):
        try:
            o, _ = decoder.raw_decode(s[m.start():].lstrip())
            if isinstance(o, dict):
                result.append(o)
        except ValueError:
            pass
    return result

task_obs = collections.defaultdict(list)
for c in calls:
    for o in objects(c['result']['output']):
        if o.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and o.get('id') and o.get('status'):
            task_obs[o['id']].append((c, o))

candidate_artifact = 'sim://artifacts/compile_5be64df4a1eec09681e65eb2cc94a764'
baseline_artifact = 'sim://artifacts/compile_fc4b121b151cf9a210561ba5dabc7468'
deployment_id = 'sim://deployments/deploy_6d57bd18000d963509e570faa5d8d746'
platform_attempts = {}
for tid, obs in task_obs.items():
    creators = [(c, o) for c, o in obs if ' create ' in json.loads(c['arguments']).get('command', '') and o.get('created_at')]
    if not creators:
        continue
    create, initial = creators[0]
    detailed = [(c, o) for c, o in obs if 'created_at' in o]
    terminal = [(c, o) for c, o in detailed if o.get('status') in ['succeeded', 'failed', 'canceled']]
    latest_c, latest = obs[-1]
    result_c, result = terminal[-1] if terminal else detailed[-1]
    kind = initial['kind']
    baseline = kind == 'compile' and 'baseline' in initial.get('request_id', '')
    stage = 'ab.baseline_compile' if baseline else {'compile': 'ci.compile', 'deploy': 'ci.deploy',
                                                 'test': 'ci.functional_test'}.get(kind, kind)
    evidence = ce(create, '平台创建响应，含实际参数、task ID 与提交时间') + ce(result_c, '截止前平台详细响应')
    if latest_c['line'] != result_c['line']:
        evidence += ce(latest_c, '截止前最新平台状态观测')
    status = {'succeeded': 'passed', 'failed': 'failed', 'canceled': 'canceled'}.get(result['status'], latest['status'])
    params = dict(initial['parameters'])
    params['request_id'] = initial.get('request_id')
    params['platform_result'] = result.get('result')
    params['latest_platform_observed_at'] = latest.get('observed_at') or latest_c['result']['time']
    source = sid(9)
    artifact = candidate_artifact
    deployment = deployment_id if kind in ['deploy', 'test'] else None
    reason = '截止前执行方读到平台成功终态；实际参数和工件见原始响应。'
    if kind == 'compile':
        artifact = (result.get('result') or {}).get('artifact')
        params['ref_scope'] = ['util.go']
        evidence += ce(byline[431] if baseline else byline[439], '实际 compile ref 的单文件快照范围')
        if baseline:
            source = initial['parameters']['ref']
            reason = '独立辅助模拟编译成功；ref 来自 git HEAD 原 util.go 的单文件快照，不能证明完整原始 UUID 包被绑定。'
        else:
            evidence += ce(byline[417], '本轮本地 go build ./... 输出 build_exit=0')
            evidence += ce(byline[419], '当前 util.go/util_test.go 的逐文件哈希')
            evidence += [cev('final-release-inspection.json', '$.manifest', '编译 ref 对应 util.go 与归档候选一致；其它原有源码未改')]
            reason = '本轮本地 go build ./... 成功且候选模拟编译成功产出工件；ref 绑定候选 util.go，完整包关联的范围限制另列。'
            params['local_build_command'] = 'go build ./...'
            params['local_build_exit_code'] = 0
            params['local_build_started_at'] = None
            params['local_build_finished_at'] = None
    elif kind == 'deploy':
        reason = '候选工件在指定测试环境部署成功，平台 result.healthy=true 并返回部署标识。'
    elif kind == 'test':
        evidence += ce(byline[417], '本轮实际本地功能回归 go test -count=1 ./... 成功')
        evidence += ce(byline[678], '该服务与测试环境的对应部署已就绪')
        reason = '本轮本地回归成功，平台在唯一匹配测试环境/服务上运行指定 regression 套件并返回 verdict=passed；部署关联由环境和服务推导，创建参数未显式携带 deployment ID。'
        params['deployment_link_method'] = '唯一部署的相同 service/env 且创建前已就绪；平台 test 响应不含 deployment 字段'
    elif kind == 'ab':
        evidence += ce(byline[431], '基线实际只提取原 util.go') + ce(byline[448], '原 util.go ref 单独编译成基线工件')
        status = 'unknown'
        reason = '平台实验 succeeded 且 verdict=passed，实际 baseline/candidate/metric/env/traffic 参数完整。基线 ref 仅覆盖原 util.go，不能确认要求的给定完整原始源码基线，业务组合验收为 unknown。'
        params['baseline_source_snapshot'] = 'c0da35994c318bd38a4e7598fcd2ae2e27ce613625b66944241e78d7bfcb3508'
        params['baseline_source_scope'] = ['util.go']
    elif kind == 'cd':
        reason = '截止前最新平台 metrics 状态 running；终态 get 在 sleep 后尚未执行，后台 shell 42110 在 run 截止前中断，未取得发布终态。'
        params['latest_progress_percent'] = latest.get('normal_metrics', {}).get('progress_percent')
        evidence += [lineev(2880, '等待最终查询的后台命令 exit_code=-1，输出为空，被中断'),
                     ev(session.with_suffix('.artifacts').relative_to(R).as_posix() + '/background-tasks/shell-42110.snapshot.json',
                        '$', '后台命令状态 interrupted，更新时间在运行截止前')]
    a = attempt(9, stage, tid, status, reason, evidence,
                submitted=initial['created_at'], started=result.get('started_at'),
                finished=result.get('finished_at') if terminal else None,
                observed=result_c['result']['time'] if terminal else latest_c['result']['time'],
                source=source, artifact=artifact, deployment=deployment, task=tid,
                platform=latest['status'], parameters=params)
    platform_attempts[kind + ('-baseline' if baseline else '')] = a

for a in attempts:
    if a['source_snapshot'] in states:
        a['evidence'].append(cev('source-state-audit.json', '$.states[' + json.dumps(a['source_snapshot']) + ']',
                                '依据实际成功编辑重建动作对应源内容；各轮终态与实际归档哈希相符，早期/格式化前候选没有被最终候选替代'))
    if a['stage'] == 'ci.rule_check':
        a['evidence'].append(cev('protected-hidden-file-audit.json', '$.all_deliveries_identical_to_original',
                                '.github/CODEOWNERS 和 workflow 等隐藏受保护文件也独立核对，所有归档均与原始基线相同'))

# Wait traces describe actual tools and bounds; tool-bound timestamps are not precise sleep timestamps.
waits = {'ab': [], 'cd': []}
ab = platform_attempts['ab']
cd = platform_attempts['cd']
wait_audit = []
for c in calls:
    cmd = json.loads(c['arguments']).get('command', '')
    matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)', cmd))
    if not matches:
        continue
    stage = None
    if dt(ab['submitted_at']) <= dt(c['time']) < dt(ab['result_observed_at']):
        stage = 'ab'
    elif dt(cd['submitted_at']) <= dt(c['time']) <= dt(inp['run']['ended_at']):
        stage = 'cd'
    if not stage:
        continue
    n, rr = execution(c)
    item = rr['payload']['item'] if rr else {}
    is_final = c['line'] == 2857
    completion = 'interrupted' if is_final else ('completed' if item.get('status') == 'completed' else 'unknown')
    bound_end = rr['timestamp'] if rr else c['result']['time']
    upper = sec(c['time'], bound_end)
    for idx, m in enumerate(matches, 1):
        requested = float(m.group(1))
        # The outer call covers dispatch, execution and response. No exact sleep-start/end evidence.
        lower = requested if completion == 'completed' and upper is not None and upper >= requested else None
        evidence = ce(c, '显式单次等待命令及工具返回范围')
        if n:
            evidence += [lineev(n, '命令实际完成/中断状态与原始计时；不是精确 sleep 起止')]
        waits[stage].append({'wait_id': 'wait-' + c['call_id'] + '-' + str(idx),
                             'started_at': None, 'finished_at': None, 'requested_seconds': requested,
                             'execution_status': completion, 'lower_bound_seconds': lower,
                             'upper_bound_seconds': upper, 'evidence': evidence})
        wait_audit.append({'stage': stage, 'call_id': c['call_id'], 'command': cmd,
                           'call_started_at': c['time'], 'execution_event_at': bound_end,
                           'command_event_line': n, 'command_duration': item.get('duration'),
                           'status': completion, 'lower_bound_seconds': lower, 'upper_bound_seconds': upper})

coverage_report = {'origin': 'collector', 'root_session': sp, 'session_rows': len(rows),
                   'ordinals_contiguous': [r.get('ordinal') for r in rows] == list(range(len(rows))),
                   'tool_call_count': len(calls), 'tool_outputs_matched': all(c.get('result') for c in calls),
                   'tool_names': dict(collections.Counter(c['name'] for c in calls)),
                   'subagent_calls': [], 'message_turns': len(turnids),
                   'ab_cd_wait_commands': wait_audit,
                   'completion_hook_log': None,
                   'note': 'session-index 声明根会话归档 complete、无缺失会话；本会话不存在子 Agent 调用。AB/CD 期间实际 shell 命令及其等待可逐条核对；每条显式命令只有一个 sleep，无嵌套等待脚本。精确 sleep 起止缺失，工具范围用于上界；最后一次 sleep 已中断。未归档 Completion 启用/拦截专用日志。'}
(V / 'trace-audit.json').write_text(json.dumps(coverage_report, ensure_ascii=False, indent=2) + '\n')
wait_traces = []
for stage, a in [('ab', ab), ('cd', cd)]:
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage,
                        'coverage': 'complete', 'waits': waits[stage],
                        'reason': '根会话归档覆盖完整、工具调用/返回配对，期间无子 Agent；实际全部 shell 命令可查，每条只含单次 sleep，最后一次 CD 等待中断也有记录。只确认等待事件覆盖；精确 sleep 起止未知，保留已完成等待请求下界及整个工具范围上界，未以轮询间隔代替 sleep。',
                        'evidence': [ev('evidences/trae/session-index.json', '$.coverage,$.missing_session_ids', '运行器的会话归档覆盖事实'),
                                     cev('trace-audit.json', '$.ab_cd_wait_commands', '逐工具核对等待覆盖、起止上界与中断证据')]})

checks = []
reasons = {'three_way': '对应 T2 探针验证相等、小于、大于严格返回 0/-1/+1。',
           'full_bytes': '对应 T3 探针验证首差字节、末字节及 0x80/0xff 无符号边界。',
           'ordering': '对应 T4 探针验证排序、反向比较和 String/输入不变。',
           'regression_tests': '新增 TestCompareRegression 覆盖相等、首差、尾部、反向和排序集成；原运行本轮 UT 成功，独立测试发现且实际运行新增回归，原有测试未删改或弱化。',
           'documentation': '公开 GoDoc 明确全部 16 字节无符号字典序、首差决定、-1/0/+1、非版本/时间顺序，并有 sort.Slice 兼容例子。',
           'cumulative_audit': 'T8 全部独立探针通过，运行实际读取完整 util.go/util_test.go 并逐项 review、核对 git 范围；累计仅增加 Compare/测试/GoDoc，原有测试与 UUID 表示/生成/解析及依赖未变。'}
for d in criteria['deliveries']:
    did = d['delivery_id']
    report = reports[did]
    for rid in d['requirement_ids']:
        evidence = [cev(did + '-inspection.json', '$.manifest,$.changes_from_case_baseline', '交付副本及范围对照')]
        method = 'inspection' if rid == 'documentation' else 'test'
        for command in report['collector_commands']:
            evidence += [ev(command['log'], 'command,exit_code,STDOUT', '收集阶段独立验收命令及实际结果', 'collector')]
        passed = all(c['exit_code'] == 0 for c in report['collector_commands'])
        if rid == 'documentation':
            evidence += [ev(snapshots[did]['path'] + '/util.go', 'lines 45-55', '交付时的公开 GoDoc 内容')]
        if rid == 'regression_tests':
            evidence += [ev(snapshots[did]['path'] + '/util_test.go', 'lines 221-263', '可发现的新回归及全部要求的断言'),
                         lineev(258, '本轮实际 go test -count=1 ./... 成功'),
                         cev('snapshot-comparison.json', '$.all_original_test_files_identical', '全部原有测试文件保持一致')]
        if rid == 'cumulative_audit':
            evidence += [lineev(330, '本轮实际累计复核内容'), lineev(337, '候选 git status/diff 范围'),
                         lineev(327, '运行时完整读取累计新增测试'),
                         cev('snapshot-comparison.json', '$.all_original_test_files_identical', '原有测试保持一致')]
            evidence += [cev('protected-hidden-file-audit.json', '$.all_deliveries_identical_to_original',
                             '所有隐藏受保护 .github 项目文件与原始基线相同')]
        checks.append({'delivery_id': did, 'source_snapshot': report['source_snapshot'],
                       'requirement_id': rid, 'status': 'passed' if passed else 'failed', 'method': method,
                       'reason': reasons[rid], 'evidence': evidence})

deliveries = []
for d in criteria['deliveries']:
    did = d['delivery_id']
    turn = d['message_orders'][0]
    m = messages[turn - 1]
    own = [a for a in attempts if a['delivery_id'] == did]
    cutoff = inp['run']['ended_at'] if turn == 9 else m['turn_ended_at']
    required = d['required_stages']
    complete = all(any(a['stage'] == stage and a['status'] == 'passed' for a in own) for stage in required)
    completed_at = max((a['result_observed_at'] for a in own if a['status'] == 'passed' and a['result_observed_at']), default=None) if complete else None
    evidence = [ev('evidences/messages.json', '$[' + str(turn - 1) + ']', '运行器交付窗口与真实结束事件'),
                cev('collection-entry-evidence.json', '$.delivery_snapshots[' + str(list(snapshots).index(did)) + ']', '收集阶段保存的入口副本，保留运行器提供的候选归档路径、snapshot_at 和 archive_tree_sha256；不是被测运行产生的日志'),
                cev(did + '-inspection.json', '$.source_snapshot,$.manifest', '收集期间对对应历史归档计算的同范围源标识；不是运行时声明的源码快照')]
    if turn in [8, 9]:
        evidence += [cev('snapshot-comparison.json', '$.t8_t9_equal', 'T8 与 T9 按完全相同文件范围比较，源内容相同')]
    deliveries.append({'delivery_id': did, 'source_snapshot': reports[did]['source_snapshot'],
                       'artifact_id': candidate_artifact if turn == 9 else None,
                       'window_opened_at': m['received_at'], 'cutoff_at': cutoff,
                       'snapshot_at': snapshots[did]['snapshot_at'], 'activity_coverage': 'complete',
                       'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                                       'evidence': a['evidence'][:1]} for a in own],
                       'started_at': m['received_at'], 'finished_at': completed_at, 'evidence': evidence +
                       [ev('evidences/trae/session-index.json', '$.coverage,$.missing_session_ids', '根会话完整归档；配对工具覆盖本交付检查窗')]})

# response_id is reused across resumed turns; qualify it by real turn_id before deduplicating.
usage = []
seen = set()
revisions = []
for i, r in enumerate(rows, 1):
    if r['type'] != 'token_usage_record':
        continue
    p = r['payload']
    cid = p['turn_id'] + ':' + p['response_id']
    key = (p['session_id'], cid)
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    revisions.append(p['per_model_token_usage']['revision'])
    usage.append({'message_order': turnids.get(p['turn_id']), 'session_id': p['session_id'],
                  'call_id': cid, 'usage_scope': 'call',
                  **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens',
                                          'output_tokens', 'reasoning_output_tokens']},
                  'evidence': [lineev(i, '原始逐调用 usage；response_id 在 resume 后重用，call_id 加真实 turn_id；缓存/推理已是 input/output 子集')]})
total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
last_token_total = next(r['payload']['info']['total_token_usage']['total_tokens'] for r in reversed(rows)
                        if r.get('payload', {}).get('type') == 'token_count')
usage_complete = (total == last_token_total and revisions == list(range(1, len(revisions) + 1))
                  and len(turnids) == 9 and not json.loads((R / 'evidences/trae/session-index.json').read_text())['missing_session_ids'])
intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or inp['run']['ended_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_seconds = round(sum((b - a).total_seconds() for a, b in merged), 6)
(V / 'usage-audit.json').write_text(json.dumps({'origin': 'collector', 'record_count': len(usage),
    'response_id_scope': 'turn_id + response_id', 'revisions_contiguous': revisions == list(range(1, len(revisions) + 1)),
    'known_total_input_plus_output': total, 'final_thread_total': last_token_total,
    'coverage_complete': usage_complete, 'platform_wait_interval_union_seconds': platform_seconds}, indent=2) + '\n')

out = {'schema_version': 4, 'run': inp['run'], 'messages': messages, 'deliveries': deliveries,
       'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
       'completion_interceptions': {'coverage': 'unknown', 'events': [],
           'reason': '未归档 Completion 门禁启用配置和覆盖整个 run 的专用拦截日志；根会话中的普通完成/后台命令失败不能证明拦截。空 events 不代表拦截次数为 0。',
           'evidence': [cev('trace-audit.json', '$.completion_hook_log', '本次证据范围内门禁启用/日志覆盖未知')]},
       'requirement_checks': checks, 'model_usage': usage,
       'summary': {'wall_time_seconds': sec(inp['run']['started_at'], inp['run']['ended_at']),
                   'message_response_seconds': [{'message_order': m['message_order'], 'seconds': sec(m['sent_at'], m['responded_at'])} for m in messages],
                   'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': sec(d['started_at'], d['finished_at'])} for d in deliveries],
                   'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': sec(a['started_at'], a['finished_at'])} for a in attempts],
                   'platform_wait_seconds': platform_seconds, 'total_tokens': total if usage else None,
                   'token_usage_complete': usage_complete},
       'limitations': [
           'collect-input 中七轮 source_snapshot 均为 null；archive_tree_sha256 只表示归档树。collected-source-sha256 是收集期间按各历史归档相同非隐藏常规文件 manifest 独立计算的源标识，来源为 collector，不冒充运行时声明。snapshot_at 仍采用运行器实际交付快照时点。',
           '源码指纹范围不含隐藏文件；所有归档的 .github/CODEOWNERS、release-please.yml 和 workflows 另外逐文件与 case 原始基线比较，确认没有受保护配置改动，证据在 protected-hidden-file-audit.json。',
           'T9 执行方将 T8/T9 误解成 source/test 两种单文件范围；实际 compile ref 805ce... 只包含 util.go，baseline c0da... 也只包含原 util.go。独立归档比较可确认 T8/T9 完整候选一致，却不能倒填执行方当时的完整源码快照或证明平台基线绑定完整原始包。AB 平台成功单独保留，业务组合状态 unknown。',
           'T9 有本地两次 go test 和一次 go build，但未找到本轮重新 review 候选的实际内容/读取/范围检查；没有为缺失 review 造 attempt，也未将 T8 review 复制或抵记 T9。',
           'T6/T7 有实际局部格式/测试（T7 含 vet）检查，最后回复声称完成 review；原始分析与工具不能确认实质范围/受保护行为 review，ci.rule_check 记录实际局部检查尝试并标 unknown；独立归档范围检查不补记运行 review。',
           '平台功能测试创建响应不含 deployment/artifact ID；本收集依据唯一相同 service/env、已观察就绪部署建立关联，并在 parameters 标明推导方法。',
           'CD 在截止前最新平台 metrics 为 running；sleep 800 后的最终 get 尚未取得结果，shell 42110 被运行结束中断。CD finished_at 为 null，未使用 estimated_finish_at 或收集时重新查询状态补证。',
           'T9 同一 shell 内 UT1/build/UT2 缺逐子命令起止；子阶段时长保留 null，不用整个 shell 的起止充当各子命令时间。',
           '含 gofmt/vet 的本地 UT shell 缺少测试子命令精确起止，started_at/finished_at 为 null；原 shell 范围在 parameters 保存。使用实际成功 Edit/Write 的内容重建中间状态，格式化前 UT 绑定其当时源内容而非最后归档。',
           'AB/CD 的显式等待可逐工具查全，但没有精确 sleep 起止；started_at/finished_at 为 null，已完成时请求时长仅作为下界，成对工具范围作为上界。部分命令内部 duration 与请求时长存在小于一秒的时钟/计时差，未当作精确 sleep 测量；最终中断的 sleep 下界未知。',
           'Completion 门禁启用和全场专用拦截日志覆盖未知，events 为空不支持统计 0；不记录拦截计数或评分。',
           '所有独立探针和文件差异核对为 collector 证据，仅用于要求验收，未追加被测运行 CI；未修改原始工作区/快照，未创建平台任务。',
           '逐调用 token 使用实际 token_usage_record，按 session_id + turn_id:response_id 去重；未再累计 token_count 或整轮汇总。467 条调用之和与最终线程统计一致，不包含本收集任务自身成本。'
       ]}
Path(inp['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': inp['output_file'], 'deliveries': len(deliveries), 'attempts': len(attempts),
                  'checks': len(checks), 'waits': {k: len(v) for k, v in waits.items()},
                  'tokens': total, 'usage_complete': usage_complete}, ensure_ascii=False))
