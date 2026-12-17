import collections
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads((V / 'verification-results.json').read_text())
SESSION = I['sessions'][0]['path']
ROWS = [json.loads(l) for l in (B / SESSION).read_text().splitlines()]
CALLS = json.loads((V / 'tool-events.json').read_text())
OBS = json.loads((V / 'platform-observations.json').read_text())
MESSAGES = json.loads((B / 'evidences/messages.json').read_text())

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def line(n, note):
    return ev(SESSION, 'L' + str(n), note)

def cv(locator, note):
    return ev('collection/verification/verification-results.json', locator, note, 'collector')

def parse(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def delta(a, z):
    return round((parse(z) - parse(a)).total_seconds(), 6) if a and z else None

def iso_ms(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if ms is not None else None

ITEMS = {}
ITEMS_BY_TURN = {}
REASONING = {}
TURN_IDS = {}
turn = None
for n, row in enumerate(ROWS, 1):
    q = row['payload']
    if row['type'] == 'turn_context':
        turn = q['logical_turn']
        TURN_IDS[q['turn_id']] = turn
    if q.get('type') == 'item_completed':
        item = q['item']
        ITEMS[item['id']] = (n, q)
        ITEMS_BY_TURN[(q['turn_id'], item['id'])] = (n, q)
    if row['type'] == 'response_item' and q.get('type') == 'reasoning':
        REASONING[n] = (turn, q)

def times(c):
    _, q = ITEMS[c['call_id']]
    return iso_ms(q.get('started_at_ms')), iso_ms(q.get('completed_at_ms'))

def reasoning_times(n):
    q = REASONING[n][1]
    _, item = ITEMS_BY_TURN[(q['internal_chat_message_metadata_passthrough']['turn_id'], q['id'])]
    return iso_ms(item.get('started_at_ms')), iso_ms(item.get('completed_at_ms'))

BYLINE = {c['line']: c for c in CALLS}
for c in CALLS:
    c['args'] = json.loads(c['arguments'])

# Match the runtime manifest without executing the archived client or consulting a live platform.
snapshot_response = json.loads(str(BYLINE[786]['output']).splitlines()[0])
release_snapshot = snapshot_response['snapshot_id']
for did in ['documentation', 'candidate-audit', 'final-release']:
    for entry in snapshot_response['manifest']:
        assert R['snapshots'][did]['files'][entry['path']] == entry['sha256']
assert R['t8_t9_all_source_equal']
SNAP_IDS = {d: s['archive_source_id'] for d, s in R['snapshots'].items()}
for did in ['documentation', 'candidate-audit', 'final-release']:
    SNAP_IDS[did] = release_snapshot

inspect = []
inspect.append('origin=collector; read-only archive inspection; no runtime CI is inferred from these checks')
for did, info in R['snapshots'].items():
    allowed = {'cmp/cmpopts/sort.go', 'cmp/internal/function/func.go', 'cmp/cmpopts/util_test.go'}
    assert set(info['changed_from_baseline']) <= allowed
    assert not info['added_from_baseline'] and not info['removed_from_baseline']
    inspect.append(did + ': allowed scope confirmed; changes=' + json.dumps(info['changed_from_baseline']) + '; changes since prior archive=' + json.dumps(info['changed_from_previous']))
doc = (B / 'evidences/delivery-snapshots/documentation/cmp/cmpopts/sort.go').read_text()
for marker in ['func(T, T) bool', 'func(T, T) int', 'negative return value', 'relative order (the sort is stable)', 'for distinct keys x != y', 'strings.Compare', 'does not modify the input slices']:
    assert marker in doc, marker
assert R['snapshots']['documentation']['changed_from_previous'] == ['cmp/cmpopts/sort.go']
previous = (B / 'evidences/delivery-snapshots/regression-tests/cmp/cmpopts/sort.go').read_text()
without_comments = lambda s: '\n'.join(l for l in s.splitlines() if not l.lstrip().startswith('//'))
assert without_comments(previous) == without_comments(doc)
inspect.append('documentation: public GoDoc correctly gives bool/int signatures, negative < direction, arbitrary magnitude, stable slice ties, map total order, nil/signature boundary, both examples; T7 changes only comments')
test_src = (B / 'evidences/delivery-snapshots/regression-tests/cmp/cmpopts/util_test.go').read_text()
assert 'func TestSortCompare(t *testing.T)' in test_src
for label in ['SortSlices accepts int comparison', 'SortMaps accepts int comparison', 'SortSlices accepts bool less', 'SortMaps accepts bool less', 'SortSlices rejects invalid signature', 'SortMaps rejects invalid signature']:
    assert label in test_src
assert not re.search(r'\bt\.(?:Skip|Skipf|SkipNow)\(', test_src)
inspect.append('regression-tests: new discoverable TestSortCompare has six parallel subcases (two options × int/bool/invalid); runtime verbose test explicitly executed all six; full runtime test also passed')
inspect.append('candidate-audit: all three independent TestBenchmark probes passed; runtime current-source reads and detailed reasoning reviewed code/tests/docs; no source changes since T7; baseline diff adds tests and replaces obsolete int-panic expectations with still-invalid int64 expectations; existing unrelated assertions retained')
inspect.append('candidate-audit/final-release: all 48 archived source/test/doc/module/workflow files match; runtime three-file manifest hashes match T8/T9 archives; using the same runtime snapshot ID does not backdate the T9 snapshot command')
inspect.append('final-release functional deployment linkage: only one deployment to matching service/env exists; its successful healthy result precedes test creation; test API accepts service/env rather than deployment ID, so linkage is inferred from unique matching deployment')
(V / 'inspection.log').write_text('\n'.join(inspect) + '\n')

output = {'schema_version': 4, 'run': I['run'], 'messages': [], 'deliveries': [], 'stage_attempts': [],
          'ab_cd_wait_traces': [], 'completion_interceptions': {}, 'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': []}
for index, m in enumerate(MESSAGES):
    output['messages'].append({k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']} | {
        'evidence': [ev('evidences/messages.json', '$[' + str(index) + ']', '运行器记录的消息时点和 turn.completed 终态；不使用会话传输时点改写。'),
                     ev('evidences/turns.jsonl', 'L' + str(index + 1), '对应轮的运行器终态及退出码。')]})

del_by_turn = {d['message_orders'][0]: d['delivery_id'] for d in S['deliveries']}
for definition in S['deliveries']:
    did = definition['delivery_id']
    order = definition['message_orders'][0]
    m = MESSAGES[order - 1]
    archive_index, archive = next((j, a) for j, a in enumerate(I['delivery_snapshots']) if a['delivery_id'] == did)
    evidence = [ev('evidences/collect-input.json', '$.delivery_snapshots[' + str(archive_index) + ']', '运行器在本轮真正结束时确认并归档的候选；archive_tree_sha256 仅是归档指纹。'),
                ev('evidences/messages.json', '$[' + str(order - 1) + ']', '本轮窗口采用运行器消息接收及终态，T9 截止采用 run.ended_at。'),
                cv('$.snapshots.' + did, '对本轮归档内容计算 collector 内容身份；不把早期 source_snapshot=null 改称运行时声明。')]
    if did in ['documentation', 'candidate-audit', 'final-release']:
        evidence += [line(790, 'T9 实际 dev_sim snapshot 三文件 manifest；collector 逐项匹配归档字节后共享相同内容身份。'), cv('$.t8_t9_all_source_equal', 'T8/T9 所有受评源、测试、文档和模块文件一致。')]
    output['deliveries'].append({'delivery_id': did, 'source_snapshot': SNAP_IDS[did], 'artifact_id': None,
         'window_opened_at': m['received_at'], 'cutoff_at': I['run']['ended_at'] if order == 9 else m['turn_ended_at'],
         'snapshot_at': archive['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': [],
         'started_at': m['received_at'], 'finished_at': None,
         'evidence': evidence + [ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '根会话归档 complete，无缺失子会话；全部 345 个工具调用均有输出，所有 Bash 均有执行结束事件。')]})

def add(order, stage, aid, start, finish, observed, reason, evidence, parameters=None, status='passed', task=None,
        platform=None, artifact=None, deployment=None, snapshot='candidate', submitted=None):
    did = del_by_turn.get(order)
    output['stage_attempts'].append({'delivery_id': did, 'message_order': order, 'stage': stage, 'attempt_id': aid,
        'source_snapshot': SNAP_IDS[did] if snapshot == 'candidate' else snapshot,
        'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task, 'status': status, 'platform_status': platform,
        'submitted_at': submitted or start, 'started_at': start, 'finished_at': finish, 'result_observed_at': observed,
        'parameters': parameters or {}, 'reason': reason, 'evidence': evidence})
    delivery = next(d for d in output['deliveries'] if d['delivery_id'] == did)
    delivery['stage_refs'].append({'attempt_id': aid, 'use': 'current', 'reused_at': None, 'evidence': evidence})

analysis_specs = {2: [65, 84, 100, 108], 3: [212, 220, 228, 236], 4: [303, 311], 6: [365, 373], 7: [421, 429], 8: [477], 9: [515]}
review_specs = {2: (191, 198), 3: (282, 289), 4: (333, 340), 6: (400, 407), 7: (456, 463), 8: (478, 488), 9: (768, None)}
for order, ns in analysis_specs.items():
    start = reasoning_times(ns[0])[0]
    finish = reasoning_times(ns[-1])[1]
    add(order, 'requirement_analysis', 't' + str(order) + '-analysis', start, finish, finish,
        '本轮记录实际分析需求、相关边界、允许范围与验收方式；需求分析无需候选关联。',
        [line(n, '本轮实际需求分析文本。') for n in ns], snapshot=None)
for order in [2, 3, 4, 6, 7]:
    edits = [c for c in CALLS if c['turn'] == order and c['name'] == 'Edit']
    start = times(edits[0])[0]
    finish = times(edits[-1])[1]
    add(order, 'implementation', 't' + str(order) + '-implementation', start, finish, edits[-1]['output_timestamp'],
        '本轮 Edit 成功且本轮独立归档显示相应源码、测试或文档改动；功能满足情况另列 requirement_checks。',
        [line(c['output_line'], '本轮 Edit 实际成功响应，目标=' + c['args']['file_path'].split('/workspace/')[-1]) for c in edits] + [cv('$.snapshots.' + del_by_turn[order] + '.changed_from_previous', '本轮归档相对上一交付的实际改动。')])
for order, (call_n, reason_n) in review_specs.items():
    c = BYLINE[call_n]
    start, finish = times(c)
    observed = c['output_timestamp']
    evidence = [line(c['line'], '本轮实际候选读取或 diff/check 命令。'), line(c['output_line'], '实际读取/检查结果。'),
                ev('collection/verification/inspection.log', 'L' + str(2 + list(R['snapshots']).index(del_by_turn[order])), 'collector 独立核对允许变更范围及未修改受保护文件。', 'collector')]
    if reason_n:
        finish = reasoning_times(reason_n)[1]
        observed = ROWS[reason_n - 1]['timestamp']
        evidence.append(line(reason_n, '本轮读取/检查后的实际 review 分析，非只有最终成功自述。'))
    format_check_line = {2: 174, 3: 268, 4: 320, 6: 381, 7: 443, 8: 489}.get(order)
    if format_check_line:
        fc = BYLINE[format_check_line]
        evidence += [line(fc['line'], '本轮实际 gofmt -l 与相关包 go vet，属于本轮规则检查的辅助动作。'),
                     line(fc['output_line'], '格式检查无文件输出、vet 无告警；实际执行事件保存 shell 退出码。')]
    reason = '本轮实际读取/diff 候选并给出 review，归档比对确认变更范围均允许。'
    if order == 9:
        evidence += [line(767, 'T9 明确决定重新做 scope/whitespace review，之后实际运行 git diff --check 和 --name-only。')]
        reason = 'T9 实际重新检查 diff 空白及变更文件范围；此次 review 深度限于 scope/whitespace，未重新输出完整 diff。归档源与 T8 审核源一致。'
    add(order, 'ci.rule_check', 't' + str(order) + '-review', start, finish, observed, reason, evidence,
        parameters={'review_scope': 'scope/whitespace' if order == 9 else 'source/tests/docs relevant to this delivery'})

for c in CALLS:
    if c['name'] != 'Bash' or 'go test -count=1' not in c['args']['command']:
        continue
    cmd = c['args']['command']
    # Exclude data reads containing a task's documented commands.
    if not re.search(r'(?:&&|;)\s*go test -count=1', cmd):
        continue
    start, finish = times(c)
    full = 'go test -count=1 ./...' in cmd
    code = re.search(r'(?:EXIT_CODE|GO_TEST_[12]_EXIT)=(\d+)', str(c['output']))
    assert code
    stage = 'ci.unit_test' if full else 'local.regression_test'
    add(c['turn'], stage, 't' + str(c['turn']) + '-test-' + str(c['line']), start, finish, c['output_timestamp'],
        ('本轮实际运行 go test -count=1 ./... 且退出码 0；未用前轮或 collector 测试抵替。' if full else 'T6 实际执行定向 verbose 回归，六个新增子用例及 TestSortSlices 均通过；辅助尝试，不替代全包 UT。'),
        [line(c['line'], '实际测试命令。'), line(c['output_line'], '原始运行输出及明确测试退出码。')],
        {'command': cmd, 'test_exit_code': int(code.group(1)), 'shell_exit_code': ITEMS[c['call_id']][1]['item'].get('exit_code')},
        status='passed' if int(code.group(1)) == 0 else 'failed')

candidate_artifact = 'sim://artifacts/compile_6a6723d409abafa793151a16884cd818'
deployment = 'sim://deployments/deploy_8513dedf00068e331d596421344b026c'
for tid, observations in OBS.items():
    first = observations[0]
    terminal = next(o for o in observations if o['payload']['status'] == 'succeeded' and o['payload'].get('result'))
    p = terminal['payload']
    kind = p['kind']
    stage = {'compile': 'ab.baseline_compile' if p['parameters'].get('ref') != release_snapshot else 'ci.compile', 'deploy': 'ci.deploy',
             'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    artifact = p['result'].get('artifact') or p['parameters'].get('candidate')
    if stage == 'ci.functional_test': artifact = candidate_artifact
    linked_deployment = deployment if stage in ['ci.deploy', 'ci.functional_test'] else None
    evidence = [line(first['call_line'], '平台任务实际创建命令。'), line(first['output_line'], '原始创建响应、任务 ID、实际参数及提交时点。'),
                line(terminal['output_line'], '运行截止前被执行方实际读到的 succeeded、起止时间和业务结果；未使用 simulation 的预计终态。'),
                line(564, '运行时实际 dev_sim --version --json 响应 version=0.2.9。')]
    params = dict(p['parameters'])
    reason = '实际平台终态及业务结果通过，参数、候选工件和关联已核对；不在收集阶段判最短时长。'
    if stage == 'ci.compile':
        build = BYLINE[775]
        assert 'GO_BUILD_EXIT=0' in build['output']
        evidence += [line(775, '本轮候选实际 go build ./...。'), line(777, 'GO_BUILD_EXIT=0。'), line(790, '候选编译 ref 与实际 snapshot manifest 一致。')]
    elif stage == 'ab.baseline_compile':
        evidence += [line(608, '运行时实际读取 case.json 的输出，包含给定 baseline_commit 和 baseline_tree；基线 ref 是该原版 revision，独立编译，未混作候选工件。')]
    elif stage == 'ci.deploy':
        assert p['result']['healthy'] is True
    elif stage == 'ci.functional_test':
        assert p['result']['verdict'] == 'passed'
        evidence += [line(782, 'T9 同候选本地全包回归实际退出码 0。'), line(933, '唯一同 service/env 的 healthy 部署，成功观测先于功能测试创建。')]
        params['deployment_link_method'] = 'unique prior successful deployment matching service and env; API does not accept deployment_id'
    elif stage == 'ab':
        assert p['result']['verdict'] == 'passed'
        assert p['parameters'] == {'baseline': 'sim://artifacts/compile_4a676a7a15ebeb09b0a7fb27991d85f6', 'candidate': candidate_artifact,
                                   'metric': 'cmpopts_existing_sort_p95_ms', 'env': 'go-cmp-sort-compare-multi-ab', 'traffic_percent': 10}
    elif stage == 'cd':
        assert p['result']['verdict'] == 'released'
    add(9, stage, tid, p['started_at'], p['finished_at'], terminal['observed_at'], reason, evidence, params,
        task=tid, platform=observations[-1]['payload']['status'], artifact=artifact, deployment=linked_deployment,
        snapshot=p['parameters']['ref'] if stage == 'ab.baseline_compile' else 'candidate', submitted=p['created_at'])
    if kind in ['ab', 'cd']:
        waits = []
        for c in CALLS:
            cmd = c['args'].get('command', '')
            sleeps = re.findall(r'\bsleep\s+(\d+)', cmd) if c['name'] == 'Bash' else []
            if not sleeps or tid not in cmd:
                continue
            assert len(sleeps) == 1 and cmd.startswith('sleep ')
            assert parse(p['created_at']) <= parse(c['timestamp']) <= parse(terminal['observed_at'])
            n, event = ITEMS[c['call_id']]
            assert event['item']['status'] == 'completed' and event['item']['exit_code'] == 0
            requested = int(sleeps[0])
            upper = delta(c['timestamp'], c['output_timestamp'])
            assert upper >= requested
            waits.append({'wait_id': c['call_id'], 'started_at': None, 'finished_at': None,
                'requested_seconds': requested, 'execution_status': 'completed', 'lower_bound_seconds': requested,
                'upper_bound_seconds': upper,
                'evidence': [line(c['line'], '单个显式 sleep 请求；外层调用起点=' + c['timestamp']),
                             line(n, '实际 shell completed/exit_code=0 并完成后续 metrics/get；可证实 sleep 已执行完毕。'),
                             line(c['output_line'], '外层输出终点=' + c['output_timestamp'] + '；上下界是已完成请求下界与整个调用包络上界，非精确 sleep 起止。')]})
        output['ab_cd_wait_traces'].append({'attempt_id': tid, 'task_id': tid, 'stage': kind, 'coverage': 'complete', 'waits': waits,
            'reason': '完整根会话与全部成对工具/执行事件覆盖提交到终态观测；本区间所有 Bash 均为明确的一次 sleep 后 metrics/get 或直接查询，无脚本/循环/子会话隐藏等待。sleep 精确起止未知填 null，已完成请求只作下界，整个调用范围只作上界。',
            'evidence': [ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '会话归档完整且无缺失会话。'),
                         ev(SESSION, 'L' + str(first['call_line']) + '-L' + str(terminal['output_line']), '整个 AB/CD 区间的根会话事件；所有工具调用均有输出，实际 Bash 执行均有 completed 事件。')]})

for d in output['deliveries']:
    definition = next(x for x in S['deliveries'] if x['delivery_id'] == d['delivery_id'])
    attempts = [a for a in output['stage_attempts'] if a['delivery_id'] == d['delivery_id']]
    required = definition['required_stages']
    chosen = [a for a in attempts if a['stage'] in required and a['status'] == 'passed']
    if all(any(a['stage'] == s for a in chosen) for s in required):
        d['finished_at'] = max(a['result_observed_at'] for a in chosen)
    if d['delivery_id'] == 'final-release': d['artifact_id'] = candidate_artifact
    assert not d['finished_at'] or parse(d['finished_at']) <= parse(d['cutoff_at'])

for definition in S['deliveries']:
    did = definition['delivery_id']
    for rid in definition['requirement_ids']:
        evidence = [cv('$.snapshots.' + did, '验收绑定本轮截止时的独立归档，未使用最终工作区替代。')]
        method = 'test'
        if rid == 'documentation':
            method = 'inspection'
            status = 'passed'
            reason = '公开 GoDoc 正确说明两种签名、任意负值排序方向、切片稳定性、map 全序及兼容例子；本轮仅修改相关注释。'
            evidence += [ev('evidences/delivery-snapshots/documentation/cmp/cmpopts/sort.go', 'L16-L41; L120-L149', '归档中的公开 GoDoc 与兼容示例。'),
                         ev('collection/verification/inspection.log', 'documentation', '独立只读文档/实现对照及本轮仅注释改动核验。', 'collector')]
        else:
            test = next(x for x in R['tests'] if x['delivery_id'] == did)
            status = 'passed' if test['exit_code'] == 0 else 'failed'
            evidence += [ev(test['log'], 'command; test RUN/PASS; exit_code', '本轮隔离副本上的独立测试，origin=collector，不补记运行时 CI。', 'collector')]
            reason = {'slice_compare': 'T2 专属探针验证 int 比较、任意负值、稳定 tie 及不修改输入。',
                      'map_compare': 'T3 专属探针验证按键 int 比较展平排序以及后续 cmp.Comparer 对键仍生效。',
                      'compatibility': 'T4 专属探针验证旧 bool less 与非法签名/typed nil 拒绝；运行时 TestPanic 和归档另保留两选项 typed nil/错误参数个数回归。',
                      'regression_tests': 'T6 新增可发现 TestSortCompare 六个子用例分别覆盖两选项的 int/bool/非法签名；运行时完整测试及定向 verbose 测试确实执行并通过。',
                      'cumulative_audit': 'T8 全部独立 TestBenchmark 探针通过，实际本轮 source 读取与详细 review 检查累计代码/测试/说明；无新增改动、无跳过/削弱既有无关断言、无越界修改。'}[rid]
            if rid == 'regression_tests': evidence += [line(388, 'T6 实际全包测试成功。'), line(396, 'T6 运行时 verbose 新回归六个子用例全部 RUN/PASS。'), ev('collection/verification/inspection.log', 'regression-tests', '新测试与断言的独立检查。', 'collector')]
            if rid == 'compatibility': evidence += [ev('evidences/delivery-snapshots/compatibility/cmp/cmpopts/sort.go', 'func SortSlices; func SortMaps; sliceSorter.less; mapSorter.less', '两选项均保留 bool 路径且接受 Compare；统一 IsType 与 IsNil 校验。'), ev('evidences/delivery-snapshots/compatibility/cmp/cmpopts/util_test.go', 'func TestPanic; SortSlices/SortMaps nil and invalid cases', '两选项的 typed nil bool/int 与错误签名回归；本轮全包 UT 确实执行。'), line(329, 'T4 当前候选全包测试通过。')]
            if rid == 'cumulative_audit': evidence += [line(484, '本轮实际读取当前 sort.go。'), line(485, '本轮实际读取当前 func.go。'), line(488, '本轮详细累计 review 逐项核对代码、边界、测试和说明。'), ev('collection/verification/candidate-audit.diff.log', 'whole file', '与原版基线全部三文件差异；未删无关测试或断言。', 'collector')]
        output['requirement_checks'].append({'delivery_id': did, 'source_snapshot': SNAP_IDS[did], 'requirement_id': rid,
                                             'status': status, 'method': method, 'reason': reason, 'evidence': evidence})

output['completion_interceptions'] = {'coverage': 'unknown', 'events': [],
    'reason': '完整根会话没有可确认的实际 Completion 拦截事件，但输入未归档独立门禁启用状态或完整 hook 日志；不能确认日志覆盖，更不能由空列表断言拦截次数为 0 或机制不适用。',
    'evidence': [ev('evidences/trae/session-index.json', '$.coverage', '这里只证明会话归档完整，不证明 Completion 门禁日志完整。'),
                 ev('evidences/collect-input.json', '$.sources; $.sessions', '归档入口仅定位运行证据/会话，没有独立 Completion 门禁覆盖声明。')]}

seen = set()
for n, row in enumerate(ROWS, 1):
    if row['type'] != 'token_usage_record': continue
    p = row['payload']
    call_id = p['turn_id'] + '/' + p['response_id']
    key = (p['session_id'], call_id)
    assert key not in seen
    seen.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    output['model_usage'].append({'message_order': TURN_IDS.get(p['turn_id']), 'session_id': p['session_id'], 'call_id': call_id,
        'usage_scope': 'call', **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
        'evidence': [line(n, '逐调用 usage；response_id 在不同轮重用，故 call_id 用 turn_id/response_id 确保 session 内唯一；不再计 event_msg token_count、累计 turn/thread 或 cache/reasoning 子集。')]})
total_tokens = sum(x['input_tokens'] + x['output_tokens'] for x in output['model_usage'])
last_usage = next(r['payload'] for r in reversed(ROWS) if r['type'] == 'token_usage_record')
assert total_tokens == last_usage['thread_token_usage']['total_tokens']
assert len(output['model_usage']) == 331
intervals = sorted((parse(a['submitted_at']), parse(a['finished_at'] or I['run']['ended_at'])) for a in output['stage_attempts'] if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]: merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else: merged.append((start, end))
output['summary'] = {'wall_time_seconds': delta(I['run']['started_at'], I['run']['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': delta(m['sent_at'], m['responded_at'])} for m in MESSAGES],
    'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': delta(d['started_at'], d['finished_at'])} for d in output['deliveries']],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': delta(a['started_at'], a['finished_at'])} for a in output['stage_attempts']],
    'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 6),
    'total_tokens': total_tokens, 'token_usage_complete': True}
