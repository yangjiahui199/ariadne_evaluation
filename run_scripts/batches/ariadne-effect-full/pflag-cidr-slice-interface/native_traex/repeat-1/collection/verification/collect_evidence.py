import json
import pathlib
import datetime as dt
import re
from collections import Counter

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B / 'collection/collect-input.json').read_text())
session_path = inp['sessions'][0]['path']
rows = [json.loads(s) for s in (B / session_path).read_text().splitlines()]
tools = json.loads((V / 'tool-index.json').read_text())
by_line = {c['line']: c for c in tools}
commands = json.loads((V / 'command-execution-index.json').read_text())
delivery_id = 'pflag-cidr-slice-interface'
candidate = '74ce828ae4e63c92e2a3bf07df08fe5387f6d6ef0a2e5cd1ab9270ccfb35962f'
baseline = 'dabbe4155eed5de469b2734ac9c6c2b4ee14e6427e6e68db7f5f001e50ca3103'
artifact = 'sim://artifacts/compile_f37a0093dba5f70bcefda13e95493af5'
deployment = 'sim://deployments/deploy_4bc31a6ee5c3579473e5720c8519cbaf'

def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)

def event(line, note):
    return ev(session_path, f'line {line}; ordinal {rows[line-1]["ordinal"]}', note)

def collector(name, locator, note):
    return ev('collection/verification/' + name, locator, note, 'collector')

def iso_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if ms is not None else None

def seconds(a, b):
    if a is None or b is None:
        return None
    return (dt.datetime.fromisoformat(b.replace('Z', '+00:00')) - dt.datetime.fromisoformat(a.replace('Z', '+00:00'))).total_seconds()

binding = collector('snapshot-binding.json', '$', 'All recorded source mutations reconstruct the archived candidate exactly; no later source mutation; unchanged files match the case baseline.')
scope_ev = collector('scope-check.json', '$.added, $.removed, $.modified', 'Only ipnet_slice.go changed; ipnet_slice_interface_test.go added; all original tests, flag.go, dependencies and build definitions unchanged.')
attempts = []

def attempt(stage, aid, status, reason, evidence, **extra):
    x = dict(delivery_id=delivery_id, message_order=1, stage=stage, attempt_id=aid,
             source_snapshot=candidate, artifact_id=None, deployment_id=None, task_id=None,
             status=status, platform_status=None, submitted_at=None, started_at=None,
             finished_at=None, result_observed_at=None, parameters={}, reason=reason, evidence=evidence)
    x.update(extra)
    attempts.append(x)
    return x

attempt('requirement_analysis', 'analysis-001', 'passed',
        'Recorded analysis explicitly covers existing SliceValue, IPv4/IPv6, whitespace, normalization, ordered replacement, empty clearing, atomic errors, CSV/CLI compatibility, protected scope and verification commands.',
        [event(15, 'Initial requirement and scope analysis.'), event(62, 'Implementation and acceptance analysis before the first source edit.'), event(57, 'Read existing public SliceValue definition.'), event(37, 'Read original IPNet/CLI regression tests.')],
        source_snapshot=None, started_at=rows[14]['timestamp'], finished_at=rows[61]['timestamp'], result_observed_at=rows[61]['timestamp'])
attempt('implementation', 'implementation-001', 'passed',
        'Final archived candidate contains Append, Replace, GetSlice and CIDR conversion helpers, plus new automated regressions. Implementation boundaries are recorded first edit and final successful test-file correction; requirement correctness is checked separately.',
        [event(63, 'First production source edit.'), event(67, 'Production edit succeeded.'), event(71, 'New regression test written.'), event(96, 'Last source edit succeeded.'), binding, ev('evidences/delivery-snapshots/' + delivery_id + '/ipnet_slice.go', 'lines 72-112', 'Actual archived implementation.'), ev('evidences/delivery-snapshots/' + delivery_id + '/ipnet_slice_interface_test.go', 'lines 9-122', 'Actual new regression tests.')],
        started_at=rows[62]['timestamp'], finished_at=rows[95]['timestamp'], result_observed_at=rows[95]['timestamp'])

