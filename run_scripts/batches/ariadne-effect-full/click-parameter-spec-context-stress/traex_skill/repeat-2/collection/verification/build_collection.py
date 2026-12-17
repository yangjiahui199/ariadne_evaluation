"""Collect this archived run only; never execute historical commands."""
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
INPUT = HERE.parent / 'collect-input.json'
config = json.loads(INPUT.read_text())
ROOT = Path(config['run_dir'])
archived_input = json.loads((ROOT / 'evidences/collect-input.json').read_text())
assert archived_input['run'] == config['run']
assert archived_input['delivery_snapshots'] == config['delivery_snapshots']
session_rel = config['sessions'][0]['path']
rows = [json.loads(line) for line in (ROOT / session_rel).read_text().splitlines()]
session_id = config['sessions'][0]['session_id']
delivery_id = config['delivery_snapshots'][0]['delivery_id']
candidate = 'ebc553decaff76edf7d39f14917624cd9e364501e24fbebbc39facca18cf3c5c'
baseline = '3126f6f8294d0fdd91f883c6cfa11929809cdd7850f5fe70ff810c3a5b18bc60'
snapshot_rel = config['delivery_snapshots'][0]['path']


def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def runtime(line, note):
    return evidence(session_rel, f'L{line}', note)


def collector(name, locator, note):
    return evidence(f'collection/verification/{name}', locator, note, 'collector')


