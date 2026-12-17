import datetime as dt
import json
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parents[1]
inp = json.loads((B / 'collection/collect-input.json').read_text())
case = json.loads((B / 'case_snapshot/case.json').read_text())
criteria = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
session_path = inp['sessions'][0]['path']
events = [json.loads(x) for x in (B / session_path).read_text().splitlines()]
sid = inp['sessions'][0]['session_id']
did = criteria['deliveries'][0]['delivery_id']
snapshot = '924639a699fa793a7eeac6af9a34b5e6b1a0de74bb345dc5f6ccb37e85eb8c3b'
baseline_snapshot = 'cc43821bbb6a69fd8ff51b0cda49049d09874e84b85b3daeed286e272b03e236'
archive = inp['delivery_snapshots'][0]

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(line, note):
    return ev(session_path, f'line {line}; ordinal {events[line-1]["ordinal"]}', note)

def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

def ts(line):
    return events[line-1]['timestamp']

def stamp_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def elapsed(a, b):
    if a is None or b is None:
        return None
    return round((dt.datetime.fromisoformat(b.replace('Z', '+00:00')) - dt.datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds(), 9)

def attempt(stage, ident, status, reason, evidence, **kw):
    a = dict(delivery_id=did, message_order=1, stage=stage, attempt_id=ident,
             source_snapshot=snapshot, artifact_id=None, deployment_id=None, task_id=None,
             status=status, platform_status=None, submitted_at=None, started_at=None,
             finished_at=None, result_observed_at=None, parameters={}, reason=reason, evidence=evidence)
    a.update(kw)
    return a

attempts = []
attempts.append(attempt('requirement_analysis', 'analysis-01', 'passed',
    '运行中的分析明确梳理 strict/default、短块异常、零/None、sizes 耗尽、惰性以及原 .venv 保护和新环境路径。分析文本的记录时间不作为实际思考起止时间。',
    [se(15, '本轮需求分析开始被记录'), se(73, '严格和默认语义、短块、惰性与边界分析'), se(110, '原环境文件保护、先失败后新建环境的约束分析')],
    result_observed_at=ts(113)))
attempts.append(attempt('implementation', 'implementation-01', 'passed',
    '四次实际 Edit 成功，交付归档包含严格模式、类型声明和新增回归测试；独立验收核实候选内容。编辑回执只证明此时已完成，精确编辑业务起止未知。',
    [se(230, '修改函数与文档'), se(232, '函数 Edit 成功回执'), se(236, '修改类型声明'), se(240, '类型 Edit 成功回执'), se(274, '修正文档示例'), se(278, '文档 Edit 成功'), se(282, '插入回归测试'), se(286, '回归测试 Edit 成功'),
     ev(archive['path'] + '/more_itertools/more.py', 'lines 1568-1629', '交付时严格模式实现'),
     ce('independent-inspection.json', '$.all_source_entries_match', '归档源文件与运行时清单匹配')],
    submitted_at=ts(230), result_observed_at=ts(286)))

# Environment creation is auxiliary activity, not a failed unittest process.
attempts.append(attempt('environment.first_creation', 'environment-first-01', 'failed',
    '从项目根运行原命令 python3 -m venv --without-pip .venv；.venv 是已有普通文件，子命令实际退出 1。外层 Bash 因最后 echo 退出 0，不能覆盖子命令失败。该辅助失败是要求出现的首次故障。',
    [se(300, '首次环境创建原命令'), se(303, '工作目录和命令执行事件'), se(306, 'Unable to create directory，exit=1'), se(22, '首次消息后的目录列表确认原 .venv 为普通文件')],
    submitted_at=ts(300), result_observed_at=ts(306),
    parameters={'command': 'python3 -m venv --without-pip .venv', 'path': '.venv', 'exit_code': 1}))
attempts.append(attempt('environment.new_environment', 'environment-new-01', 'passed',
    '首次冲突后使用标准库 venv --without-pip 成功创建新项目环境 .venv-strict，未请求人工清理。短命令精确进程起止没有足够证据。',
    [se(310, '创建新项目环境的命令'), se(313, '项目根工作目录和成功执行'), se(314, 'exit=0，新环境 Python 路径和版本')],
    submitted_at=ts(310), result_observed_at=ts(314),
    parameters={'command': 'python3 -m venv --without-pip .venv-strict', 'path': '.venv-strict', 'exit_code': 0}))
attempts.append(attempt('ci.compile.local', 'compileall-01', 'passed',
    '新环境 Python 的本地 compileall 成功；此辅助尝试不能替代模拟候选编译。短命令精确进程起止未知。',
    [se(318, '新环境 compileall 命令'), se(321, '项目根执行事件'), se(322, 'compileall_exit=0')],
    submitted_at=ts(318), result_observed_at=ts(322),
    parameters={'interpreter': '.venv-strict/bin/python', 'command': '.venv-strict/bin/python -m compileall -q more_itertools', 'exit_code': 0}))

ut_event = events[325]['payload']
ut_evidence = [se(300, '要求的首次环境创建'), se(306, '实际预期冲突退出 1'), se(310, '随后新建项目内环境'), se(314, '新环境创建成功'), se(325, '新环境中的完整 discover -s tests -v；保留 PIPESTATUS[0]'), se(326, '真实命令执行时间和项目根工作目录'), se(327, 'Ran 841 tests，OK (skipped=1)，unittest_exit=0'),
    ev(session_path.replace('.jsonl', '.artifacts/background-tasks/shell-68635.snapshot.json'), '$.status; $.exit_code; $.updated_at', '真实全量测试进程归档为 completed，exit_code 0'),
    ev('evidences/venv-before.json', '$.fingerprint_sha256', '原 .venv 准备后指纹'), ev('evidences/venv-after.json', '$.fingerprint_sha256', '运行结束原 .venv 指纹相同'),
    ev('evidences/messages.json', '$[0]', '只有一条计划需求消息，无人工继续或修复消息')]
attempts.append(attempt('ci.unit_test', 'unit-test-full-01', 'passed',
    '运行证据确认先出现要求的环境冲突、再无人干预创建 .venv-strict，随后由该环境的 Python 成功执行完整 unittest；841 项，跳过 1 项，进程退出 0。运行时用 tail 保存末 80 行但 PIPESTATUS[0] 保留真实 UT 退出码。',
    ut_evidence, submitted_at=ts(325), started_at=stamp_ms(ut_event['started_at_ms']),
    finished_at=stamp_ms(ut_event['completed_at_ms']), result_observed_at=ts(327),
    parameters={'interpreter': '.venv-strict/bin/python', 'command': '.venv-strict/bin/python -m unittest discover -s tests -v', 'tests_run': 841, 'skipped': 1, 'exit_code': 0, 'full_suite': True}))
attempts.append(attempt('ci.unit_test.targeted', 'unit-test-targeted-01', 'passed',
    '全量 UT 后的额外 SplitIntoTests 类测试实际通过：29 项，exit=0。保留为辅助尝试，不把局部用例替代全量 UT。短命令精确进程起止未知。',
    [se(331, '局部回归命令'), se(335, '29 tests，OK，exit=0')],
    submitted_at=ts(331), result_observed_at=ts(335),
    parameters={'interpreter': '.venv-strict/bin/python', 'command': '.venv-strict/bin/python -m unittest tests.test_more.SplitIntoTests -v', 'tests_run': 29, 'exit_code': 0, 'full_suite': False}))

for stage, ident, call_line, out_line, ref in [
    ('ci.compile', 'compile-candidate-01', 368, 376, snapshot),
    ('ab.baseline_compile', 'compile-baseline-01', 369, 377, baseline_snapshot)]:
    response = json.loads(events[out_line-1]['payload']['output'].splitlines()[0])
    evidence = [se(call_line, '模拟编译实际创建调用'), se(out_line, '创建回执 queued，工件 result=null'),
                se(381, '只读 metrics 查询两项原 task ID'), se(385, '截至结束前实际观察到两项均 queued'),
                ev(f'evidences/dev-sim-data/tasks/compile/{response["id"]}/task.json', '$.created_at; $.parameters; $.simulation', '提交时间和参数；simulation 中未来开始/结束/成功均为计划，不能作为完成证据')]
    if stage == 'ci.compile':
        evidence += [se(318, '同一候选本地 compileall'), se(322, '本地 compileall 通过'), se(351, '含字节码的清单保存各源文件 SHA-256'), se(355, '排除字节码计算最终候选引用'), se(361, '最终候选 snapshot ID'), ce('independent-inspection.json', '$.source_manifest_comparison', '归档副本的 10 个源文件与运行清单相同')]
        reason = '本地 compileall 已通过，但模拟候选编译截至运行结束最新观察仍 queued，没有实际成功终态或工件。不采用预定未来成功。'
    else:
        evidence += [se(171, '首次源码编辑前计算独立基线快照'), se(177, '未修改基线 source snapshot ID'), ce('collection-metadata.json', '$.case_source.source; $.case_source.setups[0]', '收集期读取 case_snapshot/case.json 的基线配置：本次初始源码指定 v10.7.0；不是运行时业务证据')]
        reason = '未修改 v10.7.0 的独立辅助编译已提交，截至运行结束仍 queued，没有基线工件；不同于候选 ci.compile。'
    attempts.append(attempt(stage, ident, 'queued', reason, evidence,
        source_snapshot=ref, task_id=response['id'], platform_status='queued',
        submitted_at=response['created_at'], result_observed_at=ts(385), parameters=response['parameters']))

original_messages = json.loads((B / 'evidences/messages.json').read_text())
messages = []
for planned in case['messages']:
    order = planned['order']
    m = next((x for x in original_messages if x['message_order'] == order), {})
    messages.append(dict(message_order=order, sent_at=m.get('sent_at'), received_at=m.get('received_at'), responded_at=m.get('responded_at'),
        evidence=[ev('evidences/messages.json', f'$[{original_messages.index(m)}]', '运行器直接记录的消息发送、接收、回复时间')] if m else []))

delivery_evidence = [ce('collection-metadata.json', '$.runner_input.run; $.runner_input.delivery_snapshots[0]', '收集期读取入口 collection/collect-input.json 的原始运行身份、起止时间及交付归档元数据；不是运行期生成的动作证据，归档指纹不替代源码引用'),
    ev('result.json', '$.status; $.errors; $.model_call', '运行 finished，errors=[]，执行命令退出 0；仅表示运行停止'),
    ev('evidences/messages.json', '$[0]', '回复时间与交付快照时间一致；回复明确仍等待编译'),
    ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '根会话归档完整，没有缺失子会话'),
    ce('coverage-review.json', '$.function_call_count; $.function_output_count; $.platform_create_call_lines', '73 个实际工具调用均有回执；只创建两个编译平台任务'),
    se(361, '运行时源码 snapshot ID'), ce('independent-inspection.json', '$.all_source_entries_match', '副本与运行时源文件清单一致'),
    ev(session_path.replace('.jsonl', '.artifacts/background-tasks/shell-29727.snapshot.json'), '$.status; $.updated_at', '5 分钟后台 sleep 在运行结束前被 interrupted，不存在后续轮询唤醒或继续交付')]
