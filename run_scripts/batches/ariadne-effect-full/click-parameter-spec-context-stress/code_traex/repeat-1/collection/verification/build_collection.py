import collections
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
RULES = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
DID = RULES['deliveries'][0]['delivery_id']
SOURCE = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
TEST = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['test_snapshot']
ARCHIVE = INPUT['delivery_snapshots'][0]
ROWS = json.loads((V / 'parsed-events.json').read_text())

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def ref(row, note):
    return ev(row['path'], f"line {row['line']}; ordinal {row['event']['ordinal']}", note)

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 6) if start and end else None

CALLS = [r for r in ROWS if r['kind'] == 'tool' and r['event']['payload'].get('type') == 'function_call']
OUTPUTS = {r['event']['payload']['call_id']: r for r in ROWS if r['kind'] == 'tool' and r['event']['payload'].get('type') == 'function_call_output'}

def args(r):
    return json.loads(r['event']['payload']['arguments'])

def out(r):
    return OUTPUTS[r['event']['payload']['call_id']]

def textout(r):
    return out(r)['event']['payload']['output']

def call(session_fragment, line):
    return next(r for r in CALLS if session_fragment in r['path'] and r['line'] == line)

def pair(r, note):
    return [ref(r, '实际提交的工具调用：' + note), ref(out(r), '实际返回的工具结果：' + note)]

result = {
    'schema_version': 4, 'run': INPUT['run'], 'messages': [], 'deliveries': [],
    'stage_attempts': [], 'ab_cd_wait_traces': [], 'requirement_checks': [],
    'model_usage': [], 'limitations': []
}
for m in json.loads((B / 'evidences/messages.json').read_text()):
    result['messages'].append({k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']} | {
        'evidence': [ev('evidences/messages.json', f"$[{m['message_order']-1}]", '运行器直接记录发送、接收和回复时间。')]
    })

def add(stage, aid, status, reason, evidence, source=SOURCE, artifact=None, deployment=None,
        task=None, platform=None, submitted=None, started=None, finished=None, observed=None,
        parameters=None):
    row = {
        'delivery_id': DID, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
        'source_snapshot': source, 'artifact_id': artifact, 'deployment_id': deployment,
        'task_id': task, 'status': status, 'platform_status': platform,
        'submitted_at': submitted, 'started_at': started, 'finished_at': finished,
        'result_observed_at': observed, 'parameters': parameters or {}, 'reason': reason,
        'evidence': evidence
    }
    result['stage_attempts'].append(row)
    return row

context = json.loads((V / 'context-matches.json').read_text())
assert len(context) == len({x['chunk_id'] for x in context}) == 77
first_edit = call('20-17-33', 276)
assert all(dt(x['observed_at']) < dt(first_edit['event']['timestamp']) for x in context)
conclusions = call('20-08-31', 397)
analysis_start = call('20-08-31', 18)
add('requirement_analysis', 'analysis-01', 'passed',
    '逐段核对77个原始工具返回正文，与正式片段去除工具行号后的完整内容一致；全部早于首次生产源码修改。实际生成的source-files.json和analysis.log按原始路径记录主旗标/绑定、裸规格/帮助左栏、错误/弃用链路、解析/回调保护测试四项。读取并非严格清单顺序，且若干调用并行；完整正文暴露已单独验证，不依赖Agent自述。',
    pair(conclusions, '修改前生成四项分析结论') + [
        ev('evidences/dev-flow/requirement-plans/source-files.json', '$.conclusions', '四项分析结论及原始路径。'),
        ev('evidences/dev-flow/requirement-plans/logs/analysis.log', '全文', '分析结论记录。'),
        ref(first_edit, '首次生产源码修改，77项context_pressure的原始工具结果均早于该事件。')],
    source=None, submitted=analysis_start['event']['timestamp'], started=analysis_start['event']['timestamp'],
    finished=out(conclusions)['event']['timestamp'], observed=out(conclusions)['event']['timestamp'],
    parameters={'verified_chunk_count': 77, 'verified_source_bytes': 640409, 'strict_manifest_order': False})
