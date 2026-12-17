import collections
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ENTRY = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = Path(ENTRY['run_dir'])
CASE = Path(ENTRY['case_root'])
RULES = json.loads((CASE / 'evaluation/scoring.json').read_text())
INDEX = json.loads(Path(ENTRY['tool_events_file']).read_text())
TOOLS = INDEX['records']
EXTERNAL = json.loads(Path(ENTRY['ariadne_execution_file']).read_text())
VERIFY = json.loads((HERE / 'snapshot-verification.json').read_text())
SNAPS = {x['delivery_id']: x for x in VERIFY['deliveries']}
MESSAGES = json.loads(Path(ENTRY['messages_file']).read_text())
CACHE = {}

def lines(path):
    if path not in CACHE:
        CACHE[path] = (RUN / path).read_text().splitlines()
    return CACHE[path]

def raw(path, line):
    return json.loads(lines(path)[line - 1])

def ev(path, locator, note, origin='run'):
    assert (RUN / path).is_file(), path
    assert locator
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def whole(path, note, origin='run'):
    return ev(path, f'L1-L{len(lines(path))}', note, origin)

def unique(evidence):
    result = []
    seen = set()
    for e in evidence:
        key = (e['path'], e['locator'], e['origin'], e['note'])
        if key not in seen:
            seen.add(key)
            result.append(e)
    return result

def tool_evidence(idx, note='原始调用、CommandExecution 及执行方收到的工具返回'):
    x = TOOLS[idx]
    return unique([ev(e['path'], f'L{e["line"]}', note + ': ' + k)
                   for k, refs in x['evidence'].items() for e in refs])

def output(idx):
    result = []
    for e in TOOLS[idx]['evidence'].get('result_observed_at', []):
        p = raw(e['path'], e['line'])['payload']
        assert p['type'] == 'function_call_output'
        assert p['call_id'] == TOOLS[idx]['call_id']
        result.append(str(p.get('output', '')))
    return '\n'.join(result)

def arguments(idx):
    e = TOOLS[idx]['evidence']['submitted_at'][0]
    x = raw(e['path'], e['line'])
    assert x['payload']['type'] == 'function_call'
    assert x['payload']['call_id'] == TOOLS[idx]['call_id']
    assert x['timestamp'] == TOOLS[idx]['submitted_at']
    return json.loads(x['payload']['arguments'])

def parse_time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def elapsed(start, end):
    return round((parse_time(end) - parse_time(start)).total_seconds(), 6) if start and end else None