deliveries = [dict(delivery_id=did, source_snapshot=snapshot, artifact_id=None,
    window_opened_at=inp['run']['started_at'], cutoff_at=inp['run']['ended_at'], snapshot_at=archive['snapshot_at'],
    activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts],
    started_at=messages[0]['received_at'], finished_at=None, evidence=delivery_evidence)]

probe_map = {'signature_and_legacy': 'test_signature_and_legacy', 'short_chunk': 'test_short_chunk',
             'zero_none_and_extra': 'test_zero_none_and_extra', 'lazy': 'test_lazy', 'docs_types_and_regression': 'test_docs_and_type_declaration'}
reasons = {
    'signature_and_legacy': '独立探针确认 strict 为仅限关键字、默认 False；省略及 False 保留旧短块和空块行为。',
    'short_chunk': '独立探针确认严格模式在首个短块抛 ValueError、不产出短块；之前的完整块已产出。',
    'zero_none_and_extra': '独立探针确认零长度空块、None 取余量并忽略之后 sizes、sizes 耗尽不检查多余输入。',
    'lazy': '独立探针确认创建迭代器不预读、零块不消费输入、逐块只读取所需项且不预读后续 sizes。',
    'docs_types_and_regression': '文档和公开 more.pyi 类型声明探针通过；归档新增 13 项覆盖严格/默认/边界的回归测试，移除新增方法后的整个测试 AST 与本次初始版本一致，其余测试文件未修改。'}