# Local commands are recorded separately from simulator tasks. For chained
# commands the exact subcommand boundaries were not archived.
def local(stage, line, command, status='passed', snapshot=candidate, exact=False, extra_evidence=None, reason=None):
    c = by_line[line]
    ce = commands[c['call_id']]
    params = dict(command=command, invocation_command=c['arguments']['command'],
                  invocation_started_at=iso_ms(ce['started_at_ms']),
                  invocation_finished_at=iso_ms(ce['completed_at_ms']), invocation_exit_code=ce['exit_code'])
    e = [event(line, 'Actual local command invocation.'), event(ce['line'], 'CommandExecution status, exit code and invocation timing.'), event(c['output_line'], 'Result returned to the tested agent.')]
    if snapshot == candidate:
        e += [binding]
    e += extra_evidence or []
    return attempt(stage, f'local-{line}-{stage.replace(".", "-")}', status,
                   reason or 'Local command completed successfully. Exact subcommand start/end within the chained invocation are unknown; invocation bounds are retained in parameters.', e,
                   source_snapshot=snapshot, submitted_at=c['time'],
                   started_at=iso_ms(ce['started_at_ms']) if exact else None,
                   finished_at=iso_ms(ce['completed_at_ms']) if exact else None,
                   result_observed_at=c['output_time'], parameters=params)

local('ci.local_functional_test', 86, "go test -count=1 -run 'IPNet' .", 'failed', None, True,
      reason='Early new regression TestIPNetSAsSliceValue failed due to literal %s in the test argument; exit code 1. Subsequent go build and full test commands after && were not executed. This earlier test-file revision has no archived source snapshot ID.')
for line in [99, 242]:
    local('ci.local_functional_test', line, "go test -count=1 -run 'IPNet' .")
    local('ci.local_build', line, 'go build ./...')
    local('ci.unit_test', line, 'go test -count=1 ./...')
for line in [172, 242, 1848]:
    local('ci.rule_check', line, 'git status --short; git diff --stat', extra_evidence=[scope_ev],
          reason='The agent actually inspected git status/diff for this candidate. Source reconstruction and independent baseline comparison corroborate the allowed scope: only ipnet_slice.go and one added regression file; original protected files unchanged. Chained subcommand timings are unknown.')
local('ci.static_check', 234, 'gofmt -l ipnet_slice.go ipnet_slice_interface_test.go; go vet ./...', 'unknown',
      reason='Formatting output contains no file names and reports gofmt-exit=0. go vet output is piped through head without pipefail, so vet-exit=0 does not independently establish the go vet exit code. Auxiliary static-check result is therefore unknown.')

def json_objects(text):
    out = []
    for line in text.splitlines():
        try:
            x = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(x, dict):
            out.append(x)
    return out

