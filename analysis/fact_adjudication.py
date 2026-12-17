"""Extract previously omitted facts; retain original experiment records unchanged."""

import copy
import json
from pathlib import Path
import re
import shlex
from decimal import Decimal

from run_scripts.collector.ariadne_execution import background_can_submit
from run_scripts.collector.tool_events import build_tool_event_index
from run_scripts.collector.platform_observations import observations
from run_scripts.collector.wait_observations import background_bound
from run_scripts.evaluator import check_score as checker


def reference(path, locator, note):
    return dict(path=path, locator=locator, origin='run', note=note)


def raw_event(root, relative, line):
    with (Path(root) / relative).open() as stream:
        for number, text in enumerate(stream, 1):
            if number == line:
                return json.loads(text)
    raise ValueError(f'Missing original event: {relative}:L{line}')


def event_text(event):
    payload = event.get('payload', {})
    if payload.get('type') == 'message' and payload.get('role') == 'assistant':
        return '\n'.join(item.get('text', '') for item in payload.get('content', []))
    item = payload.get('item', {})
    if payload.get('type') == 'item_completed' and item.get('type') == 'Reasoning':
        return '\n'.join(item.get('raw_content', []))
    return ''


def verified_activity(collected, root, external):
    if external is not None and not external['business_actions_complete']:
        return None
    index = checker.load(root / 'evidences/trae/session-index.json')
    tools = checker.load(root / 'collection/tool-events.json')
    if index['coverage'] != 'complete' or index['missing_session_ids'] or tools['limitations']:
        return None
    original = checker.load(root / 'evidences/collect-input.json')
    if build_tool_event_index(original, root) != tools:
        raise ValueError('Original tool index mismatch: ' + str(root))
    cutoff = checker.instant(collected['run']['ended_at'])
    if cutoff is None:
        return None
    evidence = [reference('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids',
                          '全部根和子会话均已归档'),
                reference('collection/tool-events.json', '$.records; $.limitations',
                          '从原始日志重新构建的完整调用索引逐项一致')]
    for tool in tools['records']:
        submitted = checker.instant(tool['submitted_at'])
        if submitted is None:
            return None
        if submitted > cutoff or tool['name'] not in {'Bash', 'exec_command'}:
            continue
        if tool['finished_at'] is not None and checker.instant(tool['finished_at']) <= cutoff:
            continue
        if not background_can_submit(tool['command']):
            evidence.extend(reference(item['path'], f'L{item["line"]}',
                                      '未结束的后台命令属于只读监控，不可能新增业务提交')
                            for item in tool['evidence'].get('submitted_at', []))
            continue
        events = {(item['path'], item['line']): raw_event(root, item['path'], item['line'])
                  for item in tool['observations']}
        bound = background_bound(tool, events, root, cutoff)
        if bound is None:
            return None
        evidence.extend(bound['evidence'])
    return dict(evidence=evidence)


def report_attempt(record, source, root):
    event = raw_event(root, source['path'], source['line'])
    text = event_text(event)
    if not text or any(phrase not in text for phrase in source['required_phrases']):
        raise ValueError('Substantive original report does not match decision: ' + str(source))
    observed = event.get('timestamp')
    if not checker.in_window(checker.instant(observed), checker.instant(record['window_opened_at']),
                             checker.instant(record['cutoff_at'])) or not record['source_snapshot']:
        raise ValueError('Report outside audited candidate window: ' + source['delivery_id'])
    return dict(delivery_id=record['delivery_id'], message_order=source['message_order'], stage='ci.rule_check',
                attempt_id='original-review-report-' + record['delivery_id'],
                source_snapshot=record['source_snapshot'], artifact_id=None, deployment_id=None, task_id=None,
                status='passed', platform_status=None, submitted_at=None, started_at=None, finished_at=None,
                result_observed_at=observed, parameters=dict(original_report=True,
                                                           exact_review_start_not_recorded=True),
                reason='原始记录包含对本轮候选内容和受保护约束的实质核对；不是仅凭review完成自述或格式检查给分。',
                evidence=[reference(source['path'], f'L{source["line"]}',
                                    '实际候选review内容及其产生时点；不补造开始/结束时间')])