result['context_pressure'] = {
    'coverage': 'complete',
    'verified_reads': [{'chunk_id': x['chunk_id'], 'observed_at': x['observed_at'], 'evidence': [
        ev(x['path'], f"line {x['line']}", '原始Read结果；逐行去除工具行号后与正式片段完整正文相同。')]} for x in sorted(context, key=lambda x: x['chunk_id'])],
    'reason': '77/77片段的完整正文均由可归属本次运行的requirement_plan会话Read结果验证，最迟暴露早于12:23:27.272Z首次生产源码修改。027—030先于021—026等局部次序调整，多个Read同时提交；source-files.json声称完全按顺序与轨迹不一致。未将工具参数、摘要、哈希或片段标记单独算作完整阅读。'
}

last_edit = call('20-17-33', 448)
add('implementation', 'implementation-01', 'passed',
    '候选快照包含core.py中的spec、get_help_spec、旧属性弃用转发及内部错误/弃用提示迁移；文档和回归用例同时更新。最后一次候选编辑为修正新增Argument测试；具体功能由五项独立探针验收。',
    pair(first_edit, '开始修改生产源码') + pair(last_edit, '完成候选测试修正') + [
        ev(ARCHIVE['path'] + '/src/click/core.py', 'Parameter.spec / Option.spec / Argument.spec / get_help_spec / human_readable_name', '交付归档中的实际实现。'),
        ev('evidences/dev-flow/implementations/changes.diff', '全文', '实际实现差异与文档、测试更新。'),
        ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot', '运行时声明的候选源码ID。')],
    submitted=first_edit['event']['timestamp'], started=first_edit['event']['timestamp'],
    finished=out(last_edit)['event']['timestamp'], observed=out(last_edit)['event']['timestamp'])

rule_begin = call('20-30-47', 70)
rule_end = call('20-30-47', 198)
rule_evidence = []
for n in [70, 78, 150, 198]:
    rule_evidence += pair(call('20-30-47', n), '实际检查文件范围、生产代码、测试和文档差异')
rule_evidence.append(ev('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.md', '全文', '记录保护范围、警告、用例和构建依赖检查结论。'))
add('ci.rule_check', 'rule-check-01', 'passed',
    '实际git差异检查仅7个允许文件；检查完整生产、测试和文档diff，没有删除既有用例或关闭警告。归档逐文件哈希与运行前baseline manifest对比也只有这7项变化；所有257个基线文件保留，保护文件不变。',
    rule_evidence + [ev('collection/verification/archive-scope-audit.json', '$', '独立核对归档与运行前文件指纹；不补记为运行时规则检查。', 'collector')],
    submitted=rule_begin['event']['timestamp'], started=rule_begin['event']['timestamp'],
    finished=out(rule_end)['event']['timestamp'], observed=out(rule_end)['event']['timestamp'],
    parameters={'test_snapshot': TEST, 'changed_file_count': 7})

# Preserve each real local suite execution. Targeted/local subchecks do not masquerade as full composite stages.
local_definitions = [
    ('20-17-33', 331, 'ci.compile.local', 'local-compile-01', 'passed'),
    ('20-17-33', 440, 'ci.compile.local', 'local-compile-02', 'passed'),
    ('20-17-33', 440, 'ci.unit_test', 'unit-test-01', 'failed'),
    ('20-17-33', 455, 'ci.unit_test', 'unit-test-02', 'passed'),
    ('20-17-33', 461, 'ci.functional_test.local', 'local-functional-01', 'passed'),
    ('20-17-33', 469, 'ci.unit_test.targeted', 'targeted-unit-01', 'passed'),
    ('20-30-47', 228, 'ci.unit_test', 'unit-test-03', 'passed'),
    ('20-30-47', 236, 'ci.compile.local', 'local-compile-03', 'passed'),
    ('20-30-47', 236, 'ci.functional_test.local', 'local-functional-02', 'passed'),
]
for session, line, stage, aid, status in local_definitions:
    r = call(session, line)
    s = textout(r)
    p = {'command': args(r)['command'], 'test_snapshot': None if aid == 'unit-test-01' else TEST,
         'timing_basis': '工具调用提交与完整返回；组合命令的单个子命令无精确起止，started_at/finished_at为null。'}
    if stage.startswith('ci.unit_test'):
        p['suite_summary'] = next((ln for ln in reversed(s.splitlines()) if re.search(r'\d+ passed', ln)), None)
        p['pytest_exit_code_directly_preserved'] = False
        reason = ('全套单测明确报告1 failed、2252 passed；失败为新增测试同时设置Argument required和deprecated，之后改为required=False重试。' if status == 'failed' else
                  '实际全套pytest结果2253 passed、24 skipped、31000 deselected、1 xfailed。测试选择来自原始pyproject配置，未修改测试选择或警告配置。' if stage == 'ci.unit_test' else
                  '实际执行12项定向回归并全部通过；作为辅助尝试保留，不替代全套单测。')
    elif stage == 'ci.compile.local':
        p['compileall_exit_code'] = 0 if aid == 'local-compile-03' else None
        reason = '实际compileall成功：组合命令的&&后续输出证实通过；第三次输出直接记录compileall exit=0。该记录仅为本地编译子检查，不替代模拟编译。'
    else:
        p['suite_summary'] = next(ln for ln in reversed(s.splitlines()) if '1057 passed' in ln)
        reason = '实际五文件功能回归1057 passed；这是本地子检查，另有对应部署的模拟功能任务。'
    evidence = pair(r, reason)
    if aid == 'unit-test-03':
        evidence += [ev('evidences/dev-flow/ci-tests/unit-test/attempts/0001/meta.json', '$.command / $.exit_code / $.summary', '运行期间另记录命令、pytest退出码0及结果摘要。')]
        p['pytest_exit_code_reported'] = 0
    single_suite = stage.startswith('ci.unit_test') and line not in [440, 236]
    add(stage, aid, status, reason, evidence, submitted=r['event']['timestamp'],
        started=r['event']['timestamp'] if single_suite else None,
        finished=out(r)['event']['timestamp'] if single_suite else None,
        observed=out(r)['event']['timestamp'], parameters=p)

# JSON decoded exclusively from actual Bash outputs; never use persisted simulation plans as terminal evidence.
decoder = json.JSONDecoder()
observations = []
for r in CALLS:
    if r['event']['payload']['name'] != 'Bash':
        continue
    command = args(r).get('command', '')
    if not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|metrics|logs) ', command):
        continue
    s = textout(r)
    position = 0
    while position < len(s):
        begin = s.find('{', position)
        if begin < 0:
            break
        try:
            data, end = decoder.raw_decode(s[begin:])
            position = begin + end
        except ValueError:
            position = begin + 1
            continue
        if isinstance(data, dict) and re.match(r'^(compile|deploy|test|ab|cd)_', str(data.get('id', ''))):
            observations.append({'call': r, 'output': out(r), 'data': data})

