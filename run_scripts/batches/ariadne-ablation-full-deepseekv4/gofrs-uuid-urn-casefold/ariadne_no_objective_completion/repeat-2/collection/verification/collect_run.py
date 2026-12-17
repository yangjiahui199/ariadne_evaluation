"""Collect only archived facts from this run; never execute archived commands."""
import collections
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
E = json.loads((B / 'collection/tool-events.json').read_text())['records']
D = json.loads(Path(I['ariadne_execution_file']).read_text())
DELIVERY = S['deliveries'][0]['delivery_id']
SOURCE = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot']
BASELINE = json.loads((B / 'evidences/dev-flow/worktree/baseline.json').read_text())['baseline_source_snapshot']
ARTIFACT = 'sim://artifacts/compile_4714ce8c3b546658ceb289b4a19870c2'
DEPLOYMENT = 'sim://deployments/deploy_5e96817cd17a63b5289a356ef9704ddc'
RAW = {}
AUDIT = {'tool_events': [], 'platform_tasks': [], 'usage_sessions': [], 'cli_invocations': []}

def raw(path):
    if path not in RAW:
        RAW[path] = [json.loads(l) for l in (B / path).read_text().splitlines()]
    return RAW[path]

def evidence(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def whole(path, note, origin='run'):
    return evidence(path, '$' if str(path).endswith('.json') else 'entire file', note, origin)

def line_ev(path, line, note):
    return evidence(path, 'L' + str(line), note)

def utc(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def seconds(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None

def event(i):
    e = copy.deepcopy(E[i])
    ref = e['evidence']['submitted_at'][0]
    call = raw(ref['path'])[ref['line'] - 1]
    p = call['payload']
    assert p['type'] == 'function_call' and p['call_id'] == e['call_id']
    assert p['internal_chat_message_metadata_passthrough']['turn_id'] == e['turn_id']
    assert p['name'] == e['name']
    e['submitted_at'] = call['timestamp']
    intervals = []
    for n, r in enumerate(raw(ref['path']), 1):
        q = r.get('payload', {})
        if r.get('type') == 'event_msg' and q.get('type') == 'item_completed' and q.get('item', {}).get('id') == e['call_id']:
            if q.get('started_at_ms') is not None and q.get('completed_at_ms') is not None:
                e['started_at'] = utc(q['started_at_ms'])
                e['finished_at'] = utc(q['completed_at_ms'])
                intervals.append(n)
                e['evidence']['started_at'] = [{'path': ref['path'], 'line': n}]
                e['evidence']['finished_at'] = [{'path': ref['path'], 'line': n}]
    # CommandExecution may have a generated id; the index supplies its raw location.
    if not intervals and e['evidence'].get('started_at'):
        cr = e['evidence']['started_at'][0]
        q = raw(cr['path'])[cr['line'] - 1]['payload']
        assert q.get('type') == 'item_completed' and q['item']['type'] == 'CommandExecution'
        assert q['item']['command'] == e['command']
        assert q['turn_id'] == e['turn_id']
        e['started_at'], e['finished_at'] = utc(q['started_at_ms']), utc(q['completed_at_ms'])
        intervals.append(cr['line'])
    outs = []
    for cr in e['evidence'].get('result_observed_at', []):
        r = raw(cr['path'])[cr['line'] - 1]
        assert r['payload']['type'] == 'function_call_output'
        assert r['payload']['call_id'] == e['call_id']
        outs.append((cr, r))
    assert outs
    e['result_observed_at'] = outs[-1][1]['timestamp']
    e['output'] = '\n'.join(str(r['payload'].get('output', '')) for cr, r in outs)
    e['args'] = json.loads(p['arguments'])
    AUDIT['tool_events'].append({'index': i, 'session_id': e['session_id'], 'turn_id': e['turn_id'],
                                'call_id': e['call_id'], 'raw_function_call': ref,
                                'execution_event_lines': intervals,
                                'submitted_at': e['submitted_at'], 'started_at': e['started_at'],
                                'finished_at': e['finished_at'], 'result_observed_at': e['result_observed_at']})
    return e

def ev_for(e, note):
    refs = set()
    result = []
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        for r in e['evidence'].get(key, []):
            pair = (r['path'], r['line'])
            if pair not in refs:
                refs.add(pair)
                result.append(line_ev(*pair, note + '; ' + key))
    return result

def toolref(e, scope):
    return {k: e[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}

def interval(e):
    return {k: e[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}

ATTEMPTS = []
def attempt(stage, aid, status='passed', source=SOURCE, **kw):
    a = {'delivery_id': DELIVERY, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': status, 'platform_status': None, 'submitted_at': None, 'started_at': None,
         'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': 'See cited business evidence.',
         'evidence': []}
    a.update(kw)
    ATTEMPTS.append(a)
    return a

def local(i, stage, suffix='', status='passed', scope='stage_command', source=SOURCE, reason='', extras=None):
    e = event(i)
    aid = 'local-' + e['call_id'] + ('-' + suffix if suffix else '')
    params = {'tool_event_ref': toolref(e, scope), 'command': e['command'], 'command_interval': interval(e),
              'shell_exit_code': e['exit_code']}
    if extras:
        params.update(extras)
    if scope == 'command_container':
        params['time_note'] = 'Only the entire command interval is measured; internal subcommand start/end are not archived.'
    return attempt(stage, aid, status, source, submitted_at=e['submitted_at'],
                   started_at=e['started_at'] if scope == 'stage_command' else None,
                   finished_at=e['finished_at'] if scope == 'stage_command' else None,
                   result_observed_at=e['result_observed_at'], parameters=params,
                   reason=reason, evidence=ev_for(e, reason))

# Raw CLI acceptance and terminal response verification.
cli_path = 'evidences/cli-invocations.jsonl'
CLI = [json.loads(l) for l in (B / cli_path).read_text().splitlines()]
commands = [json.loads(l) for l in (B / 'evidences/commands.jsonl').read_text().splitlines()]
assert len(CLI) == 2 and {c['command'] for c in CLI} == {'start', 'submit'}
for n, c in enumerate(CLI, 1):
    assert '--no-objective-runtime' in c['cli_options'] and c['accepted'] and c['response_verified']
    response = json.loads((B / c['stdout_path']).read_text())
    if c['command'] == 'start':
        assert response['command'] == 'start' and response['session_id'] == c['session_id'] and response['status'] == 'idle'
    else:
        assert response['command'] == 'submit' and response['result']['status'] == 'success'
        assert response['result']['session_id'] == c['session_id']
        assert response['result']['turn']['turn_id'] == D['routes'][0]['turn_id']
        assert any(o['kind'] == 'final' for o in response['result']['outputs'])
    AUDIT['cli_invocations'].append({'line': n, 'command': c['command'], 'session_id': c['session_id'],
                                     'exit_code': c['exit_code'], 'accepted': c['accepted'],
                                     'stdout_path': c['stdout_path'], 'raw_response_verified': True})
actual_cli = [c for c in commands if c.get('argv', [])[:2] in [['ariadne', 'start'], ['ariadne', 'submit']]]
assert len(actual_cli) == 2
assert all('--no-objective-runtime' in c['argv'] for c in actual_cli)
assert json.loads((B / 'evidences/ablation.json').read_text())['objective_runtime_enabled'] is False

# Actual workflow preparation is retained as an auxiliary, unscored stage.
prepare_install = event(11)
prepare_actions = [event(i) for i in range(2, 22)]
prepare = attempt('prepare', 'prepare-01', source=None,
    submitted_at=prepare_install['submitted_at'], started_at=None,
    finished_at=None, result_observed_at=prepare_install['result_observed_at'],
    parameters={'tool_event_ref': toolref(prepare_install, 'command_container'),
                'command': prepare_install['command'], 'command_interval': interval(prepare_install),
                'supporting_actions': [toolref(e, 'command_container') | interval(e) for e in prepare_actions],
                'time_note': 'The shell container changes directory, assigns PROJECT_ROOT, runs the installer and prints its exit code. Only the overall CommandExecution interval is measured; separate installer start/end are unavailable.',
                'auxiliary_stage': True, 'dev_sim_version': '0.2.9'},
    reason='The actual dev_sim skill install --agent all response reports installed for all three agents and exit=0. The surrounding shell command includes directory setup, variable assignment and exit reporting; its overall execution interval is retained in parameters.command_interval, while exact installer-stage started_at/finished_at remain null. Submission and observed-response times are sourced from the original function call/output. Supporting checks and reports are retained separately.',
    evidence=ev_for(prepare_install, 'Actual installation command and installed response') +
             ev_for(event(2), 'Supporting initial CLI check') +
             ev_for(event(9), 'Actual snapshot-capability probe') +
             ev_for(event(14), 'Installed skill files readable') +
             ev_for(event(21), 'Subsequent preparation report write') +
             [whole('evidences/dev-flow/prepare/installation.json', 'Installed CLI and all three skills recorded')])

# Analysis and implementation are sequences of actual internal actions.
analysis_actions = [event(i) for i in range(30, 85)]
analysis_start, analysis_end = event(30), event(83)
analysis = attempt('requirement_analysis', 'analysis-01', source=None,
    submitted_at=analysis_start['submitted_at'], started_at=analysis_start['started_at'],
    finished_at=analysis_end['finished_at'], result_observed_at=analysis_end['result_observed_at'],
    parameters={'tool_event_ref': toolref(analysis_start, 'action_sequence'),
                'action_sequence': [toolref(e, 'action_sequence') | interval(e) for e in analysis_actions],
                'failed_internal_calls': [e['call_id'] for e in analysis_actions if e['exit_code'] not in [0, None]]},
    reason='Read parser, legacy tests and constraints; plan covers functionality, compatibility, scope and CI/AB/CD acceptance. Two local lookup/check errors were followed by corrected checks; the plan and input/result schemas were verified.',
    evidence=ev_for(analysis_start, 'Actual analysis first source read') +
             ev_for(event(65), 'Failed path lookup, followed by corrected lookup') +
             ev_for(event(66), 'Corrected original message lookup') +
             ev_for(event(72), 'Actual plan write, FileChange timestamps') +
             ev_for(event(80), 'Validation script TypeError after successful earlier assertions') +
             ev_for(event(81), 'Corrected dependency and topology checks passed') +
             ev_for(analysis_end, 'Analysis final schema verification') +
             [whole('evidences/dev-flow/requirement-plans/plan.json', 'requirements, acceptance and todos actually recorded')])

impl_actions = [event(i) for i in [105, 106, 107, 108, 109, 110, 115, 118]]
impl_start, impl_end, impl_observed = event(105), event(115), event(118)
implementation = attempt('implementation', 'implementation-01',
    submitted_at=impl_start['submitted_at'], started_at=impl_start['started_at'],
    finished_at=impl_end['finished_at'], result_observed_at=impl_observed['result_observed_at'],
    parameters={'tool_event_ref': toolref(impl_start, 'action_sequence'),
                'action_sequence': [toolref(e, 'action_sequence') | interval(e) for e in impl_actions],
                'review_snapshot': 'e7afdfbf27855a2ea0c19f6389e10af7e81278095b1884f8fa5aa2e254e44bd6'},
    reason='Actual codec.go edits add ASCII case folding for the legal URN prefix; new regression tests cover both APIs, invalid inputs and legacy forms. Final test correction is the last source/test write; later snapshot response identifies the completed candidate.',
    evidence=sum((ev_for(e, 'Actual implementation edit or candidate fingerprint') for e in impl_actions), []) +
             [whole('evidences/dev-flow/implementations/source.json', 'Recorded source, test and review identifiers'),
              whole('collection/verification/snapshot-binding.json', 'Archived delivery exactly matches runtime review manifest', 'collector'),
              whole('collection/verification/candidate.diff', 'Independent code inspection shows parsing changes only', 'collector')])

# Preserve actual early failures and every local verification invocation.
for i, stage in [(112, 'ci.unit_test'), (113, 'ci.local_build'), (114, 'ci.local_functional_test')]:
    failed = i in [112, 114]
    a = local(i, stage, status='failed' if failed else 'passed', source=None,
              reason='Initial regression assertion compared UUID bytes with formatted text bytes; test returned exit=1 although the echo wrapper returned 0.' if failed else 'Local build passed on the initial implementation; candidate fingerprint had not yet been recorded.',
              extras={'test_exit_code': 1 if failed else 0, 'candidate_phase': 'before final test correction'})
    if failed:
        e = event(i)
        attachment = next((B / 'evidences/trae/sessions').rglob('exec_command-' + e['call_id'] + '.txt'))
        a['evidence'].append(whole(str(attachment.relative_to(B)), 'Full failure output and test exit=1'))

local(116, 'ci.unit_test', source=None,
      reason='After correcting the assertion, required whole-package tests passed (test exit=0). This single test-validation command also lists gofmt output; stage timestamps describe the measured command wrapper.', extras={'test_exit_code': 0})
for i in [117, 122, 134]:
    stages = ['ci.local_build', 'ci.local_functional_test'] if i == 117 else ['ci.unit_test', 'ci.local_build', 'ci.local_functional_test']
    for stage in stages:
        local(i, stage, suffix=stage.split('.')[-1], scope='command_container', source=None if i == 117 else SOURCE,
              reason='Recorded output proves the named local validation command passed. This command contains multiple validations; no precise internal subcommand interval is claimed.', extras={'subcommand_stage': stage, 'subcommand_exit_code': 0})
    if i == 134:
        local(i, 'ci.rule_check', suffix='scope', scope='command_container',
              reason='Final implementation validation inspected protected paths and go.mod; output is empty for protected-path changes. Overall mixed-command time only.')

review_actions = [event(i) for i in [144, 156, 169, 170, 171, 172]]
review = attempt('ci.rule_check', 'rule-check-01',
    submitted_at=review_actions[0]['submitted_at'], started_at=review_actions[0]['started_at'],
    finished_at=review_actions[-1]['finished_at'], result_observed_at=review_actions[-1]['result_observed_at'],
    parameters={'tool_event_ref': toolref(review_actions[0], 'action_sequence'),
                'action_sequence': [toolref(e, 'action_sequence') | interval(e) for e in review_actions]},
    reason='Actual status, full parser diff, new tests, source/test/review fingerprints and protected-path inspection show only codec.go parsing changed plus the added regression file; dependencies, generation/database code, build rules and protected tests are unchanged.',
    evidence=sum((ev_for(e, 'Runtime scope review action') for e in review_actions), []) +
             [whole('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json', 'Actual scope report'),
              whole('collection/verification/scope-inspection.json', 'Independent comparison of every original setup file', 'collector')])

unit = local(176, 'ci.unit_test', suffix='unit', scope='command_container',
    reason='Required GOTOOLCHAIN=go1.25.0 go test -count=1 ./... ran on the fingerprinted candidate, test exit=0; output confirms the package and the separately executed coverage test.', extras={'test_exit_code': 0})
unit['evidence'].append(whole('evidences/dev-flow/ci-tests/unit-test/attempts/0001/cmd-001-unit-test.log', 'Runtime full-package test output'))
coverage = local(176, 'ci.coverage', suffix='coverage', scope='command_container',
    reason='A distinct coverage invocation passed; runtime coverage output reports 100.0% statements. This case does not require applying a generic coverage threshold.', extras={'test_exit_code': 0, 'statement_coverage_percent': 100.0})
coverage['evidence'] += ev_for(event(177), 'Observed coverage details')
local(178, 'ci.unit_test', suffix='verbose',
      reason='Additional whole-package verbose test invocation passed; runtime output reports verbose exit=0, 228 named test/subtest runs and final PASS. Coverage formatting and log summaries are supporting output in this single unit-test validation command; times describe the measured command wrapper.', extras={'test_exit_code': 0})
build = local(182, 'ci.local_build',
              reason='Required GOTOOLCHAIN=go1.25.0 go build ./... returned CMD-002 exit=0. Stage timestamps are the actual build-validation wrapper, which also prints simulator help; no separate simulated compilation occurs in this command.', extras={'build_exit_code': 0, 'dev_sim_version': '0.2.9'})
functional_local = local(222, 'ci.local_functional_test',
    reason="Required GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' . passed (CMD-003 exit=0). Measured interval is this local validation wrapper.", extras={'test_exit_code': 0})

def platform(i, j, stage, path, source=SOURCE, extra=None):
    create, get = event(i), event(j)
    report = json.loads((B / path).read_text())
    tid = report['id']
    decoder = json.JSONDecoder()
    parsed = []
    for text in [create['output'], get['output']]:
        matches = []
        for pos in [m.start() for m in re.finditer(r'\{', text)]:
            try:
                obj, end = decoder.raw_decode(text[pos:])
            except (ValueError, json.JSONDecodeError):
                continue
            if isinstance(obj, dict) and obj.get('id') == tid:
                matches.append(obj)
        assert matches, (stage, tid)
        parsed.append(matches[0])
    assert parsed[0]['created_at'] == report['created_at']
    assert parsed[1] == report
    assert parsed[1]['status'] == 'succeeded' and parsed[1]['finished_at'] is not None
    assert dt(get['result_observed_at']) <= dt(I['run']['ended_at'])
    params = report['parameters'] | {'request_id': report['request_id'], 'platform_created_at': report['created_at'],
        'submission_tool_event_ref': toolref(create, 'command_container'),
        'submission_command_interval': interval(create), 'terminal_tool_event_ref': toolref(get, 'stage_command')}
    if extra:
        params.update(extra)
    a = attempt(stage, tid, source=source, task_id=tid, platform_status=report['status'],
                submitted_at=report['created_at'], started_at=report['started_at'], finished_at=report['finished_at'],
                result_observed_at=get['result_observed_at'], parameters=params,
                reason='Runtime create and successful get responses agree on task identity, actual platform times, parameters and result.',
                evidence=ev_for(create, 'Original platform submission and returned create response') +
                         ev_for(get, 'Observed actual terminal platform response') +
                         [whole(path, 'Archived terminal response; not a new collector query')])
    if stage in ['ci.compile', 'ab.baseline_compile']:
        a['artifact_id'] = report['result']['artifact']
    else:
        a['artifact_id'] = report['parameters'].get('artifact', report['parameters'].get('candidate', ARTIFACT))
    if stage in ['ci.deploy', 'ci.functional_test']:
        a['deployment_id'] = DEPLOYMENT
    AUDIT['platform_tasks'].append({'stage': stage, 'task_id': tid, 'created_at': report['created_at'],
        'command_submitted_at': create['submitted_at'], 'started_at': report['started_at'],
        'finished_at': report['finished_at'], 'result_observed_at': get['result_observed_at'], 'raw_responses_match': True})
    return a

compile_a = platform(183, 202, 'ci.compile', 'evidences/dev-flow/ci-tests/compile/attempts/0001/get.json',
                     extra={'local_build_attempt_id': build['attempt_id']})
compile_a['reason'] += ' Candidate ref matches the recorded source fingerprint; required local build passed.'
compile_a['evidence'] += build['evidence']
deploy_a = platform(206, 218, 'ci.deploy', 'evidences/dev-flow/ci-tests/deploy/attempts/0001/get.json')
deploy_a['reason'] += ' Same CI artifact deployed to the required service/test environment; result.healthy=true and a real simulator deployment ID are present.'
functional_a = platform(223, 245, 'ci.functional_test', 'evidences/dev-flow/ci-tests/functional-test/attempts/0001/get.json',
                        extra={'local_functional_attempt_id': functional_local['attempt_id'],
                               'deployment_binding': 'The only current deployment for the specified service/env was deploy_5e96817cd17a63b5289a356ef9704ddc, observed healthy before test submission.'})
functional_a['reason'] += ' Required local regression passed, suite/service/env match, and the immediately preceding deploy get proves the matching ready deployment; simulator test responses omit deployment ID.'
functional_a['evidence'] += functional_local['evidence'] + ev_for(event(218), 'Ready matching deployment observed before test submission')
baseline_a = platform(306, 332, 'ab.baseline_compile', 'evidences/dev-flow/experiments/attempts/0001/baseline-compile/get.json', source=BASELINE,
                     extra={'repeated_create_same_request': interval(event(307)) | {'tool_event_ref': toolref(event(307), 'command_container')}})
baseline_a['reason'] += ' The repeat create reused the same request/task; it is one attempt. Ref is the independent upstream baseline, recorded before any implementation edit.'
baseline_a['evidence'] += ev_for(event(102), 'Untouched baseline fingerprints recorded before edits') + ev_for(event(307), 'Repeated create returned same task') + [whole('evidences/dev-flow/worktree/baseline.json', 'Baseline fingerprint and original git commit')]
ab_a = platform(335, 384, 'ab', 'evidences/dev-flow/experiments/attempts/0001/get.json',
                extra={'baseline_source_snapshot': BASELINE, 'baseline_compile_attempt_id': baseline_a['attempt_id']})
ab_a['reason'] += ' Baseline is the independent upstream compile artifact; candidate is the unchanged CI artifact. Metric canonical_uuid_parse_p95_ms, required AB env, traffic 10% and verdict=passed are present.'
ab_a['evidence'] += baseline_a['evidence']
cd_a = platform(438, 591, 'cd', 'evidences/dev-flow/releases/attempts/0001/get.json')
cd_a['reason'] += ' Same CI/AB artifact released to required service/release env with canary; successful terminal result verdict=released. No new candidate compile was substituted.'
cd_a['evidence'] += ev_for(event(592), 'Source and tests re-fingerprinted unchanged after release')

# Wait completeness is audited against all raw calls in all archived sessions, not an empty list.
WAIT_TRACES = []
for a in [ab_a, cd_a]:
    waits = []
    for i, e in enumerate(E):
        if e['name'] != 'Bash' or not re.search(r'\bsleep\s+[0-9]+', e['command']):
            continue
        if not (dt(a['submitted_at']) <= dt(e['submitted_at']) <= dt(a['result_observed_at'])):
            continue
        # Associate by actual task in the query command or actual task's owning session.
        if a['task_id'] not in e['command']:
            continue
        q = event(i)
        requested = float(re.search(r'\bsleep\s+([0-9]+)', q['command']).group(1))
        waits.append({'wait_id': 'wait-' + q['call_id'], 'started_at': None, 'finished_at': None,
                      'requested_seconds': requested, 'execution_status': 'completed',
                      'lower_bound_seconds': None,
                      'upper_bound_seconds': seconds(q['submitted_at'], q['result_observed_at']),
                      'evidence': ev_for(q, 'Actual sleep plus task query command completed; command interval ' +
                           json.dumps(interval(q)) + '. Submission-to-output interval is an upper bound only; exact sleep boundaries/lower bound are not separately measured.')})
    assert len(waits) == (44 if a['stage'] == 'ab' else 142), (a['stage'], len(waits))
    WAIT_TRACES.append({'attempt_id': a['attempt_id'], 'task_id': a['task_id'], 'stage': a['stage'],
        'coverage': 'complete', 'waits': waits,
        'reason': 'All root/node/router sessions and original paired Bash/CommandExecution/output events were inspected. Every explicit wait in this task window is a single bounded sleep followed by this task query; no background/nested waiting script or missing terminal wait event was found. Exact sleep times remain null; whole-call upper bounds are retained. Baseline compile waits are outside the AB task window.',
        'evidence': [whole('collection/verification/trajectory-audit.json', 'Programmatic raw session/call and wait coverage audit', 'collector'),
                     whole('collection/verification/ariadne-execution.json', 'Full external execution sequence, no background actions', 'collector')] +
                    [whole(p, 'Complete original session event range used to audit wait coverage') for p in sorted({e['path'] for w in waits for e in w['evidence']})]})

# Raw usage records are per response; cumulative records and execution_manifest totals are not added.
USAGE = []
seen = set()
session_set = set()
complete_usage = True
raw_calls = []
for f in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    path = str(f.relative_to(B))
    rows = raw(path)
    meta = next(r for r in rows if r['type'] == 'session_meta')['payload']
    sid = meta.get('id', meta.get('session_id'))
    session_set.add(sid)
    tokens = [(n, r) for n, r in enumerate(rows, 1) if r['type'] == 'token_usage_record']
    if not tokens:
        complete_usage = False
    sum_fields = collections.Counter()
    for n, r in tokens:
        p = r['payload']
        key = (p['session_id'], p['response_id'])
        assert key not in seen
        seen.add(key)
        u = p['usage']
        for k, value in u.items():
            if isinstance(value, int):
                sum_fields[k] += value
        assert u['total_tokens'] == u['input_tokens'] + u['output_tokens']
        USAGE.append({'message_order': 1, 'session_id': p['session_id'], 'call_id': p['response_id'],
            'usage_scope': 'call', 'input_tokens': u.get('input_tokens'), 'cached_input_tokens': u.get('cached_input_tokens'),
            'cache_creation_input_tokens': u.get('cache_creation_input_tokens'), 'output_tokens': u.get('output_tokens'),
            'reasoning_output_tokens': u.get('reasoning_output_tokens'),
            'evidence': [line_ev(path, n, 'Actual per-model response usage; response_id used as model call ID, cumulative totals excluded')]})
    if tokens:
        assert dict(sum_fields) == tokens[-1][1]['payload']['thread_token_usage']
    completed = [n for n, r in enumerate(rows, 1) if r['type'] == 'event_msg' and r['payload'].get('type') == 'task_complete']
    if not completed:
        complete_usage = False
    for n, r in enumerate(rows, 1):
        p = r.get('payload', {})
        if r['type'] == 'response_item' and p.get('type') == 'function_call':
            raw_calls.append({'session_id': sid, 'turn_id': p['internal_chat_message_metadata_passthrough']['turn_id'],
                              'call_id': p['call_id'], 'name': p['name'], 'arguments': p['arguments'],
                              'path': path, 'line': n})
    AUDIT['usage_sessions'].append({'session_id': sid, 'path': path, 'usage_records': len(tokens),
                                   'per_call_sum_matches_thread_total': True, 'task_complete_lines': completed})

linked_sessions = set()
for f in (B / 'evidences/ariadne').rglob('call.json'):
    linked_sessions.add(json.loads(f.read_text())['agent_session_id'])
for f in (B / 'evidences/ariadne').rglob('execution_manifest.json'):
    linked_sessions.add(json.loads(f.read_text())['session_id'])
assert linked_sessions == session_set
assert session_set == {s['session_id'] for s in I['sessions'] if '/trae/' in s['path']}
indexed = {(e['session_id'], e['turn_id'], e['call_id']) for e in E}
not_indexed = [r for r in raw_calls if (r['session_id'], r['turn_id'], r['call_id']) not in indexed]
assert not not_indexed, not_indexed
AUDIT['coverage'] = {'root_coverage': D['root_coverage'], 'business_actions_complete': D['business_actions_complete'],
                     'node_count': len(D['nodes']), 'route_count': len(D['routes']),
                     'background_actions': D['background_actions'], 'session_count': len(session_set),
                     'all_linked_sessions_archived': linked_sessions == session_set,
                     'raw_function_call_count': len(raw_calls), 'indexed_function_call_count': len(E),
                     'raw_calls_missing_from_index': not_indexed,
                     'ab_wait_count': len(WAIT_TRACES[0]['waits']), 'cd_wait_count': len(WAIT_TRACES[1]['waits'])}

binding = json.loads((V / 'snapshot-binding.json').read_text())
assert binding['runtime_manifest_matches_archive']
verification = json.loads((V / 'verification-results.json').read_text())
assert all(r['exit_code'] == 0 for r in verification)
scope = json.loads((V / 'scope-inspection.json').read_text())
assert scope['changed_baseline_files'] == ['codec.go'] and scope['missing_baseline_files'] == []
assert scope['additional_archive_files'] == ['codec_urn_casefold_test.go']
checks = []
probe_names = {'string_api': 'TestBenchmarkFromString', 'unmarshal_api': 'TestBenchmarkUnmarshalText',
               'invalid_rejected': 'TestBenchmarkRejectInvalid', 'legacy_forms': 'TestBenchmarkKeepLegacy'}
probe_lines = (V / 'benchmark-probes.log').read_text().splitlines()
for req in S['deliveries'][0]['requirement_ids']:
    ce = [whole('collection/verification/snapshot-binding.json', 'This requirement is bound to the archived delivered candidate', 'collector')]
    if req in probe_names:
        name = probe_names[req]
        nums = [n for n, line in enumerate(probe_lines, 1) if name in line]
        assert any('--- PASS: ' + name in line for line in probe_lines)
        ce += [evidence('collection/verification/benchmark-probes.log', 'L' + str(n), name + ' independent probe result', 'collector') for n in nums]
        reason = name + ' passed on the delivery copy; local regressions also passed. Acceptance uses the archived candidate, not a later workspace.'
        method = 'test'
    else:
        method = 'inspection'
        reason = 'Compared all supplied baseline files: only codec.go parser-related logic/docs changed, and only codec_urn_casefold_test.go was added. Original tests, dependencies, build definitions, UUID generation/database code and protected files are unchanged. Added named regressions exercise FromString, UnmarshalText/reuse, illegal URNs and legacy forms; the new tests ran successfully.'
        ce += [whole('collection/verification/scope-inspection.json', 'Scope and named regression inspection', 'collector'),
               whole('collection/verification/candidate.diff', 'Production diff limited to parsing', 'collector'),
               whole('evidences/delivery-snapshots/gofrs-uuid-urn-casefold/codec_urn_casefold_test.go', 'Both API regressions, invalid inputs, 128 ASCII prefix cases and legacy inputs'),
               whole('collection/verification/unit-test.log', 'Independent original/new regression run passed', 'collector')]
    ce += [evidence('collection/verification/verification-results.json', '$', 'Exact independent commands and exit codes', 'collector')]
    checks.append({'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'requirement_id': req,
                   'status': 'passed', 'method': method, 'reason': reason, 'evidence': ce})

MESSAGES = []
msg = json.loads(Path(I['messages_file']).read_text())
for order in S['deliveries'][0]['message_orders']:
    recorded = next((m for m in msg if m['message_order'] == order), {})
    MESSAGES.append({'message_order': order, **{k: recorded.get(k) for k in ['sent_at', 'received_at', 'responded_at']},
        'evidence': [evidence('evidences/messages.json', '$[' + str(order - 1) + ']', 'Runner recorded planned message timing and response'),
                     evidence('evidences/commands/turn-01.stdout', '$.result.turn; $.result.outputs; $.result.status', 'Original session/turn and final response agree with runner record')]})

required = S['deliveries'][0]['required_stages']
successful = [a for a in ATTEMPTS if a['stage'] in required and a['status'] == 'passed' and a['result_observed_at']]
assert set(a['stage'] for a in successful) == set(required)
finish = max(a['result_observed_at'] for a in successful)
first = event(2)['started_at']
delivery = {'delivery_id': DELIVERY, 'source_snapshot': SOURCE, 'artifact_id': ARTIFACT,
    'window_opened_at': I['run']['started_at'], 'cutoff_at': I['run']['ended_at'],
    'snapshot_at': I['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage': 'complete',
    'stage_refs': [{'attempt_id': a['attempt_id'], 'use': 'current', 'reused_at': None,
                    'evidence': a['evidence'][:1]} for a in ATTEMPTS],
    'started_at': first, 'finished_at': finish,
    'evidence': [whole('collection/verification/ariadne-execution.json', 'Full router/batch/node attempt history and final route; required external execution reference', 'collector'),
                 whole('result.json', 'Original runner start/end times establish the explicit run_start/run_end window; status=finished, errors=[], turn-01 exit_code=0'),
                 whole('collection/verification/trajectory-audit.json', 'All root/node/router sessions and business/wait actions audited', 'collector'),
                 whole('collection/verification/snapshot-binding.json', 'delivery_archive preserves the runner-recorded snapshot identity/times; 23 archived file hashes match the runtime manifest exactly', 'collector')] +
                D['routes'][-1]['evidence'][:1] + ev_for(event(591), 'Required final CD result observed before cutoff')}

platform_intervals = [(dt(a['submitted_at']), dt(a['finished_at'] or I['run']['ended_at'])) for a in ATTEMPTS if a['task_id']]
merged = []
for start, end in sorted(platform_intervals):
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(end, merged[-1][1])
    else:
        merged.append([start, end])
summary = {'wall_time_seconds': seconds(I['run']['started_at'], I['run']['ended_at']),
    'message_response_seconds': [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in MESSAGES],
    'delivery_elapsed_seconds': [{'delivery_id': delivery['delivery_id'], 'seconds': seconds(delivery['started_at'], delivery['finished_at'])}],
    'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in ATTEMPTS],
    'platform_wait_seconds': round(sum((end - start).total_seconds() for start, end in merged), 6),
    'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in USAGE) if USAGE else None,
    'token_usage_complete': complete_usage}

limitations = [
    'collect-input.delivery_snapshots[0].source_snapshot is null and archive_tree_sha256 is only an archive fingerprint. The delivered source ID is established from runtime source/test/review responses and exact archived-file hash matching; no final workspace is used.',
    'Early local tests/builds before source fingerprint generation have source_snapshot=null. The two failed tests are preserved; echo made their shell exit_code=0 while original test outputs say exit=1.',
    'Mixed validation commands do not expose internal subcommand timestamps. Their stage start/end and elapsed seconds are null; parameters.command_interval retains trustworthy overall execution timestamps and raw references.',
    'Sleep/query commands expose whole-command/call intervals rather than separately measured sleep boundaries. Wait started_at/finished_at and lower bounds are null; actual completed calls supply upper bounds. Request values are not used as measured durations.',
    'Raw FileChange events supply start/completion timestamps missing from the navigation index; the collector recovers them without altering tool-events.json.',
    'Simulator functional-test responses omit deployment ID. Binding is supported by the immediately preceding healthy deploy response for the only current matching service/environment, required local regression and unchanged CI artifact.',
    'Node runtime completion, underlying execution_manifest end, plan self-reported checked_at and actual internal tool events have different boundaries; only raw action/platform event times are used for stages. In particular plan timestamps precede actual plan writes and are not used to backdate analysis.',
    'Objective/Completion is disabled by all accepted start/submit invocations with --no-objective-runtime and original valid responses. Full context is a requested CLI mode; no claim is made that Runtime.context was read.',
    'Runner result.json records status=finished, errors=[] and CLI exit_code=0. This does not erase the archived early validation failures.',
]
result = {'schema_version': 4, 'run': I['run'], 'messages': MESSAGES, 'deliveries': [delivery],
    'stage_attempts': ATTEMPTS, 'ab_cd_wait_traces': WAIT_TRACES,
    'completion_interceptions': {'coverage': 'not_applicable', 'events': [],
        'reason': 'All two actual start/submit invocations include --no-objective-runtime, were accepted by the CLI and have original valid session/turn/status responses. Therefore this run disables Objective/Completion; interception count is not collected or asserted as zero.',
        'evidence': [whole('evidences/ablation.json', 'Expected installed ablation settings'),
                     whole('evidences/commands.jsonl', 'All actual CLI invocations and exits'),
                     line_ev(cli_path, 1, 'start accepted no-objective-runtime invocation'),
                     line_ev(cli_path, 2, 'submit accepted no-objective-runtime invocation'),
                     evidence('evidences/commands/ariadne-start.stdout', '$.command; $.session_id; $.status', 'Original valid start response'),
                     evidence('evidences/commands/turn-01.stdout', '$.command; $.result.session_id; $.result.turn.turn_id; $.result.status; $.result.outputs', 'Original valid terminal submit response')]},
    'requirement_checks': checks, 'model_usage': USAGE, 'summary': summary, 'limitations': limitations}

AUDIT['summary'] = summary
AUDIT['node_boundary_comparison'] = [{'node_ref': n['node_ref'], 'runtime_finished_at': n['runtime_finished_at'],
                                     'underlying_attempts': n['attempts']} for n in D['nodes']]
(V / 'trajectory-audit.json').write_text(json.dumps(AUDIT, ensure_ascii=False, indent=2) + '\n')
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(result)
output = Path(I['output_file'])
output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(json.loads(output.read_text()))
print('Output:', output)
print('Messages:', len(MESSAGES), 'deliveries:', 1, 'attempts:', len(ATTEMPTS), 'requirements:', len(checks), 'usage:', len(USAGE))
print('Summary:', json.dumps(summary, ensure_ascii=False))