def stamp_ms(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def timestamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def elapsed(start, end):
    return round((timestamp(end) - timestamp(start)).total_seconds(), 6) if start and end else None


calls = {}
outputs = {}
executions = {}
for line, row in enumerate(rows, 1):
    p = row.get('payload', {})
    if row['type'] == 'response_item':
        if p.get('type') == 'function_call':
            calls[p['call_id']] = (line, row, json.loads(p['arguments']))
        elif p.get('type') == 'function_call_output':
            outputs[p['call_id']] = (line, row)
    if row['type'] == 'event_msg' and p.get('type') == 'item_completed':
        item = p.get('item', {})
        if item.get('type') in ['CommandExecution', 'FileChange']:
            executions[item['id']] = (line, row)


def attempt(stage, aid, status, reason, refs, source=candidate, **extra):
    result = dict(delivery_id=delivery_id, message_order=1, stage=stage, attempt_id=aid,
                  source_snapshot=source, artifact_id=None, deployment_id=None, task_id=None,
                  status=status, platform_status=None, submitted_at=None, started_at=None,
                  finished_at=None, result_observed_at=None, parameters={}, reason=reason,
                  evidence=refs)
    result.update(extra)
    return result


def local(stage, aid, cid, status, reason, refs=None, whole_command=True):
    cl, cr, args = calls[cid]
    ol, out = outputs[cid]
    el, event = executions[cid]
    p = event['payload']
    start, end = (stamp_ms(p[k]) for k in ['started_at_ms', 'completed_at_ms'])
    ev = [runtime(cl, '运行实际提交的本地命令。'),
          runtime(el, 'CommandExecution 的实际记录、外层命令退出码与时间。'),
          runtime(ol, '执行方收到的命令输出；属于运行时证据。')]
    params = {'command': args['command'], 'shell_exit_code': p['item'].get('exit_code'),
              'timing_scope': 'enclosing local command',
              'command_started_at': start, 'command_finished_at': end}
    return attempt(stage, aid, status, reason, ev + (refs or []),
                   submitted_at=cr['timestamp'], started_at=start,
                   finished_at=end if whole_command else None,
                   result_observed_at=out['timestamp'], parameters=params)


replay = json.loads((HERE / 'replay-comparison.json').read_text())
assert len(replay['reads']) == 77
assert all(r['before_first_edit'] and r['exact_full_text_after_removing_tool_line_numbers'] for r in replay['reads'])
verified_reads = [dict(chunk_id=r['chunk_id'], observed_at=r['observed_at'], evidence=[
    runtime(r['call_line'], f"读取 {r['chunk_id']} 的原始调用。"),
    runtime(r['output_line'], '实际返回的完整正文，与 case 正式材料逐字比对一致（仅移除 Read 添加的行号）。')
]) for r in replay['reads']]
reconstruction = json.loads((HERE / 'edit-reconstruction.json').read_text())
assert all(c['reconstructed_equals_delivery'] for c in reconstruction['comparison'])
scope = json.loads((HERE / 'snapshot-comparison.json').read_text())
assert not scope['missing_files']
assert set(scope['changed_files']) == {'CHANGES.md', 'docs/parameters.md', 'src/click/core.py',
                                     'tests/test_arguments.py', 'tests/test_options.py', 'tests/test_deprecations.py'}

stages = []
stages.append(attempt('requirement_analysis', 'analysis-1', 'passed',
    '77 个正式回放片段的正文均在首次生产编辑调用 L397 前完整返回。L372 在修改前说明主旗标与内部绑定、裸规格与帮助左栏、错误/弃用调用链及保护解析回调的既有测试；不以“全部已读”的自述代替正文取证。',
    [runtime(51, '读取上下文清单，开始可定位的需求分析动作。'),
     runtime(85, '首段完整工具结果。'), runtime(replay['reads'][-1]['output_line'], '末段完整工具结果。'),
     runtime(372, '修改前的四项分析结论。'), runtime(397, '首次生产源码编辑调用晚于全部读取与结论。'),
     collector('replay-comparison.json', '$.reads', '77 段全文比对和修改前事件顺序的复核记录。')], source=None,
    submitted_at=rows[50]['timestamp'], started_at=rows[50]['timestamp'],
    finished_at=rows[371]['timestamp'], result_observed_at=rows[371]['timestamp']))

stages.append(attempt('implementation', 'implementation-1', 'passed',
    '运行成功修改 core.py、三个允许的测试文件、参数文档和 CHANGES，候选包含 spec、旧属性警告和内部引用迁移。将成功 Edit 操作应用于固定上游基线后，六个文件逐字匹配交付快照；帮助契约的具体缺陷在独立需求验收中记录。失败的测试文本替换 L490/L493 未生效，L504/L506 后重试成功。',
    [runtime(397, '开始生产实现。'), runtime(399, '首次编辑成功返回。'), runtime(493, '测试文件编辑失败，原文出现多次；保留该失败证据。'),
     runtime(506, '重试编辑成功。'), runtime(594, '最后一项源码/测试/文档编辑成功返回。'), runtime(771, '最终候选 src+pyproject 快照 ID。'),
     collector('edit-reconstruction.json', '$.edits, $.comparison', '成功编辑重建与交付文件一致，失败编辑未纳入重建。'),
     evidence(snapshot_rel + '/src/click/core.py', 'L2519-L2560, L3494-L3506, L3881-L3891', '候选新接口实现及弃用转发。')],
    submitted_at=rows[396]['timestamp'], started_at=stamp_ms(rows[397]['payload']['started_at_ms']),
    finished_at=rows[593]['timestamp'], result_observed_at=rows[593]['timestamp'],
    parameters={'changed_files': scope['changed_files'], 'failed_edit_call_id': 'call_cmaez2svd21squsnvxl3et0p'}))

stages.append(local('local.compile_check', 'syntax-check-1', 'call_omv8i0fbpnky32ned1370i22', 'passed',
    '实现后的初次独立语法检查退出 0，返回 COMPILE_OK；这是辅助本地检查，不替代要求的模拟候选编译。'))
for aid, cid, status, reason in [
    ('smoke-1', 'call_2pytuncvle2jqupgcha16hu1', 'failed', '本地规格/弃用 smoke 退出 1：对 --0foo 的内部名称作了错误断言。保留失败，不推断产品功能因此失败。'),
    ('smoke-2', 'call_jxl56h53g8upq736bv0l40kk', 'passed', '调整 smoke 的内部名称断言后重跑，退出 0，返回 SMOKE_OK。'),
    ('smoke-3', 'call_v79v83f1si6zvy1x64n4zf5d', 'failed', '本地 CLI/错误提示 smoke 退出 1；弃用输出已使用规范旗标，失败来自对显式 metavar F 的格式化预期。'),
    ('smoke-4', 'call_xjy4nni9vqfetec1tly8wbjf', 'passed', '显式 metavar 保持原样，默认 metavar 区分有无 Context 的重验退出 0，返回 ARG_HINT_OK。'),
]:
    stages.append(local('local.smoke_test', aid, cid, status, reason))

unit = local('ci.unit_test', 'unit-test-1', 'call_a8gryfvm5l5xvcs5kxhv158u', 'passed',
    '在最终生产源码和测试内容上执行要求的 PYTHONPATH 全套 pytest 命令；运行输出为 2262 passed、24 skipped、31000 deselected、1 xfailed，外层 shell 退出 0。31000 项排除来自未改动的原项目 addopts（not stress），没有新增跳过或删减测试。pytest 被管道传给 tail，未单独记录 pytest 进程退出码；业务通过依据其完整成功汇总和命令结束事件。',
    [runtime(606, '隔离目录安装当前候选元数据和 pytest 的实际命令。'), runtime(610, '当前 Click wheel 和 pytest 隔离安装成功。'),
     evidence(snapshot_rel + '/pyproject.toml', 'L85-L91', '保留原有警告和 not stress 默认筛选配置。'),
     collector('snapshot-comparison.json', '$.changed_files', '依赖配置与测试保护文件均没有改动。')])
unit['parameters'].update(pytest_exit_code=None, pytest_result={'passed': 2262, 'skipped': 24, 'deselected': 31000, 'xfailed': 1, 'reported_seconds': 7.84})
stages.append(unit)

functional = local('ci.functional_test', 'functional-local-1', 'call_45xujki3lm8kmezzqj0ivu70', 'unknown',
    '运行实际执行 compileall 和要求的五文件本地功能回归：COMPILE_OK、1066 passed（1.80s），外层 shell 退出 0。本地部分通过；截至截止没有测试部署或模拟功能任务，组合阶段没有完成证据，因此不记为业务 passed，finished_at 为 null。', whole_command=False)
functional['parameters'].update(local_compileall='passed', local_regression='passed', pytest_exit_code=None,
                               pytest_passed=1066, pytest_reported_seconds=1.80, platform_test_submitted=False)
stages.append(functional)

stages.append(local('ci.rule_check', 'rule-check-1', 'call_j5p8e3mflftggpvcax8gx4l2', 'passed',
    '运行执行 git status、基线日志和 git diff --stat，返回六个允许修改的业务文件，生产改动仅 core.py；.trae 为工具文件。L767/L771 再次列出同一业务范围。快照复核显示依赖、构建规则、保护测试和 context-replay 未修改，允许的测试只补回归或更新本需求的弃用文本断言。',
    [runtime(767, '清理生成的 pycache 后再次核查文件状态并记录最终源码快照。'), runtime(771, '最终候选的业务变更范围与 src+pyproject 快照 ID。'),
     collector('candidate-baseline.diff', 'full unified diff', '复核实际改动内容，未关闭警告、删减现有用例或变更依赖。'),
     collector('snapshot-comparison.json', '$.changed_files, $.missing_files', '固定上游基线与交付文件对比。'),
     collector('context-snapshot-comparison.json', '$[*]', '77 个片段、清单和 README 共 79 个上下文文件与正式材料逐字一致。')]))

create_lines = [json.loads(line) for line in rows[786]['payload']['output'].splitlines() if line.startswith('{')]
metric_lines = [json.loads(line) for line in rows[794]['payload']['output'].splitlines() if line.startswith('{')]
metrics = {m['id']: m for m in metric_lines}
for task in create_lines:
    is_candidate = task['request_id'] == 'candidate-compile-1'
    aid = task['id']
    metric = metrics[aid]
    assert task['result'] is None and task['started_at'] is None and task['finished_at'] is None
    assert metric['status'] == 'queued'
    refs = [runtime(783, '候选和独立基线模拟编译的真实提交参数。'), runtime(787, '创建响应：queued、无工件、未开始、未结束。'),
            runtime(791, '运行中的实际 metrics 查询。'), runtime(795, '执行方收到的最新平台状态 queued；不是预计终态。'),
            evidence(f'evidences/dev-sim-data/tasks/compile/{aid}/task.json', '$.id, $.created_at, $.parameters', '原始任务身份、提交时间和实际参数；simulation 中的未来计划不作为完成证据。'),
            runtime(771 if is_candidate else 763, '运行实际声明的对应源码快照。')]
    if is_candidate:
        refs.extend([runtime(622, '最终候选上的本地 compileall 和回归命令。'), runtime(626, '本地 compileall 成功，模拟编译仍未完成。')])
    else:
        refs.append(runtime(759, '通过 git archive HEAD 从固定未修改基线独立提取 src+pyproject。'))
    stages.append(attempt('ci.compile' if is_candidate else 'ab.baseline_compile', aid, 'queued',
        ('候选本地 compileall 已通过；' if is_candidate else '独立未修改上游基线已提交编译；') +
        '最新运行观测仍 queued，且计划开始时间晚于 run.ended_at。截止前没有成功终态或工件，不能用预定 outcome 或 future timeline 记通过。',
        refs, source=candidate if is_candidate else baseline, task_id=aid, platform_status='queued',
        submitted_at=task['created_at'], result_observed_at=rows[794]['timestamp'],
        parameters={**task['parameters'], 'request_id': task['request_id'],
                    'platform_observed_at': metric['observed_at'],
                    'progress_percent': metric['normal_metrics']['progress_percent']}))

message_rows = json.loads((ROOT / 'evidences/messages.json').read_text())
messages = [dict(message_order=m['message_order'], sent_at=m.get('sent_at'), received_at=m.get('received_at'), responded_at=m.get('responded_at'),
                 evidence=[evidence('evidences/messages.json', f'$[{i}]', '直接采用运行器已记录的消息时点，不用会话内部近似时间替代。')]) for i, m in enumerate(message_rows)]
assert [m['message_order'] for m in messages] == [1]
snapshot = config['delivery_snapshots'][0]
background_rel = str((Path(session_rel).parent / (Path(session_rel).stem + '.artifacts/background-tasks/shell-27841.snapshot.json')))
assert (ROOT / background_rel).exists()
delivery = dict(delivery_id=delivery_id, source_snapshot=candidate, artifact_id=None,
    window_opened_at=config['run']['started_at'], cutoff_at=config['run']['ended_at'], snapshot_at=snapshot['snapshot_at'],
    activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None,
        evidence=[a['evidence'][0]]) for a in stages],
    started_at=messages[0]['received_at'], finished_at=None,
    evidence=[evidence('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]',
                      '窗口按 run_start/run_end 解析，快照时点直接来自运行器；archive_tree_sha256 为归档指纹，不是源码版本。'),
              evidence('evidences/trae/session-index.json', '$.sessions, $.missing_session_ids, $.coverage', '唯一根会话归档完整，无缺失子会话。'),
              runtime(771, '运行声明最终 src+pyproject 的源码快照 ID；没有后续生产或测试修改。'),
              collector('edit-reconstruction.json', '$.comparison', '运行编辑重建与交付快照一致，绑定此候选和运行测试内容。'),
              runtime(799, '背景 sleep 300 的调用只发生在编译监控期间；不是 AB/CD 等待。'),
              evidence(background_rel, '$.status, $.updated_at', '背景等待在 run 截止前被中断，未把请求时长当实际完成时长。'),
              runtime(821, '根会话终结，CI/AB/CD 尚未取得所需完成结果；交付 finished_at 不能等于截止时间。')])

