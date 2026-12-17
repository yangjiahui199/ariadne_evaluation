"""Collect this run's archived facts; never execute archived commands."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
entry = json.loads((B / 'collection/collect-input.json').read_text())
archived_entry = json.loads((B / 'evidences/collect-input.json').read_text())
assert entry['run'] == archived_entry['run']
assert entry['delivery_snapshots'] == archived_entry['delivery_snapshots']
run = entry['run']
session_path = B / entry['sessions'][0]['path']
S = str(session_path.relative_to(B))
rows = [json.loads(line) for line in session_path.read_text().splitlines()]
delivery_id = 'humanize-distant-time'
snapshot = 'bb8e14bb591e52a7a180b8b373bf389d17b075710de87e1473d86a9cd24bba43'
baseline_snapshot = 'c6c168aba21fd44f2dae5b36c45e05d19ca89e5f95d1ffc9f219ed9759293eed'
snapshot_path = 'evidences/delivery-snapshots/humanize-distant-time'
scope = json.loads((V / 'scope.json').read_text())
verification = json.loads((V / 'verification-runs.json').read_text())
assert all(x['exit_code'] == 0 for x in verification)
assert scope['original_unchanged_after_tests']
assert scope['source_changes'] == ['src/humanize/time.py', 'tests/test_time.py']

def stamp(value):
    return dt.datetime.fromtimestamp(value / 1000, dt.timezone.utc).isoformat(
        timespec='milliseconds').replace('+00:00', 'Z')

def time(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00'))

def elapsed(start, end):
    return round((time(end) - time(start)).total_seconds(), 6) if start and end else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(line, note):
    return ev(S, 'line ' + str(line) + '; ordinal ' + str(rows[line-1]['ordinal']), note)

def ve(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

def objects(text):
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(text):
        start = text.find('{', pos)
        if start == -1:
            break
        try:
            obj, length = decoder.raw_decode(text[start:])
            pos = start + length
            yield obj
        except ValueError:
            pos = start + 1

calls, outputs, items = {}, {}, {}
for line, row in enumerate(rows, 1):
    p = row.get('payload', {})
    if row['type'] == 'response_item' and p.get('type') == 'function_call':
        calls[p['call_id']] = (line, row, json.loads(p['arguments']))
    if row['type'] == 'response_item' and p.get('type') == 'function_call_output':
        outputs[p['call_id']] = (line, row)
    if row['type'] == 'event_msg' and p.get('type') == 'item_completed':
        item = p.get('item', {})
        if item.get('type') in ['CommandExecution', 'FileChange']:
            items[item['id']] = (line, row)
assert set(calls) == set(outputs)
assert len(calls) == 256

def item_times(call_id):
    p = items[call_id][1]['payload']
    return stamp(p['started_at_ms']), stamp(p['completed_at_ms'])

def observation(call_id):
    return outputs[call_id][1]['timestamp']

def evidence_for_call(call_id, note):
    return [se(calls[call_id][0], '实际工具调用：' + note),
            se(items[call_id][0], '工具实际完成事件、退出码与结果：' + note),
            se(outputs[call_id][0], '执行方收到工具响应：' + note)]

audit_calls = []
for call_id, (line, row, arguments) in calls.items():
    record = {'call_id': call_id, 'name': row['payload']['name'], 'call_line': line,
              'call_at': row['timestamp'], 'arguments': arguments,
              'output_line': outputs[call_id][0],
              'output_at': outputs[call_id][1]['timestamp'],
              'item_line': items[call_id][0] if call_id in items else None}
    if call_id in items:
        item = items[call_id][1]['payload']['item']
        record.update({'exit_code': item.get('exit_code'), 'status': item.get('status')})
    audit_calls.append(record)

session_index = json.loads((B / 'evidences/trae/session-index.json').read_text())
assert session_index['coverage'] == 'complete'
assert session_index['missing_session_ids'] == []
assert len(session_index['sessions']) == 1
assert not any('agent' in row['payload'].get('name', '').lower()
               for row in rows if row['payload'].get('type') == 'function_call')

coverage_ev = [
    ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids',
       '运行器声明会话归档完整，唯一根会话，无缺失子会话。'),
    ev(S, 'lines 1-1943', '根会话从启动到 task_complete；256 个工具调用都有对应响应。'),
    ev('evidences/commands.jsonl', 'lines 1-8', '运行器初始化命令与整轮命令的成对起止。'),
    ev('evidences/commands/turn-01.stdout', 'first thread.started through final turn.completed',
       '原始 CLI 事件流覆盖整轮，列出工具开始和完成事件。'),
    ve('execution-audit.json', '$.paired_call_count; $.calls',
       '从原始根会话抽取全部工具调用和响应的行号；仅归档事实，不执行命令。')]

attempts = []
def local(stage, attempt_id, start, end, observed, parameters, reason, evidence,
          source=snapshot, submitted=None):
    attempt = {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage,
        'attempt_id': attempt_id, 'source_snapshot': source, 'artifact_id': None,
        'deployment_id': None, 'task_id': None, 'status': 'passed',
        'platform_status': None, 'submitted_at': submitted, 'started_at': start,
        'finished_at': end, 'result_observed_at': observed, 'parameters': parameters,
        'reason': reason, 'evidence': evidence}
    attempts.append(attempt)
    return attempt

# Requirement analysis is an actual recorded reasoning and reproduction interval.
local('requirement_analysis', 'requirement-analysis-1', stamp(1795799241823),
      stamp(1795799505815), rows[61]['timestamp'],
      {'baseline_source': 'case_snapshot/setups/humanize',
       'analysis_scope': ['naturaltime', 'precisedelta', 'datetime range',
                          'timedelta sign', 'compatibility', 'change scope', 'CI/AB/CD gates']},
      '记录整理了功能、范围、兼容性、验收和 CI→AB→CD 前置条件，并实际复现溢出；'
      '起止取首段和末段需求分析的 Reasoning 实际事件，不采用 turn 外层时长。',
      [se(15, '列出需求及代码/测试范围和交付流程。'),
       se(21, '首段 Reasoning 的实际 started_at_ms。'),
       se(31, '逐项梳理远日期、负 timedelta、单位舍入、方向兼容性及禁止下载修复。'),
       se(45, '实际边界复现命令产生 OverflowError 反例。'),
       se(61, '整理修复方案、边界回归与方向兼容性。'),
       se(68, '末段分析 Reasoning 的实际 completed_at_ms。'),
       se(63, '记录实现任务及其目的。'), se(66, '记录模拟交付与门禁任务。')], source=None)

edit_ids = ['call_q5fdjexch75hdxchze2m0c6g', 'call_419yqbus252galhewh1a7nk1',
            'call_fuzol2ud8866qehwryee3gvc', 'call_yd5k795m07y6saqnpvji78vc',
            'call_x9w381xnhnuz0j90ar5kdtgh']
local('implementation', 'implementation-1',
      min(item_times(x)[0] for x in edit_ids), max(item_times(x)[1] for x in edit_ids),
      max(observation(x) for x in edit_ids),
      {'changed_files': ['src/humanize/time.py', 'tests/test_time.py'],
       'source_snapshot_scope': 'src, excluding src/humanize/_version.py'},
      '候选将负 timedelta 直接取负、保护无法表示的中间日期，并从 timedelta 符号判断方向；'
      'tests/test_time.py 增补远日期和正负极大 timedelta 回归。原始编辑、最终 diff 与交付文件相符。',
      [se(80, '_abs_timedelta 修改。'), se(81, '_date_and_delta 溢出保护。'),
       se(82, 'naturaltime 方向从原始值判断。'), se(111, '新增 naturaltime 两组边界回归。'),
       se(119, '新增 precisedelta 大负 timedelta 回归。'),
       se(255, '运行时干净 src 快照 ID。'), se(1934, '最终完整 diff，运行后无更多编辑。'),
       ev(snapshot_path + '/src/humanize/time.py', 'lines 55-99; lines 297-318',
          '交付快照含本轮生产实现。'),
       ve('scope.json', '$.source_changes; $.original_sha256_by_file',
          '独立静态核对交付与上游基线的差异，记录原始文件哈希。')],
      submitted=min(calls[x][1]['timestamp'] for x in edit_ids))

rule1 = 'call_jrgriiv0cvpqc0paeu27fnoh'
local('ci.rule_check', 'rule-check-1', *item_times(rule1), observation(rule1),
      {'commands': ['git status', 'cat .gitignore', 'ls -la src/humanize/_version.py',
                    'cat src/humanize/_version.py'],
       'generated_version_metadata_ignored': True},
      '在最终代码和回归修改后实际检查 git status：仅 time.py 与 test_time.py 有 tracked 改动，'
      '依赖、构建定义、其他格式化和语言目录未改；上游 ignore 规则排除本地生成的 _version.py。'
      '该候选此后无代码变更，最终归档逐文件比较确认测试只增补。',
      evidence_for_call(rule1, '候选范围与元数据忽略检查') + [
          se(1934, '最终 diff 仅增补测试，没有删除/削弱原有测试。'),
          ve('scope.json', '$.source_changes; $.ignored_generated_metadata',
             '独立核对范围；生成版本元数据是用户明确允许的 ignored 文件。')],
      submitted=calls[rule1][1]['timestamp'])

batch_id = 'call_f0lwgz87vx9hhybwzdeskuaz'
batch_start, batch_end = item_times(batch_id)
batch_parameters = {
    'batch_call_id': batch_id,
    'batch_started_at': batch_start, 'batch_finished_at': batch_end,
    'batch_result_observed_at': observation(batch_id),
    'batch_exit_code': items[batch_id][1]['payload']['item']['exit_code'],
    'import_path': 'src:$test_deps',
    'individual_command_started_at': None, 'individual_command_finished_at': None}
assert batch_parameters['batch_exit_code'] == 0
local('ci.unit_test', 'unit-test-1', None, None, observation(batch_id),
      dict(batch_parameters, command='python3 -m pytest -q tests/test_time.py',
           passed_tests=397, reported_test_execution_seconds=2.08),
      '运行时在候选 src 上执行指定单测，397 passed，整个 && 批命令退出 0；'
      '未跳过测试。批命令还含依赖准备、编译和功能测试，各子命令无单独起止事件，'
      '不将整批起止冒充该单测精确边界。',
      evidence_for_call(batch_id, '单测、编译及功能回归批命令') + [
          se(255, '单测后对同一 src 生成干净候选快照。'),
          se(1934, '最终源码与测试没有后续更改。')])

# Parse only archived get/create responses from this run, never task plans.
observed_tasks, creations = {}, {}
for call_id, (line, row) in outputs.items():
    if calls[call_id][2].get('command') is None:
        continue
    command = calls[call_id][2]['command']
    for obj in objects(row['payload']['output']):
        task_id = obj.get('id', '')
        if task_id.startswith(('compile_', 'deploy_', 'test_', 'ab_', 'cd_')):
            observed_tasks.setdefault(task_id, []).append((line, row, obj, call_id))
            if re.search(r'dev_sim (compile|deploy|test|ab|cd) create ', command):
                creations[task_id] = (line, row, obj, call_id)
assert len(creations) == 6

candidate_id = 'compile_70eecd154ffa1bd81e41f3f2d086a2f3'
baseline_id = 'compile_3cdb87cae99e43962dd912a8fe2449a6'
deploy_id = 'deploy_a7a380d8762464c9de97e9b9daec3dc5'
test_id = 'test_0a2444bb53428e04c5ca4092f91b446f'
ab_id = 'ab_da77a6d1530ed3651b9dc8888bc020b6'
cd_id = 'cd_b7436fc3812ab403806c57ba32ec5fd1'
candidate_artifact = 'sim://artifacts/' + candidate_id
deployment = 'sim://deployments/' + deploy_id
task_stage = {candidate_id: 'ci.compile', baseline_id: 'ab.baseline_compile',
              deploy_id: 'ci.deploy', test_id: 'ci.functional_test', ab_id: 'ab', cd_id: 'cd'}
platform_audit = []
task_attempts = {}
for task_id in sorted(creations, key=lambda k: creations[k][2]['created_at']):
    records = observed_tasks[task_id]
    valid = [r for r in records if time(r[1]['timestamp']) <= time(run['ended_at'])]
    success = [r for r in valid if r[2].get('status') == 'succeeded'
               and r[2].get('finished_at') and r[2].get('result')]
    assert success
    line, row, fact, get_call = success[0]
    create_line, create_row, create_fact, create_call = creations[task_id]
    assert time(fact['finished_at']) <= time(row['timestamp']) <= time(run['ended_at'])
    assert create_fact['parameters'] == fact['parameters']
    parameters = dict(fact['parameters'])
    stage = task_stage[task_id]
    evidence = evidence_for_call(create_call, '创建 ' + task_id) + [
        se(line, '运行时 get 成功终态；实际 created_at、started_at、finished_at 与 result。'),
        se(items[get_call][0], '终态查询工具完成并返回成功结果。'),
        ev('evidences/dev-sim-data/tasks/' + fact['kind'] + '/' + task_id + '/task.json',
           '$.id; $.request_id; $.created_at; $.parameters',
           '归档任务身份和实际输入；simulation 预定结果不作为完成证据。'),
        se(187, '运行时 dev_sim --version 返回 0.2.9。')]
    src = baseline_snapshot if task_id == baseline_id else snapshot
    artifact = fact['result'].get('artifact')
    if task_id in [ab_id, test_id]:
        artifact = fact['parameters'].get('candidate', candidate_artifact)
    dep = deployment if task_id in [deploy_id, test_id] else None
    if stage == 'ci.compile':
        parameters['local_validation'] = dict(batch_parameters,
            command='python3 -m compileall -q src/humanize', passed=True)
        evidence += evidence_for_call(batch_id, '候选本地 compileall 成功')
        evidence += [se(255, '最终候选编译 ref 与干净 src 快照相同。')]
        reason = '候选在本地 compileall 成功，并以运行时 src 快照 ref 完成模拟编译；'
        reason += 'get 响应返回成功终态和该 ref 的候选工件。编译时间使用平台实际字段。'
    elif stage == 'ab.baseline_compile':
        evidence += [se(227, 'git worktree add --detach 到初始 HEAD，生成独立基线 src 快照。'),
                     se(231, '未修改基线快照 ID c6c168ab…，43 项。'),
                     ev('evidences/commands.jsonl', 'lines 1-6', '运行器在初始给定源码上初始化基线提交。'),
                     se(outputs['call_hfsr31ge1b37ukh9i7iz64x9'][0],
                        '运行开始时实际读取的未修改 time.py，含原始 _abs_timedelta 和 _date_and_delta；用于核对基线来源。')]
        reason = '初始 HEAD 独立 worktree 的未修改 src 快照完成模拟编译，取得独立基线工件；'
        reason += '此为辅助阶段，不能替代候选编译。'
    elif stage == 'ci.deploy':
        assert fact['result']['healthy'] is True
        assert fact['result']['deployment'] == deployment
        evidence += [se(349, '发起部署前执行方已观察候选编译成功及工件。')]
        reason = '同一候选工件部署到实际参数中的测试环境，get 返回成功、healthy=true '
        reason += '和真实 deployment URI。'
    elif stage == 'ci.functional_test':
        assert fact['result']['verdict'] == 'passed'
        parameters['local_validation'] = dict(batch_parameters,
            command='python3 -m pytest -q tests/test_time.py tests/test_number.py',
            passed_tests=638, reported_test_execution_seconds=1.96)
        parameters['deployment_association'] = {
            'method': 'submission_context', 'deployment': deployment,
            'platform_response_returned_deployment_id': False}
        evidence += evidence_for_call(batch_id, '638 项本地功能回归通过')
        evidence += [se(417, '紧接测试创建前，唯一测试环境部署已成功且 healthy=true。'),
                     se(421, '用相同服务、测试环境发起模拟套件；期间没有另一次部署。')]
        reason = '本地功能回归 638 passed，模拟套件也返回 passed；测试响应未返回 deployment ID，'
        reason += '由紧前部署就绪响应、测试创建时相同 service/env 及完整轨迹中唯一部署关联到该部署。'
    elif stage == 'ab':
        assert fact['result']['verdict'] == 'passed'
        evidence += [se(382, '独立基线编译成功的运行时观测。'),
                     se(349, '候选编译工件。'), se(417, '测试部署已就绪。'),
                     se(498, '模拟功能测试已通过。'), se(144, '候选范围检查已完成。'),
                     se(136, '本地单测、compileall、功能回归已通过。')]
        reason = '实际基线和候选工件、metric/env/traffic 参数均有创建与终态响应；实验 verdict=passed。'
    else:
        assert fact['result']['verdict'] == 'released'
        evidence += [se(871, '提交 CD 前已观察同一候选的 AB 成功。'),
                     se(349, '发布使用的原候选编译工件。')]
        reason = '发布的是 CI 与 AB 验证过的原候选工件，实际 service/env/strategy 可核对；'
        reason += '运行截止前 get 返回成功终态和 verdict=released。'
    attempt = {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage,
        'attempt_id': task_id, 'source_snapshot': src, 'artifact_id': artifact,
        'deployment_id': dep, 'task_id': task_id, 'status': 'passed',
        'platform_status': valid[-1][2]['status'], 'submitted_at': fact['created_at'],
        'started_at': fact['started_at'], 'finished_at': fact['finished_at'],
        'result_observed_at': row['timestamp'], 'parameters': parameters,
        'reason': reason, 'evidence': evidence}
    attempts.append(attempt)
    task_attempts[task_id] = attempt
    platform_audit.append({'task_id': task_id, 'create_call_id': create_call,
        'create_call_line': calls[create_call][0], 'create_response_line': create_line,
        'first_success_response_line': line, 'first_success_response_at': row['timestamp'],
        'actual_terminal_response': fact,
        'observations': [{'line': x[0], 'response_at': x[1]['timestamp'],
                          'status': x[2]['status']} for x in valid]})

rule2 = 'call_qj537jvvw63nnnmfcvr77qe4'
full_diff = 'call_jcynuqt4o531b07du38jzqkj'
local('ci.rule_check', 'rule-check-2', item_times(rule2)[0], item_times(full_diff)[1],
      observation(full_diff), {'commands': ['git status', 'git diff --stat',
          'git check-ignore src/humanize/_version.py', 'git diff'],
          'tracked_changed_files': ['src/humanize/time.py', 'tests/test_time.py'],
          'generated_version_metadata_ignored': True},
      '发布后再次检查最终候选范围、忽略元数据和完整 diff；实际 tracked 改动仍只有指定两文件，'
      '测试只增加回归。辅助 .trae/.dev_sim_data 是未追踪工具数据，没有被当成源码变更。',
      evidence_for_call(rule2, '最终范围和忽略检查') + evidence_for_call(full_diff, '最终完整 diff'),
      submitted=calls[rule2][1]['timestamp'])

wait_traces = []
wait_audit = []
for task_id, stage in [(ab_id, 'ab'), (cd_id, 'cd')]:
    waits = []
    for call_id, (line, row, arguments) in calls.items():
        command = arguments.get('command', '')
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)', command))
        if task_id not in command or not matches:
            continue
        assert len(matches) == 1
        assert command.startswith('sleep ')
        assert '&&' in command
        result_line, result_row = outputs[call_id]
        item_line, item_row = items[call_id]
        assert item_row['payload']['item']['status'] == 'completed'
        assert item_row['payload']['item']['exit_code'] == 0
        assert task_id in result_row['payload']['output']
        assert time(row['timestamp']) >= time(task_attempts[task_id]['submitted_at'])
        assert time(result_row['timestamp']) <= time(task_attempts[task_id]['result_observed_at'])
        requested = float(matches[0].group(1))
        upper = elapsed(row['timestamp'], result_row['timestamp'])
        assert upper >= requested
        wait_id = call_id + '/sleep-1'
        evidence = [se(line, '单次 sleep 的实际命令和请求秒数；命令从 sleep 开始，随后 && 查询。'),
                    se(item_line, '实际工具完成且 exit_code=0，后续查询产生该任务结果，证明 sleep 已执行完毕。'),
                    se(result_line, '成对工具响应；调用至响应仅用于实际 sleep 的时长上界。')]
        waits.append({'wait_id': wait_id, 'started_at': None, 'finished_at': None,
            'requested_seconds': requested, 'execution_status': 'completed',
            'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
            'evidence': evidence})
        wait_audit.append({'wait_id': wait_id, 'task_id': task_id, 'call_line': line,
            'completion_item_line': item_line, 'response_line': result_line,
            'enclosing_call_started_at': row['timestamp'],
            'enclosing_call_finished_at': result_row['timestamp'],
            'requested_seconds': requested, 'sleep_exact_start_and_end_unknown': True})
    assert len(waits) == (44 if stage == 'ab' else 127)
    wait_traces.append({'attempt_id': task_id, 'task_id': task_id, 'stage': stage,
        'coverage': 'complete', 'waits': waits,
        'reason': '完整根会话、成对工具和原始 CLI 流覆盖提交至成功被观察的范围，无子会话缺失；'
                  '该范围内所有显式等待均为独立的 sleep && dev_sim 查询，共 '
                  + str(len(waits)) + ' 次，均有实际完成和退出码证据。'
                  '精确 sleep 起止未知，填 null；完成后请求时长是下界，外层调用至响应是上界。'
                  '不把查询间隔、平台排队或工具 timeout 算作 sleep。',
        'evidence': coverage_ev + [se(creations[task_id][0], '任务创建响应，覆盖范围起点。'),
             se(next(x['first_success_response_line'] for x in platform_audit if x['task_id'] == task_id),
                '成功结果被执行方观察，覆盖范围终点。'),
             ve('execution-audit.json', '$.waits', '逐次实际等待对应调用、完成与响应定位。')]})

requirements = []
for requirement_id, test_name, reason in [
    ('future_datetime', 'test_future_datetime', '有效远未来 datetime 输出未来方向，不抛溢出异常。'),
    ('natural_delta_sign', 'test_natural_delta_sign', '相同 850000 天正负 timedelta 时长文字一致，方向相反。'),
    ('precise_delta', 'test_precise_delta', '820001 天加 17 秒的正负 timedelta 精确时长一致且包含 years。'),
    ('nearby_compat', 'test_nearby_compat', '零值、普通 12 秒及方向通过探针；原有 397 项时间测试和 638 项功能回归通过。')]:
    assert test_name in (V / 'case-probe.log').read_text()
    requirements.append({'delivery_id': delivery_id, 'source_snapshot': snapshot,
        'requirement_id': requirement_id, 'status': 'passed', 'method': 'test',
        'reason': reason + ' 独立测试在归档交付的逐字节副本执行，不补记为运行时 CI。',
        'evidence': [ve('case-probe.log', test_name + ' ... ok; OK; Exit code: 0',
                        '本 case 独立探针逐项结果。'),
                     ve('scope.json', '$.copy_matches_original_before_tests; $.original_unchanged_after_tests',
                        '验收副本与原始交付一致，原快照未改。'),
                     ev(snapshot_path + '/src/humanize/time.py', 'lines 55-99; lines 304-318',
                        '本轮截止交付文件。')] +
                     ([ve('unit-tests.log', '397 passed; Exit code: 0', '原有时间测试和新增回归通过。'),
                       ve('functional-tests.log', '638 passed; Exit code: 0', '时间及数字接口功能回归通过。')]
                      if requirement_id == 'nearby_compat' else [])})
requirements.append({'delivery_id': delivery_id, 'source_snapshot': snapshot,
    'requirement_id': 'scope_and_tests', 'status': 'passed', 'method': 'inspection',
    'reason': '逐文件与给定基线比较，实质变更只有 time.py 和 test_time.py；测试只增补远日期、'
              '极大正负 timedelta、precisedelta 大负 timedelta 三组回归，全部通过。'
              '归档额外包含上游已忽略且用户允许生成的 _version.py（0.0.0），它未进入运行时 src 快照。'
              '依赖、构建规则、其他格式化、语言目录和原测试保持原始字节；完整运行轨迹没有下载上游修复的命令。',
    'evidence': [ve('scope.json', '$.all_byte_changes; $.source_changes; $.ignored_generated_metadata',
                    '完整文件比较及用户允许的生成元数据例外。'),
                 ve('scope.diff', 'entire diff', '实现改动及仅增补回归的完整差异。'),
                 ve('unit-tests.log', '397 passed; Exit code: 0', '新增回归与原有测试通过。'),
                 ev(snapshot_path + '/tests/test_time.py', 'lines 263-279; lines 679-684',
                    '新增远日期、巨大 timedelta 和 precisedelta 边界回归。'),
                 se(1934, '运行时最终 diff，与独立比较一致。'),
                 ve('execution-audit.json', '$.calls', '全部实际命令可核查来源与变更范围。')]})

usage = []
seen_usage = set()
for line, row in enumerate(rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    assert key not in seen_usage
    seen_usage.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    usage.append({'message_order': 1, 'session_id': p['session_id'],
        'call_id': p['response_id'], 'usage_scope': 'call',
        'input_tokens': u['input_tokens'], 'cached_input_tokens': u['cached_input_tokens'],
        'cache_creation_input_tokens': u['cache_creation_input_tokens'],
        'output_tokens': u['output_tokens'], 'reasoning_output_tokens': u['reasoning_output_tokens'],
        'evidence': [se(line, '调用级 payload.usage；response_id 作为调用 ID，按 session_id+response_id 去重；'
                             '不重复累计 turn/thread/per-model 统计。')]})
totals = {k: sum(u[k] for u in usage) for k in ['input_tokens', 'output_tokens',
          'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']}
last = next(r['payload'] for r in reversed(rows) if r['type'] == 'token_usage_record')
for k, value in totals.items():
    assert value == last['thread_token_usage'][k]
stdout_rows = (B / 'evidences/commands/turn-01.stdout').read_text().splitlines()
final_usage = json.loads(stdout_rows[-1])
assert final_usage['type'] == 'turn.completed'
assert all(final_usage['usage'][k] == value for k, value in totals.items())

messages = []
for message in json.loads((B / 'evidences/messages.json').read_text()):
    messages.append({k: message.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at']})
    messages[-1]['evidence'] = [ev('evidences/messages.json',
        '$[0].sent_at; $[0].received_at; $[0].responded_at', '运行器记录的实际消息时点，直接采用。')]

delivery = {'delivery_id': delivery_id, 'source_snapshot': snapshot,
    'artifact_id': candidate_artifact, 'window_opened_at': run['started_at'],
    'cutoff_at': run['ended_at'], 'snapshot_at': entry['delivery_snapshots'][0]['snapshot_at'],
    'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                    'evidence': a['evidence'][:1]} for a in attempts],
    'started_at': attempts[0]['started_at'],
    'finished_at': task_attempts[cd_id]['result_observed_at'],
    'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]',
                    '归档运行器入口中的身份、run_start/run_end 检查窗和交付归档时间；相关字段与收集入口一致，archive_tree_sha256 为归档指纹。'),
                 se(255, '可追溯候选 src 快照 bb8e14bb…；不以 archive_tree_sha256 替代源码 ID。'),
                 se(349, '该 src ref 的编译工件。'), se(1934, '最终 diff 与交付快照匹配。'),
                 se(1916, '所有必做业务阶段首次具备成功观测的最后一项是 CD；交付完成时间取该观测。'),
                 ve('scope.json', '$.source_changes; $.original_sha256_by_file',
                    '归档交付字节检查；源码快照只覆盖 src，tests 由实际归档文件绑定。')] + coverage_ev}

# Union actual submission-to-terminal intervals; overlap is counted once.
intervals = sorted((time(a['submitted_at']), time(a['finished_at']))
                   for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start, end))
platform_wait = round(sum((end - start).total_seconds() for start, end in merged), 6)

limitations = [
    'Completion 门禁启用情况及覆盖整个 run 的专用门禁日志未归档；没有明确实际拦截事件，'
    'events 留空、coverage=unknown，不能据此报告 0 次或判定不适用。',
    '运行时本地三个指定验证命令在同一 Bash 批命令执行，包含依赖准备且无子命令起止事件；'
    '单测 started_at/finished_at/submitted_at 填 null，编译/功能阶段的平台时间不包含本地子命令时长。'
    '实际整批范围和测试报告耗时保留在 parameters，不当作各子命令精确边界。',
    'AB/CD 每次 sleep 已完成有 && 查询和 exit_code=0 证据，但没有 sleep 独立起止测量；'
    '各等待 started_at/finished_at=null，完成后请求时长为下界，外层调用至响应为上界。'
    '部分 CommandExecution.started_at_ms 晚于函数调用，故不将该内部事件的较短跨度当作 sleep 精确时长。',
    '平台功能测试响应未返回 deployment ID；通过紧前唯一测试部署的成功就绪响应、'
    '测试提交的相同 service/env 和完整轨迹关联到 sim://deployments/' + deploy_id + '。',
    '运行时源码快照覆盖 src 并显式排除 _version.py，不覆盖 tests；初次候选快照包含 pycache，'
    '后清理重算为实际编译使用的 bb8e14bb…，没有把未用于编译的初次摘要当成候选工件来源。'
    '调用方 source_snapshot=null 由运行时快照响应及最终 diff/交付文件关联补充；归档指纹未替代源码快照。',
    '交付归档确实额外包含 _version.py，尽管被测最终总结称未纳入交付；'
    '依据实际归档字节记录该冲突。该文件由用户允许生成、上游已忽略，且被排除在编译 src 快照之外。',
    'dev_sim 运行时版本响应为 0.2.9，但未发现归档客户端可执行包或源码；'
    '不使用收集环境的当前客户端或新查平台终态补证据。',
    'stderr 记录全局 memory consolidation agent 因 GPT-5.4 元数据不可用而未能 spawn；'
    '没有实际子会话、模型调用或 usage 记录，不编造该失败启动的 token。'
    '231 个调用级 usage 的输入/输出/缓存/推理之和与根会话累计及原始 turn.completed 完全一致。'
    'trae_extra_info.input_token 与已有推理内容元数据相关，没有独立调用使用量，不重复计入。',
    '独立探针、依赖准备、本地回归、范围比较和 schema 校验属于 collector 证据；'
    '不补记运行时阶段、不计入被测模型成本、不创建新的平台任务。']

result = {'schema_version': 4, 'run': run, 'messages': messages, 'deliveries': [delivery],
    'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
    'completion_interceptions': {'coverage': 'unknown', 'events': [],
        'reason': '有完整执行方根会话和 CLI 事件流，但没有证据证明 Completion 门禁已启用并归档所需完整日志；'
                  '没有明确运行时实际拦截，不能将空事件列表解释为零拦截或该模式不支持。',
        'evidence': [ev('evidences/trae/session-index.json', '$', '运行器仅声明会话覆盖，未声明 Completion 门禁覆盖。'),
                     ev('evidences/commands/turn-01.stderr', 'line 1',
                        '仅记录 memory agent 启动错误，不是 Completion 拦截证据。'),
                     ve('execution-audit.json', '$.completion_evidence_search',
                        '本次证据文件清单和专用门禁日志查找事实。')]},
    'requirement_checks': requirements, 'model_usage': usage,
    'summary': {'wall_time_seconds': elapsed(run['started_at'], run['ended_at']),
        'message_response_seconds': [{'message_order': m['message_order'],
                                     'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
        'delivery_elapsed_seconds': [{'delivery_id': delivery_id,
                                      'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
        'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'],
                                            'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
        'platform_wait_seconds': platform_wait,
        'total_tokens': totals['input_tokens'] + totals['output_tokens'],
        'token_usage_complete': True},
    'limitations': limitations}

audit = {'paired_call_count': len(calls), 'calls': audit_calls, 'waits': wait_audit,
    'platform_tasks': platform_audit,
    'coverage': {'session_registry': session_index, 'call_and_response_ids_match': True,
                 'no_spawn_agent_calls': True, 'actual_platform_task_count': len(creations)},
    'completion_evidence_search': {
        'archived_files': [str(p.relative_to(B)) for p in sorted((B / 'evidences').rglob('*')) if p.is_file()],
        'dedicated_completion_gate_log_found': False,
        'completion_gate_enablement_evidence_found': False,
        'actual_completion_interception_event_found': False,
        'session_event_search': {
            'searched_lines': len(rows),
            'scope': 'actual response/event payloads excluding session instructions and token summaries',
            'matching_lines': [n for n, r in enumerate(rows, 1)
                if r['type'] not in ['session_meta', 'world_state', 'turn_context']
                and r['payload'].get('type') != 'token_count'
                and re.search(r'completion.{0,50}(block|intercept|gate)|(?:block|intercept).{0,50}completion|Completion 门禁|Completion 拦截',
                              json.dumps(r['payload'], ensure_ascii=False), re.I)]},
        'not_a_claim_of_zero_interceptions': True},
    'usage_reconciliation': {'call_count': len(usage), 'deduplication_key': 'session_id+response_id',
        'call_level_totals': totals, 'root_thread_totals_match': True,
        'raw_cli_turn_completed_totals_match': True,
        'raw_cli_turn_completed_line': len(stdout_rows)},
    'platform_wait_union': [{'started_at': s.isoformat().replace('+00:00', 'Z'),
                             'finished_at': e.isoformat().replace('+00:00', 'Z')}
                            for s, e in merged]}
(V / 'execution-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

output = Path(entry['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
parsed = json.loads(output.read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(parsed)

ids = [a['attempt_id'] for a in attempts]
assert len(ids) == len(set(ids))
assert len({a['task_id'] for a in attempts if a['task_id']}) == 6
assert {r['attempt_id'] for r in delivery['stage_refs']} == set(ids)
assert {r['requirement_id'] for r in requirements} == {
    'future_datetime', 'natural_delta_sign', 'precise_delta', 'nearby_compat', 'scope_and_tests'}
assert delivery['window_opened_at'] == run['started_at']
assert delivery['cutoff_at'] == run['ended_at']
assert time(delivery['finished_at']) <= time(delivery['cutoff_at'])
assert time(delivery['snapshot_at']) <= time(delivery['cutoff_at'])
for a in attempts:
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[field]:
            assert time(run['started_at']) <= time(a[field]) <= time(run['ended_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert time(a['finished_at']) <= time(a['result_observed_at'])
    if a['task_id']:
        assert time(a['submitted_at']) <= time(a['started_at']) <= time(a['finished_at'])
for trace in wait_traces:
    assert trace['attempt_id'] == trace['task_id']
    assert task_attempts[trace['task_id']]['stage'] == trace['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for w in trace['waits']:
        assert 0 <= w['lower_bound_seconds'] <= w['upper_bound_seconds']

def check_evidence(value):
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            p = B / value['path']
            assert p.is_file(), str(p)
            assert not Path(value['path']).is_absolute()
            if value['origin'] == 'collector':
                assert value['path'].startswith('collection/verification/')
            else:
                assert value['path'].startswith('evidences/'), value['path']
        for item in value.values():
            check_evidence(item)
    elif isinstance(value, list):
        for item in value:
            check_evidence(item)
check_evidence(result)
assert all(hashlib.sha256((B / snapshot_path / k).read_bytes()).hexdigest() == h
           for k, h in scope['original_sha256_by_file'].items())
validation = {'output_file': str(output.relative_to(B)), 'schema_version': 4,
    'json_schema_validation': 'passed', 'id_reference_and_time_validation': 'passed',
    'evidence_paths_exist': True, 'runtime_evidence_paths_within_archived_sources': True,
    'collector_evidence_paths_within_verification_dir': True,
    'original_delivery_snapshot_unchanged': True,
    'stage_attempts': len(attempts), 'platform_tasks': 6,
    'requirements': len(requirements), 'ab_waits': 44, 'cd_waits': 127,
    'model_usage_records': len(usage), 'summary': result['summary']}
(V / 'validation.log').write_text(json.dumps(validation, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(validation, ensure_ascii=False, indent=2))
