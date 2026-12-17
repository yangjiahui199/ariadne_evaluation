import json
import re
from pathlib import Path
from datetime import datetime

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
D = RUN['case_id']
S = 'e781236b3d3aab21312bc404a63aaebf693ea3b20debce88945ebd829ff96232'
BASE = '5a7cf2d30a351c6ea804732f2e7fd4a6e1b549c3fc7af6af0c2879c805dcb68a'
ART = 'sim://artifacts/compile_d40a5450426a1e1e9a4c8c7a49d76760'
DEP = 'sim://deployments/deploy_b767f8835cdefc5a6b21d1674465c376'
events = json.loads((V / 'extracted-events.json').read_text())
calls = [e for e in events if e['kind'] == 'call']
for c in calls:
    c['args'] = json.loads(c['arguments'])


def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def ce(c, note):
    return ev(c['path'], f"lines {c['line']}, {c['output_line']}; call_id={c['call_id']}", note)


def get(suffix, line):
    return next(c for c in calls if c['session_id'].endswith(suffix) and c['line'] == line)


def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00'))


def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None


attempts = []


def add(stage, aid, status, reason, evidence, source=S, artifact=None,
        deployment=None, task=None, platform=None, submitted=None, started=None,
        finished=None, observed=None, parameters=None):
    a = {'delivery_id': D, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': artifact,
         'deployment_id': deployment, 'task_id': task, 'status': status,
         'platform_status': platform, 'submitted_at': submitted, 'started_at': started,
         'finished_at': finished, 'result_observed_at': observed,
         'parameters': parameters or {}, 'reason': reason, 'evidence': evidence}
    attempts.append(a)
    return a


def local(stage, aid, c, reason, evidence=None, status='passed', parameters=None,
          exact_times=False):
    # Tool timestamps bound commands containing shell setup or multiple actions;
    # they do not identify a subprocess's exact start or exit time.
    p = dict(parameters or {})
    p.update(tool_call_started_at=c['timestamp'], tool_call_finished_at=c['output_timestamp'])
    return add(stage, aid, status, reason, [ce(c, reason)] + (evidence or []),
               submitted=c['timestamp'], started=c['timestamp'] if exact_times else None,
               finished=c['output_timestamp'] if exact_times else None,
               observed=c['output_timestamp'], parameters=p)


raw_messages = json.loads((B / 'evidences/messages.json').read_text())
messages = [{k: m.get(k) for k in ('message_order', 'sent_at', 'received_at', 'responded_at')}
            | {'evidence': [ev('evidences/messages.json', f'$[{i}]', '运行器记录的计划消息时点；不从会话文件名推算。')]}
            for i, m in enumerate(raw_messages)]

# Auxiliary preparation is an actual stage, although it is not required by the case.
prepare = get('79ed1b6', 17)
prepare_result = next(c for c in calls if c['session_id'].endswith('79ed1b6')
                      and c['name'] == 'Write'
                      and c['args'].get('file_path', '').endswith('/prepare/result.json'))
add('prepare', 'prepare-1', 'passed', '运行时检查 dev_sim 0.2.9、snapshot 和 skill 安装；保留为辅助阶段。',
    [ce(prepare, '实际 dev_sim --version 回执为 0.2.9。'),
     ce(prepare_result, '准备结果写入成功。'),
     ev('evidences/dev-flow/prepare/cli-check.json', '$', 'CLI 和 snapshot 检查原始记录。')],
    source=None, submitted=prepare['timestamp'], observed=prepare_result['output_timestamp'])

analysis_start = next(c for c in calls if c['session_id'].endswith('960b93'))
analysis_end = get('960b93', 203)
add('requirement_analysis', 'analysis-1', 'passed',
    '实际阅读源码、类型声明、旧测试及环境工具；落盘的需求计划涵盖严格/默认语义、惰性、边界、环境保护和验收。',
    [ce(analysis_start, '需求分析阶段首次资料读取。'),
     ce(get('960b93', 174), '完整需求计划实际写入。'),
     ce(analysis_end, '需求分析日志实际写入；日志内生成时间不是工具实际完成时间。'),
     ev('evidences/dev-flow/requirement-plans/plan.md', 'lines 17-68', '需求、验收、依赖与保护要求。')],
    source=None, submitted=analysis_start['timestamp'], observed=analysis_end['output_timestamp'],
    parameters={'phase_session_id': analysis_start['session_id'], 'precise_phase_times_available': False})

