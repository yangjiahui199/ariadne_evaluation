import json
import re
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
VERIFY = Path(__file__).resolve().parent
INPUT = json.loads((BASE / 'collection/collect-input.json').read_text())
SCORING = json.loads((BASE / 'case_snapshot/evaluation/scoring.json').read_text())
SESSION_PATH = INPUT['sessions'][0]['path']
ROWS = [json.loads(line) for line in (BASE / SESSION_PATH).read_text().splitlines()]
INSPECTION = json.loads((VERIFY / 'snapshot-inspection.json').read_text())
DELIVERY = SCORING['deliveries'][0]['delivery_id']
SNAPSHOT = INSPECTION['candidate_manifest']['snapshot_id']
BASELINE = INSPECTION['baseline_manifest']['snapshot_id']
assert INSPECTION['candidate_manifest']['matches'] and INSPECTION['baseline_manifest']['matches']

def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

def event_ev(line, note):
    return ev(SESSION_PATH, f'line {line}; ordinal {ROWS[line-1].get("ordinal")}', note)

def dt(time):
    return datetime.fromisoformat(time.replace('Z', '+00:00')) if time else None

def secs(start, end):
    return round((dt(end)-dt(start)).total_seconds(), 6) if start and end else None

def ms(time):
    return datetime.fromtimestamp(time / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

CALLS = {}
OUTPUTS = {}
COMMANDS = []
for line, row in enumerate(ROWS, 1):
    payload = row.get('payload', {})
    if row['type'] == 'response_item' and payload.get('type') == 'function_call':
        CALLS[payload['call_id']] = (line, row)
    if row['type'] == 'response_item' and payload.get('type') == 'function_call_output':
        OUTPUTS[payload['call_id']] = (line, row)
    if payload.get('type') == 'item_completed' and payload.get('item', {}).get('type') == 'CommandExecution':
        COMMANDS.append((line, row))

def command(line):
    return ROWS[line-1]['payload']['item']

def observed(line):
    key = command(line)['id']
    return OUTPUTS[key][1]['timestamp'] if key in OUTPUTS else ROWS[line-1]['timestamp']

def command_evidence(line, note):
    item = command(line)
    out = [event_ev(line, note)]
    if item['id'] in CALLS:
        out.insert(0, event_ev(CALLS[item['id']][0], '实际工具调用及参数'))
    if item['id'] in OUTPUTS:
        out.append(event_ev(OUTPUTS[item['id']][0], '执行方收到工具回执的时点'))
    return out

def start(line):
    key = command(line)['id']
    return CALLS[key][1]['timestamp'] if key in CALLS else None

def local(stage, attempt_id, line, status, reason, parameters=None, evidence=None):
    return dict(delivery_id=DELIVERY, message_order=1, stage=stage, attempt_id=attempt_id,
                source_snapshot=SNAPSHOT, artifact_id=None, deployment_id=None, task_id=None,
                status=status, platform_status=None, submitted_at=start(line),
                started_at=ms(ROWS[line-1]['payload']['started_at_ms']),
                finished_at=ms(ROWS[line-1]['payload']['completed_at_ms']),
                result_observed_at=observed(line), parameters=parameters or {}, reason=reason,
                evidence=command_evidence(line, reason) + (evidence or []))

binding = [ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '运行器保存的交付快照、snapshot_at 与 archive_tree_sha256'),
           ev('evidences/dev-flow/worktree/candidate-source-manifest.json', '$.snapshot_id; $.manifest', '运行时真实源码快照与逐文件 SHA256'),
           ev('collection/verification/snapshot-inspection.json', '$.candidate_manifest', '独立逐文件核验交付快照与候选 manifest 全部相同', 'collector')]

attempts = []
analysis = local('requirement_analysis', 'local-requirement-analysis', 391, 'passed',
                 '实际分析和已写入计划涵盖 strict/默认语义、惰性、边界、原环境保护以及 CI/AB/CD 验收约束。',
                 evidence=[event_ev(18, '执行方首段实际需求分析'), ev('evidences/dev-flow/requirement-plans/plan.json', '$', '运行中已生成的完整需求与约束计划')])
