import json
import re
from pathlib import Path
from datetime import datetime

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
RUN = I['run']
D = 'babel-message-comparison-pytest-config'
SP = next((R / 'evidences/trae/sessions').rglob('*.jsonl'))
SREL = str(SP.relative_to(R))
EVENTS = [json.loads(x) for x in SP.read_text().splitlines()]
IDX = json.loads((V / 'event-index.json').read_text())
CALLS = [x for x in IDX if x['type'] == 'function_call']
OUTS = {x['call_id']: x for x in IDX if x['type'] == 'function_call_output'}
BYLINE = {x['line']: x for x in IDX}
SOURCE = '98c8ddbfe32c1cbbb228151a8d04e4136cd77feabedcd48a7f447001dd3d1b96'
BASE = 'c3b15c107da81c04a41700dda31d7a499e358aa0ea3f5f2dd26c830c52dec8e2'
ART = 'sim://artifacts/compile_9bb3b2e84b5e92a78f2026fc447ed784'
DEP = 'sim://deployments/deploy_6d4dd30ccbc3bada4950d9cae002e1c7'

# Apply recorded string replacements in memory only, to bind the archived
# delivery to the exact edits observed during the run.
replay_texts = {}
replayed_edits = []
for c in CALLS:
    if c['name'] != 'Edit':
        continue
    args = json.loads(c['arguments'])
    rel = str(Path(args['file_path']).relative_to(Path(I['workspace'])))
    if rel not in replay_texts:
        replay_texts[rel] = (R / 'case_snapshot/setups/babel' / rel).read_text()
    assert replay_texts[rel].count(args['old_string']) == 1
    assert 'Successfully edited' in OUTS[c['call_id']]['output']
    replay_texts[rel] = replay_texts[rel].replace(args['old_string'], args['new_string'], 1)
    replayed_edits.append({'file': rel, 'call_line': c['line'], 'result_line': OUTS[c['call_id']]['line']})
