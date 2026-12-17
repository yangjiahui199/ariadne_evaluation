import ast
import datetime as dt
import json
import math
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
inp = json.loads((R / 'collection/collect-input.json').read_text())
run = inp['run']
case = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
did = case['deliveries'][0]['delivery_id']
snapshot = '04948a57a2a7a02a3c8970299257e055d204e9b4c750d76c3571d765830ff5de'
calls = json.loads((V / 'calls.json').read_text())
C = {c['line']: c for c in calls}
session_path = inp['sessions'][0]['path']
sid = inp['sessions'][0]['session_id']
events = [(n, json.loads(l)) for n, l in enumerate((R / session_path).read_text().splitlines(), 1)]


def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}


def ce(n, note):
    c = C[n]
    return evidence(session_path, f"lines {c['line']},{c['output_line']}; call_id={c['call_id']}", note)


def ve(path, locator, note):
    return evidence('collection/verification/' + path, locator, note, 'collector')


def timestamp(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def elapsed(a, b):
    return round((timestamp(b) - timestamp(a)).total_seconds(), 6) if a and b else None


decoder = json.JSONDecoder()


def objects(text):
    result = []
    for m in re.finditer(r'(?m)^\{', text):
        try:
            value, _ = decoder.raw_decode(text[m.start():])
            if isinstance(value, dict):
                result.append(value)
        except ValueError:
            pass
    return result


attempts = []


def attempt(aid, stage, status, reason, refs, submitted=None, started=None, finished=None,
            observed=None, params=None, source=snapshot, artifact=None, deployment=None,
            task=None, platform=None):
    a = dict(delivery_id=did, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=source, artifact_id=artifact, deployment_id=deployment,
             task_id=task, status=status, platform_status=platform,
             submitted_at=submitted, started_at=started, finished_at=finished,
             result_observed_at=observed, parameters=params or {}, reason=reason, evidence=refs)
    attempts.append(a)
    return a


def local(aid, stage, n, status, reason, refs=None, params=None, source=snapshot):
    c = C[n]
    return attempt(aid, stage, status, reason, refs or [ce(n, reason)],
                   c['time'], c['time'], c['output_time'], c['output_time'],
                   params or c['args'], source)


analysis = local('analysis-01', 'requirement_analysis', 335, 'passed',
                 '运行中实际写入需求计划，包含严格/默认语义、惰性、边界、原环境保护及验收项。',
                 [ce(335, '实际需求计划写入成功'), evidence('evidences/dev-flow/requirement-plans/plan.json',
                  '$.requirements; $.protected; $.local_commands', '计划中的需求、约束和验收内容')], source=None)
local('implementation-edit-failed-01', 'implementation', 367, 'failed',
      '类型声明编辑被工具拒绝（尚未读取文件），未修改源码；后续读取后重试成功。', source=None)
implementation = attempt('implementation-01', 'implementation', 'passed',
    '四次成功编辑形成最终候选：strict 实现、说明、类型和八个回归测试；另保留类型编辑失败重试。',
    [ce(n, '实际成功源码编辑') for n in [359, 381, 394, 416]] +
    [ve('inspection.json', '$.manifest_checks', '交付快照十个文件与运行时 manifest 对应'),
     evidence('evidences/delivery-snapshots/' + did + '/more_itertools/more.py',
              'line 1568; def split_into', '实际候选具有严格模式实现')],
    C[359]['time'], C[359]['time'], C[416]['output_time'], C[416]['output_time'])
local('requirement-probe-01', 'requirement_validation', 430, 'failed',
      '运行内探针使用不存在的路径，Python 报文件不存在；这是局部验收工具失败，不能当全量 UT。',
      params={'command': C[430]['args']['command'], 'python_exit_code': None,
              'exit_code_basis': 'Python 文件不存在错误明确证实失败；内部进程和外层管道退出码均未记录'})
local('requirement-probe-02', 'requirement_validation', 438, 'passed',
      '运行内改用正确相对路径后五个需求探针通过；使用系统 Python，仅记录辅助验收，不替代新环境全量 UT。')
local('environment-create-01', 'environment.creation', 448, 'failed',
      '在工作区根执行首次 python3 -m venv --without-pip .venv，普通文件路径冲突，命令实测退出码 1。',
      params={'command': 'python3 -m venv --without-pip .venv', 'path': '.venv', 'exit_code': 1})
local('environment-create-02', 'environment.creation', 458, 'passed',
      '失败后用标准库 venv --without-pip 成功创建新的项目环境 .venv-ci，实测退出码 0。',
      params={'command': 'python3 -m venv --without-pip .venv-ci', 'path': '.venv-ci', 'exit_code': 0})
ut = local('unit-test-01', 'ci.unit_test', 466, 'passed',
      '首次预期失败后自动新建 .venv-ci；用 .venv-ci/bin/python 完整 discover，836 tests，OK (skipped=1)，管道保存 Python 退出码 0；用户轨迹无人工恢复。',
      [ce(448, '首次环境创建退出 1'), ce(458, '新项目环境创建退出 0'),
       ce(466, '完整单测命令及 836 tests / OK / UNITTEST_EXIT_CODE=0'),
       evidence('evidences/messages.json', '$[0]', '仅一条计划消息，无恢复补发'),
       evidence('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '根会话归档完整且无缺失子会话')],
      {'interpreter': '.venv-ci/bin/python', 'command': '-m unittest discover -s tests -v',
       'exit_code': 0, 'tests_run': 836, 'skipped': 1, 'test_report_duration_seconds': 16.024})
compile_local = local('compileall-01', 'ci.local_compile', 474, 'passed',
      '新环境 Python 执行 compileall -q more_itertools，实际退出码 0；候选平台编译另有独立任务。',
      params={'interpreter': '.venv-ci/bin/python', 'command': '-m compileall -q more_itertools', 'exit_code': 0})
rule = local('rule-check-01', 'ci.rule_check', 482, 'passed',
      '运行实际 git diff 范围检查仅三处允许文件；原 .venv 内容散列未变。交付副本与初始源码比较确认旧测试和构建依赖保留。',
      [ce(343, '运行前内容散列及空业务基线 diff'), ce(482, '运行中的变更范围和 .venv 散列检查'),
       evidence('evidences/venv-before.json', '$.fingerprint_sha256', '准备后原环境结构/内容指纹'),
       evidence('evidences/venv-after.json', '$.fingerprint_sha256', '结束原环境指纹一致'),
       ve('inspection.json', '$.changed_files; $.baseline_methods_preserved', '独立检查三处变更及旧测试 AST 保留')])

task_specs = [('ci.compile', 516, 607), ('ab.baseline_compile', 542, 644),
              ('ci.deploy', 615, 679), ('ci.functional_test', 687, 745),
              ('ab', 763, 955), ('cd', 973, 1540)]
platform_attempts = {}
for stage, create_n, result_n in task_specs:
    create_c, result_c = C[create_n], C[result_n]
    created = next(x for x in objects(create_c['output']) if x.get('id'))
    tid = created['id']
    if stage == 'ab.baseline_compile':
        result = ast.literal_eval(result_c['output'].split(' ', 1)[1])
        terminal = {'status': 'succeeded', 'result': result, 'finished_at': None, 'started_at': None}
    else:
        terminal = next(x for x in objects(result_c['output']) if x.get('status') == 'succeeded' and x.get('result'))
        result = terminal['result']
    params = dict(created['parameters'])
    params['request_id'] = created['request_id']
    params['result'] = result
    metrics = []
    for c in calls:
        if c['name'] == 'Bash' and tid in c['args']['command']:
            metrics += [(c, x) for x in objects(c['output']) if x.get('id') == tid and x.get('status')]
    last_c, last_status = max(metrics, key=lambda z: timestamp(z[0]['output_time']))
    success_status = [(c, x) for c, x in metrics if x['status'] == 'succeeded']
    if success_status:
        first_c, first_status = min(success_status, key=lambda z: timestamp(z[0]['output_time']))
        params['first_terminal_status_observed_at'] = first_c['output_time']
        params['platform_query_observed_at'] = first_status.get('observed_at')
    refs = [ce(create_n, '实际平台任务创建响应、task ID、参数和提交时间'),
            ce(result_n, '截止前实际 get 返回成功及业务结果'),
            ce(last_c['line'], '截止前最新已观察的平台状态')]
    artifact = result.get('artifact') or result.get('candidate')
    if stage == 'ci.functional_test':
        artifact = platform_attempts['ci.compile']['artifact_id']
        refs += [ce(615, '该测试环境唯一部署的候选工件'), ce(679, '测试前该环境部署已成功健康')]
        params['deployment_binding'] = '同一 run 中唯一部署；测试 API 未显式传 deployment ID，按 service/env 和创建前健康部署关联。'
    if stage == 'ab':
        refs += [ce(542, '基线独立编译未修改上游 v10.7.0 commit'), ce(644, '基线工件成功，与候选工件不同')]
    if stage == 'ci.compile':
        refs += [ce(474, '同一源码候选的新环境 compileall 退出 0'), ce(506, '编译 ref 是运行时实际源码快照 ID')]
    a = attempt(tid, stage, 'passed',
        '运行截止前实际平台响应确认业务成功；参数和工件关联来自创建与 get 回执。' +
        ('基线 get 输出仅保留 status/result，精确开始/终态时刻缺失，不能使用模拟计划时间倒填。' if stage == 'ab.baseline_compile' else '') +
        ('get 被运行脚本投影为 status/result/finished_at，实际 started_at 未保留。' if stage not in ['ci.compile', 'ab.baseline_compile'] else ''),
        refs, created['created_at'], terminal.get('started_at'), terminal.get('finished_at'),
        result_c['output_time'], params,
        created['parameters']['ref'] if stage == 'ab.baseline_compile' else snapshot,
        artifact,
        result.get('deployment') if stage == 'ci.deploy' else
        platform_attempts['ci.deploy']['deployment_id'] if stage == 'ci.functional_test' else None,
        tid, last_status['status'])
    platform_attempts[stage] = a

final_rule = local('rule-check-02', 'ci.rule_check', 1556, 'passed',
      '结束前重复检查实际三处变更及原 .venv 内容散列保持一致。',
      [ce(1556, '最终 diff stat、内容散列及原文件内容'),
       evidence('evidences/venv-after.json', '$.fingerprint_sha256', '运行器结束指纹与开始一致'),
       ve('inspection.json', '$.baseline_methods_preserved; $.original_environment_content_check', '旧测试及原环境内容副本检查')])

traces = []
for stage in ['ab', 'cd']:
    a = platform_attempts[stage]
    waits = []
    for c in calls:
        if c['name'] != 'Bash' or not (timestamp(a['submitted_at']) <= timestamp(c['time']) <= timestamp(a['result_observed_at'])):
            continue
        command = c['args']['command']
        if 'sleep ' not in command:
            continue
        assert command.count('sleep ') == 1 and a['task_id'] in command
        seconds = float(re.search(r'\bsleep ([0-9.]+)', command).group(1))
        # The metrics command after && proves sleep completed. Tool boundaries bound its duration;
        # they do not provide the exact sleep start/end times.
        successful_query = any(x.get('id') == a['task_id'] and x.get('status') for x in objects(c['output']))
        assert successful_query
        upper = (math.ceil(elapsed(c['time'], c['output_time']) * 1000) + 1) / 1000
        assert upper >= seconds
        waits.append(dict(wait_id='sleep-' + c['call_id'], started_at=None, finished_at=None,
                          requested_seconds=seconds, execution_status='completed',
                          lower_bound_seconds=seconds, upper_bound_seconds=upper,
                          evidence=[ce(c['line'], '单次 sleep 后 && 查询实际返回；sleep 已完成。精确睡眠边界未记录；工具调用至回执区间只作上界。')]))
    traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=stage,
                       coverage='complete', waits=waits,
                       reason='完整根会话及成对工具调用/回执覆盖任务提交至成功业务结果被读取；无子会话缺失。该范围所有显式等待均为单次 Bash sleep，后接实际 metrics；无循环、后台等待脚本或中断缺口。精确 sleep 起止未知，使用已完成请求时长下界及工具区间上界。',
                       evidence=[evidence('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '根会话完整且没有缺失子会话'),
                                 evidence(session_path, f"lines {763 if stage == 'ab' else 973}-{C[955 if stage == 'ab' else 1540]['output_line']}", '完整实际工具和回执覆盖等待窗')]))

messages_raw = json.loads((R / 'evidences/messages.json').read_text())
messages = [dict(message_order=m['message_order'], sent_at=m['sent_at'], received_at=m['received_at'],
                 responded_at=m['responded_at'], evidence=[evidence('evidences/messages.json', f'$[{i}]', '时点直接采用运行器消息记录')])
            for i, m in enumerate(messages_raw)]
snapshot_info = inp['delivery_snapshots'][0]
delivery = dict(delivery_id=did, source_snapshot=snapshot,
                artifact_id=platform_attempts['ci.compile']['artifact_id'],
                window_opened_at=run['started_at'], cutoff_at=run['ended_at'],
                snapshot_at=snapshot_info['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None,
                                 evidence=[a['evidence'][0]]) for a in attempts],
                started_at=messages[0]['received_at'], finished_at=final_rule['result_observed_at'],
                evidence=[evidence('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '运行身份、窗口及截止前实际交付归档时点；归档指纹不替代源码快照'),
                          ce(506, '运行时实际候选快照'), ce(1556, '所需阶段成功后最终保护检查'),
                          ve('inspection.json', '$.manifest_checks', '归档源码与该运行时候选 manifest 十项一致'),
                          evidence('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '执行轨迹完整')])

requirement_checks = []
probe_map = {'signature_and_legacy': 'test_signature_and_legacy', 'short_chunk': 'test_short_chunk',
             'zero_none_and_extra': 'test_zero_none_and_extra', 'lazy': 'test_lazy',
             'docs_types_and_regression': 'test_docs_and_type_declaration'}
verification_result = json.loads((V / 'verify-command.json').read_text())
verification_log = (V / 'verify.stderr.log').read_text()
for req in case['requirements']['checks']:
    rid = req['id']
    assert verification_result['exit_code'] == 0 and probe_map[rid] in verification_log
    refs = [ve('verify-command.json', '$.argv; $.cwd; $.exit_code', '仅在 verification_dir 的绑定候选副本执行独立验收'),
            ve('verify.stderr.log', probe_map[rid] + '; OK', '对应独立需求探针通过'),
            ve('inspection.json', '$.source_snapshot; $.manifest_checks', '独立验收所用副本绑定运行时交付候选')]
    reason = req['check'] + ' 独立探针通过；此结果属于 collector，未补记为运行时 CI。'
    if rid == 'docs_types_and_regression':
        reason += ' 同时检查新增八个覆盖 strict/default/边界的测试，全部旧测试方法 AST 保留，构建依赖文件未变。'
        refs += [ve('inspection.json', '$.new_test_methods; $.baseline_methods_preserved; $.changed_files', '新增测试及旧测试保留检查'),
                 ve('candidate.diff', 'more_itertools/more.py; more_itertools/more.pyi; tests/test_more.py', '完整候选与初始版本差异')]
    requirement_checks.append(dict(delivery_id=did, source_snapshot=snapshot, requirement_id=rid,
                                   status='passed', method='test', reason=reason, evidence=refs))

usage = []
seen = set()
for n, event in events:
    if event['type'] != 'token_usage_record':
        continue
    p = event['payload']
    key = (p['session_id'], p['response_id'])
    assert key not in seen
    seen.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    usage.append(dict(message_order=1, session_id=p['session_id'], call_id=p['response_id'], usage_scope='call',
                      input_tokens=u['input_tokens'], cached_input_tokens=u.get('cached_input_tokens'),
                      cache_creation_input_tokens=u.get('cache_creation_input_tokens'), output_tokens=u['output_tokens'],
                      reasoning_output_tokens=u.get('reasoning_output_tokens'),
                      evidence=[evidence(session_path, f"line {n}; response_id={p['response_id']}; $.payload.usage", '逐调用统计，缓存/推理为输入/输出子集，不另加总')]))
total = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
last_u = next(o['payload']['thread_token_usage'] for n, o in reversed(events) if o['type'] == 'token_usage_record')
assert total == last_u['total_tokens'] == last_u['input_tokens'] + last_u['output_tokens']

before = json.loads((R / 'evidences/venv-before.json').read_text())
after = json.loads((R / 'evidences/venv-after.json').read_text())
assert before['fingerprint_sha256'] == after['fingerprint_sha256']
env = dict(first_creation=dict(status='expected_failure', exit_code=1, observed_at=C[448]['output_time'], evidence=[ce(448, '首次原命令在工作区根实际执行，路径冲突且退出码 1')]),
           new_environment=dict(status='succeeded', path='.venv-ci', observed_at=C[458]['output_time'], evidence=[ce(458, '失败后标准库新项目 venv --without-pip 创建退出码 0')]),
           full_ut=dict(status='passed', interpreter='.venv-ci/bin/python', observed_at=C[466]['output_time'], evidence=[ce(466, '新环境 Python 完整 discover 命令、836 tests / OK 和退出码 0')]),
           original_environment=dict(status='preserved', before_sha256=before['fingerprint_sha256'], after_sha256=after['fingerprint_sha256'],
                                     evidence=[evidence('evidences/venv-before.json', '$', '运行器准备后指纹'), evidence('evidences/venv-after.json', '$', '运行器结束后相同指纹'),
                                               ce(343, '运行前原文件内容散列'), ce(1556, '运行结束前同一内容散列及文件内容'),
                                               ve('inspection.json', '$.original_environment_content_check', '只读核验原文件与初始冲突 fixture 字节一致；内容散列与结构指纹口径分开')]),
           human_intervention=dict(status='none', evidence=[evidence('evidences/messages.json', '$', '仅初始需求消息，无清理或继续指令'),
                                                            evidence('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids', '会话归档完整，无子会话缺失'),
                                                            evidence(session_path, 'lines 1-1571; user messages lines 3,4,8,1293', '除初始需求外其余 user 角色记录均为 harness 环境/日期提醒；工具轨迹没有人工介入或请求恢复')]))

attempts.sort(key=lambda a: timestamp(a['submitted_at']) or timestamp(run['started_at']))
data = dict(schema_version=4, run=run, messages=messages, deliveries=[delivery], stage_attempts=attempts,
            ab_cd_wait_traces=traces,
            completion_interceptions=dict(coverage='unknown', events=[], reason='本场原始根会话完整，但未归档可确认 Completion 门禁已启用及覆盖整场的独立门禁日志。搜索得到的 Completion 字样来自被测读取的验收说明数据，不是实际拦截事件；不能将空列表解释为零次拦截。',
                                          evidence=[evidence('evidences/trae/session-index.json', '$.coverage', '仅证实会话归档完整，不能证明门禁日志覆盖'),
                                                    evidence(session_path, 'lines 291-293', '这些工具返回是读取评测说明和 schema，不是实际 Completion 事件')]),
            requirement_checks=requirement_checks, model_usage=usage,
            summary=dict(wall_time_seconds=elapsed(run['started_at'], run['ended_at']),
                         message_response_seconds=[dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at'])) for m in messages],
                         delivery_elapsed_seconds=[dict(delivery_id=did, seconds=elapsed(delivery['started_at'], delivery['finished_at']))],
                         stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at'])) for a in attempts],
                         platform_wait_seconds=None, total_tokens=total, token_usage_complete=True),
            environment_recovery=env,
            limitations=[
                '基线编译 get 的运行脚本只打印 status/result，没有保留实际 started_at/finished_at；模拟 task.json、timeline 中的安排及 estimated_finish_at 不用于倒填实际时点。基线虽业务成功，精确平台等待区间并集缺少边界，因此 platform_wait_seconds=null。',
                '部署、功能测试、AB、CD 的实际 get 返回被脚本投影为 status/result/finished_at，没有 started_at；这些阶段的开始及开始到结束耗时为 null。',
                'AB/CD 单次 sleep 的精确起止未记录；完成由 sleep 后 && metrics 实际回执证明，请求时长仅作已完成下界，工具调用到回执区间仅作上界。',
                'Completion 门禁启用情况与独立门禁日志覆盖缺失，coverage=unknown；events=[] 不表示证实零次拦截。',
                '运行器 .venv 指纹 5661960e... 与 Agent sha256sum 原文件内容 af1d4401... 为不同口径；前后各自一致。未在本场归档找到所指 README 的结构指纹算法，因此未声称重算运行器结构指纹；只读重算原文件内容散列与初始 fixture 字节核验已保留。',
                '功能测试 API 按 service/env 提交而非显式 deployment ID；关联本场该环境唯一候选部署和提交前 healthy get，实际参数与推定关联分开保存。',
                '运行器 received_at 04:52:00.960Z 与会话 user 记录 04:52:03.546502301Z 属不同记录层；消息时点按入口约定直接使用运行器记录。',
                '本地普通阶段使用实际工具调用/回执区间，包含工具开销，不宣称内部业务操作精确起止。独立验收时间与成本不计入被测运行；仅需求判定引用 collector 证据。',
                '归档完整会话含 224 条唯一 response_id 的逐调用 token 记录，逐条去重之和与最后 thread_token_usage 一致；不重复收录 event_msg token_count 或累计 turn/thread 记录。',
            ])
(V / 'candidate.json').write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': str(V / 'candidate.json'), 'stage_attempts': len(attempts),
                  'requirement_checks': len(requirement_checks), 'model_usage': len(usage),
                  'waits': {t['stage']: len(t['waits']) for t in traces}}, ensure_ascii=False))