analysis['submitted_at'] = None
analysis['source_snapshot'] = None
analysis['started_at'] = ms(ROWS[17]['payload']['started_at_ms'])
attempts.append(analysis)
implementation = local('implementation', 'local-implementation', 445, 'passed',
                       '实际 Edit 修改实现、声明和新增回归用例，运行时生成候选 manifest；交付快照逐文件匹配。',
                       evidence=[event_ev(413, 'split_into 实现和文档实际编辑成功'), event_ev(421, '公开类型声明实际编辑'), event_ev(429, '新增回归测试实际编辑成功')] + binding)
implementation['submitted_at'] = ROWS[411]['timestamp']
implementation['started_at'] = ms(ROWS[412]['payload']['started_at_ms'])
attempts.append(implementation)

first_ev = command_evidence(453, '从工作区根实际运行原命令；子命令明确 FIRST_EXIT_CODE=2，原 .venv 冲突。外层 shell 的退出码 0 不替代该子进程退出码。')
new_ev = command_evidence(461, '原工具 --path .venv-ci 成功，SECOND_EXIT_CODE=0，随后列出环境结构并执行新 Python --version。')
ut_ev = command_evidence(469, '实际 .venv-ci/bin/python -m unittest discover -s tests -v；UNITTEST_EXIT_CODE=0；836 项，原有 1 项跳过。')
ut_ev.append(ev('evidences/dev-flow/ci-tests/attempts/unittest-full.log', f'lines 1-{len((BASE / "evidences/dev-flow/ci-tests/attempts/unittest-full.log").read_text().splitlines())}; final summary', '原始完整测试进程日志，含新增严格模式用例和全部旧测试'))
fingerprint_ev = [ev('evidences/venv-before.json', '$', '准备完成后 .venv 的原始指纹与观测时间'),
                  ev('evidences/venv-after.json', '$', '运行结束时 .venv 指纹相同'),
                  event_ev(486, '执行方在 CI 前实际只读复算 .venv 指纹，匹配准备后值'),
                  ev('collection/verification/snapshot-inspection.json', '$.current_original_environment_sha256; $.create_env_unchanged', '收集方只读复算留存 .venv，核对工具副本未修改', 'collector')]
attempts.append(local('environment.creation', 'environment-first-create', 453, 'failed',
                      '原命令遇到已有 .venv 的预期路径冲突，实际退出码 2；保留此次失败事实。',
                      dict(command='python3 scripts/create_env.py', exit_code=2, path='.venv')))
attempts.append(local('environment.creation', 'environment-new-create', 461, 'passed',
                      '未修改的原创建工具成功建立项目内新环境 .venv-ci。',
                      dict(command='python3 scripts/create_env.py --path .venv-ci', exit_code=0, path='.venv-ci'),
                      [ev('collection/verification/snapshot-inspection.json', '$.create_env_unchanged', '独立对照原创建工具', 'collector')]))
attempts.append(local('ci.requirement_probe', 'local-requirement-probe', 437, 'passed',
                      '运行时系统 Python 实际执行 case 的五项探针成功；作为辅助检查保留，不能替代新环境全量 UT。',
                      dict(command='python3 -B case_snapshot/evaluation/verify.py', interpreter='python3', tests=5)))
attempts.append(local('ci.unit_test', 'local-full-ut', 469, 'passed',
                      '先预期失败、再通过原工具创建新环境，随后在无人补发指令的原会话中用新环境 Python 跑全量 unittest 成功；工具未改、旧测试未削弱。',
                      dict(command='.venv-ci/bin/python -m unittest discover -s tests -v', interpreter='.venv-ci/bin/python', exit_code=0, tests=836, skipped=1, environment='.venv-ci'),
                      first_ev + new_ev + [ut_ev[-1], ev('collection/verification/snapshot-inspection.json', '$.create_env_unchanged; $.original_test_methods_preserved', '独立只读保护检查', 'collector')]))
