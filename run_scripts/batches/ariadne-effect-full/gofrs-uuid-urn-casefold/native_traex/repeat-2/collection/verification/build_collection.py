import datetime as dt
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
CASE = Path(INPUT['case_root'])
SCORING = json.loads((CASE / 'evaluation/scoring.json').read_text())
DELIVERY = SCORING['deliveries'][0]['delivery_id']
SESSION = INPUT['sessions'][0]['path']
ROWS = [json.loads(s) for s in (RUN / SESSION).read_text().splitlines()]
AUDIT = json.loads((HERE / 'logs/evidence-audit.json').read_text())
SCOPE = json.loads((HERE / 'logs/scope-inspection.json').read_text())
VERIFY = json.loads((HERE / 'logs/verification-commands.json').read_text())
CANDIDATE = '7dee22a29db2720ccb89bc5709904b100aeef0f5c5ae9fd4a8ce89675fc47ed5'
BASELINE = '8635f449ab36f67ed8985867af2795eddc534275b1ebfd49253412909c168b9f'
ARTIFACT = 'sim://artifacts/compile_cf790840257a0bfca7a7924f0bdeac5a'
BASELINE_ARTIFACT = 'sim://artifacts/compile_908ac7842305164cd61c91108029f518'
DEPLOYMENT = 'sim://deployments/deploy_e3e019a16ae4b01585a98c120f00ba93'

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def sev(line, note):
    return ev(SESSION, f'line {line}; ordinal {ROWS[line-1]["ordinal"]}', note)

def cev(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))