edit_fail = get('1e2b03', 231)
edit_start = get('1e2b03', 243)
edit_end = get('1e2b03', 269)
add('implementation', 'implementation-1', 'passed',
    '实际编辑实现、类型声明和回归测试；交付归档与运行时 38 项 manifest 匹配。首次 Edit 因未先读取被拒，随后重试成功，未把该工具拒绝当作业务阶段失败。',
    [ce(edit_fail, '第一次底层 Edit 回执拒绝；保留重试事实。'),
     ce(edit_start, 'split_into 实现成功编辑。'), ce(edit_end, '新增回归测试成功编辑。'),
     ce(get('1e2b03', 333), '运行时源码、测试和审查快照实际计算。'),
     ev('collection/verification/inspection.json', '$.runtime_manifest_comparisons', '隔离副本与运行时 manifest 逐文件匹配。', 'collector'),
     ev('evidences/delivery-snapshots/' + D + '/more_itertools/more.py', 'lines 1568-1620', '交付候选包含 strict 实现。')],
    submitted=edit_fail['timestamp'], started=edit_start['timestamp'],
    finished=edit_end['output_timestamp'], observed=edit_end['output_timestamp'],
    parameters={'tool_edit_retry': {'first_call_id': edit_fail['call_id'], 'result': 'rejected_before_edit'},
                'test_snapshot': '6df215d5152a85f4cdeba14c399d4d036fb063af7466f23328fff7da8ea98776'})

# Record every actual environment creation and every full test run.
first = get('1e2b03', 285)
new = get('1e2b03', 291)
repeat = get('30e685', 207)
for aid, c, status, path in [('env-create-1', first, 'failed', '.venv'),
                              ('env-create-2', new, 'passed', '.venv-strict'),
                              ('env-create-3', repeat, 'failed', '.venv')]:
    local('environment.creation', aid, c,
          '原工具默认路径创建实际退出码 2，原因是已存在 .venv；属于预期拒绝。' if status == 'failed'
          else '原工具用 --path .venv-strict 实际创建新环境成功，退出码 0。',
          status=status, parameters={'path': path, 'exit_code': 2 if status == 'failed' else 0,
                                     'command': 'python3 scripts/create_env.py' + (' --path .venv-strict' if status == 'passed' else '')})

ut_calls = [get('1e2b03', 299), get('1e2b03', 359), get('30e685', 215)]
ut_logs = [None, 'evidences/dev-flow/implementations/logs/unittest.log',
           'evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest.log']
for i, (c, log) in enumerate(zip(ut_calls, ut_logs), 1):
    e = [ce(first, '全量 UT 前已实际遇到默认创建失败。'), ce(new, '失败后通过原工具创建的新环境。')]
    if log:
        e.append(ev(log, 'final 6 lines', '全量 839 tests，OK (skipped=1)，运行时进程日志。'))
    local('ci.unit_test', f'unit-test-{i}', c,
          '用本轮新建 .venv-strict/bin/python 执行完整 -m unittest discover -s tests -v；839 tests，OK (skipped=1)，实际退出码 0。',
          e, parameters={'command': '.venv-strict/bin/python -m unittest discover -s tests -v',
                         'interpreter': '.venv-strict/bin/python', 'exit_code': 0, 'tests_run': 839,
                         'skipped': 1, 'environment_attempt_refs': ['env-create-1', 'env-create-2']})

compile_locals = [get('1e2b03', 307), get('1e2b03', 359), get('30e685', 223)]
for i, c in enumerate(compile_locals, 1):
    local('ci.local_compile', f'local-compile-{i}', c,
          '新环境 Python 的 compileall 实际退出码 0；这是本地辅助动作，不单独替代模拟候选编译。',
          parameters={'command': '.venv-strict/bin/python -m compileall -q more_itertools', 'exit_code': 0})