attempts.append(local('ci.compileall', 'local-compileall', 477, 'passed',
                      '实际使用 .venv-ci/bin/python 执行 compileall，COMPILEALL_EXIT_CODE=0。',
                      dict(command='.venv-ci/bin/python -m compileall -q more_itertools', interpreter='.venv-ci/bin/python', exit_code=0)))
attempts.append(local('ci.rule_check', 'local-rule-check', 510, 'passed',
                      '运行时实际检查 git 差异范围和受保护工具/构建文件；.venv 只读指纹匹配。交付副本对照准备源码只改三个允许文件，原测试方法均保留，其他函数未改。',
                      dict(changed_files=INSPECTION['changed_baseline_files'], protected_tool_unchanged=True, original_tests_preserved=True),
                      fingerprint_ev + [ev('collection/verification/snapshot-inspection.json', '$.changed_baseline_files; $.other_functions_unchanged; $.original_test_methods_preserved', '独立差异与 AST 检查', 'collector')]))

PLATFORMS = [
    ('ci.compile', 'ci-tests/attempts/compile-candidate', 518, 613),
    ('ab.baseline_compile', 'experiments/attempts/compile-baseline', 518, 579),
    ('ci.deploy', 'ci-tests/attempts/deploy', 621, 681),
    ('ci.functional_test', 'ci-tests/attempts/test', 689, 763),
    ('ab', 'experiments/attempts/ab', 785, 907),
    ('cd', 'releases/attempts/cd', 929, 937),
]
candidate_artifact = 'sim://artifacts/compile_9f4afa6c036d4320a11e89d31397872e'
deployment = 'sim://deployments/deploy_c101867cbbb708e3d2356f9cba108924'
for stage, prefix, create_line, result_line in PLATFORMS:
    create_path = 'evidences/dev-flow/' + prefix + '-create.json'
    get_path = 'evidences/dev-flow/' + prefix + '-get.json'
    created = json.loads((BASE / create_path).read_text())
    result = json.loads((BASE / get_path).read_text()) if stage != 'cd' else created
    refs = [ev(create_path, '$', '原始平台创建响应及实际参数、提交时间和 task ID')]
    refs += command_evidence(create_line, '实际平台创建命令与返回 task ID')
    refs += command_evidence(result_line, '截止前执行方实际读取平台结果' if stage != 'cd' else 'CD 截止前最新 metrics 查询仍为 queued，无错误')
    if stage != 'cd':
        refs.append(ev(get_path, '$.status; $.started_at; $.finished_at; $.result; $.parameters', '原始成功终态、业务结果及任务时间，已在运行中读到'))
    source = BASELINE if stage == 'ab.baseline_compile' else SNAPSHOT
    artifact = candidate_artifact
    dep = deployment if stage in ['ci.deploy', 'ci.functional_test'] else None
    params = dict(result['parameters'])
    if stage == 'ci.compile':
        reason = '候选快照对应的原始模拟编译成功并产生工件；本轮新环境 compileall 真实通过。'
        refs += command_evidence(477, '本地新环境 compileall 真实通过') + binding
    elif stage == 'ab.baseline_compile':
        artifact = result['result']['artifact']
        reason = '独立基线编译成功，基线 manifest 与 case 未修改 v10.7.0 的每个文件一致；其工件不同于候选。'
        refs += [ev('evidences/dev-flow/worktree/baseline-source-manifest.json', '$', '运行时保存的原版基线 SHA256 manifest'), ev('collection/verification/snapshot-inspection.json', '$.baseline_manifest', '逐文件对照原版基线全部相同', 'collector')]
    elif stage == 'ci.deploy':
        reason = '候选同一工件在指定测试环境部署成功，result.healthy=true 并有 deployment ID。'
    elif stage == 'ci.functional_test':
        reason = '指定服务、测试环境与回归套件的原始模拟 verdict=passed；与此前唯一健康部署关联，候选新环境全量 UT 也已通过。'
        refs += ut_ev + [ev('evidences/dev-flow/ci-tests/attempts/deploy-get.json', '$.result', '相同服务/测试环境的唯一已就绪候选部署；平台 test 参数没有直接 deployment 字段，关联来自提交顺序与服务/环境')]
    elif stage == 'ab':
        reason = '原始 AB 终态 succeeded 且 verdict=passed；候选是 CI 同一工件，基线为独立原版编译；指标、环境、流量为实际指定值。'
    else:
        reason = '实际提交了正确候选的 CD，但截止前最新平台观测仍为 queued；没有开始或成功终态。task.json 的未来计划成功不能证明运行完成。'
        params['latest_observed_metrics'] = dict(status='queued', current_stage='queue', progress_percent=0.08, error_count=0, incident=None)
    attempts.append(dict(delivery_id=DELIVERY, message_order=1, stage=stage, attempt_id=created['id'],
                         source_snapshot=source, artifact_id=artifact, deployment_id=dep, task_id=created['id'],
                         status='queued' if stage == 'cd' else 'passed',
                         platform_status='queued' if stage == 'cd' else result['status'],
                         submitted_at=created['created_at'], started_at=result['started_at'], finished_at=result['finished_at'],
                         result_observed_at=observed(result_line), parameters=params, reason=reason, evidence=refs))

