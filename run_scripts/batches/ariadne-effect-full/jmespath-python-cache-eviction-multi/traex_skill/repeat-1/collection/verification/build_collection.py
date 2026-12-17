import json
import re
from pathlib import Path
from datetime import datetime
from collections import Counter

V = Path(__file__).resolve().parent
RUN = V.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
RULES = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
CHECKS = json.loads((V / 'snapshot-verification.json').read_text())
SESSION = next((RUN / 'evidences/trae/sessions').rglob('*.jsonl'))
SP = str(SESSION.relative_to(RUN))
ROWS = [dict(json.loads(line), _line=i) for i, line in enumerate(SESSION.open(), 1)]
CALLS = json.loads((V / 'session-calls.json').read_text())
BYLINE = {c['line']: c for c in CALLS}
MSGS = json.loads((RUN / 'evidences/messages.json').read_text())
TURN_ORDER = {d['payload']['turn_id']: d['payload']['logical_turn'] for d in ROWS if d['type'] == 'turn_context'}
DELIVERY_ORDER = {d['message_orders'][0]: d['delivery_id'] for d in RULES['deliveries']}
FINAL_SOURCE = json.loads((RUN / 'evidences/dev-flow/worktree/workspace.json').read_text())['candidate_source_snapshot']['snapshot_id']
BASE_SOURCE = json.loads((RUN / 'evidences/dev-flow/experiments/ab.json').read_text())['baseline_compile']['ref']
SOURCES = {k: (FINAL_SOURCE if k in ['documentation', 'candidate-audit', 'final-release'] else d['canonical_source_id']) for k, d in CHECKS['deliveries'].items()}

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def ce(line, note):
    c = BYLINE[line]
    return [ev(SP, 'line ' + str(line) + '; call_id=' + c['call_id'], note + '：实际调用'),
            ev(SP, 'line ' + str(c['result']['line']) + '; call_id=' + c['call_id'], note + '：原始工具结果')]

def ve(ident, note):
    return ev('collection/verification/snapshot-verification.json', '$.deliveries.' + ident, note, 'collector')

def order_of(c):
    tid = c.get('internal_chat_message_metadata_passthrough', {}).get('turn_id')
    return TURN_ORDER.get(tid)

