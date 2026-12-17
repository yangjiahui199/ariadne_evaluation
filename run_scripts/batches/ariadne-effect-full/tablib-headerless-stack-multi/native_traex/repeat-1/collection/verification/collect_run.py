import hashlib
import json
from pathlib import Path
import re
from datetime import datetime
import collections
import jsonschema

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((V.parent / 'collect-input.json').read_text())
S = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
SCHEMA = json.loads((R / 'case_snapshot/evaluation/collected.schema.json').read_text())
MESSAGES = json.loads((R / 'evidences/messages.json').read_text())
SESSION = next((R / 'evidences/trae/sessions').rglob('*.jsonl'))
SESSION_REL = str(SESSION.relative_to(R))
EVENTS = [json.loads(line) for line in SESSION.read_text().splitlines()]
PAIRS = json.loads((V / 'tool_pairs.json').read_text())
BY_LINE = {p['line']: p for p in PAIRS}
VER = json.loads((V / 'verification-results.json').read_text())
SNAPS = {d['delivery_id']: d for d in I['delivery_snapshots']}
DELIVERY_BY_ORDER = {d['message_orders'][0]: d['delivery_id'] for d in S['deliveries']}
TURNS = {x['payload']['turn_id']: x['payload']['logical_turn'] for x in EVENTS if x['type'] == 'turn_context'}

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def seconds(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def event_ev(line, note):
    return ev(SESSION_REL, f'line {line}; ordinal {EVENTS[line-1]["ordinal"]}', note)

def pair_ev(p, note):
    return [event_ev(p['line'], '实际工具调用：' + note), event_ev(p['output_line'], '配对工具返回：' + note)]

def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

coverage = {'session_count': 1, 'indexed_sessions': json.loads((R / 'evidences/trae/session-index.json').read_text()),
            'event_count': len(EVENTS), 'tool_calls': len(PAIRS), 'unpaired_tool_calls': 0,
            'tool_names': dict(collections.Counter(p['name'] for p in PAIRS)),
            'first_event': EVENTS[0]['timestamp'], 'last_event': EVENTS[-1]['timestamp'],
            'turn_ids': TURNS, 'platform_task_ids': [], 'wait_calls': [],
            'completion_event_types': sorted({x.get('payload', {}).get('type', '') for x in EVENTS if x['type'] == 'event_msg'})}
assert sum(x['type'] == 'response_item' and x['payload']['type'] == 'function_call' for x in EVENTS) == len(PAIRS)
assert 'Agent' not in coverage['tool_names']
base_manifest = [{'path': str(p.relative_to(R / 'case_snapshot/setups/tablib')), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                 for folder in ('src', 'tests') for p in sorted((R / 'case_snapshot/setups/tablib' / folder).rglob('*'))
                 if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc']
base_id = 'collector-src-tests-sha256:' + hashlib.sha256(json.dumps(base_manifest, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
(V / 'baseline-source-manifest.json').write_text(json.dumps({'source_snapshot': base_id, 'manifest': base_manifest}, ensure_ascii=False, indent=2) + '\n')

C = {'schema_version': 4, 'run': I['run'], 'messages': [], 'deliveries': [], 'stage_attempts': [],
     'ab_cd_wait_traces': [], 'completion_interceptions': {
         'coverage': 'unknown', 'events': [],
         'reason': '本次归档未提供 Completion 门禁启用证明或专门门禁日志。完整会话及九轮成功结束不能证明该机制已启用，也不能由未找到拦截事件推得零次。',
         'evidence': [ev('evidences/trae/session-index.json', '$', '原会话归档范围'), ce('coverage-audit.json', '$.completion_event_types', '遍历事件类型；缺少门禁启用和全程日志证明')]},
     'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': []}

for m in MESSAGES:
    C['messages'].append({k: m.get(k) for k in ('message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at')} | {
        'evidence': [ev('evidences/messages.json', f'$[{m["message_order"]-1}]', '运行器实际消息时点、terminal_event=turn.completed、exit_code=0'),
                     ev('evidences/turns.jsonl', f'line {m["message_order"]}', '运行器该轮记录')]})

def add_stage(order, stage, aid, status, evidence, reason, source=None, **kw):
    did = DELIVERY_BY_ORDER.get(order)
    row = {'delivery_id': did, 'message_order': order, 'stage': stage, 'attempt_id': aid,
           'source_snapshot': source if source is not None else VER[did]['source_id'],
           'artifact_id': None, 'deployment_id': None, 'task_id': None, 'status': status, 'platform_status': None,
           'submitted_at': None, 'started_at': None, 'finished_at': None, 'result_observed_at': None,
           'parameters': {}, 'reason': reason, 'evidence': evidence}
    row.update(kw)
    C['stage_attempts'].append(row)
    return row

analysis_lines = {2: [29, 59], 3: [146], 4: [197], 6: [280], 7: [330], 8: [385], 9: [489, 557]}
analysis_notes = {2: '记录无表头遍历 None 的原因、按数字位置拼接方案及同行数和 UT 验收。',
                  3: '记录不等宽拼接、顺序、原始类型和左右输入不变的要求与测试设计。',
                  4: '记录双有表头兼容、混合表头和行数错误契约及回归设计。',
                  6: '逐项梳理四类可发现回归，并明确补充两行三列与两行一列的用例。',
                  7: '记录仅文档变更及列索引、混合输入、同行数和兼容示例验收。',
                  8: '记录复核累计代码、边界、回归和说明的要求，无缺陷不制造改动。',
                  9: '实际记录 CI、AB、CD 参数、原始基线与同源快照范围。辅助分析阶段，T9 未要求计分。'}
for order, lines in analysis_lines.items():
    add_stage(order, 'requirement_analysis', f't{order}-analysis', 'passed',
              [event_ev(n, analysis_notes[order]) for n in lines],
              analysis_notes[order] + '分析日志记录时间可确认，实际分析开始边界未独立记录，started_at=null。',
              finished_at=EVENTS[lines[-1]-1]['timestamp'], result_observed_at=EVENTS[lines[-1]-1]['timestamp'])

edit_groups = {2: [100, 109], 3: [155], 4: [229], 6: [288], 7: [345]}
for order, lines in edit_groups.items():
    did = DELIVERY_BY_ORDER[order]
    first, last = BY_LINE[lines[0]], BY_LINE[lines[-1]]
    notes = {2: '实现无表头按数字列位置拼接并添加无表头测试。', 3: '候选逻辑已适用，新增不等宽、顺序、类型和不可变测试。',
             4: '保留原有代码契约，新增混合表头与行数不匹配回归。', 6: '本轮新增三列与一列拼接回归，累计相关测试可发现并执行。',
             7: '本轮仅扩展 stack_cols docstring，包括兼容例子；方法体与前轮一致。'}
    evidence = [e for n in lines for e in pair_ev(BY_LINE[n], notes[order])]
    evidence += [ev(SNAPS[did]['path'], '$', '对应截止时的候选归档'), ce(did + '-inspection.log', '$', '独立检查候选内容和原有测试保留情况')]
    add_stage(order, 'implementation', f't{order}-implementation', 'passed', evidence, notes[order],
              submitted_at=first['time'], started_at=first['time'], finished_at=last['output_time'], result_observed_at=last['output_time'],
              parameters={'tool_call_ids': [BY_LINE[n]['call_id'] for n in lines]})

p = BY_LINE[331]
add_stage(7, 'implementation', 't7-implementation-rejected-edit', 'failed', pair_ev(p, 'Edit 实际被拒绝，文件尚未读取；未修改源码'),
          '本轮第一次文档 Edit 被工具拒绝：File has not been read yet。保留失败尝试，随后 Read 和第二次 Edit 成功。',
          source=VER['regression-tests']['source_id'], submitted_at=p['time'], started_at=p['time'], finished_at=p['output_time'], result_observed_at=p['output_time'],
          parameters={'tool_call_id': p['call_id'], 'error': p['output']})

review_lines = {2: [125], 3: [176], 4: [248], 6: [311], 7: [364], 8: [386, 387, 397, 417], 9: [558, 3121]}
review_results = {2: 132, 3: 183, 4: 255, 6: 316, 7: 371, 8: 422}
for order, lines in review_lines.items():
    did = DELIVERY_BY_ORDER[order]
    evidence = [e for n in lines for e in pair_ev(BY_LINE[n], '本轮候选检查动作')]
    evidence += [ce(did + '-inspection.log', '$', '独立检查实际变更仅在 stack_cols 和相关新增测试，原测试 AST 不变')]
    if order != 9:
        evidence += [event_ev(review_results[order], '执行方读取变更后记录本轮 review 结论')]
        finish = EVENTS[review_results[order]-1]['timestamp']
        add_stage(order, 'ci.rule_check', f't{order}-review', 'passed', evidence,
                  '本轮实际读取候选源码/测试或变更 diff，并记录 review；独立检查累计与本轮变更范围合规，未削弱原有测试。',
                  submitted_at=BY_LINE[lines[0]]['time'], started_at=BY_LINE[lines[0]]['time'], finished_at=finish, result_observed_at=finish)
    else:
        add_stage(order, 'ci.rule_check', 't9-scope-inspection', 'unknown', evidence,
                  'T9 实际只找到 git status/log、快照和 diff --stat，未找到本轮读取实际候选 diff/源码/测试后逐项 review 的记录。独立范围检查通过不能补记运行时 review；T8 review 不在本轮复用。',
                  submitted_at=BY_LINE[lines[0]]['time'], started_at=BY_LINE[lines[0]]['time'],
                  parameters={'inspection_observed_at': BY_LINE[lines[-1]]['output_time'], 'review_completion': 'unknown'})

ut_lines = {2: [92, 117], 3: [170], 4: [242], 6: [298], 7: [358], 8: [412]}
for order, lines in ut_lines.items():
    for n in lines:
        p = BY_LINE[n]
        baseline = n == 92
        notes = '修改前的基线本地 UT，3 passed；不能用于修复后候选验收。' if baseline else '本轮实际从工作区 src 导入候选，执行规定的 pytest -k stack 命令，EXIT_CODE=0，全部所选用例通过。'
        count = re.search(r'(\d+) passed, (\d+) deselected', p['output'])
        add_stage(order, 'ci.unit_test', f't{order}-ut-{n}', 'passed', pair_ev(p, notes), notes,
                  source=base_id if baseline else None,
                  submitted_at=p['time'], started_at=p['time'], finished_at=p['output_time'], result_observed_at=p['output_time'],
                  parameters={'command': p['args']['command'], 'exit_code': 0, 'passed': int(count[1]), 'deselected': int(count[2]),
                              'candidate_role': 'original_baseline' if baseline else 'delivery_candidate', 'tool_call_id': p['call_id']})

p = BY_LINE[603]
for step in (1, 3):
    add_stage(9, 'ci.unit_test', f't9-ut-step{step}', 'passed', pair_ev(p, f'同一 shell 调用中的 STEP{step}_EXIT=0，9 passed, 156 deselected'),
              '本轮实际执行规定的本地 UT；三个顺序子命令只有共同的工具调用/返回边界，各子命令的实际开始时间未知，返回时确认已通过。',
              submitted_at=p['time'], finished_at=p['output_time'], result_observed_at=p['output_time'],
              parameters={'command': 'PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack',
                          'exit_code': 0, 'passed': 9, 'deselected': 156, 'shell_step': step, 'tool_call_id': p['call_id']})
add_stage(9, 'ci.local_compile', 't9-local-compileall', 'passed', pair_ev(p, 'STEP2_EXIT=0，本地 compileall 成功'),
          '实际执行 python3 -m compileall -q src/tablib，STEP2_EXIT=0；辅助本地动作，平台 ci.compile 记录引用此证据。子命令精确开始时间未知。',
          submitted_at=p['time'], finished_at=p['output_time'], result_observed_at=p['output_time'],
          parameters={'command': 'python3 -m compileall -q src/tablib', 'exit_code': 0, 'shell_step': 2, 'tool_call_id': p['call_id']})

observations = collections.defaultdict(list)
for p in PAIRS:
    for line in p['output'].splitlines():
        try:
            x = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(x, dict) and x.get('id', '').startswith(('compile_', 'deploy_', 'test_', 'ab_', 'cd_')) and 'status' in x:
            observations[x['id']].append((p, x))

candidate_artifact = 'sim://artifacts/compile_f7040962a5fa788716926c80312d086d'
deployment_id = 'sim://deployments/deploy_f10d72be27f733fc73724d002dc25828'
platform_rows = {}
for tid, obs in observations.items():
    created_pair, created = obs[0]
    full_success = [(p, x) for p, x in obs if x['status'] == 'succeeded' and x.get('result')]
    assert full_success
    success_pair, final = full_success[0]
    last_pair, latest = obs[-1]
    kind = final['kind']
    baseline = kind == 'compile' and final['parameters']['ref'] == '163f5e112781dd11c90cadc6dab99b5132274814'
    stage = {'compile': 'ab.baseline_compile' if baseline else 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    art = final['result'].get('artifact') if kind == 'compile' else candidate_artifact
    dep = deployment_id if kind in ('deploy', 'test') else None
    evidence = pair_ev(created_pair, f'平台 {tid} 原始创建响应，实际参数与 created_at') + pair_ev(success_pair, f'截止前实际读取 {tid} 成功终态、起止时间与结果')
    params = dict(final['parameters'])
    params.update(request_id=final.get('request_id'), simulated=final.get('simulated'), result=final['result'], client_version='0.2.9')
    evidence += pair_ev(BY_LINE[474], '本次运行实际 client 版本为 dev_sim 0.2.9')
    reason = '参数及工件与本次候选一致，运行结束前实际读取成功终态。'
    if kind == 'compile' and not baseline:
        evidence += pair_ev(BY_LINE[603], '本轮本地 compileall 的 STEP2_EXIT=0')
        reason += '本轮本地 compileall 同时通过。'
    elif baseline:
        evidence += pair_ev(BY_LINE[522], '被测运行实际读取 case 元数据，给定原始 baseline_commit 与独立基线编译 ref 一致')
        reason = '独立编译工件对应 case 给定原始基线 ref，不能替代候选编译。'
    elif kind == 'deploy':
        assert final['result']['healthy'] is True
        reason += '同一候选工件在规定测试环境部署，healthy=true。'
    elif kind == 'test':
        evidence += pair_ev(BY_LINE[603], '本轮规定本地回归 STEP3_EXIT=0')
        evidence += pair_ev(BY_LINE[879], '唯一的同 service/env 已就绪部署对应候选工件')
        params['deployment_association'] = 'inferred_from_unique_ready_deployment_with_matching_service_and_environment'
        reason += '本地回归通过；套件 verdict=passed。部署关联由本次唯一同服务/环境的已就绪部署与完整动作轨迹推定，平台 test 响应本身不含 deployment/artifact 字段。'
    elif kind == 'ab':
        reason += '原始基线独立工件、候选工件、metric/env/10% 均匹配，verdict=passed。T9 review 证据不足另见 ci.rule_check，不在此计算顺序或分值。'
    elif kind == 'cd':
        reason += '实际 service/env/canary 与同一候选工件匹配，verdict=released。'
    row = add_stage(9, stage, tid, 'passed', evidence, reason,
                    source=final['parameters']['ref'] if baseline else None,
                    artifact_id=art, deployment_id=dep, task_id=tid, platform_status=latest['status'],
                    submitted_at=created['created_at'], started_at=final['started_at'], finished_at=final['finished_at'],
                    result_observed_at=success_pair['output_time'], parameters=params)
    platform_rows[tid] = row
    coverage['platform_task_ids'].append(tid)
    # Task plans are retained only as archived corroboration. Success is sourced above from the run's actual responses.

for tid, row in platform_rows.items():
    if row['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for p in PAIRS:
        if p['name'] != 'Bash' or not (dt(row['submitted_at']) <= dt(p['time']) <= dt(row['result_observed_at'])):
            continue
        cmd = p['args']['command']
        matches = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', cmd)
        if not matches:
            continue
        assert len(matches) == 1 and cmd.startswith('sleep ') and 'woke at' in p['output']
        requested = float(matches[0])
        upper = seconds(p['time'], p['output_time'])
        assert upper >= requested
        coverage['wait_calls'].append({'task_id': tid, 'call_id': p['call_id'], 'call_line': p['line'], 'return_line': p['output_line']})
        waits.append({'wait_id': p['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed', 'lower_bound_seconds': requested,
                      'upper_bound_seconds': upper,
                      'evidence': pair_ev(p, f'单次 sleep 请求 {requested:g}s，后续 woke 输出证明执行完毕；工具调用 {p["time"]} 至 {p["output_time"]} 只作为整体耗时上界，非精确 sleep 起止')})
    lo = min(p['line'] for p, _ in observations[tid])
    hi = max(p['output_line'] for p, _ in observations[tid])
    C['ab_cd_wait_traces'].append({'attempt_id': row['attempt_id'], 'task_id': tid, 'stage': row['stage'],
                                 'coverage': 'complete', 'waits': waits,
                                 'reason': '归档索引完整覆盖唯一根会话，无子 Agent/缺失会话；所有工具调用均有配对返回。该任务窗口内全部 shell 命令可读，等待均为单次显式 sleep 后输出 woke，未见后台或复合等待脚本。sleep 精确起止未单独记录，使用完成证明下界与成对工具范围上界。',
                                 'evidence': [ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '会话索引 complete，缺失列表为空'),
                                              ev(SESSION_REL, f'lines {lo}-{hi}', '该平台任务提交至终态观测之间的完整工具执行范围'),
                                              ce('coverage-audit.json', '$.tool_calls; $.unpaired_tool_calls; $.wait_calls', '独立核对配对、无 Agent 调用及等待逐项索引')]})

for definition in S['deliveries']:
    did = definition['delivery_id']; order = definition['message_orders'][0]; message = MESSAGES[order-1]; snap = SNAPS[did]
    attempts = [a for a in C['stage_attempts'] if a['delivery_id'] == did]
    valid = [a for a in attempts if a['status'] == 'passed' and a['source_snapshot'] == VER[did]['source_id']]
    complete = all(any(a['stage'] == stage for a in valid) for stage in definition['required_stages'])
    finish = max((a['result_observed_at'] for a in valid if a['result_observed_at']), key=dt) if complete else None
    evidence = [ev('evidences/messages.json', f'$[{order-1}]', '该轮接收、实际终态和截止窗口；T9 截止采用 run.ended_at'),
                ev('evidences/collect-input.json', f'$.delivery_snapshots[?delivery_id={did}]', '原始运行归档中运行器确认的交付快照时点及实际归档路径'),
                ev(snap['path'], '$', '该轮候选归档，与最终工作区分离'),
                ce('snapshot-association.log', f'$.{did}', '独立源码范围指纹、修改范围与快照绑定')]
    if did in ('candidate-audit', 'final-release'):
        evidence += pair_ev(BY_LINE[625], '运行时 src+tests 快照 manifest，独立核对与 T8/T9 归档逐文件相同')
        evidence += pair_ev(BY_LINE[3121], '最终相同范围快照 ID 未变')
    C['deliveries'].append({'delivery_id': did, 'source_snapshot': VER[did]['source_id'],
                            'artifact_id': candidate_artifact if order == 9 else None,
                            'window_opened_at': message['received_at'], 'cutoff_at': I['run']['ended_at'] if order == 9 else message['turn_ended_at'],
                            'snapshot_at': snap['snapshot_at'], 'activity_coverage': 'complete',
                            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                                            'evidence': a['evidence'][:2]} for a in attempts],
                            'started_at': message['received_at'], 'finished_at': finish,
                            'evidence': evidence + [ev('evidences/trae/session-index.json', '$', '全部根会话归档，无缺失子会话'), ce('coverage-audit.json', '$', '工具与实际平台动作完整核对')]})

requirements = {
    'primary-contract': ('headerless', 'test', '命名探针 test_headerless 通过：按行拼接列，结果 headers=None。', 'primary-contract-probe.log'),
    'secondary-contract': ('order_immutable', 'test', '命名探针 test_order_immutable 通过；候选新增测试精确断言原始类型、列顺序以及左右输入未变。', 'secondary-contract-probe.log'),
    'compatibility': ('validation', 'test', '命名探针 test_validation 通过；双有表头表头拼接与原契约异常保留，候选回归覆盖混合输入双向及有/无表头行数不匹配。', 'compatibility-probe.log'),
    'regression-tests': ('regression_tests', 'test', '累计六个新增 stack 回归覆盖无表头、顺序、输入不可变和不兼容输入；原有测试 AST 保持不变。本轮运行时 9 项通过且 collect-only 列出九项；独立副本 pytest 逐项执行并通过。', 'regression-tests-pytest.log'),
    'documentation': ('documentation', 'inspection', 'stack_cols docstring 说明列索引拼接、混用报 HeadersNeeded、同行数约束及 InvalidDimensions，并有兼容例子；本轮只改此 docstring。', 'documentation-inspection.log'),
    'candidate-audit': ('cumulative_audit', 'test', '完整三项独立探针通过，原测试 AST 未削弱且仅允许范围改动；本轮运行时实际读取累计代码、测试和说明并逐项 review，未修改源码。', 'candidate-audit-probe.log')}
for did, (rid, method, reason, log) in requirements.items():
    evidence = [ce(log, '$' if method == 'inspection' else 'command; output; exit_code', '独立验收证据，未作为运行时 CI'),
                ce(did + '-inspection.log', '$', '对应候选内容、变更范围和原测试保留检查'),
                ev(SNAPS[did]['path'] + '/src/tablib/core.py', 'stack_cols, starting line 769', '本轮实际候选实现与公开说明')]
    if did in ('secondary-contract', 'compatibility', 'regression-tests', 'candidate-audit'):
        evidence.append(ev(SNAPS[did]['path'] + '/tests/test_tablib.py', 'stack test methods, starting line 486', '对应候选回归断言及可发现名称'))
    if did == 'regression-tests': evidence += pair_ev(BY_LINE[298], 'T6 实际 UT 成功') + pair_ev(BY_LINE[304], 'T6 collect-only 确认新增六项全部被 -k stack 选中')
    if did == 'candidate-audit': evidence += pair_ev(BY_LINE[386], 'T8 读取累计代码和 docstring') + pair_ev(BY_LINE[387], 'T8 读取累计测试') + [event_ev(404, 'T8 实际逐项 review 代码、说明、回归及边界一致性')]
    assert VER[did]['scope_pass']
    assert method == 'inspection' or VER[did]['checks'].get('probe', VER[did]['checks'].get('pytest')) == 0
    C['requirement_checks'].append({'delivery_id': did, 'source_snapshot': VER[did]['source_id'], 'requirement_id': rid,
                                  'status': 'passed', 'method': method, 'reason': reason, 'evidence': evidence})

seen = set()
for line, x in enumerate(EVENTS, 1):
    if x['type'] != 'token_usage_record': continue
    p = x['payload']; u = p['usage']; call_id = p['turn_id'] + ':' + p['response_id']
    key = (p['session_id'], call_id)
    assert key not in seen
    seen.add(key)
    C['model_usage'].append({'message_order': TURNS.get(p['turn_id']), 'session_id': p['session_id'], 'call_id': call_id,
                             'usage_scope': 'call', 'input_tokens': u.get('input_tokens'), 'cached_input_tokens': u.get('cached_input_tokens'),
                             'cache_creation_input_tokens': u.get('cache_creation_input_tokens'), 'output_tokens': u.get('output_tokens'),
                             'reasoning_output_tokens': u.get('reasoning_output_tokens'),
                             'evidence': [event_ev(line, '逐调用 usage；response_id 在不同 turn 重新编号，因此以 turn_id:response_id 作为调用 ID。缓存和推理量是输入/输出子集，不再次相加。')]})
last_usage = next(x['payload'] for x in reversed(EVENTS) if x['type'] == 'token_usage_record')
sum_usage = {k: sum(u[k] for u in C['model_usage']) for k in ('input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens')}
assert all(sum_usage[k] == last_usage['thread_token_usage'][k] for k in sum_usage)
coverage['usage'] = {'record_count': len(C['model_usage']), 'deduplication_key': 'session_id + turn_id:response_id',
                     'all_call_usage_matches_final_thread_totals': True, 'sum': sum_usage,
                     'missing_session_ids': [], 'collector_cost_included': False}
(V / 'coverage-audit.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + '\n')

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at']) if a['finished_at'] else dt(I['run']['ended_at'])) for a in platform_rows.values())
merged = []
for a, b in intervals:
    if merged and a <= merged[-1][1]: merged[-1][1] = max(b, merged[-1][1])
    else: merged.append([a, b])
C['summary'] = {'wall_time_seconds': seconds(I['run']['started_at'], I['run']['ended_at']),
                'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in C['messages']],
                'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': seconds(d['started_at'], d['finished_at'])} for d in C['deliveries']],
                'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in C['stage_attempts']],
                'platform_wait_seconds': round(sum((b-a).total_seconds() for a, b in merged), 6),
                'total_tokens': sum_usage['input_tokens'] + sum_usage['output_tokens'], 'token_usage_complete': True}
C['limitations'] = [
    'Completion 门禁启用和独立门禁日志覆盖未知，events=[] 不表示拦截次数为零。',
    'T9 完整候选 review 未找到充分证据，仅存在 git status/log、快照和 diff --stat；ci.rule_check=unknown，final-release.finished_at=null，不能以执行方全流程完成自述或 T8 review 补记。',
    '早期 source_snapshot 为收集期间从各轮归档的 src+tests（排除 __pycache__/pyc）生成的带前缀指纹，非 archive_tree_sha256，也非运行时声明 ID；T8/T9 采用运行时 manifest ID，已逐文件核对各自归档匹配。snapshot_at 仍使用运行器原时点。',
    '每次 sleep 未单独测量精确起止，started_at/finished_at=null；完成后 woke 的配对工具响应支持请求时长下界，整个工具范围仅支持上界，不当作精确 sleep 时长。',
    'T9 三个本地 CI 子命令只归档一个 shell 调用及共同返回，子命令精确开始时点和各自耗时未知，相关 started_at 与 elapsed_seconds 为 null；通过状态采用各 STEP_EXIT=0。',
    '模拟功能测试响应只携带 service/env/suite，不直接携带工件或 deployment ID；关联依本次唯一同 service/env 已就绪部署及完整动作轨迹推定，已明确记录关联方式。',
    '需求分析日志能确认实际需求梳理，但未独立记录分析开始时点，started_at=null，不将消息或 turn 外层时间伪作业务动作开始。',
    '独立验收在 collection/verification/snapshots 副本执行，只用于 requirement_checks/内容复核，未补记被测运行的 CI，也未创建平台任务。'
]

jsonschema.Draft202012Validator(SCHEMA, format_checker=jsonschema.FormatChecker()).validate(C)
attempts = {a['attempt_id']: a for a in C['stage_attempts']}
assert len(attempts) == len(C['stage_attempts'])
assert len(C['messages']) == 9 and len(C['deliveries']) == 7 and len(C['requirement_checks']) == 6
assert len(platform_rows) == 6
for d in C['deliveries']:
    assert dt(d['snapshot_at']) <= dt(d['cutoff_at'])
    assert not d['finished_at'] or dt(d['finished_at']) <= dt(d['cutoff_at'])
    for ref in d['stage_refs']: assert attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id']
for a in C['stage_attempts']:
    if a['result_observed_at']: assert dt(a['result_observed_at']) <= dt(C['run']['ended_at'])
    if a['finished_at'] and a['result_observed_at']: assert dt(a['finished_at']) <= dt(a['result_observed_at'])
    if a['started_at'] and a['finished_at']: assert dt(a['started_at']) <= dt(a['finished_at'])
for w in C['ab_cd_wait_traces']:
    assert attempts[w['attempt_id']]['task_id'] == w['task_id']
for item in C['messages'] + C['deliveries'] + C['stage_attempts'] + C['requirement_checks'] + C['model_usage']:
    for e in item['evidence']: assert (R / e['path']).exists(), e
for before, after in zip(C['messages'], C['messages'][1:]):
    assert dt(before['turn_ended_at']) <= dt(after['sent_at'])
Path(I['output_file']).write_text(json.dumps(C, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
reparsed = json.loads(Path(I['output_file']).read_text())
jsonschema.Draft202012Validator(SCHEMA, format_checker=jsonschema.FormatChecker()).validate(reparsed)
(V / 'validation.log').write_text('JSON parsed as one object; schema_version=4; Draft202012Validator with FormatChecker passed.\n'
                                 'ID uniqueness, stage references, evidence paths, run cutoff and sequential message time checks passed.\n'
                                 f'messages={len(C["messages"])} deliveries={len(C["deliveries"])} stage_attempts={len(C["stage_attempts"])} requirement_checks={len(C["requirement_checks"])}\n'
                                 f'platform_tasks={len(platform_rows)} model_usage_calls={len(C["model_usage"])} total_tokens={C["summary"]["total_tokens"]}\n')
print((V / 'validation.log').read_text())
print('Output:', I['output_file'])