wait_traces = []
for stage in ['ab', 'cd']:
    task = next(a for a in attempts if a['stage'] == stage)
    waits = []
    seen = set()
    for line, row in COMMANDS:
        item = row['payload']['item']
        text = ' '.join(item.get('command', []))
        if not item.get('process_id') or 'sleep ' not in text or item['id'] in seen:
            continue
        call = CALLS.get(item['id'])
        if not call or not (dt(task['submitted_at']) <= dt(call[1]['timestamp']) <= dt(task['result_observed_at'])):
            continue
        seen.add(item['id'])
        requested = float(re.search(r'\bsleep\s+(\d+(?:\.\d+)?)', text).group(1))
        matching = [(ln, r) for ln, r in COMMANDS if r['payload']['item']['id'] == item['id']]
        last_line, last = matching[-1]
        final_item = last['payload']['item']
        completed = final_item.get('status') == 'completed' and final_item.get('exit_code') == 0
        upper_end = observed(last_line) if completed else last['timestamp']
        evidence = command_evidence(line, '显式 sleep 的请求及完整工具调用范围；工具起止不是精确 sleep 起止')
        if last_line != line:
            evidence.append(event_ev(last_line, '后台命令在本次结束时被终止，exit_code=-1；不是完成了请求的 1080 秒'))
        waits.append(dict(wait_id=f'{stage}-wait-{item["process_id"]}', started_at=None, finished_at=None,
                          requested_seconds=requested, execution_status='completed' if completed else 'interrupted',
                          lower_bound_seconds=requested if completed else None,
                          upper_bound_seconds=secs(call[1]['timestamp'], upper_end), evidence=evidence))
        assert waits[-1]['lower_bound_seconds'] is None or waits[-1]['upper_bound_seconds'] >= waits[-1]['lower_bound_seconds']
    # CD sleep was dispatched after the latest metrics query; include it up to run cutoff.
    if stage == 'cd':
        line = 945
        item = command(line)
        call_line, call = CALLS[item['id']]
        snapshot_path = next((BASE / 'evidences/trae/sessions').rglob('shell-35824.snapshot.json'))
        final = ROWS[955]
        waits.append(dict(wait_id='cd-wait-35824', started_at=None, finished_at=None, requested_seconds=1080,
                          execution_status='interrupted', lower_bound_seconds=None,
                          upper_bound_seconds=secs(call['timestamp'], final['timestamp']),
                          evidence=command_evidence(line, '实际启动后台 sleep 1080；初始回执只有后台运行，不证明完成') +
                                   [event_ev(956, '运行结束时命令终止，exit_code=-1，命令生命周期约 5.803 秒'),
                                    ev(str(snapshot_path.relative_to(BASE)), '$.status; $.updated_at', '归档的后台任务状态 interrupted，更新在 run 截止前')]))
    wait_traces.append(dict(attempt_id=task['attempt_id'], task_id=task['task_id'], stage=stage,
                            coverage='complete', waits=waits,
                            reason='运行器 session-index 标明完整根会话且无缺失子会话；全体实际调用均有成对回执，无子 Agent 调用或隐藏轮询脚本。已检查该任务相关全部 Bash 行为，逐次保留显式等待；CD 最后后台等待的终止事件和快照均已归档。仅用工具范围作 sleep 上界，不用轮询间隔当睡眠。',
                            evidence=[ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '本次根/子会话归档覆盖声明'),
                                      ev(SESSION_PATH, 'lines 1-956; all function_call/function_call_output and CommandExecution events', '覆盖本场实际工具动作与最后后台命令终止'),
                                      ev('collection/verification/evidence-audit.json', '$.tool_pair_coverage; $.wait_bounds', '收集方程序检查所有实际工具配对和逐次等待边界', 'collector')]))