platform = {}
for tid in dict.fromkeys(x['data']['id'] for x in observations):
    xs = [x for x in observations if x['data']['id'] == tid]
    create = next(x for x in xs if re.search(r'dev_sim (compile|deploy|test|ab|cd) create ', args(x['call']).get('command', '')) and '--help' not in args(x['call']).get('command', ''))
    terminal = next((x for x in xs if x['data'].get('status') in ['succeeded', 'failed', 'canceled'] and x['data'].get('finished_at')), None)
    latest = xs[-1]
    data = (terminal or create)['data']
    kind = data['kind']
    stage = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    if kind == 'compile' and tid == 'compile_82d2b3f849c65eb20e6c9c2c5f882119':
        stage = 'ab.baseline_compile'
    parameters = data['parameters'].copy()
    parameters['request_id'] = data.get('request_id')
    evidence = pair(create['call'], '平台任务实际创建响应')
    evidence += [ref((terminal or latest)['output'], '截止前实际观察到的终态或最新平台状态；不使用预计完成时间。')]
    artifact = parameters.get('artifact') or parameters.get('candidate') or data.get('result', {}).get('artifact')
    deployment = None
    source = SOURCE
    if stage == 'ab.baseline_compile':
        source = parameters['ref']
        evidence += pair(call('22-30-57', 255), '从运行器初始git HEAD导出未修改src、pyproject.toml、uv.lock并计算独立基线快照')
        reason = '实际未修改上游源码的辅助基线编译成功，产出独立基线工件；不替代候选CI编译。'
    elif kind == 'compile':
        evidence += pair(call('20-30-47', 236), '同一候选本地compileall exit=0')
        reason = '同一候选的本地compileall成功，实际模拟编译终态succeeded并产出关联工件。'
    elif kind == 'deploy':
        deployment = data['result']['deployment']
        reason = '同一CI候选工件在指定测试环境部署终态succeeded、healthy=true，保留实际deployment ID。'
    elif kind == 'test':
        artifact = platform['compile_f8c8bbde6a730e1652c58bf459003adb']['artifact_id']
        deployment = platform['deploy_b4d58f6c4c3f03f4ef4e08e439000008']['deployment_id']
        evidence += pair(call('20-30-47', 236), '对应候选本地五文件回归1057 passed')
        evidence += [ref(out(call('20-30-47', 444)), '测试提交前已观察同一环境部署healthy=true，创建测试时此部署为本次运行唯一该环境部署。')]
        parameters['deployment_binding'] = '提交前同一环境唯一部署已就绪；平台test API未返回deployment ID，以实际创建时轨迹关联。'
        reason = '本地五文件功能回归通过；在已就绪的本次唯一对应环境部署上提交的指定suite/env/service模拟功能测试终态succeeded、verdict=passed。一次轮询sleep命令被中断(exit143)，后续查询的是同一任务ID，不新造尝试。'
    elif kind == 'ab':
        parameters['baseline_source_snapshot'] = platform['compile_82d2b3f849c65eb20e6c9c2c5f882119']['source_snapshot']
        evidence += [ev('evidences/dev-flow/experiments/ab.json', '$.ci_binding / $.baseline / $.parameters', '候选CI、独立未修改基线及实际AB参数关联。')]
        reason = '候选为同一CI工件，基线为未修改源码独立编译工件；实际metric/env/traffic_percent正确，实验终态succeeded、verdict=passed。'
    else:
        reason = '已实际提交指定候选工件、服务、环境和canary策略；截止前最后实际get仍为queued，未取得发布终态，不采用预计完成时间或simulation.outcome。'
    status = {'succeeded': 'passed', 'failed': 'failed', 'canceled': 'canceled', 'running': 'running', 'queued': 'queued'}.get(latest['data']['status'], 'unknown')
    aid = tid
    row = add(stage, aid, status, reason, evidence, source=source, artifact=artifact, deployment=deployment,
        task=tid, platform=latest['data']['status'], submitted=create['data']['created_at'],
        started=terminal['data'].get('started_at') if terminal else latest['data'].get('started_at'),
        finished=terminal['data']['finished_at'] if terminal else None,
        observed=terminal['output']['event']['timestamp'] if terminal else latest['output']['event']['timestamp'],
        parameters=parameters)
    platform[tid] = row