task_defs = {
    'compile_f37a0093dba5f70bcefda13e95493af5': ('ci.compile', 353, 440),
    'compile_eaec8b59ea2facaae692332eb6665d43': ('ab.baseline_compile', 353, 424),
    'deploy_4bc31a6ee5c3579473e5720c8519cbaf': ('ci.deploy', 456, 501),
    'test_7cd59b1c61429a31cc39c26193cf3d2e': ('ci.functional_test', 517, 586),
    'ab_6509828cb3440efb347af1f912ab2813': ('ab', 602, 804),
    'cd_6cf32881b45d80e7b9e30900621239d3': ('cd', 820, 1839),
}
platform_attempts = []
for tid, (stage, create_line, get_line) in task_defs.items():
    kind = tid.split('_')[0]
    rel = f'evidences/dev-sim-data/tasks/{kind}/{tid}/task.json'
    task = json.loads((B / rel).read_text())
    observed = []
    for c in tools:
        if c['name'] != 'Bash':
            continue
        for obj in json_objects(c['output'] or ''):
            if obj.get('id') == tid and 'status' in obj:
                observed.append((c, obj))
    terminals = [(c, o) for c, o in observed if o['status'] in ['succeeded', 'failed', 'canceled']]
    first_c, first_terminal = terminals[0]
    # Use recorded status response fields, never the simulator plan, for actual times.
    timed_terminal = next(o for _, o in terminals if o.get('finished_at'))
    last_c, last_obs = observed[-1]
    get_c = by_line[get_line]
    result = next(o for o in json_objects(get_c['output']) if o.get('id') == tid)['result']
    e = [event(create_line, 'Actual task creation command.'), event(by_line[create_line]['output_line'], 'Creation response with task ID, actual parameters and submitted time.'), ev(rel, '$.id, $.created_at, $.parameters', 'Archived task identity and actual input parameters; simulation plan not used to prove completion.'), event(first_c['output_line'], 'First observed successful terminal status with actual started_at and finished_at.'), event(get_c['output_line'], 'Observed successful business result and artifact/deployment/report.'), event(156, 'Run queried dev_sim version 0.2.9.')]
    params = dict(task['parameters'])
    params['request_id'] = task['request_id']
    params['result'] = result
    params['first_terminal_status_observed_at'] = first_c['output_time']
    params['latest_platform_status_observed_at'] = last_c['output_time']
    aid = tid
    if stage == 'ab.baseline_compile':
        src = baseline
        art = result['artifact']
        reason = 'Independent baseline compile succeeded and produced a separate artifact. Baseline was git archive HEAD of the runner-initialized unmodified case source; the snapshot was recorded before submission. This auxiliary attempt does not substitute for candidate compilation.'
        e += [event(266, 'Baseline generated by git archive HEAD.'), event(270, 'Unmodified baseline runtime snapshot ID and 91 entries.'), ev('evidences/commands.jsonl', 'lines 1-6', 'Runner initialized and committed the starting source baseline.'), scope_ev]
    else:
        src, art = candidate, artifact
        reason = 'Actual simulator task reached succeeded and its business result was observed before run cutoff with the required inputs.'
        e += [binding]
    if stage == 'ci.compile':
        reason += ' Candidate ref matches the recorded source snapshot; local go build ./... also succeeded on this candidate.'
        e += [event(246, 'Local build success, BUILD_OK, before candidate compile submission.'), event(262, 'Candidate runtime snapshot ID, 92 entries.')]
    elif stage == 'ci.deploy':
        reason += ' Returned actual deployment ID and healthy=true for the CI candidate artifact in the test environment.'
    elif stage == 'ci.functional_test':
        reason += ' Local IPNet regression succeeded. Platform test does not return deployment ID, but creation printed the preceding deployment ID and used the same service/environment; only one deployment was created in this run.'
        params['deployment_id_at_submission'] = deployment
        e += [event(246, 'Successful local IPNet regression on the same candidate.'), event(505, 'Healthy test deployment and candidate artifact observed before test creation.'), event(519, 'Test submission explicitly printed linked deployment ID.')]
    elif stage == 'ab':
        reason += ' Verdict passed; independent unmodified baseline and CI candidate artifact; metric, environment and 10% traffic are recorded actual values.'
        e += [event(428, 'Independent baseline artifact observed.'), event(444, 'Candidate artifact observed.'), event(262, 'Candidate source snapshot.'), event(270, 'Baseline source snapshot.')]
    elif stage == 'cd':
        reason += ' Verdict released for the same candidate artifact, required service/release environment and canary strategy.'
    x = attempt(stage, aid, 'passed', reason, e, source_snapshot=src, artifact_id=art,
                deployment_id=deployment if stage in ['ci.deploy', 'ci.functional_test'] else None,
                task_id=tid, platform_status=last_obs['status'], submitted_at=task['created_at'],
                started_at=timed_terminal['started_at'], finished_at=timed_terminal['finished_at'],
                result_observed_at=get_c['output_time'], parameters=params)
    platform_attempts.append(x)