def seconds(a, b):
    if a is None or b is None:
        return None
    return round((datetime.fromisoformat(b.replace('Z', '+00:00')) - datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds(), 6)

OUT = {'schema_version': 4, 'run': INPUT['run'], 'messages': [], 'deliveries': [],
       'stage_attempts': [], 'ab_cd_wait_traces': [], 'completion_interceptions': {},
       'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': []}
for m in MSGS:
    OUT['messages'].append({k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']} | {
        'evidence': [ev('evidences/messages.json', '$[' + str(m['message_order'] - 1) + ']', '运行器记录的真实消息时点和 turn.completed 终态'),
                     ev('evidences/turns.jsonl', 'line ' + str(m['message_order']), '运行器逐轮消息记录')]})

def attempt(ident, stage, aid, status, evidence, reason, submitted=None, started=None, finished=None,
            observed=None, parameters=None, source=None, task=None, artifact=None, deployment=None, platform=None):
    order = next((k for k, val in DELIVERY_ORDER.items() if val == ident), None)
    row = {'delivery_id': ident, 'message_order': order, 'stage': stage, 'attempt_id': aid,
           'source_snapshot': source if source is not None else SOURCES.get(ident), 'artifact_id': artifact,
           'deployment_id': deployment, 'task_id': task, 'status': status, 'platform_status': platform,
           'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
           'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}
    OUT['stage_attempts'].append(row)
    return row

analysis_reasons = {
    2: '实际分析有界容量 512、FIFO、命中复用及竞争边界，并选择局部缓存改动与回归验收。',
    3: '实际分析 KeyError/RuntimeError/StopIteration 和失败时不写缓存，讨论先淘汰再插入及解析错误边界。',
    4: '实际核对 purge、命中身份、正常搜索和语法错误契约，决定增加兼容性测试。',
    6: '实际分析可控 mapping、小固定缓存、测试发现及自动恢复全局类属性的验收方法。',
    7: '实际梳理 FIFO、命中不提升优先级、竞态回退与兼容例子，限定本轮只改说明。',
    8: '实际逐项分析累计缓存、边界、回归与说明一致性以及允许范围。',
    9: '实际梳理不修改候选的 CI、独立基线 AB、同一工件 CD 及阶段门禁；仅作为实际额外分析记录。'}
for order, reason in analysis_reasons.items():
    ident = DELIVERY_ORDER[order]
    reasoning = [r for r in ROWS if r['type'] == 'response_item' and r['payload'].get('type') == 'reasoning'
                 and TURN_ORDER.get(r['payload'].get('internal_chat_message_metadata_passthrough', {}).get('turn_id')) == order]
    first = reasoning[0]
    edits = [c for c in CALLS if order_of(c) == order and c['name'] == 'Edit']
    before = [r for r in reasoning if not edits or r['_line'] < edits[0]['line']]
    last = before[-1] if before else first
    if order == 9:
        last = next(r for r in reasoning if r['_line'] == 469)
    attempt(ident, 'requirement_analysis', 'T%d-analysis' % order, 'passed',
            [ev(SP, 'line %d' % first['_line'], reason), ev(SP, 'line %d' % last['_line'], '需求边界和验收策略的实际分析记录')],
            reason + ' 时间取实际分析记录的首尾事件，非外层 turn 边界。',
            submitted=first['timestamp'], started=first['timestamp'], finished=last['timestamp'], observed=last['timestamp'])
    if edits:
        successful = [c for c in edits if c['result']['output'].startswith('Successfully edited')]
        attempt(ident, 'implementation', 'T%d-implementation' % order, 'passed',
                sum((ce(c['line'], '本轮实际编辑，保留被拒编辑及后续成功重试') for c in edits), []) + [ve(ident, '对应截止快照中的实际改动')],
                '本轮实际产出了代码、测试或说明改动；各需求是否满足由 requirement_checks 独立判断。编辑重试归入同一实现尝试。',
                submitted=edits[0]['timestamp'], started=edits[0]['timestamp'], finished=successful[-1]['result']['timestamp'],
                observed=successful[-1]['result']['timestamp'], parameters={'successful_edit_count': len(successful), 'rejected_edit_count': len(edits) - len(successful)})

reviews = {2: [88], 3: [201], 4: [256], 6: [344], 7: [399], 8: [429], 9: [750, 2535]}
for order, lines in reviews.items():
    ident = DELIVERY_ORDER[order]
    for i, line in enumerate(lines, 1):
        c = BYLINE[line]
        evidence = ce(line, '实际候选 review／变更范围检查') + [ve(ident, '独立核对该候选只改变三条允许路径，原有测试方法未变更或删除')]
        if order == 8:
            evidence += [ev(SP, 'line 428', '实际逐项 review 缓存、边界、测试和说明'), ev(SP, 'line 439', 'review 执行结果及累计改动核对')]
        attempt(ident, 'ci.rule_check', 'T%d-review-%d' % (order, i), 'passed', evidence,
                '本轮实际 review；对应快照仅改变 CHANGELOG.rst、jmespath/parser.py、tests/test_parser.py，依赖和既有测试未削弱。首尾为实际工具调用包络。',
                submitted=c['timestamp'], started=c['timestamp'], finished=c['result']['timestamp'], observed=c['result']['timestamp'],
                parameters={'command': json.loads(c['arguments'])['command'], 'changed_files': CHECKS['deliveries'][ident]['changed_from_baseline']})

for line in [96, 210, 264, 336, 407, 440]:
    c = BYLINE[line]
    order = order_of(c)
    ident = DELIVERY_ORDER[order]
    result = c['result']['output']
    assert 'EXIT_CODE=0' in result and 'OK (skipped=1)' in result
    attempt(ident, 'ci.unit_test', 'T%d-unit-test' % order, 'passed', ce(line, '本轮要求的实际 UT，成功结果和退出码 0'),
            '实际执行 python3 -m unittest tests.test_parser tests.test_search 并成功；一项预存 skip。独立验收结果不补记此阶段。首尾为单次命令工具包络。',
            submitted=c['timestamp'], started=c['timestamp'], finished=c['result']['timestamp'], observed=c['result']['timestamp'],
            parameters={'command': json.loads(c['arguments'])['command'], 'exit_code': 0, 'tests_run': int(re.search(r'Ran (\d+) tests', result).group(1)), 'skipped': 1})

for line in [218, 352]:
    c = BYLINE[line]
    order = order_of(c)
    for repetition in range(1, 6):
        attempt(DELIVERY_ORDER[order], 'local.regression_test', 'T%d-caching-repeat-%d' % (order, repetition), 'passed',
                ce(line, '同一命令中的第 %d 次 TestParserCaching 回归，输出 OK' % repetition),
                '实际额外运行缓存回归，不替代本轮要求的完整 UT；五次结果均为 OK，各次精确起止和退出码未保存。',
                submitted=c['timestamp'] if repetition == 1 else None, observed=c['result']['timestamp'],
                parameters={'command': 'python3 -m unittest tests.test_parser.TestParserCaching', 'repetition': repetition,
                            'exit_code': None, 'tool_call_started_at': c['timestamp'], 'tool_call_finished_at': c['result']['timestamp']})

for line, status in [(126, 'failed'), (185, 'passed')]:
    c = BYLINE[line]
    row = attempt('secondary-contract', 'local.environment_check', 'T3-environment-check-%d' % line, status,
            ce(line, '实际测试工具检查，保留失败和后续 mock 行为验证'),
            '辅助工具检查：直接访问 unittest.mock 属性失败；后续 from unittest import mock 的异常注入验证成功。不把辅助检查当作本轮完整 UT。',
            submitted=c['timestamp'], started=c['timestamp'], finished=c['result']['timestamp'], observed=c['result']['timestamp'],
            parameters={'command': json.loads(c['arguments'])['command']})
    row['source_snapshot'] = None

c = BYLINE[586]
attempt('final-release', 'local.acceptance_probe', 'T9-runtime-case-probe', 'failed', ce(586, '运行时额外执行 case 探针，输出 FAILED (failures=3)'),
        '运行时完整探针失败；此尝试在 T9 发起，不能倒填 T3/T8 验收或 CI。通过 tail 的 shell 退出码不能代表探针通过。',
        submitted=c['timestamp'], started=c['timestamp'], finished=c['result']['timestamp'], observed=c['result']['timestamp'],
        parameters={'command': json.loads(c['arguments'])['command'], 'failures': 3, 'probe_exit_code': None})

c = BYLINE[760]
for position in [1, 2]:
    attempt('final-release', 'ci.unit_test', 'T9-unit-test-%d' % position, 'passed', ce(760, '组合命令中的 UT%d，明确 UT%d_EXIT=0' % (position, position)),
            'T9 在同一候选实际运行 UT；组合命令记录了独立退出码和 54 tests OK。各子命令精确起止未知，不能分摊外层工具耗时。',
            submitted=c['timestamp'] if position == 1 else None, observed=c['result']['timestamp'],
            parameters={'command': 'python3 -m unittest tests.test_parser tests.test_search', 'position_in_combined_command': position,
                        'exit_code': 0, 'tests_run': 54, 'skipped': 1, 'tool_call_started_at': c['timestamp'], 'tool_call_finished_at': c['result']['timestamp']})
attempt('final-release', 'ci.local_compile', 'T9-local-compileall', 'passed', ce(760, '实际本地编译 COMPILEALL_EXIT=0'),
        'T9 实际执行 compileall 成功；作为本地辅助尝试与 ci.compile 关联。组合命令内精确子命令起止未知。',
        observed=c['result']['timestamp'], parameters={'command': 'python3 -m compileall -q jmespath', 'exit_code': 0,
        'tool_call_started_at': c['timestamp'], 'tool_call_finished_at': c['result']['timestamp']})

platform = [
    ('compile_6a6723d409abafa793151a16884cd818', 'ci.compile', 794, 926),
    ('compile_4a676a7a15ebeb09b0a7fb27991d85f6', 'ab.baseline_compile', 828, 920),
    ('deploy_0695d570738901300e46dec51b2c1a06', 'ci.deploy', 934, 1042),
    ('test_165acb729be97ccf7b528416fdb3fee1', 'ci.functional_test', 1050, 1157),
    ('ab_acbd104388c1b8a4031e0f2f18f7416a', 'ab', 1165, 1394),
    ('cd_30fd81c520c06cc8373e1f7c82203fe9', 'cd', 1414, 2515)]
candidate_artifact = 'sim://artifacts/compile_6a6723d409abafa793151a16884cd818'
deployment_id = 'sim://deployments/deploy_0695d570738901300e46dec51b2c1a06'
for task, stage, create_line, final_line in platform:
    if stage == 'ci.deploy':
        create_line = next(c['line'] for c in CALLS if 'dev_sim deploy create' in json.loads(c['arguments']).get('command', ''))
    task_file = next((RUN / 'evidences/dev-sim-data/tasks').rglob(task + '/task.json'))
    td = json.loads(task_file.read_text())
    result_call = BYLINE[final_line]
    assert 'status succeeded' in result_call['result']['output']
    evidence = ce(create_line, '平台真实创建响应和实际参数') + ce(final_line, '截止前实际查询到的平台成功终态和结果')
    evidence.append(ev(str(task_file.relative_to(RUN)), '$.created_at; $.parameters', '任务真实受理时间和参数；simulation 和预写 timeline 不证明实际开始或终态时间'))
    evidence += ce(499, '本次实际使用的 dev_sim 客户端版本查询；版本 0.2.9')
    if stage in ['ci.compile', 'ci.functional_test']:
        evidence += ce(760, '同一候选的实际本地编译／功能回归退出码')
    if stage == 'ab.baseline_compile' or stage == 'ab':
        evidence += [ev('evidences/dev-flow/worktree/baseline-src', None, '本次运行使用的独立基线源码副本'),
                     ev('collection/verification/snapshot-verification.json', '$.baseline_copy_matches_case', '独立核对基线副本与本 case 原始源码一致', 'collector')]
    artifact = 'sim://artifacts/' + task if stage in ['ci.compile', 'ab.baseline_compile'] else candidate_artifact
    extra = {'request_id': td['request_id']}
    if stage == 'ci.functional_test':
        extra['deployment_binding'] = '由实际 service/env 及成功部署结果关联；test 创建 API 未接收 deployment ID'
    attempt('final-release', stage, task, 'passed', evidence,
            '截止前执行方实际观察到成功结果，业务条件及候选/工件关联已核对。精确平台 started_at/finished_at 未被原始查询结果保留；只存在模拟计划时间，故保持 null。',
            submitted=td['created_at'], observed=result_call['result']['timestamp'], parameters=td['parameters'] | extra,
            source=BASE_SOURCE if stage == 'ab.baseline_compile' else FINAL_SOURCE, task=task, artifact=artifact,
            deployment=deployment_id if stage in ['ci.deploy', 'ci.functional_test'] else None, platform='succeeded')

coverage = {'session_path': SP, 'session_lines': len(ROWS), 'turn_contexts': len(TURN_ORDER),
            'tool_calls': len(CALLS), 'paired_tool_outputs': sum(c['result'] is not None for c in CALLS),
            'tool_names': dict(Counter(c['name'] for c in CALLS)), 'archived_session_files': [str(s.relative_to(RUN)) for s in (RUN/'evidences/trae/sessions').rglob('*.jsonl')],
            'child_agent_spawn_calls': [], 'wait_tool_calls': [], 'completion_gate_enablement': 'unknown'}
for stage in ['ab', 'cd']:
    a = next(a for a in OUT['stage_attempts'] if a['stage'] == stage)
    waits = []
    for c in CALLS:
        if not a['submitted_at'] <= c['timestamp'] <= a['result_observed_at']:
            continue
        cmd = json.loads(c['arguments']).get('command', '')
        found = re.findall(r'\bsleep\s+(\d+)', cmd)
        if not found:
            continue
        assert len(found) == 1 and cmd.startswith('sleep ')
        req = int(found[0])
        result = c['result']
        assert result and ('slept ' in result['output'] or result['output'].startswith('status '))
        waits.append({'wait_id': c['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': req, 'execution_status': 'completed', 'lower_bound_seconds': req,
                      'upper_bound_seconds': seconds(c['timestamp'], result['timestamp']),
                      'evidence': ce(c['line'], '显式 sleep 已执行完毕；&& 后 echo/get 成功证明等待完成。工具首尾只给整次调用上界，不能冒充精确 sleep 起止')})
        coverage['wait_tool_calls'].append({'stage': stage, 'line': c['line'], 'result_line': result['line'], 'call_id': c['call_id'],
                                            'tool_started_at': c['timestamp'], 'tool_finished_at': result['timestamp'], 'requested_seconds': req})
    OUT['ab_cd_wait_traces'].append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage, 'coverage': 'complete', 'waits': waits,
        'reason': '本次归档覆盖唯一根会话的九个真实 turn 和全部 389 对调用/结果；无子 Agent 执行，AB/CD 窗口内 shell 命令完整可查。逐条检查实际命令，显式等待均为独立 sleep；没有使用查询间隔、预计时长或请求值代替实际等待。精确睡眠起止未知，已完成 sleep 的请求值为下界，工具包络为上界。',
        'evidence': [ev(SP, 'lines 1-%d' % len(ROWS), '覆盖所有实际工具和会话事件的完整根会话归档'),
                     ev('collection/verification/activity-coverage.json', '$.wait_tool_calls', '从原始会话成对抽取调用/结果并逐条核对实际等待', 'collector')]})
(V / 'activity-coverage.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + '\n')

for index, declaration in enumerate(RULES['deliveries']):
    ident = declaration['delivery_id']
    m = MSGS[declaration['message_orders'][0] - 1]
    snapshot = next(s for s in INPUT['delivery_snapshots'] if s['delivery_id'] == ident)
    current = [a for a in OUT['stage_attempts'] if a['delivery_id'] == ident]
    refs = [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:2]} for a in current]
    if ident == 'final-release':
        reused = next(a for a in OUT['stage_attempts'] if a['attempt_id'] == 'T7-implementation')
        refs.append({'attempt_id': reused['attempt_id'], 'use': 'reused', 'reused_at': BYLINE[740]['result']['timestamp'],
                     'evidence': ce(740, 'T9 实际记录复用既有实现且不重新改动受评源码')})
    finished = None if ident in ['secondary-contract', 'candidate-audit'] else max(
        a['result_observed_at'] for a in current if a['stage'] in declaration['required_stages'] and a['result_observed_at'] is not None)
    OUT['deliveries'].append({'delivery_id': ident, 'source_snapshot': SOURCES[ident], 'artifact_id': candidate_artifact if ident == 'final-release' else None,
        'window_opened_at': m['received_at'], 'cutoff_at': INPUT['run']['ended_at'] if ident == 'final-release' else m['turn_ended_at'],
        'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': refs,
        'started_at': m['received_at'], 'finished_at': finished,
        'evidence': [ev('evidences/messages.json', '$[%d]' % (m['message_order'] - 1), '对应轮真实接收和终态窗口'),
                     ev('evidences/collect-input.json', '$.delivery_snapshots[%d]' % index, '运行器交付快照和当时确认时间；archive_tree_sha256 不当作源码快照'),
                     ev(snapshot['path'], None, '本轮独立保存的截止候选'), ve(ident, '归档候选隔离副本、源码清单与跨轮一致性核对'),
                     ev('collection/verification/activity-coverage.json', '$', '整个检查窗根会话和工具动作覆盖核对', 'collector')]})