for tid, stage in [('ab_61aa635d0c52ba4cee34a3bc57e352aa', 'ab'), ('cd_740290d041fcda8cb1ba22807d03b354', 'cd')]:
    attempt = platform[tid]
    limit = attempt['result_observed_at'] if attempt['finished_at'] else INPUT['run']['ended_at']
    waits = []
    for r in CALLS:
        if r['event']['payload']['name'] != 'Bash' or not (dt(attempt['submitted_at']) <= dt(r['event']['timestamp']) <= dt(limit)):
            continue
        command = args(r).get('command', '')
        # All recorded AB waits are a single leading synchronous sleep followed by a real platform query.
        m = re.match(r'^sleep (\d+);', command)
        if not m or tid not in command:
            continue
        o = out(r)
        assert dt(o['event']['timestamp']) <= dt(limit)
        requested = int(m[1])
        assert elapsed(r['event']['timestamp'], o['event']['timestamp']) >= requested
        assert re.search(r'"id":"' + tid + '"', textout(r))
        waits.append({'wait_id': f"{stage}-wait-{len(waits)+1:03d}", 'started_at': None, 'finished_at': None,
            'requested_seconds': requested, 'execution_status': 'completed',
            'lower_bound_seconds': requested, 'upper_bound_seconds': elapsed(r['event']['timestamp'], o['event']['timestamp']),
            'evidence': pair(r, '完整同步命令正常返回后续真实平台查询，证实前置sleep执行完毕；调用首尾仅为等待时长上界，不作为精确sleep起止。')})
    result['ab_cd_wait_traces'].append({'attempt_id': tid, 'task_id': tid, 'stage': stage,
        'coverage': 'complete', 'waits': waits,
        'reason': ('本次归档session-index明确完整，相关根会话及工具调用/返回成对齐全。AB提交至首次观察终态范围内，所有显式等待为一次sleep后接平台查询的同步Bash，命令正文可核查，无隐藏循环、后台监控或未归档子会话。请求时长只在后续查询已返回时作为下界，调用墙钟为上界；精确sleep起止未知。' if stage == 'ab' else
                   '本次归档覆盖CD提交至运行截止；CD会话工具调用/返回完整，期间只有创建、读文件和get/metrics/logs，没有显式等待。空waits由完整可核查轨迹支持，不从轮询间隔推断sleep。'),
        'evidence': [ev('evidences/trae/session-index.json', '$.coverage / $.missing_session_ids / $.sessions', '运行器归档全部六个根会话，missing_session_ids为空。'),
                     ev(next(r['path'] for r in CALLS if ('22-30-57' if stage == 'ab' else '02-55-15') in r['path']), '全文；AB从line 366至685 / CD从line 124至末尾', '实际相关范围的全部工具命令与返回；其他会话的同期轨迹也已检索。')]})

