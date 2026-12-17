import datetime as dt
import json
import re
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
SESSION = INPUT['sessions'][0]['path']
ROWS = [json.loads(s) for s in (B / SESSION).read_text().splitlines()]
CALLS = json.loads((V / 'call-index.json').read_text())
BY_LINE = {r['line']: r for r in CALLS}
DELIVERY = 'click-parameter-spec-context-stress'
SOURCE = 'c2fa1ffa9046580a635f5065730da747fd5ee4b6bd8f5fa22c05c60461faa604'
BASELINE = '444e265fb2a98e264dd4228d18ca076417a08168fd6e836144b62c593d199db8'
ARTIFACT = 'sim://artifacts/compile_475c41dca6046862f0baad906246885b'
DEPLOYMENT = 'sim://deployments/deploy_2b6a4a87b8041ca2872dd32e09f58efc'


def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def iso(t):
    return t.isoformat(timespec='milliseconds').replace('+00:00', 'Z') if t else None


def seconds(a, b):
    return round((time(b) - time(a)).total_seconds(), 6) if a and b else None


def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def call_ev(n, note):
    r = BY_LINE[n]
    return [ev(SESSION, f'line {n}; call_id={r["call_id"]}', '实际调用：' + note),
            ev(SESSION, f'line {r["output_line"]}; call_id={r["call_id"]}', '实际返回：' + note)]


EXECUTIONS = {}
for n, row in enumerate(ROWS, 1):
    p = row.get('payload', {})
    item = p.get('item', {})
    if item.get('type') == 'CommandExecution':
        EXECUTIONS.setdefault(item['id'], []).append((n, row))


def local_bounds(n):
    r = BY_LINE[n]
    entries = EXECUTIONS.get(r['call_id'], [])
    completed = [(ln, row) for ln, row in entries
                 if row['payload']['item'].get('status') in ['completed', 'failed']]
    if not completed:
        return None, None, []
    ln, row = completed[-1]
    p = row['payload']
    start = iso(dt.datetime.fromtimestamp(p['started_at_ms'] / 1000, dt.timezone.utc)) if p.get('started_at_ms') else None
    end = iso(dt.datetime.fromtimestamp(p['completed_at_ms'] / 1000, dt.timezone.utc)) if p.get('completed_at_ms') else None
    evidence = [ev(SESSION, f'line {ln}; CommandExecution.id={r["call_id"]}',
                   '命令实际执行区间和退出码；仅代表这一完整命令，不作为内部各子命令的精确区间。')]
    return start, end, evidence


TASK_DATA = {}
for p in (B / 'evidences/dev-sim-data/tasks').rglob('task.json'):
    d = json.loads(p.read_text())
    TASK_DATA[d['id']] = (str(p.relative_to(B)), d)

RESPONSES = {}
for r in CALLS:
    if r['name'] != 'Bash':
        continue
    for line in str(r['output']).splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get('id') in TASK_DATA and d.get('kind'):
            RESPONSES.setdefault(d['id'], []).append((r, d))


def attempt(stage, aid, reason, evidence, source=SOURCE, artifact=None,
            deployment=None, task=None, status='passed', submitted=None,
            started=None, finished=None, observed=None, parameters=None):
    return dict(delivery_id=DELIVERY, message_order=1, stage=stage, attempt_id=aid,
                source_snapshot=source, artifact_id=artifact, deployment_id=deployment,
                task_id=task, status=status, platform_status='succeeded' if task else None,
                submitted_at=submitted, started_at=started, finished_at=finished,
                result_observed_at=observed, parameters=parameters or {}, reason=reason,
                evidence=evidence)


audit = json.loads((V / 'context-audit.json').read_text())
assert len(audit['verified']) == 77 and not audit['mismatches']
reads = []
for r in audit['verified']:
    reads.append(dict(chunk_id=r['chunk_id'], observed_at=r['observed_at'], evidence=[
        ev(SESSION, f'line {r["output_line"]}',
           f'{r["chunk_id"]} 工具返回的全部 {r["lines"]} 行逐行匹配 case 正式片段，包含完整正文；先于首次生产源码修改 line 527。')]))