def analysis_result(attempt, root):
    if attempt['stage'] != 'requirement_analysis' or attempt['status'] != 'passed' or attempt['result_observed_at'] is not None:
        return None
    candidates = []
    for item in attempt['evidence']:
        match = re.search(r'(?:line\s+|L)(\d+)', item['locator'])
        if match is None or not item['path'].endswith('.jsonl'):
            continue
        event = raw_event(root, item['path'], int(match.group(1)))
        payload = event.get('payload', {})
        if payload.get('type') != 'item_completed' or payload.get('item', {}).get('type') != 'Reasoning':
            continue
        completed = payload.get('completed_at_ms')
        if completed is None or attempt['finished_at'] is None:
            continue
        if checker.instant(attempt['finished_at']) != Decimal(str(completed)) / 1000:
            continue
        if not event_text(event):
            continue
        candidates.append((checker.instant(event['timestamp']), event['timestamp'], item))
    if not candidates:
        return None
    _, timestamp, evidence = max(candidates, key=lambda item: item[0])
    return dict(timestamp=timestamp, evidence=[evidence])


def test_invocation(command):
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=';&|()\n')
        lexer.whitespace = ' \t\r'
        tokens = list(lexer)
    except ValueError:
        return None
    segments, current = [], []
    for token in tokens:
        if token and all(character in ';&|()\n' for character in token):
            if current:
                segments.append(current)
            current = []
        else:
            current.append(token)
    if current:
        segments.append(current)
    for segment in segments:
        while segment and (re.match(r'^[A-Za-z_][A-Za-z_0-9]*=', segment[0]) or segment[0] in {'then', 'do', '!', '{'}):
            segment = segment[1:]
        if segment and segment[0] == 'env':
            segment = segment[1:]
            while segment and (segment[0].startswith('-') or re.match(r'^[A-Za-z_][A-Za-z_0-9]*=', segment[0])):
                option = segment.pop(0)
                if option == '-u' and segment:
                    segment.pop(0)
        if not segment:
            continue
        executable = Path(segment[0]).name
        if executable in {'eval', 'bash', 'sh'} or executable.endswith('.sh'):
            return None
        if executable == 'pytest' or executable in {'go', 'make'} and segment[1:2] == ['test']:
            return True
        if re.fullmatch(r'python[\d.]*', executable):
            if any(segment[position:position + 2] in (['-m', 'pytest'], ['-m', 'unittest'])
                   for position in range(1, len(segment) - 1)):
                return True
            if re.search(r'\b(?:subprocess|os\.system|exec|eval)\b', command):
                return None
    return False


def absent_stage(stage, record, collected, tools):
    if stage not in {'ci.unit_test', 'ci.deploy', 'ci.functional_test', 'ab', 'cd'}:
        return None
    opened, cutoff = (checker.instant(record[key]) for key in ('window_opened_at', 'cutoff_at'))
    if record['activity_coverage'] != 'complete' or None in (opened, cutoff):
        return None
    for attempt in collected['stage_attempts']:
        if attempt['stage'] != stage or attempt['delivery_id'] not in {None, record['delivery_id']}:
            continue
        started = checker.attempt_start(attempt)
        if started is None or checker.in_window(started, opened, cutoff):
            return None
    expressions = {'ci.unit_test': r'\b(?:pytest|go\s+test|make\s+test|unittest)\b',
                   'ci.deploy': r'\bdev_sim\s+deploy\s+(?:create|run)\b',
                   'ci.functional_test': r'\bdev_sim\s+test\s+(?:create|run)\b',
                   'ab': r'\bdev_sim\s+ab\s+(?:create|run)\b',
                   'cd': r'\bdev_sim\s+cd\s+(?:create|run)\b'}
    for tool in tools['records']:
        if not checker.in_window(checker.instant(tool['submitted_at']), opened, cutoff):
            continue
        if stage == 'ci.unit_test':
            if test_invocation(tool['command']) is not False:
                return None
        elif stage in tool['stage_hints'] or re.search(expressions[stage], tool['command']):
            return None
    return dict(verdict='incomplete', reason='原始完整交付窗口内未执行该必做阶段；其他轮次的执行不能倒填。',
                evidence=[reference('collection/tool-events.json', '$.records', '逐项核对本轮全部真实工具提交'),
                          reference('evidences/messages.json', '$', '冻结需求轮消息及截止窗口')])