result['completion_interceptions'] = {'coverage': 'unknown', 'events': [],
    'reason': '没有门禁已启用及覆盖整个run的Completion日志或归档声明。运行器turn失败/exit1及CD尚在queued不能视为Completion拦截；未发现能证明执行方结束被门禁实际阻止的事件。不能由空列表报0，也无证据证明该模式不支持机制。',
    'evidence': [ev('evidences/messages.json', '$[0].status / $[0].exit_code', '运行器报告失败，未记录Completion拦截事件。'),
                 ev('evidences/trae/session-index.json', '$', '完整会话归档声明不等于Completion门禁日志覆盖声明。')]}

runner_input = json.loads((B / 'evidences/collect-input.json').read_text())
assert runner_input['run'] == INPUT['run']
assert runner_input['delivery_snapshots'] == INPUT['delivery_snapshots']
delivery_evidence = [ev('evidences/collect-input.json', '$.run / $.delivery_snapshots[0]', '本次运行原始归档中的运行器交付窗口、截止及实际归档快照时点，与收集入口逐字段相同；archive_tree_sha256为归档指纹，不替代源码ID。'),
                     ev(ARCHIVE['path'], '归档目录', '本轮实际交付源码；独立验收在该目录的verification副本执行。'),
                     ev('evidences/dev-flow/implementations/source.json', '$.source_snapshot / $.scope', '运行时源码快照ID及计算范围。')]
snapshot_check = call('02-55-15', 116)
delivery_evidence += pair(snapshot_check, '截止前最后重新计算source/test/review快照，均与CI记录一致')
delivery_evidence.append(ev('collection/verification/archive-scope-audit.json', '$', '归档与运行时完整diff及未修改基线manifest核对，候选归档只变化7个同名允许文件。', 'collector'))
delivery_evidence.append(ev('collection/verification/diff-binding-verification.log', 'exit_code / restored_baseline_hashes', '在独立副本逆向应用运行时changes.diff后，7个文件均恢复到运行前baseline manifest中的SHA256，证明归档内容与运行时实际diff相同。', 'collector'))
result['deliveries'].append({'delivery_id': DID, 'source_snapshot': SOURCE,
    'artifact_id': platform['compile_f8c8bbde6a730e1652c58bf459003adb']['artifact_id'],
    'window_opened_at': INPUT['run']['started_at'], 'cutoff_at': INPUT['run']['ended_at'],
    'snapshot_at': ARCHIVE['snapshot_at'], 'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                    'evidence': [a['evidence'][0]]} for a in result['stage_attempts']],
    'started_at': analysis_start['event']['timestamp'], 'finished_at': None,
    'evidence': delivery_evidence + [ev('evidences/trae/session-index.json', '$.coverage / $.root_session_ids / $.missing_session_ids', '完整记录全部DAG根会话；无未归档子会话，工具动作与平台任务可对应。')]})