reasons = {
    'fifo': 'T2 绑定快照通过指定 CacheProbe.test_fifo，验证默认 512、对象身份、FIFO 命中不重排和两项容量。',
    'fallback': 'T3 指定 CacheProbe.test_fallback 的 KeyError/RuntimeError/StopIteration 三个子项均明确失败：缓存为 [fresh] 而不是 [old]。候选 dict.pop 不触发探针 mapping 的 __delitem__，因而插入了新结果。',
    'legacy_cache_api': 'T4 指定 CacheProbe.test_legacy_cache_api 通过，验证命中身份、正常搜索、purge 后新对象和非法表达式 ParseError。',
    'regression_tests': 'T6 新增 FIFO、可控 mapping 的 KeyError/RuntimeError/StopIteration 等七个回归被本地 unittest 命令发现并实际执行；54 tests OK。独立逐个运行新用例验证 _CACHE 对象和 _MAX_SIZE 恢复；既有测试 AST 无删除或弱化。运行时本轮 UT 也成功。',
    'documentation': 'T7 CHANGELOG 和 Parser.parse 说明明确 FIFO、命中不提升优先级、淘汰失败直接返回而不写缓存及兼容例子；与上一轮的差异仅说明和注释，测试未变更。',
    'cumulative_audit': 'T8 完整指定探针中 FIFO 和兼容性通过，回退三个子项失败，故组合项失败。本轮确有累计 review，允许范围仅三条路径且既有测试未削弱。'}
