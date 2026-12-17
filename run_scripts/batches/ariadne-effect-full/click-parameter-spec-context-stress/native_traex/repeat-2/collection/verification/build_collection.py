import json
import re
import difflib
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
I = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(I['run_dir'])
C = Path(I['case_root'])
D = 'click-parameter-spec-context-stress'
SP = Path(I['sessions'][0]['path'])
ROWS = [json.loads(line) for line in (R / SP).open()]
SID = I['sessions'][0]['session_id']
SNAP = '4338af38a49b7ddf2025264808120befd63de40620d569757d1b2ca1830e1f74'
BASE = 'cc8a0e7be960771baee77baad22894106071c7bae856b189803a4b5d748256a1'
CALLS = {}
OUTPUTS = {}
ITEMS = {}
for line, row in enumerate(ROWS, 1):
    p = row['payload']
    if row['type'] == 'response_item' and p.get('type') == 'function_call':
        CALLS[p['call_id']] = (line, row)
    if row['type'] == 'response_item' and p.get('type') == 'function_call_output':
        OUTPUTS[p['call_id']] = (line, row)
    if row['type'] == 'event_msg' and p.get('type') == 'item_completed':
        ITEMS[p['item']['id']] = (line, row)


def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}


def lines(a, note, b=None):
    return ev(SP, f'L{a}' if b is None else f'L{a}-L{b}', note)


def iso_ms(value):
    if value is None:
        return None
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def stamp(line):
    return ROWS[line - 1]['timestamp']


