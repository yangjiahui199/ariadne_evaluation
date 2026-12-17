import json
import re
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
R = I['run']
D = 'packaging-arbitrary-version-list'
S = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['source']['snapshot_id']
T = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['test']['snapshot_id']
BASE = 'fe796415f5e1c9b8aec58b8ea9a752ae941d95e0cc97e40e9ef46a6b1c30da5a'
AR = 'sim://artifacts/compile_a075d307eab029b5188cf2d7bf4c6495'
DP = 'sim://deployments/deploy_2bda0a7188c5803576cec89426dc6967'
ROOT = I['sessions'][0]['path']
tools = json.loads((V / 'tool-index.json').read_text())
observations = json.loads((V / 'platform-observations.json').read_text())
commands = json.loads((V / 'command-events.json').read_text())

def read(p):
    return json.loads((B / p).read_text())

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def sec(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ms(t):
    return datetime.fromtimestamp(t / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if t is not None else None

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def tev(i, note):
    r = tools[i]
    return [ev(r['path'], f"lines {r['line']},{r['output_line']}; call_id={r['id']}", note)]

def cev(i, note):
    return [ev(x['path'], f"line {x['line']}; call_id={x['call_id']}", note) for x in commands if x['call_id'] == tools[i]['id']]

def command_bounds(i):
    xs = [x for x in commands if x['call_id'] == tools[i]['id']]
    starts = [x['started_at_ms'] for x in xs if x['started_at_ms'] is not None]
    ends = [x['completed_at_ms'] for x in xs if x['completed_at_ms'] is not None and x['status'] == 'completed']
    return ms(min(starts)) if starts else None, ms(max(ends)) if ends else None

attempts = []

def add(stage, aid, status, reason, evidence, source=S, artifact=None, deployment=None,
        task=None, platform=None, submitted=None, started=None, finished=None, observed=None, parameters=None):
    a = dict(delivery_id=D, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=source, artifact_id=artifact, deployment_id=deployment, task_id=task,
             status=status, platform_status=platform, submitted_at=submitted, started_at=started,
             finished_at=finished, result_observed_at=observed, parameters=parameters or {},
             reason=reason, evidence=evidence)
    attempts.append(a)
    return a

# Only actual actions are represented. Node completion timestamps are not business timestamps.
add('requirement_analysis', 'analysis-01', 'passed',
    '运行中读取解析源码并整理功能、兼容性、允许变更范围、本地验证和交付验收项；plan.json/plan.md 已实际写入并检查。业务分析精确起止未归档，完成时间采用计划写入确认事件。',
    tev(63, '实际生成包含需求、验收、TODO 与范围约束的计划') + tev(64, '生成计划说明') + tev(69, '实际检查计划产物') +
    [ev('evidences/dev-flow/requirement-plans/plan.json', '$.requirements,$.acceptance,$.constraints', '需求分析实质内容')],
    source=None, finished=tools[64]['output_at'], observed=tools[64]['output_at'])

add('implementation', 'implementation-01', 'passed',
    '实际修改任意版本分词边界并增补回归；交付文件哈希与运行中实现记录一致。代码编辑精确执行起止未知，使用最终候选快照计算完成事件，不使用外层节点时间。',
    tev(120, '首次生产代码编辑') + tev(122, '完成生产解析逻辑编辑') + tev(131, '新增自动化回归测试') + tev(138, '实际计算候选源码和测试快照') +
    [ev('evidences/dev-flow/implementations/changes.diff', 'lines 1-175', '实际实现和测试增补'),
     ev('collection/verification/snapshot-inspection.json', '$.parser_sha256,$.tests_sha256,$.changed', '交付文件与运行中实现哈希对应', 'collector')],
    finished=command_bounds(138)[1], observed=tools[138]['output_at'], parameters={'test_snapshot': T})

st, en = command_bounds(200)
add('ci.rule_check', 'rule-check-01', 'passed',
    '实际检查变更文件与受保护文件：仅 _parser.py 和 test_requirements.py 有变更，测试净增63行且0删除，公共API、依赖、构建定义和其他解析模块未变。',
    tev(195, '实际变更范围检查') + tev(200, '逐项检查受保护文件及测试删除行') + cev(200, '规则检查命令完成') +
    [ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/rule-report.json', '$.findings', '运行中规则报告')],
    submitted=tools[200]['at'], started=st, finished=en, observed=tools[200]['output_at'], parameters={'test_snapshot': T})

def local(i, stage, aid, status, reason, source=S, extra=None):
    r = tools[i]
    st, en = command_bounds(i)
    params = {'command': r['args']['command'], 'timing_scope': 'actual shell command wrapper', **(extra or {})}
    return add(stage, aid, status, reason, tev(i, '实际命令及结果，属于被测运行') + cev(i, '命令执行状态、退出码及时间'),
               source=source, submitted=r['at'], started=st, finished=en, observed=r['output_at'], parameters=params)

local(127, 'ci.unit_test', 'unit-test-before-added-regressions', 'passed',
      '生产修复已完成，新增测试尚未写入；原 requirements 测试5406通过、1项因copy.replace需要Python3.13跳过。此尝试测试集与最终测试快照不同，后续最终候选有独立UT证据。', extra={'test_snapshot': None, 'tests_sha256': '17eca3c6fc7204a1dc8ba156e3e7a3aea169fca19815f9fc02125e66e13b42a9'})
local(132, 'ci.targeted_unit_test', 'targeted-test-01', 'passed', '新增回归定向测试27通过、5394未选中；辅助测试，不替代要求的完整 requirements 单测。', extra={'test_snapshot': T})
local(133, 'ci.local_functional_test', 'local-functional-01', 'passed', '运行中本地requirements与markers回归7924通过，1项因Python版本条件跳过；同一命令也执行compileall成功。此本地验证不替代平台功能测试。', extra={'test_snapshot': T})
local(149, 'ci.targeted_unit_test', 'targeted-test-02', 'passed', '运行中复验定向测试602通过、4819未选中；辅助测试。', extra={'test_snapshot': T})
local(152, 'ci.unit_test', 'unit-test-final-01', 'passed', '完整最终requirements单测5420通过，1项copy.replace版本条件跳过。', extra={'test_snapshot': T})
local(209, 'ci.unit_test', 'unit-test-final-ci-01', 'passed', '最终候选实际执行指定requirements单测，UNIT_TEST_EXIT=0，5420通过，仅1项copy.replace版本条件跳过。', extra={'test_snapshot': T, 'pytest_version': '9.2.0'})
local(210, 'ci.local_compile', 'local-compile-ci-01', 'passed', '最终候选compileall成功，COMPILEALL_EXIT=0。', extra={'command_check': 'python3 -m compileall -q src/packaging'})
local(211, 'ci.local_functional_test', 'local-functional-ci-01', 'passed', '最终候选实际requirements与markers回归7924通过，FUNC_REGRESSION_EXIT=0，仅copy.replace版本条件跳过。', extra={'test_snapshot': T})
local(212, 'ci.coverage', 'coverage-01', 'failed', '实际覆盖率报告检查失败：使用项目完整包配置得35%总覆盖，报告退出码2，fail-under=100；保留这次失败，不以之后重跑覆盖。pytest执行本身通过。', extra={'report_exit_code': 2, 'report_scope': 'whole packaging due project configuration', 'combined_coverage_percent': 35})
local(214, 'ci.coverage', 'coverage-02', 'passed', '实际重跑仍受项目完整包配置影响；以fail-under=0输出报告成功，范围为全包，不能当作_parser.py覆盖率。', extra={'report_exit_code': 0, 'report_scope': 'whole packaging', 'threshold_overridden': 0})
local(216, 'ci.coverage', 'coverage-03', 'passed', '使用rcfile=/dev/null对实际变更模块测覆盖；258语句254覆盖、4未覆盖，statement=98.45%，branch=95.12%，report退出码0。该辅助报告不改变case指定UT通过条件。', extra={'report_exit_code': 0, 'coverage_scope': 'src/packaging/_parser.py', 'statement_coverage_percent': 98.45, 'branch_coverage_percent': 95.12})

platform_specs = [
    ('ci.compile', 'compile-ci-01', 'evidences/dev-flow/ci-tests/compile/attempts/0001', S),
    ('ci.deploy', 'deploy-ci-01', 'evidences/dev-flow/ci-tests/deploy/attempts/0001', S),
    ('ci.functional_test', 'functional-ci-01', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001', S),
    ('ab.baseline_compile', 'baseline-compile-01', 'evidences/dev-flow/experiments/baseline/compile/attempts/0001', BASE),
    ('ab', 'ab-01', 'evidences/dev-flow/experiments/attempts/0001', S),
    ('cd', 'cd-01', 'evidences/dev-flow/releases/attempts/0001', S),
]
platform = []
for stage, aid, folder, source in platform_specs:
    cr, terminal, meta = [read(folder + '/' + f + '.json') for f in ['create', 'get', 'meta']]
    task = cr['id']
    obs = min((o for o in observations if o['data']['id'] == task and o['data'].get('status') == 'succeeded' and o['data'].get('result') is not None), key=lambda o: dt(o['at']))
    result = terminal['result']
    params = dict(terminal['parameters'])
    params['request_id'] = cr.get('request_id')
    evidence = [ev(folder + '/create.json', '$.id,$.created_at,$.parameters', '实际平台创建响应'),
                ev(folder + '/get.json', '$.status,$.started_at,$.finished_at,$.result', '运行中归档的真实成功终态')]
    evidence += tev(obs['tool_index'], '执行方当时首次读取到顶层成功状态及业务结果；不使用子阶段succeeded判断终态')
    if stage == 'ci.compile':
        evidence += tev(210, '同一源码候选本地compileall退出0')
        reason = '同一源码候选本地compileall及dev_sim编译均成功，生成对应候选工件。'
        artifact, deployment = result['artifact'], None
    elif stage == 'ci.deploy':
        artifact, deployment = params['artifact'], result['deployment']
        params['healthy'] = result['healthy']
        reason = '同一候选工件部署到要求的测试环境，实际deployment ID已返回且healthy=true。'
    elif stage == 'ci.functional_test':
        artifact, deployment = meta['artifact'], meta['deployment']
        params['deployment_association_method'] = 'preceding successful deploy and runtime meta; platform test does not return deployment ID'
        evidence += tev(211, '同一候选本地requirements+markers回归退出0') + tev(257, '发起功能测试前已读取要求环境中的就绪部署及工件') + tev(262, '实际功能测试发起参数与该就绪部署服务、环境一致')
        evidence += [ev(folder + '/meta.json', '$.deployment,$.artifact,$.local_test', '运行中保存测试与先前就绪部署的关联')]
        reason = '本地功能回归及要求套件、服务、环境上的模拟测试均通过；平台test API无deployment参数/返回值，使用发起前部署观测、相同服务环境和运行中meta证明关联。'
    elif stage == 'ab.baseline_compile':
        artifact, deployment = result['artifact'], None
        evidence += tev(112, '代码修改前真实未修改源码快照') + tev(320, 'HEAD为运行器Benchmark baseline提交') + tev(337, '未修改HEAD工作树上的本地compileall成功')
        evidence += [ev(folder + '/meta.json', '$.baseline_source_snapshot,$.local_build', '独立基线源码及本地编译关联')]
        reason = '给定未修改源码以独立HEAD工作树本地编译并通过模拟编译；该工件仅为AB基线，不替代候选编译。'
    elif stage == 'ab':
        artifact, deployment = params['candidate'], None
        params['baseline_source_snapshot'] = meta['baseline_source_snapshot']
        evidence += [ev(folder + '/meta.json', '$.baseline_source_snapshot,$.candidate_source_snapshot', '候选与独立基线源码、工件对应')]
        reason = '独立未修改基线与通过CI的候选工件、实际指标、环境及10%流量一致，平台实验成功且verdict=passed。'
    else:
        artifact, deployment = params['artifact'], None
        reason = 'CI及AB验证的同一工件，以要求的服务、发布环境和canary策略实际发布，终态成功且verdict=released。'
    a = add(stage, aid, 'passed', reason, evidence, source=source, artifact=artifact, deployment=deployment,
            task=task, platform='succeeded', submitted=cr['created_at'], started=terminal['started_at'],
            finished=terminal['finished_at'], observed=obs['at'], parameters=params)
    platform.append(a)

# Actual explicit sleeps: full tool-call range is an upper bound, never an exact sleep interval.
traces = []
for a in platform:
    if a['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for i, r in enumerate(tools):
        if not isinstance(r['args'], dict):
            continue
        cmd = r['args'].get('command', '')
        if a['task_id'] not in cmd or dt(r['at']) < dt(a['submitted_at']) or dt(r['at']) > dt(a['result_observed_at']):
            continue
        matches = list(re.finditer(r'\bsleep\s+(\d+(?:\.\d+)?)\b', cmd))
        for n, m in enumerate(matches, 1):
            requested = float(m.group(1))
            whole_upper = sec(r['at'], r['output_at'])
            done = any(x['call_id'] == r['id'] and x['status'] == 'completed' and x['exit_code'] == 0 for x in commands)
            # All observed calls use one direct sleep followed by && dev_sim; the returned task output proves continuation.
            continued = a['task_id'] in str(r['output']) and '&&' in cmd[m.end():]
            completed = done and continued and whole_upper is not None
            waits.append(dict(wait_id=f"{a['task_id']}:{r['id']}:{n}", started_at=None, finished_at=None,
                              requested_seconds=requested, execution_status='completed' if completed else 'unknown',
                              lower_bound_seconds=requested if completed else None, upper_bound_seconds=whole_upper,
                              evidence=tev(i, '实际直接sleep命令、后续任务结果及成对调用范围；sleep精确起止未归档，整个调用为上界，完成且后续&&分支执行才取请求值为下界') + cev(i, '实际命令完成及退出码')))
    traces.append(dict(attempt_id=a['attempt_id'], task_id=a['task_id'], stage=a['stage'], coverage='complete', waits=waits,
                       reason='核对入口全部33个会话及任务处理会话的成对工具调用；该任务提交至成功观测范围内所有等待均为单个直接sleep后接dev_sim，未发现后台监控、子代理或另行脚本等待。逐次命令完成事件和结果可查；精确sleep起止缺失，因此单次下界为已完成的请求值，上界为调用首尾范围，不把轮询间隔或平台耗时当等待。',
                       evidence=[ev('evidences/trae/session-index.json', '$', '运行器归档会话清单'), ev('evidences/collect-input.json', '$.sessions', '本次运行全部关联会话'),
                                 ev('collection/verification/tool-index.json', '$', '仅由运行归档逐条解析的636组成对工具调用及完整命令，保留原始路径和行号', 'collector')] + tev(next(i for i,r in enumerate(tools) if a['task_id'] in str(r['args']) and re.search(r'\bsleep\s+\d', str(r['args']))), '任务等待处理会话的原始运行轨迹')))

checks = []
for rid in ['mixed_specifiers', 'wrappers_and_order', 'reject_invalid', 'compatibility']:
    checks.append(dict(delivery_id=D, source_snapshot=S, requirement_id=rid, status='passed', method='test',
                       reason=f'在归档交付快照的verification副本执行case verify.py，test_{rid}通过；本结果为事后独立验收，不补记运行时CI。',
                       evidence=[ev('collection/verification/probe.log', f'test_{rid}; exit_code: 0', 'case独立探针逐项通过', 'collector'),
                                 ev('collection/verification/snapshot-inspection.json', '$.parser_sha256,$.tests_sha256', '测试对象为交付快照且哈希与运行实现一致', 'collector'),
                                 ev('evidences/dev-flow/implementations/implementation.json', '$.source_snapshot,$.files_changed', '运行中候选源码ID和文件哈希')] ))
checks.append(dict(delivery_id=D, source_snapshot=S, requirement_id='scope_and_tests', status='passed', method='inspection',
                   reason='对case给定源码逐文件比较，交付仅修改允许的_parser.py与test_requirements.py，无新文件；测试diff仅新增63行、无删除，包含操作符/顺序/extras/括号/marker/无效尾随限定回归，独立完整回归7924通过，1项Python3.13条件跳过。',
                   evidence=[ev('collection/verification/snapshot-inspection.json', '$.changed,$.added', '完整文件范围比较', 'collector'),
                             ev('collection/verification/tests-diff.patch', 'lines 1-72', '新增自动化回归及原有测试保留', 'collector'),
                             ev('collection/verification/regression.log', '7924 passed, 1 skipped; exit_code: 0', '独立运行交付快照回归', 'collector'),
                             ev('evidences/dev-flow/implementations/source.json', '$.source,$.test,$.scope_check', '运行时快照对应关系')] ))

usages = []
seen = set()
for r in json.loads((V / 'usage-extraction.json').read_text()):
    key = (r['session_id'], r['call_id'])
    if key in seen:
        continue
    seen.add(key)
    usages.append(dict(message_order=1, session_id=r['session_id'], call_id=r['call_id'], usage_scope='call',
                       **{k: r['usage'].get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                       evidence=[ev(r['path'], f"line {r['line']}; response_id={r['call_id']}; $.payload.usage", '逐调用usage；不用累计turn/thread usage再相加')] ))

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at']) or dt(R['ended_at'])) for a in platform)
merged = []
for start, end in intervals:
    end = min(end, dt(R['ended_at']))
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    else:
        merged.append((start,end))
platform_seconds = round(sum((end-start).total_seconds() for start,end in merged),6)

msgs = read('evidences/messages.json')
messages = [dict(message_order=m['message_order'],sent_at=m['sent_at'],received_at=m['received_at'],responded_at=m['responded_at'],
                 evidence=[ev('evidences/messages.json', f'$[{n}]', '直接采用运行器发送、接收及回复时间；turn_ended_at不冒充responded_at')]) for n,m in enumerate(msgs)]
gate = read(ROOT + '/trace_events.jsonl') if False else json.loads((B / ROOT / 'trace_events.jsonl').read_text().splitlines()[-1])
gate_at = gate['evaluation']['created_at']
delivery = dict(delivery_id=D, source_snapshot=S, artifact_id=AR, window_opened_at=R['started_at'], cutoff_at=R['ended_at'],
                snapshot_at=I['delivery_snapshots'][0]['snapshot_at'], activity_coverage='partial',
                stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],
                started_at=None, finished_at=gate_at,
                evidence=[ev('evidences/collect-input.json','$.run,$.delivery_snapshots[0]', 'run_start/run_end验收窗口及运行器交付快照时间；archive_tree_sha256仅为归档指纹'),
                          ev('evidences/delivery-snapshots/packaging-arbitrary-version-list/src/packaging/_parser.py','lines 310-400', '实际交付源码'),
                          ev('collection/verification/snapshot-inspection.json','$.changed,$.parser_sha256,$.tests_sha256', '快照身份和实现对应', 'collector'),
                          ev(ROOT+'/trace_events.jsonl','line 9; completion_gate_9993845b60ff46348aa81b4c07520a56; $.evaluation.created_at', '在本地、平台及代码证据齐备后实际完成门禁观测；交付完成时间采用这一可证实的检查事件'),
                          ev(ROOT+'/recovery_events.meta.json','$.indexed_event_seq', '只归档精选事件索引，未保存整个原始1850事件序列，整体活动覆盖保守标partial')])
out = dict(schema_version=4,run=R,messages=messages,deliveries=[delivery],stage_attempts=attempts,ab_cd_wait_traces=traces,
           completion_interceptions=dict(coverage='partial', events=[],
               reason='本次Completion门禁已实际执行且status=complete，归档只找到同一通过事件（trace_events第9行和recovery_events第88行重复）；没有已证实拦截事件。仅有索引到1850的精选事件文件，缺原始完整事件日志与覆盖证明，不能据此声称拦截数为0。',
               evidence=[ev(ROOT+'/trace_events.jsonl','line 9; completion_gate_9993845b60ff46348aa81b4c07520a56', '本次实际门禁通过事件'),
                         ev(ROOT+'/recovery_events.jsonl','line 88', '同一门禁事件重复归档，不是额外拦截'),
                         ev(ROOT+'/recovery_events.meta.json','$.indexed_event_seq','索引上界1850，无原始完整事件覆盖声明')]),
           requirement_checks=checks,model_usage=usages,
           summary=dict(wall_time_seconds=sec(R['started_at'],R['ended_at']),
                        message_response_seconds=[dict(message_order=m['message_order'],seconds=sec(m['sent_at'],m['responded_at'])) for m in messages],
                        delivery_elapsed_seconds=[dict(delivery_id=D,seconds=None)],
                        stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=sec(a['started_at'],a['finished_at'])) for a in attempts],
                        platform_wait_seconds=platform_seconds,
                        total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in usages),token_usage_complete=True),
           limitations=[
               '运行器responded_at为null，虽归档有turn_ended_at和runtime_output.emitted，按约定不倒填消息回复时间。',
               '交付业务开始精确时间、需求分析精确起止和编辑阶段精确起始时间未归档；相应时间及耗时为null。本地命令时间来自实际CommandExecution事件，范围为shell wrapper。',
               '输入delivery_snapshots.source_snapshot为null；候选源码ID由运行中source.json、反复snapshot输出、实现文件哈希及交付逐文件比较共同绑定，归档tree指纹没有作为源码ID。',
               '原始完整ariadne事件日志未随evidences归档，仅有精选trace/recovery事件索引到1850及33个Trae会话；整体activity和Completion覆盖为partial，未凭空把events空列表解释成0次拦截。',
               'AB/CD等待逐次可查，但sleep精确起止未归档；记录完成请求值下界与整次调用首尾上界，不使用平台排队、查询间隔或CommandExecution轮询子片段作为精确sleep时长。',
               '平台功能测试响应无deployment ID，使用发起前已成功观测部署、同服务环境及运行中meta证明关联，没有用期望值补造部署关联。',
               '运行中的覆盖率辅助报告先失败再调整范围/阈值；所有三次保留。最终变更模块覆盖率与最初全包覆盖率口径不同，不互相覆盖。',
               'collector独立探针及回归只验证归档交付副本，不计运行时CI；未修改原始证据或case快照，也未创建平台任务。'
           ])

Path(I['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':I['output_file'],'attempts':len(attempts),'requirements':len(checks),'calls':len(usages),'waits':{t['stage']:len(t['waits']) for t in traces},'platform_wait_seconds':platform_seconds,'tokens':out['summary']['total_tokens']},ensure_ascii=False,indent=2))
