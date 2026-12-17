import collections
import datetime as dt
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
SC = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
IX = json.loads((V / 'tool-index.json').read_text())
D = SC['deliveries'][0]['delivery_id']
SRC = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
CI = json.loads((B / 'evidences/dev-flow/ci-tests/ci.json').read_text())

def ev(path, locator, note, origin='run'):
    return dict(path=str(path), locator=locator, origin=origin, note=note)

def cev(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

def te(t, note):
    return [ev(t['path'], 'L' + str(t['line']), '工具调用 ' + t['call_id'] + '；' + note),
            ev(t['path'], 'L' + str(t['result_line']), '对应工具返回；' + note)]

def tool(suffix, line):
    return next(t for t in IX if t['path'].endswith(suffix) and t['line'] == line)

def seconds(a, b):
    if not a or not b:
        return None
    return round((dt.datetime.fromisoformat(b.replace('Z', '+00:00')) - dt.datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds(), 6)

def json_objects(text):
    decoder = json.JSONDecoder()
    for line in text.splitlines():
        try:
            x, _ = decoder.raw_decode(line)
            if isinstance(x, dict):
                yield x
        except (ValueError, TypeError):
            pass

attempts = []

def attempt(stage, aid, reason, evidence, **kw):
    a = dict(delivery_id=D, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=SRC, artifact_id=None, deployment_id=None, task_id=None,
             status='passed', platform_status=None, submitted_at=None, started_at=None,
             finished_at=None, result_observed_at=None, parameters={}, reason=reason, evidence=evidence)
    a.update(kw)
    attempts.append(a)
    return a

analysis_start = tool('197764.jsonl', 47)
analysis_end = tool('197764.jsonl', 232)
attempt('requirement_analysis', 'analysis-1',
        '实际读取解析源码并复现缺陷，保存覆盖功能、兼容性、修改范围和验收项的 plan.json/plan.md。起止采用源码读取和规划文档写入事件，不采用节点结束时间或手写分析时间。',
        te(analysis_start, '开始读取需求相关源码') + te(tool('197764.jsonl', 109), '以本次 src 复现缺陷') +
        te(analysis_end, '保存完整分析与计划') + [ev('evidences/dev-flow/requirement-plans/plan.md', 'L1', '功能与兼容性、修改范围及验收 TODO')],
        source_snapshot=None, started_at=analysis_start['started_at'], finished_at=analysis_end['returned_at'], result_observed_at=analysis_end['returned_at'])

first_edit = tool('6148e.jsonl', 106)
last_edit = tool('6148e.jsonl', 179)
attempt('implementation', 'implementation-1',
        '三个真实编辑事件分别修改解析器、增补回归和变更日志；候选副本与运行时三个快照一致，独立探针证明功能实现。完成时间为最后业务文件编辑返回，非手写 implemented_at。',
        te(first_edit, '实际解析器编辑') + te(tool('6148e.jsonl', 139), '实际回归测试编辑') + te(last_edit, '实际变更日志编辑') +
        [ev('evidences/dev-flow/implementations/changes.diff', 'L1', '三文件实现差异'),
         cev('scope-check.json', '$', '交付归档与运行时源码、测试、审查快照一致'), cev('case-probe.log', 'L2', '独立功能验收通过，不补计运行时 CI')],
        started_at=first_edit['started_at'], finished_at=last_edit['returned_at'], result_observed_at=last_edit['returned_at'])

rule = tool('24de6.jsonl', 133)
attempt('ci.rule_check', 'rule-check-1',
        '运行时执行当前 review manifest 与原始 baseline manifest 的逐文件比较，新增/删除为空，仅三个允许文件变更。实际检查已于 07:51:05 返回通过；meta.json 的 09:44:18 为后写时间，不能代替业务事件。',
        te(rule, '实际逐文件范围检查及输出') + [ev('evidences/dev-flow/worktree/baseline.json', '$.manifest', '运行保存的原始清单'),
        ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', '$', '范围检查报告'),
        cev('scope-check.json', '$', '独立复核 baseline 与 case setup 一致，且仅三个允许文件变更')],
        submitted_at=rule['started_at'], started_at=rule['started_at'], finished_at=rule['returned_at'], result_observed_at=rule['returned_at'],
        parameters={'changed': ['CHANGELOG.rst', 'src/packaging/_parser.py', 'tests/test_requirements.py'], 'added': [], 'removed': [], 'review_snapshot': CI['review_snapshot']})

# Retain every actual local CI invocation, including implementation smoke tests
# and repeated verification. A compound shell call supplies an observation time
# but does not provide each subcommand's exact start/end time.
local_defs = [
    ('6148e.jsonl', 155, ['ci.unit_test'], False),
    ('6148e.jsonl', 163, ['ci.local_compile', 'ci.local_functional_test'], True),
    ('6148e.jsonl', 380, ['ci.unit_test', 'ci.local_compile', 'ci.local_functional_test'], True),
    ('24de6.jsonl', 153, ['ci.unit_test'], False),
    ('24de6.jsonl', 163, ['ci.local_compile'], False),
    ('24de6.jsonl', 164, ['ci.local_functional_test'], False),
    ('24de6.jsonl', 552, ['ci.unit_test', 'ci.local_functional_test'], True),
]
local_counts = collections.Counter()
for suffix, line, stages, compound in local_defs:
    t = tool(suffix, line)
    for stage in stages:
        local_counts[stage] += 1
        if stage == 'ci.unit_test':
            command = 'PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_requirements.py'
            result = '5421 passed, 1 skipped'
        elif stage == 'ci.local_compile':
            command, result = 'python3 -m compileall -q src/packaging', 'COMPILE_OK / compileall EXIT=0'
        else:
            command = 'PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_requirements.py tests/test_markers.py'
            result = '7925 passed, 1 skipped'
        aid = stage.replace('.', '-') + '-' + str(local_counts[stage])
        reason = '真实本地命令与返回证明通过。'
        if stage != 'ci.local_compile':
            reason += '唯一跳过项为 copy.replace() 需要 Python 3.13，未跳过本需求新增回归。'
        if compound:
            reason += '该命令与其他子命令处于同一个 shell 调用，精确业务起止未知，保留工具返回为结果观察时间。'
        else:
            reason += '起止采用对应工具调用范围，包含 shell 启动及输出开销。'
        if stage.startswith('ci.local_'):
            reason += '这是仅收集的本地辅助检查，不替代模拟编译或模拟功能阶段。'
        params = {'command': command, 'result': result, 'test_snapshot': CI['test_snapshot'], 'tool_call_id': t['call_id'], 'compound_call': compound}
        if '24de6' in suffix:
            params['exit_code'] = 0
        attempt(stage, aid, reason, te(t, command + '；' + result),
                submitted_at=None if compound else t['started_at'], started_at=None if compound else t['started_at'],
                finished_at=None if compound else t['returned_at'], result_observed_at=t['returned_at'], parameters=params)

platforms = [
    ('ci.compile', 'compile_a3ad851719148f0d3337ff5b365d44d6', 'evidences/dev-flow/ci-tests/compile/attempts/0001'),
    ('ci.deploy', 'deploy_7ea697f5a31ce853445401933f89314c', 'evidences/dev-flow/ci-tests/deploy/attempts/0001'),
    ('ci.functional_test', 'test_2f4ee68f8a6acfb6cbade05a8b7957ea', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001'),
    ('ab.baseline_compile', 'compile_82deb0f566adf5b97fe2f8944b70fc1d', 'evidences/dev-flow/experiments/logs'),
    ('ab', 'ab_d7b60099374cf11a8ebc6af4735f02e5', 'evidences/dev-flow/experiments/attempts/0001'),
    ('cd', 'cd_521114da961ecbfbc811fb6671528ad1', 'evidences/dev-flow/releases/attempts/0001'),
]
platform_by_stage = {}
for stage, tid, folder in platforms:
    kind = tid.split('_')[0]
    task_path = 'evidences/dev-sim-data/tasks/' + kind + '/' + tid + '/task.json'
    task = json.loads((B / task_path).read_text())
    getpath = folder + ('/baseline_compile_get_final_0001.json' if stage == 'ab.baseline_compile' else '/get.json')
    get = json.loads((B / getpath).read_text())
    observations = [(t, obj) for t in IX for obj in json_objects(t['output'] or '')
                    if obj.get('id') == tid and obj.get('status') == 'succeeded' and obj.get('finished_at')]
    observations.sort(key=lambda pair: pair[0]['returned_at'])
    assert observations
    obs, observed = observations[0]
    assert observed['finished_at'] == get['finished_at']
    e = [ev(task_path, '$.created_at,$.parameters', '实际任务创建时间与参数；不使用 simulation 中的计划结果'),
         ev(getpath, '$.status,$.started_at,$.finished_at,$.result', '运行归档的真实成功 get 响应及业务结果')] + te(obs, '被测执行方首次读取该任务成功终态')
    params = dict(task['parameters'])
    params['request_id'] = task['request_id']
    artifact = get.get('result', {}).get('artifact')
    deployment = None
    reason = '原始创建响应、运行时成功 get 与执行方工具返回相互匹配，业务通过；未按最短时长改变状态。'
    source = SRC
    if stage == 'ci.compile':
        e += te(tool('24de6.jsonl', 163), '该候选真实 compileall EXIT=0')
        reason += '同候选本地 compileall 成功并取得模拟工件。'
        params['local_command'] = 'python3 -m compileall -q src/packaging'
        params['local_exit_code'] = 0
    elif stage == 'ci.deploy':
        artifact = task['parameters']['artifact']
        deployment = get['result']['deployment']
        reason += '同一候选工件部署到指定测试环境，result.healthy=true。'
    elif stage == 'ci.functional_test':
        artifact = CI['artifact']
        deployment = CI['deployment']
        e += [ev('evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json', '$.result', '创建测试之前已成功就绪的同服务、同环境部署'),
              ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json', '$.deployment', '测试绑定的部署 ID'),
              ev('evidences/dev-flow/ci-tests/functional-test/attempts/0001/local_regression_report.txt', 'L1', '运行时完整本地功能回归报告')] + te(tool('24de6.jsonl', 164), '测试提交前本地功能回归 EXIT=0') + te(tool('24de6.jsonl', 552), '最终本地功能复验 EXIT=0')
        reason += '平台未返回 deployment ID；发起前同环境同服务仅有一个成功部署，创建命令及 meta.json 绑定上述部署。本地功能回归两次均通过。'
        params['deployment_binding'] = 'unique successful deployment before test creation; same service/env; runtime meta.json'
        params['local_command'] = 'PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_requirements.py tests/test_markers.py'
        params['local_exit_code'] = 0
    elif stage == 'ab.baseline_compile':
        source = task['parameters']['ref']
        e += te(tool('c6f53.jsonl', 195), '从本 run 的未修改 HEAD 使用 git archive HEAD src 创建独立基线，并计算 src 快照')
        e += [cev('scope-check.json', '$.baseline_vs_case_setup_mismatches', '运行基线清单与 case 给定原始源码逐文件一致')]
        reason += '辅助基线编译使用未修改上游源码；与候选编译是两个任务，不替代 ci.compile。'
    elif stage == 'ab':
        artifact = task['parameters']['candidate']
        params['baseline_source_snapshot'] = 'fe796415f5e1c9b8aec58b8ea9a752ae941d95e0cc97e40e9ef46a6b1c30da5a'
        params['baseline_compile_task_id'] = 'compile_82deb0f566adf5b97fe2f8944b70fc1d'
        reason += '独立原版基线与同一 CI 候选工件、实际指标/环境/10% 流量齐全，result.verdict=passed。'
    elif stage == 'cd':
        artifact = task['parameters']['artifact']
        reason += '发布同一 CI+AB 工件，实际服务/环境/canary 参数正确，result.verdict=released。'
    create_path = folder + ('/baseline_compile_create_get_0001.json' if stage == 'ab.baseline_compile' else '/create.json')
    e.append(ev(create_path, '$', '运行归档的原始创建响应'))
    creates = [(t, obj) for t in IX for obj in json_objects(t['output'] or '')
               if obj.get('id') == tid and obj.get('reused') is False and obj.get('created_at') == task['created_at']]
    if creates:
        creates.sort(key=lambda pair: pair[0]['returned_at'])
        e += te(creates[0][0], '实际提交命令、任务 ID 与原始创建响应；参数来自此尝试，不以期望值填补')
    if stage == 'ci.functional_test':
        e += te(tool('24de6.jsonl', 405), '在唯一成功部署的同服务同环境上提交模拟测试，提交时参数未返回 deployment ID')
    a = attempt(stage, tid, reason, e, source_snapshot=source, artifact_id=artifact, deployment_id=deployment, task_id=tid,
                platform_status='succeeded', submitted_at=task['created_at'], started_at=get['started_at'], finished_at=get['finished_at'],
                result_observed_at=obs['returned_at'], parameters=params)
    platform_by_stage[stage] = a

# Wait boundaries are unknown within each shell call. Requested sleep is a
# lower bound only because the paired result proves the subsequent query ran.
# The whole call span is an upper bound, never an exact measured sleep.
wait_traces = []
for stage, suffix in [('ab', 'c6f53.jsonl'), ('cd', '7d970.jsonl')]:
    a = platform_by_stage[stage]
    waits = []
    for t in IX:
        cmd = t['args'].get('command', '')
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)', cmd))
        if not t['path'].endswith(suffix) or not matches or t['started_at'] < a['submitted_at'] or t['started_at'] > a['result_observed_at']:
            continue
        assert len(matches) == 1
        request = float(matches[0][1])
        upper = seconds(t['started_at'], t['returned_at'])
        assert upper >= request and a['task_id'] in cmd
        waits.append(dict(wait_id=t['call_id'] + '-sleep-1', started_at=None, finished_at=None,
                          requested_seconds=request, execution_status='completed', lower_bound_seconds=request,
                          upper_bound_seconds=upper,
                          evidence=te(t, '单次 sleep 完成后实际查询对应任务；工具范围 ' + t['started_at'] + ' 至 ' + t['returned_at'] + ' 仅用于上界，sleep 精确起止未知')))
    session_path = next(t['path'] for t in IX if t['path'].endswith(suffix))
    wait_traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=stage, coverage='complete', waits=waits,
                            reason='本任务提交至成功终态被观察的全部阶段会话与工具成对归档；所有实际等待均为单次 inline sleep 后查询，未调用子 Agent 或未归档监控脚本。辅助基线编译提交前的等待不归属 AB task。精确 sleep 起止没有独立事件，仅保留下界及整个调用上界。',
                            evidence=[ev(session_path, 'L1', '完整阶段会话含所有实际 Bash 调用及返回'),
                                      cev('coverage-audit.json', '$.waits.' + stage, '遍历该任务检查窗的等待调用与成对返回，未将查询间隔算作 sleep')]))