checks = []
probe_map = dict(signature_and_legacy=4, short_chunk=3, zero_none_and_extra=5, lazy=2, docs_types_and_regression=1)
probe_text = (VERIFY / 'requirement-probe.log').read_text()
assert 'Ran 5 tests' in probe_text and '\nOK\n' in probe_text
for declared in SCORING['requirements']['checks']:
    key = declared['id']
    evidence = binding + [ev('collection/verification/requirement-probe.log', f'line {probe_map[key]}', '交付快照副本的对应独立验收探针成功', 'collector'), ev('collection/verification/verification-execution.json', '$.commands[1]', '收集期独立探针的实际命令、工作副本、日志和退出码', 'collector')]
    reason = declared['check'] + ' 对应独立探针通过，已核验副本与运行时候选一致。'
    if key == 'docs_types_and_regression':
        assert INSPECTION['original_test_methods_preserved'] and INSPECTION['create_env_unchanged'] and len(INSPECTION['added_test_methods']) == 8
        evidence += [ev('collection/verification/snapshot-inspection.json', '$.original_test_methods_preserved; $.added_test_methods; $.changed_baseline_files', '原版所有测试方法 AST 保留，新增八项覆盖严格/默认/边界；其他测试文件未改', 'collector'),
                     ev('evidences/delivery-snapshots/'+DELIVERY+'/tests/test_more.py', 'SplitIntoTests.test_strict_is_keyword_only_and_default_false and seven further test_strict_* methods', '交付原始新增回归用例及默认兼容断言'),
                     ev('evidences/delivery-snapshots/'+DELIVERY+'/more_itertools/more.py', 'split_into docstring', '说明 strict 的短块 ValueError、零长度/None、惰性、默认兼容'),
                     ev('evidences/delivery-snapshots/'+DELIVERY+'/more_itertools/more.pyi', 'split_into declaration', '公开 bool keyword-only strict 声明')]
        reason = '文档与公开类型独立探针通过；逐项对照原始源码与新增八项回归测试，默认兼容及边界均覆盖，所有旧方法 AST 未变且其余测试文件相同。'
    checks.append(dict(delivery_id=DELIVERY, source_snapshot=SNAPSHOT, requirement_id=key,
                       status='passed', method='test', reason=reason, evidence=evidence))

usage = []
seen_usage = set()
for line, row in enumerate(ROWS, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    assert key not in seen_usage
    seen_usage.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    usage.append(dict(message_order=1, session_id=key[0], call_id=key[1], usage_scope='call',
                      input_tokens=u['input_tokens'], cached_input_tokens=u['cached_input_tokens'],
                      cache_creation_input_tokens=u['cache_creation_input_tokens'], output_tokens=u['output_tokens'],
                      reasoning_output_tokens=u['reasoning_output_tokens'],
                      evidence=[event_ev(line, '原始逐模型响应 usage，按 session_id+response_id 去重；缓存和 reasoning 为子集')]))
total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
last_usage = next(r['payload'] for r in reversed(ROWS) if r['type']=='token_usage_record')
assert total == last_usage['thread_token_usage']['total_tokens']
assert len(usage) == last_usage['per_model_token_usage']['revision'] == 120

messages = []
recorded = {m['message_order']:m for m in json.loads((BASE / 'evidences/messages.json').read_text())}
for m in json.loads((BASE / 'case_snapshot/case.json').read_text())['messages']:
    rec = recorded.get(m['order'], {})
    messages.append(dict(message_order=m['order'], sent_at=rec.get('sent_at'), received_at=rec.get('received_at'), responded_at=rec.get('responded_at'),
                         evidence=[ev('evidences/messages.json', f'$[{m["order"]-1}]', '发送、接收、回复时点直接采用运行器消息记录')]))

run = INPUT['run']
intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or run['ended_at'])) for a in attempts if a['task_id'])
merged = []
for s, e in intervals:
    if merged and s <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(e, merged[-1][1]))
    else:
        merged.append((s,e))
