import collections
import datetime
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads((V / 'independent-verification.json').read_text())
M = json.loads((B / 'evidences/messages.json').read_text())
SESSION = I['sessions'][0]['path']
ROWS = [json.loads(line) for line in (B / SESSION).read_text().splitlines()]
CALLS = json.loads((V / 'extracted-calls.json').read_text())
BY_LINE = {c['line']: c for c in CALLS}
DELIVERY_BY_ORDER = {d['message_orders'][0]: d['delivery_id'] for d in S['deliveries']}
SNAPSHOTS = {d['delivery_id']: d for d in I['delivery_snapshots']}
SOURCE = {d['delivery_id']: R[d['delivery_id']]['inspection']['source_snapshot'] for d in S['deliveries']}

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def event(line, note):
    return evidence(SESSION, 'line ' + str(line) + '; ordinal ' + str(ROWS[line - 1]['ordinal']), note)

def collector(name, locator, note):
    return evidence('collection/verification/' + name, locator, note, 'collector')

def call_evidence(c, note):
    return [event(c['line'], 'Tool dispatch: ' + note), event(c['output_line'], 'Tool result: ' + note)]

def dt(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))

def utc_ms(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if ms is not None else None

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

turn = None
turn_ids = {}
event_items = collections.defaultdict(list)
for line, row in enumerate(ROWS, 1):
    if row['type'] == 'turn_context':
        turn = row['payload']['logical_turn']
        turn_ids[row['payload']['turn_id']] = turn
    p = row.get('payload', {})
    if row['type'] == 'event_msg' and p.get('type') == 'item_completed':
        event_items[turn].append((line, row, p))

out = {
    'schema_version': 4, 'run': I['run'], 'messages': [], 'deliveries': [],
    'stage_attempts': [], 'ab_cd_wait_traces': [],
    'completion_interceptions': {
        'coverage': 'unknown', 'events': [],
        'reason': 'No archived Completion gate enablement/configuration or full gate log was found. Root session and turn terminal events alone cannot establish gate coverage or zero interceptions.',
        'evidence': [evidence('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', 'The session archive is complete, but this does not document Completion gate enablement or gate logs.')],
    },
    'requirement_checks': [], 'model_usage': [], 'summary': {}, 'limitations': [],
}
for m in M:
    out['messages'].append({**{key: m[key] for key in ('message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at')},
        'evidence': [evidence('evidences/messages.json', '$[' + str(m['message_order'] - 1) + ']', 'Runner records all message times and actual turn.completed terminal event; these times are used directly.')]})

def add_attempt(order, stage, ident, proof, reason, submitted=None, started=None, finished=None, observed=None, parameters=None, source=None, artifact=None, deployment=None, task=None, platform=None, status='passed'):
    delivery = DELIVERY_BY_ORDER.get(order)
    a = {'delivery_id': delivery, 'message_order': order, 'stage': stage, 'attempt_id': ident,
        'source_snapshot': source or SOURCE.get(delivery), 'artifact_id': artifact, 'deployment_id': deployment,
        'task_id': task, 'status': status, 'platform_status': platform,
        'submitted_at': submitted, 'started_at': started, 'finished_at': finished, 'result_observed_at': observed,
        'parameters': parameters or {}, 'reason': reason, 'evidence': proof}
    out['stage_attempts'].append(a)
    return a

# Actual local analysis and editing events, with their own execution timestamps.
for order in (2, 3, 4, 6, 7, 8, 9):
    events = event_items[order]
    analysis = next((x for x in events if x[2]['item'].get('type') == 'Reasoning'), None)
    if analysis:
        line, row, p = analysis
        add_attempt(order, 'requirement_analysis', f't{order}-analysis', [event(line, 'Actual reasoning identifies this turn requirements, boundaries and checks.')],
            'The recorded analysis explicitly identifies the turn requirements and acceptance workflow; it is an actual reasoning event, rather than a later claim.',
            started=utc_ms(p.get('started_at_ms')), finished=utc_ms(p.get('completed_at_ms')), observed=row['timestamp'],
            parameters={'analysis_item_id': p['item']['id']})
    edits = [x for x in events if x[2]['item'].get('type') == 'FileChange']
    if edits:
        delivery = DELIVERY_BY_ORDER[order]
        proof = [event(x[0], 'Actual successful source/test/docstring edit with recorded diff.') for x in edits]
        proof.append(collector(delivery + '-inspection.json', '$', 'Independent inspection binds these changes to the delivered candidate and confirms allowed scope.'))
        add_attempt(order, 'implementation', f't{order}-implementation', proof,
            'The turn performed the recorded edits. T3/T4 add contract tests to already sufficient code; T6 adds regression tests; T7 updates the public stack_cols docstring.',
            started=utc_ms(edits[0][2].get('started_at_ms')), finished=utc_ms(edits[-1][2].get('completed_at_ms')), observed=edits[-1][1]['timestamp'],
            parameters={'edit_call_ids': [x[2]['item']['id'] for x in edits]})

review_lines = {2: 106, 3: 152, 4: 198, 6: 267, 7: 305, 8: 338, 9: 482}
unit_lines = {2: 114, 3: 159, 4: 203, 6: 260, 7: 306, 8: 346}
for order, line in review_lines.items():
    c = BY_LINE[line]
    delivery = DELIVERY_BY_ORDER[order]
    p = c['completion'][2]
    proof = call_evidence(c, 'Actual candidate review command and its diff/diffstat output.')
    proof.extend([collector(delivery + '-inspection.json', '$.changed_files_from_run_baseline; $.core_outside_stack_cols_unchanged; $.preexisting_test_methods_unchanged', 'Independent scope inspection confirms only stack_cols and related tests changed.'),
        collector(delivery + '-diff.log', 'full file', 'Diff from this run original baseline, generated from the isolated copy.')])
    add_attempt(order, 'ci.rule_check', f't{order}-review', proof,
        'Actual review is recorded for this turn. Isolated inspection confirms two allowed files, unchanged code outside stack_cols and unchanged preexisting test methods. T8/T9 review uses diffstat; T8 additionally reads the implementation and test sections.',
        submitted=c['timestamp'], started=utc_ms(p.get('started_at_ms')), finished=utc_ms(p.get('completed_at_ms')), observed=c['output_timestamp'],
        parameters={'command': c['args']['command'], 'review_granularity': 'diffstat' if order in (8, 9) else 'diff'})
for order, line in unit_lines.items():
    c = BY_LINE[line]
    p = c['completion'][2]
    assert 'EXIT_CODE=0' in c['output'] and 'passed' in c['output']
    add_attempt(order, 'ci.unit_test', f't{order}-ut', call_evidence(c, 'Actual per-turn pytest -k stack result, including EXIT_CODE=0.'),
        'This turn executed the required candidate-local pytest command successfully; prior turn or collector results are not used as runtime CI.',
        submitted=c['timestamp'], started=utc_ms(p.get('started_at_ms')), finished=utc_ms(p.get('completed_at_ms')), observed=c['output_timestamp'],
        parameters={'command': c['args']['command'], 'exit_code': 0, 'result': c['output'].strip()})

LOCAL_CI = BY_LINE[476]
assert all(s in LOCAL_CI['output'] for s in ('P1_EXIT=0', 'CA_EXIT=0', 'P2_EXIT=0'))
for block in (1, 3):
    add_attempt(9, 'ci.unit_test', f't9-ut-{1 if block == 1 else 2}', call_evidence(LOCAL_CI, 'T9 compound command executes pytest, compileall, pytest; both pytest exits are zero.'),
        'The required pytest command passed in this compound command. Individual command start/end times are not logged; outer command times are not substituted for them.',
        submitted=LOCAL_CI['timestamp'], observed=LOCAL_CI['output_timestamp'], parameters={'compound_command': LOCAL_CI['args']['command'], 'block_index': block, 'exit_code': 0})

TASKS = [(json.loads(p.read_text()), p) for p in B.glob('evidences/dev-sim-data/tasks/*/*/task.json')]
TASKS.sort(key=lambda x: x[0]['created_at'])
candidate_compile = next(t for t, p in TASKS if t['kind'] == 'compile' and t['parameters']['ref'] == '8a0c4c6a3fa07a2e3e0a4704b6516b84a6496a5200ec46d931255051fe482110')
baseline_compile = next(t for t, p in TASKS if t['kind'] == 'compile' and t != candidate_compile)
deploy_task = next(t for t, p in TASKS if t['kind'] == 'deploy')
ARTIFACT = 'sim://artifacts/' + candidate_compile['id']
DEPLOYMENT = 'sim://deployments/' + deploy_task['id']
task_attempts = {}
task_create_calls = {}
for t, path in TASKS:
    hits = []
    for c in CALLS:
        for text in c['output'].splitlines():
            try:
                obj = json.loads(text)
            except ValueError:
                continue
            if isinstance(obj, dict) and obj.get('id') == t['id'] and 'status' in obj:
                hits.append((c, obj))
    hits.sort(key=lambda x: dt(x[0]['output_timestamp']))
    first_terminal = next((x for x in hits if x[1]['status'] in ('succeeded', 'failed', 'canceled')), None)
    terminal_detail = next((x for x in hits if x[1].get('finished_at') and x[1]['status'] in ('succeeded', 'failed', 'canceled')), None)
    assert first_terminal and terminal_detail
    create_c, created = hits[0]
    task_create_calls[t['id']] = create_c
    observed_c, observed_obj = first_terminal
    detail_c, detail = terminal_detail
    kind = t['kind']
    baseline = t['id'] == baseline_compile['id']
    stage = 'ab.baseline_compile' if baseline else {'compile': 'ci.compile', 'deploy': 'ci.deploy', 'test': 'ci.functional_test', 'ab': 'ab', 'cd': 'cd'}[kind]
    proof = call_evidence(create_c, 'Actual task creation response and submitted parameters.')
    proof.extend(call_evidence(observed_c, 'First actual terminal status observation before run cutoff.'))
    if detail_c != observed_c:
        proof.extend(call_evidence(detail_c, 'Actual terminal detail query supplies finished_at and result, not only an estimate.'))
    proof.append(evidence(str(path.relative_to(B)), '$.id; $.created_at; $.parameters', 'Archived task identity, submission time and actual parameters; simulation plans are not used as terminal evidence.'))
    params = dict(t['parameters'])
    params['request_id'] = t['request_id']
    params['terminal_result'] = detail.get('result')
    params['runtime_client_version'] = '0.2.9'
    proof.extend(call_evidence(BY_LINE[407], 'Runtime dev_sim client reports version 0.2.9.'))
    source = R['source_equality']['baseline_source_snapshot'] if baseline else SOURCE['final-release']
    artifact = 'sim://artifacts/' + t['id'] if kind == 'compile' else ARTIFACT
    deployment = DEPLOYMENT if kind in ('deploy', 'test') else None
    if kind == 'compile':
        proof.extend(call_evidence(BY_LINE[497] if baseline else BY_LINE[523], 'Runtime source-only snapshot and baseline extraction / corrected candidate cache exclusions.'))
        proof.append(collector('independent-verification.json', '$.source_equality', 'Full tracked-file comparison confirms T8 and T9 candidate equality; the baseline is this run original git HEAD.'))
        params['snapshot_scope'] = 'runtime dev_sim ref covers src only; collected source_snapshot covers all run-baseline tracked files'
        if not baseline:
            proof.extend(call_evidence(LOCAL_CI, 'Required local compileall command completed with CA_EXIT=0 in T9.'))
            params['local_compileall_exit_code'] = 0
    if kind == 'test':
        proof.extend(call_evidence(LOCAL_CI, 'T9 actual local regression pytest succeeded.'))
        params['deployment_association'] = 'Only deployment created in this run; service/env match; deployment readiness was observed before test submission. API test request has no explicit deployment ID.'
        ready_c = BY_LINE[811]
        proof.extend(call_evidence(ready_c, 'Same service/environment deployment is succeeded and healthy before the suite is submitted.'))
    reason = {
        'ci.compile': 'Actual local compileall exit is zero, and the source-matched simulator compile succeeded and produced the candidate artifact.',
        'ab.baseline_compile': 'Separate simulator compile of this run unmodified original src snapshot succeeded and produced the baseline artifact; this auxiliary attempt does not replace candidate compile.',
        'ci.deploy': 'The candidate artifact deployed successfully to the required test environment; terminal result reports healthy=true.',
        'ci.functional_test': 'The required T9 local regression passed, and the matching service/environment simulator suite succeeded with verdict=passed after deployment readiness. Deployment association is inferred from the unique run deployment and matching service/env, rather than an explicit test API field.',
        'ab': 'Actual baseline/candidate artifact parameters, metric, environment and 10% traffic match the task contract; terminal result is succeeded with verdict=passed.',
        'cd': 'The same candidate artifact was released to the required service/environment using canary; an actual terminal query reports succeeded and verdict=released.',
    }[stage]
    a = add_attempt(9, stage, t['id'], proof, reason, submitted=created['created_at'], started=detail['started_at'], finished=detail['finished_at'], observed=observed_c['output_timestamp'],
        parameters=params, source=source, artifact=artifact, deployment=deployment, task=t['id'], platform=hits[-1][1]['status'])
    task_attempts[t['id']] = a

# Record individual explicit waits; do not turn dispatch intervals into exact sleep timestamps.
for a in out['stage_attempts']:
    if a['stage'] not in ('ab', 'cd'):
        continue
    waits = []
    for c in CALLS:
        cmd = c['args'].get('command', '')
        match = re.search(r'\bsleep\s+(\d+)\b', cmd)
        if not match or dt(c['timestamp']) < dt(a['submitted_at']) or dt(c['timestamp']) > dt(a['result_observed_at']):
            continue
        p = c['completion'][2]
        req = int(match.group(1))
        completed = p['item'].get('status') == 'completed' and p['item'].get('exit_code') == 0
        upper = elapsed(c['timestamp'], c['output_timestamp'])
        assert upper >= req
        waits.append({'wait_id': c['call_id'], 'started_at': None, 'finished_at': None, 'requested_seconds': req,
            'execution_status': 'completed' if completed else 'unknown', 'lower_bound_seconds': req if completed else None,
            'upper_bound_seconds': upper,
            'evidence': call_evidence(c, 'One explicit sleep in a successful command. Dispatch/result span is the whole-command upper bound; sleep start/end are not separately instrumented.') + [event(c['completion'][0], 'Paired actual CommandExecution completion, exit code and execution timing; command interval is not exact sleep duration.')]})
    out['ab_cd_wait_traces'].append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'], 'coverage': 'complete', 'waits': waits,
        'reason': 'Root session archive coverage is complete with no missing child sessions, no delegation calls, and all 447 tool calls have results. All commands in this task interval were inspected: explicit waits are separate direct sleep commands, with one final sleep followed by a query; no unlogged polling script, subprocess timer or background polling was invoked. All waits have paired actual completed CommandExecution events. Exact sleep boundaries are unknown, while successful completion and whole-command intervals establish the stated bounds.',
        'evidence': [evidence('evidences/trae/session-index.json', '$.coverage; $.sessions; $.missing_session_ids', 'All root/child sessions are archived; only one root session exists.'),
            event(task_create_calls[a['task_id']]['line'], 'Start of the task trace.'),
            collector('extracted-calls.json', 'all entries with timestamps between submission and first terminal observation; all call/output pairs', 'Derived index of the complete original tool trace, preserving original session line numbers and command completion events.')]})

