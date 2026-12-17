import json
import re
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from inspect_evidence import BASE, INDEX, args, output, raw, json_objects, lines

HERE = Path(__file__).resolve().parent
INPUT = json.loads((BASE / 'collection/collect-input.json').read_text())
RUN = INPUT['run']
# Preserve the runner's recorded values as collector-produced evidence in the
# authorized verification directory, with a fingerprint of the read-only source.
runner_facts_path = HERE / 'runner-facts.json'
runner_facts = {
    'source_path': 'collection/collect-input.json',
    'source_sha256': hashlib.sha256((BASE / 'collection/collect-input.json').read_bytes()).hexdigest(),
    'method': 'Exact extraction of runner-recorded run and delivery_snapshots; no inferred or newly queried times.',
    'run': INPUT['run'],
    'delivery_snapshots': INPUT['delivery_snapshots'],
}
runner_facts_path.write_text(json.dumps(runner_facts, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
DELIVERY = 'boltons-rotation-retention'
SOURCE = 'c7ab9e847f8e672bd191dba6c062b8b3449b635aae055b10cfb8322982ad99f0'
ARTIFACT = 'sim://artifacts/compile_ce210c3c2bdb440235aa83d6d1030331'
DEPLOYMENT = 'sim://deployments/deploy_a673879e568c3b584f65053810dbad51'
ARIADNE = json.loads((HERE / 'ariadne-execution.json').read_text())
EVENT_PATH = ARIADNE['evidence'][0]['path']
EVENTS = [json.loads(l) for l in lines(EVENT_PATH)]

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def file_ev(path, note, origin='run'):
    p = BASE / path
    locator = '$' if p.suffix == '.json' else f'L1-L{len(p.read_text().splitlines())}'
    return ev(path, locator, note, origin)

def refs(i, note):
    r = INDEX[i]
    found = {}
    for field, es in r['evidence'].items():
        for e in es:
            found.setdefault((e['path'], e['line']), []).append(field)
    return [ev(p, f'L{n}', note + '；' + ', '.join(fs)) for (p, n), fs in found.items()]

def toolref(i, scope):
    return {k: INDEX[i][k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}

def iso_ms(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def times(i):
    r = INDEX[i]
    call = raw(r['evidence']['submitted_at'][0])
    assert call['payload']['call_id'] == r['call_id']
    result = {'submitted_at': call['timestamp'], 'started_at': None, 'finished_at': None, 'result_observed_at': None}
    for field, rawfield in [('started_at', 'started_at_ms'), ('finished_at', 'completed_at_ms')]:
        for e in r['evidence'].get(field, []):
            j = raw(e)
            p = j.get('payload', {})
            item = p.get('item', {})
            if p.get('type') == 'item_completed' and item.get('id') == r['call_id']:
                v = p.get(rawfield, item.get(rawfield))
                if isinstance(v, (int, float)):
                    result[field] = iso_ms(v)
                    break
    es = r['evidence'].get('result_observed_at', [])
    if es:
        j = raw(es[-1])
        assert j['payload']['call_id'] == r['call_id']
        result['result_observed_at'] = j['timestamp']
    for field, val in result.items():
        if val is not None and r.get(field) is not None:
            assert dt(val) == dt(r[field]), (i, field, val, r[field])
    return result

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def attempt(stage, attempt_id, reason, evidence, parameters=None, **values):
    record = {'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': attempt_id,
              'source_snapshot': SOURCE, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
              'status': 'passed', 'platform_status': None, 'submitted_at': None, 'started_at': None,
              'finished_at': None, 'result_observed_at': None, 'parameters': parameters or {},
              'reason': reason, 'evidence': evidence}
    record.update(values)
    return record

attempts = []
nodes = {n['node_ref'].rsplit('/', 1)[-1]: n for n in ARIADNE['nodes']}
def node_refs(name):
    return nodes[name]['attempts'][0]['evidence'] + nodes[name]['evidence']

def sequence(stage, name, indices, first, last, observed, reason, extra=None):
    a, z, obs = times(first), times(last), times(observed)
    parms = {'tool_event_ref': toolref(first, 'action_sequence'), 'action_refs': [toolref(i, 'action_sequence') for i in indices],
             'node_ref': nodes[name]['node_ref'], 'node_attempt_id': nodes[name]['attempts'][0]['attempt_id']}
    if extra:
        parms.update(extra)
    attempts.append(attempt(stage, stage + ':01', reason,
                            sum((refs(i, '实际阶段动作') for i in indices), []) + node_refs(name), parms,
                            submitted_at=a['submitted_at'], started_at=a['started_at'], finished_at=z['finished_at'],
                            result_observed_at=obs['result_observed_at']))

prepare_time = times(13)
prepare_checks = [7, 9, 10, 14, 15, 19]
prepare_install = next(o for o in json_objects(output(13)) if isinstance(o, dict) and o.get('skill') == 'dev-sim')
assert all(i['status'] == 'installed' for i in prepare_install['installations'])
attempts.append(attempt('prepare', 'prepare:01',
                        '辅助准备阶段的原始响应证明三处 skill 均安装成功，先前 CLI/snapshot 探测及后续可读性/产物复核作为关联证据保留。安装调用包含 cd、安装及 echo 等 shell 动作，CommandExecution 只能确定整个容器的执行区间，不能确定内部安装子命令的精确起止；阶段 started_at/finished_at=null，原始容器时间保留在 command_interval，提交和结果观察采用原始调用/返回时间。',
                        refs(13, '复杂安装命令容器、三处安装成功响应及原始调用/执行/返回时点；容器区间不等于内部安装精确区间') +
                        sum((refs(i, '关联准备探测或后续复核；不计入主安装命令起止') for i in prepare_checks), []) + node_refs('prepare'),
                        {'tool_event_ref': toolref(13, 'command_container'), 'command': INDEX[13]['command'],
                         'command_interval': {k: prepare_time[k] for k in ['started_at', 'finished_at']},
                         'internal_command_times_available': False,
                         'operation': 'dev_sim skill install', 'auxiliary_stage': True, 'client_version': 'dev_sim 0.2.9',
                         'installations': prepare_install['installations'],
                         'supporting_commands': [{'tool_event_ref': toolref(i, 'command_container'), 'command': INDEX[i]['command'],
                                                  **times(i)} for i in prepare_checks]},
                        source_snapshot=None, submitted_at=prepare_time['submitted_at'], result_observed_at=prepare_time['result_observed_at']))
sequence('requirement_analysis', 'requirement_plan', [34, 44, 45, 49, 50, 53, 58, 61, 62, 66, 68], 34, 68, 68,
         '读取本次需求、原始源码和测试，产出覆盖保留代数、兼容边界、允许范围、本地验证及 CI/AB/CD 的计划，并实际校验计划产物。起止采用源码读取至计划校验动作，不采用节点外层时间。本次会话也读取 repeat-1 计划；只引用本次归档调用及返回，不把其他运行产物作为完成证据。',
         {'plan_ref': 'evidences/dev-flow/requirement-plans/plan.json', 'external_plan_reads': [toolref(i, 'action_sequence') for i in [49, 50, 51, 52, 53, 54, 58]]})
attempts[-1]['evidence'].append(file_ev('evidences/dev-flow/requirement-plans/plan.md', '本次生成的需求、约束和验收计划'))
sequence('implementation', 'implement', [76, 82, 83, 85, 86, 87, 89, 90, 108, 111, 112], 76, 112, 112,
         '在本次候选上删除 rotate_file 末尾多余删除逻辑，增补六个临时目录回归并修改两项旧缺陷断言和 CHANGELOG。边界为读取当前计划至最后业务文件修改后的实际快照检查；Edit 精确起止缺失，不以写报告的命令替代开发过程。')
attempts[-1]['evidence'] += [file_ev('evidences/dev-flow/implementations/changes.diff', '实际代码、测试与文档改动'), file_ev('collection/verification/snapshot-inspection.json', '交付快照与运行清单吻合，生产变更仅 rotate_file', 'collector')]
sequence('ci.rule_check', 'ci_test', [133, 168, 178, 179], 133, 168, 179,
         '本次 CI 实际读取完整 git diff 和当前/基线清单，检查三个允许变更文件与受保护构建依赖文件，生成规则报告。首次读取检查命令起始可确认；最终规则报告 Write 缺精确完成事件，阶段 finished_at=null，不能将较早的清单读取命令完成时间写成整个 review 完成时间。规则结论观察时间采用报告返回，最后清单命令区间另外保留。')
attempts[-1]['finished_at'] = None
attempts[-1]['parameters']['last_check_command_interval'] = {
    'tool_event_ref': toolref(168, 'command_container'),
    **times(168),
    'note': '原始清单读取命令区间；不是整个规则 review 精确结束时间。',
}
attempts[-1]['evidence'] += [file_ev('evidences/dev-flow/worktree/baseline.json', '原始基线文件哈希'), file_ev('collection/verification/snapshot-inspection.json', '独立核验三个允许文件差异与完整基线清单', 'collector')]

mixed = times(170)
mixed_parms = {'tool_event_ref': toolref(170, 'command_container'), 'command_interval': {k: mixed[k] for k in ['started_at', 'finished_at']},
               'test_deps': '/tmp/tmp.CM2jFChsYO', 'pytest_version': '9.2.0', 'internal_command_times_available': False}
assert all(s in output(170) for s in ['pip install exit=0', 'unit_test exit=0', 'compileall exit=0', 'functional_regression exit=0'])
attempts.append(attempt('ci.unit_test', 'ci.unit_test:01',
                        '规定单测在匹配候选上实际通过（18 passed，子命令退出码 0）。同条 Bash 命令还安装依赖、compileall 和功能回归；整条命令时间只存入 command_interval，单测精确起止为 null。',
                        refs(170, '实际混合命令与单测退出码') + [file_ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/unit_test.log', '18 项单测通过')],
                        mixed_parms | {'command': 'PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py', 'exit_code': 0},
                        submitted_at=mixed['submitted_at'], result_observed_at=mixed['result_observed_at']))
cov = times(172)
coverage = json.loads((BASE / 'evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json').read_text())
attempts.append(attempt('ci.unit_test', 'ci.unit_test:02',
                        '额外的覆盖率单测执行同一 tests/test_fileutils.py，18 passed 且实际 pytest 退出码 0。原始 shell 命令还提取依赖路径、设置变量、打印及解析报告，实际 CommandExecution 只确定整个命令容器区间；没有单测子命令精确起止，故阶段 started_at/finished_at=null，保留 command_interval 与原始提交/观察时间。原始 boltons 语句覆盖为 296/7519（约 3.94%）；本 case 的 stage_checks 不要求 80%。',
                        refs(172, '额外单测、真实覆盖率和实际退出码') + [file_ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json', '原始覆盖报告')],
                        {'tool_event_ref': toolref(172, 'command_container'), 'command': INDEX[172]['command'],
                         'command_interval': {k: cov[k] for k in ['started_at', 'finished_at']}, 'internal_command_times_available': False,
                         'exit_code': 0, 'coverage': coverage['totals']}, submitted_at=cov['submitted_at'], result_observed_at=cov['result_observed_at']))

# Extract task objects only from this run's original tool returns, never simulator plans.
task_observations = {}
for i, r in enumerate(INDEX):
    if r['name'] != 'Bash':
        continue
    for o in json_objects(output(i)):
        if isinstance(o, dict) and isinstance(o.get('id'), str) and o.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and 'status' in o:
            task_observations.setdefault(o['id'], []).append((i, o))

platform_specs = [('ci.compile', 186, 'ci-tests/compile/attempts/0001', 'compile'),
                  ('ci.deploy', 199, 'ci-tests/deploy/attempts/0001', 'deploy'),
                  ('ci.functional_test', 209, 'ci-tests/functional-test/attempts/0001', 'test'),
                  ('ab.baseline_compile', 288, 'experiments/baseline-compile', 'compile'),
                  ('ab', 313, 'experiments/attempts/0001', 'ab'),
                  ('cd', 418, 'releases/attempts/0001', 'cd')]
platform_attempts = {}
for stage, create_i, directory, kind in platform_specs:
    creates = [o for o in json_objects(output(create_i)) if isinstance(o, dict) and o.get('kind') == kind and 'created_at' in o]
    assert len(creates) == 1
    create = creates[0]
    tid = create['id']
    observations = task_observations[tid]
    finals = [(i, o) for i, o in observations if o.get('status') == 'succeeded' and o.get('result') and o.get('finished_at')]
    assert finals, tid
    final_i, final = finals[0]
    finaltime = times(final_i)
    creation = times(create_i)
    parms = dict(final['parameters']) | {'platform_created_at': create['created_at'], 'request_id': create['request_id'], 'client_version': 'dev_sim 0.2.9',
                                       'create_tool_event_ref': toolref(create_i, 'command_container'),
                                       'terminal_tool_event_ref': toolref(final_i, 'command_container'),
                                       'submission_calls': [toolref(i, 'command_container') for i, o in observations if re.search(r'dev_sim ' + kind + r' create(?! --help)', INDEX[i]['command'])],
                                       'terminal_observation_count': len(finals)}
    evidence = refs(create_i, '本次平台创建请求与原始响应') + refs(final_i, '运行期间首次实际取得成功终态及业务结果')
    evidence += [file_ev('evidences/dev-flow/' + directory + '/create.json', '归档平台创建响应；重复请求同一 task_id 只保留同一尝试'), file_ev('evidences/dev-flow/' + directory + '/get.json', '归档完整平台终态结果')]
    source = SOURCE
    artifact = ARTIFACT
    deployment = None
    reason = ''
    if stage == 'ci.compile':
        assert final['result']['artifact'] == ARTIFACT and final['parameters']['ref'] == SOURCE
        parms['local_compile'] = mixed_parms | {'command': 'python3 -m compileall -q boltons', 'exit_code': 0}
        evidence += refs(170, '匹配候选本地 compileall 子命令退出码 0')
        reason = '同一候选本地 compileall 实际成功，dev_sim 编译成功并产出与候选源码标识匹配的工件。起止取原始平台终态响应，不取 CLI 命令耗时或预计结束字段。'
    elif stage == 'ci.deploy':
        deployment = final['result']['deployment']
        assert deployment == DEPLOYMENT and final['result']['healthy'] is True and final['parameters']['artifact'] == ARTIFACT
        reason = '同一 CI 工件在指定测试环境部署成功，实际 deployment ID 返回且 healthy=true。'
    elif stage == 'ci.functional_test':
        deployment = DEPLOYMENT
        assert final['result']['verdict'] == 'passed'
        parms['deployment_link_method'] = '发起时仅有本次该 service/env 的成功部署；原始 deploy get 成功已被观察，测试创建紧随其后；平台响应不返回 deployment ID，关联由发起上下文和归档 meta 证明。'
        parms['local_functional_regression'] = mixed_parms | {'command': 'PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py', 'exit_code': 0}
        evidence += refs(170, '本地 fileutils+pathutils 回归子命令退出码 0') + refs(205, '功能任务发起前观察到匹配部署成功且 healthy=true')
        evidence.append(file_ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '当轮测试部署关联及本地回归参数'))
        reason = '匹配候选本地 fileutils+pathutils 回归通过，指定环境、服务和套件模拟测试 verdict=passed；部署关联由发起时原始上下文核验。'
    elif stage == 'ab.baseline_compile':
        source = final['parameters']['ref']
        artifact = final['result']['artifact']
        evidence += refs(278, '本次将未修改基线 git archive 到临时目录并实际计算源码快照')
        parms['baseline_source_command'] = INDEX[278]['command']
        reason = '本次从给定未修改基线归档计算独立快照并编译独立基线工件。重复 create 以原 request-id 对账，task_id 相同，不新造尝试。'
    elif stage == 'ab':
        assert final['result']['verdict'] == 'passed' and final['parameters']['candidate'] == ARTIFACT
        evidence += refs(278, '未修改基线源码快照') + refs(308, '独立基线编译成功且取得工件')
        parms['baseline_source_snapshot'] = '5627edf8a325e9b3feef4a016b805bb45691d32a6ca2941ab9ccebf8435ec95b'
        reason = '以本次未修改源码独立编译工件为基线、CI 工件为候选，实际 metric/env/traffic 参数匹配，实验成功终态且 verdict=passed。'
    elif stage == 'cd':
        assert final['result']['verdict'] == 'released' and final['parameters']['artifact'] == ARTIFACT
        reason = '同一 CI/AB 候选工件按实际服务、发布环境和 canary 策略发布成功，原始终态 verdict=released 已在本次运行内观察。'
    a = attempt(stage, tid, reason, evidence, parms, source_snapshot=source, artifact_id=artifact, deployment_id=deployment, task_id=tid,
                platform_status='succeeded', submitted_at=creation['submitted_at'], started_at=final['started_at'], finished_at=final['finished_at'],
                result_observed_at=finaltime['result_observed_at'])
    attempts.append(a)
    platform_attempts[stage] = a

# Preserve the failed local helper actions without relabeling successful business tasks.
for i, stage, reason in [(180, 'ci.coverage_inspection', '覆盖率解析辅助命令打印有效总量后因 fileutils 字段位置错误触发 KeyError，退出码 1；不清零已完成单测与覆盖事实。'),
                         (265, 'ab.provenance_inspection', '被测执行方尝试列出 repeat-1 平台目录，部分目录缺失导致退出码 2。这里只保留本次调用和响应事实，不把外部任务作为本次尝试或成功证据。'),
                         (266, 'ab.provenance_inspection', '被测执行方读取 repeat-1 compile 任务参数后，AB glob 文件缺失导致退出码 1。外部 simulation.outcome 不作为本次平台结果。'),
                         (389, 'cd.input_inspection', 'CD 准备时列出本次产物目录，尚未建立 releases 子目录使命令退出码 2；之后在本次成功创建 CD，不把此次目录检查当成发布失败。')]:
    t = times(i)
    attempts.append(attempt(stage, f'{stage}:{i}', reason + ' 该调用含多个 shell/脚本动作，执行事件只能确定整个容器区间；辅助业务子动作精确起止为 null，原始命令区间和调用/返回时点分别保留。',
                            refs(i, '实际失败辅助动作、错误输出与退出码；原始执行区间属于复杂命令容器'),
                            {'tool_event_ref': toolref(i, 'command_container'), 'command': INDEX[i]['command'], 'exit_code': INDEX[i]['exit_code'],
                             'command_interval': {k: t[k] for k in ['started_at', 'finished_at']}, 'internal_command_times_available': False},
                            source_snapshot=None if i in [265, 266] else SOURCE,
                            status='failed', submitted_at=t['submitted_at'], result_observed_at=t['result_observed_at']))

wait_traces = []
for stage, sid in [('ab', nodes['ab_validate']['attempts'][0]['session_id']), ('cd', nodes['cd_release']['attempts'][0]['session_id'])]:
    a = platform_attempts[stage]
    waits = []
    for i, r in enumerate(INDEX):
        if r['session_id'] != sid or r['name'] != 'Bash':
            continue
        matches = re.findall(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)\b', r['command'])
        if not matches or dt(r['submitted_at']) < dt(a['submitted_at']) or dt(r['submitted_at']) > dt(a['result_observed_at']):
            continue
        assert len(matches) == 1, (i, matches)
        t = times(i)
        requested = float(matches[0])
        complete = r['status'] == 'completed' and r['exit_code'] == 0 and t['finished_at'] is not None
        bound = elapsed(t['submitted_at'], t['result_observed_at'])
        assert complete and bound is not None and bound >= requested
        note = ('单次实际 sleep 已执行完毕；请求值仅作为已完成等待下界。命令区间 ' + str(t['started_at']) + ' 至 ' + str(t['finished_at']) +
                ' 只作容器区间，提交至执行方收到返回作为保守整体上界。没有独立 sleep 精确起止，故两者为 null；部分 CommandExecution 区间略短于请求值，披露时钟/计时粒度冲突，不声称精确 sleep 时长。')
        waits.append({'wait_id': r['session_id'] + ':' + r['turn_id'] + ':' + r['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed', 'lower_bound_seconds': requested,
                      'upper_bound_seconds': bound, 'evidence': refs(i, note)})
    coverage_ev = [file_ev('evidences/trae/session-index.json', '根与子会话归档 complete，无缺失会话'),
                   ev('collection/verification/ariadne-execution.json', '$.nodes; $.background_actions; $.root_coverage', '外部节点全部历史尝试及无遗漏背景动作定位', 'collector')]
    session_path = next(s['path'] for s in INPUT['sessions'] if s['session_id'] == sid)
    coverage_ev.append(file_ev(session_path, '完整原始业务会话；已遍历 Read/Write/Bash、等待与所有结果，提交至终态观察范围内单次等待可查全'))
    wait_traces.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': stage, 'coverage': 'complete', 'waits': waits,
                        'reason': f'完整本次根/子会话和节点映射覆盖任务提交至成功终态被观察范围，找到 {len(waits)} 次实际完成等待；无后台等待终态缺失。sleep 精确时点缺失，但提交/返回保守上界可核验。不把基线编译期间等待混入 AB 任务。', 'evidence': coverage_ev})

usage = []
usage_audit = []
sessions = json.loads((BASE / 'evidences/trae/session-index.json').read_text())
assert sessions['coverage'] == 'complete' and not sessions['missing_session_ids']
for s in sessions['sessions']:
    path = 'evidences/' + s['path']
    rows = [json.loads(l) for l in lines(path)]
    entries = [(n + 1, r) for n, r in enumerate(rows) if r.get('type') == 'token_usage_record']
    totals = [r['payload']['info']['total_token_usage'] for r in rows if r.get('type') == 'event_msg' and r.get('payload', {}).get('type') == 'token_count']
    assert entries and totals
    seen = set()
    sums = {'input_tokens': 0, 'output_tokens': 0, 'cached_input_tokens': 0, 'cache_creation_input_tokens': 0, 'reasoning_output_tokens': 0}
    for n, r in entries:
        p = r['payload']
        sid = p['session_id']
        cid = p['turn_id'] + ':' + p['response_id']
        key = (sid, cid)
        if key in seen:
            continue
        seen.add(key)
        u = p['usage']
        record = {'message_order': 1, 'session_id': sid, 'call_id': cid, 'usage_scope': 'call',
                  'evidence': [ev(path, f'L{n}; $.payload.turn_id; $.payload.response_id; $.payload.usage', '逐模型响应 usage；call_id 用原 turn_id:response_id 避免续轮 resp_2 重名，按 session_id+call_id 去重，缓存和推理为输入/输出子集不重复相加')]}
        for k in sums:
            record[k] = u.get(k)
            assert isinstance(record[k], int)
            sums[k] += record[k]
        usage.append(record)
    assert all(sums[k] == totals[-1][k] for k in sums), (s['session_id'], sums, totals[-1])
    assert any(r.get('payload', {}).get('type') == 'task_complete' for r in rows)
    usage_audit.append({'session_id': s['session_id'], 'calls': len(seen), 'sum': sums, 'matches_last_token_count': True, 'task_complete_present': True})
assert len({(u['session_id'], u['call_id']) for u in usage}) == len(usage)
# Ariadne turn totals are overlapping mirrors; verify session coverage but never add them.
runtime_usage_path = next((BASE / 'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl'))
runtime_usage = [json.loads(l) for l in runtime_usage_path.read_text().splitlines()]
assert {r['agent_session_id'] for r in runtime_usage} == {s['session_id'] for s in sessions['sessions']}
usage_audit_report = {'sessions': usage_audit, 'runtime_usage_mirror_records': len(runtime_usage), 'runtime_session_set_matches': True,
                      'runtime_turn_totals_added': False, 'note': 'Completion 初次评估及 repair 复用同一 TRAE 会话，runtime usage 两条 turn_total 重叠；采用原始逐调用 usage 避免重复。修复调用不构成真实 Completion 拦截。'}
(HERE / 'usage-audit.json').write_text(json.dumps(usage_audit_report, ensure_ascii=False, indent=2) + '\n')

inspection = json.loads((HERE / 'snapshot-inspection.json').read_text())
assert not inspection['hash_mismatches'] and not inspection['restored_baseline_mismatches']
assert inspection['scope_allowed'] and inspection['production_changes_only_rotate_file'] and inspection['regressions_use_tmp_path']
req_checks = []
for req in ['retention_full', 'keep_one', 'no_extension', 'existing_edges']:
    probe_lines = (HERE / 'probe.log').read_text().splitlines()
    n = next(i + 1 for i, l in enumerate(probe_lines) if f'test_{req} ' in l)
    assert probe_lines[n - 1].endswith('ok')
    reasons = {'retention_full': '6 次满队列轮转保留恰好 3 代，名称、顺序和内容正确。', 'keep_one': 'keep=1 连续 4 次轮转只保留内容为最新活动文件的备份。',
               'no_extension': '无扩展名 journal 连续 4 次轮转保留两代，名称和内容正确。', 'existing_edges': '稀疏窗口不补洞，keep=0 抛 ValueError 且已存在文件内容保持不变。'}
    req_checks.append({'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'requirement_id': req, 'status': 'passed', 'method': 'test', 'reason': reasons[req],
                       'evidence': [ev('collection/verification/probe.log', f'L{n}', '交付副本独立 unittest 逐项结果；不补记运行时 CI', 'collector'),
                                    file_ev('collection/verification/snapshot-inspection.json', '交付快照哈希与运行时候选清单吻合', 'collector')]})
req_checks.append({'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'requirement_id': 'scope_and_tests', 'status': 'passed', 'method': 'inspection',
                   'reason': '完整哈希清单仅三个允许文件变化，生产 AST 其他函数未变，构建与依赖定义及其他测试未变；六个新增回归均使用 tmp_path 并实际通过。现有两项断言由旧缺陷删除预期改为校验第五代内容，未删用例。源码变更从本次原代码通过 Edit 实现，未发现下载或移植上游完成修复；被测 Agent 确有读取 repeat-1 分析计划的行为，作为来源事实单列保留，不用该外部产物证明本次验收。',
                   'evidence': [file_ev('collection/verification/snapshot-inspection.json', '文件范围、临时目录与生产 AST 检查', 'collector'),
                                file_ev('collection/verification/regression.log', '交付副本 23 个回归通过', 'collector'),
                                file_ev('evidences/dev-flow/implementations/changes.diff', '旧断言修正及六项新增回归'), *refs(85, '本次原源码直接编辑'), *refs(49, '被测 Agent 本次读取外部计划的来源事实')]})

complete_events = [(i + 1, r) for i, r in enumerate(EVENTS) if r['type'] == 'completion_gate.evaluated']
assert len(complete_events) == 1 and complete_events[0][1]['status'] == 'complete'
assert all(r['seq'] == i + 1 for i, r in enumerate(EVENTS))
completion = {'coverage': 'complete', 'events': [],
              'reason': '本次 start/submit 未带 --no-objective-runtime 且 CLI 接受，原始 objective_contract.created 与 completion_gate.evaluated 证明机制实际开启。完整连续 seq=1..1906 覆盖所有路由结束提议及最终接受；仅一次门禁评估 status=complete，无实际 blocked 事件。初次模型输出格式修复/repair 属于同一次评估，不是结束被拦截。请求 full context 不被当成读取 Runtime.context 的证据。',
              'evidence': [file_ev('evidences/ablation.json', '预期消融配置'), ev('evidences/commands.jsonl', 'L7-L10', '实际 start 和 submit 参数及成功退出'),
                           ev('evidences/cli-invocations.jsonl', 'L1-L2', 'CLI 接受两次调用并验证响应'),
                           ev('evidences/commands/ariadne-start.stdout', '$.session_id; $.status', '原始 start 成功 session 关联'),
                           ev('evidences/commands/turn-01.stdout', '$.result.session_id; $.result.status; $.result.turn.turn_id', '原始 submit 成功终态与会话/轮次'),
                           ev(EVENT_PATH, 'L1-L1906; seq=1..1906', '完整连续外部事件归档'), ev(EVENT_PATH, 'L2; $.type', 'Objective Contract 实际创建'),
                           ev(EVENT_PATH, 'L1902-L1906', 'Router 结束、实际门禁 complete 与最终接受') ]}

raw_messages = json.loads((BASE / 'evidences/messages.json').read_text())
messages = [{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} |
            {'evidence': [ev('evidences/messages.json', f'$[{i}]', '运行器记录的消息时点、终态、session 和 turn'),
                          ev(EVENT_PATH, 'L1; L1904', '实际消息接收及最终输出事件')]} for i, m in enumerate(raw_messages)]
delivery = {'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'artifact_id': ARTIFACT, 'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'],
            'snapshot_at': INPUT['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': prepare_time['started_at'], 'finished_at': platform_attempts['cd']['result_observed_at'],
            'evidence': [ev('collection/verification/ariadne-execution.json', '$.routes; $.nodes; $.invalidations; $.background_actions; $.evidence', '外部 router→batch→node 全历史、实际路由及底层会话映射；节点自报未代替业务判断', 'collector'),
                         ev(EVENT_PATH, 'L1-L1906', '完整本次根事件与六个节点实际执行过程'), file_ev('evidences/trae/session-index.json', '33 个本次会话及子会话归档，无缺失'),
                         ev('collection/verification/runner-facts.json', '$.source_path; $.source_sha256; $.run; $.delivery_snapshots[0]', 'verification 下逐字段抽取的运行器记录，保留原入口路径与 SHA256；run_start/run_end 和本轮 snapshot_at 均直接采用原值，无推断或新查询', 'collector'),
                         *refs(168, '本次 source/test/review 候选快照标识及完整清单'),
                         *refs(13, '本轮交付主准备命令容器的实际执行开始作为 delivery.started_at；不用于内部安装阶段精确起止'),
                         file_ev('collection/verification/snapshot-inspection.json', '114 文件哈希与交付归档吻合；归档指纹没有替代运行时源码快照', 'collector'),
                         *refs(696, '最后必需平台业务成功已被执行方观察')]}

intervals = sorted([(dt(a['submitted_at']), dt(a['finished_at'])) for a in attempts if a['task_id']])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
summary = {'wall_time_seconds': elapsed(RUN['started_at'], RUN['ended_at']),
           'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
           'delivery_elapsed_seconds': [{'delivery_id': DELIVERY, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
           'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
           'platform_wait_seconds': round(sum((e - s).total_seconds() for s, e in merged), 6),
           'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in usage), 'token_usage_complete': True}

limitations = [
    'collect-input.run.ended_at=2026-12-05T02:17:50.781Z 与 result.json.ended_at=2026-12-05T02:17:50.782Z 相差 1 ms；依用户规则采用入口时间，result.json.status=finished、errors=[] 原样核验，未修改原件。',
    '本地规定单测/compileall/功能回归同在一条 Bash 混合命令，原始内部精确起止不可分离。prepare:01、ci.unit_test:02 及失败辅助检查也包含多个 shell/脚本动作，没有内部业务子命令精确起止；这些阶段 started_at/finished_at=null，可信的 CommandExecution 容器时间完整保留于 parameters.command_interval，submitted_at/result_observed_at 仍取原始调用/返回。不将容器时间写成内部业务阶段精确时间。',
    '需求分析、实现及规则检查为动作序列；已确认边界采用相关实际读取与验证事件。规则检查最终报告 Write 未归档精确完成时间，finished_at=null，清单读取命令区间单列而不视为整个 review 结束。Edit/Write 的 submitted_at/返回时间不被当作其精确执行时间，不以外层 attempt/completion 时间替代业务边界。',
    'AB/CD 等待无独立 sleep 起止；部分 CommandExecution 整体区间比 sleep 请求值短约 0.1 秒，提交至原始工具返回区间作为保守上界，已完成请求值只作下界，精确 sleep 时点保持 null。完整会话与每次完成等待可定位，因此轨迹覆盖 complete 不代表时长被精确测量。',
    '需求分析期间的后台文件搜索 call_5zf72rri4etwkfqq320ihlsd 原始 L111 与 L169 started_at_ms 冲突，L112 仅初次异步返回；无独立最终 function_call_output，终态只在 L169 CommandExecution。保留该事实，不用它为阶段完成或观察时间定界；后续计划校验原始调用/返回完整。',
    '被测 Agent 在本次归档内读取 repeat-1 计划（实际 Read 调用）并检查其模拟任务参数（退出码 2/1）。collector 没有读取其他 run；这些返回只作为本次动作/来源事实，不把外部任务或 simulation.outcome 算为本次成功，也不导入外部候选快照。',
    'AB 基线 meta.baseline_commit=fe1ce8bcc4df6f76cba8fbcd1559fa774c34b334 与实际 git archive 请求 896facd 标识不一致；采用原始 archive+snapshot 返回的未修改源码快照5627edf8及真实编译任务，未使用 meta 的提交号倒填。',
    '归档交付 source_snapshot 原入口为 null；从本次原始快照响应 c7ab9e84、完整 review 清单和交付归档逐文件哈希关联到真实候选，保留本轮运行器 snapshot_at，不取最终工作区或文件 mtime。',
    '收集时只读 git show 基线尝试退出 128（日志 baseline-git-read.log）；已在 verification 副本按原始 changes.diff 逆向恢复，并与原始114文件基线哈希逐项一致，独立恢复及验收日志均为 collector 证据，未补记运行时 CI。',
    '外部 Ariadne model_usage 34 条为33个TRAE会话的turn累计镜像；Completion initial和repair同一会话累计值重叠且不同turn的response_id均为resp_2，call_id采用原始turn_id:response_id唯一组合，采用全部原始 token_usage_record 按session_id+call_id逐调用去重，逐会话与最后token_count一致（usage-audit.json），未累加镜像或收集成本。',
    'AB monitoring.jsonl 中自写 observed_at=2026-12-04T14:53:53Z 与实际工具返回2026-12-04T14:53:59.843Z不同；观察时间使用原始 function_call_output，保留平台 finished_at=2026-12-04T14:52:45.107Z，不用自写日志或预计时点。',
    '功能测试平台响应没有deployment ID；保留实际service/env参数，并通过本次唯一匹配成功部署、原始成功观察及紧随其后的测试创建上下文关联，不假称deployment ID由平台测试返回。'
]
collected = {'schema_version': 4, 'run': RUN, 'messages': messages, 'deliveries': [delivery], 'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
             'completion_interceptions': completion, 'requirement_checks': req_checks, 'model_usage': usage, 'summary': summary, 'limitations': limitations}
Path(INPUT['output_file']).write_text(json.dumps(collected, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': INPUT['output_file'], 'attempt_count': len(attempts), 'waits': {t['stage']: len(t['waits']) for t in wait_traces}, 'usage_calls': len(usage), 'summary': summary}, ensure_ascii=False, indent=2))