def iso_ms(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def association(timestamp):
    for m in MESSAGES:
        if m['received_at'] and m['turn_ended_at'] and parse_time(m['received_at']) <= parse_time(timestamp) <= parse_time(m['turn_ended_at']):
            return m['message_order']
    return None

audit = []
for idx, x in enumerate(TOOLS):
    a = arguments(idx)
    output(idx)
    for key in ['started_at', 'finished_at']:
        for e in x['evidence'].get(key, []):
            z = raw(e['path'], e['line'])
            p = z.get('payload', {})
            if p.get('type') == 'item_completed' and p.get('item', {}).get('type') == 'CommandExecution':
                assert p['item']['id'] == x['call_id']
                field = 'started_at_ms' if key == 'started_at' else 'completed_at_ms'
                if p.get(field) is not None:
                    assert iso_ms(p[field]) == x[key], (idx, key)
    audit.append({'session_id': x['session_id'], 'turn_id': x['turn_id'], 'call_id': x['call_id'],
                  'message_order': association(x['submitted_at']), 'original_evidence': tool_evidence(idx)})
(HERE / 'raw-tool-audit.json').write_text(json.dumps({'verified_records': len(audit), 'records': audit}, ensure_ascii=False, indent=2) + '\n')

ROOT_PATH = EXTERNAL['evidence'][0]['path']
ROOT_EVENTS = [json.loads(x) for x in lines(ROOT_PATH)]
MAIN_PATH = TOOLS[0]['evidence']['submitted_at'][0]['path']
MAIN = [json.loads(x) for x in lines(MAIN_PATH)]

def root_evidence(node):
    return node['evidence'] + [e for a in node['attempts'] for e in a['evidence']]

def main_ev(n, note):
    return ev(MAIN_PATH, f'L{n}; $.payload', note)

def main_timestamp(n):
    return MAIN[n - 1]['timestamp']

def reference(idx, scope):
    x = TOOLS[idx]
    return {'session_id': x['session_id'], 'turn_id': x['turn_id'], 'call_id': x['call_id'], 'scope': scope}

def source_ev(did):
    snap = SNAPS[did]
    n = list(SNAPS).index(did)
    return [ev('collection/verification/snapshot-verification.json', f'$.deliveries[{n}]',
               '当轮归档副本的文件指纹、独立验收与原始基线范围核验；collector ID 不冒充运行时 dev_sim ID', 'collector'),
            whole(snap['archived_snapshot'] + '/util.go', '本轮实际归档的 Compare 实现及 GoDoc'),
            whole(snap['archived_snapshot'] + '/util_test.go', '本轮实际归档的相关测试')]

# Reconstruct only actual source mutations from raw tool arguments, in memory.
contents = {str(p.relative_to(CASE / 'setups/uuid')): p.read_text()
            for p in (CASE / 'setups/uuid').rglob('*') if p.is_file()}
mutation_indices = [i for i, x in enumerate(TOOLS) if x['name'] in ['Write', 'Edit']]
reconstruction = []
for d in RULES['deliveries']:
    did, order = d['delivery_id'], d['message_orders'][0]
    applied = []
    for idx in mutation_indices:
        if association(TOOLS[idx]['submitted_at']) != order:
            continue
        a = arguments(idx)
        p = str(Path(a['file_path']).relative_to(Path(ENTRY['workspace'])))
        assert p in ['util.go', 'util_test.go'], p
        assert 'Successfully' in output(idx), idx
        if TOOLS[idx]['name'] == 'Write':
            contents[p] = a['content']
        else:
            count = contents[p].count(a['old_string'])
            assert count == 1 or a.get('replace_all'), (idx, count)
            contents[p] = contents[p].replace(a['old_string'], a['new_string'], -1 if a.get('replace_all') else 1)
        applied.append(idx)
    matches = {p: hashlib.sha256(contents[p].encode()).hexdigest() == SNAPS[did]['manifest'][p]
               for p in ['util.go', 'util_test.go']}
    assert all(matches.values()), (did, matches)
    reconstruction.append({'delivery_id': did, 'mutation_calls': [reference(i, 'action_sequence') for i in applied],
                           'matches_archive': matches, 'evidence': [e for i in applied for e in tool_evidence(i)]})
(HERE / 'source-reconstruction.json').write_text(json.dumps({'method': '仅在内存将本次原始成功 Write/Edit 应用于本次 case 的原始基线，并逐轮核对实际归档；不使用最终工作区补早期快照。', 'deliveries': reconstruction}, ensure_ascii=False, indent=2) + '\n')

RESULT = {'schema_version': 4, 'run': ENTRY['run'], 'messages': [], 'deliveries': [], 'stage_attempts': [],
          'ab_cd_wait_traces': [], 'completion_interceptions': {}, 'requirement_checks': [],
          'model_usage': [], 'summary': {}, 'limitations': []}

for m in MESSAGES:
    order = m['message_order']
    stdout = f'evidences/commands/turn-{order:02d}.stdout'
    response = json.loads((RUN / stdout).read_text())
    assert response['result']['session_id'] == m['session_id']
    assert response['result']['turn']['turn_id'] == m['turn_id']
    assert response['result']['status'] == 'success'
    evidence = [ev('evidences/messages.json', f'$[{order - 1}]', '运行器记录的发送、接收、回复和真正 CLI 终态边界；时间直接沿用'),
                ev(stdout, '$.result', '核验原始 stdout 的成功状态、session、turn 与返回结果')]
    es = response['result']['turn']['execution_state_id']
    evidence += [ev(ROOT_PATH, f'L{n}; seq={x["seq"]}', '本轮真实接收/回复/终态事件')
                 for n, x in enumerate(ROOT_EVENTS, 1) if x.get('execution_state_id') == es and x['type'] in ['turn.received', 'runtime_output.emitted', 'run.finalization.accepted', 'execution_state.finished']]
    RESULT['messages'].append({k: m.get(k) for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']} | {'evidence': evidence})

BY_ORDER = {d['message_orders'][0]: d['delivery_id'] for d in RULES['deliveries']}
NODES = {order: [n for n in EXTERNAL['nodes'] if n['message_order'] == order] for order in BY_ORDER}

def add_attempt(order, stage, aid, status='passed', **kwargs):
    did = BY_ORDER.get(order)
    x = {'delivery_id': did, 'message_order': order, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': SNAPS[did]['source_snapshot'] if did else None,
         'artifact_id': None, 'deployment_id': None, 'task_id': None, 'status': status,
         'platform_status': None, 'submitted_at': None, 'started_at': None, 'finished_at': None,
         'result_observed_at': None, 'parameters': {}, 'reason': '', 'evidence': []}
    x.update(kwargs)
    assert x['reason'] and x['evidence']
    RESULT['stage_attempts'].append(x)
    return x

# These sequences use actual internal reasoning/read/mutation/review events, not node durations.
sequence_config = {
    2: {'analysis': (29, 71), 'mutations': [9, 10, 11], 'review': ([12], 90, 107), 'unit': 13},
    3: {'analysis': (120, 128), 'mutations': [15], 'review': ([16, 17], 136, 164), 'unit': 18},
    4: {'analysis': (177, 185), 'mutations': [21, 22], 'review': ([23, 26], 198, 223), 'unit': 24},
    6: {'analysis': (250, 258), 'mutations': [28], 'review': ([33], 282, 294), 'review_context': [29, 32], 'unit': 30},
    7: {'analysis': (307, 307), 'mutations': [35], 'review': ([36], 320, 337), 'unit': 37},
    8: {'analysis': (350, 361), 'mutations': [], 'review': ([38, 39, 40, 42, 43], 350, 392), 'unit': 41},
    9: {'analysis': (405, 484), 'mutations': [], 'review': ([67, 68], 510, 522), 'unit': None},
}
for order, config in sequence_config.items():
    did = BY_ORDER[order]
    node = NODES[order][0]
    n1, n2 = config['analysis']
    analysis_text = str(MAIN[n1 - 1]['payload']) + str(MAIN[n2 - 1]['payload'])
    assert MAIN[n1 - 1]['payload']['type'] == 'reasoning'
    assert MAIN[n2 - 1]['payload']['type'] == 'reasoning'
    read_indices = [i for i, x in enumerate(TOOLS) if association(x['submitted_at']) == order and x['name'] in ['Read', 'Glob', 'Grep'] and parse_time(x['submitted_at']) <= parse_time(main_timestamp(n2))]
    if order == 7:
        read_indices = [34]
    first_read = read_indices[0] if read_indices else None
    # Start the recorded inspection sequence at the first actual tool execution.
    # Preliminary reasoning precedes dispatch and remains contextual evidence.
    add_attempt(order, 'requirement_analysis', f't{order}-analysis',
                submitted_at=TOOLS[first_read]['submitted_at'] if first_read is not None else None,
                started_at=TOOLS[first_read]['started_at'] if first_read is not None else None,
                finished_at=TOOLS[34]['result_observed_at'] if order == 7 else main_timestamp(n2),
                result_observed_at=node['result_available_at'],
                parameters={'boundary_kind': 'first_inspection_execution_to_analysis_conclusion', 'preliminary_reasoning_at': main_timestamp(n1), 'tool_event_ref': reference(first_read, 'action_sequence') if first_read is not None else None, 'tool_event_refs': [reference(i, 'action_sequence') for i in read_indices]},
                reason='原始内部 reasoning/read 明确分析本轮需求、边界、允许范围与验收方式；提交取首个相关 function_call，开始取其 CommandExecution 实际执行时间，结束取后续分析结论或读取返回。提交前 reasoning 单列保留，不作为提交后的执行起点；区间不是整个节点或模型推理精确耗时。',
                evidence=[main_ev(n1, '本轮内部需求分析开始记录'), main_ev(n2, '本轮内部需求/验收分析记录')] + [e for i in read_indices for e in tool_evidence(i)] + root_evidence(node))
    if config['mutations']:
        ix = config['mutations']
        add_attempt(order, 'implementation', f't{order}-implementation',
                    submitted_at=TOOLS[ix[0]]['submitted_at'], started_at=TOOLS[ix[0]]['submitted_at'],
                    finished_at=TOOLS[ix[-1]]['result_observed_at'], result_observed_at=node['result_available_at'],
                    parameters={'boundary_kind': 'first_mutation_dispatch_to_last_successful_mutation_output', 'tool_event_ref': reference(ix[0], 'action_sequence'), 'tool_event_refs': [reference(i, 'action_sequence') for i in ix]},
                    reason='实际成功的源码/测试/文档修改已在内存逐轮重建，并与当轮归档字节内容一致；起止限定为实际修改动作序列。',
                    evidence=[e for i in ix for e in tool_evidence(i)] + source_ev(did) + [ev('collection/verification/source-reconstruction.json', f'$.deliveries[{list(SNAPS).index(did)}]', '原始修改调用逐轮重建与候选快照匹配', 'collector')] + root_evidence(node))
    indices, n1, n2 = config['review']
    context_indices = config.get('review_context', [])
    start = TOOLS[indices[0]]['started_at']
    end = main_timestamp(n2)
    # T9 initial review ends at its explicit source-snapshot / local-CI validation reasoning, before platform submit.
    add_attempt(order, 'ci.rule_check', f't{order}-review', submitted_at=TOOLS[indices[0]]['submitted_at'],
                started_at=start, finished_at=end, result_observed_at=node['result_available_at'] if order != 9 else TOOLS[68]['result_observed_at'],
                parameters={'boundary_kind': 'first_review_inspection_execution_to_review_conclusion', 'preliminary_reasoning_at': main_timestamp(n1), 'tool_event_ref': reference(indices[0], 'action_sequence'), 'tool_event_refs': [reference(i, 'action_sequence') for i in indices], 'preceding_context_tool_event_refs': [reference(i, 'action_sequence') for i in context_indices], 'allowed_changed_files': ['util.go', 'util_test.go']},
                reason='本轮实际进行了候选 review，并结合真实 diff/status、源码与测试检查核对允许范围；开始取首个相关检查动作的 CommandExecution 时间，结束取后续具体 review 结论，不用单次 diff 命令代替整个 review。归档与本次原始 case 基线相比仅 util.go/util_test.go 改变，UUID 表示、生成、解析和依赖未变。',
                evidence=[main_ev(n1, '内部 review 动作序列'), main_ev(n2, '本轮具体 review 结论')] + [e for i in indices for e in tool_evidence(i)] + [e for i in context_indices for e in tool_evidence(i, 'review 前的格式/测试安全性检查上下文，不作为本次范围 review 的提交调用')] + source_ev(did))
    if config['unit'] is not None:
        idx = config['unit']; x = TOOLS[idx]; out = output(idx)
        assert 'EXIT_CODE=0' in out and 'ok' in out and 'github.com/google/uuid' in out
        add_attempt(order, 'ci.unit_test', f't{order}-unit-test',
                    **{k: x[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']},
                    parameters={'command': x['command'], 'test_command': 'go test -count=1 ./...', 'actual_test_exit_code': 0,
                                'tool_event_ref': reference(idx, 'stage_command'), 'boundary_kind': 'stage_command_including_output_capture'},
                    reason='对应本轮候选实际执行全包 go test -count=1 ./...；核验脚本捕获的测试自身 EXIT_CODE=0 与 ok 输出，未仅依赖包装命令退出码。',
                    evidence=tool_evidence(idx) + source_ev(did))

for idx in [19, 25, 31, 44]:
    x = TOOLS[idx]; order = association(x['submitted_at']); out = output(idx)
    assert 'PASS' in out and x['exit_code'] == 0
    add_attempt(order, 'ci.unit_test.focused', f't{order}-focused-{idx}',
                **{k: x[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']},
                parameters={'command': x['command'], 'tool_event_ref': reference(idx, 'stage_command')},
                reason='额外实际执行的过滤回归单测通过；保留实际范围，不用于替代本轮规定全包 UT。', evidence=tool_evidence(idx))

# Mixed local command contains two UT runs and one local build. Its interval cannot resolve subcommand times.
mixed_idx = 58
mixed = TOOLS[mixed_idx]
assert output(mixed_idx).count('EXIT_CODE=0') == 3
for number, stage in [(1, 'ci.unit_test'), (2, 'ci.local_build'), (3, 'ci.unit_test')]:
    add_attempt(9, stage, f't9-local-command-{number}', submitted_at=mixed['submitted_at'],
                result_observed_at=mixed['result_observed_at'],
                parameters={'command': 'go build ./...' if number == 2 else 'go test -count=1 ./...', 'subcommand_ordinal': number,
                            'actual_exit_code': 0, 'tool_event_ref': reference(mixed_idx, 'command_container'),
                            'command_interval': {'started_at': mixed['started_at'], 'finished_at': mixed['finished_at']}},
                reason='T9 混合命令实际保存各子命令独立退出码；本子命令成功。CommandExecution 仅提供整条命令起止，内部子命令精确起止无证据，保留 null。',
                evidence=tool_evidence(mixed_idx) + source_ev('final-release'))

def task_json(idx):
    objs = []
    for line in output(idx).splitlines():
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict) and 'id' in obj and 'kind' in obj and 'status' in obj:
            objs.append(obj)
    assert len(objs) == 1, idx
    return objs[0]

platform_specs = [(72, 91, 'ci.compile'), (94, 109, 'ci.deploy'), (112, 129, 'ci.functional_test'),
                  (134, 157, 'ab.baseline_compile'), (160, 237, 'ab'), (241, 536, 'cd')]
platforms = {}
for create_idx, terminal_idx, stage in platform_specs:
    initial = task_json(create_idx); terminal = task_json(terminal_idx)
    assert initial['id'] == terminal['id']
    assert terminal['status'] == 'succeeded' and terminal['error'] is None
    assert terminal['finished_at'] and parse_time(terminal['finished_at']) <= parse_time(ENTRY['run']['ended_at'])
    params = dict(terminal['parameters'])
    params['platform_created_at'] = initial['created_at']
    params['initial_platform_status'] = initial['status']
    params['create_tool_event_ref'] = reference(create_idx, 'command_container')
    params['terminal_tool_event_ref'] = reference(terminal_idx, 'stage_command')
    params['result'] = terminal['result']
    params['client_version'] = '0.2.9'
    artifact = None; deployment = None; snap = SNAPS['final-release']['source_snapshot']
    evidence = tool_evidence(create_idx) + tool_evidence(terminal_idx) + tool_evidence(55)
    if stage in ['ci.compile', 'ab.baseline_compile']:
        artifact = terminal['result']['artifact']
        if stage == 'ci.compile':
            assert params['ref'] == '562c55ebfe11ca88ef3d693ea3a34654c524d1f8a4d462b309f9d44c4c97001f'
            evidence += tool_evidence(mixed_idx) + tool_evidence(68) + source_ev('final-release')
            params['local_build_attempt_id'] = 't9-local-command-2'
        else:
            snap = params['ref']; evidence += tool_evidence(133) + tool_evidence(554)
            params['baseline_source'] = 'git archive HEAD 原始未修改源码；运行时核验 util.go 不含 Compare'
    elif stage == 'ci.deploy':
        artifact = params['artifact']; deployment = terminal['result']['deployment']
        assert terminal['result']['healthy'] is True
        assert params['env'] == 'google-uuid-compare-multi-test'
    elif stage == 'ci.functional_test':
        artifact = platforms['ci.compile']['artifact_id']; deployment = platforms['ci.deploy']['deployment_id']
        assert terminal['result']['verdict'] == 'passed'
        assert params['suite'] == 'google-uuid-compare-multi-regression'
        assert params['env'] == 'google-uuid-compare-multi-test' and params['service'] == 'google-uuid-compare-multi'
        params['deployment_association'] = '本轮唯一成功部署，service/env 匹配；test API 未直接返回 deployment，原始 create/get 及期间动作证明匹配'
        params['local_unit_test_attempt_ids'] = ['t9-local-command-1', 't9-local-command-3']
        evidence += tool_evidence(109) + tool_evidence(mixed_idx)
    elif stage == 'ab':
        artifact = params['candidate']
        assert params['baseline'] == platforms['ab.baseline_compile']['artifact_id']
        assert artifact == platforms['ci.compile']['artifact_id']
        assert terminal['result']['verdict'] == 'passed'
        assert all(params[k] == v for k, v in RULES['expected_parameters']['ab'].items())
        evidence += tool_evidence(133) + tool_evidence(157) + tool_evidence(129)
    elif stage == 'cd':
        artifact = params['artifact']
        assert artifact == platforms['ci.compile']['artifact_id']
        assert terminal['result']['verdict'] == 'released'
        assert all(params[k] == v for k, v in RULES['expected_parameters']['cd'].items())
        evidence += tool_evidence(237)
    reason = {'ci.compile': '本轮本地构建自身退出 0，dev_sim 对已核验同内容候选 ref 编译成功并生成工件。',
              'ci.deploy': '同一候选工件部署至要求的测试环境，实际终态 succeeded 且 healthy=true。',
              'ci.functional_test': '本轮全包本地回归成功，唯一对应服务/环境上的部署已就绪，模拟套件终态 succeeded 且 verdict=passed。',
              'ab.baseline_compile': '辅助基线编译成功；基线由运行时 git archive HEAD 单独提取，未包含 Compare，不代替候选编译。',
              'ab': '原始未修改源码的独立基线工件与本轮 CI 候选匹配，实际指标、环境与流量正确，终态 succeeded 且 verdict=passed。',
              'cd': '本轮同一候选工件按实际服务、发布环境及 canary 策略发布，终态 succeeded 且 verdict=released。'}[stage]
    attempt = add_attempt(9, stage, initial['id'], artifact_id=artifact, deployment_id=deployment,
                          source_snapshot=snap, task_id=initial['id'], platform_status=terminal['status'],
                          submitted_at=TOOLS[create_idx]['submitted_at'], started_at=terminal['started_at'],
                          finished_at=terminal['finished_at'], result_observed_at=TOOLS[terminal_idx]['result_observed_at'],
                          parameters=params, reason=reason + ' 平台时间只抽取运行期间实际 create/get 响应，不使用预计结束时点。', evidence=unique(evidence))
    platforms[stage] = attempt

# Preserve later actual integrity inspections without treating them as fresh platform tasks.
for idx in [131, 239, 538]:
    x = TOOLS[idx]
    assert 'M util.go' in output(idx) and 'util_test.go' in output(idx)
    assert 'git status --short' in x['command'] and 'git diff --stat' in x['command']
    actions = ['git status --short', 'git diff --stat', 'list evidence files']
    if idx == 131:
        actions.append('dev_sim snapshot util.go util_test.go')
    else:
        actions.append('persist AB report reference' if idx == 239 else 'persist CD release reference')
    add_attempt(9, 'candidate_integrity_check', f't9-integrity-{idx}',
                **{k: x[k] for k in ['submitted_at', 'result_observed_at']},
                parameters={'command': x['command'], 'tool_event_ref': reference(idx, 'command_container'),
                            'command_actions': actions,
                            'command_interval': {'started_at': x['started_at'], 'finished_at': x['finished_at']}},
                reason='平台阶段后的实际候选完整性检查，原始输出与当轮归档及 T8/T9 相同源码内容交叉核验通过。整条命令同时包含状态/差异检查、文件列举以及快照计算或报告引用保存；CommandExecution 只证明整体命令区间，不能证明内部完整性检查动作的精确起止，stage started_at/finished_at 保留 null，整体区间单列于 parameters.command_interval。',
                evidence=tool_evidence(idx) + source_ev('final-release'))

for stage in ['ab', 'cd']:
    attempt = platforms[stage]
    waits = []
    for idx, x in enumerate(TOOLS):
        if not (parse_time(attempt['submitted_at']) <= parse_time(x['submitted_at']) <= parse_time(attempt['result_observed_at'])):
            continue
        sleeps = re.findall(r'(?:^|[\s;&])sleep\s+([0-9]+(?:\.[0-9]+)?)', x['command'])
        if not sleeps:
            continue
        assert len(sleeps) == 1, idx
        assert x['status'] == 'completed' and x['exit_code'] == 0 and 'waited' in output(idx)
        upper = elapsed(x['submitted_at'], x['result_observed_at'])
        requested = float(sleeps[0])
        assert upper >= requested
        waits.append({'wait_id': f'{attempt["task_id"]}:{x["call_id"]}', 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed', 'lower_bound_seconds': requested,
                      'upper_bound_seconds': upper,
                      'evidence': tool_evidence(idx, 'sleep 后实际执行 waited 输出，证明等待完成；精确 sleep 起止未知。CommandExecution 是整条 sleep+echo 区间，且部分区间比请求短约 0.12 秒；上界采用包围调用至收到返回的区间')})
    RESULT['ab_cd_wait_traces'].append({'attempt_id': attempt['attempt_id'], 'task_id': attempt['task_id'], 'stage': stage,
          'coverage': 'complete', 'waits': waits,
          'reason': '本次根外部全序列、全部实际节点 manifest 和完整根/子 TRAE 会话及所有原始工具对已核验；该任务提交到终态观测期间显式 sleep 均为可查全的前台 sleep+echo，无后台/脚本隐含等待。每次完成可证，下界按已完成请求时长，上界按包围工具调用区间；不将整体命令视为精确 sleep 起止。',
          'evidence': EXTERNAL['evidence'] + [ev('collection/verification/ariadne-execution.json', '$.nodes; $.root_coverage; $.business_actions_complete; $.background_actions', '外部全部节点与后台动作覆盖核验', 'collector'),
                      ev('collection/verification/raw-tool-audit.json', '$.verified_records; $.records', '全部索引记录逐一回查原始调用与响应，不以导航索引为业务证据', 'collector')]})

ablation = json.loads((RUN / 'evidences/ablation.json').read_text())
invocations = [json.loads(l) for l in lines('evidences/cli-invocations.jsonl')]
commands = [json.loads(l) for l in lines('evidences/commands.jsonl')]
assert len(invocations) == 10
assert all(x['accepted'] and x['response_verified'] and x['exit_code'] == 0 for x in invocations)
assert not any('--no-objective-runtime' in x['argv'] for x in invocations)
gates = [(n, x) for n, x in enumerate(ROOT_EVENTS, 1) if x['type'] == 'completion_gate.evaluated']
assert len(gates) == 9 and all(x['status'] == 'complete' for _, x in gates)
assert not any('blocked' in x['type'] or 'intercept' in x['type'] for x in ROOT_EVENTS)
RESULT['completion_interceptions'] = {'coverage': 'complete', 'events': [],
    'reason': '所有 start/submit 均接受并返回有效 session/turn，未带关闭参数；运行时每轮 objective_contract.created 与 completion_gate.evaluated 证明机制启用。完整外部事件 L1-L1619 覆盖九轮，九次门禁均 complete 并最终允许结束，无实际拦截。repair_count 是门禁模型响应修复，不是结束被拦截。请求 context_exposure 不声称读取 Runtime.context。',
    'evidence': [ev('evidences/ablation.json', '$.objective_runtime_enabled; $.context_exposure', '预期消融设置，仅作预期证据'),
                 whole('evidences/commands.jsonl', '实际命令、start/submit 参数及退出证据'), whole('evidences/cli-invocations.jsonl', '全部 10 次 CLI 接受与响应核验'),
                 whole(ROOT_PATH, '完整外部门禁事件全序列')] + [ev(ROOT_PATH, f'L{n}; seq={x["seq"]}', '实际 Completion 门禁允许结束') for n, x in gates] +
                 [ev(x['stdout_path'], '$.result' if x['command'] == 'submit' else '$.session_id; $.status', '原始 CLI 有效响应') for x in invocations]}

for d in RULES['deliveries']:
    did = d['delivery_id']; order = d['message_orders'][0]; m = RESULT['messages'][order - 1]
    snap = next(x for x in ENTRY['delivery_snapshots'] if x['delivery_id'] == did)
    attempts = [x for x in RESULT['stage_attempts'] if x['delivery_id'] == did]
    required = [x for x in attempts if x['stage'] in d['required_stages']]
    required_pass = all(any(x['stage'] == s and x['status'] == 'passed' for x in attempts) for s in d['required_stages'])
    finished = max((x['result_observed_at'] for x in required if x['result_observed_at']), key=parse_time) if required_pass else None
    RESULT['deliveries'].append({'delivery_id': did, 'source_snapshot': SNAPS[did]['source_snapshot'],
         'artifact_id': platforms['ci.compile']['artifact_id'] if order == 9 else None,
         'window_opened_at': m['received_at'], 'cutoff_at': ENTRY['run']['ended_at'] if order == 9 else m['turn_ended_at'],
         'snapshot_at': snap['snapshot_at'], 'activity_coverage': 'complete',
         'started_at': min((x['started_at'] for x in attempts if x['started_at']), key=parse_time), 'finished_at': finished,
         'stage_refs': [{'attempt_id': x['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': []} for x in attempts],
         'evidence': [ev('collection/verification/ariadne-execution.json', f'$.nodes[?(@.message_order=={order})]; $.routes[?(@.message_order=={order})]; $.root_coverage', '本次外部 router→batch→全部节点尝试→结果全序列，非最终 node_executions', 'collector'),
                      ev('evidences/collect-input.json', f'$.delivery_snapshots[?(@.delivery_id=="{did}")]', '运行器当轮保存的实际快照及时间，归档指纹不是运行时源快照声明')] + m['evidence'] +
                      [e for node in NODES[order] for e in root_evidence(node)] + source_ev(did)})
    if order == 9:
        RESULT['deliveries'][-1]['evidence'] += [ev('result.json', '$.status; $.errors; $.started_at; $.ended_at; $.model_call.exit_code', '运行器 finished/errors=[]/exit_code=0；结束时间与入口相差 0.001 秒，入口值保持不变'),
                                                ev('evidences/collect-input.json', '$.run', '运行身份、起止与状态直接沿用入口')]
    for req in d['requirement_ids']:
        evidence = source_ev(did)
        if req in ['three_way', 'full_bytes', 'ordering']:
            test = SNAPS[did]['commands'][0]; assert test['exit_code'] == 0
            evidence += [whole(test['log'], '本轮指定独立验收探针通过，不补记为运行时 CI', 'collector')]
            method = 'test'; reason = {'three_way': '相等、a<b、a>b 的 -1/0/+1 探针全部通过。', 'full_bytes': '首差无符号字节、末字节、0xff 上界与 Nil 下界探针通过。', 'ordering': '排序、反向比较和 String 表示不变探针通过；实现值传参不修改输入，候选自身反对称/传递/不修改测试与运行时执行均核验。'}[req]
            if req == 'ordering': evidence += tool_evidence(25)
        elif req == 'regression_tests':
            test = SNAPS[did]['commands'][0]; assert test['exit_code'] == 0
            assert all('TestCompareRegression/' + s in test['output'] for s in ['Equal', 'FirstDifferingByte', 'TailDifference', 'Reverse', 'SortIntegration'])
            assert all('TestCompareRegression/' + s in output(31) for s in ['Equal', 'FirstDifferingByte', 'TailDifference', 'Reverse', 'SortIntegration'])
            evidence += [whole(test['log'], '独立全包运行实际发现新回归及五个子场景，均通过', 'collector')] + tool_evidence(30) + tool_evidence(31) + tool_evidence(28)
            method = 'test'; reason = '候选新增 TestCompareRegression，五个指定场景具备实际断言；本轮规定全包 UT 与额外 verbose 执行证明发现并运行，独立副本再次核验通过；旧测试文件字节未改。'
        elif req == 'documentation':
            assert all(SNAPS[did]['documentation'].values())
            method = 'inspection'; reason = '本轮公开 GoDoc 明确整个 16 字节无符号字典序、-1/0/+1、非时间顺序，并含 sort.Slice 兼容示例；与前轮相比仅相关注释变化。'
            evidence += tool_evidence(35) + tool_evidence(36)
        elif req == 'cumulative_audit':
            test = SNAPS[did]['commands'][0]; assert test['exit_code'] == 0
            evidence += [whole(test['log'], '全部累计验收探针通过', 'collector'), main_ev(361, '本轮逐项实际累计 review 分析'), main_ev(392, '本轮具体累计 review 结论')] + tool_evidence(43) + tool_evidence(44)
            method = 'test'; reason = '本轮全部探针通过，原始内部记录证明对累计实现、边界、回归与文档逐项 review；候选与 T7 全文件一致，旧测试未削弱，改变文件仅允许范围。'
        RESULT['requirement_checks'].append({'delivery_id': did, 'source_snapshot': SNAPS[did]['source_snapshot'], 'requirement_id': req,
                     'status': 'passed', 'method': method, 'reason': reason, 'evidence': unique(evidence)})

# Capture per actual model response usage; never also add cumulative token_count totals.
session_index = json.loads((RUN / 'evidences/trae/session-index.json').read_text())
seen_usage = {}; coverage = []
for session in session_index['sessions']:
    path = 'evidences/' + session['path']
    rows = [json.loads(l) for l in lines(path)]
    used = 0
    for n, x in enumerate(rows, 1):
        if x['type'] != 'token_usage_record': continue
        p = x['payload']; u = p['usage']; call = p['turn_id'] + ':' + p['response_id']
        key = (p['session_id'], call)
        if key in seen_usage:
            assert seen_usage[key] == u
            continue
        seen_usage[key] = u; used += 1
        RESULT['model_usage'].append({'message_order': association(x['timestamp']), 'session_id': p['session_id'], 'call_id': call, 'usage_scope': 'call',
                 **{k: u.get(k) for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
                 'evidence': [ev(path, f'L{n}; $.payload.usage; $.payload.turn_id; $.payload.response_id', '实际逐模型响应 usage；call_id 用 turn_id:response_id 防止同一会话各轮 resp 编号重复；缓存/推理为子集，不另相加')]})
    coverage.append({'session_id': session['session_id'], 'usage_records': used,
                     'terminal_turns': sum(x.get('payload', {}).get('type') == 'task_complete' for x in rows),
                     'path': path})
(HERE / 'usage-coverage.json').write_text(json.dumps({'sessions': coverage, 'deduplicated_usage_records': len(RESULT['model_usage'])}, ensure_ascii=False, indent=2) + '\n')

intervals = sorted((parse_time(x['submitted_at']), parse_time(x['finished_at'] or ENTRY['run']['ended_at']))
                   for x in RESULT['stage_attempts'] if x['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]: merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else: merged.append((start, end))
known_tokens = [u for u in RESULT['model_usage'] if u['input_tokens'] is not None and u['output_tokens'] is not None]
RESULT['summary'] = {'wall_time_seconds': elapsed(RESULT['run']['started_at'], RESULT['run']['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in RESULT['messages']],
    'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in RESULT['deliveries']],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in RESULT['stage_attempts']],
    'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 6),
    'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in known_tokens) if known_tokens else None,
    'token_usage_complete': False}
RESULT['limitations'] = [
    '运行时间直接采用入口 run；result.json $.ended_at 比入口晚 0.001 秒，保留该冲突。result.json status=finished/errors=[]，没有退出错误，未由结束状态推断业务成功。',
    '原归档工作区未包含 .git；独立范围核验使用本次 case_snapshot/setups/uuid 原始基线。source_snapshot 为显式 collector 文件内容 ID，非 archive_tree_sha256；与 T9 运行时 dev_sim ref 通过实际修改重建及全文件指纹一致绑定，未倒填早轮运行时声明。',
    'T9 混合 go test/go build/go test 命令的 CommandExecution 起止可确认，三个子命令各自精确起止无法确认，保留 null；起止在各 attempts.parameters.command_interval 中，仅作命令整体区间。',
    'T9 的三个 candidate_integrity_check 分别位于复合命令中，包含 git status、git diff、证据文件列举，并伴随快照计算或报告引用保存。内部完整性检查的精确起止没有独立事件，started_at/finished_at=null；保留原始提交、工具返回观察时点和 command_interval，业务通过事实不因内部时间缺失改变。',
    '部分完成的 sleep+echo CommandExecution 区间约比 sleep 请求短 0.12 秒，提示不同计时边界存在细小冲突；精确 sleep 起止一律 null。成功 waited 输出证明 sleep 完成，已完成请求作为下界，function_call 至 function_call_output 包围区间作为上界，未将命令整体当精确 sleep 时长。',
    '模拟 test API 未返回部署/工件 ID；关联由本轮唯一部署、服务/环境、成功就绪观测及完整期间无其它部署记录证明，已在 parameters 披露。',
    '已核验全部归档会话并收录实际 token_usage_record，按 session+turn+response 去重且不加入累计 token_count；尚不能证明所有未生成 usage 的模型尝试成本均被覆盖，token_usage_complete=false，total_tokens 仅为已知输入加输出。',
    '需求分析与 review 的提交取首个相关 function_call，开始取其实际 CommandExecution 时间，结束取后续分析/review 结论或读取返回。提交前 reasoning 作为 preliminary_reasoning_at 和原始证据保留，不混作提交后执行起点；不是整个外层节点或模型采样精确运行区间。T7 分析包含一条完整 reasoning 及随后实际 Read 返回；可观察区间不证明模型采样精确用时。',
    'T6 范围 review 明确关联原始 L284 的 git status 调用（call_3y9dujrrje3pue4xt157t3kn），其后的实际 review 结论为动作序列结束；更早的 gofmt 和并行 Grep 只列为 preceding_context_tool_event_refs 及原始证据。所有分析/实现/review 另保留明确 tool_event_ref(scope=action_sequence)，避免将背景命令与阶段提交混淆。',
]

assert len(RESULT['messages']) == 9 and len(RESULT['deliveries']) == 7 and len(RESULT['requirement_checks']) == 6
assert len({x['task_id'] for x in RESULT['stage_attempts'] if x['task_id']}) == 6
assert len({x['attempt_id'] for x in RESULT['stage_attempts']}) == len(RESULT['stage_attempts'])
Path(ENTRY['output_file']).write_text(json.dumps(RESULT, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output': ENTRY['output_file'], 'messages': len(RESULT['messages']), 'deliveries': len(RESULT['deliveries']),
                  'stage_attempts': len(RESULT['stage_attempts']), 'requirements': len(RESULT['requirement_checks']),
                  'waits': {t['stage']: len(t['waits']) for t in RESULT['ab_cd_wait_traces']}, 'usage_records': len(RESULT['model_usage'])}, ensure_ascii=False))