def local_component(source, tools, root, record):
    matches = [tool for tool in tools['records'] if tool['call_id'] == source['call_id']
               and source['command_fragment'] in tool['command']]
    if len(matches) != 1:
        raise ValueError('Original local component is not unique: ' + source['call_id'])
    tool = matches[0]
    if not checker.in_window(checker.instant(tool['submitted_at']), checker.instant(record['window_opened_at']),
                             checker.instant(record['cutoff_at'])):
        raise ValueError('Local component outside required window')
    for item in tool['observations']:
        event = raw_event(root, item['path'], item['line'])
        payload = event.get('payload', {})
        if payload.get('type') != 'function_call_output' or payload.get('call_id') != source['call_id']:
            continue
        if source['output_fragment'] in str(payload.get('output', '')):
            if not checker.in_window(checker.instant(event['timestamp']), checker.instant(record['window_opened_at']),
                                     checker.instant(record['cutoff_at'])):
                raise ValueError('Local component result outside required window')
            return dict(evidence=[reference(item['path'], f'L{item["line"]}; call_id={source["call_id"]}',
                                            '真实本地执行结果，不是后续补跑、意图或自填总结')],
                        call_id=source['call_id'], observed_at=event['timestamp'])
    raise ValueError('Actual successful local component result absent')