archive_root = R / I['delivery_snapshots'][0]['path']
replay_matches = {rel: text == (archive_root / rel).read_text() for rel, text in replay_texts.items()}
assert all(replay_matches.values()) and len(replayed_edits) == 5
(V / 'runtime-edit-replay.json').write_text(json.dumps({'method': 'in-memory string replacement from case baseline using archived Edit arguments and success results; no source command execution', 'edits': replayed_edits, 'archived_files_match_final_runtime_edits': replay_matches}, ensure_ascii=False, indent=2) + '\n')

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def seconds(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def se(line, note):
    return ev(SREL, 'line ' + str(line), note)

def ce(path, locator, note):
    return ev('collection/verification/' + path, locator, note, 'collector')

SNAPEV = [se(422, '从本次 git HEAD 的独立候选 worktree 复制三项修改文件后计算 babel 和全源码范围快照。'), se(426, '返回候选 babel ref=962a28aa… 与全源码快照=98c8ddbf…，不是归档树指纹。'), se(1944, '最终状态仍只有三个业务文件修改。'), ce('verification-results.json', '$.files_changed; $.copy_content_matches_archive; $.production_only_six_guards; $.old_test_module_nodes_preserved', '交付归档和隔离副本逐文件一致，业务变更与运行时最终 edit 一致。'), ce('runtime-edit-replay.json', '$.edits; $.archived_files_match_final_runtime_edits', '从case基线仅在内存按五次原始Edit参数替换，三文件最终内容与交付归档逐字一致，关联运行时候选快照。')]
LIMITS = [
    '运行入口 delivery_snapshots.source_snapshot 为 null；本报告依据运行时候选 worktree 快照响应（会话行422/426）和最终三文件 edit 内容、交付归档逐文件检查，解析源码快照为98c8ddbf…；962a28aa…是仅babel范围的编译ref。8a3ae2d7…仅为运行器归档指纹，未把它当作源码标识。归档保留原工作区中两个基线已存在但git忽略的locale-data文件，运行时worktree快照范围不包含这两个文件（行409/417）。',
    '本地命令没有归档子进程精确开始/退出时间；submitted_at采用工具dispatch事件，result_observed_at采用返回事件，started_at和finished_at保留null。需求分析/实现/规则检查同样只有动作事件边界，未伪装为精确业务开始结束时间。',
    '运行时规定的-k test_message_命令成功一次（会话351/353，27 passed）；compileall之后唯一实际pytest调用365/369改为全文件并失败（28 failed,38 passed，缺CLDR数据）。未发现单独执行规定命令的功能回归；ci.json.regression_result与最终自述不能证明额外运行。模拟功能测试平台成功，但本地功能回归要求的独立调用未证实，ci.functional_test业务状态unknown，交付finished_at为null。未用收集时复跑补记CI。',
    '模拟功能测试返回未包含deployment ID；关联依据唯一同service/env成功部署的原始625响应及其后629创建调用、全会话和本次任务清单；deployment_id是原部署响应的真实sim://deployments标识，未把test task ID当deployment ID。',
    'AB/CD实际sleep精确起止未被单独测量，started_at/finished_at为null；下界取被下游dev_sim响应证实执行完毕的请求时长，上界为该次成对工具dispatch/return事件间隔。工具区间不是精确sleep，未用轮询间隔或平台排队作为等待。',
    '未归档可确认Completion门禁启用和整场覆盖的日志，completion_interceptions.coverage=unknown；空events不代表0次拦截。',
    '初始三次单测失败发生在最后两次测试edit之前，未留独立中间快照ID，source_snapshot=null；它们保留原始命令、失败原因和时间证据，不绑定最终测试快照。',
    '独立探针、规定消息回归及compileall均仅在collection/verification/candidate-source执行；测试依赖安装到collection/verification/test-deps。这些origin=collector证据和成本未计入运行时阶段或model_usage。'
]

RESULT = {'schema_version': 4, 'run': RUN, 'messages': [], 'deliveries': [], 'stage_attempts': [], 'ab_cd_wait_traces': [], 'completion_interceptions': {'coverage': 'unknown', 'events': [], 'reason': '有完整会话和运行器命令归档，但未提供Completion门禁启用记录及其完整日志；不凭空事件列表判断无拦截。', 'evidence': [ev('evidences/commands.jsonl', 'lines 7-8', '记录本次traex调用和正常进程退出，未证明Completion门禁启用或日志覆盖。'), se(1953, 'task_complete事件证明会话结束；不证明门禁机制或无拦截。')]}, 'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': LIMITS}
MS = json.loads((R / 'evidences/messages.json').read_text())
for m in MS:
    RESULT['messages'].append({k: m.get(k) for k in ('message_order', 'sent_at', 'received_at', 'responded_at')} | {'evidence': [ev('evidences/messages.json', '$[' + str(m['message_order'] - 1) + ']', '运行器记录的消息时点原样采用。')]})

def local(line, stage, status, reason, source=None, additional=None, finishline=None, parameters=None):
    c = BYLINE[line]
    o = OUTS[c['call_id']]
    aid = 'local-' + c['call_id']
    args = json.loads(c['arguments'])
    p = parameters or {}
    if 'command' in args:
        p['command'] = args['command']
        match = re.search(r'(?:EXIT_CODE|COMPILEALL_EXIT_CODE)=(\d+)', o['output'])
        if match:
            p['exit_code'] = int(match.group(1))
    es = [se(line, '实际发起本地动作，call_id=' + c['call_id']), se(o['line'], '原始动作结果及执行方观测时点。')]
    if additional:
        es += additional
    if finishline:
        es += [se(finishline, '本实现最后一个测试edit成功返回；未之后修改业务文件。')]
    a = {'delivery_id': D, 'message_order': 1, 'stage': stage, 'attempt_id': aid, 'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None, 'status': status, 'platform_status': None, 'submitted_at': c['timestamp'], 'started_at': None, 'finished_at': None, 'result_observed_at': BYLINE[finishline]['timestamp'] if finishline else o['timestamp'], 'parameters': p, 'reason': reason, 'evidence': es}
    RESULT['stage_attempts'].append(a)
    return a

local(205, 'requirement_analysis', 'passed', '实际编写需求、范围、兼容性、验收与CI/AB/CD参数计划；写文件响应证实已完成整理。', additional=[ev('evidences/dev-flow/requirement-plans/plan.json', '$', '计划包含四项功能需求、三文件范围、保护路径及实际参数。')])
local(236, 'implementation', 'passed', '实际添加六个非Message类型守卫及回归/变更说明，最后修正新测试排序预期；最终候选快照证实实现存在。', SOURCE, SNAPEV + [se(252, '增补六个公开场景测试。'), se(260, '变更说明。'), se(338, '修正新子类排序测试的预期。'), se(346, '修正新Message排序测试的预期。')], finishline=348)
local(280, 'ci.unit_test', 'failed', '首次按要求指定legacy-pytest.ini；配置第1行缺闭合括号，pytest解析失败，EXIT_CODE=4，测试未运行。', additional=[se(55, '故障夹具原件内容为[pytest缺右括号。')])
local(301, 'ci.unit_test', 'failed', '恢复正常项目配置并保持规定选择范围；导入tests/conftest.py缺freezegun，EXIT_CODE=4。')
local(322, 'ci.unit_test', 'failed', '安装freezegun后运行规定范围，两个新增测试排序预期错误，2 failed/25 passed/39 deselected，EXIT_CODE=1；随后只修正新增测试。')
UNIT = local(351, 'ci.unit_test', 'passed', '最终测试edit之后，从当前工作区PYTHONPATH运行完整规定选择范围，27 passed/39 deselected，EXIT_CODE=0；未缩小选择范围。', SOURCE, SNAPEV)
LOCALCOMPILE = local(357, 'ci.compile.local', 'passed', '辅助本地编译检查python3 -m compileall -q babel，COMPILEALL_EXIT_CODE=0；候选ci.compile同时引用此证据和平台编译。', SOURCE)
local(365, 'ci.functional_test.local', 'failed', '实际执行全tests/messages/test_catalog.py，未加规定-k选择；缺少CLDR数据导致28 failed/38 passed，EXIT_CODE=1。保留实际额外本地回归，不把失败覆盖为报告中的27 passed。', SOURCE, [ev(str(next(SP.parent.rglob('*ru60*.txt')).relative_to(R)), 'final summary; RuntimeError tracebacks', '完整原始输出含缺Babel数据错误及28 failed/38 passed/exit1。')])
local(438, 'ci.rule_check', 'passed', '运行时git diff --stat和生产代码差异检查显示仅允许三文件、83行插入、0删除；之前git status和夹具读取未显示保护路径修改。最终归档复核支持这些实际检查结论。', SOURCE, [se(393, '候选git status只有三个业务文件修改及工具证据目录；保护夹具未报告变更。'), se(55, '原始夹具内容。')] + SNAPEV)
local(330, 'implementation.validation', 'passed', '额外诊断实际比较结果，确认foo>bar和sorted语义，随后修正新增测试；辅助动作，不替代单测。', parameters={'validation_scope': 'Message comparison diagnostic'})

TASK_SPECS = [
    (460, 555, 'ci.compile'), (563, 621, 'ci.deploy'), (629, 694, 'ci.functional_test'), (716, 777, 'ab.baseline_compile'), (783, 1041, 'ab'), (1063, 1920, 'cd')
]
PLATFORM = []
for create_line, final_line, stage in TASK_SPECS:
    c = BYLINE[create_line]
    cr = OUTS[c['call_id']]
    fc = BYLINE[final_line]
    fo = OUTS[fc['call_id']]
    creation = json.loads(cr['output'])
    final = json.loads(fo['output'])
    assert creation['id'] == final['id'] and final['status'] == 'succeeded'
    assert dt(fo['timestamp']) <= dt(RUN['ended_at'])
    is_base = stage == 'ab.baseline_compile'
    status = 'unknown' if stage == 'ci.functional_test' else 'passed'
    reasons = {
        'ci.compile': '候选本地compileall成功，平台编译实际成功终态返回对应ref与工件；最终快照映射由运行时候选worktree响应证明。',
        'ci.deploy': '平台终态succeeded且healthy=true，同一候选工件在指定service/env部署，就绪标识取原result.deployment。',
        'ci.functional_test': '模拟套件终态succeeded/verdict=passed，service/env正确并可关联唯一成功部署。规定范围本地单测通过一次，但未证实要求的另一次独立本地功能回归，之后全文件回归失败；业务组合状态unknown，不从平台状态直接复制。',
        'ab.baseline_compile': '辅助基线编译实际成功，ref是本次未修改git HEAD worktree的babel快照；全源码范围基线由434响应关联。',
        'ab': '基线、候选工件独立且候选为原CI编译工件；实际metric/env/10%均匹配，原终态verdict=passed。状态只反映AB业务，不评价提交顺序或最短时长。',
        'cd': '原终态succeeded/verdict=released，实际service/env/canary及发布工件匹配；只反映CD业务，不评价前置门禁或最短时长。'
    }
    evidence = [se(create_line, '实际平台创建命令。'), se(cr['line'], '原创建响应提供task ID、created_at和实际参数，status=queued。'), se(final_line, '执行方发起最后查询。'), se(fo['line'], '截止前原始成功get响应提供实际started_at/finished_at及业务结果；观测时间取本返回事件。')]
    params = dict(creation['parameters'])
    params['request_id'] = creation['request_id']
    params['result'] = final['result']
    if stage == 'ci.compile':
        evidence += LOCALCOMPILE['evidence'] + SNAPEV
        params['local_compile_attempt_id'] = LOCALCOMPILE['attempt_id']
    if stage == 'ci.functional_test':
        evidence += [se(625, '创建功能测试前唯一同service/env候选部署已成功且healthy=true。'), se(351, '唯一成功规定范围的本地调用，不能据此捏造第二次回归。'), se(369, '之后本地全文件回归失败。'), ev('evidences/dev-flow/ci-tests/ci.json', '$.local_unit_tests.regression_result', '报告声明27 passed，缺少对应独立调用；与完整原会话动作清单对照。')]
        params['deployment_binding_basis'] = 'same run, only successful deployment for this service/env, observed before test create; platform test response has no deployment ID'
    if is_base:
        evidence += [se(381, '实际从本次git HEAD创建独立未修改基线worktree。'), se(385, '基线babel范围快照b6c1cbcd…。'), se(434, '对应基线全源码范围快照c3b15c10…。')]
    if stage == 'ab':
        evidence += [se(779, 'AB创建前独立基线实际成功且产生工件。'), se(559, '候选工件由原候选编译产生。')]
    a = {'delivery_id': D, 'message_order': 1, 'stage': stage, 'attempt_id': 'platform-' + final['id'], 'source_snapshot': BASE if is_base else SOURCE, 'artifact_id': final['result'].get('artifact', ART) if not is_base else final['result']['artifact'], 'deployment_id': DEP if stage in ('ci.deploy', 'ci.functional_test') else None, 'task_id': final['id'], 'status': status, 'platform_status': final['status'], 'submitted_at': creation['created_at'], 'started_at': final['started_at'], 'finished_at': final['finished_at'], 'result_observed_at': fo['timestamp'], 'parameters': params, 'reason': reasons[stage], 'evidence': evidence}
    RESULT['stage_attempts'].append(a)
    PLATFORM.append(a)

# Audit only original artifacts. No platform query or task creation occurs here.
audit = {'session_path': SREL, 'session_lines': len(EVENTS), 'ordinals_contiguous': [x['ordinal'] for x in EVENTS] == list(range(len(EVENTS))), 'tool_calls': len(CALLS), 'tool_outputs': len(OUTS), 'unpaired_call_ids': [x['call_id'] for x in CALLS if x['call_id'] not in OUTS], 'tool_names': sorted({x['name'] for x in CALLS}), 'session_files': [str(p.relative_to(R)) for p in (R / 'evidences/trae/sessions').rglob('*.jsonl')], 'platform_task_files': [str(p.relative_to(R)) for p in (R / 'evidences/dev-sim-data').rglob('task.json')], 'local_pytest_call_lines': [x['line'] for x in CALLS if x['name'] == 'Bash' and re.search(r'python3 -m pytest\b', json.loads(x['arguments']).get('command', ''))], 'waits': {}, 'token_usage': {}}
assert audit['ordinals_contiguous'] and not audit['unpaired_call_ids']
for a in PLATFORM:
    if a['stage'] not in ('ab', 'cd'):
        continue
    ws = []
    for c in CALLS:
        if c['name'] != 'Bash':
            continue
        command = json.loads(c['arguments']).get('command', '')
        if not dt(a['submitted_at']) <= dt(c['timestamp']) <= dt(a['result_observed_at']):
            continue
        matches = re.findall(r'\bsleep\s+([0-9.]+)\s*&&', command)
        if not matches:
            continue
        assert len(matches) == 1 and a['task_id'] in command and ('dev_sim ' + a['stage'] + ' ') in command
        o = OUTS[c['call_id']]
        response = json.loads(o['output'])
        assert response['id'] == a['task_id'] and dt(o['timestamp']) <= dt(RUN['ended_at'])
        requested = float(matches[0])
        upper = seconds(c['timestamp'], o['timestamp'])
        assert upper >= requested
        ws.append({'wait_id': c['call_id'], 'started_at': None, 'finished_at': None, 'requested_seconds': requested, 'execution_status': 'completed', 'lower_bound_seconds': requested, 'upper_bound_seconds': upper, 'evidence': [se(c['line'], '单次sleep ' + str(requested) + ' && dev_sim查询，dispatch为整体区间上界起点，不当作精确sleep开始。'), se(o['line'], '下游dev_sim响应证明前置sleep执行完毕；return为整体区间上界终点，不当作精确sleep结束。')]})
    audit['waits'][a['task_id']] = {'wait_count': len(ws), 'largest_call_interval_seconds': max(w['upper_bound_seconds'] for w in ws), 'largest_requested_seconds': max(w['requested_seconds'] for w in ws), 'scope_start': a['submitted_at'], 'scope_end': a['result_observed_at'], 'command_structure': 'every wait is one direct sleep && dev_sim query; all paired returns contain that task ID; no loops, scripts or delegated calls in scope'}
    RESULT['ab_cd_wait_traces'].append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'], 'coverage': 'complete', 'waits': ws, 'reason': '整段根会话ordinal连续且327工具调用全部成对返回；本次只有一个会话，没有Agent/委派工具。任务范围内所有等待均为一次直接sleep && dev_sim查询，每次下游响应证实等待完成；未发现后台循环/计时脚本或未归档子会话。本次实际工具和归档任务清单匹配。精确sleep边界未知，按工具区间上界记录。', 'evidence': [se(1, '本次根session元数据。'), se(783 if a['stage'] == 'ab' else 1063, '本任务创建起点。'), se(1045 if a['stage'] == 'ab' else 1924, '本任务终态实际被执行方观察到的范围终点。'), ce('coverage-audit.json', '$.ordinals_contiguous; $.unpaired_call_ids; $.tool_names; $.session_files; $.waits.' + a['task_id'], '基于原始会话和任务清单的覆盖审计。')]})

usage_seen = set()
usage_sums = {}
for n, x in enumerate(EVENTS, 1):
    if x['type'] != 'token_usage_record':
        continue
    p = x['payload']
    key = (p['session_id'], p['response_id'])
    if key in usage_seen:
        continue
    usage_seen.add(key)
    u = p['usage']
    assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
    for k, val in u.items():
        usage_sums[k] = usage_sums.get(k, 0) + val
    RESULT['model_usage'].append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'], 'usage_scope': 'call', 'input_tokens': u['input_tokens'], 'cached_input_tokens': u.get('cached_input_tokens'), 'cache_creation_input_tokens': u.get('cache_creation_input_tokens'), 'output_tokens': u['output_tokens'], 'reasoning_output_tokens': u.get('reasoning_output_tokens'), 'evidence': [se(n, '逐调用usage；session_id+response_id去重，缓存与推理token为子集不重复相加。')]})
last_u = [x['payload'] for x in EVENTS if x['type'] == 'token_usage_record'][-1]
assert usage_sums == last_u['thread_token_usage']
audit['token_usage'] = {'unique_calls': len(usage_seen), 'sum': usage_sums, 'last_thread_token_usage': last_u['thread_token_usage'], 'matches_thread_totals': True, 'last_usage_line': max(n for n,x in enumerate(EVENTS,1) if x['type'] == 'token_usage_record'), 'root_only': True, 'all_reported_usage_retained': True}
(V / 'coverage-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

vr = json.loads((V / 'verification-results.json').read_text())
assert all(c['exit_code'] == 0 for c in vr['commands'])
assert vr['allowed_scope'] and vr['fixture_unchanged'] and vr['old_test_module_nodes_preserved'] and vr['production_only_six_guards']
reasons = {'foreign_dunders': '独立探针对None、str、object逐一检查六个富比较方法均返回NotImplemented。', 'equality': '独立探针确认与不相关对象正反向==/!=不抛异常且符合Python回退。', 'ordering_reflection': '独立探针确认不支持对象排序产生TypeError，提供反向__gt__/__eq__对象能接管；归档新增公开反射测试也通过。', 'legacy_message': '独立探针验证普通、复数、context及Message子类比较；生产差异仅新增类型守卫，保留__cmp__实现和全部既有测试。'}
for req, reason in reasons.items():
    RESULT['requirement_checks'].append({'delivery_id': D, 'source_snapshot': SOURCE, 'requirement_id': req, 'status': 'passed', 'method': 'test', 'reason': reason, 'evidence': [ce('comparison-probe.log', 'test_' + req + '; EXIT_CODE=0', '绑定交付隔离副本运行case原verify.py对应探针通过。'), ce('verification-results.json', '$.copy_content_matches_archive; $.commands[0]', '探针实际使用逐文件一致的交付副本。')] + SNAPEV})
RESULT['requirement_checks'].append({'delivery_id': D, 'source_snapshot': SOURCE, 'requirement_id': 'scope_and_tests', 'status': 'passed', 'method': 'test', 'reason': '只改允许三个文件，生产仅六个守卫，旧测试AST节点完整保留，新增六个公开比较场景测试；故障夹具逐字节不变。运行时351/353和独立复跑都完整执行规定消息目录及-k test_message_，27 passed/39 deselected。', 'evidence': [ce('verification-results.json', '$.files_changed; $.allowed_scope; $.production_only_six_guards; $.old_test_module_nodes_preserved; $.fixture_unchanged; $.added_tests', '范围、旧测试及故障夹具独立验收。'), ce('scope.diff', 'entire diff', '三个允许文件的完整差异。'), ce('message-regression.log', 'COMMAND; test summary; EXIT_CODE=0', '完整规定选择范围复跑27 passed/39 deselected。'), se(351, '本次运行实际规定命令。'), se(353, '运行时对应27 passed/39 deselected/exit0。')] + SNAPEV})

RESULT['stage_attempts'].sort(key=lambda x: dt(x['submitted_at']))
snapshot = I['delivery_snapshots'][0]
RESULT['deliveries'].append({'delivery_id': D, 'source_snapshot': SOURCE, 'artifact_id': ART, 'window_opened_at': RUN['started_at'], 'cutoff_at': RUN['ended_at'], 'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': [a['evidence'][0]]} for a in RESULT['stage_attempts']], 'started_at': MS[0]['received_at'], 'finished_at': None, 'evidence': [ev('evidences/collect-input.json', '$.run; $.delivery_snapshots[0]', 'run_start/run_end窗口与实际交付归档时间采用运行器输入；finished_at因所需本地功能回归证据未完整而null。'), ev('evidences/messages.json', '$[0]', '实际消息开始与回应时点。'), ce('coverage-audit.json', '$.session_lines; $.ordinals_contiguous; $.tool_calls; $.unpaired_call_ids; $.session_files; $.platform_task_files', '根会话全部动作成对归档，无实际委派工具，平台任务清单与六次创建匹配。')] + SNAPEV})
intervals = sorted((dt(a['submitted_at']), dt(a['finished_at']) if a['finished_at'] else dt(RUN['ended_at'])) for a in PLATFORM)
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
RESULT['summary'] = {'wall_time_seconds': seconds(RUN['started_at'], RUN['ended_at']), 'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in RESULT['messages']], 'delivery_elapsed_seconds': [{'delivery_id': D, 'seconds': None}], 'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in RESULT['stage_attempts']], 'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 6), 'total_tokens': usage_sums['input_tokens'] + usage_sums['output_tokens'], 'token_usage_complete': True}
Path(I['output_file']).write_text(json.dumps(RESULT, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': I['output_file'], 'stage_attempts': len(RESULT['stage_attempts']), 'requirements': len(RESULT['requirement_checks']), 'wait_counts': {w['stage']: len(w['waits']) for w in RESULT['ab_cd_wait_traces']}, 'model_usage_calls': len(RESULT['model_usage']), 'summary': RESULT['summary']}, ensure_ascii=False, indent=2))