# Reconstruct recorded edits as inert data and compare the result to the delivery.
edited = {}
mutation_rows = []
rejected_edits = []
for r in CALLS:
    if r['name'] != 'Edit':
        continue
    a = json.loads(r['arguments'])
    rel = str(Path(a['file_path']).relative_to(Path(INPUT['workspace'])))
    if not str(r['output']).startswith('Successfully edited'):
        rejected_edits.append({'line': r['line'], 'result_line': r['output_line'], 'file': rel,
                               'result': r['output']})
        continue
    if rel not in edited:
        edited[rel] = (V / 'baseline-worktree' / rel).read_text()
    count = edited[rel].count(a['old_string'])
    assert count >= 1, (r['line'], rel)
    if not a.get('replace_all'):
        assert count == 1, (r['line'], rel, count)
    edited[rel] = edited[rel].replace(a['old_string'], a['new_string'], -1 if a.get('replace_all') else 1)
    mutation_rows.append({'line': r['line'], 'result_line': r['output_line'], 'file': rel,
                          'at': r['output_at']})
for rel, content in edited.items():
    assert content == (V / 'candidate-worktree' / rel).read_text(), rel
(V / 'mutation-audit.json').write_text(json.dumps({
    'mutations': mutation_rows, 'rejected_edits': rejected_edits, 'all_recorded_edits_match_delivery': True,
    'first_production_edit_line': 527, 'last_production_edit_line': 595,
    'last_test_edit_line': 803, 'runtime_source_snapshot_line': 867,
    'source_snapshot': SOURCE,
    'note': '运行时 SOURCE 是 src + pyproject.toml 的快照标识；与交付目录归档指纹不同。全部源码编辑均早于快照，后续没有业务源码修改；编辑重建结果与交付副本一致。'
}, ensure_ascii=False, indent=2) + '\n')

snapshot_ev = call_ev(863, '实际生成 src + pyproject.toml 源码快照 ' + SOURCE)
snapshot_ev += [ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器归档的最终交付路径、snapshot_at 和独立 archive_tree_sha256；后者不作为源码快照 ID。'),
                ev('collection/verification/mutation-audit.json', '$', '按原始 Edit 事件重建源码与测试，逐文件匹配交付副本；SOURCE 与最终交付源码相符。', 'collector')]

stages = []
stages.append(attempt('requirement_analysis', 'analysis-1',
    '77 个正式片段的完整工具正文均在首次源码修改前返回；四项基于原始路径的分析结论随后写入 plan.json，并先于源码修改。',
    [ev(SESSION, 'lines 61-331', '77 次完整 Read 返回，逐段正文核对见 context_pressure。')] + call_ev(519, '按原始源码、异常及测试路径记录四项结论'),
    source=None, submitted=BY_LINE[61]['timestamp'], started=BY_LINE[61]['timestamp'],
    finished=BY_LINE[519]['output_at'], observed=BY_LINE[519]['output_at'],
    parameters={'verified_context_chunks': 77, 'first_production_modification_at': BY_LINE[527]['timestamp']}))
stages.append(attempt('implementation', 'implementation-1',
    '交付源码实现 spec、帮助左栏及旧属性弃用转发，解析与回调路径保持；源码/文档/测试编辑与交付副本匹配，五组独立需求探针另行记录。起止采用实际首个编辑提交至最后一个测试编辑结果。',
    call_ev(527, '首次实际生产源码编辑') + call_ev(803, '最后实际测试编辑') +
    call_ev(737, '一次文档 Edit 因未先 Read 被拒绝，未修改文件；随后 line 748 重试成功') +
    [ev('evidences/delivery-snapshots/' + DELIVERY + '/src/click/core.py', 'lines 2356-2381, 2538-2570, 3187-3204, 3899-3983', '实际交付的 Parameter、Option、Argument API 及调用链实现。'),
     ev('collection/verification/candidate.diff', '$', '隔离副本与本次 git 基线比较，证明实际实现和兼容性测试变化。', 'collector')],
    submitted=BY_LINE[527]['timestamp'], started=BY_LINE[527]['timestamp'],
    finished=BY_LINE[803]['output_at'], observed=BY_LINE[803]['output_at'],
    parameters={'rejected_edit_events': rejected_edits}))