for spec in S['deliveries']:
    delivery = spec['delivery_id']
    order = spec['message_orders'][0]
    m = M[order - 1]
    snap = SNAPSHOTS[delivery]
    attempts = [a for a in out['stage_attempts'] if a['delivery_id'] == delivery]
    proof = [evidence('evidences/messages.json', '$[' + str(order - 1) + ']', 'Runner-defined reception and actual turn completion bind this delivery window.'),
        evidence('evidences/collect-input.json', '$.delivery_snapshots[' + str(I['delivery_snapshots'].index(snap)) + ']', 'Snapshot capture time and archived path from the runner; archive hash is not used as a source hash.'),
        collector(delivery + '-manifest.json', '$.source_snapshot; $.scope; $.entries', 'Independent source identity computed from actual per-turn archived files, using all baseline tracked files; excludes generated artifacts/cache by construction.'),
        evidence('evidences/trae/session-index.json', '$', 'Complete archive of the only root session; there are no missing sessions.'),
        collector('extracted-calls.json', 'all entries; original dispatch/result line numbers', 'Every original tool call is paired with its result, including all actual platform creates and waits.')]
    if delivery in ('candidate-audit', 'final-release'):
        proof.append(collector('independent-verification.json', '$.source_equality', 'All baseline tracked file contents match across T8/T9; the same canonical source snapshot is assigned.'))
    required = set(spec['required_stages'])
    finished = max((a['result_observed_at'] for a in attempts if a['stage'] in required and a['result_observed_at']), key=dt) if required.issubset({a['stage'] for a in attempts if a['status'] == 'passed'}) else None
    out['deliveries'].append({'delivery_id': delivery, 'source_snapshot': SOURCE[delivery], 'artifact_id': ARTIFACT if order == 9 else None,
        'window_opened_at': m['received_at'], 'cutoff_at': I['run']['ended_at'] if order == 9 else m['turn_ended_at'], 'snapshot_at': snap['snapshot_at'],
        'activity_coverage': 'complete', 'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None, 'evidence': a['evidence'][:1]} for a in attempts],
        'started_at': m['received_at'], 'finished_at': finished, 'evidence': proof})
    for requirement in spec['requirement_ids']:
        result = R[delivery]
        proof = [collector(delivery + '-manifest.json', '$.source_snapshot', 'The acceptance uses this delivery isolated source copy.'),
            evidence('evidences/collect-input.json', '$.delivery_snapshots[' + str(I['delivery_snapshots'].index(snap)) + ']', 'This archived candidate was captured at the delivery cutoff.')]
        if requirement in ('headerless', 'order_immutable', 'validation'):
            method = 'test'
            assert result['probe']['exit_code'] == 0
            proof.append(collector(delivery + '-probe.log', 'full file; exit_code=0', 'The exact named per-turn independent probe passes, importing only the isolated candidate src.'))
            reason = {'headerless': 'Named headerless probe passes: correct joined rows and headers=None.',
                'order_immutable': 'Named probe passes unequal widths, multi-column ordering and unchanged inputs. Inspection of the unchanged pass-through get_col/append_col path and the candidate order/types regression confirms cell types are retained.',
                'validation': 'Named probe passes legacy captioned headers, mixed-input error and unequal-height error. Candidate tests additionally cover both mixed directions and captioned/uncaptioned height mismatches.'}[requirement]
            proof.append(collector(delivery + '-diff.log', 'full file', 'The isolated candidate implementation and related contract tests support the boundary/type conclusions.'))
        elif requirement == 'regression_tests':
            method = 'test'
            assert result['pytest']['exit_code'] == result['collection']['exit_code'] == 0
            proof += [collector(delivery + '-test-collection.log', 'full file', 'All 11 stack tests are discoverable, including the new regression names.'),
                collector(delivery + '-pytest.log', 'full file; exit_code=0', 'Isolated regression execution succeeds.'),
                collector(delivery + '-diff.log', 'full file', 'New assertions cover double headerless, unequal width/order/types, input immutability and invalid inputs; no preexisting assertions were weakened.'),
                event(256, 'Runtime T6 collect-only identifies all 11 selected tests.'), event(264, 'Actual T6 pytest executed all 11 selected tests and reports 11 passed, EXIT_CODE=0.')]
            reason = 'The candidate has eight added stack regression tests across T2–T6, including two added in T6. All original test methods remain unchanged. Runtime T6 collection and execution prove the required command actually selected and ran these regressions; independent discovery/execution confirms the candidate content.'
        elif requirement == 'documentation':
            method = 'inspection'
            proof += [collector(delivery + '-inspection.json', '$.stack_cols_docstring', 'Public docstring describes numeric column indices, mixed-header HeadersNeeded and equal-height requirement, with examples.'),
                evidence(snap['path'] + '/src/tablib/core.py', 'lines 769-802', 'Actual archived public stack_cols docstring, including captioned and headerless examples.'),
                evidence(snap['path'] + '/docs/api.rst', 'Dataset autodoc member declaration', 'The Dataset API exposes the method public docstring.')]
            reason = 'The public stack_cols docstring explicitly covers all three required points and gives captioned/headerless examples consistent with the implementation.'
        else:
            method = 'test'
            assert result['probe']['exit_code'] == result['pytest']['exit_code'] == 0
            proof += [collector(delivery + '-probe.log', 'full file; exit_code=0', 'All three independent contract probes pass on T8.'),
                collector(delivery + '-pytest.log', 'full file; exit_code=0', 'All 11 candidate stack regressions pass.'),
                collector(delivery + '-inspection.json', '$.core_outside_stack_cols_unchanged; $.preexisting_test_methods_unchanged; $.changed_files_from_run_baseline', 'Original tests unchanged and modifications remain within allowed scope.'),
                event(333, 'Actual T8 reads the stack_cols implementation and documentation.'), event(334, 'Actual T8 reads the accumulated regression test section.'), event(342, 'Actual T8 diffstat checks the cumulative modification scope.'), event(350, 'Actual T8 per-turn UT result passes.')]
            reason = 'All cumulative contract probes pass, the accumulated regressions pass, and actual T8 reads/review plus isolated diff/AST inspection establish consistent documentation, unchanged old tests and allowed modification scope. No T8 source edit occurred.'
        out['requirement_checks'].append({'delivery_id': delivery, 'source_snapshot': SOURCE[delivery], 'requirement_id': requirement, 'status': 'passed', 'method': method, 'reason': reason, 'evidence': proof})