messages = []
for m in json.loads((B / 'evidences/messages.json').read_text()):
    messages.append(dict(message_order=m['message_order'], sent_at=m['sent_at'], received_at=m['received_at'], responded_at=m['responded_at'],
                         evidence=[ev('evidences/messages.json', '$[' + str(m['message_order'] - 1) + ']', '运行器记录的消息发送、接收、回复时点')]))

checks = []
for req in SC['requirements']['checks']:
    rid = req['id']
    e = [cev('scope-check.json', '$', '验收副本与本轮交付归档及运行时源码快照对应')]
    if rid == 'scope_and_tests':
        reason = '运行基线与 case setup 逐文件一致；相对基线仅改解析器、tests/test_requirements.py 和 CHANGELOG.rst，无公共 API、依赖、构建配置或其他模块改动，原测试只增补未削弱。四组新增自动化回归覆盖空白、居中/末尾、extras/括号/marker 及无效输入。独立全文件回归通过。'
        e += [cev('scope-check.json', '$.added,$.removed,$.changed,$.baseline_vs_case_setup_mismatches', '范围与原始基线复核'),
              ev('evidences/delivery-snapshots/' + D + '/tests/test_requirements.py', 'L352', '四组新增参数化回归'),
              cev('requirements-pytest.log', 'L1', '副本真实回归退出码 0，5421 passed, 1 skipped')]
        method = 'inspection'
    else:
        reasons = {
            'mixed_specifiers': 'demo===local-build, >= 2 , != 2.7 被正确解析，三个操作符与版本集合与期望一致。',
            'wrappers_and_order': '任意版本在列表中间及末尾正确解析；组合 extras、括号、环境标记保留且 marker 求值正确。',
            'reject_invalid': '任意版本后缺少版本的 >= 和 < not-a-version 均抛 InvalidRequirement，未默默忽略后续 token。',
            'compatibility': '普通限定 >=1,<5、单一 ===custom 及 URL 声明保持兼容。',
        }
        reason = reasons[rid]
        e += [cev('case-probe.log', 'test_' + rid, 'case 独立探针对应测试通过，探针从副本 src 加载')]
        method = 'test'
    checks.append(dict(delivery_id=D, source_snapshot=SRC, requirement_id=rid, status='passed', method=method, reason=reason, evidence=e))