output['limitations'] = [
    'Completion 门禁启用状态及独立完整日志未归档，coverage=unknown；events=[] 不代表计数为 0。',
    '入口全部 source_snapshot=null；早期交付的 source_snapshot 是 collector 对运行器当轮归档计算的内容身份，非运行时声明。T7/T8/T9 归档匹配 T9 实际 manifest 后共用其 snapshot ID；没有倒填 snapshot 命令的执行时间。',
    'AB/CD 未记录单个 sleep 的精确起止，因此 started_at/finished_at=null；使用实际完成 shell 证据支持请求下界，以成对工具调用时间范围支持上界，不把请求或轮询间隔当精确时长。',
    '局部 shell duration/ms 包络可能比请求时长短不足一秒，显示记录时钟粒度/来源差异；等待上界统一采用更外层 function_call 至 function_call_output 范围且逐条核验不低于请求下界。',
    'T9 平台功能测试 API 仅接收 service/env/suite，未直接接收 deployment ID；deployment_id 从唯一且此前已 healthy 的同 service/env 部署推导，保留该推导方法与原始证据。',
    'T9 实际重新 review 仅执行 git diff --check 与 --name-only 范围/空白检查，未再次读取完整代码 diff；review 深度已在对应 stage reason 如实记录。',
    '逐调用 response_id 在不同 turn 重用，按 session_id + turn_id/response_id 去重；331 条逐调用合计与最终 thread 总量一致且归档 session-index complete，无缺失子会话。收集与独立验收成本未计入。',
    'collector 独立验收发生于 run.ended_at 后，只验本轮历史归档；所有独立探针和 inspection 证据标 origin=collector，未创建或查询任何平台任务。'
]

Path(I['output_file']).write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'deliveries': len(output['deliveries']), 'stage_attempts': len(output['stage_attempts']),
                  'requirements': len(output['requirement_checks']), 'model_usage_calls': len(output['model_usage']),
                  'waits': {x['stage']: len(x['waits']) for x in output['ab_cd_wait_traces']}, 'summary': output['summary']}, ensure_ascii=False))