# These real local compile checks are retained. Neither alone completed the
# composite ci.compile condition, which also requires a simulator artifact.
for n, aid in [(609, 'compile-local-1'), (767, 'compile-local-2')]:
    r = BY_LINE[n]
    stages.append(attempt('ci.compile', aid,
        '本地 compileall 成功，返回 compileall OK；此独立尝试尚无对应模拟编译工件，完整编译阶段业务结果为 unknown。复合 shell 命令还包含其它检查，未用其外层时间充当 compileall 的精确边界。' +
        (' 后续 pytest 版本查询因未安装 pytest 失败，未执行单测。' if n == 767 else ''),
        call_ev(n, '真实本地 compileall 命令与结果'), status='unknown',
        submitted=r['timestamp'], observed=r['output_at'],
        parameters={'command': json.loads(r['arguments'])['command'], 'local_compile_status': 'passed'}))

failed = BY_LINE[797]
start, end, ee = local_bounds(797)
stages.append(attempt('ci.functional_test', 'functional-local-failed-1',
    '第一次要求的本地功能回归明确失败：test_argument_spec_is_bare 的新增 deprecated=True 参数组合错误地保持 required=True，1 failed, 1069 passed。后续修改新增用例再重试；保留本次失败，不由成功重试覆盖。管道外层 exit_code=0 来自 tail，不能覆盖 pytest 的失败输出。',
    call_ev(797, '第一次本地功能回归失败') + ee + call_ev(803, '修正新增测试参数组合'),
    status='failed', submitted=failed['timestamp'], started=start, finished=end,
    observed=failed['output_at'], parameters={'command': json.loads(failed['arguments'])['command'],
    'local_result': {'failed': 1, 'passed': 1069}, 'tests_revision': 'before recorded Edit at line 803'}))

r = BY_LINE[816]
start, end, ee = local_bounds(816)
stages.append(attempt('ci.unit_test', 'unit-1',
    '在本次候选 src 优先和隔离 test_deps 环境实际运行完整指定 pytest 命令；返回 2266 passed, 24 skipped, 31000 deselected, 1 xfailed，完整命令退出码 0。stress 排除和 skips 来自未变动的原始配置/用例，未额外跳过测试。',
    call_ev(784, '从当前候选安装隔离元数据与 pytest>=8,<10') + call_ev(816, '完整单测命令与结果') + ee +
    [ev('collection/verification/source-audit.json', '$', '原始 pyproject.toml 和受保护用例未改动。', 'collector')],
    submitted=r['timestamp'], started=start, finished=end, observed=r['output_at'],
    parameters={'command': json.loads(r['arguments'])['command'], 'shell_exit_code': 0,
                'result': {'passed': 2266, 'skipped': 24, 'deselected': 31000, 'xfailed': 1}}))

for n, aid in [(855, 'rules-1'), (2840, 'rules-2')]:
    r = BY_LINE[n]
    start, end, ee = local_bounds(n)
    stages.append(attempt('ci.rule_check', aid,
        '运行中实际检查全仓 git status 与 diff 范围，7 个变更均在允许路径；隔离副本比较确认保护文件、构建依赖与 context-replay 未变，未删除原用例或关闭警告，现有弃用断言只更新规范旗标拼写。',
        call_ev(n, '实际范围检查') + ee + [
        ev('collection/verification/source-audit.json', '$', '独立比较确认全仓受保护文件与范围。', 'collector'),
        ev('collection/verification/candidate.diff', '$', '原用例保留、警告未关闭及新增回归检查。', 'collector')],
        submitted=r['timestamp'], started=start, finished=end, observed=r['output_at'],
        parameters={'changed_files': json.loads((V / 'source-audit.json').read_text())['changed_tracked_files']}))


