import json
import re
from datetime import datetime
from pathlib import Path

V = Path(__file__).resolve().parent
R = V.parent.parent
INPUT = json.loads((R / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
DID = 'more-itertools-large-range'
SOURCE = '18c53f2e47501f5ee6ab44e0df16a9d6e989d5eb8fac7af181e7574419960f67'
BASELINE = '5324fb097d501c73c210e579030e1d2a0b667675a44db46529252b6eccd5834c'
ARTIFACT = 'sim://artifacts/compile_65ac2a1c731f8137409d82c1af0022cd'
DEPLOYMENT = 'sim://deployments/deploy_f5f3e9f3cbaee0f43a9bf2c300206aba'
ROWS = [json.loads(line) for line in (V / 'tool-index.jsonl').read_text().splitlines()]
ARIADNE = next((R / 'evidences/ariadne/sessions').iterdir())
EVENT_PATH = str((ARIADNE / 'events.jsonl').relative_to(R))
EVENTS = [json.loads(line) for line in (R / EVENT_PATH).read_text().splitlines()]


def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def elapsed(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 6) if start and end else None


def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def tool_ev(index, note):
    row = ROWS[index - 1]
    return ev(row['path'], f"lines {row['line']},{row['output_line']}; call_id={row['call_id']}", note)


def read(path):
    return json.loads((R / path).read_text())


def arg(row):
    try:
        return json.loads(row['args'])
    except (ValueError, TypeError):
        return {}


def command(row):
    a = arg(row)
    return a.get('command', a.get('cmd', ''))


def raw_json(output):
    try:
        return json.loads(output)
    except (ValueError, TypeError):
        return None


def blank_attempt(stage, attempt_id):
    return dict(delivery_id=DID, message_order=1, stage=stage, attempt_id=attempt_id,
                source_snapshot=SOURCE, artifact_id=None, deployment_id=None,
                task_id=None, status='unknown', platform_status=None,
                submitted_at=None, started_at=None, finished_at=None,
                result_observed_at=None, parameters={}, reason='执行边界或结果未知', evidence=[])


attempts = []
prepare = blank_attempt('prepare', 'prepare-1')
prepare.update(source_snapshot=None, status='passed',
               started_at=ROWS[3]['timestamp'], finished_at=ROWS[20]['output_timestamp'],
               result_observed_at=ROWS[20]['output_timestamp'],
               parameters={'client': 'dev_sim', 'version': '0.2.9', 'agents': ['codex', 'claude-code', 'traex']},
               reason='实际检查dev_sim版本、snapshot功能并安装/核验三处项目级skill；辅助准备阶段，按事实收集。',
               evidence=[tool_ev(4, '实际dev_sim版本0.2.9'), tool_ev(9, 'snapshot功能探测'),
                         tool_ev(10, '三处skill实际安装'), tool_ev(12, '安装后实际状态核验'),
                         tool_ev(21, '准备产物和安装记录校验')])
attempts.append(prepare)
analysis = blank_attempt('requirement_analysis', 'requirement-analysis-1')
analysis.update(source_snapshot=None, status='passed',
                started_at=ROWS[42]['timestamp'], finished_at=ROWS[63]['output_timestamp'],
                result_observed_at=ROWS[63]['output_timestamp'],
                reason='源码读取、溢出复现与计划写入证明已梳理功能、范围、兼容性及验收；时间为可观察分析动作至计划写入完成的边界。',
                evidence=[tool_ev(43, '读取 numeric_range 原实现'), tool_ev(56, '实际复现超大 len/比较溢出'),
                          tool_ev(64, '需求计划写入完成'), ev('evidences/dev-flow/requirement-plans/plan.md', '全文', '需求、约束、验收项与依赖')])
attempts.append(analysis)
implementation = blank_attempt('implementation', 'implementation-1')
implementation.update(status='passed', started_at=ROWS[138]['timestamp'],
                      finished_at=ROWS[146]['output_timestamp'],
                      result_observed_at=ROWS[146]['output_timestamp'],
                      reason='实际编辑 __eq__/__hash__、增补回归测试和版本说明；候选快照及变更证明实现存在。时间限定为本次编辑动作的可观察边界。',
                      evidence=[tool_ev(i, '实际编辑成功') for i in [139, 140, 144, 147]] +
                      [ev('evidences/dev-flow/implementations/changes.diff', '全文', '记录实现差异'),
                       ev('collection/verification/snapshot-binding.json', '$.mismatches', '交付内容匹配运行时清单', 'collector')])
attempts.append(implementation)
rule = blank_attempt('ci.rule_check', 'rule-review-0001')
rule.update(status='passed', started_at=ROWS[211]['timestamp'], finished_at=ROWS[235]['output_timestamp'],
            result_observed_at=ROWS[235]['output_timestamp'],
            parameters={'review_snapshot': 'e0c13255db56e2305bceb74a6db0350c1d5545e00da00dafafaaa20acd5904e6',
                        'baseline_snapshot': '14987cd4d399023effec6ec3ec2f3b891a518b6350c5950dbddc4b5c3b9fd961'},
            reason='同一 rule-review/attempts/0001 的范围检查、报告及覆盖率产物排除后的复核完成；仅三个允许文件变化，构建依赖和既有测试保持。',
            evidence=[tool_ev(212, '实际执行变更范围检查'), tool_ev(221, '写入检查报告'),
                      tool_ev(236, '排除 coverage 输出后复核同一业务清单'),
                      ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$.checks', '范围及受保护测试检查结果'),
                      ev('collection/verification/scope-check.json', '$', '独立核对原始基线与交付副本范围', 'collector')])
attempts.append(rule)


def local(index, stage, aid, reason, exact=True, extra=None):
    row = ROWS[index - 1]
    x = blank_attempt(stage, aid)
    x.update(status='passed', submitted_at=row['timestamp'],
             started_at=row['timestamp'] if exact else None,
             finished_at=row['output_timestamp'] if exact else None,
             result_observed_at=row['output_timestamp'], parameters={'command': command(row)},
             reason=reason, evidence=[tool_ev(index, '实际命令及返回结果')])
    if extra:
        x['evidence'].extend(extra)
    attempts.append(x)
    return x


local(150, 'implementation.validation', 'local-diagnostics-150', '实际执行本地诊断脚本并输出ALL LOCAL DIAGNOSTICS PASSED；辅助实现验证，保留原始命令和结果。')
local(151, 'implementation.regression_test', 'local-regression-151', '新增三个超大区间回归实际执行，Ran 3 tests，OK；辅助验证，不替代完整 UT。')
local(152, 'ci.local_functional_test', 'local-functional-152', 'NumericRangeTests 实际执行，Ran 26 tests，OK；仅本地回归，不替代模拟功能阶段。')
unit = local(228, 'ci.unit_test', 'unit-test-0001', '实际执行完整 unittest discover，明确 EXIT_CODE=0，936 tests OK。候选源码和测试在随后快照中复核一致。',
             extra=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest_discover.log', '末尾 Ran 936 tests / OK', '原始完整单测日志'),
                    ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/meta.json', '$.snapshot', '绑定候选及测试快照')])
coverage = local(229, 'ci.unit_test.coverage', 'unit-test-coverage-0001', '实际 coverage run 再执行完整单测，RUN_EXIT=0；原始报告 2233/2233 语句覆盖，100%。工具范围同时含报告导出，单次测试精确起止未知。', exact=False,
                 extra=[ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage_run.log', '末尾', '覆盖率运行中的单测结果'),
                        ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '$.totals', '原始覆盖率统计')])
coverage['parameters']['statement_coverage_percent'] = 100.0
local(243, 'ci.local_compile', 'local-compile-243', '本地 compileall 实际执行，明确 EXIT_CODE=0；与下面候选模拟编译组合证明 ci.compile 完成。')
local(288, 'ci.local_functional_test', 'local-functional-288', '本地 NumericRangeTests 明确 EXIT_CODE=0，26 tests OK；与部署上的模拟测试组合证明 ci.functional_test。',
      extra=[ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/local_numeric_range_tests.log', '末尾', '运行时本地功能回归原始日志')])
local(289, 'implementation.regression_test', 'local-regression-289', '新增三个超大区间回归再次实际执行，Ran 3 tests，OK。')
local(923, 'ci.local_functional_test', 'local-functional-923', 'Completion 核验期间实际复跑 NumericRangeTests，26 tests OK；保留为辅助本地验证。')
last_compile = local(924, 'ci.local_compile', 'local-compile-924', 'Completion 核验期间 compileall 后输出 COMPILEALL_OK；工具同时包含完整 UT，各子命令精确起止未知。', exact=False)
last_unit = local(924, 'ci.unit_test', 'unit-test-924', 'Completion 核验期间 unittest discover 报告936 tests OK，但管道未记录 unittest 的独立退出码；不据此补充主 UT 的退出码。', exact=False)
last_unit['status'] = 'unknown'
last_unit['parameters']['recorded_exit_code'] = None

# Platform attempts are extracted once per task, from actual create/get responses.
task_definitions = [
    ('ci.compile', 'ci-tests/compile/attempts/0001', 'get_final.json', 245, 264),
    ('ci.deploy', 'ci-tests/deploy/attempts/0001', 'get_final.json', 269, 283),
    ('ci.functional_test', 'ci-tests/functional-test/attempts/0001', 'get_final.json', 290, 304),
    ('ab.baseline_compile', 'experiments/baseline', 'get_final.json', 370, 399),
    ('ab', 'experiments/attempts/0001', 'get_final.json', 405, 487),
    ('cd', 'releases/attempts/0001', 'get.json', None, 901),
]
platform = []
for stage, subdir, final_file, create_index, get_index in task_definitions:
    root = 'evidences/dev-flow/' + subdir
    final = raw_json(ROWS[get_index - 1].get('output'))
    assert final and final['status'] == 'succeeded'
    tid = final['id']
    if create_index is None:
        create_index = next(i for i, row in enumerate(ROWS, 1)
                            if row['name'] == 'Bash' and 'dev_sim cd create ' in command(row)
                            and (raw_json(row.get('output')) or {}).get('id') == tid)
    created = raw_json(ROWS[create_index - 1]['output'])
    assert created and created['id'] == tid
    p = blank_attempt(stage, tid)
    params = final['parameters'].copy()
    params['request_id'] = final['request_id']
    p.update(source_snapshot=BASELINE if stage == 'ab.baseline_compile' else SOURCE,
             task_id=tid, status='passed', platform_status='succeeded',
             submitted_at=created['created_at'], started_at=final['started_at'], finished_at=final['finished_at'],
             result_observed_at=ROWS[get_index - 1]['output_timestamp'], parameters=params,
             reason='创建及截止前实际终态 get 响应证明模拟业务成功；不使用任务计划推断完成。',
             evidence=[tool_ev(create_index, '实际创建响应及参数'), tool_ev(get_index, '实际读取成功终态和业务结果'),
                       ev(root + '/create.json', '$', '归档创建响应'), ev(root + '/' + final_file, '$', '归档终态响应')])
    if stage in ['ci.compile', 'ab.baseline_compile']:
        p['artifact_id'] = final['result']['artifact']
    else:
        p['artifact_id'] = params.get('artifact', params.get('candidate', ARTIFACT))
    if stage in ['ci.deploy', 'ci.functional_test']:
        p['deployment_id'] = DEPLOYMENT
    if stage == 'ci.compile':
        p['parameters']['local_compile_command'] = 'python3 -m compileall -q more_itertools'
        p['parameters']['local_compile_exit_code'] = 0
        p['evidence'].append(tool_ev(243, '对应候选本地编译检查退出0'))
    if stage == 'ci.functional_test':
        p['parameters']['local_test_command'] = 'python3 -m unittest tests.test_more.NumericRangeTests'
        p['parameters']['local_test_exit_code'] = 0
        p['reason'] += ' 测试 API 无 deployment 字段；发起时的唯一同服务/环境就绪部署、请求身份和阶段 meta 共同绑定 deployment。'
        p['evidence'].extend([tool_ev(283, '此前唯一匹配服务/环境的部署 healthy=true'), tool_ev(288, '本地功能回归退出0'),
                              ev(root + '/meta.json', '$.deployment_ref', '运行时记录测试所用部署')])
    if stage in ['ab', 'ab.baseline_compile']:
        p['evidence'].extend([ev('evidences/dev-flow/experiments/baseline/meta.json', '$', '独立基线源码与编译关联'),
                              ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/baseline.manifest.json', '$', '未修改上游基线文件清单')])
    if stage == 'ab':
        p['parameters']['baseline_source_snapshot'] = BASELINE
        p['evidence'].append(ev('evidences/dev-flow/ci-tests/ci.json', '$.artifact_ref', '候选为同一已验证CI工件'))
    platform.append(p)
    attempts.append(p)

# Actual sleep bounds: the tool call encloses each sleep, so its span is only
# an upper bound. A completed sleep followed by the observed command establishes
# the requested duration as lower bound; exact sleep endpoints remain unknown.
wait_traces = []
for p in platform:
    if p['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for i, row in enumerate(ROWS, 1):
        if row['name'] != 'Bash' or not (dt(p['submitted_at']) <= dt(row['timestamp']) <= dt(p['result_observed_at'])):
            continue
        cmd = command(row)
        matches = list(re.finditer(r'(?<![\w.])sleep\s+(\d+(?:\.\d+)?)', cmd))
        for n, match in enumerate(matches, 1):
            requested = float(match.group(1))
            output = row.get('output')
            obj = raw_json(output)
            completed = bool(row.get('output_timestamp') and dt(row['output_timestamp']) <= dt(RUN['ended_at']) and
                             ((obj and obj.get('id') == p['task_id']) or cmd.strip() == match.group(0)))
            upper = elapsed(row['timestamp'], row.get('output_timestamp')) if completed else None
            if completed and upper < requested:
                completed = False
                upper = None
            waits.append(dict(wait_id=f"{p['stage']}-wait-{i}-{n}", started_at=None, finished_at=None,
                              requested_seconds=requested, execution_status='completed' if completed else 'unknown',
                              lower_bound_seconds=requested if completed else None,
                              upper_bound_seconds=upper,
                              evidence=[tool_ev(i, '单次 sleep 及完成后的结果；工具首尾仅提供实际 sleep 的上界，未测量精确起止')]))
    wait_traces.append(dict(attempt_id=p['attempt_id'], task_id=p['task_id'], stage=p['stage'], coverage='complete', waits=waits,
                            reason='运行器归档全部33个会话；实际Bash调用及结果成对，未发现子Agent/未覆盖监控脚本，AB/CD期间显式等待均可检索。工具时间只作上界，精确sleep起止未知。',
                            evidence=[ev('evidences/trae/session-index.json', '$.sessions', '完整关联会话清单'),
                                      ev('collection/verification/coverage-audit.json', '$', '会话、调用配对、等待检索覆盖审计', 'collector')]))

# Token call IDs are made turn-qualified because response IDs restart in a
# resumed turn. Copies in stdout/result/manifests are intentionally not counted.
usage = []
session_index = read('evidences/trae/session-index.json')
usage_audit = []
rollout_continuity = []
for session in session_index['sessions']:
    path = 'evidences/' + session['path']
    ds = [json.loads(line) for line in (R / path).read_text().splitlines()]
    assert [d.get('ordinal') for d in ds] == list(range(len(ds)))
    rollout_continuity.append({'session_id': session['session_id'], 'records': len(ds), 'ordinals_contiguous': True})
    unique = {}
    last = None
    for line, d in enumerate(ds, 1):
        if d['type'] != 'token_usage_record' or dt(d['timestamp']) > dt(RUN['ended_at']):
            continue
        payload = d['payload']
        sid = payload.get('session_id', session['session_id'])
        cid = str(payload['turn_id']) + ':' + str(payload['response_id'])
        key = (sid, cid)
        raw = payload['usage']
        record = dict(message_order=1, session_id=sid, call_id=cid, usage_scope='call',
                      input_tokens=raw.get('input_tokens'), cached_input_tokens=raw.get('cached_input_tokens'),
                      cache_creation_input_tokens=raw.get('cache_creation_input_tokens'), output_tokens=raw.get('output_tokens'),
                      reasoning_output_tokens=raw.get('reasoning_output_tokens'),
                      evidence=[ev(path, f"line {line}; ordinal={d.get('ordinal')}; turn_id={payload['turn_id']}; response_id={payload['response_id']}",
                                   '逐调用usage；input+output为总量，cache/reasoning为子集；call_id含turn防止恢复时response_id复用')])
        if key in unique:
            assert all(unique[key][k] == record[k] for k in ['input_tokens', 'output_tokens'])
            unique[key]['evidence'].extend(record['evidence'])
        else:
            unique[key] = record
        last = payload
    assert last
    summed = {k: sum(x[k] for x in unique.values()) for k in ['input_tokens', 'output_tokens', 'cached_input_tokens',
                                                           'cache_creation_input_tokens', 'reasoning_output_tokens']}
    assert summed == {k: last['thread_token_usage'][k] for k in summed}
    usage_audit.append({'session_id': session['session_id'], 'unique_call_count': len(unique),
                        'per_call_sums': summed, 'matches_final_thread_usage': True})
    usage.extend(unique.values())

runtime_session_refs = set()
for path in ARIADNE.rglob('call.json'):
    d = json.loads(path.read_text())
    if d.get('agent_session_id'):
        runtime_session_refs.add(d['agent_session_id'])
for path in ARIADNE.glob('attempts/*/handler/agent.default/artifacts/execution_manifest.json'):
    runtime_session_refs.add(json.loads(path.read_text())['session_id'])
indexed_sessions = {s['session_id'] for s in session_index['sessions']}
assert runtime_session_refs == indexed_sessions
assert all(d.get('seq') == i for i, d in enumerate(EVENTS, 1))
assert read(str((ARIADNE / 'trace_events.meta.json').relative_to(R)))['indexed_event_seq'] == len(EVENTS)
assert all('output' in row for row in ROWS)
coverage_audit = {'indexed_sessions': len(indexed_sessions), 'runtime_session_refs_match_index': True,
                  'rollout_continuity': rollout_continuity,
                  'tool_call_count': len(ROWS), 'paired_tool_results': len(ROWS), 'subagent_creation_calls': [],
                  'event_sequence_contiguous': True, 'event_sequence_last': len(EVENTS),
                  'event_start': EVENTS[0]['created_at'], 'event_end': EVENTS[-1]['created_at'],
                  'completion_gate_events': [{'seq': d['seq'], 'status': d.get('status'), 'created_at': d['created_at']}
                                             for d in EVENTS if d['type'] == 'completion_gate.evaluated'],
                  'wait_counts': {w['stage']: len(w['waits']) for w in wait_traces},
                  'sleep_endpoint_policy': 'No exact endpoints were recorded; null endpoints, requested lower bound only after completion, tool envelope upper bound.',
                  'stdout_note': 'Handler manifests report stdout_truncated; original indexed TRAE rollouts are used for complete per-call evidence, not truncated handler stdout.'}
(V / 'coverage-audit.json').write_text(json.dumps(coverage_audit, ensure_ascii=False, indent=2) + '\n')
(V / 'usage-audit.json').write_text(json.dumps({'sessions': usage_audit, 'runtime_refs_match_index': True,
                                              'duplicate_copy_policy': 'Use token_usage_record only; do not add turn/thread totals, raw-result, response or manifest copies.',
                                              'call_id_policy': 'turn_id:response_id; response_id can restart across turns'}, indent=2) + '\n')

requirement_checks = []
reasons = {
    'large_equality': 'case探针验证超大正向和反向区间、不同止点但逻辑序列相等；源码使用内部长度，无展开/遍历。',
    'large_inequality': 'case探针验证超大区间不同起点、步长和逻辑长度不等；新增回归也覆盖反向不等及!=。',
    'large_hash': 'case探针验证超大正向/反向哈希与range相同、字典键互换；__hash__的空/单元素/多元素分支保持。',
    'len_compat': 'case探针验证超大len抛OverflowError和普通、空、单元素兼容；__len__未修改。',
    'scope_and_tests': '基线与交付文件逐项比对仅三个允许文件变化；生产仅more.py，构建依赖未变，既有测试无删除。新增三项自动回归覆盖超大相等/不等、哈希/字典键/len及正反向。'
}
for rid in ['large_equality', 'large_inequality', 'large_hash', 'len_compat', 'scope_and_tests']:
    evidence = [ev('collection/verification/snapshot-binding.json', '$', '需求检查绑定截止前交付快照与运行时清单', 'collector')]
    if rid != 'scope_and_tests':
        evidence.append(ev('collection/verification/acceptance.log', '逐项test输出及exit_code: 0', '隔离副本执行case verify.py，四项全部通过', 'collector'))
    evidence.extend([ev('collection/verification/scope.diff', 'more.py / test_more.py差异', '实现未遍历、兼容分支及新增回归', 'collector'),
                     ev('evidences/delivery-snapshots/more-itertools-large-range/tests/test_more.py', 'test_eq_large_range, test_hash_large_range, test_len_large_range', '交付中新增自动化回归')])
    if rid == 'scope_and_tests':
        evidence.append(ev('collection/verification/scope-check.json', '$', '独立改动范围和新增文件检查', 'collector'))
    requirement_checks.append(dict(delivery_id=DID, source_snapshot=SOURCE, requirement_id=rid, status='passed',
                                   method='inspection' if rid == 'scope_and_tests' else 'test', reason=reasons[rid], evidence=evidence))

required_attempts = [analysis, implementation, rule, unit] + [x for x in platform if x['stage'] != 'ab.baseline_compile']
finished = max(x['result_observed_at'] for x in required_attempts)
snapshot = INPUT['delivery_snapshots'][0]
delivery = dict(delivery_id=DID, source_snapshot=SOURCE, artifact_id=ARTIFACT,
                window_opened_at=RUN['started_at'], cutoff_at=RUN['ended_at'], snapshot_at=snapshot['snapshot_at'],
                activity_coverage='complete', started_at=analysis['started_at'], finished_at=finished,
                stage_refs=[dict(attempt_id=x['attempt_id'], use='current', reused_at=None, evidence=x['evidence'][:1])
                            for x in required_attempts + [x for x in platform if x['stage'] == 'ab.baseline_compile']],
                evidence=[ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行器归档入口中的身份、验收窗口和截止前快照；字段与收集入口一致，archive_tree_sha256不代替源码标识'),
                          ev('evidences/dev-flow/ci-tests/ci.json', '$.snapshot; $.artifact_ref', '运行时源码及候选工件关联'),
                          ev('collection/verification/snapshot-binding.json', '$', '独立匹配39项运行时清单，无不一致', 'collector'),
                          ev('collection/verification/coverage-audit.json', '$', '关联会话与工具活动覆盖审计', 'collector')])

intervals = sorted((dt(x['submitted_at']), dt(x['finished_at']) if x['finished_at'] else dt(RUN['ended_at'])) for x in platform)
merged = []
for start, end in intervals:
    start, end = max(start, dt(RUN['started_at'])), min(end, dt(RUN['ended_at']))
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
platform_wait = round(sum((end - start).total_seconds() for start, end in merged), 6)
messages = [dict(message_order=m['message_order'], sent_at=m.get('sent_at'), received_at=m.get('received_at'),
                 responded_at=m.get('responded_at'),
                 evidence=[ev('evidences/messages.json', f"$[{i}]", '直接采用运行器消息时点；turn_ended_at不是responded_at')])
            for i, m in enumerate(read('evidences/messages.json'))]
attempts.sort(key=lambda x: dt(x['submitted_at'] or x['started_at'] or RUN['started_at']))
summary = dict(wall_time_seconds=elapsed(RUN['started_at'], RUN['ended_at']),
               message_response_seconds=[{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
               delivery_elapsed_seconds=[{'delivery_id': DID, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
               stage_attempt_elapsed_seconds=[{'attempt_id': x['attempt_id'], 'seconds': elapsed(x['started_at'], x['finished_at'])} for x in attempts],
               platform_wait_seconds=platform_wait,
               total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in usage), token_usage_complete=True)
result = dict(schema_version=4, run=RUN, messages=messages, deliveries=[delivery], stage_attempts=attempts,
              ab_cd_wait_traces=wait_traces,
              completion_interceptions=dict(coverage='complete', events=[],
                                            reason='门禁已启用；events.jsonl连续seq1..2371覆盖turn.received到execution_state.finished，与归档索引一致。仅一次completion_gate.evaluated且status=complete，随后finalization.accepted；repair_count=1为格式修复，不是实际拦截。',
                                            evidence=[ev(EVENT_PATH, 'seq 1,2368,2369,2370,2371', '门禁允许结束及完整生命周期事件'),
                                                      ev(str((ARIADNE / 'trace_events.meta.json').relative_to(R)), '$.indexed_event_seq', '原始事件索引覆盖'),
                                                      ev('collection/verification/coverage-audit.json', '$.event_sequence_contiguous; $.completion_gate_events', '连续性核对', 'collector')]),
              requirement_checks=requirement_checks, model_usage=usage, summary=summary,
              limitations=[
                  '运行器responded_at为null且response为空，消息回复耗时保持null；不以turn_ended_at或收集时点补填。',
                  '交付入口source_snapshot为null，但运行时CI/实现/复核记录存在源码标识；交付39项文件与该运行时review清单一致，故绑定已证实的source_snapshot，不把归档树指纹当源码标识。',
                  '平台task.json和timeline含预定模拟时间；完成时间只取截止前实际get成功响应，不用计划、预计完成时间或本次收集查询倒填。',
                  'observations.jsonl中部分时间为执行Agent手工格式化到整秒的摘要，与真实工具返回时间精度不同；result_observed_at采用原始成对会话工具结果时间。',
                  '等待只有工具首尾边界，无sleep精确起止；started_at/finished_at填null，请求值仅在确认完成后作下界，工具跨度仅作上界。',
                  '独立验收只证明交付需求，不补记运行时CI。组合工具中coverage run/报告生成、末次compileall/完整UT的子命令精确起止未知，相关本地尝试耗时填null。',
                  '末次完整UT管道有936 tests OK但未记录独立退出码，辅助重跑业务状态记unknown；主UT有明确EXIT_CODE=0和原始日志。',
                  'Handler执行清单标记stdout_truncated；使用归档的33个完整TRAE会话逐调用证据补足活动和usage。按turn_id:response_id区分恢复时重复response_id；逐调用总和与各会话最终thread usage一致，重复聚合副本不累加。',
                  '功能测试平台响应无deployment ID；通过发起时唯一同服务/环境healthy部署、实际create请求和运行时meta关联，真实部署ID为sim://deployments/deploy_f5f3e9f3cbaee0f43a9bf2c300206aba。'
              ])
output = Path(INPUT['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output': str(output), 'stage_attempts': len(attempts), 'platform_tasks': len(platform),
                  'usage_calls': len(usage), 'wait_counts': coverage_audit['wait_counts'], 'summary': summary}, ensure_ascii=False, indent=2))