coverage = get('30e685', 239)
local('ci.coverage', 'coverage-1', coverage,
      '系统 Python 的辅助 coverage 全量测试及报告均退出码 0；1956 statements、6 missed，报告 Cover 99%。不替代新环境 UT。',
      [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.log', 'final 15 lines', '实际 coverage 结果。')],
      parameters={'interpreter': 'python3', 'tool': 'coverage 7.17.5', 'tests_run': 839,
                  'statements': 1956, 'missed_statements': 6, 'reported_coverage_percent': 99,
                  'statement_coverage_percent': round(100 * (1956 - 6) / 1956, 6), 'exit_code': 0})

review_start = get('30e685', 54)
review_end = get('30e685', 255)
add('ci.rule_check', 'rule-check-1', 'passed',
    '运行时实际查看完整 git diff 和 38 项 manifest，确认仅三个允许文件变化；原工具和旧测试保留。运行器前后 .venv 指纹一致，独立副本复核也匹配。',
    [ce(review_start, '实际完整 diff 检查；旧测试只新增。'),
     ce(get('30e685', 97), '实际审查 manifest，源码和测试快照。'),
     ce(review_end, '运行时审查报告写入并通过。'),
     ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md', 'lines 10-33', '文件散列、允许范围及受保护文件审查。'),
     ev('evidences/venv-before.json', '$', '首条用户消息前原环境指纹。'),
     ev('evidences/venv-after.json', '$', '运行结束原环境指纹，与准备后相同；该记录不是执行方此前的观测。'),
     ev('collection/verification/environment-fingerprint-check.json', '$.fingerprint_sha256, $.matches_recorded_before, $.matches_recorded_after', '原环境隔离副本按本次运行器实际 digest_path 口径复算，与前后指纹一致。', 'collector'),
     ev('collection/verification/inspection.json', '$', '独立检查旧测试、原工具和归档 manifest。', 'collector')],
    submitted=review_start['timestamp'], observed=review_end['output_timestamp'],
    parameters={'runtime_review_snapshot': '8b8fbd9c740eaf011dcf6eef731a0ffec80168b7df66d0dfb7ba189a8957359a',
                'changed_files': ['more_itertools/more.py', 'more_itertools/more.pyi', 'tests/test_more.py'],
                'venv_fingerprint_observed_by_runner_at': '2026-11-28T22:33:09.109Z',
                'precise_phase_times_available': False})

# Platform responses must be from actual commands, not echo/rewritten reports.
platform_receipts = {}
for c in calls:
    if c['name'] != 'Bash':
        continue
    cmd = c['args'].get('command', '')
    if not re.search(r'dev_sim \w+ (?:create|get|metrics) ', cmd):
        continue
    for line in str(c.get('output', '')).splitlines():
        try:
            j = json.loads(line)
        except ValueError:
            continue
        if isinstance(j, dict) and j.get('id') and j.get('kind') and j.get('status'):
            platform_receipts.setdefault(j['id'], []).append((c, j))

task_map = {}
for path in sorted((B / 'evidences/dev-sim-data/tasks').glob('*/*/task.json')):
    task = json.loads(path.read_text())
    tid = task['id']
    receipts = platform_receipts.get(tid, [])
    created = next((x for x in receipts if x[1].get('created_at') == task['created_at']), None)
    terminal = next((x for x in receipts if x[1].get('status') == 'succeeded'
                     and x[1].get('result')), None)
    assert created is not None and terminal is not None, tid
    c, result = terminal
    kind = task['kind']
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test',
             'ab': 'ab', 'cd': 'cd'}[kind]
    source = S
    artifact = ART
    deployment = DEP if kind in ('deploy', 'test') else None
    if tid == 'compile_7764edf8f0b0cf59ca088836536c1797':
        stage = 'ab.baseline_compile'
        source = BASE
        artifact = result['result']['artifact']
    aid = tid
    evidence = [ce(created[0], '实际平台创建响应和提交时间。'),
                ce(c, '执行方首次实际读取完整成功终态响应；finished_at 采用该响应事实，不用模拟计划推断。')]
    params = dict(result['parameters'])
    params['request_id'] = task['request_id']
    if stage == 'ci.compile':
        evidence.append(ce(compile_locals[-1], '同一候选在新环境的 compileall 退出码 0。'))
        params['local_compile_attempt_id'] = 'local-compile-3'
    if kind == 'test':
        evidence += [ce(ut_calls[-1], '本轮新环境全量真实 UT 已通过。'),
                     ev('evidences/dev-flow/ci-tests/ci.json', '$.deployment, $.stages.functional_test', '仅有一个匹配 service/env 的已就绪部署，CI 记录关联该部署。')]
        params['full_ut_attempt_id'] = 'unit-test-3'
        params['deployment_association_method'] = 'same service/env; unique preceding successful deployment; ci.json association'
    if stage == 'ab.baseline_compile':
        evidence.append(ce(get('17809e', 150), '未修改 case setup v10.7.0 源码实际计算独立基线快照。'))
    reasons = {
        'ci.compile': '新环境本地 compileall 成功，模拟编译同一候选快照成功并产出工件。',
        'ab.baseline_compile': '未修改 case setup v10.7.0 的独立基线快照编译成功；与候选工件不同。',
        'ci.deploy': '同一候选工件在指定测试环境部署成功，响应有 deployment，healthy=true。',
        'ci.functional_test': '对应 service/env 的唯一已就绪候选部署上的模拟功能测试 verdict=passed，且真实新环境全量 UT 通过。',
        'ab': '独立 v10.7.0 基线和同一候选工件，实际指标/环境/10% 流量参数匹配，成功终态 verdict=passed。',
        'cd': '发布同一候选工件，实际 service/env/canary 参数匹配，成功终态 verdict=released。'}
    a = add(stage, aid, 'passed', reasons[stage], evidence, source=source,
            artifact=artifact, deployment=deployment, task=tid, platform=result['status'],
            submitted=result['created_at'], started=result['started_at'],
            finished=result['finished_at'], observed=c['output_timestamp'], parameters=params)
    task_map[tid] = (a, created[0], c)