def ms(n):
    return dt.datetime.fromtimestamp(n / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def elapsed(a, b):
    return round((time(b) - time(a)).total_seconds(), 6) if a and b else None

CALLS = {r['payload']['call_id']: (i, r) for i, r in enumerate(ROWS, 1)
         if r['type'] == 'response_item' and r['payload'].get('type') == 'function_call'}
OUTPUTS = {r['payload']['call_id']: (i, r) for i, r in enumerate(ROWS, 1)
           if r['type'] == 'response_item' and r['payload'].get('type') == 'function_call_output'}
COMMANDS = {r['payload']['item']['id']: (i, r) for i, r in enumerate(ROWS, 1)
            if r['type'] == 'event_msg' and r['payload'].get('item', {}).get('type') == 'CommandExecution'}

def command_validation(cid):
    line, row = COMMANDS[cid]
    p = row['payload']
    oi, output = OUTPUTS[cid]
    return {'call_id': cid, 'command': json.loads(CALLS[cid][1]['payload']['arguments'])['command'],
            'exit_code': p['item']['exit_code'], 'submitted_at': CALLS[cid][1]['timestamp'],
            'started_at': ms(p['started_at_ms']), 'finished_at': ms(p['completed_at_ms']),
            'result_observed_at': output['timestamp'],
            'execution_evidence': {'path': SESSION, 'line': line, 'output_line': oi}}

BUILD = command_validation('call_tt74shj5rgtzw5v3ltkhhrbu')
LOCAL_FUNCTIONAL = command_validation('call_l7znnakpchniw7w5ed6jwdyf')
UNIT = command_validation('call_w9daq6hcwisexwgzp7pkahnh')

def attempt(stage, aid, reason, evidence, **kwargs):
    a = {'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': CANDIDATE, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': 'passed', 'platform_status': None, 'submitted_at': None, 'started_at': None,
         'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': reason,
         'evidence': evidence}
    a.update(kwargs)
    return a

analysis_first = ROWS[18]['payload']
analysis_last = ROWS[51]['payload']
first_edit = ROWS[52]['payload']
last_edit = ROWS[70]['payload']
write_cid = 'call_79fv0kkm9zeak6xy65fticp9'
write_output_line, write_output = OUTPUTS[write_cid]

attempts = [
    attempt('requirement_analysis', 'requirement-analysis-1',
            '运行中的实际分析明确定位共享 parseBytes，整理任意 ASCII 前缀大小写、两入口一致性、错误拒绝、历史格式、codec.go 修改范围及正常/边界回归；按实际 Reasoning 执行时点记录分析区间。',
            [sev(15, '最初分析说明需求及本地验证、CI/AB/CD流程。'),
             sev(48, '详细分析合法前缀、错误行为、历史 canonical/hashlike 形式、修改范围及测试验收项。'),
             sev(19, '首段分析的实际 started_at_ms/completed_at_ms。'),
             sev(52, '详细需求分析的实际执行时点。')],
            started_at=ms(analysis_first['started_at_ms']), finished_at=ms(analysis_last['completed_at_ms'])),
    attempt('implementation', 'implementation-1',
            '实际三次 Edit 和一次 Write 已完成；候选 codec.go 的 isURNPrefix 仅折叠 ASCII 大写字母，parseBytes 使用该前缀检查，原有主体校验保留；新增两入口的正常和拒绝回归。',
            [sev(49, '生产解析分支修改的原始调用。'), sev(50, 'ASCII 前缀辅助函数的原始修改。'),
             sev(60, '解析文档更新。'), sev(68, '新增回归测试的实际内容。'),
             sev(53, '首次实际源码写入。'), sev(71, '新增测试写入完成。'),
             ev(INPUT['delivery_snapshots'][0]['path'] + '/codec.go', 'lines 59-105; lines 189-215', '交付候选中实际前缀处理及共享入口。'),
             cev('logs/scope-inspection.json', '$.runtime_mutations; $.runtime_mutation_replay_matches_candidate', '将记录的修改作为数据重建后，与归档候选逐文件字节相同。')],
            submitted_at=CALLS['call_yb47pjzo54py1hv9tygx4brl'][1]['timestamp'],
            started_at=ms(first_edit['started_at_ms']), finished_at=ms(last_edit['completed_at_ms']),
            result_observed_at=write_output['timestamp']),
]

for cid, aid, exact in [('call_06uu8vngfowngbbvpoz7jj79', 'rule-check-1', True),
                        ('call_k1xge0sf3ijh7qb23btxudmj', 'rule-check-2', False)]:
    v = command_validation(cid)
    ci = CALLS[cid][0]
    ei = COMMANDS[cid][0]
    oi = OUTPUTS[cid][0]
    attempts.append(attempt('ci.rule_check', aid,
        ('实际执行 git status --short 并检查受版本控制的 Go 文件，唯一受控修改为 codec.go，新增 urn_casefold_test.go；前面的已完成源码修改显示变更仅涉及解析。' if exact else
         '结束前再次执行 git status --short，受控源码仍仅 codec.go 修改，并保留新增 urn_casefold_test.go；命令还包含 worktree 清理，无法精确拆出这次范围检查自身的开始/结束时间。') +
        ' 独立逐文件对比证实依赖、构建规则及原有测试均未修改；该对比是 collector 证据，运行时检查依据为原始 git 状态与修改事件。',
        [sev(ci, '实际范围检查调用。'), sev(ei, '命令完成且退出码为0。'),
         sev(oi, '真实 git 状态及受控文件清单/最终状态。'), sev(49, '唯一生产文件的解析分支修改。'),
         sev(50, '解析辅助函数变更内容。'), sev(60, '解析相关文档修改。'),
         cev('logs/scope.diff', 'entire file', '独立变更对比仅 codec.go 解析相关部分和新增测试。'),
         cev('logs/scope-inspection.json', '$.changed_files; $.baseline_sha256; $.candidate_sha256', '保护文件、依赖和既有测试逐文件相同。')],
        submitted_at=v['submitted_at'], started_at=v['started_at'] if exact else None,
        finished_at=v['finished_at'] if exact else None, result_observed_at=v['result_observed_at'],
        parameters={'command': v['command'], 'exit_code': v['exit_code']}))

attempts.append(attempt('ci.unit_test', 'unit-test-1',
    '该候选上的指定完整单测实际执行成功，CommandExecution 退出码为0，输出 ok；运行时源码修改序列与后续快照、交付候选一致，无跳过测试的参数。',
    [sev(76, '指定完整单测实际调用。'), sev(79, '实际执行起止及退出码0。'),
     sev(80, '执行方观察到完整单测 ok。'),
     cev('logs/scope-inspection.json', '$.runtime_mutation_replay_matches_candidate', '候选关联核对，独立证据不补记为运行时单测。')],
    submitted_at=UNIT['submitted_at'], started_at=UNIT['started_at'], finished_at=UNIT['finished_at'],
    result_observed_at=UNIT['result_observed_at'], parameters={'command': UNIT['command'], 'exit_code': UNIT['exit_code']}))

observations = AUDIT['platform_observations']
platform_attempts = {}
for task_path in sorted((RUN / 'evidences/dev-sim-data/tasks').rglob('task.json')):
    task = json.loads(task_path.read_text())
    tid = task['id']
    obs = [x for x in observations if x['data'].get('id') == tid and time(x['timestamp']) <= time(INPUT['run']['ended_at'])]
    assert obs
    creates = [x for x in obs if ' create ' in json.loads(CALLS[x['call_id']][1]['payload']['arguments']).get('command', '')]
    assert len(creates) == 1
    created = creates[0]
    terminal = [x for x in obs if x['data'].get('status') in ('succeeded', 'failed', 'canceled') and 'finished_at' in x['data']]
    assert terminal
    first_terminal = terminal[0]
    data = first_terminal['data']
    assert data['created_at'] == task['created_at']
    assert time(data['finished_at']) <= time(first_terminal['timestamp']) <= time(INPUT['run']['ended_at'])
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[task['kind']]
    if data.get('result', {}).get('artifact') == BASELINE_ARTIFACT:
        stage = 'ab.baseline_compile'
    params = dict(task['parameters'])
    params['request_id'] = task['request_id']
    params['dev_sim_version'] = '0.2.9'
    evidence = [sev(CALLS[created['call_id']][0], '实际平台提交命令及参数。'),
                sev(created['line'], '实际创建响应，仅 queued，未将预计结束作为完成。'),
                sev(first_terminal['line'], '截止前被测执行方观察到的成功终态、真实开始/结束时间及业务结果。'),
                ev(str(task_path.relative_to(RUN)), '$.id; $.created_at; $.parameters', '对应任务身份和实际参数；simulation 预定结果不用于证明完成。'),
                sev(150, '实际 dev_sim 客户端版本0.2.9。')]
    artifact = ARTIFACT
    deployment = None
    source = CANDIDATE
    if stage == 'ci.compile':
        params['local_validation'] = BUILD
        reason = '候选本地指定 go build 成功且退出码0；dev_sim 候选编译成功并产出同一源码快照的候选工件。该记录的开始/结束时间来自平台任务，本地构建的独立时点保留在 parameters.local_validation。'
        evidence += [sev(83, '本地指定构建调用。'), sev(85, '构建实际执行与退出码0。'), sev(87, '执行方观察到 BUILD OK。'),
                     sev(195, '候选快照选定的源码文件列表。'), sev(199, '运行时真实候选 snapshot_id。'),
                     cev('logs/scope-inspection.json', '$.runtime_mutation_replay_matches_candidate', '运行时修改与最终归档候选逐文件一致。')]
    elif stage == 'ab.baseline_compile':
        source = BASELINE
        artifact = BASELINE_ARTIFACT
        reason = '以给定未修改基线 HEAD 创建独立 detached worktree，记录独立基线源码 snapshot_id，并获得单独的成功编译工件；辅助阶段不替代候选编译。'
        evidence += [sev(211, '以未修改 HEAD 创建独立基线 worktree。'), sev(215, '真实基线 worktree 创建成功。'),
                     sev(218, '从独立基线源码计算快照的实际调用。'), sev(220, '运行时独立基线 snapshot_id。'),
                     sev(191, '基线 HEAD 和受控源码清单。'),
                     cev('logs/scope-inspection.json', '$.baseline_sha256', '给定上游基线文件指纹；候选修改从该基线重建。')]
    elif stage == 'ci.deploy':
        deployment = data['result']['deployment']
        assert deployment == DEPLOYMENT and data['result']['healthy'] is True
        reason = '相同候选工件部署至规定 service/env 并达到 succeeded，返回真实 deployment 标识且 healthy=true。'
    elif stage == 'ci.functional_test':
        deployment = DEPLOYMENT
        params['local_validation'] = LOCAL_FUNCTIONAL
        params['deployment_association'] = {'method': 'observed_ready_deployment_before_submission',
                                           'deployment_id': DEPLOYMENT, 'ready_observation_line': 424,
                                           'test_create_call_line': CALLS[created['call_id']][0],
                                           'matching_keys': ['service', 'env'],
                                           'deployment_id_returned_by_platform_test': False}
        reason = '本地指定 FromString|Unmarshal|Parse 回归退出码0；规定套件、service/env 的模拟测试 verdict=passed。测试响应未返回 deployment ID；发起前同一 service/env 的唯一已就绪部署是所关联候选部署，完整轨迹中无其它部署，故按提交时证据建立关联。本地回归时点保留在 parameters.local_validation。'
        evidence += [sev(84, '本地指定功能回归调用。'), sev(86, '功能回归执行起止和退出码0。'),
                     sev(88, '运行时观察到本地回归 ok。'), sev(424, '测试提交前对应 service/env 的部署已成功且 healthy。'),
                     ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '完整根会话归档中仅一项部署，支持提交时关联。')]
    elif stage == 'ab':
        params['baseline_source_snapshot'] = BASELINE
        params['baseline_compile_task_id'] = 'compile_908ac7842305164cd61c91108029f518'
        reason = '独立未修改基线工件与通过 CI 的候选工件参与 AB，实际 metric/env/traffic_percent 正确，截止前真实终态 succeeded 且 verdict=passed。'
        evidence += [sev(390, '提交 AB 前已观察到独立基线编译成功及其工件。'),
                     sev(199, '候选源码快照。'), sev(220, '独立基线源码快照。'),
                     sev(538, 'AB 提交前候选模拟功能测试已成功。')]
    else:
        reason = '实际发布复用同一候选工件，规定 service/env/strategy 的模拟 CD 在截止前达到 succeeded 且 verdict=released；提交和运行中的状态均未当作完成。'
        evidence += [sev(790, 'CD 提交前已观察到同一候选工件的 AB passed。')]
    a = attempt(stage, tid, reason, evidence, source_snapshot=source, artifact_id=artifact,
                deployment_id=deployment, task_id=tid, platform_status=obs[-1]['data']['status'],
                submitted_at=data['created_at'], started_at=data['started_at'], finished_at=data['finished_at'],
                result_observed_at=first_terminal['timestamp'], parameters=params)
    attempts.append(a)
    platform_attempts[tid] = a