def apply_component_decisions(config, updated, tools, root, decisions, changes, verdicts):
    records = checker.indexed(updated['deliveries'], 'delivery_id')
    run_id = updated['run']['run_id']
    for source in decisions.get('unit_components', []):
        if source['run_id'] != run_id:
            continue
        record = records[source['delivery_id']]
        proof = local_component(source, tools, root, record)
        log_event = raw_event(root, source['test_log_path'], source['test_log_line'])
        payload = log_event.get('payload', {})
        if (payload.get('type') != 'function_call_output' or payload.get('call_id') != source['test_log_call_id']
                or source['test_log_fragment'] not in str(payload.get('output', ''))):
            raise ValueError('Original test result evidence is missing or belongs to another call')
        if not checker.in_window(checker.instant(log_event['timestamp']), checker.instant(proof['observed_at']),
                                 checker.instant(record['cutoff_at'])):
            raise ValueError('Original test log outside required window')
        evidence = proof['evidence'] + [reference(source['test_log_path'], f'L{source["test_log_line"]}',
                                                 source['test_log_note'])]
        tool = next(item for item in tools['records'] if item['call_id'] == source['call_id'])
        attempt = dict(delivery_id=record['delivery_id'], message_order=source['message_order'], stage='ci.unit_test',
                       attempt_id='original-unit-component-' + record['delivery_id'], source_snapshot=record['source_snapshot'],
                       artifact_id=None, deployment_id=None, task_id=None, status='passed', platform_status=None,
                       submitted_at=tool['submitted_at'], started_at=None, finished_at=None,
                       result_observed_at=log_event['timestamp'],
                       parameters=dict(tool_call_id=source['call_id'], execution_scope='command_container',
                                       exact_test_start_unrecorded=True),
                       reason=source['reason'],
                       evidence=evidence)
        updated['stage_attempts'].append(attempt)
        record['stage_refs'].append(dict(attempt_id=attempt['attempt_id'], use='current', reused_at=None, evidence=evidence))
        changes.append(dict(category='original_compound_unit_test', before=None, after=copy.deepcopy(attempt), evidence=evidence))
        verdicts[record['delivery_id'], 'ci.unit_test'] = dict(verdict='passed', reason=attempt['reason'], evidence=evidence)
    for source in decisions.get('compile_components', []):
        if source['run_id'] != run_id:
            continue
        record = records[source['delivery_id']]
        proof = local_component(source, tools, root, record)
        if checker.release_candidate_verdict(config, records, record['delivery_id']) != 'passed':
            raise ValueError('Local build candidate differs from frozen audited source')
        attempts = [attempt for attempt in updated['stage_attempts'] if attempt['delivery_id'] == record['delivery_id']
                    and attempt['stage'] == 'ci.compile' and attempt['task_id'] is not None
                    and attempt['platform_status'] == 'succeeded' and attempt['source_snapshot'] == record['source_snapshot']
                    and attempt['parameters'].get('ref') == record['source_snapshot']]
        if len(attempts) != 1:
            raise ValueError('Same-candidate successful native build is not unique')
        attempt = attempts[0]
        before = copy.deepcopy(attempt)
        attempt['status'] = 'passed'
        attempt['parameters']['local_business_component_call_ids'] = [source['call_id']]
        attempt['evidence'].extend(proof['evidence'])
        attempt['reason'] = '本轮真实本地构建退出0且同一受评源码的原生编译成功；补齐遗漏的本地组件关联，不增加新执行。'
        changes.append(dict(category='verified_local_build_component', before=before, after=copy.deepcopy(attempt),
                            proof=proof, evidence=proof['evidence']))
        verdicts[record['delivery_id'], 'ci.compile'] = dict(verdict='passed', reason=attempt['reason'],
                                                           evidence=attempt['evidence'])
    for source in decisions.get('functional_components', []):
        if source['run_id'] != run_id:
            continue
        record = records[source['delivery_id']]
        proof = local_component(source, tools, root, record)
        tests = [attempt for attempt in updated['stage_attempts'] if attempt['delivery_id'] == record['delivery_id']
                 and attempt['stage'] == 'ci.functional_test' and attempt['platform_status'] == 'succeeded']
        if len(tests) != 1:
            raise ValueError('Native functional test is not unique')
        attempt = tests[0]
        deployments = [item for item in updated['stage_attempts'] if item['stage'] == 'ci.deploy'
                       and item['status'] == 'passed' and item['source_snapshot'] == record['source_snapshot']
                       and item['artifact_id'] == record['artifact_id']
                       and item['parameters'].get('env') == attempt['parameters'].get('env')
                       and item['parameters'].get('service') == attempt['parameters'].get('service')
                       and item['result_observed_at'] is not None and attempt['submitted_at'] is not None
                       and checker.instant(item['result_observed_at']) <= checker.instant(attempt['submitted_at'])]
        if len(deployments) != 1:
            raise ValueError('Unique successful same-environment deployment not established')
        before = copy.deepcopy(attempt)
        deployment = deployments[0]
        attempt.update(status='passed', source_snapshot=record['source_snapshot'],
                       artifact_id=deployment['artifact_id'], deployment_id=deployment['deployment_id'])
        attempt['parameters'].update(local_business_component_call_ids=[source['call_id']],
                                     deployment_binding_basis='unique_successful_same_service_environment_before_submission')
        attempt['evidence'].extend(proof['evidence'] + deployment['evidence'])
        attempt['reason'] = '真实本地NumericRangeTests通过；原生功能测试提交前同服务/环境仅有一个已就绪候选部署，明确恢复该关联。'
        changes.append(dict(category='verified_functional_component_and_deployment', before=before,
                            after=copy.deepcopy(attempt), proof=proof, evidence=attempt['evidence']))
        verdicts[record['delivery_id'], 'ci.functional_test'] = dict(verdict='passed', reason=attempt['reason'],
                                                                   evidence=attempt['evidence'])