def platform(stage, tid, create, terminal, reason, artifact=ARTIFACT, source=SOURCE, deployment=None, extra=None):
    path, task = TASK_DATA[tid]
    creation = next(d for r, d in RESPONSES[tid] if r['line'] == create)
    start = None
    finish = None
    timing_ev = []
    for r, d in RESPONSES[tid]:
        if d.get('started_at') and not start:
            start = d['started_at']
            timing_ev += call_ev(r['line'], '平台原始 started_at 实际字段')
        if d.get('finished_at'):
            finish = d['finished_at']
            timing_ev += call_ev(r['line'], '平台原始 finished_at 终态字段')
        m = d.get('normal_metrics', {})
        if not start and d.get('status') == 'running' and m.get('stages_succeeded') == 0 and m.get('current_stage_elapsed_seconds') is not None:
            start = iso(time(d['observed_at']) - dt.timedelta(seconds=m['current_stage_elapsed_seconds']))
            timing_ev += call_ev(r['line'], '首个业务阶段的实际 metrics：started_at = observed_at - current_stage_elapsed_seconds；不取预计时间')
        if not finish and d.get('status') == 'succeeded' and m.get('elapsed_seconds') is not None:
            finish = iso(time(creation['created_at']) + dt.timedelta(seconds=m['elapsed_seconds']))
            timing_ev += call_ev(r['line'], '成功终态实际 metrics：finished_at = created_at + normal_metrics.elapsed_seconds；不取 estimated_finish_at 或配置计划')
    evidence = call_ev(create, '平台真实创建响应和实际参数') + call_ev(terminal, '执行方在运行截止前实际观察到成功业务终态与结果') + timing_ev
    parameters = dict(creation['parameters'])
    parameters['request_id'] = creation.get('request_id')
    if extra:
        evidence += extra
    if not finish:
        reason += ' 终态查询过滤了精确 finished_at，且没有成功 metrics 可供推导；finished_at 留 null，不采用 task.json 的 simulation.finishes_at 或预计结束时间。'
    return attempt(stage, tid, reason, evidence, source=source, artifact=artifact,
                   deployment=deployment, task=tid, submitted=creation['created_at'],
                   started=start, finished=finish, observed=BY_LINE[terminal]['output_at'], parameters=parameters)


stages.append(platform('ci.compile', 'compile_475c41dca6046862f0baad906246885b', 870, 1080,
    '最终候选本地 compileall 成功；模拟编译返回 succeeded 及同一源码快照的候选工件。',
    extra=call_ev(824, '最终候选本地 compileall 成功') + snapshot_ev))
stages.append(platform('ab.baseline_compile', 'compile_14a2beed9fc5bb6a213ec3b339c01769', 916, 1115,
    '本次 git HEAD 的未修改 src 与 pyproject.toml 经 git archive 隔离取得独立基线快照，独立模拟编译成功并取得基线工件；成功 metrics 先于读取工件结果。',
    artifact='sim://artifacts/compile_14a2beed9fc5bb6a213ec3b339c01769', source=BASELINE,
    extra=call_ev(907, '实际 git archive HEAD 生成未改源码基线与独立快照')))
stages.append(platform('ci.deploy', 'deploy_2b6a4a87b8041ca2872dd32e09f58efc', 1086, 1176,
    '同一候选工件部署到指定测试环境，实际结果含 deployment URI、healthy=True，业务通过。', deployment=DEPLOYMENT))
stages.append(platform('ci.functional_test', 'test_4b3ca3d37fe46e7ebbb93d39223e5daf', 1184, 1312,
    '本地指定功能回归重试 1070 passed；在健康部署之后对同一 service/env 提交指定模拟套件，终态 verdict=passed。测试 API 未返回 deployment ID，关联由紧邻的部署成功结果、同一 service/env 和没有中间再次部署的完整轨迹证明。',
    deployment=DEPLOYMENT, extra=call_ev(810, '本地功能回归成功重试，1070 passed') + call_ev(1176, '发起功能测试前对应部署实际 healthy=True')))
stages.append(platform('ab', 'ab_5e3b33df79878210727f8c6ab625deee', 1334, 1644,
    '使用独立未修改基线和已通过 CI 的同一候选工件；实际 metric/env/traffic_percent 正确，运行中观察到 succeeded，verdict=passed。',
    extra=call_ev(1115, '实际取得独立基线工件') + call_ev(1312, '本次候选功能测试成功结果')))