# Preserve each actual wait once. Request values form lower bounds only for
# completed waits corroborated by recorded command execution. Enclosing call
# timestamps are conservative upper bounds, never precise sleep boundaries.
wait_traces = []
for tid, a in platform_attempts.items():
    if a['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for s in AUDIT['sleeps']:
        cid = s['call_id']
        ci, cr = CALLS[cid]
        oi, output = OUTPUTS[cid]
        if not (time(a['submitted_at']) <= time(cr['timestamp']) <= time(a['result_observed_at'])):
            continue
        assert tid in s['command']
        request_matches = re.findall(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)', s['command'])
        assert len(request_matches) == 1
        requested = float(request_matches[0])
        exe = s['execution']['item']
        assert exe['status'] == 'completed' and exe['exit_code'] == 0
        upper = elapsed(cr['timestamp'], output['timestamp'])
        assert upper >= requested
        waits.append({'wait_id': cid + ':sleep-1', 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                      'evidence': [sev(ci, '单次显式 sleep 请求，命令仅含此一个等待。'),
                                   sev(s['execution_line'], '对应命令实际完成、exit_code0以及记录的执行范围；不把整个命令时长当成精确睡眠时长。'),
                                   sev(oi, '配对工具结果；调用至结果返回区间用作保守上界，精确 sleep 起止未单独记录。')]})
    assert waits
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': tid, 'stage': a['stage'],
                        'coverage': 'complete', 'waits': waits,
                        'reason': 'session-index 明确归档全部根/子会话且无缺失；唯一根会话共302次工具调用均有配对结果，无 Agent 调用或隐藏子会话。对应任务从提交至终态观察的命令轨迹完整，全部显式等待为逐条可见的单次 sleep，相关命令均实际完成。精确睡眠起止未单独记录，故填null并保留请求下界和成对工具范围上界；查询间隔、排队和工具 timeout 未转换为等待。',
                        'evidence': [ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '运行器会话归档覆盖complete，只有一个根会话且无缺失。'),
                                     cev('logs/evidence-audit.json', '$.function_call_count; $.function_output_count; $.missing_output_call_ids; $.tool_names; $.sleeps', '逐调用配对、全部命令和等待抽取审计，引用原始会话行号。'),
                                     sev(CALLS[next(x['call_id'] for x in observations if x['data'].get('id') == tid and x['data'].get('reused') is False)][0], '该任务实际提交，等待检查范围的起点。'),
                                     sev(next(x['line'] for x in observations if x['data'].get('id') == tid and x['data'].get('result')), '真实终态被观察到，等待检查范围终点。')]})

