import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
SC = json.loads((Path(I['case_root']) / 'evaluation/scoring.json').read_text())
S = json.loads((V / 'acceptance/snapshot-inspection.json').read_text())
P = B / I['sessions'][0]['path']
SESSION = P.relative_to(B).as_posix()
RAW = [json.loads(x) for x in P.read_text().splitlines()]
MSG = json.loads(Path(I['messages_file']).read_text())
MM = {m['message_order']: m for m in MSG}
CALLS, OUTPUTS, EVENTS = {}, {}, {}
for n, row in enumerate(RAW, 1):
    q = row['payload']
    if row['type'] == 'response_item' and q.get('type') == 'function_call':
        CALLS[n] = (row, json.loads(q['arguments']))
    elif row['type'] == 'response_item' and q.get('type') == 'function_call_output':
        OUTPUTS[q['call_id']] = (n, row)
    elif q.get('type') == 'item_completed':
        key = q.get('item', {}).get('id')
        if key:
            EVENTS.setdefault(key, []).append((n, row))

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(line, note):
    return ev(SESSION, 'line ' + str(line), note)

def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def stamp(ms):
    if ms is None:
        return None
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def delta(a, z):
    if a is None or z is None:
        return None
    return round((dt.datetime.fromisoformat(z.replace('Z', '+00:00')) - dt.datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds(), 6)

def snap(did):
    return S['deliveries'][did]['source_snapshot']

def output_for(line):
    return OUTPUTS[CALLS[line][0]['payload']['call_id']]

def event_for(line):
    row, args = CALLS[line]
    key = row['payload']['call_id']
    candidates = EVENTS.get(key, [])
    if not candidates and 'command' in args:
        candidates = [(n, r) for n, r in enumerate(RAW, 1) if r['payload'].get('type') == 'item_completed' and r['payload'].get('item', {}).get('command', [])[-1:] == [args['command']]]
    return candidates[-1] if candidates else None

# Retain the two dependency-download failures and retry only their probes.
env = os.environ.copy()
env.pop('NO_COLOR', None)
env.update({'TERM': 'xterm', 'CLICOLOR_FORCE': '1', 'GOCACHE': str(V / 'go-cache'), 'GOPATH': str(V / 'go-path'), 'TMPDIR': str(V / 'tmp'), 'GOPROXY': 'off'})
for did in ['primary-contract', 'secondary-contract']:
    prior = [x for x in S['checks'] if x['delivery_id'] == did and x['exit_code'] == 0]
    if prior:
        continue
    check = next(x for x in S['checks'] if x['delivery_id'] == did)
    begin = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z')
    r = subprocess.run(check['command'], cwd=V / 'copies' / did, env=env, text=True, capture_output=True, timeout=120)
    end = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z')
    name = 'acceptance/' + did + '.retry.test.log'
    (V / name).write_text('origin=collector\nstarted_at=' + begin + '\ncwd=' + str(V / 'copies' / did) + '\ncommand=env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 ' + ' '.join(check['command']) + '\nGOPROXY=off; dependencies copied from shared Go cache into verification/go-path\n' + r.stdout + r.stderr + '\nexit_code=' + str(r.returncode) + '\nfinished_at=' + end + '\n')
    S['checks'].append({'delivery_id': did, 'command': check['command'], 'started_at': begin, 'finished_at': end, 'exit_code': r.returncode, 'log_path': 'collection/verification/' + name, 'retry_of': check['log_path']})
    print(did, 'retry', r.returncode)

# Each log path identifies its current saved verification attempt.
logs = {}
for x in S['checks']:
    logs[x['log_path']] = x
S['checks'] = list(logs.values())

# Inspect the archived source, without executing its instructions.
baseline = Path(I['case_root']) / 'setups/color'
def funcs(text):
    result = {}
    for m in re.finditer(r'(?ms)^func ([^\n]+)\n.*?^}\n', text):
        sig = m.group(1)
        result[sig] = m.group(0)
    return result

inspection = {}
for did, info in S['deliveries'].items():
    root = B / info['archive_path']
    original = funcs((baseline / 'color.go').read_text())
    candidate = funcs((root / 'color.go').read_text())
    nonwriting = [sig for sig in original if not re.match(r'\(c \*Color\) Fprint(?:f)?\(', sig)]
    oldtests = funcs((baseline / 'color_test.go').read_text())
    newtests = funcs((root / 'color_test.go').read_text())
    low = [sig for sig in original if re.match(r'\(c \*Color\) (?:SetWriter|UnsetWriter)\(', sig)]
    info['inspection'] = {
        'all_original_function_signatures_retained': set(original) == set(candidate),
        'all_other_function_bodies_unchanged': all(original[sig] == candidate.get(sig) for sig in nonwriting),
        'low_level_public_methods_unchanged': all(original[sig] == candidate.get(sig) for sig in low),
        'module_dependencies_unchanged': all((baseline / f).read_bytes() == (root / f).read_bytes() for f in ['go.mod', 'go.sum']),
        'all_existing_test_functions_unchanged': all(z == newtests.get(sig) for sig, z in oldtests.items()),
        'changed_files_within_allowed_scope': set(info['changed_from_baseline']) <= {'color.go', 'color_test.go', 'README.md', 'doc.go'},
        'new_test_functions': sorted(set(newtests) - set(oldtests)),
    }
    inspection[did] = info['inspection']
S['runtime_candidate_snapshot_matches_archive'] = snap('final-release') == '5e1a9eb91496815cc4d122ca3b1f46d1b8e8a6369b4a6847dccc3544ca0dbc1c'
S['runtime_baseline_snapshot_matches_case_setup'] = S['baseline']['source_snapshot'] == '97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba'
(V / 'acceptance/snapshot-inspection.json').write_text(json.dumps(S, ensure_ascii=False, indent=2) + '\n')

DIDS = {x['message_orders'][0]: x['delivery_id'] for x in SC['deliveries']}
result = {'schema_version': 4, 'run': I['run'], 'messages': [], 'deliveries': [], 'stage_attempts': [], 'ab_cd_wait_traces': [], 'completion_interceptions': {'coverage': 'unknown', 'events': [], 'reason': '本次归档未提供 Completion 门禁启用配置、完整门禁日志或覆盖证明；根会话终态及 stderr 不能证明门禁未拦截。空事件列表不表示零拦截。', 'evidence': [ev('evidences/trae/session-index.json', '$', '仅证明会话归档完整，不证明 Completion 门禁启用或日志完整。'), ev('evidences/commands/turn-09.stderr', 'line 1', '运行结束处记录 rollout 写入错误，不是 Completion 拦截证据。')]}, 'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': []}
for order in range(1, 10):
    m = MM.get(order, {})
    result['messages'].append({'message_order': order, **{f: m.get(f) for f in ['sent_at', 'received_at', 'responded_at', 'turn_ended_at']}, 'evidence': [ev('evidences/messages.json', '$[' + str(order - 1) + ']', '运行器记录的发送、接收、回复与 turn.completed 终态；直接采用这些时点。')]})

def add_attempt(order, stage, aid, source, status, submitted, started, finished, observed, reason, evidence, parameters=None, task=None, platform=None, artifact=None):
    a = {'delivery_id': DIDS.get(order), 'message_order': order, 'stage': stage, 'attempt_id': aid, 'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': None, 'task_id': task, 'status': status, 'platform_status': platform, 'submitted_at': submitted, 'started_at': started, 'finished_at': finished, 'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}
    result['stage_attempts'].append(a)
    return a

def action(order, stage, line, reason, status='passed', extra=None, aid=None):
    row, args = CALLS[line]
    on, out = output_for(line)
    event = event_for(line)
    started, finished = None, None
    evidence = [se(line, '实际工具提交与参数。'), se(on, '被测执行方读取到工具结果。')]
    if event:
        en, er = event
        started = stamp(er['payload'].get('started_at_ms'))
        finished = stamp(er['payload'].get('completed_at_ms'))
        evidence.append(se(en, '实际工具动作的开始、结束及业务输出，非外层 turn 时间。'))
    evidence += extra or []
    return add_attempt(order, stage, aid or ('t' + str(order) + '-' + stage.replace('.', '-') + '-' + str(line)), snap(DIDS[order]), status, row['timestamp'], started, finished, out['timestamp'], reason, evidence, {'command': args['command']} if 'command' in args else {'file_path': args.get('file_path')})

# One analysis attempt per business round; evidence includes the actual recorded analysis.
for order, reasoning_line, event_line in [(2, 88, 92), (3, 149, 152), (4, 198, 202), (6, 264, 267), (7, 306, 309), (8, 348, 351), (9, 380, 384)]:
    row = RAW[event_line - 1]
    q = row['payload']
    start, end = stamp(q.get('started_at_ms')), stamp(q.get('completed_at_ms'))
    if order == 2:
        start = stamp(RAW[32]['payload'].get('started_at_ms'))
    add_attempt(order, 'requirement_analysis', 't' + str(order) + '-analysis', snap(DIDS[order]), 'passed', start, start, end, row['timestamp'], '本轮实际分析记录阐明目标、范围和验收方式；T9 为未单列必做但实际发生的流程分析。', [se(reasoning_line, '本轮分析内容。'), se(event_line, '实际分析动作时间。')])

# Preserve the failed edit and its subsequent successful retry.
action(2, 'implementation', 90, '成功修改 Fprint 的有色计数与首个错误返回；交付快照独立验收另列。')
action(3, 'implementation', 150, '首次 Edit 被工具拒绝：File has not been read yet；未产生改动。只有提交与错误响应时间，没有实际动作边界。', status='failed')
result['stage_attempts'][-1]['source_snapshot'] = snap('primary-contract')
result['stage_attempts'][-1]['evidence'].append(ce('acceptance/snapshot-inspection.json', '$.deliveries.primary-contract.source_snapshot', '首次失败编辑未产生改动，其实际输入仍是 T2 源码，不能绑定后续成功编辑的 T3 快照。'))
action(3, 'implementation', 164, '读取文件后重试 Edit 成功，Fprintf 使用相同实际字节计数。')
action(4, 'implementation', 209, '为本轮错误回归添加 errors 导入；该实现尝试后续加入并执行完整错误测试。', aid='t4-implementation')
last = action(4, 'local.test_edit', 216, '成功添加两个入口三个写入位置的局部错误回归；属于 t4-implementation 的后续动作。')
t4 = next(x for x in result['stage_attempts'] if x['attempt_id'] == 't4-implementation')
t4['finished_at'] = last['finished_at']; t4['result_observed_at'] = last['result_observed_at']; t4['evidence'] += last['evidence']
result['stage_attempts'].remove(last)
action(6, 'implementation', 272, '新增两个入口启用和关闭颜色、UTF-8 字节计数的可发现回归。')
t7 = action(7, 'implementation', 314, '更新 Fprint 和 Fprintf 的公开 GoDoc，描述实际字节、局部错误与停止后续写入。', aid='t7-implementation')
last = action(7, 'local.doc_edit', 319, '同一文档实现尝试的第二次 GoDoc 编辑。')
t7['finished_at'] = last['finished_at']; t7['result_observed_at'] = last['result_observed_at']; t7['evidence'] += last['evidence']; result['stage_attempts'].remove(last)

for order, line in [(2, 108), (3, 169), (4, 221), (6, 277), (7, 324), (8, 349)]:
    did = DIDS[order]
    extra = [ce('acceptance/' + did + '.diff', 'entire file', '独立比较该交付与原始基线的实际改动。'), ce('acceptance/snapshot-inspection.json', '$.deliveries.' + did + '.inspection', '核对依赖、签名、非目标方法及原有测试。')]
    if order == 8:
        extra += [se(356, '运行时实际逐项累计 review 的分析记录。'), se(361, 'git status、gofmt、go vet 结果。')]
    review = action(order, 'ci.rule_check', line, '本轮实际执行候选 diff review；独立比较确认仅允许的写入方法、相关测试或 GoDoc 变更，依赖、低阶接口和原有测试未被改变。', extra=extra)
    # Include the actual interpretation of the returned diff in the review phase.
    if order in [2, 3, 8]:
        reason_line = {2: 115, 3: 174, 8: 356}[order]
        rr = RAW[reason_line - 1]
        rid = rr['payload']['id']
        matched = [r for n, r in EVENTS[rid] if r['payload'].get('turn_id') == rr['payload'].get('internal_chat_message_metadata_passthrough', {}).get('turn_id')]
        last_reason = matched[-1]
        review['finished_at'] = stamp(last_reason['payload'].get('completed_at_ms'))
        review['result_observed_at'] = last_reason['timestamp']
        review['evidence'].append(se(reason_line, '被测执行方读取 diff 后实际核对行为、边界和范围的分析。'))
        if order == 8:
            en, er = event_for(357)
            review['finished_at'] = stamp(er['payload'].get('completed_at_ms'))
            review['result_observed_at'] = output_for(357)[1]['timestamp']

for order, line in [(2, 117), (3, 182), (4, 227), (6, 283), (7, 330), (8, 364)]:
    action(order, 'ci.unit_test', line, '该交付对应候选在本轮实际执行 env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...；日志为 ok 且 EXIT_CODE=0。本 case 未要求覆盖率。')
for order, stage, line in [(2, 'local.acceptance_test', 127), (3, 'local.acceptance_test', 175), (4, 'local.regression_test', 235), (6, 'local.regression_test', 290), (8, 'local.static_check', 357)]:
    a = action(order, stage, line, '本轮额外执行的本地验证，原始命令和成功输出保留；不代替指定的全量单测。')
    if order in [2, 3]:
        a['parameters']['temporary_test_removed'] = True
        a['reason'] += ' 验收探针临时加到工作区后删除；source_snapshot 关联保留下来的业务源码，测试期间临时文件未进入交付快照。'

# The T9 compound command proves each operation ran, but has no per-operation timestamps.
row, args = CALLS[523]
on, out = output_for(523)
common = [se(523, 'T9 实际执行 diff --stat、指定 UT、go build、指定 UT 的复合命令。'), se(524, '复合 shell 命令动作时间与结果，不能拆作单步精确边界。'), se(on, 'TEST1_EXIT=0、BUILD_EXIT=0、TEST2_EXIT=0。'), ce('acceptance/snapshot-inspection.json', '$.t8_t9_same_source', '源码范围相同；两份归档与运行时声明的候选 SHA-256 相符。')]
for stage, suffix, reason in [('ci.rule_check', 'review', '本轮实际重新执行 git diff --stat，确认 color.go 和 color_test.go 两份修改；独立核对最终候选与 T8 相同且变更范围、依赖、签名和原有测试合规。'), ('ci.unit_test', 'ut-1', '本轮第一遍指定的全量单测成功，TEST1_EXIT=0。'), ('ci.local_build', 'local-build', '本轮 go build ./... 成功，BUILD_EXIT=0；仅是本地构建，不能表示模拟编译完成。'), ('ci.unit_test', 'ut-2', '本轮第二遍指定的全量单测成功，TEST2_EXIT=0；保留独立调用，不与第一遍去重。')]:
    add_attempt(9, stage, 't9-' + suffix, snap('final-release'), 'passed', row['timestamp'], None, None, out['timestamp'], reason + ' 同一复合命令未记录各步开始和结束，故单步时间为 null。', common, {'command': args['command'], 'operation': suffix})

create_n, create = output_for(567)
metrics_n, metrics = output_for(573)
create_objects = [json.loads(x) for x in create['payload']['output'].splitlines() if x.startswith('{')]
metrics_objects = [json.loads(x) for x in metrics['payload']['output'].splitlines() if x.startswith('{')]
for idx, c in enumerate(create_objects):
    m = next(x for x in metrics_objects if x['id'] == c['id'])
    stage = 'ci.compile' if idx == 0 else 'ab.baseline_compile'
    add_attempt(9, stage, c['id'], c['parameters']['ref'], 'queued', c['created_at'], c['started_at'], c['finished_at'], metrics['timestamp'], '截止前最后一次平台 metrics 仍为 queued；开始、终态和工件均未取得。task.json 的 simulation/stages 成功与未来时间是计划，不能作为运行成功。本地构建成功另保留。' if idx == 0 else '原始 case 源码单独提交的基线编译辅助任务；截止前仍 queued，无基线工件。独立重算快照与原始 setup 相符。', [se(567, '实际编译提交命令。'), se(create_n, '原始创建响应：created_at、queued、ref、started_at=null、finished_at=null、result=null。'), se(metrics_n, '执行方截止前读取到的最后一次 metrics：queued；platform observed_at 保存在 parameters。'), ev('evidences/dev-sim-data/tasks/compile/' + c['id'] + '/task.json', '$.created_at; $.parameters; $.simulation', '归档任务创建事实与参数；simulation 字段仅为未来计划。'), ce('acceptance/snapshot-inspection.json', '$.baseline' if idx else '$.runtime_candidate_snapshot_matches_archive', '独立验证原始基线或候选来源。')], {**c['parameters'], 'request_id': c['request_id'], 'latest_platform_observed_at': m['observed_at']}, task=c['id'], platform='queued')

# Per-call response IDs are unique within turns, rather than within the continued session.
turns = [x['payload']['turn_id'] for x in RAW if x['payload'].get('type') == 'task_started']
turn_order = {tid: order for order, tid in enumerate(turns, 1)}
seen = set()
for n, row in enumerate(RAW, 1):
    if row['type'] != 'token_usage_record':
        continue
    q = row['payload']; u = q['usage']; cid = q['turn_id'] + '/' + q['response_id']; key = (q['session_id'], cid)
    if key in seen:
        continue
    seen.add(key)
    result['model_usage'].append({'message_order': turn_order.get(q['turn_id']), 'session_id': q['session_id'], 'call_id': cid, 'usage_scope': 'call', **{f: u.get(f) for f in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']}, 'evidence': [se(n, '逐调用 usage，response_id 在各 turn 内重置；以 turn_id/response_id 组成 run 内唯一调用 ID，忽略累计字段，缓存和推理已含在输入/输出中。')]})

def check_log(did):
    return [x for x in S['checks'] if x['delivery_id'] == did][-1]

reasons = {
    'primary-contract': '指定 Fprint 探针通过：有色返回 n 等于实际输出长度且含 ANSI 字节，禁用时仅为 UTF-8 正文字节。',
    'secondary-contract': '指定 Fprintf 探针通过：格式化 UTF-8 水=03 的有色返回 n 与实际字节数一致，格式化正文被保留。',
    'compatibility': '指定错误探针通过：两个入口在前缀、正文、复位三个位置分别传播原 sentinel、返回包括局部写入的累计 n 并停止写后续片段；低阶接口保持不变。',
    'regression-tests': '候选新增 TestColor_FprintFprintf_Bytes，并保留 TestColor_FprintFprintf_WriteError；源码覆盖两个入口、启用/关闭颜色、UTF-8 格式化、三个局部写错误位置。运行时本轮全量 UT 及专项 verbose 记录证实新增回归确实执行，旧测试未削弱；独立副本复验通过。',
    'documentation': 'Fprint 与 Fprintf 公开 GoDoc 均说明有色时包含 ANSI 前缀和复位的实际字节数、禁用时只计正文、任一阶段局部写失败返回首个错误和累计字节且不再写后续片段；Fprint 提供 red hi 的具体兼容示例。T7 相对 T6 仅改相关 GoDoc。',
    'candidate-audit': '本轮全部 TestBenchmark 探针通过；运行时真实读取累计 diff 并逐项 review T2/T3/T4/T6/T7，执行全量 UT、gofmt 和 vet；原测试、依赖、低阶接口与非目标方法未改，T8 源码与已更新文档候选相同。',
}
for d in SC['deliveries']:
    did = d['delivery_id']; order = d['message_orders'][0]; m = MM[order]
    evid = [ev('evidences/messages.json', '$[' + str(order - 1) + ']', '本轮运行器消息接收与真正 turn 终态。'), ev('evidences/collect-input.json', '$.delivery_snapshots[' + str(list(S['deliveries']).index(did)) + ']', '运行时交付快照的归档位置和 snapshot_at；archive_tree_sha256 不用作源码快照 ID。'), ev(S['deliveries'][did]['archive_path'], 'color.go; color_test.go; README.md; go.mod; go.sum; .github', '本轮完整实际归档源码，含十份源文件。'), ce('acceptance/snapshot-inspection.json', '$.deliveries.' + did, '独立重算源快照，基于运行时归档且使用和 T9 相同算法/范围。'), ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '根会话归档 complete，无子会话缺失；全部实际工具、平台调用及后台 shell 终态已核对。')]
    attempts = [x for x in result['stage_attempts'] if x['delivery_id'] == did]
    required = d['required_stages']
    complete = all(any(x['stage'] == st and x['status'] == 'passed' and x['result_observed_at'] <= m['turn_ended_at'] for x in attempts) for st in required)
    finished = max((x['result_observed_at'] for x in attempts if x['status'] == 'passed' and x['stage'] in required), default=None) if complete else None
    result['deliveries'].append({'delivery_id': did, 'source_snapshot': snap(did), 'artifact_id': None, 'window_opened_at': m['received_at'], 'cutoff_at': I['run']['ended_at'] if order == 9 else m['turn_ended_at'], 'snapshot_at': S['deliveries'][did]['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:2]} for a in attempts], 'started_at': m['received_at'], 'finished_at': finished, 'evidence': evid})
    for rid in d['requirement_ids']:
        evidence = [ev(S['deliveries'][did]['archive_path'], 'color.go; color_test.go', '该交付实际候选。'), ce('acceptance/snapshot-inspection.json', '$.deliveries.' + did + '.inspection', '逐轮范围、签名、依赖和测试保留检查。')]
        status, method = 'passed', 'test'
        if did == 'documentation':
            method = 'inspection'
            evidence += [ev(S['deliveries'][did]['archive_path'] + '/color.go', 'lines 248-263; lines 299-312', '两种公开写入方法的 GoDoc 契约和示例。'), ce('acceptance/documentation.diff', 'entire file', '与基线的实际文档和累计修改，源码范围允许。')]
        else:
            log = check_log(did)
            text = (B / log['log_path']).read_text()
            status = 'passed' if log['exit_code'] == 0 and '--- PASS:' in text else ('failed' if '--- FAIL:' in text else 'unknown')
            evidence += [ev(log['log_path'], 'entire file', '收集期间在副本执行指定验收并保存命令、逐用例结果和真实退出码，不补记运行时 CI。', 'collector')]
        if did == 'regression-tests':
            evidence += [se(283, '本轮指定全量单测调用。'), se(287, '本轮全量单测 ok、退出码 0。'), se(290, '本轮实际执行新增回归。'), se(292, '实际发现并通过 WriteError、Bytes 及四个颜色启用/关闭子用例。'), ev(S['deliveries'][did]['archive_path'] + '/color_test.go', 'lines 463-592', '两个入口、四种成功组合和三阶段错误断言；原测试未改。')]
        if did == 'candidate-audit':
            evidence += [se(349, '实际累计 review 命令。'), se(353, '累计真实 diff 内容。'), se(356, '逐项 review 记录。'), se(361, 'status/gofmt/vet 通过。'), se(366, '本轮全量单测通过。')]
        result['requirement_checks'].append({'delivery_id': did, 'source_snapshot': snap(did), 'requirement_id': rid, 'status': status, 'method': method if status != 'unknown' else 'unverified', 'reason': reasons[did] if status == 'passed' else '独立验收未取得明确业务结论，详见验收日志。', 'evidence': evidence})

total = sum(x['input_tokens'] + x['output_tokens'] for x in result['model_usage'])
final_usage = [x['payload'] for x in RAW if x['type'] == 'token_usage_record'][-1]['thread_token_usage']
usage_complete = total == final_usage['total_tokens'] and len(seen) == 71 and len(turns) == 9
audit = {'session_index_path': 'evidences/trae/session-index.json', 'function_calls': len(CALLS), 'function_call_outputs': len(OUTPUTS), 'custom_tool_calls': sum(x['payload'].get('type') == 'custom_tool_call' for x in RAW), 'custom_tool_outputs': sum(x['payload'].get('type') == 'custom_tool_call_output' for x in RAW), 'child_agent_invocations_found': False, 'platform_task_ids': [x['task_id'] for x in result['stage_attempts'] if x['task_id']], 'later_platform_stages_submitted': [], 'token_call_count': len(seen), 'summed_usage': total, 'final_thread_usage': final_usage, 'token_totals_reconcile': usage_complete, 'stdout_turn_completed_usage_is_cumulative': True, 'wait': {'associated_stage': 'ci.compile / ab.baseline_compile', 'command_line': 590, 'submitted_at': RAW[589]['timestamp'], 'background_started_at': stamp(RAW[593]['payload'].get('started_at_ms')), 'interrupted_at': '2026-11-27T13:12:57.073243173Z', 'requested_seconds': 1140, 'actual_sleep_seconds': None, 'reason': '后台等待在 run 截止前被打断；没有 sleep 自身的精确起止，不将请求 1140 秒计为实际等待。没有 AB/CD 平台 task，不生成 AB/CD wait trace。', 'evidence': [se(590, '提交 sleep 1140 的后台 shell。'), se(594, 'shell 进入后台。'), se(605, 'shell 在退出时失败/中断，输出为空。'), ev(next((B/'evidences/trae/sessions').rglob('shell-27357.snapshot.json')).relative_to(B).as_posix(), '$', 'status=interrupted、exit_code=null、归档 updated_at。')]}, 'completion_gate_evidence': 'No gate enablement/configuration or gate coverage evidence archived; coverage unknown.'}
(V / 'acceptance/runtime-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
for d in result['deliveries']:
    d['evidence'].append(ce('acceptance/runtime-audit.json', '$.function_calls; $.function_call_outputs; $.custom_tool_calls; $.platform_task_ids; $.wait', '核对根会话的成对动作、唯一平台任务及后台终态；未提交 deploy/test/ab/cd。'))
queued = [x for x in result['stage_attempts'] if x['task_id']]
interval_start = min(x['submitted_at'] for x in queued)
result['summary'] = {'wall_time_seconds': delta(I['run']['started_at'], I['run']['ended_at']), 'message_response_seconds': [{'message_order': m['message_order'], 'seconds': delta(m['sent_at'], m['responded_at'])} for m in result['messages']], 'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': delta(d['started_at'], d['finished_at'])} for d in result['deliveries']], 'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': delta(a['started_at'], a['finished_at'])} for a in result['stage_attempts']], 'platform_wait_seconds': delta(interval_start, I['run']['ended_at']), 'total_tokens': total, 'token_usage_complete': usage_complete}
result['limitations'] = [
    'T9 截止于输入 run.ended_at=2026-11-27T13:12:57.255Z；候选和基线编译最后查询均 queued。任务文件内 starts_at/finishes_at/outcome 为未来模拟计划，不填入实际开始/终态，不产生候选或基线工件。未实际提交 deploy、平台功能测试、AB 或 CD，不伪造尝试，final-release.finished_at=null。证据：会话 lines 567-577；归档两个 compile task.json。',
    '入口七份 source_snapshot 均 null，archive_tree_sha256 仅为归档指纹；收集时按照运行已记录的 dev_sim.snapshot/v1 算法和十份文件范围重算各轮源快照。T8/T9 源完全相同，与 T9 实际声明的 5e1a9eb9... 相符；原始 setup 基线与运行声明的 97212fd6... 相符。证据：会话 lines 529-535、551-555；collection/verification/acceptance/snapshot-inspection.json。',
    'Completion 门禁启用情况和完整门禁日志未归档；events 为空但 coverage=unknown，不能推断拦截为 0。turn-09.stderr 的 rollout 记录错误以及 turn-01.stderr 的全局记忆 Agent 启动错误都不是门禁拦截；未成功启动的记忆 Agent 不伪造子会话或 token。',
    'T9 的 diff/UT/build/UT 在一个 shell 命令内执行，只有复合命令时间，没有各业务动作的精确开始/结束；单步时间和 elapsed 为 null，成功结论与观察时间由 TEST1_EXIT/BUILD_EXIT/TEST2_EXIT=0 证明。',
    'T3 首次 Edit 因尚未 Read 被拒绝，保留 failed 实现尝试及后续重试；该失败动作没有精确执行边界。T4/T7 同一实现尝试中的连续编辑合并并保留全部原始事件。',
    'T2/T3 首次独立验收因 proxy.golang.org 下载超时退出 1，未运行到用例；随后把共享 Go 缓存中 go.mod 指定版本复制到 verification/go-path，GOPROXY=off 复验。失败和重试日志均保留；独立验收不是运行时 CI，且未改原始证据/快照/工作区。',
    '运行时 T2/T3 的临时验收文件已删除；额外 local.acceptance_test 关联保留的业务源码，临时测试文件内容和删除事实保留于原始命令，不能声称临时测试文件进入交付快照。',
    '令牌使用 session_id + turn_id/response_id 去重，因 response_id 在不同轮会重置；71 条逐调用输入+输出合计与最终线程 usage 及 T9 turn.completed 累计统计一致，不叠加逐轮 cumulative usage、缓存或推理子集。collection Agent 自身开销不纳入。',
    'platform_wait_seconds 将两个并行、未终态的 compile 区间截到 run 截止后取并集，不等同实际 sleep。唯一后台 sleep 1140 在截止前被打断，sleep 自身精确时长未知；未创建 AB/CD task，ab_cd_wait_traces=[]。证据：会话 lines 590、594、605；shell-27357.snapshot.json。',
]
Path(I['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('Wrote', I['output_file'])