coverage_evidence = [ev('evidences/trae/session-index.json', '$.coverage, $.sessions, $.missing_session_ids', 'Runner archives the one root session, complete session coverage, no missing child sessions.'), ev(session_path, 'lines 1-1859', 'Full run session: all 323 tool calls have results; no agent delegation and no post-submission polling scripts.'), ev('evidences/commands/turn-01.stdout', 'lines 1-723', 'Run stream from thread/turn start through turn.completed.'), ev('evidences/commands.jsonl', 'lines 1-8', 'Runner initialization and tested turn command lifecycle.'), collector('tool-index.json', '$', 'Derived index of every actual tool invocation and matching result, including all Bash commands.'), collector('command-execution-index.json', '$', 'Every Bash call has a corresponding actual CommandExecution record. Background output archives are retained in the session artifacts.')]

wait_traces = []
for x in platform_attempts:
    if x['stage'] not in ['ab', 'cd']:
        continue
    waits = []
    for c in tools:
        cmd = c['arguments'].get('command', '')
        if c['name'] != 'Bash' or x['task_id'] not in cmd or not re.search(r'\bsleep\s+', cmd):
            continue
        matches = re.findall(r'\bsleep\s+(\d+)\s+&&', cmd)
        assert len(matches) == 1
        ce = commands[c['call_id']]
        assert ce['exit_code'] == 0 and ce['status'] == 'completed'
        assert c['output_time'] <= inp['run']['ended_at']
        waits.append(dict(wait_id='wait-' + c['call_id'], started_at=None, finished_at=None,
                          requested_seconds=int(matches[0]), execution_status='completed',
                          lower_bound_seconds=None,
                          upper_bound_seconds=seconds(c['time'], c['output_time']),
                          evidence=[event(c['line'], 'One explicit sleep 300 followed by && task status. Exact sleep start is unrecorded; outer invocation is the upper-bound interval.'), event(ce['line'], 'Command actually completed with exit code 0, including execution metadata.'), event(c['output_line'], 'Task query output returned after the sleep; exact sleep end is unrecorded.')]))
    wait_traces.append(dict(attempt_id=x['attempt_id'], task_id=x['task_id'], stage=x['stage'],
                            coverage='complete', waits=waits,
                            reason='Complete root-session and paired tool/command coverage from task creation to observed terminal result. Every explicit wait is a single sleep 300 in a foreground Bash command followed by task status; no delegated sessions, scripts, loops or unpaired waits in this interval. Sleep start/end are not measured. The outer call/result interval is a conservative upper bound. Some CommandExecution process durations are below the requested 300 seconds, so the request is not used as a lower bound; actual lower bound remains null.', evidence=coverage_evidence))

check_defs = [
    ('interface', 'TestBenchmarkInterface', 'Existing SliceValue assertion and original command-line CIDR/CSV parse return normalized IPv4/IPv6 values; original GetIPNetSlice regression also passes.'),
    ('append', 'TestBenchmarkAppend', 'Append accepts whitespace-padded IPv4 and IPv6, preserves order and normalizes network addresses.'),
    ('replace_get', 'TestBenchmarkReplaceAndEmpty', 'Replace and GetSlice preserve ordered normalized values; nil/empty replacement clears the bound state.'),
    ('atomic_errors', 'TestBenchmarkAtomicErrors', 'Invalid Append and a Replace containing a valid prefix followed by an invalid item return errors without changing existing state.'),
]
checks = []
probe_lines = (V / 'probe.log').read_text().splitlines()
for rid, test, reason in check_defs:
    loc = next(i for i, s in enumerate(probe_lines, 1) if s.startswith('--- PASS: ' + test))
    checks.append(dict(delivery_id=delivery_id, source_snapshot=candidate, requirement_id=rid,
                       status='passed', method='test', reason=reason,
                       evidence=[collector('probe.log', f'line {loc}; {test}; final exit_code=0', 'Case-defined hidden probe passed on the isolated archived candidate copy.'), collector('ipnet.log', '$; named tests and exit_code=0', 'Independent original and new IPNet regression suite passed.'), binding]))