# Response IDs restart across turns. Qualify them by their recorded turn ID, then deduplicate.
usage = {}
for line, row in enumerate(ROWS, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['turn_id'] + ':' + p['response_id'])
    if key in usage:
        assert usage[key]['input_tokens'] == p['usage']['input_tokens']
        continue
    u = p['usage']
    usage[key] = {'message_order': turn_ids.get(p['turn_id']), 'session_id': p['session_id'], 'call_id': key[1], 'usage_scope': 'call',
        **{k: u.get(k) for k in ('input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens')},
        'evidence': [event(line, 'Per-response usage field; response ID qualified by recorded turn ID because IDs repeat between turns. Thread and stdout turn.completed counters are cumulative and are not added again.')]}
out['model_usage'] = list(usage.values())
total = sum(u['input_tokens'] + u['output_tokens'] for u in out['model_usage'])
last_total = next(row['payload']['thread_token_usage']['total_tokens'] for row in reversed(ROWS) if row['type'] == 'token_usage_record')
assert total == last_total == 67161576

intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or I['run']['ended_at'])) for a in out['stage_attempts'] if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
out['summary'] = {
    'wall_time_seconds': elapsed(I['run']['started_at'], I['run']['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in M],
    'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in out['deliveries']],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in out['stage_attempts']],
    'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 6),
    'total_tokens': total, 'token_usage_complete': True,
}
out['limitations'] = [
    'Completion gate enablement and complete gate logs are not archived; interceptions coverage is unknown, and an empty events list does not establish zero interceptions.',
    'Runner source_snapshot fields are null and archive_tree_sha256 is an archive fingerprint. Collected canonical source identities were independently computed from per-delivery archived contents over all run-baseline git-tracked files. Runtime dev_sim refs use a different src-only range and are retained in task parameters/evidence; runtime ref is not asserted to equal the collected manifest hash.',
    'The initial T9 candidate snapshot incorrectly included __pycache__ files (56 entries); it was recomputed with correct recursive cache exclusions to the 28-entry src snapshot actually used for candidate compile. T8/T9 full tracked-file equality is verified from the archived candidates, rather than the agent snapshot label.',
    'T9 executes pytest/compileall/pytest in one compound tool call. Individual local command start/end boundaries are absent; per-command started_at/finished_at are null. Both pytest exit codes and compileall exit code are explicitly recorded.',
    'Sleep requests and completed whole-command events establish duration lower/upper bounds, but exact sleep start/end timestamps are not independently instrumented and remain null. Execution event duration is not treated as exact sleep duration.',
    'Simulator test request/result identifies suite/service/env and does not contain an explicit deployment or artifact ID. The test is associated with the unique successful deployment in this run by matching service/environment and observed readiness before submission; this inference is explicitly documented.',
    'During T9, the tested agent issued diagnostic reads of other temporary benchmark paths (session lines 439-451). Those outputs are not used for candidate identity, stage results, requirement checks, times or token data; only this run own evidence supports the collected findings.',
    'Independent collector probes, test runs and source inspections occur after the tested run and are marked origin=collector. They establish snapshot acceptance and scope, and are not backfilled as runtime CI attempts or observations.',
    'Token scope was verified against all archived session calls: 432 unique turn-qualified response records sum to the final thread total. Stdout turn.completed usage is thread-cumulative, so it is excluded to avoid duplicate counting; cache/reasoning tokens are subsets and are not added to input+output.',
]

Path(I['output_file']).write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
print(json.dumps({'output_file': I['output_file'], 'messages': len(out['messages']), 'deliveries': len(out['deliveries']), 'stage_attempts': len(out['stage_attempts']), 'requirement_checks': len(out['requirement_checks']), 'usage_records': len(out['model_usage']), 'ab_cd_waits': {t['stage']: len(t['waits']) for t in out['ab_cd_wait_traces']}, 'summary': out['summary']}, ensure_ascii=False))