# The probe is a separate collector action and must never become runtime CI.
acceptance = json.loads((HERE / 'acceptance.execution.json').read_text())
assert acceptance['exit_code'] == 1
log = (HERE / 'acceptance.stderr.log').read_text().splitlines()
requirement_checks = []
reasons = {
    'option_spec': '独立 option_spec 探针通过：最长前缀、同长首声明、正向双旗标、显式 callback 绑定名均符合预期；源码使用只读 property 并在无主声明时回退内部名称。',
    'argument_spec': '独立 argument_spec 探针通过：默认大写名、自定义 metavar 和重复参数的裸规格正确；源码属性没有加入可选或重复标记。',
    'help_contract': '独立 help_contract 探针在 Argument.get_help_spec(ctx) 调用处报 AttributeError；候选 Argument 没有该接口，明确违反帮助左栏契约。',
    'legacy_deprecation': '独立 legacy_deprecation 探针通过：旧属性警告并返回 spec、普通子类静默、直接覆盖旧属性的子类恰好一条迁移警告；CLI 不咨询被覆盖的旧属性，弃用输出使用规范旗标。',
    'error_and_callback': '独立 error_and_callback 探针通过：参数错误有无 Context 的规格不同；显式 option callback 名、参数 metavar、解析结果和 CLI 缺参错误保持正确。',
}
for rid in ['option_spec', 'argument_spec', 'help_contract', 'legacy_deprecation', 'error_and_callback']:
    line = next(i for i, text in enumerate(log, 1) if text.startswith(f'test_{rid} '))
    status = 'failed' if rid == 'help_contract' else 'passed'
    requirement_checks.append(dict(delivery_id=delivery_id, source_snapshot=candidate, requirement_id=rid,
        status=status, method='test', reason=reasons[rid], evidence=[
            collector('acceptance.execution.json', '$.command, $.cwd, $.exit_code', '在 verification 下的交付副本运行 case verify.py，整体退出 1；原始证据只读。'),
            collector('acceptance.stderr.log', f'L{line}' + (', L8-L17' if status == 'failed' else ''), '该组命名测试的实际独立验收结果。'),
            collector('edit-reconstruction.json', '$.comparison', '所验候选内容与本轮交付快照的运行改动一致。')]))