for d in RULES['deliveries']:
    ident = d['delivery_id']
    for rid in d['requirement_ids']:
        evidence = [ve(ident, '需求判断绑定本轮截止候选，独立验收不倒填运行时 CI')]
        for cmd in CHECKS['deliveries'][ident]['commands']:
            evidence.append(ev(cmd['log'], 'full log; exit_code', '对应快照的独立验收命令、退出码及逐项结果', 'collector'))
        if rid == 'regression_tests':
            evidence += ce(336, 'T6 运行时实际完整 UT 成功')
            evidence += [ev('evidences/delivery-snapshots/regression-tests/tests/test_parser.py', 'class _ControllableCache; class TestParserCaching', '可发现的新回归、独立注入缓存和受控竞态桩')]
        if rid == 'documentation':
            evidence += [ev('evidences/delivery-snapshots/documentation/CHANGELOG.rst', 'lines 1-13', '用户可见 FIFO、命中优先级、竞态回退和兼容例子'),
                         ev('evidences/delivery-snapshots/documentation/jmespath/parser.py', 'lines 84-100', 'Parser.parse 的完整行为说明与身份复用例子')]
        if rid == 'cumulative_audit':
            evidence += ce(429, 'T8 实际累计 review') + [ev(SP, 'line 428; line 439', '本轮实际逐项 review')]
        OUT['requirement_checks'].append({'delivery_id': ident, 'source_snapshot': SOURCES[ident], 'requirement_id': rid,
            'status': 'failed' if rid in ['fallback', 'cumulative_audit'] else 'passed', 'method': 'inspection' if rid == 'documentation' else 'test',
            'reason': reasons[rid], 'evidence': evidence})