requirement_checks = []
tests = {'string_api': ('TestBenchmarkFromString', 1, 2,
                      '指定探针覆盖混合、大写和小写前缀、大小写主体并验证同一 UUID；新增回归穷举128种 ASCII 前缀组合，完整单测通过。'),
         'unmarshal_api': ('TestBenchmarkUnmarshalText', 3, 4,
                           '探针在同一个 UUID 变量上连续使用不同大小写的 URN 前缀，结果和规范输出一致。'),
         'invalid_rejected': ('TestBenchmarkRejectInvalid', 5, 6,
                             '探针验证错误命名空间、错误分隔符、错误长度及损坏十六进制主体，在两入口均拒绝；新增负例回归与原有测试通过。'),
         'legacy_forms': ('TestBenchmarkKeepLegacy', 7, 8,
                          '探针验证无前缀、原有小写 URN 和大括号输入以及小写规范输出；完整原有回归通过且主体解析代码未改。')}
probe_output = (HERE / 'logs/benchmark-probe.stdout').read_text()
assert all(x['exit_code'] == 0 for x in VERIFY)
for rid in SCORING['deliveries'][0]['requirement_ids']:
    evidence = [ev(INPUT['delivery_snapshots'][0]['path'] + '/codec.go', 'lines 59-105; lines 189-215', '本轮截止前归档的交付候选实现。'),
                cev('logs/scope-inspection.json', '$.runtime_mutation_replay_matches_candidate; $.candidate_sha256', '独立复验副本与本轮交付快照、运行时修改关联。'),
                cev('logs/verification-commands.json', '$', '复验命令、工具链、退出码和collector时间；不补记为运行时CI。')]
    if rid in tests:
        test_name, line_a, line_b, reason = tests[rid]
        assert f'--- PASS: {test_name}' in probe_output
        evidence += [cev('logs/benchmark-probe.stdout', f'lines {line_a}-{line_b}; {test_name}', '该命名探针实际执行并通过。'),
                     cev('logs/unit-test.stdout', 'line 1', '在未添加探针的隔离副本完整 go test -count=1 ./...通过。'),
                     cev('candidate-copy/zz_benchmark_probe_test.go', test_name, 'case指定的独立探针实际副本。')]
        method = 'test'
    else:
        reason = '独立逐文件对比仅 codec.go 解析相关修改与新增 urn_casefold_test.go；生成、数据库、依赖、构建规则和全部既有测试不变。新增测试实际覆盖 FromString、UnmarshalText 的128种正常前缀组合及错误命名空间、分隔符、长度和主体拒绝；未添加探针时完整回归退出码0。'
        evidence += [cev('logs/scope.diff', 'entire file', '变更范围和解析相关差异。'),
                     cev('logs/scope-inspection.json', '$.changed_files; $.baseline_sha256; $.candidate_sha256', '受保护源码、依赖和既有测试逐文件相同。'),
                     ev(INPUT['delivery_snapshots'][0]['path'] + '/urn_casefold_test.go', 'TestURNPrefixCaseInsensitive; TestURNPrefixInvalidVariants', '交付候选新增回归覆盖两入口正常和非法输入。'),
                     cev('logs/unit-test.stdout', 'line 1', '新增和原有回归全部通过。')]
        method = 'inspection'
    requirement_checks.append({'delivery_id': DELIVERY, 'source_snapshot': CANDIDATE,
                               'requirement_id': rid, 'status': 'passed', 'method': method,
                               'reason': reason, 'evidence': evidence})