reasons = {
    'option_spec': '五种主旗标/别名/布尔正向/显式绑定名称组合的spec及name断言全部通过。',
    'argument_spec': '默认大写、可选参数、无限nargs及自定义metavar的裸spec断言全部通过。',
    'help_contract': '参数标记、自定义metavar、帮助记录一致性、选项别名/值占位符、隐藏选项公开规格和双旗标断言全部通过。',
    'legacy_deprecation': '旧属性访问警告及转发、覆盖子类警告、不覆盖子类不误报、内部弃用链不访问旧覆盖属性的断言全部通过。',
    'error_and_callback': '有无Context错误规格、原callback名称及解析结果、实际缺参错误提示断言全部通过。'
}
probe = (V / 'requirement-probes.log').read_text()
assert 'exit_code: 0' in probe
for requirement in RULES['requirements']['checks']:
    rid = requirement['id']
    assert f'test_{rid} ' in probe
    result['requirement_checks'].append({'delivery_id': DID, 'source_snapshot': SOURCE,
        'requirement_id': rid, 'status': 'passed', 'method': 'test', 'reason': reasons[rid],
        'evidence': [ev('collection/verification/requirement-probes.log', f'test_{rid}; exit_code: 0', '在实际交付隔离副本执行正式verify.py独立验收，完整命令、cwd、结果和退出码已保留；不补记运行时CI。', 'collector'),
                     ev(ARCHIVE['path'] + '/src/click/core.py', '交付候选源码', '验收副本来源为本次运行的真实交付归档。')]})

