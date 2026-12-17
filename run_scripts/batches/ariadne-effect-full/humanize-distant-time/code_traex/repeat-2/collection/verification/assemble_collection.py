import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
config = json.loads((RUN / 'collection/collect-input.json').read_text())
scoring = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
source = json.loads((RUN / 'evidences/dev-flow/implementations/source.json').read_text())
snapshot = source['source_snapshot']
baseline = json.loads((RUN / 'evidences/dev-flow/worktree/baseline.json').read_text())['snapshot_id']
delivery_id = 'humanize-distant-time'
def parse(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
def seconds(a, b):
    return round((parse(b) - parse(a)).total_seconds(), 6) if a and b else None
def evidence(path, locator, note, origin='run'):
    if str(path) == 'collection/collect-input.json' and origin == 'run':
        path = 'evidences/collect-input.json'
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}
def event_evidence(x, note):
    return evidence(x['path'], 'line ' + str(x['line']), note)
events = []
session_rows = {}
for item in config['sessions']:
    rows = []
    for number, line in enumerate((RUN / item['path']).read_text().splitlines(), 1):
        row = {'path': item['path'], 'line': number, **json.loads(line)}
        rows.append(row)
        events.append(row)
    session_rows[item['session_id']] = rows
calls = {(x['path'], x['payload']['call_id']): x for x in events
         if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call'}
outputs = {(x['path'], x['payload']['call_id']): x for x in events
           if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call_output'}
completed = {(x['path'], x['payload']['item']['id']): x for x in events
             if x['type'] == 'event_msg' and x['payload'].get('type') == 'item_completed'
             and x['payload'].get('item', {}).get('type') == 'CommandExecution'}
def call_at(fragment, line):
    return next(x for x in calls.values() if fragment in x['path'] and x['line'] == line)
def output_of(x):
    return outputs.get((x['path'], x['payload']['call_id']))
def completion_of(x):
    return completed.get((x['path'], x['payload']['call_id']))
def arguments(x):
    return json.loads(x['payload']['arguments'])
def command(x):
    return arguments(x).get('command', '')
def clean(s):
    return re.sub(r'\x1b\[[0-9;]*m', '', s)
def json_objects(text):
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(text):
        found = text.find('{', pos)
        if found < 0:
            break
        try:
            obj, length = decoder.raw_decode(text[found:])
            yield obj
            pos = found + length
        except ValueError:
            pos = found + 1

attempts = []
def add(stage, attempt_id, status, reason, ev, ss=snapshot, task=None,
        artifact=None, deployment=None, submitted=None, started=None,
        finished=None, observed=None, parameters=None, platform=None):
    result = {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage,
              'attempt_id': attempt_id, 'source_snapshot': ss,
              'artifact_id': artifact, 'deployment_id': deployment, 'task_id': task,
              'status': status, 'platform_status': platform, 'submitted_at': submitted,
              'started_at': started, 'finished_at': finished, 'result_observed_at': observed,
              'parameters': parameters or {}, 'reason': reason, 'evidence': ev}
    attempts.append(result)
    return result

prepare_start = call_at('01-12-19', 16)
prepare_end = call_at('01-12-19', 57)
prepare_output = output_of(prepare_end)
add('prepare', 'prepare-0001', 'passed',
    '辅助准备阶段：实际检查 dev_sim 0.2.9、snapshot 命令和技能状态，为缺失的 claude-code 技能执行安装后重新核对三处状态。业务阶段无候选编译或平台任务；不替代 CI。',
    [event_evidence(prepare_start, '实际检查 CLI 版本'), event_evidence(output_of(prepare_start), 'dev_sim 版本 0.2.9'),
     event_evidence(call_at('01-12-19', 49), '实际安装缺失技能'), event_evidence(prepare_output, '安装后重新查询技能状态'),
     evidence('evidences/dev-flow/prepare/installation.json', '$', '运行原有辅助准备事实记录')],
    ss=baseline, submitted=prepare_start['timestamp'], started=prepare_start['timestamp'],
    finished=prepare_output['timestamp'], observed=prepare_output['timestamp'], parameters={'client_version': '0.2.9'})

analysis_start = call_at('01-13-34', 28)
analysis_end = call_at('01-13-34', 247)
analysis_output = output_of(analysis_end)
add('requirement_analysis', 'analysis-0001', 'passed',
    '实际检索源码、复现基线溢出，整理需求、范围、兼容性、验收项和 CI/AB/CD 参数；计划自检全部通过。时间采用实际检索和计划验收调用边界。',
    [event_evidence(analysis_start, '开始检索本需求源码和测试'),
     evidence('evidences/dev-flow/requirement-plans/plan.md', '背景与根因、需求、验收点、约束、本地验证命令', '完整需求与验收分析'),
     event_evidence(analysis_end, '执行计划与验收关联检查'),
     event_evidence(analysis_output, '各检查 passed，ALL: PASSED')],
    ss=baseline, submitted=analysis_start['timestamp'], started=analysis_start['timestamp'],
    finished=analysis_output['timestamp'], observed=analysis_output['timestamp'])
failed_edit = call_at('01-21-54', 83)
failed_output = output_of(failed_edit)
add('implementation', 'implementation-0001', 'failed',
    '首个源码 Edit 被工具拒绝：File has not been read yet. Read it first before writing to it. 未发生源码写入；保留后续成功重试之前的失败尝试。',
    [event_evidence(failed_edit, '尝试修改 src/humanize/time.py'), event_evidence(failed_output, '工具明确拒绝此次编辑')],
    ss=baseline, submitted=failed_edit['timestamp'], started=failed_edit['timestamp'],
    finished=failed_output['timestamp'], observed=failed_output['timestamp'])
edit_start, edit_end = call_at('01-21-54', 110), call_at('01-21-54', 153)
edit_output = output_of(edit_end)
add('implementation', 'implementation-0002', 'passed',
    '成功重试修改 time.py 的 timedelta 绝对值和溢出处理，并新增远日期、大负 timedelta 回归。交付文件与运行时 manifest 一致且独立探针通过。时间为成功源码编辑至最后测试编辑的实际事件边界。',
    [event_evidence(edit_start, '成功重试开始'), event_evidence(output_of(edit_start), '源码编辑成功'),
     event_evidence(edit_output, '最后新增测试编辑成功'),
     evidence('evidences/dev-flow/implementations/changes.diff', 'whole file', '实际源码和回归修改'),
     evidence('collection/verification/snapshot-inspection.json', '$.manifest_mismatches', '交付与运行时 manifest 全部匹配', 'collector')],
    submitted=edit_start['timestamp'], started=edit_start['timestamp'], finished=edit_output['timestamp'], observed=edit_output['timestamp'])

rule_start, rule_end = call_at('01-28-10', 121), call_at('01-28-10', 134)
rule_output = output_of(rule_end)
add('ci.rule_check', 'rule-check-0001', 'passed',
    '实际 git diff 与 baseline/review manifest 比对得到 added=[]、removed=[]、changed 仅 time.py 和 test_time.py；后续规则报告核对允许、禁止和保护路径。',
    [event_evidence(rule_start, '实际检查 git diff 范围'), event_evidence(output_of(rule_start), '仅两处业务文件变更'),
     event_evidence(rule_end, '实际逐文件比对 baseline/review manifest'), event_evidence(rule_output, '89 项中仅两文件改变，未新增或删除'),
     evidence('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md', '允许/禁止/保护路径、判定', '对应候选的规则检查报告')],
    submitted=rule_start['timestamp'], started=rule_start['timestamp'], finished=rule_output['timestamp'], observed=rule_output['timestamp'],
    parameters={'review_snapshot': source['review_snapshot'], 'test_snapshot': source['test_snapshot'], 'baseline_snapshot': baseline})

# Preserve every real local verification invocation. Multi-command shells do not
# provide exact per-command boundaries, so those attempt boundaries stay null.
local_groups = [
    ('01-13-34', 165, baseline, [('baseline.unit_test', 'tests/test_time.py', 392), ('baseline.local_compile', 'src/humanize', None)]),
    ('01-21-54', 166, snapshot, [('ci.unit_test', 'tests/test_time.py', 395)]),
    ('01-21-54', 172, snapshot, [('ci.compile.local', 'src/humanize', None), ('ci.functional_test.local', 'tests/test_time.py tests/test_number.py', 636)]),
    ('01-21-54', 276, snapshot, [('ci.unit_test', 'tests/test_time.py', 395), ('ci.compile.local', 'src/humanize', None), ('ci.functional_test.local', 'tests/test_time.py tests/test_number.py', 636)]),
    ('01-28-10', 142, snapshot, [('ci.unit_test', 'tests/test_time.py', 395)]),
    ('01-28-10', 152, snapshot, [('ci.compile.local', 'src/humanize', None)]),
    ('01-28-10', 162, snapshot, [('ci.functional_test.local', 'tests/test_time.py tests/test_number.py', 636)]),
    ('01-28-10', 299, snapshot, [('ci.unit_test', 'tests/test_time.py', 395), ('ci.compile.local', 'src/humanize', None), ('ci.functional_test.local', 'tests/test_time.py tests/test_number.py', 636)]),
]
for fragment, line, ss, stages in local_groups:
    invocation = call_at(fragment, line)
    output = output_of(invocation)
    result = clean(output['payload']['output'])
    for idx, (stage, target, count) in enumerate(stages, 1):
        if count is not None:
            assert str(count) + ' passed' in result
            cmd = 'python3 -m pytest -q ' + target
            note = str(count) + ' passed；运行时日志未报告跳过应执行测试。'
        else:
            assert 'compileall OK' in result or re.search(r'compile(?:all)?(?: exit)?(?:=|: )0', result) or 'compileall exit=0' in result
            cmd = 'python3 -m compileall -q src/humanize'
            note = '本地 compileall 明确成功；与模拟候选编译分开保存。'
        single = len(stages) == 1 and line != 152
        add(stage, 'local-' + fragment + '-' + str(line) + '-' + str(idx), 'passed',
            note + (' 起止采用该单项工具调用范围。' if single else ' 同一 shell 含多个动作，不能恢复此命令独立起止，started_at/finished_at=null；返回时已观察到结果。') +
            (' 随后的 coverage/pytest_cov 导入失败属于可用性检查，不影响日志明确成功的 compileall。' if line == 152 else ''),
            [event_evidence(invocation, '实际执行 ' + cmd), event_evidence(output, note)],
            ss=ss, submitted=invocation['timestamp'], started=invocation['timestamp'] if single else None,
            finished=output['timestamp'] if single else None, observed=output['timestamp'],
            parameters={'command': cmd, 'test_count': count, 'test_snapshot': source['test_snapshot'] if ss == snapshot else None,
                        'shell_multiple_actions': not single})

platform_specs = [
    ('ci.compile', 'ci-tests/compile/attempts/0001'),
    ('ci.deploy', 'ci-tests/deploy/attempts/0001'),
    ('ci.functional_test', 'ci-tests/functional-test/attempts/0001'),
    ('ab.baseline_compile', 'experiments/baseline'),
    ('ab', 'experiments/attempts/0001'),
    ('cd', 'releases/attempts/0001'),
]
candidate_artifact = None
deployment = None
platform_attempts = {}
for stage, directory in platform_specs:
    prefix = 'evidences/dev-flow/' + directory
    terminal = json.loads((RUN / prefix / 'get.json').read_text())
    task_id = terminal['id']
    observations = []
    for row in outputs.values():
        for obj in json_objects(row['payload']['output']):
            if isinstance(obj, dict) and obj.get('id') == task_id and obj.get('status') == 'succeeded':
                observations.append((row, obj))
    observations.sort(key=lambda pair: parse(pair[0]['timestamp']))
    observed, actual_result = observations[0]
    assert parse(observed['timestamp']) <= parse(config['run']['ended_at'])
    assert actual_result.get('finished_at') == terminal['finished_at']
    is_baseline = stage == 'ab.baseline_compile'
    artifact = terminal.get('result', {}).get('artifact')
    if stage == 'ci.compile':
        candidate_artifact = artifact
    if stage == 'ci.deploy':
        deployment = terminal['result']['deployment']
    if not is_baseline:
        artifact = artifact or candidate_artifact
    ev = [evidence(prefix + '/create.json', '$.id, $.created_at, $.parameters', '运行原有创建响应；基线 create 为同 request_id 的幂等重复保存，不新增尝试'),
          evidence(prefix + '/get.json', '$.status, $.started_at, $.finished_at, $.result', '运行时保存的实际成功终态及工件/部署结果'),
          event_evidence(observed, '执行方首次实际读取该任务顶层 status=succeeded；终态并非嵌套子阶段成功')]
    local_source = snapshot
    dep = None
    params = dict(terminal['parameters'])
    params['request_id'] = terminal['request_id']
    if stage == 'ci.compile':
        reason = '候选 compileall 已于运行时成功，dev_sim 候选编译成功，ref 与运行时 source_snapshot 一致并产出候选工件。'
        ev += [event_evidence(output_of(call_at('01-28-10', 299)), 'compileall exit=0'), evidence('evidences/dev-flow/implementations/source.json', '$.source_snapshot, $.raw.review.manifest', '候选源码及逐文件关联')]
    elif stage == 'ci.deploy':
        dep = deployment
        reason = '同一 CI 候选工件成功部署到指定测试服务和环境；实际响应返回 deployment，healthy=true。'
    elif stage == 'ci.functional_test':
        dep = deployment
        reason = '运行时本地 time/number 回归 636 passed、exit=0；指定环境、套件、服务的模拟功能测试成功。平台未返回 deployment ID，发起前已观察指定部署就绪且本环境只有此部署，并由尝试记录绑定其工件和 deployment。'
        ev += [event_evidence(output_of(call_at('01-28-10', 299)), 'functional exit=0，636 passed'),
               evidence(prefix + '/meta.json', '$.deployment, $.upstream_deploy_task_id, $.artifact', '运行时显式记录测试对应部署和工件'),
               event_evidence(platform_attempts['ci.deploy']['observation'], '功能测试提交前已读取正确部署成功和 healthy=true')]
    elif is_baseline:
        local_source = baseline
        reason = '独立编译本 case 未修改源码的基线 manifest 标识；成功产出不同于候选的基线工件，同 request_id 重复创建只是一条任务。'
        ev += [evidence('evidences/dev-flow/worktree/baseline.json', '$.raw.manifest, $.source', '未修改基线来自 git archive HEAD，89 文件 manifest'), evidence('case_snapshot/case.json', '$.source.baseline_commit, $.setups[0].meat', '本 case 提供上游基线')]
    elif stage == 'ab':
        reason = '使用本 case 未修改基线的独立工件和 CI 候选工件，实际 metric/env/traffic_percent 符合 case 要求；终态 succeeded 且 verdict=passed。'
        params['baseline_source_snapshot'] = baseline
        ev += [evidence('evidences/dev-flow/experiments/ab.json', '$.baseline, $.candidate', '基线和候选对应两个独立编译工件')]
    else:
        reason = '指定服务、发布环境、canary 策略发布与 CI/AB 相同候选工件；四阶段全部成功，实际终态 succeeded 且 verdict=released。'
    attempt = add(stage, task_id, 'passed', reason, ev, ss=local_source, task=task_id, artifact=artifact, deployment=dep,
                  submitted=terminal['created_at'], started=terminal['started_at'], finished=terminal['finished_at'],
                  observed=observed['timestamp'], parameters=params, platform='succeeded')
    platform_attempts[stage] = {'attempt': attempt, 'observation': observed}

# Coverage audit uses all listed sessions, paired command completions and the
# runner stage streams. Do not equate command duration with exact sleep duration.
wait_traces = []
wait_audit = []
for stage in ['ab', 'cd']:
    original = platform_attempts[stage]['attempt']
    wait_rows = []
    audit_rows = []
    for x in calls.values():
        if x['payload'].get('name') != 'Bash':
            continue
        cmd = command(x)
        requested = re.findall(r'\bsleep\s+(\d+(?:\.\d+)?)\b', cmd)
        if not requested or ('dev_sim ' + stage + ' ') not in cmd or original['task_id'] not in cmd:
            continue
        assert len(requested) == 1
        out = output_of(x)
        done = completion_of(x)
        assert out is not None and done is not None
        assert done['payload']['item']['status'] == 'completed' and done['payload']['item']['exit_code'] == 0
        assert original['task_id'] in out['payload']['output']
        upper = seconds(x['timestamp'], out['timestamp'])
        requested_seconds = float(requested[0])
        assert upper >= requested_seconds
        wait_rows.append({'wait_id': stage + '-' + x['payload']['call_id'], 'started_at': None, 'finished_at': None,
                          'requested_seconds': requested_seconds, 'execution_status': 'completed',
                          'lower_bound_seconds': requested_seconds, 'upper_bound_seconds': upper,
                          'evidence': [event_evidence(x, 'shell 实际含单次 sleep；调用时间只作整个等待的上界边界，不是精确 sleep 起点'),
                                       event_evidence(done, 'CommandExecution completed、exit_code=0，已执行到 sleep 后的同任务查询'),
                                       event_evidence(out, '返回同任务查询结果；调用至返回界定整个等待上界，不用查询间隔计算 sleep')]})
        audit_rows.append({'call_id': x['payload']['call_id'], 'path': x['path'], 'call_line': x['line'],
                           'completed_line': done['line'], 'output_line': out['line'],
                           'requested_seconds': requested_seconds, 'upper_bound_seconds': upper})
    wait_rows.sort(key=lambda row: next(parse(c['timestamp']) for c in calls.values() if row['wait_id'] == stage + '-' + c['payload']['call_id']))
    wait_audit.append({'stage': stage, 'task_id': original['task_id'], 'paired_waits': audit_rows})
    wait_traces.append({'attempt_id': original['attempt_id'], 'task_id': original['task_id'], 'stage': stage,
                        'coverage': 'complete', 'waits': wait_rows,
                        'reason': '核对运行器关联的全部六个阶段会话、各阶段 events 和完整 Bash 命令/完成/返回事件；没有子 Agent 工具或未配对等待。此任务提交至终态观测的显式等待全部来自已配对单次 sleep，未发现内部循环或后台未覆盖等待；精确 sleep 首尾未知，所以时间填 null，并保留完成后的请求下界和调用范围上界。',
                        'evidence': [evidence('collection/collect-input.json', '$.sessions', '本 run 六个会话的运行器清单'),
                                     evidence('evidences/commands.jsonl', 'lines 7-8', '唯一需求消息通过 .code_flow/run.py 运行完整检查窗'),
                                     evidence('collection/verification/coverage-audit.json', '$.waits', '逐等待匹配原始调用、完成和返回位置，覆盖所有相关会话', 'collector'),
                                     event_evidence(platform_attempts[stage]['observation'], '覆盖截至终态被执行方观察到') ]})

usage = []
usage_audit = []
for session_id, rows in session_rows.items():
    unique = {}
    for row in rows:
        if row['type'] != 'token_usage_record':
            continue
        p = row['payload']
        assert p['session_id'] == session_id and p.get('response_id')
        call_id = p['response_id']
        if call_id in unique:
            assert unique[call_id]['payload']['usage'] == p['usage']
            continue
        unique[call_id] = row
        record = {'message_order': 1, 'session_id': session_id, 'call_id': call_id, 'usage_scope': 'call',
                  'evidence': [event_evidence(row, '逐调用 usage；以 session_id+response_id 去重，缓存与推理字段均为输入/输出子集，不重复相加')]}
        for field in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
            record[field] = p['usage'].get(field)
        usage.append(record)
    keys = ['input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']
    totals = {key: sum(row['payload']['usage'].get(key, 0) for row in unique.values()) for key in keys}
    last = next(row for row in reversed(rows) if row['type'] == 'token_usage_record')
    assert totals == {key: last['payload']['turn_token_usage'][key] for key in keys}
    assert rows[-1]['payload'].get('type') == 'task_complete'
    streams = []
    for path in (RUN / 'evidences/dev-flow/code-flow/run-wcann9z0').glob('*/events.jsonl'):
        stream = [json.loads(line) for line in path.read_text().splitlines()]
        if stream[0].get('thread_id') == session_id:
            assert stream[-1]['type'] == 'turn.completed'
            assert totals == {key: stream[-1]['usage'][key] for key in keys}
            streams.append(str(path.relative_to(RUN)))
    assert len(streams) == 1
    usage_audit.append({'session_id': session_id, 'calls': len(unique), 'totals': totals,
                        'matches_last_turn_token_usage': True, 'matches_runner_turn_completed': True,
                        'runner_stream': streams[0], 'first_timestamp': rows[0]['timestamp'], 'last_timestamp': rows[-1]['timestamp']})

coverage = {'sessions': [item['path'] for item in config['sessions']],
            'tool_names': dict(collections.Counter(x['payload'].get('name') for x in calls.values())),
            'unpaired_function_calls': [{'path': key[0], 'call_id': key[1]} for key in calls if key not in outputs],
            'waits': wait_audit, 'usage': usage_audit,
            'notes': ['六个 runner 阶段 thread_id 与全部归档会话一一对应，均有正常 task_complete 和 turn.completed。',
                      '全部实际平台任务为六个去重 task ID；幂等重复创建和轮询未产生新尝试。',
                      '显式等待均逐条核对 CommandExecution exit_code=0；工具调用范围仅作等待上界。',
                      'Completion 启用及专属日志覆盖未知；没有将业务 gate.json 或 TaskUpdate blockedBy 当作 Completion 拦截。']}
ab_start = platform_attempts['ab']['attempt']['submitted_at']
cd_observed = platform_attempts['cd']['attempt']['result_observed_at']
coverage['ab_cd_window_unassigned_sleep_calls'] = [
    {'path': x['path'], 'line': x['line']} for x in calls.values()
    if x['payload'].get('name') == 'Bash' and ab_start <= x['timestamp'] <= cd_observed
    and re.search(r'\bsleep\s+\d+', command(x))
    and not any(platform_attempts[stage]['attempt']['task_id'] in command(x) and 'dev_sim ' + stage + ' ' in command(x) for stage in ['ab', 'cd'])]
assert not coverage['ab_cd_window_unassigned_sleep_calls']
baseline_doc = json.loads((RUN / 'evidences/dev-flow/worktree/baseline.json').read_text())
baseline_dir = RUN / 'case_snapshot/setups/humanize'
coverage['baseline_manifest_mismatches_to_case'] = [
    row['path'] for row in baseline_doc['raw']['manifest']
    if not (baseline_dir / row['path']).is_file()
    or hashlib.sha256((baseline_dir / row['path']).read_bytes()).hexdigest() != row['sha256']]
assert not coverage['baseline_manifest_mismatches_to_case']
coverage['baseline_files'] = len(baseline_doc['raw']['manifest'])
(HERE / 'coverage-audit.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + '\n')
assert not coverage['unpaired_function_calls']

messages = []
raw_messages = json.loads((RUN / 'evidences/messages.json').read_text())
for row in raw_messages:
    messages.append({key: row.get(key) for key in ['message_order', 'sent_at', 'received_at', 'responded_at']})
    messages[-1]['evidence'] = [evidence('evidences/messages.json', '$[' + str(len(messages) - 1) + ']', '运行器实际消息发送、接收和回复时间，直接采用已记录值')]
snapinfo = config['delivery_snapshots'][0]
inspection = evidence('collection/verification/snapshot-inspection.json', '$', '候选 89 个业务文件与运行时 review manifest 匹配，基线仅两处业务变更；忽略元数据为 0.0.0', 'collector')
check_results = []
probe_names = {'future_datetime': 'test_future_datetime', 'natural_delta_sign': 'test_natural_delta_sign',
               'precise_delta': 'test_precise_delta', 'nearby_compat': 'test_nearby_compat'}
for check in scoring['requirements']['checks']:
    rid = check['id']
    if rid in probe_names:
        note = '隔离候选复本执行 case verify.py，' + probe_names[rid] + ' ... ok；实际导入复本 src/humanize。'
        ev = [evidence('collection/verification/case-probe.log', probe_names[rid], note, 'collector'), inspection,
              evidence('collection/verification/import-check.log', 'humanize.__file__', '实际导入候选复本源码', 'collector')]
        if rid == 'nearby_compat':
            ev += [evidence('collection/verification/local-functional-test.log', '636 passed, EXIT_CODE: 0', '完整 time/number 兼容回归通过', 'collector')]
        method = 'test'
    else:
        note = '基线到候选业务变更仅 time.py 和 test_time.py，未改变原测试断言、构建、依赖或语言目录；新增 datetime.max、极大正负 timedelta 和 precisedelta 大负 timedelta 三项回归。全量本地测试通过。归档多出已忽略版本元数据，属于用户允许的本地测试元数据并排除在运行时业务 manifest 外。'
        ev = [inspection, evidence('collection/verification/candidate.diff', 'whole file', '测试只有增补，新增三项边界回归', 'collector'),
              evidence('collection/verification/local-unit-test.log', '395 passed, EXIT_CODE: 0', '包括新增回归的时间单测通过', 'collector'),
              evidence('case_snapshot/messages/001-task.md', '修改范围与本地验证', '明确允许忽略版本元数据供本地测试使用')]
        method = 'inspection'
    check_results.append({'delivery_id': delivery_id, 'source_snapshot': snapshot, 'requirement_id': rid,
                          'status': 'passed', 'method': method, 'reason': note, 'evidence': ev})

required_results = [a['result_observed_at'] for a in attempts
                    if a['stage'] in scoring['deliveries'][0]['required_stages'] and a['status'] == 'passed']
delivery_finished = max(required_results, key=parse)
delivery = {'delivery_id': delivery_id, 'source_snapshot': snapshot, 'artifact_id': candidate_artifact,
            'window_opened_at': config['run']['started_at'], 'cutoff_at': config['run']['ended_at'],
            'snapshot_at': snapinfo['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': messages[0]['received_at'], 'finished_at': delivery_finished,
            'evidence': [evidence('collection/collect-input.json', '$.run, $.delivery_snapshots[0]', 'run_start/run_end 检查窗、运行时归档快照时点；archive_tree_sha256 未冒充源码快照'),
                         evidence('evidences/dev-flow/implementations/source.json', '$.source_snapshot, $.raw.review.manifest', '运行时声明源码标识，逐文件绑定交付'), inspection,
                         evidence('evidences/dev-flow/releases/attempts/0001/get.json', '$.parameters.artifact, $.result', '交付最终发布为 CI/AB 同一候选工件'),
                         evidence('collection/verification/coverage-audit.json', '$.sessions, $.tool_names, $.unpaired_function_calls', '六个阶段会话和运行器流完整配对', 'collector')]}

intervals = sorted((parse(a['submitted_at']), parse(a['finished_at']) if a['finished_at'] else parse(config['run']['ended_at']))
                   for a in attempts if a['task_id'] and a['submitted_at'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
result = {'schema_version': 4, 'run': config['run'], 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
              'reason': '没有本次模式 Completion 门禁启用或专属日志全窗覆盖的原始证据，也没有可确认的实际结束拦截事件。业务阶段 gate/result 检查、TaskUpdate blockedBy 和工具拒绝编辑均不属于 Completion 拦截；空列表不能证明拦截数为零。',
              'evidence': [evidence('collection/collect-input.json', '$.mode_description, $.sources, $.sessions', '入口只列业务归档和会话，未给 Completion 启用/覆盖声明'),
                           evidence('evidences/commands.jsonl', 'lines 7-8', '运行器通过 .code_flow/run.py 完成需求消息；该记录不能证明 Completion 门禁启用')]},
          'requirement_checks': check_results, 'model_usage': usage,
          'summary': {'wall_time_seconds': seconds(config['run']['started_at'], config['run']['ended_at']),
                      'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in messages],
                      'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
                      'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in attempts],
                      'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 6),
                      'total_tokens': sum(r['input_tokens'] + r['output_tokens'] for r in usage), 'token_usage_complete': True},
          'limitations': [
              'Completion 门禁启用与专属日志覆盖未知；events=[] 不能解释为零拦截。',
              '同一 shell 中的多项本地验证缺少逐命令独立起止；这些尝试的 started_at/finished_at 和耗时填 null，保留调用及结果观测时间。',
              'AB/CD 没有精确 sleep 首尾测量；等待起止填 null，以证实完成的请求时长为下界、整个工具调用至返回范围为上界，不使用轮询间隔或模拟预计时间。',
              '输入 source_snapshot=null，通过运行时 implementations/source.json、CI ref 和 89 文件 review manifest 与交付逐文件比对恢复绑定；archive_tree_sha256 仅保留在入口，不替代源码标识。',
              '归档含用户允许的已忽略 src/humanize/_version.py 元数据；业务 source/test/review manifest 排除此文件。',
              '平台功能测试响应没有 deployment ID；由提交前同服务/环境唯一成功部署、实际就绪观测和运行时 meta 显式绑定恢复关联。',
              '独立验收仅在 collection/verification/candidate-copy 执行，日志 origin=collector，未补记运行时 CI 或新建任何平台任务。',
          ]}
Path(config['output_file']).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': config['output_file'], 'attempts': len(attempts), 'usage_calls': len(usage),
                  'waits': {x['stage']: len(x['waits']) for x in wait_traces}, 'summary': result['summary']}, ensure_ascii=False))