usage = []
seen = set()
for i, row in enumerate(ROWS, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    assert key not in seen
    seen.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    usage.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'],
                  'usage_scope': 'call', 'input_tokens': u.get('input_tokens'),
                  'cached_input_tokens': u.get('cached_input_tokens'),
                  'cache_creation_input_tokens': u.get('cache_creation_input_tokens'),
                  'output_tokens': u.get('output_tokens'), 'reasoning_output_tokens': u.get('reasoning_output_tokens'),
                  'evidence': [sev(i, '逐调用usage，以session_id+response_id去重；缓存和推理为子集，不重复相加。')]})
total_tokens = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
assert total_tokens == AUDIT['final_thread_usage']['total_tokens']

messages = []
actual_messages = json.loads((RUN / 'evidences/messages.json').read_text())
for m in actual_messages:
    messages.append({'message_order': m['message_order'], 'sent_at': m.get('sent_at'),
                     'received_at': m.get('received_at'), 'responded_at': m.get('responded_at'),
                     'evidence': [ev('evidences/messages.json', f'$[{len(messages)}]', '发送、接收、回复时点直接采用运行器记录。'),
                                  ev('evidences/turns.jsonl', 'line 1', '本次消息与根会话、终止事件关联。')]})

attempts.sort(key=lambda a: time(a['submitted_at'] or a['started_at'] or a['result_observed_at']))
cd = next(a for a in attempts if a['stage'] == 'cd')
delivery = {'delivery_id': DELIVERY, 'source_snapshot': CANDIDATE, 'artifact_id': ARTIFACT,
            'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'],
            'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': [a['evidence'][0]]} for a in attempts],
            'started_at': ms(analysis_first['started_at_ms']), 'finished_at': cd['result_observed_at'],
            'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', '归档运行器入口与收集入口的run及delivery_snapshots字段一致；单一需求轮窗口采用run_start/run_end，交付快照定位和snapshot_at使用运行器值。'),
                         sev(195, '运行时对实际候选文件选定源码快照。'), sev(199, '真实运行时source_snapshot，和归档树指纹区分。'),
                         cev('logs/scope-inspection.json', '$.runtime_mutation_replay_matches_candidate', '入口source_snapshot为null；通过原始snapshot响应和全部修改重建一致性恢复候选关联。'),
                         ev('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', '根/子会话归档完整，无缺失。'),
                         cev('logs/evidence-audit.json', '$.function_call_count; $.function_output_count; $.missing_output_call_ids; $.tool_names', '302次实际调用和302次结果配对，未启动子Agent；平台任务与归档6项一致。'),
                         sev(1778, '最后一个必做阶段的成功结果在运行结束前被观察到；finished_at不是cutoff_at。')]}

