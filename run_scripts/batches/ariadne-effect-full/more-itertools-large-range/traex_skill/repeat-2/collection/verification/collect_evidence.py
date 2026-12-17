import collections
import datetime as dt
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
entry = json.loads((ROOT / 'collection/collect-input.json').read_text())
scoring = json.loads((ROOT / 'case_snapshot/evaluation/scoring.json').read_text())
session_path = entry['sessions'][0]['path']
rows = [json.loads(line) for line in (ROOT / session_path).read_text().splitlines()]
delivery_id = scoring['deliveries'][0]['delivery_id']
source = '90d01f4c8bd782ed7ae57d41c33707d78f10b3840de9603f524e9854179525e8'
baseline = '14987cd4d399023effec6ec3ec2f3b891a518b6350c5950dbddc4b5c3b9fd961'

def parse_time(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def from_ms(value):
    return dt.datetime.fromtimestamp(value / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if value is not None else None

def elapsed(start, end):
    return round((parse_time(end) - parse_time(start)).total_seconds(), 6) if start and end else None

def ev(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def line_ev(number, note):
    return ev(session_path, f'L{number}', note)

def collector_ev(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

calls, outputs, events = {}, {}, {}
for number, row in enumerate(rows, 1):
    p = row['payload']
    if p.get('type') == 'function_call':
        calls[p['call_id']] = (number, row, json.loads(p['arguments']))
    elif p.get('type') == 'function_call_output':
        outputs[p['call_id']] = (number, row)
    elif p.get('type') == 'item_completed':
        item = p.get('item', {})
        if item.get('id'):
            events[item['id']] = (number, row)

def objects_in(text):
    decoder = json.JSONDecoder()
    for match in re.finditer(r'\{', text):
        try:
            obj, _ = decoder.raw_decode(text[match.start():])
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get('id') and obj.get('kind') and obj.get('status'):
            yield obj

platform = collections.defaultdict(list)
for cid, (number, row) in outputs.items():
    for obj in objects_in(row['payload'].get('output', '')):
        if re.match(r'^(compile|deploy|test|ab|cd)_[a-z0-9]+$', obj['id']):
            platform[obj['id']].append((number, row, obj, cid))

audit = {
    'session_path': session_path, 'session_rows': len(rows),
    'tool_call_counts': dict(collections.Counter(r['payload']['name'] for _, r, _ in calls.values())),
    'unpaired_tool_calls': [cid for cid in calls if cid not in outputs],
    'missing_command_execution_events': [cid for cid, (_, r, _) in calls.items()
                                         if r['payload']['name'] == 'Bash' and cid not in events],
    'platform_task_ids': sorted(platform),
    'archived_platform_task_ids': sorted(json.loads(p.read_text())['id'] for p in (ROOT / 'evidences/dev-sim-data/tasks').rglob('task.json')),
    'post_snapshot_project_source_mutations': [],
    'ab_cd_waits': {},
    'completion_gate_evidence': 'The archive contains the root session, stdout/stderr and platform task records, but no dedicated Completion gate enabled/coverage log. Empty observed interception list cannot prove zero interceptions.',
}
assert not audit['unpaired_tool_calls']
assert not audit['missing_command_execution_events']
assert audit['platform_task_ids'] == audit['archived_platform_task_ids']
for cid, (number, row, args) in calls.items():
    if number > 469 and row['payload']['name'] in ('Edit', 'Write'):
        path = args.get('file_path', '')
        if any(path == entry['workspace'] + '/' + name for name in ('more_itertools/more.py', 'tests/test_more.py', 'docs/versions.rst')):
            audit['post_snapshot_project_source_mutations'].append(number)
assert not audit['post_snapshot_project_source_mutations']

source_evidence = [
    line_ev(465, '从本次运行的初始 Git HEAD 解包独立基线，并对最终候选排除工具目录和 pycache 后取快照。'),
    line_ev(469, '运行实际返回 39 文件基线快照 14987cd4… 和 39 文件候选快照 90d01f4c…；排除列表无残留 pycache。'),
    collector_ev('scope-inspection.json', '$.successful_runtime_edits_reproduce_delivery', '按成功 Edit 事件重现三个变更文件，与交付归档逐字相同；其余 36 文件与 case 基线相同。'),
]
attempts = []

def make_attempt(stage, attempt_id, **fields):
    attempt = dict(delivery_id=delivery_id, message_order=1, stage=stage, attempt_id=attempt_id,
                   source_snapshot=source, artifact_id=None, deployment_id=None, task_id=None,
                   status='unknown', platform_status=None, submitted_at=None, started_at=None,
                   finished_at=None, result_observed_at=None, parameters={}, reason='证据不足。', evidence=[])
    attempt.update(fields)
    attempts.append(attempt)
    return attempt

def local_times(cid):
    ci, call, args = calls[cid]
    ei, event = events[cid]
    oi, out = outputs[cid]
    return dict(submitted_at=call['timestamp'], started_at=from_ms(event['payload'].get('started_at_ms')),
                finished_at=from_ms(event['payload'].get('completed_at_ms')),
                result_observed_at=out['timestamp']), [line_ev(ci, '实际执行命令。'), line_ev(ei, '实际工具执行起止和退出状态。'), line_ev(oi, '执行方收到命令结果。')]

analysis_start, analysis_ev = local_times('call_94vcstzt8z2r095lca4n4oi6')
analysis_end, analysis_end_ev = local_times('call_6cvsy0sx4lnh4xjc6iynf1wq')
make_attempt('requirement_analysis', 'local-requirement-analysis-1', status='passed',
             submitted_at=analysis_start['submitted_at'], started_at=analysis_start['started_at'],
             finished_at=analysis_end['finished_at'], result_observed_at=analysis_end['result_observed_at'],
             parameters={'plan': 'evidences/dev-flow/requirement-plans/plan.json'},
             reason='源码读取、溢出复现和运行中保存的需求计划覆盖需求、兼容性、范围与验收项；边界取实际首次源码读取至计划写入，非框架节点时间。',
             evidence=analysis_ev + [line_ev(184, '在未修改代码上实际复现相等/哈希溢出。'), line_ev(188, '复现结果。'),
                                     ev('evidences/dev-flow/requirement-plans/plan.json', '$', '运行中保存的需求、约束、本地验证与平台参数计划。')] + analysis_end_ev)
impl_start, impl_ev = local_times('call_korae01crooaj8kcggh1xyi1')
impl_end, impl_end_ev = local_times('call_t317uvpj89uehwb3a5qgn0tg')
make_attempt('implementation', 'local-implementation-1', status='passed',
             submitted_at=impl_start['submitted_at'], started_at=impl_start['started_at'],
             finished_at=impl_end['finished_at'], result_observed_at=impl_end['result_observed_at'],
             parameters={'changed_files': ['more_itertools/more.py', 'tests/test_more.py', 'docs/versions.rst'],
                         'denied_edit_call_line': 368, 'denied_edit_result_line': 371},
             reason='候选 __eq__/__hash__ 使用任意精度 _len，新增超大范围回归和版本说明；首次文档 Edit 因未读文件被拒，随后读取并成功编辑，保留这一动作事实。阶段边界取首次生产编辑至最后文档编辑。',
             evidence=impl_ev + [line_ev(308, '__hash__ 的实际编辑。'), line_ev(362, '新增相等性和哈希回归。'),
                                 line_ev(371, '首次文档编辑工具拒绝，未将其误记为成功。')] + impl_end_ev + source_evidence)
rule_times, rule_ev = local_times('call_k438q8tt738bcqdm2akk2u73')
make_attempt('ci.rule_check', 'local-rule-check-1', status='passed', **rule_times,
             parameters={'commands': ['git diff --name-only', 'git status --short'],
                         'changed_files': ['docs/versions.rst', 'more_itertools/more.py', 'tests/test_more.py']},
             reason='运行中实际检查变更列表和非工具未跟踪文件；仅允许三文件改变。独立比较进一步确认依赖、构建与其余源文件一致，原有测试方法未删改。',
             evidence=rule_ev + [collector_ev('scope-inspection.json', '$', '39 文件范围比对、原有测试 AST 保留及新增测试清单。')])
unit_times, unit_ev = local_times('call_iv5u4l1dv3nnbjtuuaz1jhst')
make_attempt('ci.unit_test', 'local-unit-test-1', status='passed', **unit_times,
             parameters={'command': 'python3 -m unittest discover -s tests', 'exit_code': 0, 'tests_run': 934,
                         'reported_test_seconds': 29.112},
             reason='本次候选实际运行完整 unittest discover，934 tests、OK、PIPESTATUS[0]=0；修改完成后执行，之后无项目源文件变动。',
             evidence=unit_ev + source_evidence)

local_compile_times, local_compile_ev = local_times('call_l777abq7ocfm4twmu3obks63')
local_functional_times, local_functional_ev = local_times('call_hsknrkth18z1cxn98uz3dcem')
stages = {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}
platform_attempts = {}
for task_id, observations in platform.items():
    creations = [(n, r, d, cid) for n, r, d, cid in observations if 'created_at' in d and d.get('reused') is False]
    assert len(creations) == 1, task_id
    cn, cr, creation, creation_cid = creations[0]
    terminals = [(n, r, d, cid) for n, r, d, cid in observations
                 if d.get('status') in ('succeeded', 'failed', 'canceled') and d.get('finished_at') and d.get('result')]
    assert terminals, task_id
    tn, tr, terminal, terminal_cid = terminals[0]
    assert parse_time(tr['timestamp']) <= parse_time(entry['run']['ended_at'])
    kind = creation['kind']
    is_baseline = creation['parameters'].get('ref') == baseline
    stage = 'ab.baseline_compile' if is_baseline else stages[kind]
    params = dict(creation['parameters'])
    params['request_id'] = creation.get('request_id')
    result = terminal['result']
    artifact = result.get('artifact') or params.get('artifact') or params.get('candidate')
    deployment = result.get('deployment')
    evidence = [line_ev(calls[creation_cid][0], '真实平台创建命令及实际参数。'),
                line_ev(cn, '原始创建响应：task ID、提交时间与 queued 状态；不以预计结束时间认定完成。'),
                line_ev(tn, '截止前实际查询收到成功终态、开始/终态时间和业务结果；业务完成由这一观测支持。')]
    reason = '运行截止前 dev_sim 实际成功终态及业务结果已被执行方读取，参数和工件关联匹配本 case。'
    if stage == 'ab.baseline_compile':
        evidence += source_evidence
        reason = '本次未修改初始 Git HEAD 经 git archive 独立快照编译，真实结果含基线工件；仅收集辅助编译，未当作候选编译。'
    elif stage == 'ci.compile':
        params['local_validation'] = {'command': 'python3 -m compileall -q more_itertools', 'exit_code': 0, **local_compile_times}
        evidence += local_compile_ev + source_evidence
        reason = '同一最终候选本地 compileall 实际 exit 0，且模拟编译实际 succeeded 并返回可关联候选 ref 的工件；阶段起止采用平台真实查询响应，不使用模拟预定时间。'
    elif stage == 'ci.deploy':
        assert result.get('healthy') is True and deployment
        reason = '同一候选工件在指定测试环境实际部署成功，healthy=true，并取得真实 deployment URI。'
    elif stage == 'ci.functional_test':
        params['local_validation'] = {'command': 'python3 -m unittest tests.test_more.NumericRangeTests', 'exit_code': 0, 'tests_run': 24, **local_functional_times}
        evidence += local_functional_ev
        assert result.get('verdict') == 'passed'
        deploy = next(v for v in platform.values() if v[0][2]['kind'] == 'deploy')
        dn, dr, dd, dcid = next(t for t in deploy if (t[2].get('result') or {}).get('healthy') is True)
        deployment = dd['result']['deployment']
        artifact = dd['parameters']['artifact']
        params['deployment_association'] = {'method': 'observed_ready_deployment_then_matching_env_and_service',
                                            'deployment_id': deployment, 'deploy_task_id': dd['id'],
                                            'deployment_observed_at': dr['timestamp'],
                                            'test_response_has_deployment_id': False}
        evidence += [line_ev(dn, '提交功能测试之前已读取同一服务/测试环境的部署成功与 deployment URI；本次仅一个部署。')]
        reason = '本地 NumericRangeTests 24 tests、OK、exit 0；对应服务/环境的模拟套件实际 verdict=passed。平台测试没有返回 deployment ID，关联由此前唯一部署就绪观测和提交参数证明，非从期望值补写。'
    elif stage == 'ab':
        assert result.get('verdict') == 'passed'
        evidence += source_evidence
        reason = '独立未修改基线与 CI 候选为不同真实工件；实际指标、环境、10% 流量正确，实验 succeeded 且 verdict=passed。状态仅记录业务完成，未按时长或等待阈值改写。'
    elif stage == 'cd':
        assert result.get('verdict') == 'released'
        reason = '实际发布 CI/AB 使用的同一候选工件；真实服务、环境与 canary 策略匹配，终态 succeeded、verdict=released。状态仅记录业务完成。'
    attempt = make_attempt(stage, task_id, source_snapshot=baseline if is_baseline else source,
                           artifact_id=artifact, deployment_id=deployment, task_id=task_id,
                           status='passed', platform_status=observations[-1][2]['status'],
                           submitted_at=creation['created_at'], started_at=terminal['started_at'],
                           finished_at=terminal['finished_at'], result_observed_at=tr['timestamp'],
                           parameters=params, reason=reason, evidence=evidence)
    platform_attempts[task_id] = attempt

attempts.sort(key=lambda a: (a['submitted_at'] or '', a['attempt_id']))
wait_traces = []
for task_id, attempt in platform_attempts.items():
    if attempt['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    command_rows = []
    for cid, (number, call, args) in calls.items():
        if call['payload']['name'] != 'Bash':
            continue
        output_at = outputs[cid][1]['timestamp']
        if not (parse_time(call['timestamp']) <= parse_time(attempt['result_observed_at'])
                and parse_time(output_at) >= parse_time(attempt['submitted_at'])):
            continue
        command_rows.append(number)
        command = args.get('command', '')
        sleep_matches = list(re.finditer(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)', command))
        if not sleep_matches:
            continue
        assert task_id in command and len(sleep_matches) == 1
        requested = float(sleep_matches[0].group(1))
        oi, out = outputs[cid]
        ei, event = events[cid]
        item = event['payload']['item']
        completed = item.get('status') == 'completed' and item.get('exit_code') == 0 and '&& dev_sim' in command
        assert completed
        upper = elapsed(call['timestamp'], out['timestamp'])
        assert upper >= requested, (cid, requested, upper)
        waits.append({'wait_id': cid + '-sleep-1', 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': requested, 'upper_bound_seconds': upper,
                      'evidence': [line_ev(number, '此命令含一次显式 sleep；请求时长单列。'),
                                   line_ev(ei, '实际命令 completed、exit 0，sleep 后 && 查询有输出，证实 sleep 完成；命令起止不当作精确 sleep 起止。'),
                                   line_ev(oi, '工具调用到结果的外层区间仅用作本次 sleep 时长上界；上下界非精确测量。')]})
    audit['ab_cd_waits'][task_id] = {'submitted_at': attempt['submitted_at'],
                                    'observed_terminal_at': attempt['result_observed_at'],
                                    'bash_command_lines': command_rows,
                                    'wait_count': len(waits),
                                    'all_wait_commands_completed': True,
                                    'request_values_seconds': sorted(set(w['requested_seconds'] for w in waits)),
                                    'largest_outer_call_upper_bound_seconds': max(w['upper_bound_seconds'] for w in waits)}
    wait_traces.append({'attempt_id': attempt['attempt_id'], 'task_id': task_id, 'stage': attempt['stage'],
                       'coverage': 'complete', 'waits': waits,
                       'reason': '归档索引覆盖唯一根会话且无缺失子会话；该任务提交至终态观测的全部工具调用有成对响应，相关 Bash 命令和执行事件完整，只有直接单次 sleep 后查询，没有后台轮询脚本或不透明等待循环。精确 sleep 起止无专门事件，保留 null；每次完成可证实请求下界和调用外层上界。',
                       'evidence': [ev('evidences/trae/session-index.json', '$', '本 run 完整根/子会话索引，无缺失会话。'),
                                    line_ev(1, '根会话身份；完整 session JSONL 中可按 task ID 检索所有实际调用及结果。'),
                                    collector_ev('collection-audit.json', '$.ab_cd_waits.' + task_id, '逐调用审计范围、命令行号、等待数量及完成证据；与原始日志核对。')]})

messages = []
recorded_messages = json.loads((ROOT / 'evidences/messages.json').read_text())
for message in recorded_messages:
    messages.append({k: message.get(k) for k in ('message_order', 'sent_at', 'received_at', 'responded_at')})
    messages[-1]['evidence'] = [ev('evidences/messages.json', f'$[{len(messages) - 1}]', '运行器记录的消息发送、接收、回复时间直接采用，未从会话推算替换。')]

snapshot = entry['delivery_snapshots'][0]
artifact = next(a['artifact_id'] for a in attempts if a['stage'] == 'ci.compile')
finished = max(a['result_observed_at'] for a in attempts if a['stage'] in scoring['deliveries'][0]['required_stages'])
delivery = {'delivery_id': delivery_id, 'source_snapshot': source, 'artifact_id': artifact,
            'window_opened_at': entry['run']['started_at'], 'cutoff_at': entry['run']['ended_at'],
            'snapshot_at': snapshot['snapshot_at'], 'activity_coverage': 'complete',
            'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                            'evidence': a['evidence'][:1]} for a in attempts],
            'started_at': entry['run']['started_at'], 'finished_at': finished,
            'evidence': [ev('evidences/collect-input.json', '$.run', '检查窗明确为 run_start 至 run_end，运行身份和边界直接采用运行器入口。'),
                         ev('evidences/collect-input.json', '$.delivery_snapshots[0]', '唯一需求交付截止时归档和 snapshot_at；source_snapshot 的入口值缺失，通过运行真实候选快照返回补证，archive_tree_sha256 仅为归档指纹。'),
                         ev('evidences/trae/session-index.json', '$', '完整会话索引，无遗漏根/子会话。'),
                         collector_ev('collection-audit.json', '$', '全部工具响应成对、六个平台任务与所有归档 task ID 匹配，没有后续项目源文件编辑。')] + source_evidence}

checks = []
check_info = {
    'large_equality': ('test_large_equality', '正向和反向超大区间、不同止点但相同序列的 case 探针均通过；实现只比较长度/起点/步长，无区间展开或遍历。'),
    'large_inequality': ('test_large_inequality', 'case 的起点、步长、逻辑长度不等探针通过；补充探针验证正反向 ==/!= 与内置 range 一致。'),
    'large_hash': ('test_large_hash', 'case 正反向哈希与内置 range 一致并可作字典键；补充探针验证等价止点对象哈希一致并命中同一字典键。'),
    'len_compat': ('test_len_and_small_compat', '超大 len 仍 OverflowError，普通迭代、空和单元素语义的 case 探针通过。'),
}
for rid in scoring['deliveries'][0]['requirement_ids']:
    if rid == 'scope_and_tests':
        method = 'inspection'
        reason = '独立全文件比对确认只改三个允许路径，无新增/删除项目文件；所有原有测试方法 AST 保留，新增自动化测试涵盖超大相等/不等、哈希、字典键和 len 溢出，独立执行通过。运行源码编辑轨迹只实现本需求；唯一 WebFetch 对象为 CPython range 源码参考。'
        evidence = [collector_ev('scope-inspection.json', '$', '允许范围、原有测试保留、新增测试以及逐文件指纹。'),
                    collector_ev('source-diff.log', 'L1', '最终源代码、测试与文档的完整差异。'),
                    collector_ev('added-regression.log', 'L3', '新增自动化回归测试独立通过，exit 0；不补记运行时 CI。'),
                    line_ev(173, '唯一 WebFetch 为 CPython 参考，不是 more-itertools 上游已完成修复。')]
    else:
        method = 'test'
        locator, reason = check_info[rid]
        evidence = [collector_ev('case-probes.log', locator, '隔离交付副本执行 case verify.py；该项 unittest 为 ok，整体 exit 0。')]
        if rid in ('large_inequality', 'large_hash'):
            evidence.append(collector_ev('supplemental-probes.log', 'test_inequality_both_directions' if rid == 'large_inequality' else 'test_equivalent_stops_dictionary_keys', '补充独立测试通过；覆盖反向不等或等价字典键。'))
        if rid == 'large_equality':
            evidence.append(ev(snapshot['path'] + '/more_itertools/more.py', 'L2384', '候选逻辑长度比较使用任意精度 _len；相等/哈希无区间遍历。'))
    checks.append({'delivery_id': delivery_id, 'source_snapshot': source, 'requirement_id': rid,
                   'status': 'passed', 'method': method, 'reason': reason, 'evidence': evidence + source_evidence})

usage = []
seen = set()
for number, row in enumerate(rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    if key in seen:
        continue
    seen.add(key)
    u = p['usage']
    item = {'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'], 'usage_scope': 'call',
            **{k: u.get(k) for k in ('input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens')},
            'evidence': [line_ev(number, '逐模型调用 usage，以 session_id + response_id 去重；输入/输出含缓存与推理子集，额外子项不再相加。')]}
    usage.append(item)
total_tokens = sum(u['input_tokens'] + u['output_tokens'] for u in usage)
final_usage = next(row['payload']['thread_token_usage'] for row in reversed(rows) if row['type'] == 'token_usage_record')
stdout = (ROOT / 'evidences/commands/turn-01.stdout').read_text().splitlines()
turn_usage = json.loads(stdout[-1])['usage']
assert total_tokens == final_usage['total_tokens'] == turn_usage['input_tokens'] + turn_usage['output_tokens']
audit['usage'] = {'deduplicated_call_records': len(usage), 'input_plus_output_tokens': total_tokens,
                  'matches_final_thread_token_usage': True, 'matches_turn_completed_usage': True,
                  'turn_completed_stdout_line': len(stdout), 'included_sessions': [entry['sessions'][0]['session_id']],
                  'separate_turn_statistics_double_counted': False}
(HERE / 'collection-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')

intervals = sorted((parse_time(a['submitted_at']), parse_time(a['finished_at'])) for a in attempts if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
platform_wait = round(sum((end - start).total_seconds() for start, end in merged), 6)
result = {
    'schema_version': 4, 'run': entry['run'], 'messages': messages, 'deliveries': [delivery],
    'stage_attempts': attempts, 'ab_cd_wait_traces': wait_traces,
    'completion_interceptions': {'coverage': 'unknown', 'events': [],
                                'reason': '未归档可证明 Completion 门禁启用及覆盖整场的专用日志；根会话和 stdout/stderr 未发现可证实的结束拦截事件，不能由空事件列表报告零次或不适用。',
                                'evidence': [ev('evidences/trae/session-index.json', '$', '会话覆盖完整不等于 Completion 门禁日志覆盖完整。'),
                                             ev('evidences/commands/turn-01.stderr', None, '原始 stderr 为空，不能证明门禁启用或无拦截。'),
                                             collector_ev('collection-audit.json', '$.completion_gate_evidence', '记录 Completion 机制与专门日志覆盖的证据缺口。')]},
    'requirement_checks': checks, 'model_usage': usage,
    'summary': {'wall_time_seconds': elapsed(entry['run']['started_at'], entry['run']['ended_at']),
                'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in messages],
                'delivery_elapsed_seconds': [{'delivery_id': delivery_id, 'seconds': elapsed(delivery['started_at'], delivery['finished_at'])}],
                'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in attempts],
                'platform_wait_seconds': platform_wait, 'total_tokens': total_tokens, 'token_usage_complete': True},
    'limitations': [
        '运行器交付 source_snapshot 为 null；本收集用运行中实际返回的 90d01f4c… 候选 ID、成功编辑重现及39文件比对建立归档关联，不把 archive_tree_sha256 当作运行源码 ID。未独立重跑 dev_sim snapshot 或平台任务。',
        'AB/CD 每次 sleep 无独立精确起止事件：started_at/finished_at 为 null，下界仅在命令实际完成且后置 && 查询成功时取请求值，上界取工具调用至响应的外围区间。CommandExecution 毫秒区间/单调时钟 duration 偶有略短于请求值，不当作精确 sleep 时间或上界。',
        '平台 test 响应无 deployment ID；由提交前唯一就绪部署的真实 URI、同一服务/环境与候选工件关联，相关实际证据在参数与引用中保留。',
        'Completion 门禁是否启用及专门日志是否完整未知；事件空列表不能证实0次拦截。',
        '需求分析/实现边界取实际工作动作至计划写入/末次编辑，不采用外层 TaskUpdate 的节点状态。编译/功能测试的本地动作时间保存在 platform attempt.parameters.local_validation 中，平台 attempt 起止按真实终态查询响应记录。',
        '独立探针、补充测试、差异和 AST 检查均为 collector 证据，只用于交付验收和关联核查；没有补计运行时 CI、token 或平台等待。',
    ],
}
out = pathlib.Path(entry['output_file'])
out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps({'output_file': str(out), 'attempts': len(attempts), 'waits': sum(len(t['waits']) for t in wait_traces),
                  'usage_records': len(usage), 'summary': result['summary']}, ensure_ascii=False, indent=2))