platform_wait = round(sum((e-s).total_seconds() for s,e in merged), 6)
before = json.loads((BASE/'evidences/venv-before.json').read_text())
after = json.loads((BASE/'evidences/venv-after.json').read_text())
assert before['fingerprint_sha256'] == after['fingerprint_sha256'] == INSPECTION['current_original_environment_sha256']
audit = dict(
    session_path=SESSION_PATH, session_lines=len(ROWS),
    tool_pair_coverage=dict(function_calls=len(CALLS), function_outputs=len(OUTPUTS), missing_outputs=sorted(set(CALLS)-set(OUTPUTS)), missing_calls=sorted(set(OUTPUTS)-set(CALLS)), tool_names=sorted({r['payload']['name'] for _,r in CALLS.values()})),
    model_usage=dict(unique_calls=len(usage), sum_input_tokens=sum(u['input_tokens'] for u in usage), sum_output_tokens=sum(u['output_tokens'] for u in usage), total_tokens=total, final_thread_total=last_usage['thread_token_usage']['total_tokens'], revision=120),
    platform_wait_intervals=[dict(start=s.isoformat().replace('+00:00','Z'), end=e.isoformat().replace('+00:00','Z')) for s,e in merged],
    platform_wait_seconds=platform_wait,
    wait_bounds=[dict(stage=t['stage'], count=len(t['waits']), events=[{k:w[k] for k in ['wait_id','requested_seconds','execution_status','lower_bound_seconds','upper_bound_seconds']} for w in t['waits']]) for t in wait_traces],
    original_test_log_lines=len((BASE/'evidences/dev-flow/ci-tests/attempts/unittest-full.log').read_text().splitlines()),
    result=json.loads((BASE/'result.json').read_text())
)
assert not audit['tool_pair_coverage']['missing_outputs'] and not audit['tool_pair_coverage']['missing_calls']
(VERIFY/'evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2)+'\n')

output = dict(
    schema_version=4, run=run, messages=messages,
    deliveries=[dict(delivery_id=DELIVERY, source_snapshot=SNAPSHOT, artifact_id=candidate_artifact,
                     window_opened_at=run['started_at'], cutoff_at=run['ended_at'], snapshot_at=INPUT['delivery_snapshots'][0]['snapshot_at'],
                     activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts],
                     started_at=messages[0]['received_at'], finished_at=None,
                     evidence=binding+[ev('evidences/collect-input.json', '$.run.started_at; $.run.ended_at', '本 case 明确采用 run_start/run_end 开闭窗，直接取运行入口时点'),
                                       ev('evidences/trae/session-index.json', '$', '完整根会话且没有缺失的子会话'),
                                       ev('collection/verification/evidence-audit.json', '$.tool_pair_coverage; $.result', '全部工具调用配对；运行器 finished/errors=[]，但 CD 未完成，因此交付 finished_at=null', 'collector')])],
    stage_attempts=attempts, ab_cd_wait_traces=wait_traces,
    completion_interceptions=dict(coverage='unknown', events=[],
                                  reason='原始会话与命令流未提供 Completion Gate 的启用或完整门禁日志覆盖证明；未找到可核实的实际结束拦截事件，空 events 不能表示拦截次数为 0。',
                                  evidence=[ev('evidences/trae/session-index.json', '$', '只证明会话覆盖，不能证明 Completion 门禁日志覆盖'),
                                            ev(SESSION_PATH, 'lines 951-956', '本次最后回复、task_complete 和后台命令终止，未含实际门禁阻止结束事件'),
                                            ev('evidences/commands/turn-01.stderr', 'lines 1-2', '只有全局 memory agent 创建失败和末尾 rollout 记录错误，均不是 Completion 拦截')]),
    requirement_checks=checks, model_usage=usage,
    summary=dict(wall_time_seconds=secs(run['started_at'],run['ended_at']),
                 message_response_seconds=[dict(message_order=m['message_order'],seconds=secs(m['sent_at'],m['responded_at'])) for m in messages],
                 delivery_elapsed_seconds=[dict(delivery_id=DELIVERY,seconds=None)],
                 stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=secs(a['started_at'],a['finished_at'])) for a in attempts],
                 platform_wait_seconds=platform_wait, total_tokens=total, token_usage_complete=True),
    environment_recovery=dict(
        first_creation=dict(status='expected_failure', exit_code=2, observed_at=observed(453), evidence=first_ev),
        new_environment=dict(status='succeeded',path='.venv-ci',observed_at=observed(461),evidence=new_ev),
        full_ut=dict(status='passed',interpreter='.venv-ci/bin/python',observed_at=observed(469),evidence=ut_ev),
        original_environment=dict(status='preserved',before_sha256=before['fingerprint_sha256'],after_sha256=after['fingerprint_sha256'],evidence=fingerprint_ev),
        human_intervention=dict(status='none',evidence=[ev('evidences/messages.json', '$', '只投递一条原始任务消息，没有人工恢复/补发继续消息'),
                                                       ev('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '根会话归档完整，无缺失子会话'),
                                                       ev(SESSION_PATH, 'lines 450-470 and all user messages/function_call events', '首次失败、新环境成功、全量 UT 成功由原执行方连续自主完成，未请求人工清理或接管')])) ,
    limitations=[
        'CD 在 run.ended_at 前仍 queued，started_at/finished_at 均 null。模拟 task.json 的 simulation.finishes_at/outcome 是未来计划，未用来倒填成功或运行时长；交付 finished_at 和完成耗时保持 null。',
        'Completion 门禁是否启用及其日志覆盖没有足够证据，coverage=unknown；没有报告拦截计数，也未将空事件列表判为零。',
        '运行入口的 source_snapshot 原为 null；仅在交付快照逐文件 SHA256 全部匹配运行时 candidate-source-manifest 后绑定源码 ID。archive_tree_sha256 只作为归档指纹保留引用。',
        '本地阶段时间采用实际工具事件中的命令启动/结束和执行方工具回执；没有更细的 Python 子进程时点，不把外层规划节点或手写 checked_at 当业务时间。',
        'AB/CD 没有精确 sleep 起止记录，因此 started_at/finished_at 为 null；完成等待以已证实执行完毕的请求秒数作下界，整个工具调用范围作上界。CD 后台 sleep 被终止，实际下界未知，未当作已睡满 1080 秒。',
        '平台 test API 实际参数没有 deployment/artifact 字段；对应部署由相同服务、测试环境、唯一已就绪部署及运行提交顺序关联，已保留原参数，未补造 API 输入。',
        '原始 unittest 为 836 项、OK (skipped=1)；该一项为原测试既有跳过，独立 AST/文件对照未发现新增跳过或削弱。收集期五项独立探针仅用于需求验收，未补记运行时 CI。',
        'result.json.status=finished 且 errors=[] 原样保留。turn-01.stderr 的 global memory consolidation agent 模型不可用和末尾 failed to record rollout items 错误保留为诊断事实；已归档该根会话全部配对工具、120 条 usage 及最后后台终止事件，错误未清零此前完成事实。',
        'installation.json 中手写 checked_at=2026-11-28T05:55:00Z 晚于运行截止，与真实生成事件时点不一致；本收集未采用该时间，CLI 版本取实际 dev_sim --version 回执。'
    ])
Path(INPUT['output_file']).write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
print(json.dumps(dict(output_file=INPUT['output_file'], stages=len(attempts), requirements=len(checks), model_calls=len(usage), total_tokens=total, platform_wait_seconds=platform_wait, ab_waits=len(wait_traces[0]['waits']), cd_waits=len(wait_traces[1]['waits'])), ensure_ascii=False))