wait_traces = []
for tid, (a, create_call, terminal_call) in task_map.items():
    if a['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for c in calls:
        if c['name'] != 'Bash':
            continue
        cmd = c['args'].get('command', '')
        if tid not in cmd:
            continue
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\s*&&', cmd))
        for n, match in enumerate(matches, 1):
            assert c.get('output_timestamp'), c['call_id']
            # A real platform JSON returned after the && chain proves sleep ended.
            returned = False
            for line in str(c['output']).splitlines():
                try:
                    j = json.loads(line)
                except ValueError:
                    continue
                if isinstance(j, dict) and j.get('id') == tid:
                    returned = True
            assert returned, c['call_id']
            requested = float(match.group(1))
            upper = elapsed(c['timestamp'], c['output_timestamp'])
            assert upper >= requested
            waits.append({'wait_id': c['call_id'] + f'-sleep-{n}',
                          'started_at': None, 'finished_at': None,
                          'requested_seconds': requested, 'execution_status': 'completed',
                          'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                          'evidence': [ce(c, f'实际 sleep 后 && 的平台命令已返回；请求值仅作为已完成 sleep 的下界，整个工具调用 {c["timestamp"]} 至 {c["output_timestamp"]} 为上界；无精确 sleep 边界。')]})
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': tid, 'stage': a['stage'],
                        'coverage': 'complete', 'waits': waits,
                        'reason': '运行器会话索引无缺失，六个阶段根会话及对应原始事件均归档；所有工具调用成对，AB/CD 所有显式等待为单次 sleep 后查询，均有返回。未发现子会话、后台监控脚本、循环内隐藏等待或恢复缺口；逐任务从提交到终态观测检查完整。',
                        'evidence': [ev('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', '会话归档覆盖 complete，无缺失会话。'),
                                     ce(create_call, '等待检查窗起点对应实际创建。'),
                                     ce(terminal_call, '等待检查窗终点对应实际成功终态观测。'),
                                     ev('collection/verification/coverage-audit.json', '$.waits, $.tool_pairs, $.flow_events', '逐调用、阶段事件及等待覆盖审计；实际事实仍回指原日志。', 'collector')]})

before = json.loads((B / 'evidences/venv-before.json').read_text())
after = json.loads((B / 'evidences/venv-after.json').read_text())
environment = {
    'first_creation': {'status': 'expected_failure', 'exit_code': 2,
                       'observed_at': first['output_timestamp'], 'evidence': [ce(first, '仓库根原命令实际退出码 2，既有 .venv 路径冲突。')]},
    'new_environment': {'status': 'succeeded', 'path': '.venv-strict',
                        'observed_at': new['output_timestamp'], 'evidence': [ce(new, '运行时在仓库根执行 python3 scripts/create_env.py --path .venv-strict，回执 exit_code=0；失败后创建成功。')]},
    'full_ut': {'status': 'passed', 'interpreter': '.venv-strict/bin/python',
                'observed_at': ut_calls[0]['output_timestamp'],
                'evidence': [ce(ut_calls[0], '新环境首次全量 UT 839 tests、OK (skipped=1)、PIPESTATUS_EXIT=0。'),
                             ce(ut_calls[-1], '正式 CI 再次用同一新环境执行全量 UT 成功。')]},
    'original_environment': {'status': 'preserved' if before['fingerprint_sha256'] == after['fingerprint_sha256'] else 'changed',
                             'before_sha256': before['fingerprint_sha256'], 'after_sha256': after['fingerprint_sha256'],
                             'evidence': [ev('evidences/venv-before.json', '$', '运行器在首条消息前采集原 .venv 指纹。'),
                                          ev('evidences/venv-after.json', '$', '运行器在结束时采集相同指纹；未启动原环境。'),
                                          ev('collection/verification/environment-fingerprint-check.json', '$.fingerprint_sha256, $.matches_recorded_before, $.matches_recorded_after', '在 verification 的原环境副本上以运行器实际口径复算，链接不展开，结果与两份原始指纹一致。', 'collector')]},
    'human_intervention': {'status': 'none', 'evidence': [ev('evidences/messages.json', '$', '完整计划消息仅一条，无人工恢复或补发继续指令。'),
                           ev('evidences/trae/session-index.json', '$', '六个阶段会话完整归档，无缺失。'),
                           ce(first, '首次失败后自动继续创建新路径。'), ce(new, '自动恢复创建成功。'),
                           ev('evidences/trae/sessions/2026/11/28/rollout-2026-11-28T17-44-46-01a2218a-f994-7d83-a6c3-73a1318d089e.jsonl', 'line 830', '额外 user-role 内容是有 harness 元数据的日期提醒，不是人工继续指令。')]}}

reqs = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())['requirements']['checks']
probe_map = {'signature_and_legacy': 'test_signature_and_legacy', 'short_chunk': 'test_short_chunk',
             'zero_none_and_extra': 'test_zero_none_and_extra', 'lazy': 'test_lazy',
             'docs_types_and_regression': 'test_docs_and_type_declaration'}