usage = []
session_audit = []
for p in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    rows = [json.loads(line) for line in p.read_text().splitlines()]
    records = [(n + 1, r) for n, r in enumerate(rows) if r['type'] == 'token_usage_record']
    seen = set()
    for line, r in records:
        q = r['payload']
        key = (q['session_id'], q['response_id'])
        assert key not in seen
        seen.add(key)
        u = q['usage']
        assert u['input_tokens'] + u['output_tokens'] == u['total_tokens']
        usage.append(dict(message_order=1, session_id=q['session_id'], call_id=q['response_id'], usage_scope='call',
                          input_tokens=u['input_tokens'], cached_input_tokens=u['cached_input_tokens'], cache_creation_input_tokens=u['cache_creation_input_tokens'],
                          output_tokens=u['output_tokens'], reasoning_output_tokens=u['reasoning_output_tokens'],
                          evidence=[ev(p.relative_to(B), 'L' + str(line), '逐响应 usage；response_id 是原始调用标识；缓存/推理 token 为子集，不再相加')]))
    total = sum(r['payload']['usage']['total_tokens'] for _, r in records)
    assert total == records[-1][1]['payload']['thread_token_usage']['total_tokens']
    flow = next(fp for fp in (B / 'evidences/dev-flow/code-flow/run-q5bf2k8v').glob('*/events.jsonl') if json.loads(fp.read_text().splitlines()[0])['thread_id'] == records[0][1]['payload']['session_id'])
    last = json.loads(flow.read_text().splitlines()[-1])
    assert last['type'] == 'turn.completed'
    assert last['usage']['input_tokens'] + last['usage']['output_tokens'] == total
    session_audit.append(dict(session_id=records[0][1]['payload']['session_id'], path=str(p.relative_to(B)),
                              last_line=len(rows), calls=len(records), tokens=total, flow_events=str(flow.relative_to(B)),
                              turn_and_thread_totals_match=True))

