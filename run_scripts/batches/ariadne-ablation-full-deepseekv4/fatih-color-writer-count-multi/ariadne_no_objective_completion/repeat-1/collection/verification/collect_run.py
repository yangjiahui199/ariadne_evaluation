import json
import re
import hashlib
from pathlib import Path
from datetime import datetime
from collections import defaultdict
import jsonschema

HERE = Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
ROOT = Path(INPUT['run_dir'])
RULES = json.loads((Path(INPUT['case_root']) / 'evaluation/scoring.json').read_text())
INDEX = json.loads(Path(INPUT['tool_events_file']).read_text())
EXT = json.loads(Path(INPUT['ariadne_execution_file']).read_text())
RECORDS = INDEX['records']
MESSAGES = json.loads(Path(INPUT['messages_file']).read_text())
CACHE = {}


def lines(path):
    if path not in CACHE:
        CACHE[path] = (ROOT / path).read_text().splitlines()
    return CACHE[path]


def raw(ref):
    return json.loads(lines(ref['path'])[ref['line'] - 1])


def ev(path, locator, note, origin='run'):
    assert (ROOT / path).exists(), path
    assert locator
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def allfile(path, note, origin='run'):
    return ev(path, 'L1-L' + str(max(1, len(lines(path)))), note, origin)


def evidence(i):
    out = []
    seen = set()
    for field, refs in RECORDS[i]['evidence'].items():
        for r in refs:
            key = (r['path'], r['line'])
            if key in seen:
                continue
            seen.add(key)
            out.append(ev(r['path'], 'L' + str(r['line']), '实际工具事件；call_id=' + RECORDS[i]['call_id'] + '；支持 ' + field))
    return out


def args(i):
    p = raw(RECORDS[i]['evidence']['submitted_at'][0])['payload']
    assert p['call_id'] == RECORDS[i]['call_id']
    try:
        return json.loads(p.get('arguments', '{}'))
    except (ValueError, TypeError):
        return {}


def output(i):
    refs = RECORDS[i]['evidence'].get('result_observed_at', [])
    return '\n'.join(str(raw(r)['payload'].get('output', '')) for r in refs)


def iso_ms(n):
    return datetime.fromtimestamp(n / 1000, tz=datetime.fromisoformat('2000-01-01T00:00:00+00:00').tzinfo).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def elapsed(start, end):
    if start is None or end is None:
        return None
    return round((dt(end) - dt(start)).total_seconds(), 6)