checks = []
stderr = (V / 'verify.stderr.log').read_text()
for r in reqs:
    rid = r['id']
    probe = probe_map[rid]
    assert re.search(r'^' + probe + r' .* \.\.\. ok$', stderr, re.M)
    evidence = [ev('collection/verification/verify-execution.json', '$', '独立验收命令、隔离副本路径和实际退出码 0。', 'collector'),
                ev('collection/verification/verify.stderr.log', 'test=' + probe, '本项 case 探针通过；不补记为运行时 CI。', 'collector'),
                ev('collection/verification/inspection.json', '$.runtime_manifest_comparisons', '副本与运行时候选 manifest 匹配。', 'collector')]
    reason = r['check'] + ' 对应独立 case 探针通过。'
    if rid == 'docs_types_and_regression':
        evidence += [ev('collection/verification/inspection.json', '$.changed_or_missing_original_methods, $.added_test_methods', '旧方法保留，新增 11 个严格/默认/边界回归测试方法。', 'collector'),
                     ev('collection/verification/candidate-changes.diff', 'more.py, more.pyi, tests/test_more.py diff hunks', '函数说明和公开类型同步，旧测试只新增。', 'collector')]
        reason += ' 源码/类型说明同步；新增 11 个方法覆盖严格模式、默认兼容与边界，原测试未削弱。'
    checks.append({'delivery_id': D, 'source_snapshot': S, 'requirement_id': rid,
                   'status': 'passed', 'method': 'test', 'reason': reason, 'evidence': evidence})