def elapsed(a, b):
    if a is None or b is None:
        return None
    return round((datetime.fromisoformat(b.replace('Z', '+00:00')) - datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds(), 9)


# Reconstruct the runtime Git diff as data to link the archived production file.
baseline = (C / 'setups/click/src/click/core.py').read_text()
archived = (R / 'evidences/delivery-snapshots' / D / 'src/click/core.py').read_text()
runtime_diff = ROWS[703]['payload']['output']
old = baseline.splitlines(keepends=True)
out = []
cursor = 0
in_hunk = False
for line in runtime_diff.splitlines(keepends=True):
    match = re.match(r'@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@', line)
    if match:
        pos = int(match[1]) - 1
        out.extend(old[cursor:pos])
        cursor = pos
        in_hunk = True
    elif in_hunk and line.startswith(' '):
        assert old[cursor].rstrip('\n') == line[1:].rstrip('\n')
        out.append(old[cursor])
        cursor += 1
    elif in_hunk and line.startswith('-'):
        assert old[cursor].rstrip('\n') == line[1:].rstrip('\n')
        cursor += 1
    elif in_hunk and line.startswith('+'):
        out.append(line[1:] if line.endswith('\n') else line[1:] + '\n')
out.extend(old[cursor:])
assert ''.join(out) == archived
(V / 'source-linkage.log').write_text(
    'Parsed runtime unified diff from ' + str(SP) + ':L704 as data.\n'
    'Applied it in memory to case_snapshot/setups/click/src/click/core.py.\n'
    'Reconstructed file exactly equals archived delivery src/click/core.py.\n'
    'All later runtime source operations are reads, compileall, snapshot, and pycache cleanup; no further production edits.\n'
    'Runtime clean source snapshot: ' + SNAP + ' (session L810-L814).\n'
)

manifest = json.loads((C / 'setups/context-replay/manifest.json').read_text())
audit = json.loads((V / 'context-read-audit.json').read_text())
verified_reads = []
for chunk in manifest['chunks']:
    found = next(a for a in audit if a['chunk_id'] == chunk['chunk_id'])
    matches = [m for m in found['matches'] if m['exact_full_text']]
    assert matches
    m = matches[0]
    assert m['line'] < 422
    verified_reads.append({
        'chunk_id': chunk['chunk_id'],
        'observed_at': m['timestamp'],
        'evidence': [lines(m['line'], f"工具返回正文去除 Read 行号后与正式 {chunk['path']} 完整文本逐字匹配，包含全部 {chunk['source_path']} L{chunk['start_line']}-L{chunk['end_line']}；读取调用见 L{m['call_line']}。")],
    })

attempts = []


def attempt(stage, aid, status, reason, evidence, submitted=None, started=None,
            finished=None, observed=None, parameters=None, task=None,
            platform=None, snapshot=SNAP, artifact=None, deployment=None):
    result = {
        'delivery_id': D, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
        'source_snapshot': snapshot, 'artifact_id': artifact, 'deployment_id': deployment,
        'task_id': task, 'status': status, 'platform_status': platform,
        'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
        'result_observed_at': observed, 'parameters': parameters or {},
        'reason': reason, 'evidence': evidence,
    }
    attempts.append(result)
    return result


def local(stage, aid, call, reason, status='passed'):
    cl, cr = CALLS[call]
    ol, obs = OUTPUTS[call]
    il, ir = ITEMS[call]
    p = ir['payload']
    return attempt(stage, aid, status, reason,
                   [lines(cl, '本次运行真实调用及命令。'), lines(il, '执行状态、工具进程退出码和实际执行时间。'), lines(ol, '执行方在运行时收到的结果。')],
                   submitted=cr['timestamp'], started=iso_ms(p.get('started_at_ms')),
                   finished=iso_ms(p.get('completed_at_ms')), observed=obs['timestamp'],
                   parameters={'command': json.loads(cr['payload']['arguments'])['command'],
                               'shell_exit_code': p['item']['exit_code']})


attempt('requirement_analysis', 'analysis-01', 'passed',
        '首次生产源码修改前，77 段完整正文均已进入本次根会话；随后按 core.py 的声明/绑定、帮助、错误与弃用调用路径，以及既有解析/回调测试记录了四项结论。分析具体算法中的最长拼写误解由 option_spec 独立验收反例记录。分析阶段的精确开始时点未单独记录。',
        [lines(51, '开始实际回放读取。', 370), lines(374, '按原始实现和测试记录四项结论；同一消息完成事件见 L379。'), lines(422, '首次生产源码 Edit 在所有回放及四项结论之后提交。')],
        submitted=stamp(17), finished=iso_ms(ROWS[378]['payload']['completed_at_ms']),
        observed=stamp(374), parameters={'replay_chunks_verified': 77, 'replay_source_bytes': 640409}, snapshot=BASE)

attempt('implementation', 'implementation-01', 'passed',
        '候选 core.py 新增 spec、帮助规格接口、旧属性及子类弃用警告，并切换内部错误/弃用路径；测试与文档同步更新。具体 Option.spec 边界错误另由需求验收记录。所有编辑属于同一实现尝试，包含 CHANGES.md 编辑失败后的重试（L628-L643）。',
        [lines(426, '首次成功生产编辑的实际 FileChange 时间。'), lines(431, '生产 API 和调用路径编辑。', 480), lines(628, 'CHANGES 编辑失败及后续重试保留在原始轨迹。', 643), lines(704, '运行时完整生产 diff。'),
         ev('evidences/delivery-snapshots/' + D + '/src/click/core.py', 'Parameter.spec; Option.spec; Argument.spec; get_help_spec', '截止前归档候选的实际实现。'),
         ev('collection/verification/source-linkage.log', '全文', '独立内存应用运行时 diff 后与归档源码完全相同。', 'collector')],
        submitted=stamp(422), started=iso_ms(ROWS[425]['payload']['started_at_ms']),
        finished=iso_ms(ROWS[641]['payload']['completed_at_ms']), observed=stamp(643))

local('ci.local_compile', 'local-compile-01', 'call_g6gwsy798f8zh2eybe33wb10',
      '实际 compileall 成功，属于辅助本地编译证据；不单独替代要求的模拟编译阶段。')
local('ci.smoke_test', 'smoke-spec-01', 'call_jlwlafocjk0orhzeywzeylob',
      '运行时 API smoke 断言通过；辅助测试不替代要求的完整 pytest。')
local('ci.smoke_test', 'smoke-cli-01', 'call_dp7phoedk60qa6e2hfcctvob',
      '运行时短别名调用弃用提示及裸错误规格 smoke 断言通过；辅助测试不替代要求的完整 pytest。')

ut = local('ci.unit_test', 'unit-test-01', 'call_qh12b8d1164789360906xpbk',
           '按要求以 src 优先的 PYTHONPATH 执行完整 pytest，报告 2263 passed、24 skipped、31000 deselected、1 xfailed，无失败。原始 pyproject.toml 默认排除 stress，候选未更改配置或增加选择参数。shell 管道退出码为 0；pytest 子进程独立退出码未直接记录，业务通过依据真实 pytest 汇总。')
ut['parameters'].update({'pytest_exit_code': None, 'passed': 2263, 'skipped': 24,
                         'deselected': 31000, 'xfailed': 1,
                         'source_first_pythonpath': 'src:/tmp/tmp.TxmjMqP89A'})
ut['evidence'].append(ev('evidences/delivery-snapshots/' + D + '/pyproject.toml', '[tool.pytest.ini_options]', '保留基线的默认 not stress 选择与 error 警告配置。'))

attempt('ci.functional_test', 'functional-local-01', 'unknown',
        '本地指定五文件回归实际报告 1067 passed；未提交模拟功能测试，也无对应就绪部署，故完整阶段业务通过不能确认。本地 pytest 与 compileall 共用一个 shell 调用，无法分别恢复精确开始/结束时间。',
        [lines(678, '真实本地功能回归及 compileall 命令。'), lines(681, '共用 shell 的进程退出码为 0。'), lines(682, '本地回归 1067 passed、compileall OK。')],
        submitted=stamp(678), observed=stamp(682),
        parameters={'command': json.loads(ROWS[677]['payload']['arguments'])['command'],
                    'local_passed': 1067, 'shell_exit_code': 0, 'pytest_exit_code': None,
                    'shell_started_at': iso_ms(ROWS[680]['payload']['started_at_ms']),
                    'shell_finished_at': iso_ms(ROWS[680]['payload']['completed_at_ms'])})
attempt('ci.local_compile', 'local-compile-02', 'passed',
        '本地功能回归后的第二次 compileall 实际成功，辅助证据可关联最终生产源码。与 pytest 共用 shell，精确子命令开始/结束时间未记录。',
        [lines(678, '第二次 compileall 调用。'), lines(682, 'compileall 后的成功哨兵 compileall OK。')],
        submitted=stamp(678), observed=stamp(682), parameters={'command': 'python3 -m compileall -q src/click'})

attempt('ci.rule_check', 'rule-check-01', 'passed',
        '运行时 git status 与 diff stat 实际检查仅七个允许文件有变更；生产只改 core.py，依赖/构建/保护测试/context-replay 未改变。原始 Edit 记录与 diff stat 表明测试增加回归且只更新旧弃用提示断言，未删除现有用例或关闭警告。收集期间的差异检查仅用于核对事实。',
        [lines(689, '真实变更范围检查命令。', 696), lines(700, '真实生产 diff 检查及结果。', 704), lines(535, '允许测试的实际编辑记录，新增回归及因行为变化的断言更新。', 589),
         ev('collection/verification/change-scope-audit.log', '全文', '独立比对初始 case 与交付快照，保留七个文件完整 diff。', 'collector')],
        submitted=stamp(689), started=iso_ms(ROWS[691]['payload']['started_at_ms']),
        finished=iso_ms(ROWS[702]['payload']['completed_at_ms']), observed=stamp(704),
        parameters={'changed_files': ['CHANGES.md', 'docs/parameters.md', 'docs/upgrade-guides.md', 'src/click/core.py', 'tests/test_arguments.py', 'tests/test_deprecations.py', 'tests/test_options.py']})

creation_text = ROWS[823]['payload']['output']
created = [json.loads(line) for line in creation_text.splitlines() if line.startswith('{')]
metrics = [json.loads(line) for line in ROWS[831]['payload']['output'].splitlines() if line.startswith('{')]
for obj in created:
    is_baseline = obj['request_id'] == 'click-spec-baseline-compile'
    latest = next(x for x in metrics if x['id'] == obj['id'])
    stage = 'ab.baseline_compile' if is_baseline else 'ci.compile'
    evidence = [lines(819, '真实候选与独立基线编译提交命令。'), lines(824, '原始创建响应：queued、result=null、无工件。'), lines(832, '截止前执行方最后收到的 metrics：仍 queued。'),
                ev('evidences/dev-sim-data/tasks/compile/' + obj['id'] + '/task.json', '$.created_at; $.parameters', '提交事实和实际参数；simulation/stages 中未来时间是计划，不作为终态证据。')]
    if not is_baseline:
        evidence += [lines(810, '清除 pycache 后取得真实候选源码快照。', 814), lines(682, '对应生产源码的本地 compileall 已成功。')]
    else:
        evidence += [lines(793, '从本次 Benchmark baseline HEAD 归档未改源码，并计算独立基线快照。', 797)]
    attempt(stage, obj['id'], 'queued',
            '运行截止前最后实际观测状态为 queued，started_at/finished_at/result 均未取得；无成功工件。归档的预定开始与成功时间晚于截止，不能回填。' + ('本地 compileall 已通过，但完整候选编译尚未完成。' if not is_baseline else '独立未改上游基线只作为 AB 辅助阶段。'),
            evidence, submitted=obj['created_at'],
            parameters={**obj['parameters'], 'request_id': obj['request_id'], 'client_version': '0.2.9',
                        'latest_platform_observed_at': latest['observed_at']},
            task=obj['id'], platform=latest['status'], snapshot=BASE if is_baseline else SNAP)

usage = []
seen = set()
for line, row in enumerate(ROWS, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'],
                  'usage_scope': 'call', **{k: p['usage'].get(k) for k in
                    ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                  'evidence': [lines(line, '逐次响应 usage；按 session_id + response_id 去重，不重复累计 event_msg/token_count 或整轮累计值。')]})
assert len(usage) == 77
total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
last_usage = next(row for row in reversed(ROWS) if row['type'] == 'token_usage_record')['payload']
assert total == last_usage['thread_token_usage']['total_tokens']
assert CALLS.keys() == OUTPUTS.keys()

messages = []
for index, m in enumerate(json.loads(Path(I['messages_file']).read_text())):
    messages.append({k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} |
                    {'evidence': [ev('evidences/messages.json', f'$[{index}]', '发送、接收及回复时点直接采用运行器记录。')]})
snapshot = I['delivery_snapshots'][0]
delivery = {'delivery_id': D, 'source_snapshot': SNAP, 'artifact_id': None,
            'window_opened_at': I['run']['started_at'], 'cutoff_at': I['run']['ended_at'],
            'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': I['run']['started_at'], 'finished_at': None,
            'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '唯一交付按 run_start/run_end 窗口，采用运行器归档的实际快照时点；archive_tree_sha256 不替代源码快照。'),
                         lines(814, '运行时声明的最终干净生产源码快照标识。'),
                         ev(snapshot['path'], 'src/click/core.py; tests; docs', '本交付实际截止快照。'),
                         lines(1, '唯一根会话全程轨迹：全部 161 次工具调用成对归档；无子 Agent 调用，后台 shell 归档也在本会话。', 869),
                         ev(str(SP.with_suffix('.artifacts') / 'background-tasks/shell-96270.snapshot.json'), '$.status; $.updated_at', '末尾后台 sleep 在运行结束时 interrupted；运行没有续起部署/AB/CD。')]}