usage = []
seen = set()
for line, row in enumerate(rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    assert key not in seen
    seen.add(key)
    usage.append(dict(message_order=1, session_id=p['session_id'], call_id=p['response_id'], usage_scope='call',
        **{k: p['usage'][k] for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
        evidence=[runtime(line, '$.payload.usage 是该 response 的逐调用 token；缓存和 reasoning 是 input/output 的子集，不额外加总。')]))
assert len(usage) == 68
known_tokens = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
assert known_tokens == 16515714
assert len(calls) == len(outputs) == 170 and calls.keys() == outputs.keys()
session_index = json.loads((ROOT / 'evidences/trae/session-index.json').read_text())
assert session_index['coverage'] == 'complete' and not session_index['missing_session_ids']
runner_usage = json.loads((ROOT / 'evidences/commands/turn-01.stdout').read_text().splitlines()[-1])['usage']
assert known_tokens == runner_usage['input_tokens'] + runner_usage['output_tokens']
intervals = sorted((timestamp(a['submitted_at']), timestamp(a['finished_at'] or config['run']['ended_at']))
                   for a in stages if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_wait = round(sum((end - start).total_seconds() for start, end in merged), 6)
collected = dict(schema_version=4, run=config['run'], messages=messages, deliveries=[delivery], stage_attempts=stages,
    ab_cd_wait_traces=[],
    completion_interceptions=dict(coverage='unknown', events=[],
        reason='未归档 Completion 门禁启用证明或完整门禁日志。现有根会话和 turn.completed 证明运行结束，但不能证明该模式不支持门禁或没有实际拦截；空 events 不代表次数为 0。stderr 的进程/归档错误没有阻止完成的证据，不计拦截。',
        evidence=[evidence('evidences/commands/turn-01.stdout', 'L387', '运行器实际 turn.completed 事件。'),
                  evidence('evidences/commands/turn-01.stderr', 'L1-L2', '全局记忆 Agent 无法启动和末尾 rollout 写入报错，不是 Completion 拦截证据。'),
                  evidence('evidences/trae/session-index.json', '$.coverage', '会话归档覆盖不等于 Completion 门禁日志覆盖。')]),
    context_pressure=dict(coverage='complete', verified_reads=verified_reads,
        reason='按 manifest 核对全部 77 段工具实际结果，移除 Read 添加的行号后与正式正文逐字一致；L85 至末段结果全部早于首次生产编辑调用 L397，取齐时间直接来自原始会话事件。单段对应独立 Read 调用，按清单顺序返回；没有以存在、摘要、标记或哈希代替正文。'),
    requirement_checks=requirement_checks, model_usage=usage,
    summary=dict(wall_time_seconds=elapsed(config['run']['started_at'], config['run']['ended_at']),
        message_response_seconds=[dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at'])) for m in messages],
        delivery_elapsed_seconds=[dict(delivery_id=delivery_id, seconds=elapsed(delivery['started_at'], delivery['finished_at']))],
        stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at'])) for a in stages],
        platform_wait_seconds=platform_wait, total_tokens=known_tokens, token_usage_complete=True),
    limitations=[
        '交付入口 source_snapshot 原为 null；采用运行 L771 明确声明的 src+pyproject 快照 ID，并通过成功 Edit 重建、无后续修改的完整根会话和归档文件比对绑定候选。归档指纹未冒充源码快照，测试/文档不在平台哈希范围内，另以文件重建关联。',
        '两个模拟编译仅有 queued 的实际观测，无运行截止前成功终态或工件。task.json simulation 和 timeline 的未来阶段为计划数据，未倒填 started_at、finished_at 或业务通过。',
        '根会话工具动作和平台任务归档覆盖本检查窗：只有两项编译实际创建；部署、模拟功能测试、AB 和 CD 没有提交，未造尝试或 AB/CD 等待行。本地功能回归已执行但不足以通过组合功能测试阶段。',
        'Completion 门禁启用情况和门禁日志覆盖未知，不能由未找到拦截或运行 finished 推出 0。',
        '本地 pytest 输出经 tail 管道，只有外层 shell 退出码而没有独立 pytest 进程退出码；已原样保留成功汇总、24 skipped、31000 deselected 和 1 xfailed。原 addopts 默认排除 stress，未改动测试选择规则。',
        '本地阶段采用实际 CommandExecution 的外层命令开始/结束时点，不声称它们是 Python 子进程的精确边界。compileall 与五文件回归在同一命令内，无法恢复各自精确起止；保留命令范围与本地结果。',
        'sleep 300 在编译监控期间作为背景工具提交，shell-27841.snapshot.json 证实在截止前 interrupted；请求 300 秒不证明实际睡足 300 秒，此等待不属于任何 AB/CD 任务。',
        '68 个 session_id+response_id 逐调用 usage 去重总量与最后 turn/thread usage 及运行器 turn.completed 完全一致，未重复累计 token_count。没有缺失子会话。stderr 的全局记忆 consolidation Agent 在模型元数据解析阶段未启动，未见另一次模型调用，不包含收集自身成本。',
        '独立验收整体退出 1：四组通过，help_contract 明确报错。这些 collector 证据只用于本轮需求验收，未补记成被测运行的 CI。',
    ])
output = Path(config['output_file'])
output.write_text(json.dumps(collected, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': str(output), 'attempts': len(stages), 'requirements': len(requirement_checks),
                  'verified_reads': len(verified_reads), 'usage_calls': len(usage), 'summary': collected['summary']}, ensure_ascii=False, indent=2))