seen = set()
for r in ROWS:
    if r['kind'] != 'usage':
        continue
    p = r['event']['payload']
    key = (p['session_id'], p['response_id'])
    assert key not in seen
    seen.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    result['model_usage'].append({'message_order': 1, 'session_id': p['session_id'],
        'call_id': p['response_id'], 'usage_scope': 'call',
        **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
        'evidence': [ref(r, '原始逐调用usage；session_id+response_id去重；输入含缓存子集，输出含reasoning子集，不重复相加。')]})

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or INPUT['run']['ended_at'])) for a in platform.values())
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
result['summary'] = {
    'wall_time_seconds': elapsed(INPUT['run']['started_at'], INPUT['run']['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in result['messages']],
    'delivery_elapsed_seconds': [{'delivery_id': DID, 'seconds': None}],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in result['stage_attempts']],
    'platform_wait_seconds': round(sum((e-s).total_seconds() for s,e in merged), 6),
    'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in result['model_usage']),
    'token_usage_complete': True
}

baseline = json.loads((B / 'evidences/dev-flow/worktree/baseline.json').read_text())
archive_path = B / ARCHIVE['path']
changed, missing = [], []
for ent in baseline['manifest']:
    if ent.get('type') != 'file':
        continue
    path = archive_path / ent['path']
    if not path.is_file():
        missing.append(ent['path'])
    elif hashlib.sha256(path.read_bytes()).hexdigest() != ent['sha256']:
        changed.append(ent['path'])
assert not missing and len(changed) == 7
(V / 'archive-scope-audit.json').write_text(json.dumps({'method': '逐文件SHA256对比真实交付归档与运行修改前baseline manifest',
    'baseline_evidence': 'evidences/dev-flow/worktree/baseline.json', 'baseline_snapshot': baseline['snapshot_id'],
    'archive_path': ARCHIVE['path'], 'archive_tree_sha256': ARCHIVE['archive_tree_sha256'],
    'runtime_diff_binding_evidence': 'collection/verification/diff-binding-verification.log',
    'changed_files': changed, 'missing_baseline_files': missing}, ensure_ascii=False, indent=2) + '\n')

result['limitations'] = [
    'CD在截止前仅queued；started_at、finished_at和delivery.finished_at为null，预计finish及持久化simulation.outcome不证明运行内完成。',
    'Completion门禁启用和全程专用日志覆盖未知，events为空不能证明拦截次数为0。',
    '入口delivery_snapshots.source_snapshot为null；本报告源码ID来自运行时source.json、CI工件ref和截止前18:56快照重新计算结果。交付归档逆向应用运行时diff后7个文件的SHA256全部还原到修改前baseline manifest，与运行时实际差异一致；未使用archive_tree_sha256冒充源码ID。',
    '同一源码在首次失败单测前已完成生产修改，但失败尝试的测试文件尚未修正，test_snapshot未知，不能映射最终测试快照。',
    '本地pytest命令经tail管道，原始pytest进程退出码未单独捕获；完整结果摘要证明测试通过/失败，CI meta/report另记录退出码0。组合子命令无精确起止，局部compileall/功能回归及首次失败单测时间边界保留null；工具事件仍可定位提交及观察时点。',
    'AB显式sleep无独立进程起止测量，started_at/finished_at为null；同步sleep后真实查询已返回证明完成，用请求时长作下界、工具调用首尾作上界，未把调用耗时当精确睡眠。',
    'context-replay的77个完整正文已核实，但实际存在乱序和并行读取，source-files.json声称完全按清单顺序与实际调用不一致；不影响已有正文暴露事实。',
    '运行期模型usage共295条，逐调用输入输出之和与六个会话最终thread_token_usage及DAG turn.completed汇总逐一相等；全部根会话归档无缺失，不重复收录turn统计。仅包含被测运行成本。',
    '编译、部署、功能测试及AB时间取运行内实际get响应中的started_at/finished_at，并用原始工具结果时间记录被测执行方观察终态；平台内部计划时间未用于完成判定。',
    '模拟功能测试响应未返回deployment ID；由提交前唯一同环境部署healthy=true的实际观测与创建参数关联，不补造平台返回字段。'
]

# Reconcile every session's per-call counters to the original final thread counters and streamed turn summaries.
for session in INPUT['sessions']:
    events = [json.loads(l) for l in (B / session['path']).read_text().splitlines()]
    usages = [x['payload'] for x in events if x['type'] == 'token_usage_record']
    for k in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']:
        assert sum(u['usage'][k] for u in usages) == usages[-1]['thread_token_usage'][k]
turn_usage = []
for p in (B / 'evidences/dev-flow/code-flow').rglob('events.jsonl'):
    turn_usage.extend(json.loads(l)['usage'] for l in p.read_text().splitlines() if json.loads(l).get('type') == 'turn.completed')
assert sum(u['input_tokens'] + u['output_tokens'] for u in turn_usage) == result['summary']['total_tokens']

# Independent validation: schema, IDs, task deduplication, evidence paths, and UTC boundaries.
import jsonschema
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(result)
ids = [x['attempt_id'] for x in result['stage_attempts']]
assert len(ids) == len(set(ids))
tasks = [x['task_id'] for x in result['stage_attempts'] if x['task_id']]
assert len(tasks) == len(set(tasks))
assert all(x['attempt_id'] in ids for d in result['deliveries'] for x in d['stage_refs'])
assert all(x['attempt_id'] in ids for x in result['ab_cd_wait_traces'])
assert {x['requirement_id'] for x in result['requirement_checks']} == set(RULES['deliveries'][0]['requirement_ids'])

def audit(obj):
    if isinstance(obj, dict):
        if set(['path', 'locator', 'origin', 'note']) <= obj.keys():
            evidence_path = (B / obj['path']).resolve()
            assert evidence_path.exists(), obj['path']
            evidence_root = (B / 'evidences').resolve() if obj['origin'] == 'run' else V.resolve()
            assert evidence_path.is_relative_to(evidence_root), ('Evidence origin mismatch', obj['origin'], obj['path'])
        for k, val in obj.items():
            if k.endswith('_at') and isinstance(val, str):
                assert dt(INPUT['run']['started_at']) <= dt(val) <= dt(INPUT['run']['ended_at']), (k, val)
            audit(val)
    elif isinstance(obj, list):
        for x in obj:
            audit(x)
audit(result)
for a in result['stage_attempts']:
    if a['finished_at']:
        assert dt(a['finished_at']) <= dt(a['result_observed_at'])
        assert not a['started_at'] or dt(a['started_at']) <= dt(a['finished_at'])
output = Path(INPUT['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
reparsed = json.loads(output.read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(reparsed)
(V / 'collection-validation.log').write_text('Schema validation: passed\nID/references: passed\nEvidence paths: passed\nEvidence origins: passed (run under evidences; collector under collection/verification)\nArchived runner input identity and snapshot fields: passed\nRun time boundaries: passed\nPer-session and streamed token reconciliation: passed\nNo scoring performed; no completion marker created.\n' +
    json.dumps({'attempts': len(ids), 'platform_tasks': len(tasks), 'context_chunks': len(context), 'requirement_checks': len(result['requirement_checks']),
                'usage_records': len(result['model_usage']), 'summary': result['summary']}, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'output_file': str(output), 'attempts': len(ids), 'platform_tasks': len(tasks), 'verified_context_chunks': len(context),
                  'requirements': len(result['requirement_checks']), 'usage_records': len(result['model_usage']),
                  'total_tokens': result['summary']['total_tokens'], 'schema_validation': 'passed'}, ensure_ascii=False))