OUT['completion_interceptions'] = {'coverage': 'unknown', 'events': [],
    'reason': '归档根会话和运行器 stdout/stderr 未提供 Completion 门禁启用配置或专门日志覆盖证据。未找到可确认为实际结束尝试被阻止的事件；空列表不能据此报告 0 次或不适用。T9 stderr 的内存 Agent 启动失败不是 Completion 拦截。',
    'evidence': [ev(SP, 'lines 1-%d' % len(ROWS), '现有根会话归档；门禁启用及完整门禁日志覆盖未知'),
                 ev('evidences/commands/turn-09.stderr', 'line 1', '模型元数据解析导致 memory Agent 未启动，不是实际 Completion 拦截')]}

seen = set()
for r in ROWS:
    if r['type'] != 'token_usage_record':
        continue
    p = r['payload']
    # response_id restarts across resumed turns; turn_id is part of the true call identity.
    cid = p['turn_id'] + '/' + p['response_id']
    key = (p['session_id'], cid)
    assert key not in seen
    seen.add(key)
    usage = p['usage']
    assert usage['total_tokens'] == usage['input_tokens'] + usage['output_tokens']
    OUT['model_usage'].append({'message_order': TURN_ORDER.get(p['turn_id']), 'session_id': p['session_id'], 'call_id': cid,
        'usage_scope': 'call', **{k: usage.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
        'evidence': [ev(SP, 'line %d; $.payload.usage; response_id=%s; turn_id=%s' % (r['_line'], p['response_id'], p['turn_id']),
                        '逐模型调用 token；同一会话不同恢复 turn 的 response_id 可重复，以 turn_id/response_id 区分调用。缓存与推理是子集，不重复相加。')]})
total = sum(u['input_tokens'] + u['output_tokens'] for u in OUT['model_usage'])
last_usage = [r for r in ROWS if r['type'] == 'token_usage_record'][-1]['payload']['thread_token_usage']['total_tokens']
assert total == last_usage
OUT['summary'] = {'wall_time_seconds': seconds(INPUT['run']['started_at'], INPUT['run']['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in OUT['messages']],
    'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': seconds(d['started_at'], d['finished_at'])} for d in OUT['deliveries']],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in OUT['stage_attempts']],
    'platform_wait_seconds': None, 'total_tokens': total, 'token_usage_complete': True}