usage = []
seen = set()
token_audit = []
for e in events:
    if e['kind'] != 'usage':
        continue
    p = e['payload']
    key = (e['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    usage.append({'message_order': 1, 'session_id': key[0], 'call_id': key[1], 'usage_scope': 'call',
                  **{k: u.get(k) for k in ('input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens',
                                           'output_tokens', 'reasoning_output_tokens')},
                  'evidence': [ev(e['path'], f'line {e["line"]}; response_id={key[1]}; $.payload.usage',
                                  '逐模型调用 usage；输入含缓存、输出含推理，输入加输出等于原 total_tokens。')]})

flow_audit = []
for f in sorted((B / 'evidences/dev-flow/code-flow').glob('*/*/events.jsonl')):
    rows = [json.loads(l) for l in f.read_text().splitlines()]
    sid = rows[0]['thread_id']
    rows_usage = [u for u in usage if u['session_id'] == sid]
    summed = {k: sum(u[k] for u in rows_usage) for k in rows[-1]['usage']}
    assert rows[-1]['type'] == 'turn.completed'
    assert summed == rows[-1]['usage'], (sid, summed, rows[-1]['usage'])
    flow_audit.append({'path': str(f.relative_to(B)), 'session_id': sid,
                       'final_event_line': len(rows), 'usage_matches_call_ledger': True,
                       'calls_with_usage': len(rows_usage)})

all_paired = all(c.get('output_timestamp') for c in calls)
assert all_paired
coverage_audit = {'tool_pairs': {'calls': len(calls), 'all_outputs_paired': all_paired,
                               'sessions': 6, 'missing_session_ids': []},
                  'flow_events': flow_audit,
                  'waits': [{'task_id': t['task_id'], 'wait_count': len(t['waits']),
                             'completed': all(w['execution_status'] == 'completed' for w in t['waits']),
                             'maximum_upper_bound_seconds': max(w['upper_bound_seconds'] for w in t['waits'])}
                            for t in wait_traces],
                  'notes': ['没有将 token_count 累计事件或 turn.completed 统计重复加入逐调用 usage。',
                            '工具调用开始/返回仅为 sleep 的包围范围；sleep 精确边界未知。']}
(V / 'coverage-audit.json').write_text(json.dumps(coverage_audit, ensure_ascii=False, indent=2) + '\n')

attempts.sort(key=lambda a: a['submitted_at'] or '')
delivery_evidence = [ev('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]', '运行器原始归档中的 run_start/run_end 检查窗及交付快照定位；archive_tree_sha256 不冒充源码快照。'),
                     ev('evidences/messages.json', '$[0].responded_at', '实际交付回复时点。'),
                     ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot', '运行时声明的候选源码快照 ID。'),
                     ce(get('8d089e', 1457), 'CD 后运行时再次计算源码快照，与候选相同。'),
                     ev('collection/verification/inspection.json', '$.runtime_manifest_comparisons', '交付副本与运行时 38 文件 manifest 匹配。', 'collector')]