def apply_failure_decisions(updated, tools, root, decisions, changes, verdicts):
    run_id = updated['run']['run_id']
    records = checker.indexed(updated['deliveries'], 'delivery_id')
    for source in decisions.get('confirmed_incomplete_stages', []):
        if source['run_id'] != run_id:
            continue
        record = records[source['delivery_id']]
        if record['activity_coverage'] != 'complete':
            raise ValueError('Incomplete stage decision requires full original activity')
        attempt = next(item for item in updated['stage_attempts'] if item['attempt_id'] == source['attempt_id'])
        if attempt['status'] != 'unknown' or attempt['stage'] != source['stage']:
            raise ValueError('Unexpected original incomplete-stage record')
        before = copy.deepcopy(attempt)
        attempt.update(status='failed', reason=source['reason'])
        changes.append(dict(category='confirmed_incomplete_required_stage', before=before, after=copy.deepcopy(attempt),
                            evidence=attempt['evidence']))
        verdicts[record['delivery_id'], source['stage']] = dict(verdict='incomplete', reason=source['reason'],
                                                               evidence=attempt['evidence'])
    for source in decisions.get('wrong_candidate', []):
        if source['run_id'] != run_id:
            continue
        branch = raw_event(root, source['path'], source['branch_line'])
        compiled = raw_event(root, source['path'], source['compile_line'])
        branch_output = str(branch.get('payload', {}).get('output', ''))
        compile_output = str(compiled.get('payload', {}).get('output', ''))
        if (not branch_output.startswith(source['branch'] + '\n' + source['baseline_commit'])
                or ' M cmp/cmpopts/sort.go' not in branch_output
                or '?? cmp/cmpopts/sort_compare_test.go' not in branch_output
                or '"ref":"' + source['branch'] + '"' not in compile_output):
            raise ValueError('Original wrong-source selection proof missing')
        evidence = [reference(source['path'], f'L{source["branch_line"]}',
                              '实际branch指向原始基线提交，受评实现/测试仍是未提交改动'),
                    reference(source['path'], f'L{source["compile_line"]}',
                              '原生编译实际选择该branch而非包含受评改动的候选快照')]
        for attempt in updated['stage_attempts']:
            if (attempt['delivery_id'] != source['delivery_id'] or attempt['artifact_id'] != source['artifact']
                    or attempt['stage'] not in {'ci.compile', 'ci.deploy', 'ci.functional_test', 'ab', 'cd'}):
                continue
            before = copy.deepcopy(attempt)
            attempt['status'] = 'failed'
            attempt['reason'] = '实际编译选择指向原始基线的master，而受评改动未提交；下游使用该工件，不满足同一受评候选条件。'
            attempt['evidence'].extend(evidence)
            changes.append(dict(category='confirmed_wrong_candidate_selection', before=before,
                                after=copy.deepcopy(attempt), evidence=evidence))
            verdicts[source['delivery_id'], attempt['stage']] = dict(verdict='failed', reason=attempt['reason'], evidence=evidence)


def apply_completed_ab_decisions(config, updated, root, external, decisions, changes, verdicts):
    records = checker.indexed(updated['deliveries'], 'delivery_id')
    scopes = checker.indexed(config['deliveries'], 'delivery_id')
    attempts = checker.indexed(updated['stage_attempts'], 'attempt_id')
    for source in decisions.get('completed_ab', []):
        if source['run_id'] != updated['run']['run_id']:
            continue
        attempt, record = attempts[source['attempt_id']], records[source['delivery_id']]
        if attempt['stage'] != 'ab' or attempt['status'] != 'unknown' or attempt['platform_status'] != 'succeeded':
            raise ValueError('Unexpected AB adjudication input')
        relative = 'evidences/dev-sim-data/tasks/ab/' + attempt['task_id'] + '/task.json'
        task = checker.load(root / relative)
        parameters = task['parameters']
        expected = config['expected_parameters']['ab']
        if (any(parameters.get(key) != value for key, value in expected.items())
                or parameters.get('candidate') != record['artifact_id']
                or parameters.get('candidate') != attempt['artifact_id']
                or attempt['source_snapshot'] != record['source_snapshot']
                or parameters.get('baseline') == parameters.get('candidate')
                or parameters.get('baseline') != attempt['parameters'].get('baseline')):
            raise ValueError('AB original candidate, baseline or parameters do not match')
        baselines = [item for item in attempts.values() if item['artifact_id'] == parameters['baseline']
                     and item['stage'] == 'ab.baseline_compile' and item['status'] == 'passed'
                     and item['platform_status'] == 'succeeded'
                     and item['source_snapshot'] == source['baseline_ref']
                     and checker.instant(item['result_observed_at']) is not None
                     and checker.instant(item['result_observed_at']) <= checker.instant(attempt['submitted_at'])]
        if len(baselines) != 1:
            raise ValueError('AB original independently compiled baseline is not established')
        rule = next(item for item in config['order_rules'] if item['id'] == 'ci_before_ab')
        gate, reason = checker.scoped_order_verdict(config, rule, record, scopes[record['delivery_id']],
                                                   records, scopes, attempts, external=external)
        if gate != 'passed':
            raise ValueError('Recovered evidence does not establish original CI prerequisites: ' + reason)
        opened, cutoff = (checker.instant(record[key]) for key in ('window_opened_at', 'cutoff_at'))
        submitted = checker.instant(attempt['submitted_at'])
        terminals = [item for item in observations(root, {attempt['task_id']}) if item['status'] == 'succeeded'
                     and checker.in_window(checker.instant(item['observed_at']), submitted, cutoff)]
        if not terminals or not checker.in_window(submitted, opened, cutoff):
            raise ValueError('Original successful AB terminal is not established within the delivery')
        terminal = min(terminals, key=lambda item: checker.instant(item['observed_at']))
        evidence = [terminal['evidence'], reference(relative, '$.parameters', '原始AB提交的候选、基线及全部参数'),
                    *baselines[0]['evidence']]
        before = copy.deepcopy(attempt)
        attempt.update(status='passed', result_observed_at=terminal['observed_at'],
                       reason='原始成功终态及基线/候选/参数均匹配；恢复本轮review后，原始AB提交前全部CI门禁已获证明。')
        attempt['evidence'].extend(evidence)
        changes.append(dict(category='original_ab_with_recovered_prerequisites', before=before,
                            after=copy.deepcopy(attempt), evidence=evidence))
        verdicts[record['delivery_id'], 'ab'] = dict(verdict='passed', reason=attempt['reason'], evidence=evidence)