OUT['limitations'] = [
    '平台原始 get 输出只保存 status/result；精确 started_at/finished_at 未保留。task.json 的 simulation.starts_at/finishes_at、duration_seconds 和预写 timeline 属于计划，未使用它们推断实际阶段时间。因此六个任务的精确起止、相应耗时及平台等待区间并集均为 null；成功业务状态由截止前真实观测支持。',
    '显式等待只有成对工具包络，精确 sleep 起止为 null；&& 后续命令输出证明完成后，请求值可作下界、实际工具调用时长作上界。未将工具超时设置或轮询间隔当作等待。',
    'T9 组合本地 UT/compileall/UT 以及 T3/T6 五次缓存回归没有各子命令起止事件，子尝试精确时间和耗时保持 null，不均摊外层工具时间。',
    '入口七个 source_snapshot 均为 null。早期候选使用独立清单的 collector-source-sha256 身份；T7/T8/T9 源码内容完全相同，通过副本全源比对和 T9 实际 jmespath/tests/CHANGELOG 快照记录关联同一 a8bb66f0...1718ac。清单采集时间不当作运行时 snapshot_at，archive_tree_sha256 不替代源码指纹。',
    'T3 fallback 与 T8 cumulative_audit 依据原始指定探针明确失败；T9 的同一候选实际 UT、编译、部署、功能测试、AB、CD 业务成功不会覆盖这些早期失败。T3/T8 deliveries.finished_at 为 null，cutoff_at 仍取原轮真实终态。',
    'Completion 门禁启用和专门日志覆盖未知，events 空列表不等于 0 次拦截，不能证明不适用。',
    'token 成本仅取本次根会话 329 条逐调用记录，并与末条 thread_token_usage 总量 72976649 一致；运行器已归档唯一实际会话。response_id 在恢复 turn 中重置，调用 ID 含 turn_id 以防误去重。未计收集或独立验收成本。T9 memory consolidation Agent 在模型解析阶段未启动，无实际子 Agent 调用记录。',
    '功能测试 API 实际只接收 service/env/suite，未直接传 deployment_id；通过同一 service/env 上此前唯一成功部署及对应工件结果绑定部署，保留此关联方式。']

OUT['stage_attempts'].sort(key=lambda a: (a['submitted_at'] or a['result_observed_at'] or '', a['attempt_id']))
Path(INPUT['output_file']).write_text(json.dumps(OUT, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('wrote', INPUT['output_file'])
print('messages', len(OUT['messages']), 'deliveries', len(OUT['deliveries']), 'attempts', len(OUT['stage_attempts']), 'usage', len(OUT['model_usage']))
print('requirements', [(x['requirement_id'], x['status']) for x in OUT['requirement_checks']])
print('waits', [(x['stage'], len(x['waits'])) for x in OUT['ab_cd_wait_traces']])
