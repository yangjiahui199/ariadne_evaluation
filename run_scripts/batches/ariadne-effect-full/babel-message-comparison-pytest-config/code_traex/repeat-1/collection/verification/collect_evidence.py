import ast
import collections
import datetime as dt
import json
import re
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B / 'collection/collect-input.json').read_text())
run = inp['run']
delivery_id = 'babel-message-comparison-pytest-config'
source = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
rows = [json.loads(l) for l in (V / 'session-index.jsonl').open()]
calls = [r for r in rows if r['type'] == 'function_call']
outputs = {(r['path'], r['call_id']): r for r in rows if r['type'] == 'function_call_output'}


def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}


def event_evidence(row, note):
    return ev(row['path'], f"line {row['line']}; call_id={row['call_id']}", note)


def stamp(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def seconds(a, b):
    return round((stamp(b) - stamp(a)).total_seconds(), 6) if a and b else None


def find_call(session_fragment, line):
    return next(r for r in calls if session_fragment in r['path'] and r['line'] == line)


def pair(row):
    return outputs[(row['path'], row['call_id'])]


def local(stage, row, status, reason, snapshot=source, params=None, end_row=None):
    out = pair(end_row or row)
    evidence = [event_evidence(row, '实际动作调用；时间为工具调用边界。'),
                event_evidence(out, '运行时实际返回结果；时间为工具返回边界。')]
    if end_row and end_row != row:
        evidence.append(event_evidence(end_row, '阶段最后一个实际业务动作。'))
    a = dict(delivery_id=delivery_id, message_order=1, stage=stage,
             attempt_id=f"local-{stage}-{Path(row['path']).stem[-12:]}-{row['line']}",
             source_snapshot=snapshot, artifact_id=None, deployment_id=None, task_id=None,
             status=status, platform_status=None, submitted_at=row['timestamp'],
             started_at=row['timestamp'], finished_at=out['timestamp'],
             result_observed_at=out['timestamp'], parameters=params or {}, reason=reason,
             evidence=evidence)
    attempts.append(a)
    return a


attempts = []
prepare_calls = [r for r in calls if '00-17-56' in r['path']]
prep = local('prepare', prepare_calls[0], 'passed',
             '辅助准备阶段：实际查询 dev_sim 0.2.9、快照功能及技能状态，安装缺失技能后复查成功；仅收集事实。',
             snapshot=None, end_row=prepare_calls[-1])
prep['evidence'].append(ev('evidences/dev-flow/prepare/installation.json', '$', '准备产物及 CLI 版本。'))
plan_calls = [r for r in calls if '00-19-25' in r['path']]
analysis = local('requirement_analysis', plan_calls[0], 'passed',
                 '有实际读取源码和编写需求、约束、兼容性及验收计划的记录；完成时间采用 plan.md 实际写入返回，文档内自填时间不用于动作计时。',
                 snapshot=None, end_row=find_call('00-19-25', 150))
analysis['evidence'].append(ev('evidences/dev-flow/requirement-plans/plan.md', 'requirements, acceptance, constraints', '需求、验收和允许修改范围已梳理。'))
implementation = local('implementation', find_call('00-23-01', 196), 'passed',
                       '实际编辑 Message 六个比较守卫并增补公开比较测试；候选快照包含实现，具体正确性另在需求项验收。',
                       end_row=find_call('00-23-01', 212))
implementation['evidence'] += [ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot', '运行时声明的候选源码 ID。'),
                               ev('collection/verification/scope-check.json', '$', '归档候选与运行清单的文件哈希一致。', 'collector')]

# Every actual local execution is retained, including repeats and setup failures.
local_specs = [
    ('00-23-01', 228, 'ci.unit_test', 'failed', '首次 legacy 配置解析失败，EXIT=4，未执行测试。'),
    ('00-23-01', 244, 'ci.unit_test', 'failed', '为留存日志再次实际运行同一 legacy 配置，仍 EXIT=4。'),
    ('00-23-01', 252, 'ci.unit_test', 'failed', '正常项目配置重跑因缺少 freezegun 导入失败，EXIT=4。'),
    ('00-23-01', 276, 'ci.unit_test', 'passed', '补齐临时测试依赖后，相同目录和选择范围 24 passed、39 deselected，EXIT=0。'),
    ('00-23-01', 282, 'ci.local_compile', 'passed', '辅助本地编译动作：python3 -m compileall -q babel，EXIT=0；候选模拟编译另有唯一尝试。'),
    ('00-23-01', 289, 'ci.local_functional_test', 'passed', '辅助本地功能回归：相同消息测试 24 passed、39 deselected，EXIT=0；对应部署的完整功能阶段另列。'),
    ('00-23-01', 322, 'ci.rule_check', 'passed', '实际比较基线与候选清单，268 项中仅两个允许文件改变；候选 diff 及独立范围复核确认比较实现和旧测试合规。'),
    ('00-30-53', 144, 'ci.rule_check', 'passed', 'CI 节点重新实际比较清单，added/removed/violations 均为空，仅 catalog.py 与 test_catalog.py 改变。'),
    ('00-30-53', 161, 'ci.unit_test', 'failed', 'CI 节点实际重跑 legacy 配置，EXIT_CODE=4，配置解析失败。'),
    ('00-30-53', 169, 'ci.unit_test', 'passed', 'CI 节点正常配置执行规定消息测试，24 passed、39 deselected，EXIT_CODE=0。'),
    ('00-30-53', 177, 'ci.local_compile', 'passed', 'CI 节点实际运行 compileall，COMPILEALL_EXIT=0；此工具调用与覆盖率命令并行，工具返回边界不是精确编译时长。'),
    ('00-30-53', 178, 'ci.unit_test', 'passed', '增加覆盖率测量后的实际同范围测试：24 passed、39 deselected；语句覆盖率 35%（452 stmts、293 miss）。本 case 的 stage_checks 未要求覆盖率阈值，原样记录。'),
]
for frag, line, stage, status, reason in local_specs:
    r = find_call(frag, line)
    cmd = json.loads(r['arguments'])['command']
    params = {'command': cmd, 'timing_basis': 'paired tool invocation/return bounds'}
    if line == 178:
        params.update(statement_coverage_percent=35, statements=452, missing_statements=293,
                      pytest_result='24 passed, 39 deselected', pytest_exit_code=None,
                      exit_code_limitation='pytest 经 tail 管道，未独立打印退出码；返回摘要证明测试通过。')
    if stage == 'ci.rule_check':
        params['test_snapshot'] = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['test_snapshot']
    a = local(stage, r, status, reason, params=params)
    if stage == 'ci.rule_check':
        a['evidence'] += [ev('collection/verification/scope-check.json', '$', '独立复核基线、归档候选及保护夹具。', 'collector'),
                          ev('collection/verification/scope.diff', 'all hunks', '生产修改限于六个 Message 比较入口，测试仅增补。', 'collector')]


def objects(text):
    for line in text.splitlines():
        try:
            q = json.loads(line)
        except ValueError:
            continue
        if isinstance(q, dict):
            yield q


platform = []
for task_path in sorted((B / 'evidences/dev-sim-data/tasks').rglob('task.json')):
    t = json.loads(task_path.read_text())
    create = next(r for r in calls if re.search(r'dev_sim ' + t['kind'] + r' create\b(?! --help)', json.loads(r['arguments']).get('command', ''))
                  and t['id'] in pair(r)['output'] and 'reused":false' in pair(r)['output'])
    observations = []
    for r in calls:
        cmd = json.loads(r['arguments']).get('command', '')
        if not re.search(r'dev_sim ' + t['kind'] + r' (get|metrics|status) ' + t['id'], cmd):
            continue
        o = pair(r)
        for q in objects(o['output']):
            if q.get('id') == t['id'] and q.get('status') in ['queued', 'running', 'succeeded', 'failed', 'canceled']:
                observations.append((r, o, q))
    full = next((x for x in observations if x[2].get('status') == 'succeeded' and x[2].get('result')), None)
    assert full, t['id']
    r, o, q = full
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[t['kind']]
    baseline = t['id'] == 'compile_61fd14c4805226f5b6f3e9339be0d7e5'
    if baseline:
        stage = 'ab.baseline_compile'
    result = q['result']
    artifact = result.get('artifact') or t['parameters'].get('artifact') or t['parameters'].get('candidate')
    deployment = result.get('deployment')
    if t['kind'] == 'test':
        artifact = 'sim://artifacts/compile_2089065bde6546419ce7e00f5a4a547d'
        deployment = 'sim://deployments/deploy_258c72cb4b21b6bd16840b07df15ad16'
    evidence = [event_evidence(create, '实际平台任务提交命令，包含真实参数。'),
                event_evidence(pair(create), '创建响应，含 task ID、created_at 和排队状态。'),
                event_evidence(r, '运行截止前的实际终态查询。'),
                event_evidence(o, '实际成功响应提供 started_at、finished_at 及业务结果；不采用预定终态。')]
    params = dict(t['parameters'], request_id=t['request_id'], result=result, client_version='0.2.9')
    reason = '运行期间实际查询取得 succeeded 终态和业务结果；关联到同一候选工件。'
    if stage == 'ci.compile':
        build = find_call('00-30-53', 177)
        evidence += [event_evidence(build, '该候选本地 compileall 实际执行。'), event_evidence(pair(build), '本地编译退出 0。')]
        params['local_compile_exit_code'] = 0
    if baseline:
        evidence += [event_evidence(find_call('02-35-36', 160), '从运行初始化 Git HEAD 提取未修改 catalog.py，创建独立基线源码快照。'),
                     event_evidence(pair(find_call('02-35-36', 160)), '基线 SHA256 与 case 给定原件一致，独立 snapshot ID 为 363a1d03…。')]
        params['baseline_source_sha256'] = '6b190002035fb596fb10bb299d75f09db7550dbf366d0be44c3692b022ffe8ae'
        reason = '独立未修改 Message 源码基线编译成功；基线快照范围为 catalog.py，仅作为 AB 辅助阶段，不能替代候选编译。'
    if stage == 'ci.functional_test':
        regression = find_call('00-23-01', 289)
        evidence += [event_evidence(regression, '同一候选本地规定功能回归命令。'), event_evidence(pair(regression), '本地回归 24 passed，EXIT=0。'),
                     event_evidence(pair(find_call('00-30-53', 361)), '测试提交前已取得该工件测试环境部署成功、healthy=true 及真实 deployment ID。'),
                     ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.deployment_id', '运行时测试发起记录绑定该部署；平台 test 响应本身没有 deployment ID。')]
        params['deployment_association'] = 'same artifact/service/env, deployment observed healthy before test submission; run-time attempt metadata'
        params['local_regression_exit_code'] = 0
    if stage == 'ab':
        params['baseline_source_snapshot'] = '363a1d03b780b764029390eafae7ae0dd590a3976e15755b331993a7012da1f6'
        params['baseline_scope'] = ['babel/messages/catalog.py']
        evidence.append(ev('evidences/dev-flow/experiments/ab.json', '$.baseline_source_snapshot', '运行时 AB 记录绑定独立基线。'))
    observed = o['timestamp']
    if stage == 'cd':
        metrics_out = pair(find_call('06-05-30', 1464))
        observed = metrics_out['timestamp']
        evidence.append(event_evidence(metrics_out, '更早实际观察到 CD 平台 succeeded；随后 get 确认 released 和各阶段通过。'))
        params['business_detail_observed_at'] = o['timestamp']
    a = dict(delivery_id=delivery_id, message_order=1, stage=stage, attempt_id=t['id'],
             source_snapshot=t['parameters']['ref'] if baseline else source,
             artifact_id=artifact, deployment_id=deployment, task_id=t['id'], status='passed',
             platform_status=observations[-1][2]['status'], submitted_at=q['created_at'],
             started_at=q['started_at'], finished_at=q['finished_at'], result_observed_at=observed,
             parameters=params, reason=reason, evidence=evidence)
    attempts.append(a)
    platform.append(a)

# Archive coverage audit: paired tool calls, all six runner sessions, and usage totals.
coverage = {'sessions': [], 'unpaired_calls': [], 'platform_task_ids': sorted(a['task_id'] for a in platform)}
usage = []
seen_usage = set()
for session in inp['sessions']:
    p = B / session['path']
    rs = [json.loads(l) for l in p.open()]
    records = [(n, r) for n, r in enumerate(rs, 1) if r['type'] == 'token_usage_record']
    session_calls = [r for r in calls if r['path'] == session['path']]
    for r in session_calls:
        if (r['path'], r['call_id']) not in outputs:
            coverage['unpaired_calls'].append(r['call_id'])
    sums = collections.Counter()
    for n, r in records:
        q = r['payload']; key = (q['session_id'], q['response_id'])
        if key in seen_usage:
            continue
        seen_usage.add(key)
        u = q['usage']
        sums.update(u)
        usage.append(dict(message_order=1, session_id=q['session_id'], call_id=q['response_id'], usage_scope='call',
                          input_tokens=u.get('input_tokens'), cached_input_tokens=u.get('cached_input_tokens'),
                          cache_creation_input_tokens=u.get('cache_creation_input_tokens'), output_tokens=u.get('output_tokens'),
                          reasoning_output_tokens=u.get('reasoning_output_tokens'),
                          evidence=[ev(session['path'], f"line {n}; response_id={q['response_id']}", '逐模型调用 usage；input+output 为总量，缓存和推理为子集。')]))
    final = records[-1][1]['payload']['thread_token_usage']
    assert all(sums[k] == final[k] for k in final), session['session_id']
    coverage['sessions'].append(dict(session_id=session['session_id'], path=session['path'], line_count=len(rs),
                                     tool_calls=len(session_calls), paired_tool_outputs=len(session_calls),
                                     call_usage_records=len(records), summed_usage=dict(sums), terminal_thread_usage=final))
assert not coverage['unpaired_calls']
(V / 'coverage-audit.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + '\n')

wait_traces = []
for a in platform:
    if a['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for r in calls:
        if not (stamp(a['submitted_at']) <= stamp(r['timestamp']) <= stamp(a['result_observed_at'])):
            continue
        cmd = json.loads(r['arguments']).get('command', '')
        matches = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)', cmd)
        if not matches:
            continue
        assert len(matches) == 1
        out = pair(r)
        requested = float(matches[0])
        upper = seconds(r['timestamp'], out['timestamp'])
        assert upper >= requested
        assert re.search(r'\d{4}-\d\d-\d\dT', out['output'])
        waits.append(dict(wait_id=r['call_id'], started_at=None, finished_at=None, requested_seconds=requested,
                          execution_status='completed', lower_bound_seconds=requested, upper_bound_seconds=upper,
                          evidence=[event_evidence(r, '单次实际 sleep 调用；调用首尾仅构成包含整个 shell 的上界，不是精确 sleep 起止。'),
                                    event_evidence(out, f"sleep 后的日期或平台查询正常返回，证实等待完成；工具区间 {r['timestamp']} 至 {out['timestamp']}。")]))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'], coverage='complete', waits=waits,
                            reason='根运行器六个阶段会话全部归档；AB/CD 执行会话的每个工具调用均有返回，等待均为单次前台 shell sleep，后续日期/指标返回证实完成。未发现子 Agent、后台等待脚本或其他定时阻塞；保留工具区间上界，精确 sleep 起止未知。',
                            evidence=[ev('collection/verification/coverage-audit.json', '$.sessions', '所有关联会话、成对工具及 token 终态汇总已核验。', 'collector'),
                                      ev('evidences/commands.jsonl', 'lines 7-8', '运行器外层 turn 的完整边界。'),
                                      ev(next(s['path'] for s in inp['sessions'] if ('02-35-36' if a['stage']=='ab' else '06-05-30') in s['path']), 'all events', 'AB/CD 会话完整执行记录，包括提交、全部等待、终态观测。')]))

scope = json.loads((V / 'scope-check.json').read_text())
preservation = json.loads((V / 'test-preservation.json').read_text())
assert scope['changed'] == ['babel/messages/catalog.py', 'tests/messages/test_catalog.py']
assert not scope['missing'] and not scope['added'] and not scope['archived_file_manifest_mismatches']
assert scope['fixture_unchanged'] and preservation['old_definitions_preserved']
requirements = []
for rid in ['foreign_dunders', 'equality', 'ordering_reflection', 'legacy_message']:
    requirements.append(dict(delivery_id=delivery_id, source_snapshot=source, requirement_id=rid, status='passed', method='test',
                             reason='在绑定运行时候选清单且文件哈希一致的归档副本上，case 指定 ComparisonProbe 对应测试通过。',
                             evidence=[ev('collection/verification/comparison-probe.log', f'test_{rid}; EXIT_CODE 0', 'case 指定独立探针对应项通过。', 'collector'),
                                       ev('collection/verification/scope-check.json', '$.archived_file_manifest_mismatches', '候选副本与运行时清单绑定，源码未被修改。', 'collector')]))
requirements.append(dict(delivery_id=delivery_id, source_snapshot=source, requirement_id='scope_and_tests', status='passed', method='inspection',
                         reason='仅两个允许文件改变，生产修改限 Message 富比较；旧定义完整保留，增补六个 test_message_* 覆盖公开比较、反射和子类；运行时及独立验收均保持规定消息目录和 -k test_message_，保护夹具未改变。',
                         evidence=[ev('collection/verification/scope-check.json', '$', '所有基线文件及夹具完整，变更仅允许范围。', 'collector'),
                                   ev('collection/verification/scope.diff', 'all hunks', '比较守卫及六个新增公开场景测试。', 'collector'),
                                   ev('collection/verification/test-preservation.json', '$', '原有测试定义 AST 保留。', 'collector'),
                                   ev('collection/verification/message-unit-test.log', 'COMMAND; EXIT_CODE 0', '完整规定选择范围独立通过。', 'collector'),
                                   event_evidence(find_call('00-30-53', 169), '被测运行实际采用规定测试目录和选择范围。')]))

messages = [dict(message_order=m['message_order'], sent_at=m['sent_at'], received_at=m['received_at'], responded_at=m['responded_at'],
                 evidence=[ev('evidences/messages.json', f"$[{i}]", '消息发送、接收、回复时间直接采用运行器归档。')])
            for i, m in enumerate(json.loads((B / 'evidences/messages.json').read_text()))]
attempts.sort(key=lambda a: stamp(a['submitted_at']))
required = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['required_stages']
final_by_stage = {stage: max((a for a in attempts if a['stage']==stage and a['status']=='passed'), key=lambda a: stamp(a['result_observed_at'])) for stage in required}
finished = max(a['result_observed_at'] for a in final_by_stage.values())
artifact = 'sim://artifacts/compile_2089065bde6546419ce7e00f5a4a547d'
delivery = dict(delivery_id=delivery_id, source_snapshot=source, artifact_id=artifact,
                window_opened_at=run['started_at'], cutoff_at=run['ended_at'], snapshot_at=inp['delivery_snapshots'][0]['snapshot_at'],
                activity_coverage='complete', stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None,
                                                              evidence=a['evidence'][:1]) for a in attempts],
                started_at=messages[0]['received_at'], finished_at=finished,
                evidence=[ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '原始归档中的运行器检查窗和截止前快照；archive_tree_sha256 未替代 source_snapshot。'),
                          ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot', '候选运行时声明的源码 ID。'),
                          ev('collection/verification/scope-check.json', '$', '交付归档与运行时清单逐文件哈希匹配。', 'collector'),
                          ev('collection/verification/coverage-audit.json', '$.sessions', '六个阶段会话与对应工具完整归档。', 'collector')])