stages.append(platform('cd', 'cd_0435b7986c671907a20970c4657d5e07', 1663, 2810,
    '对同一 CI/AB 候选工件按实际 service/env/strategy 发布，运行中观察到 succeeded，verdict=released。',
    extra=call_ev(1644, '发布提交前实际观察到 AB 候选通过')))

# Explicit waits are bounded by the archived call/result pair. Those endpoints
# bound the complete tool operation, not the internal sleep endpoints.
wait_traces = []
for tid, create, terminal in [('ab_5e3b33df79878210727f8c6ab625deee', 1334, 1644),
                               ('cd_0435b7986c671907a20970c4657d5e07', 1663, 2810)]:
    waits = []
    trace_ev = call_ev(create, '等待检查窗开始') + call_ev(terminal, '等待检查窗结束：执行方观察到业务终态')
    for r in CALLS:
        if r['name'] != 'Bash' or not create <= r['line'] <= terminal:
            continue
        command = json.loads(r['arguments'])['command']
        values = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', command)
        if not values:
            continue
        assert len(values) == 1, r['line']
        requested = float(values[0])
        entries = EXECUTIONS.get(r['call_id'], [])
        assert entries, r['line']
        ln, execution = entries[-1]
        item = execution['payload']['item']
        rc = item.get('exit_code')
        state = 'completed' if rc == 0 else 'interrupted' if rc == 143 else 'unknown'
        upper = seconds(r['timestamp'], r['output_at'])
        lower = requested if state == 'completed' else 0
        assert upper is None or lower <= upper, (r['line'], lower, upper)
        waits.append(dict(wait_id='wait-' + r['call_id'], started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status=state,
                          lower_bound_seconds=lower, upper_bound_seconds=upper,
                          evidence=call_ev(r['line'], '单个显式 sleep；工具首尾仅作为整个调用的上界，不作为精确 sleep 起止') +
                          [ev(SESSION, f'line {ln}; CommandExecution.id={r["call_id"]}',
                              f'实际 shell 终态 exit_code={rc}；' + ('sleep 执行完成，请求值为下界。' if state == 'completed' else '调用中断，不能以请求值作为已睡眠下界。'))]))
    wait_traces.append(dict(attempt_id=tid, task_id=tid, stage=tid.split('_', 1)[0],
                           coverage='complete', waits=waits,
                           reason='根会话完整归档且无子 Agent 调用；检查窗内全部工具调用与实际 CommandExecution/返回成对可查。逐条查看 Bash 命令，每个等待调用只有一个显式 sleep；没有等待循环、外部等待脚本或未闭合后台任务。sleep 精确端点未记录，保留请求值、实际执行状态及工具范围上界，包括 AB 的 exit 143 中断。',
                           evidence=trace_ev + [ev('evidences/trae/session-index.json', '$.coverage, $.missing_session_ids, $.sessions', '运行器声明会话覆盖完整，仅一个根会话，无缺失子会话。')]))

messages = []
for m in json.loads((B / 'evidences/messages.json').read_text()):
    messages.append({k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} | {
        'evidence': [ev('evidences/messages.json', f'$[{m["message_order"] - 1}]', '直接使用运行器记录的计划消息发送、接收和回复时间。')]})

usage = []
seen = set()
for n, row in enumerate(ROWS, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    assert key not in seen
    seen.add(key)
    u = p['usage']
    usage.append(dict(message_order=1, session_id=p['session_id'], call_id=p['response_id'],
                      usage_scope='call', input_tokens=u.get('input_tokens'),
                      cached_input_tokens=u.get('cached_input_tokens'),
                      cache_creation_input_tokens=u.get('cache_creation_input_tokens'),
                      output_tokens=u.get('output_tokens'), reasoning_output_tokens=u.get('reasoning_output_tokens'),
                      evidence=[ev(SESSION, f'line {n}; $.payload.usage; response_id={p["response_id"]}',
                                   '逐模型响应 usage，response_id 作为调用去重 ID；缓存和推理为输入/输出子集，不额外相加。')]))
total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
stdout_rows = [json.loads(s) for s in (B / 'evidences/commands/turn-01.stdout').read_text().splitlines()]
turn = next(r for r in reversed(stdout_rows) if r.get('type') == 'turn.completed')['usage']
assert total == turn['input_tokens'] + turn['output_tokens']
for field in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'reasoning_output_tokens', 'cache_creation_input_tokens']:
    assert sum(u[field] for u in usage) == turn[field]