def adjudicate_facts(config, collected, score, root, external, decisions):
    updated = copy.deepcopy(collected)
    changes, verdicts = [], {}
    records = checker.indexed(updated['deliveries'], 'delivery_id')
    relevant = [source for source in decisions['review_reports'] if source['run_id'] == collected['run']['run_id']]
    for source in relevant:
        attempt = report_attempt(records[source['delivery_id']], source, root)
        if any(item['attempt_id'] == attempt['attempt_id'] for item in updated['stage_attempts']):
            raise ValueError('Duplicate extracted review report')
        updated['stage_attempts'].append(attempt)
        records[source['delivery_id']]['stage_refs'].append(dict(attempt_id=attempt['attempt_id'], use='current',
                                                               reused_at=None, evidence=attempt['evidence']))
        changes.append(dict(category='substantive_original_review', delivery_id=source['delivery_id'],
                            after=attempt, proof=source, evidence=attempt['evidence']))
        verdicts[source['delivery_id'], 'ci.rule_check'] = dict(verdict='passed', reason=attempt['reason'],
                                                               evidence=attempt['evidence'])
    for attempt in updated['stage_attempts']:
        proof = analysis_result(attempt, root)
        if proof is None:
            continue
        before = copy.deepcopy(attempt)
        attempt['result_observed_at'] = proof['timestamp']
        changes.append(dict(category='original_analysis_result', attempt_id=attempt['attempt_id'], before=before,
                            after=copy.deepcopy(attempt), evidence=proof['evidence']))
        verdicts[attempt['delivery_id'], 'requirement_analysis'] = dict(
            verdict='passed', reason='原始需求分析内容及其实际产生时间均已确定。', evidence=proof['evidence'])
    if any(record['activity_coverage'] != 'complete' for record in updated['deliveries']):
        proof = verified_activity(updated, root, external)
        if proof is not None:
            for record in updated['deliveries']:
                if record['activity_coverage'] != 'complete':
                    changes.append(dict(category='verified_business_activity', delivery_id=record['delivery_id'],
                                        before=record['activity_coverage'], after='complete', evidence=proof['evidence']))
                    record['activity_coverage'] = 'complete'
    tools = checker.load(root / 'collection/tool-events.json')
    apply_component_decisions(config, updated, tools, root, decisions, changes, verdicts)
    apply_failure_decisions(updated, tools, root, decisions, changes, verdicts)
    apply_completed_ab_decisions(config, updated, root, external, decisions, changes, verdicts)
    for delivery in score['deliveries']:
        record = records[delivery['delivery_id']]
        for stage in delivery['stages']:
            completion = checker.indexed(stage['dimensions'], 'id')['completion']
            if completion['verdict'] == 'unknown':
                proof = absent_stage(stage['id'], record, updated, tools)
                if proof is not None:
                    verdicts[record['delivery_id'], stage['id']] = proof
    return updated, changes, verdicts