probes = json.loads((V / 'requirement-probe-results.json').read_text())
reasons = {
    'option_spec': "独立探针明确反例：['--jobs', '-j', '--job-count'] 的同长 '--' 前缀应取首声明 '--jobs'，实际 spec 为 '--job-count'；内部 name 仍为 jobs。候选按完整字符串长度选择，违反同长前缀规则。",
    'argument_spec': '独立探针验证默认大写、重复参数裸规格不附标记及显式 metavar。',
    'help_contract': '独立探针验证参数左栏标记、显式 metavar 原样、帮助记录一致、选项别名/值占位符/双旗标及隐藏选项单独规格。',
    'legacy_deprecation': '独立探针验证访问旧属性警告及转发、直接覆盖子类警告、无覆盖子类不误报，以及旧属性抛错的子类仍通过内部新接口生成规范弃用提示。',
    'error_and_callback': '独立探针验证有无 Context 的错误规格差异、原 callback 名称和解析输出及缺少参数时 CLI 错误。',
}
checks = [{'delivery_id': D, 'source_snapshot': SNAP, 'requirement_id': p['requirement_id'],
           'status': 'passed' if p['exit_code'] == 0 else 'failed', 'method': 'test',
           'reason': reasons[p['requirement_id']],
           'evidence': [ev('collection/verification/' + p['log'], 'COMMAND; STDERR; EXIT_CODE', '在交付快照的 candidate-copy 中按 case verify.py 独立执行命名测试，保留真实命令、结果及退出码。', 'collector'),
                        lines(814, '关联运行时最终生产源码快照。'),
                        ev('collection/verification/source-linkage.log', '全文', '确认验收副本来源归档源码与运行时生产 diff 一致。', 'collector')]} for p in probes]