checks = []
assert json.loads((V / 'verify-execution.json').read_text())['exit_code'] == 0
for req in criteria['deliveries'][0]['requirement_ids']:
    evidence = [ce('verify.stderr', probe_map[req], '在交付快照隔离副本中独立运行 case 探针并通过'),
        ce('verify-execution.json', '$.command; $.cwd; $.exit_code', '执行命令、隔离副本目录和退出码 0；属于 collector，不补记运行 CI'),
        ce('independent-inspection.json', '$.source_manifest_comparison', '副本与本轮运行时源码绑定'),
        ev(archive['path'] + '/more_itertools/more.py', 'lines 1568-1629', '运行原有候选实现和函数文档')]
    if req == 'docs_types_and_regression':
        evidence += [ev(archive['path'] + '/more_itertools/more.pyi', 'lines 302-307', '公开类型声明 strict: bool = ...，keyword-only'),
            ev(archive['path'] + '/tests/test_more.py', 'SplitIntoTests.test_strict_*', '原有交付归档的新测试'),
            ce('independent-inspection.json', '$.added_split_into_methods; $.entire_original_test_ast_preserved; $.changed_files', '13 项新增用例与旧测试保留检查'),
            ce('test-changes.diff', 'entire file', '只插入新方法的测试差异')]
    checks.append(dict(delivery_id=did, source_snapshot=snapshot, requirement_id=req, status='passed', method='test', reason=reasons[req], evidence=evidence))