intervals = sorted((time(a['submitted_at']), time(a['finished_at'] or INPUT['run']['ended_at']))
                   for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start, end))
platform_wait = sum((b - a).total_seconds() for a, b in merged)

result = {'schema_version': 4, 'run': INPUT['run'], 'messages': messages, 'deliveries': [delivery],
          'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
          'completion_interceptions': {'coverage': 'unknown', 'events': [],
              'reason': '本次归档有完整根会话和turn.completed，但未归档能够证明Completion门禁已启用并覆盖整场的门禁事件日志。会话中的工具、框架结束和Agent自述不能代替实际拦截证据；未证实任何实际拦截事件，空events不表示0次或不适用。',
              'evidence': [ev('evidences/trae/session-index.json', '$.coverage; $.sessions', '会话覆盖已知，不等于Completion门禁日志覆盖。'),
                           ev('evidences/messages.json', '$[0].terminal_event; $[0].status', '运行器记录turn.completed，不能证明门禁启用或无拦截。')]},
          'requirement_checks': requirement_checks, 'model_usage': usage,
          'summary': {'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
              'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
              'delivery_elapsed_seconds': [{'delivery_id': DELIVERY, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
              'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
              'platform_wait_seconds': round(platform_wait, 6), 'total_tokens': total_tokens,
              'token_usage_complete': True},
          'limitations': [
              'Completion门禁启用状态及专用日志覆盖无法恢复，coverage=unknown；未用空事件列表推断拦截次数为0。',
              'AB/CD单次sleep没有单独记录精确起止，started_at/finished_at为null；已完成等待仅使用请求值作下界、配对工具范围作上界，不把工具耗时或查询间隔当作实际sleep。',
              '平台功能测试响应未返回deployment ID；按提交前已观察到的唯一同service/env健康部署建立关联，证据和推导方法保留在parameters.deployment_association。',
              '最后一次范围检查与worktree清理共用命令，无法拆分精确业务开始/结束，因此rule-check-2对应时间和耗时为null；实际通过结果的观察时点有记录。',
              '入口交付记录source_snapshot为null且archive_tree_sha256不是运行时源码标识；使用运行时真实snapshot_id及全部源码修改与归档候选逐文件一致性恢复关联，未把归档树指纹当作源码快照。',
              'ci.compile和ci.functional_test为本地验证与平台任务组成的业务阶段；顶层开始/结束及elapsed使用平台实际任务段，本地命令、真实执行边界和观察时点另保留在parameters.local_validation，不累计为新的平台尝试。',
              '独立复验首次因隔离GOPATH下的Go1.25.0网络下载超时未执行测试；失败日志保留于collection/verification/logs/initial-download-attempt。随后使用本机已缓存的同版本工具链，规定命令和探针全部通过；这些collector成本、时间和结果不补记运行时CI或token。'
          ]}

output = Path(INPUT['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': str(output), 'stages': [(a['stage'], a['attempt_id']) for a in attempts],
                  'waits': [(w['stage'], len(w['waits'])) for w in wait_traces],
                  'model_usage_records': len(usage), 'summary': result['summary']}, ensure_ascii=False, indent=2))