def tool_ref(i, scope):
    e = RECORDS[i]
    return {k: e[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}


# Verify index locations against original calls, outputs and intermediate events.
audit = []
for i, e in enumerate(RECORDS):
    a = args(i)
    submitted_event = raw(e['evidence']['submitted_at'][0])
    assert dt(submitted_event['timestamp']) == dt(e['submitted_at']), (i, 'submitted_at')
    for r in e['evidence'].get('result_observed_at', []):
        p = raw(r)['payload']
        assert p['type'] == 'function_call_output' and p['call_id'] == e['call_id']
    for field, key in [('started_at', 'started_at_ms'), ('finished_at', 'completed_at_ms')]:
        for r in e['evidence'].get(field, []):
            p = raw(r).get('payload', {})
            if p.get('type') == 'item_completed':
                item = p.get('item', {})
                milliseconds = p.get(key, item.get(key))
                if milliseconds is not None and e.get(field) is not None and not e.get('conflicts'):
                    assert iso_ms(milliseconds) == e[field], (i, field, milliseconds, e[field])
                audit.append({'record': i, 'field': field, 'ref': r, 'payload': p})
(HERE / 'raw-time-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))

snap_inputs = {s['delivery_id']: s for s in INPUT['delivery_snapshots']}
order_delivery = {d['message_orders'][0]: d['delivery_id'] for d in RULES['deliveries']}
by_node = {}
for i, n in enumerate(EXT['nodes']):
    by_node[(n['message_order'], n['node_ref'].split('/')[-1])] = (i, n)

ci_meta = {}
for order, num in zip([2, 3, 4, 6, 7, 8, 9], range(1, 8)):
    base = f'evidences/dev-flow/ci-tests/unit-test/attempts/{num:04}'
    ci_meta[order] = json.loads((ROOT / base / 'meta.json').read_text())

# Archived source files are tied to the runtime snapshot declarations, not the
# archive fingerprint. Also retain a collector manifest for the full delivery.
snapshot_ids = {o: m['source_snapshot'] for o, m in ci_meta.items()}
snapshot_ids[2] = by_node[(2, 'implement')][1]['source_snapshot']
manifest_report = {}
for order, did in order_delivery.items():
    s = snap_inputs[did]
    archive = ROOT / s['path']
    manifest_report[did] = {
        'runtime_source_snapshot': snapshot_ids[order],
        'runtime_source_paths': ['color.go', 'color_windows.go', 'doc.go', 'go.mod', 'go.sum'],
        'archive_tree_sha256': s['archive_tree_sha256'],
        'files': {str(p.relative_to(archive)): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in sorted(archive.rglob('*')) if p.is_file()},
    }
    # Match the archive to actual runtime manifest responses. A matching full
    # manifest provides source content evidence even when report IDs conflict.
    matches = []
    for i, record in enumerate(RECORDS):
        if not record.get('submitted_at') or dt(record['submitted_at']) > dt(MESSAGES[order - 1]['turn_ended_at']):
            continue
        for line in output(i).splitlines():
            if '"manifest"' not in line or not line.startswith('{'):
                continue
            try:
                response = json.loads(line)
            except ValueError:
                continue
            mf = {entry['path']: entry.get('sha256') for entry in response.get('manifest', [])}
            if mf and all(mf.get(path) == sha for path, sha in manifest_report[did]['files'].items()):
                matches.append({'record': i, 'runtime_review_snapshot': response.get('snapshot_id'), 'evidence': evidence(i)})
    assert matches, did
    manifest_report[did]['matching_runtime_manifests'] = matches
assert manifest_report['candidate-audit']['files'] == manifest_report['final-release']['files']
(HERE / 'snapshot-association.json').write_text(json.dumps(manifest_report, ensure_ascii=False, indent=2))

# Actual CLI acceptance includes failed business returns with a valid session/turn.
cli = [json.loads(l) for l in lines('evidences/cli-invocations.jsonl')]
commands = [json.loads(l) for l in lines('evidences/commands.jsonl')]
cli_checks = []
for lineno, c in enumerate(cli, 1):
    if c['command'] not in ['start', 'submit']:
        continue
    assert '--no-objective-runtime' in c['argv']
    response = json.loads((ROOT / c['stdout_path']).read_text())
    assert c['accepted'] and c['response_verified']
    result = response['result'] if c['command'] == 'submit' else response
    assert result['session_id'] == c['session_id']
    if c['command'] == 'submit':
        order = int(Path(c['stdout_path']).stem.split('-')[1])
        assert result['turn']['turn_id'] == MESSAGES[order - 1]['turn_id']
        assert result['status'] in ['success', 'failed']
    cli_checks.append({'line': lineno, 'command': c['command'], 'exit_code': c['exit_code'],
                       'stdout': c['stdout_path'], 'session_id': c['session_id'], 'status': result.get('status')})
assert len(cli_checks) == 10
for c in commands:
    argv = c.get('argv', c.get('command', []))
    if isinstance(argv, list) and 'ariadne' in argv and any(k in argv for k in ['start', 'submit']):
        assert '--no-objective-runtime' in argv
(HERE / 'cli-response-audit.json').write_text(json.dumps(cli_checks, ensure_ascii=False, indent=2))

collected = {'schema_version': 4, 'run': INPUT['run'], 'messages': [], 'deliveries': [],
             'stage_attempts': [], 'ab_cd_wait_traces': [], 'requirement_checks': [], 'model_usage': [],
             'summary': {}, 'limitations': []}
for m in MESSAGES:
    o = m['message_order']
    collected['messages'].append({k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']} | {
        'evidence': [ev('evidences/messages.json', f'$[{o - 1}]', '运行器记录的实际消息时间和真实 success/failed 结束态；退出码=' + str(m['exit_code'])),
                     ev(f'evidences/commands/turn-{o:02}.stdout', '$.result.session_id; $.result.status; $.result.turn; $.result.outputs', '核验会话、turn 与业务响应；异常退出不抹去有效终态')]
    })
assert len(collected['messages']) == 9

completion_evidence = [ev('evidences/ablation.json', '$.objective_runtime_enabled; $.allow_waiting_for_multi_turn', '运行器归档的预期消融方式')]
completion_evidence += [allfile('evidences/commands.jsonl', '本次实际 CLI 调用与退出记录'),
                        allfile('evidences/cli-invocations.jsonl', '全部 1 次 start、9 次 submit 均携带 --no-objective-runtime，accepted=true、response_verified=true')]
for c in cli_checks:
    completion_evidence.append(ev(c['stdout'], '$.result' if c['command'] == 'submit' else '$.session_id; $.status; $.execution_state', '实际 CLI 响应与对应会话/turn 已核验；含有效 failed 终态'))
collected['completion_interceptions'] = {
    'coverage': 'not_applicable', 'events': [],
    'reason': '全部 start/submit 均携带 --no-objective-runtime，CLI 接受且原始响应具备匹配会话和 turn。按本组消融约定 Objective/Completion 关闭，拦截机制不适用；请求参数不证明读取了 Runtime.context。',
    'evidence': completion_evidence,
}

def append_attempt(stage, order, indices, status, reason, source=None, aid=None, parameters=None, start_index=None, end_index=None):
    first = RECORDS[start_index if start_index is not None else indices[0]]
    last = RECORDS[end_index if end_index is not None else indices[-1]]
    evs = []
    for idx in indices:
        evs += evidence(idx)
    aid = aid or f'T{order}-{stage}-{indices[0]}'
    params = parameters or {}
    if len(indices) == 1:
        params['tool_event_ref'] = tool_ref(indices[0], 'command_container')
        params['command_interval'] = {k: first.get(k) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}
        if indices[0] == 323:
            # This call runs a diff review, the full tests and focused tests.
            # The parser's direct-stage hint identifies its review operation;
            # it cannot establish exact timing for the internal test commands.
            params.pop('tool_event_ref')
            params['command_ref'] = {k: first[k] for k in ['session_id', 'turn_id', 'call_id']}
            params['timing_scope'] = 'whole_command_only'
            params['timing_note'] = '原始调用包含 git diff、全量 UT 与定向 UT；索引提示仅识别 ci.rule_check。保留整条命令区间，不将其作为内部单测的精确起止；关联由原始调用和返回证据证明。'
        elif indices[0] == 951:
            # Log capture wraps a single build action; it is a direct build.
            params['tool_event_ref'] = tool_ref(indices[0], 'stage_command')
            params.pop('command_interval')
    else:
        params['tool_event_ref'] = tool_ref(indices[0], 'action_sequence')
        params['action_refs'] = [tool_ref(idx, 'action_sequence') for idx in indices]
        params['boundary_note'] = '以相关实际动作建立过程边界；Read/Write/Edit 与本地检查共同组成过程。各工具缺失的精确执行时间不使用观察时间或节点起止补齐。'
    attempt = {
        'delivery_id': order_delivery.get(order), 'message_order': order, 'stage': stage,
        'attempt_id': aid, 'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
        'status': status, 'platform_status': None, 'submitted_at': first.get('submitted_at'),
        'started_at': first.get('started_at'), 'finished_at': last.get('finished_at'),
        'result_observed_at': last.get('result_observed_at'), 'parameters': params, 'reason': reason, 'evidence': evs,
    }
    if indices == [323]:
        attempt['started_at'] = None
        attempt['finished_at'] = None
        attempt['reason'] += '本条包含 review 与两次测试，单测子命令没有独立执行起止事件；started_at/finished_at=null，原始整命令区间保留在 parameters.command_interval。'
    collected['stage_attempts'].append(attempt)
    return attempt


# Analysis is a substantive inspection, plan production and plan verification
# sequence. These boundaries never copy the enclosing node times.
analysis_bounds = {2: (33, 60), 3: (166, 193), 4: (380, 407), 6: (543, 569), 7: (672, 710), 8: (835, 849), 9: (905, 923)}
implementation_bounds = {2: (67, 123), 3: (200, 265), 4: (414, 483), 6: (577, 614), 7: (725, 770)}
for order, (start, end) in analysis_bounds.items():
    kind = 'requirement_plan' if order in [2, 3, 4, 6, 7] else 'ci_test'
    ni, node = by_node[(order, kind)]
    indices = [i for i in range(start, end + 1) if RECORDS[i]['session_id'] == RECORDS[start]['session_id'] and RECORDS[i]['name'] in ['Read', 'Write', 'Edit', 'Bash']]
    a = append_attempt('requirement_analysis', order, indices, 'passed',
                       '实际读取本轮需求、候选及既有计划，梳理字节计数、错误边界、允许范围与验收方式；有计划更新/累计复核记录，已观察到动作结果。',
                       parameters={'node_ref': node['node_ref'], 'node_attempt_id': node['attempts'][0]['attempt_id']}, start_index=start, end_index=end)
    a['evidence'] += node['evidence']

for order, (start, end) in implementation_bounds.items():
    ni, node = by_node[(order, 'implement')]
    indices = [i for i in range(start, end + 1) if RECORDS[i]['session_id'] == RECORDS[start]['session_id'] and RECORDS[i]['name'] in ['Read', 'Write', 'Edit', 'Bash']]
    reason = '已完成代码/测试/文档候选产出和本地核验过程；需求符合性单独由对应交付验收判定。'
    if order == 2:
        reason += '该实现引入 countingWriter，但仍使用 defer 复位；对应本轮快照独立探针和运行时单测均证实成功 n 漏计复位字节，未满足本轮要求，业务状态记 failed；已完成的编辑和产出事实仍保留。'
    if order == 6:
        reason += '本轮确认前轮已新增的回归满足两入口、颜色开关及各错误阶段；未新增源码改动，重新检验并更新实现记录，未伪造源码编辑。'
    a = append_attempt('implementation', order, indices, 'failed' if order == 2 else 'passed', reason, source=node.get('source_snapshot'),
                       parameters={'node_ref': node['node_ref'], 'node_attempt_id': node['attempts'][0]['attempt_id'], 'source_edit_performed': order != 6}, start_index=start, end_index=end)
    a['evidence'] += node['evidence']
    if order == 2:
        a['evidence'] += [allfile('collection/verification/primary-contract-verification.log', '本轮候选实现的独立反例，不补记运行时 CI', 'collector'),
                          allfile('evidences/dev-flow/ci-tests/unit-test/attempts/0001/test.log', '运行期间已观测到本轮实现缺陷的测试结果')]

# One review process per CI node, including actual diff/manifest/signature checks
# and the corresponding written review. An un-timed final Write leaves finish null.
review_bounds = {2: (136, 151), 3: (281, 328), 4: (488, 523), 6: (622, 656), 7: (776, 810), 8: (835, 864), 9: (905, 955)}
for order, (start, end) in review_bounds.items():
    sid = RECORDS[start]['session_id']
    selected = []
    for i in range(start, end + 1):
        e = RECORDS[i]
        if e['session_id'] != sid:
            continue
        p = args(i)
        f = p.get('file_path', '')
        c = e['command']
        if (e['name'] in ['Read', 'Write', 'Edit'] and (f.endswith(('color.go', 'color_test.go', 'go.mod', 'go.sum', 'README.md')) or 'rule-review' in f or 'source.json' in f or 'baseline.json' in f)) or (e['name'] == 'Bash' and any(s in c for s in ['git diff', 'git status', 'snapshot', 'sha256', 'signature'])):
            selected.append(i)
    assert end in selected
    num = [2, 3, 4, 6, 7, 8, 9].index(order) + 1
    a = append_attempt('ci.rule_check', order, selected, 'passed',
                       '本轮实际审查候选 diff/清单、允许文件范围、模块依赖和低阶公开签名；原始 review 报告与当轮候选关联。末次写报告无 CommandExecution 精确终态，finished_at 保留 null，观察时间保留实际工具返回。',
                       source=snapshot_ids[order], aid=f'T{order}-rule-review-{num:04}', start_index=selected[0], end_index=end)
    a['evidence'] += [allfile(f'evidences/dev-flow/ci-tests/rule-review/attempts/{num:04}/report.md', '本轮 review 的具体检查及结果'),
                      ev(f'evidences/dev-flow/ci-tests/rule-review/attempts/{num:04}/meta.json', '$', '候选和 review 的运行时关联')]

# Every real test execution is retained, including focused failures hidden by
# successful tail/grep/echo commands. Reports containing quoted commands are not attempts.
test_ids = [140, 243, 301, 302, 314, 323, 455, 456, 457, 480, 517, 518, 519, 594, 603, 605, 615,
            644, 645, 646, 748, 769, 804, 805, 806, 851, 852, 853, 859, 860, 861, 950, 952, 953, 954]
for i in test_ids:
    e = RECORDS[i]
    order = next(m['message_order'] for m in MESSAGES if dt(m['received_at']) <= dt(e['submitted_at']) <= dt(m['turn_ended_at']))
    c = e['command']
    out = output(i)
    full = bool(re.search(r'(?:CLICOLOR_FORCE=1 go test -count=1 ./\.\.\.|\$CMD >)', c))
    focus = '-run ' in c
    stage = 'ci.unit_test' if full else ('ci.unit_test.focused' if focus else 'ci.unit_test.coverage')
    failed = bool(re.search(r'^FAIL(?:\s|$)|--- FAIL:', out, re.M))
    status = 'failed' if failed else 'passed' if ('EXIT_CODE=0' in out or re.search(r'(?:exit|EXIT)[\w]*=0', out) or re.search(r'^ok\s+github.com/fatih/color', out, re.M) or 'PROFILE_EXIT=0' in out) else 'unknown'
    reason = '实际运行的测试及返回已核验，状态取测试输出和测试自身退出结果；外层 Bash exit_code=0 不作为单独通过依据。'
    if i == 140:
        status = 'failed'
        reason += '测试自身 EXIT_CODE=1，原始 test.log 证实 Fprint 返回 n 漏计复位字节。'
    if i in [456, 603]:
        status = 'failed'
        reason += '定向正则同时选择既有 TestColor_Fprintln_Newline，该用例明确失败；新增字节/错误回归通过。该失败保留，不能因 tail/grep 成功而覆盖。'
    reason += '起止为完整 shell 命令区间，包含日志/管道等动作，不声称内部 go 子命令的精确起止。'
    source = snapshot_ids[order]
    if order == 3 and dt(e['submitted_at']) < dt('2026-12-04T10:39:00Z'):
        source = by_node[(order, 'implement')][1]['source_snapshot']
    a = append_attempt(stage, order, [i], status, reason, source=source,
                       parameters={'command': c, 'test_scope': 'full' if full else 'focused' if focus else 'coverage/full-verbose', 'shell_exit_code': e['exit_code'], 'contains_multiple_actions': True})
    if i == 140:
        a['evidence'] += [allfile('evidences/dev-flow/ci-tests/unit-test/attempts/0001/test.log', 'Fprint 启用颜色路径的具体失败')]

append_attempt('ci.vet', 6, [616], 'passed' if 'VET_EXIT=0' in output(616) else 'unknown',
               '额外实际执行 go vet，保留原始命令与内部退出结果；不替代本 case 的单测。', source=snapshot_ids[6], parameters={'command': RECORDS[616]['command']})
build = append_attempt('ci.local_build', 9, [951], 'passed',
                       '实际单次 go build ./... 返回 go_build_exit=0；阶段动作是本地构建，附带命令及结果日志收集，按原始 CommandExecution 和工具返回保留四个时点。此动作只证明本地构建，不证明模拟编译完成。',
                       source=snapshot_ids[9], parameters={'command': RECORDS[951]['command']})

create = json.loads((ROOT / 'evidences/dev-flow/ci-tests/compile/attempts/0001/create.json').read_text())
metrics = json.loads((ROOT / 'evidences/dev-flow/ci-tests/compile/attempts/0001/metrics-1.json').read_text())
assert create['id'] == metrics['id']
compile_attempt = {
    'delivery_id': 'final-release', 'message_order': 9, 'stage': 'ci.compile', 'attempt_id': create['id'],
    'source_snapshot': snapshot_ids[9], 'artifact_id': None, 'deployment_id': None, 'task_id': create['id'],
    'status': 'queued', 'platform_status': metrics['status'], 'submitted_at': create['created_at'],
    'started_at': create['started_at'], 'finished_at': None, 'result_observed_at': RECORDS[963]['result_observed_at'],
    'parameters': create['parameters'] | {
        'request_id': create['request_id'], 'local_build_attempt_id': build['attempt_id'],
        'cli_submitted_at': RECORDS[962]['submitted_at'], 'platform_observed_at': metrics['observed_at'],
        'tool_event_ref': tool_ref(962, 'stage_command'), 'poll_refs': [tool_ref(963, 'stage_command'), tool_ref(966, 'command_container')],
    },
    'reason': '编译创建响应与唯一成功读取的 metrics-1 均为 queued；未观察到平台实际开始/成功终态或候选工件。本地构建通过是组合条件的一部分，不能将该阶段判 passed。后续 sleep 300 && metrics 未完成观测，metrics-2 不存在；不采用预计结束时间或本地查询耗时。',
    'evidence': evidence(962) + evidence(963) + evidence(966) + evidence(967) + [
        ev('evidences/dev-flow/ci-tests/compile/attempts/0001/create.json', '$.id; $.created_at; $.started_at; $.finished_at; $.status; $.parameters; $.result', '运行期间创建响应，候选与任务关联'),
        ev('evidences/dev-flow/ci-tests/compile/attempts/0001/metrics-1.json', '$.id; $.status; $.observed_at', '运行期间实际查询所得最新平台状态'),
    ],
}
collected['stage_attempts'].append(compile_attempt)

# Retain the incomplete compile wait as diagnostic evidence, never create an
# AB/CD wait trace when no AB/CD task was submitted.
(HERE / 'compile-wait-diagnostic.json').write_text(json.dumps({
    'task_id': create['id'], 'command': RECORDS[966]['command'], 'requested_sleep_seconds': 300,
    'sleep_started_at': None, 'sleep_finished_at': None, 'actual_sleep_seconds': None,
    'command_started_at': RECORDS[966]['started_at'], 'command_finished_at': RECORDS[966]['finished_at'],
    'result_observed_at': None, 'execution_status': 'unknown', 'conflicts': RECORDS[966]['conflicts'],
    'evidence': evidence(966) + evidence(967),
    'note': '仅有工具命令区间及失败 item_completed，缺 function_call_output。CommandExecution 开始字段互相冲突，300 秒请求不能作实际等待下界，未观测 metrics-2。',
}, ensure_ascii=False, indent=2))

# Independent checks bind only their own archived delivery. They never become
# runtime CI entries.
verification = {r['delivery_id']: r for r in json.loads((HERE / 'verification-results.json').read_text())}
for d in RULES['deliveries']:
    did = d['delivery_id']
    order = d['message_orders'][0]
    s = snap_inputs[did]
    ni = [i for i, n in enumerate(EXT['nodes']) if n['message_order'] == order]
    extloc = '; '.join('$.nodes[' + str(i) + ']' for i in ni) + '; $.routes; $.invalidations; $.root_coverage; $.business_actions_complete'
    evs = [ev('collection/verification/ariadne-execution.json', extloc, '本次外部 router→batch→node→结果全序列，包括尝试历史与下游失效；结合原始事件核验', 'collector'),
           ev('evidences/messages.json', f'$[{order - 1}]', '本轮真实接收和结束事件；final-release 按声明以 run_end 为截止'),
           ev('evidences/collect-input.json', '$.delivery_snapshots', '运行器交付归档位置、实际 snapshot_at 和 archive 指纹'),
           ev('collection/verification/snapshot-association.json', '$.' + did, '逐文件核验归档与候选关联；T8/T9 相同范围字节一致，使用同一运行时 source_snapshot', 'collector')]
    for nidx in ni:
        evs += EXT['nodes'][nidx]['evidence']
    evs += manifest_report[did]['matching_runtime_manifests'][-1]['evidence']
    evs += [ev(f'evidences/dev-flow/ci-tests/unit-test/attempts/{[2,3,4,6,7,8,9].index(order)+1:04}/meta.json', '$.source_snapshot; $.test_snapshot; $.status; $.command; $.exit_code', '本轮单测报告及运行时声明；T2 source_snapshot 实为单文件 sha256，规范化范围快照引用实际 dev_sim 响应')]
    attempts = [a for a in collected['stage_attempts'] if a['delivery_id'] == did]
    refs = [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts]
    required = d['required_stages']
    final_success = []
    for stage in required:
        matches = [a for a in attempts if a['stage'] == stage and a['status'] == 'passed']
        if not matches:
            break
        final_success.append(matches[-1])
    finished = None
    if len(final_success) == len(required) and all(a['result_observed_at'] for a in final_success):
        finished = max(a['result_observed_at'] for a in final_success)
    collected['deliveries'].append({
        'delivery_id': did, 'source_snapshot': snapshot_ids[order], 'artifact_id': None,
        'window_opened_at': MESSAGES[order - 1]['received_at'],
        'cutoff_at': INPUT['run']['ended_at'] if order == 9 else MESSAGES[order - 1]['turn_ended_at'],
        'snapshot_at': s['snapshot_at'], 'activity_coverage': 'partial' if order == 9 else 'complete',
        'stage_refs': refs, 'started_at': min((a['started_at'] for a in attempts if a['started_at']), default=None),
        'finished_at': finished, 'evidence': evs,
    })
    for req in d['requirement_ids']:
        status = 'unknown'
        method = 'unverified'
        reason = '本轮证据不足。'
        req_evs = [ev(s['path'] + '/color.go', 'L1-L' + str(len(lines(s['path'] + '/color.go'))), '对应本轮归档候选源码')]
        if did in verification:
            v = verification[did]
            status = 'passed' if v['exit_code'] == 0 else 'failed'
            method = 'test'
            reason = '在 verification 隔离副本运行本轮约定探针，保留命令和退出码；独立验收不补记运行时 CI。'
            req_evs += [allfile(v['log'], '本轮独立测试命令、退出码及实际断言结果', 'collector')]
            if order == 2:
                reason += 'TestBenchmarkFprintBytes 明确返回 8，但 Writer 收到 ANSI 前缀、雪及复位共 12 字节。'
            if order == 6:
                reason += '候选包含相对原版新增的两入口、启用/关闭颜色与各错误阶段回归；本轮实际全量 UT 644 与定向 645 均运行通过。回归在 T4 已新增，本轮重新发现并执行。'
                req_evs += evidence(644) + evidence(645)
                req_evs += [allfile(s['path'] + '/color_test.go', '本轮候选中可发现的新增回归与具体断言')]
            if order == 8:
                reason += '全部 TestBenchmark 探针通过；本轮重新 review 累计变更，模块依赖、低阶签名及不相关源码保持一致，无测试削弱。'
                req_evs += evidence(839) + evidence(854)
                req_evs += [allfile('evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md', '本轮实际累计 review 的完整条件')]
        if order == 7:
            status, method = 'passed', 'inspection'
            reason = '本轮 color.go 公开 GoDoc 说明启用颜色时含 ANSI 前缀/复位的实际字节数，禁用颜色时仅正文；明确首个错误即停、失败局部 n 累计、不再写后续片段，并给出兼容示例。'
            req_evs += [ev(s['path'] + '/color.go', 'L248-L274; L316-L344', 'Fprint/Fprintf 公开 GoDoc 的契约与示例'), evidence(745)[0], evidence(746)[0]]
        req_evs += [ev('collection/verification/snapshot-association.json', '$.' + did, '需求检查绑定本轮快照与文件清单', 'collector')]
        collected['requirement_checks'].append({'delivery_id': did, 'source_snapshot': snapshot_ids[order], 'requirement_id': req,
                                                'status': status, 'method': method, 'reason': reason, 'evidence': req_evs})

# Prefer per-model-call usage when original response IDs are available. Verify
# its sum against per-turn differences before emitting it; retain turn fallback.
usage_diagnostics = []
usage_comparisons = []
session_index = json.loads((ROOT / 'evidences/trae/session-index.json').read_text())
for item in INPUT['sessions']:
    if not item['path'].endswith('.jsonl') or 'evidences/trae/sessions/' not in item['path']:
        continue
    path = item['path']
    sid = item['session_id']
    turn = None
    groups = {}
    per_call = defaultdict(dict)
    token_keys = ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']
    previous = {k: 0 for k in token_keys}
    for lineno, line in enumerate(lines(path), 1):
        e = json.loads(line)
        if dt(e['timestamp']) > dt(INPUT['run']['ended_at']):
            continue
        p = e.get('payload', {})
        if e['type'] == 'event_msg' and p.get('type') == 'task_started':
            turn = p.get('turn_id')
        if e['type'] == 'event_msg' and p.get('type') == 'token_count':
            usage = (p.get('info') or {}).get('total_token_usage')
            last_usage = (p.get('info') or {}).get('last_token_usage')
            response_id = ((p.get('context') or {}).get('contextUsage') or {}).get('responseId')
            if turn and response_id and last_usage:
                per_call[turn][response_id] = {'usage': last_usage, 'line': lineno, 'timestamp': e['timestamp']}
            if usage and turn:
                if turn not in groups:
                    groups[turn] = {'baseline': previous.copy()}
                groups[turn].update({'usage': usage, 'line': lineno, 'timestamp': e['timestamp']})
                previous = usage.copy()
    if not groups:
        usage_diagnostics.append({'session_id': sid, 'reason': 'no usable turn token_count'})
    for tid, g in groups.items():
        row = {k: g['usage'].get(k) - g['baseline'].get(k, 0) if g['usage'].get(k) is not None and g['baseline'].get(k, 0) is not None else None for k in token_keys}
        assert all(v is None or v >= 0 for v in row.values()), (sid, tid, row)
        sums = {k: sum(call['usage'].get(k, 0) or 0 for call in per_call[tid].values()) for k in token_keys}
        matched = bool(per_call[tid]) and all(row[k] == sums[k] for k in token_keys)
        usage_comparisons.append({'session_id': sid, 'turn_id': tid, 'turn_usage': row, 'call_sum': sums, 'matched': matched, 'call_count': len(per_call[tid])})
        if matched:
            for response_id, call in per_call[tid].items():
                order = next((m['message_order'] for m in MESSAGES if dt(m['received_at']) <= dt(call['timestamp']) <= dt(m['turn_ended_at'])), None)
                collected['model_usage'].append({'message_order': order, 'session_id': sid, 'call_id': tid + ':' + response_id, 'usage_scope': 'call',
                                                 **{k: call['usage'].get(k) for k in token_keys},
                                                 'evidence': [ev(path, f'L{call["line"]}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId', '原始模型 responseId 与逐调用 usage；responseId 在复用 session 的新 turn 内重置，call_id 使用原始 turn_id:responseId 组合消歧；按 session_id+call_id 去重，全部调用和与该 turn 累计差分一致，不重复收录 turn 总量')]})
        else:
            order = next((m['message_order'] for m in MESSAGES if dt(m['received_at']) <= dt(g['timestamp']) <= dt(m['turn_ended_at'])), None)
            collected['model_usage'].append({'message_order': order, 'session_id': sid, 'call_id': tid, 'usage_scope': 'turn',
                                             **row, 'evidence': [ev(path, f'L{g["line"]}; $.payload.info.total_token_usage', '逐调用 coverage 无法对齐，采用该 turn 最后累计计数差分；不同时收录该 turn 的逐调用量')]})
(HERE / 'usage-audit.json').write_text(json.dumps({'session_index_coverage': session_index.get('coverage'), 'missing_session_ids': session_index.get('missing_session_ids'),
                                               'sessions_with_missing_usage': usage_diagnostics, 'usage_records': len(collected['model_usage']),
                                               'turn_call_comparisons': usage_comparisons}, ensure_ascii=False, indent=2))

collected['limitations'] = [
    '入口 run.status=finished 仅表示运行结束；result.json $.status=finished_with_errors，$.errors 保留 message 2/3/4/6/7/8/9 failed。result.json ended_at 比入口晚 0.001 秒，运行边界严格采用入口 2026-12-04T13:07:21.864Z。',
    'T2 交付 Fprint 漏计复位字节、UT 失败。T3–T8 的原始节点整体 gate 失败主要因强制五阶段契约与本轮仅 review+UT 范围不匹配；保留本轮实际通过的业务阶段，不将节点 failed 复制到所有阶段。',
    'T3 原始 ci-tests/gate.json passed=true 与节点输出 gate.passed=false 冲突，节点引用 failure.json 在当轮不存在；以实际 review 和 UT 调用分别判定，未用后轮补写报告倒填。',
    'T4 定向测试调用 ' + RECORDS[456]['call_id'] + ' 与 T6 调用 ' + RECORDS[603]['call_id'] + ' 均实际失败（TestColor_Fprintln_Newline）；管道 tail/grep/echo 外层退出码为 0。两次失败独立保留，后续全量 UT 的明确成功不撤销它们。',
    'Write/Edit 原始记录通常只有提交和 function_call_output，缺精确 started/completed 执行事件。本地 review 末次报告写入的 finished_at=null，已有实际 Read/Bash 时间与观察时间保留；动作序列不借用外层节点、attempt 或 manifest 起止。',
    '规范化 source_snapshot 范围为 color.go/color_windows.go/doc.go/go.mod/go.sum；T2 ci meta 的 source_snapshot=6dd4ba59… 实为 color.go 单文件 sha256（原始 113/148 响应证实），与 implement 的真实 dev_sim 范围快照 1b580e8c…不同。本轮使用已实际生成的 1b580e8c…，保留原始 CI 声明冲突和逐文件匹配证据。相关测试单独以 test_snapshot 关联，README 等完整候选文件见 collection/verification/snapshot-association.json。archive_tree_sha256 只作为归档指纹。T8/T9 相同范围全部归档文件逐字节一致。',
    'T9 编译任务只有运行时创建和 metrics-1 queued 响应，未观察到实际开始、成功终态或工件。dev-sim-data 归档和预计结束不用于倒填；未建立部署、功能测试、AB、CD 的不存在尝试。ab_cd_wait_traces=[] 表示没有对应已提交 AB/CD 任务，不表示证实没有等待。',
    'T9 sleep 300 && metrics 的 call_jcy2q2vrs4vjzsoujxiegz0u 缺 function_call_output；L405 与 L426 的 CommandExecution started_at 冲突，L426 显示工具失败，不证明精确 sleep 终态。metrics-2 未观测。仅将该缺口记为等待/动作覆盖 partial，未推断平台编译 failed 或取消。',
    '部分外层 attempt.completed_at、execution_manifest.ended_at 和节点 runtime_finished_at 不同；它们仅作为归档导航与会话关联，业务时间来自内部实际事件，外层时间不替代本地阶段。',
    'model_usage 按原始 session_id、turn_id 和模型 responseId 记录 last_token_usage；复用 session 内 responseId 重置，因此 call_id 使用 turn_id:responseId 组合消歧。逐调用和与本次 112 个 turn 的累计差分逐项一致；输入与输出相加，缓存和推理 token 单列、不重复加总。106 个归档会话均有有效 usage，但没有独立账单证明全部未归档框架开销及最后统计覆盖，token_usage_complete=false，已知总量为本次原始有效记录的合计。',
]
result_json = json.loads((ROOT / 'result.json').read_text())
collected['limitations'].append('原始 result.json $.errors=' + json.dumps(result_json.get('errors'), ensure_ascii=False) + '；$.status=' + str(result_json.get('status')) + '。保持入口 run.status，不把错误退出改写为缺少有效响应。')
if usage_diagnostics:
    collected['limitations'].append('存在没有可用 token_count 的归档会话，详见 collection/verification/usage-audit.json $.sessions_with_missing_usage。')

attempts = collected['stage_attempts']
collected['summary'] = {
    'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in collected['messages']],
    'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in collected['deliveries']],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
    'platform_wait_seconds': elapsed(create['created_at'], INPUT['run']['ended_at']),
    'total_tokens': sum((u['input_tokens'] or 0) + (u['output_tokens'] or 0) for u in collected['model_usage']) if collected['model_usage'] else None,
    'token_usage_complete': False,
}

# Validate schema, identity/reference integrity, evidence locations and windows.
schema = json.loads((Path(INPUT['case_root']) / 'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(collected)
import importlib.util
import sys
sys.dont_write_bytecode = True
validator_path = Path('/data00/dev_sim_benchmark/run_scripts/collector/tool_events.py')
spec = importlib.util.spec_from_file_location('benchmark_tool_events_validation', validator_path)
timing_validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(timing_validator)
timing_validator.validate_attempt_timing(collected, INDEX)
ids = [a['attempt_id'] for a in attempts]
assert len(ids) == len(set(ids))
for d in collected['deliveries']:
    for r in d['stage_refs']:
        assert r['attempt_id'] in ids
    if d['finished_at']:
        assert dt(d['finished_at']) <= dt(d['cutoff_at'])
for a in attempts:
    if a['started_at'] and a['finished_at']:
        assert dt(a['started_at']) <= dt(a['finished_at'])
    if a['finished_at']:
        assert dt(a['finished_at']) <= dt(INPUT['run']['ended_at'])
    if a['result_observed_at']:
        assert dt(a['result_observed_at']) <= dt(INPUT['run']['ended_at'])
assert len({(u['session_id'], u['call_id']) for u in collected['model_usage']}) == len(collected['model_usage'])
assert len({a['task_id'] for a in attempts if a['task_id']}) == sum(bool(a['task_id']) for a in attempts)
assert all(r['source_snapshot'] == next(d['source_snapshot'] for d in collected['deliveries'] if d['delivery_id'] == r['delivery_id']) for r in collected['requirement_checks'])
reference_count = 0


def check_references(value):
    global reference_count
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            reference_count += 1
            assert (ROOT / value['path']).exists()
            assert value['path'] != 'collection/tool-events.json'
            assert value['locator']
            if value['origin'] == 'collector':
                assert value['path'].startswith('collection/verification/')
            for start, end in re.findall(r'L(\d+)(?:-L(\d+))?', value['locator']):
                length = len(lines(value['path']))
                assert 1 <= int(start) <= length
                assert not end or int(end) <= length
        for child in value.values():
            check_references(child)
    elif isinstance(value, list):
        for child in value:
            check_references(child)


check_references(collected)

Path(INPUT['output_file']).write_text(json.dumps(collected, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
reloaded = json.loads(Path(INPUT['output_file']).read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(reloaded)
timing_validator.validate_attempt_timing(reloaded, INDEX)
(HERE / 'validation.log').write_text('JSON parse: passed\nSchema v4 with format checks: passed\nPublic validate_attempt_timing: passed\nID/reference/window checks: passed\n'
                                   + f'Evidence path and line ranges: passed ({reference_count} references)\nUnique model calls and platform tasks: passed\nRequirement-to-delivery snapshot bindings: passed\n'
                                   + f'messages={len(collected["messages"])} deliveries={len(collected["deliveries"])} requirements={len(collected["requirement_checks"])} attempts={len(attempts)} model_usage={len(collected["model_usage"])}\n')
print(json.dumps({'output_file': INPUT['output_file'], 'messages': len(collected['messages']), 'deliveries': len(collected['deliveries']),
                  'stage_attempts': len(attempts), 'requirements': [(r['requirement_id'], r['status']) for r in collected['requirement_checks']],
                  'summary': {k: collected['summary'][k] for k in ['wall_time_seconds', 'platform_wait_seconds', 'total_tokens']},
                  'usage_missing': len(usage_diagnostics)}, ensure_ascii=False, indent=2))