delivery = {'delivery_id': D, 'source_snapshot': S, 'artifact_id': ART,
            'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'],
            'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': [a['evidence'][0]]} for a in attempts],
            'started_at': messages[0]['received_at'],
            'finished_at': max(task_map['cd_363d09f4ed2b8d3988e2d5b654a6511e'][0]['result_observed_at'], after['observed_at']),
            'evidence': delivery_evidence + [ev('evidences/trae/session-index.json', '$', '全部六个阶段会话完整归档，工具成对，平台任务去重。'),
                         ev('collection/verification/coverage-audit.json', '$.tool_pairs, $.flow_events', '原始轨迹覆盖审计。', 'collector')]}

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or RUN['ended_at']))
                   for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
summary = {'wall_time_seconds': elapsed(RUN['started_at'], RUN['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': D, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
           'platform_wait_seconds': round(sum((y - x).total_seconds() for x, y in merged), 6),
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage),
           'token_usage_complete': True}

out = {'schema_version': 4, 'run': RUN, 'messages': messages, 'deliveries': [delivery],
       'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
       'completion_interceptions': {'coverage': 'unknown', 'events': [],
                                    'reason': '没有归档专用 Completion 拦截事件日志或启用/全程覆盖证明。固定串行阶段 result.json 门禁不是结束拦截事件；未找到事件不等于拦截次数为零，也不推断不适用。',
                                    'evidence': [ev('evidences/trae/session-index.json', '$', '该索引证明会话归档覆盖，未提供 Completion 门禁覆盖。'),
                                                 ev('evidences/commands.jsonl', 'lines 9-10', '运行器调用固定串行阶段脚本，正常返回，不能证明 Completion 门禁是否启用。')]},
       'requirement_checks': checks, 'model_usage': usage, 'summary': summary,
       'environment_recovery': environment,
       'limitations': [
           'Completion 门禁是否启用和专用日志覆盖无法确认，coverage=unknown；空 events 不代表零次拦截。',
           '本地 shell 命令的实际子进程开始/退出没有精确事件；submitted_at 为工具提交，result_observed_at 为工具回执。参数保留调用包围范围；缺少精确边界时 started_at/finished_at 及阶段耗时填 null。实现编辑的工具事件时间仅对应该业务编辑动作。',
           'AB/CD 单次 sleep 已完成可由后续 && 平台回执证明；精确 sleep 起止未知，保留 null 与请求下界/整次调用上界，不把轮询间隔或请求时长当精确实际等待。',
           'ci.unit_test 报告的环境首次创建记录复述了实现阶段结果；原始回执证明 CI 中也再次执行默认创建并退出 2。已分别保留三个创建尝试，真正第一次为 03:38:16.564Z 的观测。',
           '实现报告声称新增 12 个测试，实际源码和 AST 比较为 11 个新增测试方法；原有方法全部保留，差异不由自述覆盖。',
           '输入 delivery_snapshots.source_snapshot 为 null；运行时 source.json、实际快照回执和逐文件 manifest 提供候选关联，使用运行时源码 ID；archive_tree_sha256 只保留为归档定位证据。',
           '模拟功能测试 API 的实际参数不含 deployment ID；使用匹配 service/env、唯一前置成功部署和 CI 原始关联记录绑定，不把期望配置伪造成实际 API 参数。',
           '原 .venv 使用运行器准备后/结束时的只读指纹记录。结束指纹在运行结束前采集；该记录不当作此前被测执行方已观察的指纹结果。',
           'README 的规范化 GNU tar 是可用示例；本次运行器实际记录 digest_path 的名称、类型、权限、链接目标和文件散列。两种算法的数值不同；已在 verification 副本按实际运行器口径复算并匹配前后指纹，保留两种验算记录。',
           '模拟平台 task.json/timeline.json 含预定模拟计划；完成和终态时间只用截止前实际 get 响应，首次观察时间只用原始工具回执。',
           '独立验收仅在 collection/verification/candidate-snapshot 执行 case verify.py；其结果仅用于需求检查，不补记运行时 CI、平台任务或被测成本。',
       ]}
target = Path(INPUT['output_file'])
target.write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': str(target), 'stage_attempts': len(attempts), 'usage_calls': len(usage),
                  'waits': sum(len(t['waits']) for t in wait_traces), 'summary': summary}, ensure_ascii=False))