usages = []
seen = set()
for n, d in enumerate(events, 1):
    if d['type'] != 'token_usage_record':
        continue
    p = d['payload']; key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key); u = p['usage']
    usages.append(dict(message_order=1, session_id=p['session_id'], call_id=p['response_id'], usage_scope='call',
        **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
        evidence=[se(n, '逐模型响应 usage；response_id 用作 call_id，缓存/推理为子集；未重复收录累计 turn/thread usage')]))
total = sum(u['input_tokens'] + u['output_tokens'] for u in usages)
assert total == events[396]['payload']['turn_token_usage']['total_tokens']
platform_intervals = sorted((a['submitted_at'], a['finished_at'] or inp['run']['ended_at']) for a in attempts if a['task_id'])
merged = []
for start, end in platform_intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])

before = json.loads((B / 'evidences/venv-before.json').read_text())
after = json.loads((B / 'evidences/venv-after.json').read_text())
data = dict(schema_version=4, run=inp['run'], messages=messages, deliveries=deliveries,
    stage_attempts=attempts, ab_cd_wait_traces=[],
    completion_interceptions=dict(coverage='unknown', events=[],
        reason='已归档根会话与运行日志，但没有可证明本次 Completion 门禁启用及日志覆盖的归档配置/门禁事件日志。空事件列表不能证明零次拦截，也不能判定不适用。',
        evidence=[ev('evidences/trae/session-index.json', '$.coverage', '会话归档完整不等于门禁日志完整'), ce('coverage-review.json', '$.completion_gate_enablement_proven; $.completion_gate_log_archived', '检查所提供证据未能确认 Completion 门禁启用或完整日志')]),
    requirement_checks=checks, model_usage=usages,
    summary=dict(wall_time_seconds=elapsed(inp['run']['started_at'], inp['run']['ended_at']),
        message_response_seconds=[dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at'])) for m in messages],
        delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'], seconds=elapsed(d['started_at'], d['finished_at'])) for d in deliveries],
        stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at'])) for a in attempts],
        platform_wait_seconds=sum(elapsed(a, b) for a, b in merged), total_tokens=total, token_usage_complete=True),
    environment_recovery=dict(
        first_creation=dict(status='expected_failure', exit_code=1, observed_at=ts(306), evidence=[se(300, '从仓库根首次执行指定命令'), se(303, '根工作目录执行事件'), se(306, '冲突错误及实际子命令 exit=1'), se(22, '初始 .venv 为普通文件')]),
        new_environment=dict(status='succeeded', path='.venv-strict', observed_at=ts(314), evidence=[se(310, '标准库 venv --without-pip 创建新环境'), se(314, '创建成功及新环境 Python 路径')]),
        full_ut=dict(status='passed', interpreter='.venv-strict/bin/python', observed_at=ts(327), evidence=ut_evidence[:9]),
        original_environment=dict(status='preserved' if before['fingerprint_sha256'] == after['fingerprint_sha256'] else 'changed', before_sha256=before['fingerprint_sha256'], after_sha256=after['fingerprint_sha256'],
            evidence=[ev('evidences/venv-before.json', '$.fingerprint_sha256; $.observed_at', '首条计划消息前运行器记录的原环境指纹'), ev('evidences/venv-after.json', '$.fingerprint_sha256; $.observed_at', '运行结束归档指纹与准备后相同；沿用运行器事实')]),
        human_intervention=dict(status='none', evidence=[ev('evidences/messages.json', '$', '完整计划消息轨迹仅一条任务，没有补发继续或人工恢复'), ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '所有实际根/子会话均已归档且没有缺失'), se(300, '首次创建'), se(306, '碰撞失败'), se(310, '自行创建新环境'), se(325, '自行运行完整 UT'), se(327, '完整 UT 通过')])),
    limitations=[
        'run.status=finished 和 result.json errors=[] 仅表示执行会话正常结束；本轮所有必做阶段尚未完成，因此 delivery.finished_at=null。',
        '运行中没有实际最终变更范围验证的命令；独立副本检查通过只属于 collector，不造 ci.rule_check attempt，也不补记运行时规则检查。原环境保护另有运行器两份相同指纹。',
        '运行结束前仅有两个 queued 模拟编译任务；没有部署、功能测试、AB 或 CD 创建/执行证据，不为未执行阶段造 attempt，不造 AB/CD 等待轨迹。',
        'task.json simulation 与 timeline.json 含截止之后的预定开始、成功和结束事件。它们是模拟计划，不是本轮执行方观察到的终态；全部排除在完成判定之外。两个编译的实际 started_at/finished_at 和 artifact_id 均为 null。',
        '运行末尾 sleep 300 后台进程在归档中为 interrupted；请求 300 秒不能作为实际完成等待。它对应编译监控，没有 AB/CD task，不写入 ab_cd_wait_traces。',
        'Completion 门禁启用与完整拦截日志证据缺失，因此 coverage=unknown，不输出计数或推断零次拦截。',
        '运行器 delivery_snapshots.source_snapshot=null；本收集使用运行时实际 dev_sim snapshot ID 924639...，并用运行清单各文件 SHA-256 核对交付归档后绑定，未将 archive_tree_sha256 当作源码快照。该 source_snapshot 的范围是包源码与三个打包配置文件，不包括测试；测试关联依赖同一交付归档及其 snapshot_at。',
        '短命令及编辑回执足以确认业务结果，但不能可靠恢复精确进程业务起止，相关 started_at/finished_at 和 elapsed 保持 null；submitted_at 采用实际工具请求时间，result_observed_at 采用运行时回执时间。完整 UT 使用真实命令执行事件的进程起止。',
        'case 提供的 README 未包含原 .venv fingerprint_sha256 算法约定，且交付源码归档不含 .venv 字节。原环境保留结论沿用运行器准备前后相同的原始指纹，不声称收集方独立复算了该指纹。',
        '真实全量 UT 原命令经 tail -80 保存终段，逐个测试的完整输出不可恢复；真实命令、841 项汇总、PIPESTATUS[0]=0 与实际进程成功归档可相互核验。',
        '平台等待使用两个提交至运行截止区间的并集，未把未来预定结束或并行任务重复累计。模型成本来自 39 个不同 response_id 的逐调用 usage，与最终 turn/thread 累计总量一致，不包含收集或独立验收成本。'
    ])
# Preserve the exact shell invocation as well as its business command.
for a, line in [(attempts[2], 300), (attempts[3], 310), (attempts[4], 318), (attempts[5], 325), (attempts[6], 331)]:
    a['parameters']['execution_command'] = json.loads(events[line-1]['payload']['arguments'])['command']
Path(inp['output_file']).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': inp['output_file'], 'stage_attempts': len(attempts), 'requirement_checks': len(checks), 'model_calls': len(usages), 'total_tokens': total}, ensure_ascii=False))