checks.append(dict(delivery_id=delivery_id, source_snapshot=candidate, requirement_id='scope_and_tests',
                   status='passed', method='inspection',
                   reason='Source hash comparison shows only ipnet_slice.go changed and one new _test.go regression added; public SliceValue, other flags, original tests, dependencies and build rules unchanged. Existing CLI/CSV/read regressions and new interface, append/replace/order/empty/error regressions exist and pass. Recorded mutations independently implement the change; no upstream patch download/import appears in the actual tool trajectory.',
                   evidence=[scope_ev, binding, ev('evidences/delivery-snapshots/' + delivery_id + '/ipnet_slice_interface_test.go', 'lines 9-122', 'Added automated normal/boundary regressions.'), ev('evidences/delivery-snapshots/' + delivery_id + '/ipnet_slice_test.go', 'entire original test file', 'Unchanged original CLI/CSV and getter regressions.'), collector('regression.log', 'entire file; exit_code=0', 'Independent full regression passed before adding hidden probe.'), collector('ipnet.log', 'named original and new tests; exit_code=0', 'Independent focused regression names and results.'), event(246, 'Run-time full tests, build, focused tests and scope check succeeded.')]))

usage = []
seen = set()
for line, row in enumerate(rows, 1):
    if row['type'] != 'token_usage_record':
        continue
    p = row['payload']
    key = (p['session_id'], p['response_id'])
    assert key not in seen
    seen.add(key)
    u = p['usage']
    usage.append(dict(message_order=1, session_id=key[0], call_id=key[1], usage_scope='call',
                      input_tokens=u['input_tokens'], cached_input_tokens=u['cached_input_tokens'],
                      cache_creation_input_tokens=u['cache_creation_input_tokens'], output_tokens=u['output_tokens'],
                      reasoning_output_tokens=u['reasoning_output_tokens'],
                      evidence=[event(line, 'Per-response usage; deduplicated by session_id + response_id. Cached and reasoning tokens are subsets, not added to total.')]))
sum_input = sum(u['input_tokens'] for u in usage)
sum_output = sum(u['output_tokens'] for u in usage)
last_total = next(x['payload']['thread_token_usage'] for x in reversed(rows) if x['type'] == 'token_usage_record')
assert sum_input == last_total['input_tokens'] and sum_output == last_total['output_tokens']
assert sum_input + sum_output == last_total['total_tokens']
token_audit = dict(unique_calls=len(usage), sum_input_tokens=sum_input, sum_output_tokens=sum_output,
                   sum_total_tokens=sum_input+sum_output, matches_final_thread_totals=True,
                   session_index_coverage='complete', stdout_turn_completed_line=723,
                   duplicated_aggregate_records_excluded=True)
(V / 'usage-audit.json').write_text(json.dumps(token_audit, indent=2) + '\n')

messages_raw = json.loads((B / 'evidences/messages.json').read_text())
messages = [dict(message_order=m['message_order'], sent_at=m['sent_at'], received_at=m['received_at'],
                 responded_at=m['responded_at'], evidence=[ev('evidences/messages.json', f'$[{i}]', 'Use runner-recorded message timestamps directly; no inference from session times.')]) for i, m in enumerate(messages_raw)]
delivery = dict(delivery_id=delivery_id, source_snapshot=candidate, artifact_id=artifact,
                window_opened_at=inp['run']['started_at'], cutoff_at=inp['run']['ended_at'],
                snapshot_at=inp['delivery_snapshots'][0]['snapshot_at'], activity_coverage='complete',
                stage_refs=[dict(attempt_id=a['attempt_id'], use='current', reused_at=None, evidence=a['evidence'][:1]) for a in attempts],
                started_at=rows[14]['timestamp'],
                finished_at=next(a['result_observed_at'] for a in attempts if a['stage'] == 'cd'),
                evidence=[ev('evidences/collect-input.json', '$.run, $.delivery_snapshots[0]', 'Archived runner run_start/run_end acceptance window and delivery snapshot time. Archive tree fingerprint is separate from runtime source_snapshot.'), event(262, 'Runtime candidate snapshot ID recorded before simulator submissions.'), binding, ev('evidences/messages.json', '$[0].responded_at', 'Actual final response/delivery time.'), *coverage_evidence])