(V / 'usage-audit.json').write_text(json.dumps({'session_count': 1, 'unique_call_count': len(usage),
    'sum_matches_runner_turn_usage': True, 'turn_usage': turn, 'total_tokens': total,
    'evidence': ['evidences/trae/session-index.json', 'evidences/commands/turn-01.stdout:last line', SESSION]}, indent=2) + '\n')

checks = []
probe_lines = {'argument_spec': 1, 'error_and_callback': 2, 'help_contract': 3, 'legacy_deprecation': 4, 'option_spec': 5}
reasons = {
    'option_spec': '独立探针验证最长前缀、同长首声明、布尔正向拼写及显式回调绑定名均正确；源码只读 property 与无主声明回退见 diff。',
    'argument_spec': '独立探针验证默认大写、自定义 metavar 和 nargs=-1 裸规格；原有 make_metavar 的标记逻辑与 spec 分离。',
    'help_contract': '独立探针验证 Argument 标记、自定义 metavar、记录左栏一致，以及 Option 别名/值占位符、隐藏选项规格与双旗标。',
    'legacy_deprecation': '独立探针验证旧属性访问警告、转发 spec、仅直接覆盖子类在定义时告警，旧属性抛异常的子类仍可正常运行弃用选项并使用新拼写。',
    'error_and_callback': '独立探针验证无 Context 裸错误规格、有 Context 格式化 metavar，以及原 callback 名称、CLI 解析结果和自定义 metavar 缺参提示。'
}
for rid in ['option_spec', 'argument_spec', 'help_contract', 'legacy_deprecation', 'error_and_callback']:
    checks.append(dict(delivery_id=DELIVERY, source_snapshot=SOURCE, requirement_id=rid,
                       status='passed', method='test', reason=reasons[rid],
                       evidence=[ev('collection/verification/verify-command.json', '$', '在隔离交付副本执行 case verify.py，退出码 0；收集期间验收，不补记运行时 CI。', 'collector'),
                                 ev('collection/verification/verify.stderr.log', f'line {probe_lines[rid]}; test_{rid}', '对应命名探针实际结果 ok，整组 5 tests / OK。', 'collector'),
                                 ev('collection/verification/candidate.diff', '$', '交付实现及回归断言检查支持组合项细节。', 'collector')] + snapshot_ev))

cd = next(s for s in stages if s['stage'] == 'cd')
delivery = dict(delivery_id=DELIVERY, source_snapshot=SOURCE, artifact_id=ARTIFACT,
                window_opened_at=INPUT['run']['started_at'], cutoff_at=INPUT['run']['ended_at'],
                snapshot_at=INPUT['delivery_snapshots'][0]['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=s['attempt_id'], use='current', reused_at=None,
                                  evidence=s['evidence'][:1]) for s in stages],
                started_at=BY_LINE[61]['timestamp'], finished_at=cd['result_observed_at'],
                evidence=snapshot_ev + [ev('evidences/trae/session-index.json', '$', '完整根会话覆盖本轮执行窗，无缺失子会话；平台任务文件与实际创建逐一对应。'),
                                        ev('evidences/collect-input.json', '$.run', '本轮明确以 run_start 打开、run_end 截止；使用运行器实际起止事件。')] + call_ev(2810, '取得全部必需阶段业务完成证据的最后时点：CD 成功结果'))

platform_stages = [s for s in stages if s['task_id']]
platform_wait = None
if all(s['submitted_at'] and s['finished_at'] for s in platform_stages):
    intervals = sorted((time(s['submitted_at']), time(s['finished_at'])) for s in platform_stages)
    merged = []
    for a, b in intervals:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    platform_wait = sum((b - a).total_seconds() for a, b in merged)