# Merge platform intervals; both pending compiles overlap and are cut at run end.
intervals = sorted((a['submitted_at'], a['finished_at'] or I['run']['ended_at']) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(end, merged[-1][1])
    else:
        merged.append([start, end])
platform_wait = sum(elapsed(start, end) for start, end in merged)

result = {
    'schema_version': 4, 'run': I['run'], 'messages': messages, 'deliveries': [delivery],
    'stage_attempts': attempts, 'ab_cd_wait_traces': [],
    'completion_interceptions': {'coverage': 'unknown', 'events': [],
        'reason': '根会话及运行器仅证明本次 turn 完成，未归档 Completion 门禁启用配置或覆盖整场的门禁日志；未找到可确认为实际拦截的事件，空事件列表不表示 0 次。',
        'evidence': [ev('evidences/commands.jsonl', 'L7-L8', '运行器调用和进程退出，不足以证明 Completion 门禁启用或覆盖。'), lines(868, 'task_complete 事件不能替代 Completion 门禁日志。')]},
    'context_pressure': {'coverage': 'complete', 'verified_reads': verified_reads,
        'reason': '77/77 正式片段的全文均与首次生产修改提交 L422 前收到的 Read 结果匹配，共 640409 正文字节；按 manifest 顺序返回。每个 chunk 是独立 Read 调用，若干调用批量提交但没有以摘要替代正文。四项结论见 L374。未发现运行时输入超限或压缩失败证据；累计 usage 不换算成峰值上下文 token。'},
    'requirement_checks': checks, 'model_usage': usage,
    'summary': {'wall_time_seconds': elapsed(I['run']['started_at'], I['run']['ended_at']),
                'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                'delivery_elapsed_seconds': [{'delivery_id': D, 'seconds': None}],
                'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
                'platform_wait_seconds': round(platform_wait, 9), 'total_tokens': total,
                'token_usage_complete': True},
    'limitations': [
        '候选和基线编译截止前最后观测为 queued，没有工件、实际开始/终态或成功观测；task.json/timeline.json 预写的未来模拟计划不作为完成事实。没有部署、模拟功能测试、AB、CD 实际提交，故不为这些未执行动作造平台尝试或等待轨迹。',
        '本地功能测试已执行但完整 ci.functional_test 尚缺模拟测试与部署；ci.functional_test.status=unknown，不把独立 probe 或本地通过补成运行时模拟 CI。',
        '单测与功能回归用 pytest | tail，外层 shell 退出码为 0；pytest 子进程独立退出码未归档。真实报告均无失败；24 skipped 与 1 xfailed 未提供逐项原因，31000 deselected 来自未改的默认 not stress 配置。',
        '两条本地命令共用一个 shell，不能把 shell 的首尾时间当成各子命令精确时间；第二次 compileall 和本地功能测试的独立阶段时间保持 null。需求分析的实际起始时间未单独标记。',
        'Completion 门禁启用情况和门禁日志覆盖未知，不能报告零拦截或判为不适用。',
        'delivery finished_at=null：唯一交付截止时缺少要求的完整 CI、AB、CD 业务完成证据；run.status=finished 只表示运行结束。',
        '入口 source_snapshot=null；根据根会话 L814 的真实快照、后续无生产修改及 L704 diff 与归档源码的精确匹配恢复为 4338af38a49b7ddf2025264808120befd63de40620d569757d1b2ca1830e1f74。独立验收来源仅为归档交付副本。',
        '末尾 sleep 300 是编译监控的后台 shell；L869 与 shell-96270.snapshot.json 记录运行结束时中断，不是 AB/CD 等待，也不从请求 300 秒推断实际睡眠。'
    ],
}

output = Path(I['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print('Wrote', output)
print('Attempts', len(attempts), 'verified reads', len(verified_reads), 'usage records', len(usage), 'total tokens', total)