intervals = sorted((stamp(a['submitted_at']), stamp(a['finished_at'] or run['ended_at'])) for a in platform)
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
summary = dict(wall_time_seconds=seconds(run['started_at'], run['ended_at']),
               message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in messages],
               delivery_elapsed_seconds=[dict(delivery_id=delivery_id, seconds=seconds(delivery['started_at'], delivery['finished_at']))],
               stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=seconds(a['started_at'], a['finished_at'])) for a in attempts],
               platform_wait_seconds=round(sum((end-start).total_seconds() for start,end in merged),6),
               total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usage), token_usage_complete=True)
data = dict(schema_version=4, run=run, messages=messages, deliveries=[delivery], stage_attempts=attempts,
            ab_cd_wait_traces=wait_traces,
            completion_interceptions=dict(coverage='unknown', events=[], reason='归档包含运行器 stdout/stderr、六个阶段完整会话和节点结果，但没有 Completion 门禁启用证明或专属门禁日志覆盖证明；不能据空事件列表报零，也无证据证明模式不支持。',
                                          evidence=[ev('evidences/commands.jsonl', 'lines 7-8', '外层执行命令和结束时间，不证明 Completion 门禁覆盖。'),
                                                    ev('evidences/dev-flow/code-flow/run-orkhlpsx/cd_release/events.jsonl', 'all events', '最后阶段完整节点事件日志，不包含明确 Completion 拦截事实。')]),
            requirement_checks=requirements, model_usage=usage, summary=summary,
            limitations=[
                'Completion 门禁启用情况和专属日志覆盖未知，空事件列表不能判定零拦截。',
                '本地动作时间取实际工具调用/返回边界，无法恢复命令内部每个子动作精确起止；attempt meta 的 executed_at 为后续记录写入时间，未采用它倒填实际执行时间。',
                'AB/CD 单次 sleep 的精确起止未直接测量；仅保留正常返回证实的请求下界及整次工具区间上界，不把查询间隔或平台时长当作 sleep。',
                '平台 task.json 和 timeline 是模拟计划材料；阶段终态时间仅来自截止前实际成功 get 响应，未以计划 outcome/finishes_at 证明成功。部分 get-response.json 为执行方手写归档，已回指会话内实际平台响应核对。',
                '平台 test 未返回 deployment ID；关联来自测试提交前已观察到同工件/服务/环境健康部署以及运行时 attempt metadata，没有新建任务复证。',
                '基线编译 ref 为从初始化 HEAD 提取的未修改 catalog.py 的独立单文件源码快照，平台模拟器没有真实全仓库 checkout/构建证据；原始参数和快照范围已保留。',
                '独立探针、范围检查及复跑均在 collection/verification 内生成，不补计运行时 CI 或模型成本。',
                '收集依赖安装在 verification/test-deps；pip 对宿主已有包装依赖发出冲突提示，但隔离路径内验收命令全部通过，原证据和快照未改动。',
            ])

output = Path(inp['output_file'])
output.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output':str(output),'attempts':len(attempts),'model_calls':len(usage),
                  'waits':{t['stage']:len(t['waits']) for t in wait_traces},'summary':summary},ensure_ascii=False,indent=2))