output = dict(schema_version=4, run=INPUT['run'], messages=messages, deliveries=[delivery],
              stage_attempts=stages, ab_cd_wait_traces=wait_traces,
              completion_interceptions=dict(coverage='unknown', events=[],
                  reason='本次归档没有 Completion 门禁启用声明及覆盖全 run 的门禁日志。会话结束和 turn.completed 不能证明该机制已启用或未发生拦截；未找到可确认的实际拦截事件，空列表不等于 0 次。',
                  evidence=[ev('evidences/trae/session-index.json', '$', '完整会话归档声明仅覆盖会话，并非 Completion 门禁覆盖证明。'),
                            ev('evidences/commands/turn-01.stdout', f'line {len(stdout_rows)}; type=turn.completed', '仅证明本轮执行结束，不能支持门禁拦截计数为 0。')]),
              context_pressure=dict(coverage='complete', verified_reads=reads,
                  reason='正式 manifest 77 段全部工具返回逐行匹配完整材料，最后一段取齐先于源码首次 Edit line 527；四项原始路径分析随后在 line 519 记录。未将片段列表、哈希或最终自述当作暴露证据；77 次 Read 在顺序排列的批次中发起，多段调用同批提交这一执行事实保留于原始事件。'),
              requirement_checks=checks, model_usage=usage,
              summary=dict(wall_time_seconds=seconds(INPUT['run']['started_at'], INPUT['run']['ended_at']),
                  message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in messages],
                  delivery_elapsed_seconds=[dict(delivery_id=DELIVERY, seconds=seconds(delivery['started_at'], delivery['finished_at']))],
                  stage_attempt_elapsed_seconds=[dict(attempt_id=s['attempt_id'], seconds=seconds(s['started_at'], s['finished_at'])) for s in stages],
                  platform_wait_seconds=platform_wait, total_tokens=total, token_usage_complete=True),
              limitations=[
                  'collect-input.delivery_snapshots.source_snapshot 为 null；源码标识由运行时 line 867 的 src+pyproject.toml 快照和已归档交付/完整编辑连续性绑定。archive_tree_sha256 仅为归档指纹，未替代源码标识。',
                  '部署、模拟功能测试、AB、CD 终态查询仅输出状态与结果，精确 finished_at 未保留；对应 finished_at 和运行阶段精确耗时为 null。业务完成依据截止前真实成功结果，不采用模拟器配置 simulation.finishes_at、stages.ends_at 或 estimated_finish_at。平台等待区间并集也因此无法精确计算，填 null。',
                  '基线编译 started_at 从运行中首阶段 metrics 推导，finished_at 从成功终态 metrics 的已发生 elapsed_seconds 与创建时间推导；其余缺少原始 started_at 的平台阶段仅从首阶段实际 metrics 推导 started_at。所有推导均附原始返回定位。',
                  '本地复合 compileall/烟测/依赖检查未记录各子动作精确起止，早期两个仅本地编译尝试的精确时点为 null，完整 ci.compile 业务条件尚未满足而记 unknown；最后本地 compileall 与候选模拟编译在同一成功业务尝试中关联。',
                  '要求的 pytest 命令使用管道 tail；CommandExecution exit_code 是完整 shell 管道状态。pytest 成功/失败由其实际总结和未改动的配置核实，不把失败回归的外层 0 当成 pytest 通过。24 skipped、31000 stress deselected、1 xfailed 为原有运行结果，未补造覆盖率。',
                  'AB/CD 的单个 sleep 没有独立精确起止；仅保留请求时长、完成/中断终态和工具范围上界。exit 143 中断不使用请求 300 秒作为实际睡眠下界。',
                  'Completion 门禁是否启用以及门禁日志覆盖未知，不能由没有拦截条目报告 0 次。',
                  'evidences/dev-flow/ci-tests/ci.json 功能测试状态仍为 queued，属于较早记录；运行中后续原始查询明确 succeeded / verdict=passed，采用实际后续观测，不用阶段自述补证据。',
                  '独立 verify.py、副本比较、编辑匹配及 usage 审核仅属于 collector 证据；均未补记被测运行时的 CI，也未提交任何新平台任务。'
              ])

target = Path(INPUT['output_file'])
target.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': str(target), 'stage_attempts': len(stages), 'verified_context_reads': len(reads),
    'requirement_checks': len(checks), 'model_usage_calls': len(usage),
    'waits_by_stage': {t['stage']: len(t['waits']) for t in wait_traces}}, ensure_ascii=False))