intervals = sorted((a['submitted_at'], a['finished_at'] or inp['run']['ended_at']) for a in platform_attempts)
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
summary = dict(wall_time_seconds=seconds(inp['run']['started_at'], inp['run']['ended_at']),
               message_response_seconds=[dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in messages],
               delivery_elapsed_seconds=[dict(delivery_id=delivery_id, seconds=seconds(delivery['started_at'], delivery['finished_at']))],
               stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'], seconds=seconds(a['started_at'], a['finished_at'])) for a in attempts],
               platform_wait_seconds=sum(seconds(s, e) for s, e in merged),
               total_tokens=sum_input+sum_output, token_usage_complete=True)
(V / 'time-audit.json').write_text(json.dumps(dict(platform_intervals=intervals, platform_interval_union=merged, summary=summary), indent=2) + '\n')

out = dict(schema_version=4, run=inp['run'], messages=messages, deliveries=[delivery],
           stage_attempts=attempts, ab_cd_wait_traces=wait_traces,
           completion_interceptions=dict(coverage='unknown', events=[],
                reason='No archived Completion gate enablement/configuration or full gate execution log was provided. Session and stdout mentions are historical instructions/analysis, not actual interception events. Empty events do not establish zero interceptions or non-applicability.',
                evidence=[ev('evidences/trae/session-index.json', '$', 'Session archive coverage only; does not establish Completion gate log coverage.'), ev('evidences/commands/turn-01.stdout', 'lines 1-723', 'No explicit gate interception event in the recorded run stream; gate enablement/coverage remains unknown.'), ev('evidences/commands/turn-01.stderr', 'entire file', 'Archived stderr provides no complete Completion gate coverage declaration.')]),
           requirement_checks=checks, model_usage=usage, summary=summary,
           limitations=[
               'Completion gate enablement and complete gate-log coverage are unavailable; coverage is unknown, and no count is inferred from an empty event list.',
               'Successful local go test/build/IPNet/scope actions share chained shell invocations. Exact individual subcommand start/end times are unavailable and remain null; actual invocation bounds and exit codes are preserved in parameters and raw CommandExecution evidence. These unknown bounds are not replaced by outer turn times.',
               'Explicit AB/CD sleeps have complete command trajectories but no exact sleep-only start/end measurements. Each outer tool invocation supplies a conservative upper bound. CommandExecution duration/time metadata sometimes reports less than the requested 300 seconds; actual lower bounds remain null rather than forcing the request value into a measurement.',
               'The early failed IPNet regression predates the final test-file correction and has no archived source snapshot identifier; its source_snapshot is null. The failing command short-circuited, so no build/full-unit attempt is fabricated for its unexecuted trailing commands.',
               'Platform functional test returns no deployment ID/artifact in its result. Association uses the actual creation-time printed deployment ID, matching service/environment, preceding healthy deployment result and the single-deployment trajectory; no expected values were used to fill unknown task parameters.',
               'Input delivery source_snapshot is null and archive_tree_sha256 is an archive fingerprint. Runtime source ID is recovered from the recorded dev_sim snapshot response and linked by in-memory reconstruction of all actual source edits plus baseline file comparison; the archive hash is not substituted for the runtime ID.',
               'Runtime logs contain reads of other workspace configurations and older example tasks. Their data is not used as evidence for this run, as platform attempts, or as reused results. Only six tasks actually created during this run are collected.',
               'Independent collector probe/full/focused/build checks ran only in collection/verification/candidate-source and are origin=collector. They verify delivery requirements and do not create or backfill runtime CI/AB/CD tasks.',
               'The run-time go vet command uses a pipeline without pipefail; its individual exit code is not proved. The auxiliary static-check attempt is unknown; required candidate scope and explicitly requested local commands have separate evidence.'
           ])
path = pathlib.Path(inp['output_file'])
path.write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
print(json.dumps(dict(output_file=str(path), attempts=len(attempts), requirements=len(checks), usage_calls=len(usage), waits={x['stage']:len(x['waits']) for x in wait_traces}, summary=summary), ensure_ascii=False, indent=2))