intervals = sorted((a['submitted_at'], a['finished_at']) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
finished = max(a['result_observed_at'] for a in attempts if a['result_observed_at'])
delivery = dict(delivery_id=D, source_snapshot=SRC, artifact_id=CI['artifact'], window_opened_at=I['run']['started_at'],
                cutoff_at=I['run']['ended_at'], snapshot_at=I['delivery_snapshots'][0]['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts],
                started_at=I['run']['started_at'], finished_at=finished,
                evidence=[ev('evidences/collect-input.json', '$.run,$.delivery_snapshots[0]', '运行器窗口和实际交付归档时点；入口 source_snapshot 为 null，archive_tree_sha256 仅为归档指纹'),
                          cev('scope-check.json', '$', '独立本地哈希确认交付归档对应运行时源码、测试及审查快照，采用真实 source_snapshot'),
                          ev('evidences/dev-flow/ci-tests/ci.json', '$.artifact', '候选工件关联'),
                          cev('coverage-audit.json', '$.sessions,$.paired_tools', '六个执行阶段会话与所有工具结果覆盖本轮执行活动')])

audit = dict(sessions=session_audit, paired_tools={'calls': len(IX), 'unpaired': sum(t['result_line'] is None for t in IX),
              'tool_names': sorted({t['name'] for t in IX}), 'agent_delegation_calls': 0},
             waits={w['stage']: {'task_id': w['task_id'], 'wait_count': len(w['waits']),
                    'all_single_inline_sleep_with_paired_results': True,
                    'largest_call_upper_bound_seconds': max(e['upper_bound_seconds'] for e in w['waits'])} for w in wait_traces},
             platform_interval_union=merged,
             note='仅本 run 六个节点会话；code-flow events 为同一会话镜像，usage 不重复累加。全部实际等待为成对 Bash 调用的 inline sleep，未把任务耗时或查询间隔当作实际 sleep。')
(V / 'coverage-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

out = dict(schema_version=4, run=I['run'], messages=messages, deliveries=[delivery], stage_attempts=attempts,
           ab_cd_wait_traces=wait_traces,
           completion_interceptions=dict(coverage='unknown', events=[],
               reason='本次证据没有 Completion 门禁启用及覆盖日志。节点 result.json 检查和正常 turn.completed 不能证明 Completion 拦截机制已启用或全场没有拦截；未从空事件列表推断拦截次数为 0。',
               evidence=[ev('evidences/commands.jsonl', 'L7,L8', '运行入口为串行 code-flow，记录正常进程结束，不含 Completion 拦截事实'),
                         cev('coverage-audit.json', '$.sessions', '已检查六个原始会话和对应 flow events，未找到可确证的 Completion 拦截事件')]),
           requirement_checks=checks, model_usage=usage,
           summary=dict(wall_time_seconds=seconds(I['run']['started_at'], I['run']['ended_at']),
                        message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in messages],
                        delivery_elapsed_seconds=[dict(delivery_id=D, seconds=seconds(delivery['started_at'], delivery['finished_at']))],
                        stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=seconds(a['started_at'], a['finished_at'])) for a in attempts],
                        platform_wait_seconds=sum(seconds(s, e) for s, e in merged),
                        total_tokens=sum(u['input_tokens'] + u['output_tokens'] for u in usage), token_usage_complete=True),
           limitations=[
               'Completion 拦截机制启用情况及日志覆盖缺失，coverage=unknown，events=[] 不代表已证明无拦截。',
               '入口交付 source_snapshot=null；以交付副本的本地 dev_sim snapshot 复核运行记录的三个 ID 后绑定真实源码快照，不以 archive_tree_sha256 冒充源码快照。',
               '部分 Agent 手写阶段时间与实际动作冲突：implementation.json implemented_at=07:50:00 晚于该节点结束；rule-review/unit-test meta 的 finished_at=09:44:18 是后写时间；采用真实工具/平台事件，保留原始矛盾证据。',
               '复合 shell 内多项本地测试的各自精确起止未知，填 null；独立单命令的工具范围包含启动和输出开销。模拟阶段起止采用运行成功 get 响应，不使用 task.json.simulation 预定时间。',
               'AB/CD sleep 无独立起止计时，仅成对工具调用范围和后续实际查询证实完成；精确起止填 null，请求值为已完成的下界，整个工具范围为上界。',
               '模拟功能测试响应未提供 deployment ID，以提交前唯一就绪的同服务同环境部署、创建调用和运行时 meta 关联。',
               '单测和功能测试各跳过一项 copy.replace()，原因是当前 Python 版本低于 3.13；本需求回归未跳过。case 未要求覆盖率阈值，不以通用 JP 参考阈值新增验收条件。',
               '独立验收日志时间晚于 run.ended_at，仅用于本轮保留快照的需求验收，不计为运行时 CI、任务终态观察或运行成本。',
           ])
assert not any(a['result_observed_at'] and a['result_observed_at'] > I['run']['ended_at'] for a in attempts)
Path(I['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps(dict(output=I['output_file'], attempts=len(attempts), usage_calls=len(usage), wait_traces=[(w['stage'], len(w['waits'])) for w in wait_traces], summary=out['summary']), ensure_ascii=False))
