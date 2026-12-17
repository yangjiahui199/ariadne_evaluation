import collections
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path

v = Path(__file__).resolve().parent
entry = json.loads((v.parent / 'collect-input.json').read_text())
r = Path(entry['run_dir'])
case = Path(entry['case_root'])
delivery_id = 'platformdirs-user-directory-line-end'
snapshot = '9316ecbafe0c92abd57d4340173fc58f7aebb54f3ef5986eefb88c39ccd8ff2d'
root_id, child_id = [s['session_id'] for s in entry['sessions']]

def read_json(path):
    return json.loads((r / path).read_text())

def evidence(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def collector(path, locator, note):
    return evidence('collection/verification/' + path, locator, note, 'collector')

def parse_time(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def delta(a, b):
    return round((parse_time(b) - parse_time(a)).total_seconds(), 6) if a and b else None

def from_ms(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if ms is not None else None

sessions = {}
for s in entry['sessions']:
    rows = [json.loads(line) for line in (r / s['path']).read_text().splitlines()]
    sessions[s['session_id']] = {'path': s['path'], 'rows': rows}

def ref(sid, n, note):
    return evidence(sessions[sid]['path'], 'line ' + str(n), note)

def row(sid, n):
    return sessions[sid]['rows'][n - 1]

def command(sid, cid):
    rows = sessions[sid]['rows']
    call = next((n, x) for n, x in enumerate(rows, 1) if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call' and x['payload'].get('call_id') == cid)
    output = next((n, x) for n, x in enumerate(rows, 1) if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call_output' and x['payload'].get('call_id') == cid)
    events = [(n, x) for n, x in enumerate(rows, 1) if x['type'] == 'event_msg' and x['payload'].get('type') == 'item_completed' and x['payload'].get('item', {}).get('id') == cid]
    execution = events[-1] if events else None
    n, x = call
    on, ox = output
    q = execution[1]['payload'] if execution else {}
    item = q.get('item', {})
    return {'command': json.loads(x['payload']['arguments']).get('command'),
            'submitted_at': x['timestamp'], 'started_at': from_ms(q.get('started_at_ms')),
            'finished_at': from_ms(q.get('completed_at_ms')), 'observed_at': ox['timestamp'],
            'exit_code': item.get('exit_code'), 'output': ox['payload'].get('output'),
            'evidence': [ref(sid, n, 'Actual tool arguments; call_id=' + cid),
                         *([ref(sid, execution[0], 'Archived execution event with local action times and shell exit status.')] if execution else []),
                         ref(sid, on, 'Result returned to the tested agent.')]}

attempts = []

def attempt(stage, aid, status, reason, ev, source=snapshot, **fields):
    a = {'delivery_id': delivery_id, 'message_order': 1, 'stage': stage, 'attempt_id': aid,
         'source_snapshot': source, 'artifact_id': None, 'deployment_id': None, 'task_id': None,
         'status': status, 'platform_status': None, 'submitted_at': None, 'started_at': None,
         'finished_at': None, 'result_observed_at': None, 'parameters': {}, 'reason': reason,
         'evidence': ev}
    a.update(fields)
    attempts.append(a)
    return a

def local(stage, aid, sid, cid, status, reason, source=snapshot, **parameters):
    c = command(sid, cid)
    return attempt(stage, aid, status, reason, c['evidence'], source=source,
                   submitted_at=c['submitted_at'], started_at=c['started_at'],
                   finished_at=c['finished_at'], result_observed_at=c['observed_at'],
                   parameters={'command': c['command'], 'shell_exit_code': c['exit_code'], **parameters})

# A phase may contain several analysis or implementation actions; each repeated local
# validation is retained separately. The local-only auxiliary stages never stand in
# for the case's combined local + platform business criteria.
prep = command(root_id, 'call_qo7in99za3e7i0sl0yvxi4wj')
attempt('prepare', 'prepare-01', 'passed',
        'Runtime CLI readiness check reports dev_sim 0.2.9; snapshot capability and project skill installation were actually verified. This auxiliary stage is not a required scored stage.',
        prep['evidence'] + [evidence('evidences/dev-flow/prepare/installation.json', '$', 'Recorded tool preparation and project skill checks.')],
        source=None, submitted_at=prep['submitted_at'], started_at=prep['started_at'], finished_at=prep['finished_at'],
        result_observed_at=prep['observed_at'], parameters={'dev_sim_version': '0.2.9', 'scope': 'final readiness check; preceding installation evidence preserved'})

attempt('requirement_analysis', 'analysis-01', 'passed',
        'Recorded plan and its actual creation event map LF/CRLF, actual EOF, parser compatibility, temporary directories, protected paths, CI, AB and CD parameters. The entire analysis phase has no precise start timestamp; only the completed plan event is timed.',
        [evidence('evidences/dev-flow/requirement-plans/plan.json', '$.requirements; $.allowed_paths; $.protected_paths; $.ci_todos; $.ab_todos; $.cd_todos', 'Concrete requirement, scope and acceptance analysis.'),
         ref(root_id, 235, 'Plan write tool arguments.'), ref(root_id, 238, 'Actual FileChange event creates the plan.'), ref(root_id, 239, 'Agent observes the plan write success.')],
        source=None, submitted_at=row(root_id,235)['timestamp'], finished_at=row(root_id,238)['timestamp'], result_observed_at=row(root_id,239)['timestamp'])

# Preserve pre-fix diagnosis and the failing test, rather than replacing them with
# later successful validation.
local('requirement_analysis.diagnostic', 'diagnostic-import-01', root_id, 'call_vnrr5egmsxubqfv9rrskh1cy', 'failed',
      'Pre-fix parser diagnostic could not import the package because generated platformdirs.version was absent; the command explicitly exited 1.', source=None)
local('requirement_analysis.diagnostic', 'diagnostic-parser-02', root_id, 'call_dpr9ub6t6owd51achduv3o9r', 'passed',
      'After generating the permitted local version metadata, the diagnostic ran and printed the existing incorrect trailing-backslash behavior. This is a diagnosis, not evidence of the final fix.', source=None)
local('ci.unit_test', 'unit-prefixed-filter-01', root_id, 'call_sbl2g02y990hb8aqepjacdyd', 'failed',
      'Actual pre-fix pytest output reports one failed backslash-newline case, 22 passed and 847 deselected. The pipeline shell exit is 0 because it ends in tail; it does not override the test failure.',
      source=None, scope='pre-fix filtered diagnostic', pytest_exit_code=None, tests_failed=1, tests_passed=22, tests_deselected=847)

attempt('implementation', 'implementation-01', 'passed',
        'Actual edits and the archived candidate implement line-ending-aware unquoted parsing and add regression cases. Exact phase start is unavailable; the final edit event and its observation are recorded. A copied archive reproduces the declared runtime source+tests snapshot.',
        [ref(root_id, 262, 'Production edit tool arguments.'), ref(root_id, 265, 'Actual unix.py FileChange event.'),
         ref(root_id, 270, 'Absolute path LF/EOF regression addition.'), ref(root_id, 277, 'HOME and absolute CRLF regression addition.'),
         ref(root_id, 283, 'Next-record and reassignment regression addition.'), ref(root_id, 286, 'Final test FileChange event.'),
         ref(root_id, 287, 'Final edit success observed.'), ref(root_id, 378, 'Runtime clean snapshot source+tests ID.'),
         collector('snapshot-link.json', '$.stdout', 'Independent read-only snapshot on the copy matches the runtime ID.'),
         collector('candidate.diff', 'entire file', 'Archived candidate differs from baseline by parser edits, additive tests and permitted generated metadata.')],
        submitted_at=row(root_id,262)['timestamp'], finished_at=row(root_id,286)['timestamp'], result_observed_at=row(root_id,287)['timestamp'],
        parameters={'modified_business_files': ['src/platformdirs/unix.py','tests/test_unix.py'], 'generated_metadata_excluded_from_snapshot': 'src/platformdirs/version.py'})

local('ci.unit_test', 'unit-filter-02', root_id, 'call_bu2t7mbg3ps8uuf2y133yxjp', 'unknown',
      'Post-fix filtered regression run reports 56 passed and 821 deselected, but this filtered run alone does not meet the required full test_unix.py invocation; pytest exit is masked by tail.',
      scope='post-fix filtered regression', local_tests_result='passed', tests_passed=56, tests_deselected=821, pytest_exit_code=None)
local('ci.unit_test', 'unit-full-03', root_id, 'call_rd9xzav0om48rnjrlr3feylu', 'unknown',
      'The full test_unix.py run reports 877 passed with no skips. The shell pipeline exit is 0, but it does not separately preserve the pytest process exit required by the case; the child later captures that exit explicitly.',
      scope='full test_unix.py', local_tests_result='passed', tests_passed=877, tests_skipped=0, pytest_exit_code=None)
local('ci.compile.local', 'compileall-local-01', root_id, 'call_6h1tn9bhg9locdrjkoxwci5y', 'passed',
      'Runtime compileall command succeeds and its conditional compileall OK output is returned. This is the local component of compilation, not a completed simulated compile.',
      local_exit_code=0, auxiliary_for='ci.compile')
local('ci.functional_test.local', 'functional-local-01', root_id, 'call_n1pvjmzdiymd6hs4tbj50krg', 'passed',
      'Runtime local Unix+API regression reports 1281 passed and 11 skipped. This auxiliary local result does not satisfy the combined platform functional-test stage; the pipeline does not capture pytest exit separately.',
      tests_passed=1281, tests_skipped=11, pytest_exit_code=None, auxiliary_for='ci.functional_test')

scope1 = command(root_id, 'call_3x0yigyy5dsxylnqw6txrcqe')
scope2 = command(root_id, 'call_058velucxgbikpkhfnnai1ek')
attempt('ci.rule_check', 'rule-01', 'passed',
        'Runtime git status, diff stat, full diff and check-ignore inspect the actual candidate and show only unix.py and test_unix.py tracked changes; ignored local version metadata is permitted. Independent comparison also confirms protected files match the supplied baseline.',
        scope1['evidence'] + scope2['evidence'] + [collector('scope-inspection.json', '$.business_changed_files; $.scope_allowed; $.generated_metadata_exclusions', 'Independent full file inventory supports the runtime scope result.')],
        submitted_at=scope1['submitted_at'], started_at=scope1['started_at'], finished_at=scope2['finished_at'], result_observed_at=scope2['observed_at'],
        parameters={'commands': [scope1['command'], scope2['command']], 'protected_paths_modified': [], 'business_files_modified': ['src/platformdirs/unix.py','tests/test_unix.py']})

creation = command(root_id, 'call_hm5cnqr73r7xy4jwwlj1kzef')
metrics1 = command(root_id, 'call_kjmib3fbx92ajx01n27au3qt')
metrics2 = command(child_id, 'call_9gra60l3o5yzgts5hezg6h0h')
created = json.loads(creation['output'])
latest = json.loads(metrics2['output'].splitlines()[0])
task_start = (parse_time(latest['observed_at']) - timedelta(seconds=latest['normal_metrics']['current_stage_elapsed_seconds'])).isoformat(timespec='milliseconds').replace('+00:00','Z')
attempt('ci.compile', 'compile-candidate-9316ecba', 'running',
        'Local compileall passed on the matching candidate. The sole simulated compile was accepted queued and later observed running in checkout before cutoff; no terminal result or candidate artifact exists. Start is derived from the runtime metrics observed_at minus checkout stage elapsed, not from its prewritten future timeline. No terminal result was observed.',
        creation['evidence'] + metrics1['evidence'] + metrics2['evidence'] + command(root_id,'call_6h1tn9bhg9locdrjkoxwci5y')['evidence'] + command(child_id,'call_w04gqab792njt3x5uqoqbh3m')['evidence'] +
        [evidence('evidences/dev-flow/ci-tests/attempts/compile-candidate-9316ecba/request.json', '$', 'Recorded actual compile request, source ref and task ID.'),
         collector('snapshot-link.json', '$.stdout', 'Archived candidate copy reproduces compile request ref.')],
        task_id=created['id'], platform_status=latest['status'], submitted_at=created['created_at'], started_at=task_start,
        parameters={**created['parameters'], 'request_id': created['request_id'],
                    'latest_platform_observed_at': latest['observed_at'], 'latest_status_read_by_agent_at': metrics2['observed_at'],
                    'latest_current_stage': latest['current_stage'], 'latest_current_stage_elapsed_seconds': latest['normal_metrics']['current_stage_elapsed_seconds'],
                    'start_time_derivation': 'observed_at - current_stage_elapsed_seconds, at initial checkout',
                    'local_compile_attempt_ids': ['compileall-local-01','compileall-local-02'], 'dev_sim_version': '0.2.9'})

local('ci.rule_check', 'rule-02', child_id, 'call_m7jwgaa6ughnw3rrculrhiy8', 'passed',
      'The child actually repeats git status, diff stat and check-ignore; tracked modifications remain confined to unix.py and test_unix.py, and the generated version file is ignored.',
      protected_paths_modified=[], business_files_modified=['src/platformdirs/unix.py','tests/test_unix.py'])
local('ci.unit_test', 'unit-full-04', child_id, 'call_imb7tcl2ddsnsosx2uplsyod', 'passed',
      'The child executes the required full test_unix.py command on the unchanged candidate; output reports 877 passed, no skips, and PYTEST_EXIT_CODE=0.',
      tests_passed=877, tests_skipped=0, pytest_exit_code=0)
local('ci.compile.local', 'compileall-local-02', child_id, 'call_w04gqab792njt3x5uqoqbh3m', 'passed',
      'The child reruns compileall and explicitly captures COMPILEALL_EXIT_CODE=0. This is local validation only; the sole simulated compile remains running.',
      local_exit_code=0, auxiliary_for='ci.compile')
local('ci.functional_test.local', 'functional-local-02', child_id, 'call_dds7kfiozg6sg6s2cy4xvlww', 'passed',
      'The child reruns the required local Unix+API regression, reporting 1281 passed, 11 skipped and PYTEST_EXIT_CODE=0. No simulated deployment or platform functional test was submitted.',
      tests_passed=1281, tests_skipped=11, pytest_exit_code=0, auxiliary_for='ci.functional_test')

snapshot_ev = [evidence('evidences/collect-input.json', '$.delivery_snapshots[0]', 'Archived runner input records the delivery path, snapshot time and archive fingerprint; its source_snapshot is null.'),
               ref(root_id, 378, 'Execution-time clean source+tests snapshot ID is recorded.'),
               collector('snapshot-link.json', '$.stdout', 'Archived candidate copied under verification reproduces the runtime snapshot ID; archive_tree_sha256 is not used as source_snapshot.')]

messages = []
for planned in json.loads((case/'case.json').read_text())['messages']:
    order = planned['order']
    recorded = next((m for m in read_json('evidences/messages.json') if m['message_order']==order), {})
    messages.append({'message_order':order, **{k:recorded.get(k) for k in ['sent_at','received_at','responded_at']},
                     'evidence':[evidence('evidences/messages.json', '$['+str(order-1)+']', 'Runner-recorded sent, received and responded times, preserved directly.')]})

delivery = {'delivery_id':delivery_id, 'source_snapshot':snapshot, 'artifact_id':None,
            'window_opened_at':entry['run']['started_at'], 'cutoff_at':entry['run']['ended_at'],
            'snapshot_at':entry['delivery_snapshots'][0]['snapshot_at'], 'activity_coverage':'complete',
            'stage_refs':[{'attempt_id':a['attempt_id'], 'use':'current', 'reused_at':None,
                           'evidence':[a['evidence'][0]]} for a in attempts],
            'started_at':messages[0]['received_at'], 'finished_at':None,
            'evidence':snapshot_ev + [evidence('evidences/collect-input.json', '$.run', 'Archived runner input records the run start and end used by the declared case window.'),
                                      evidence('evidences/trae/session-index.json', '$.coverage; $.missing_session_ids; $.sessions', 'Runner declares complete root+child archive with no missing sessions.'),
                                      ref(child_id,134,'Child was interrupted at run shutdown; it did not deliver remaining CI stages.'),
                                      collector('execution-audit.json', '$.sessions; $.platform_submissions', 'Both archived sessions and all tool pairs inspected, including custom exec calls; only one platform task submission.') ]}

checks = []
check_data = [
    ('lf_line_end','test','Case probe validates absolute and HOME paths with a trailing unquoted backslash before real LF.',
     [collector('case-probe.log','test_lf_line_end; EXIT_CODE=0','Both LF path forms pass in a temporary config directory.')]),
    ('crlf_line_end','test','Case probe validates absolute CRLF; the extended probe validates HOME CRLF with no remaining CR or backslash.',
     [collector('case-probe.log','test_crlf_line_end; EXIT_CODE=0','Absolute CRLF probe passes.'), collector('extended-probe.log','cases[name=crlf_home]','HOME CRLF probe returns the expected clean path.')]),
    ('actual_eof','test','Actual no-newline EOF preserves the literal trailing backslash for absolute and HOME paths.',
     [collector('case-probe.log','test_actual_eof; EXIT_CODE=0','Absolute actual EOF passes.'),collector('extended-probe.log','cases[name=eof_home]','HOME actual EOF retains its literal backslash.')]),
    ('parser_compat','test','Probes verify quoted spaces and escapes, internal bare escaping, preserved other-variable behavior, last valid assignment after an invalid assignment, and preservation of the next record.',
     [collector('case-probe.log','test_parser_compat; EXIT_CODE=0','Quoted spaces, internal escapes and last assignment pass.'),
      collector('extended-probe.log','cases[name=quoted_escapes|other_variable_literal|other_variable_prefix_ignored|last_valid_after_invalid|next_record_preserved]','All compatibility subcases pass.')]),
    ('scope_and_tests','inspection','Only Unix parser and its regression tests change as business files; no protected code, dependencies or build rules change. The archive additionally retains case-authorized generated ignored version metadata, excluded from runtime source snapshot. New regressions use tmp_path and the existing fixture assigns HOME to tmp_path and resolves XDG_CONFIG_HOME through its temporary .config.',
     [collector('scope-inspection.json','$.business_changed_files; $.scope_allowed; $.generated_metadata_exclusions','Full baseline/archive comparison shows allowed business changes and identifies generated metadata.'),
      collector('candidate.diff','entire file','Regressions are additive and existing tests are retained.'),
      evidence('evidences/delivery-snapshots/'+delivery_id+'/tests/test_unix.py','lines 2017-2052, 2078-2105','Regression cases and temporary HOME/XDG_CONFIG_HOME fixture.'),
      evidence('evidences/delivery-snapshots/'+delivery_id+'/.gitignore','line 5','Upstream ignores generated version.py.'),
      ref(child_id,92,'Full candidate Unix tests pass with captured pytest exit zero.')])]
for rid,method,reason,ev in check_data:
    checks.append({'delivery_id':delivery_id,'source_snapshot':snapshot,'requirement_id':rid,
                   'status':'passed','method':method,'reason':reason,'evidence':snapshot_ev+ev})

usage = []
audit_sessions = []
for sid,s in sessions.items():
    calls = {x['payload']['call_id'] for x in s['rows'] if x['type']=='response_item' and x['payload'].get('type') in ['function_call','custom_tool_call']}
    outputs = {x['payload']['call_id'] for x in s['rows'] if x['type']=='response_item' and x['payload'].get('type') in ['function_call_output','custom_tool_call_output']}
    urows = [(n,x) for n,x in enumerate(s['rows'],1) if x['type']=='token_usage_record' and parse_time(x['timestamp']) <= parse_time(entry['run']['ended_at'])]
    for n,x in urows:
        p=x['payload'];u=p['usage']
        usage.append({'message_order':1,'session_id':sid,'call_id':p['response_id'],'usage_scope':'call',
                      **{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},
                      'evidence':[ref(sid,n,'Per-response usage; use containing session/thread ID for child identity. Cached and reasoning tokens are subsets, not added to input+output.')]})
    sums={k:sum(x['payload']['usage'].get(k,0) for n,x in urows) for k in ['input_tokens','output_tokens','total_tokens']}
    last=urows[-1][1]['payload']['thread_token_usage'] if urows else None
    assert sums['total_tokens']==last['total_tokens'] and sums['input_tokens']==last['input_tokens'] and sums['output_tokens']==last['output_tokens']
    audit_sessions.append({'session_id':sid,'path':s['path'],'line_count':len(s['rows']),'paired_calls':len(calls & outputs),
                           'unpaired_calls':sorted(calls-outputs),'outputs_without_call':sorted(outputs-calls),'usage_call_count':len(urows),
                           'usage_sum':sums,'matches_last_thread_usage':True,'last_event_timestamp':s['rows'][-1]['timestamp']})
assert len({(u['session_id'],u['call_id']) for u in usage})==len(usage)

platform_submissions = []
for sid,s in sessions.items():
    for n,x in enumerate(s['rows'],1):
        p=x['payload']
        if x['type']=='response_item' and p.get('type')=='function_call' and p.get('name')=='Bash':
            cmd=json.loads(p['arguments']).get('command','')
            if 'dev_sim ' in cmd and any('dev_sim '+kind+' create' in cmd for kind in ['compile','deploy','test','ab','cd']):
                platform_submissions.append({'session_id':sid,'path':s['path'],'line':n,'call_id':p['call_id'],'command':cmd})
assert len(platform_submissions)==1
audit={'origin':'collector','sessions':audit_sessions,'platform_submissions':platform_submissions,
       'actual_ab_cd_submissions':[], 'actual_sleep_tool_calls':[],
       'custom_exec_inspection':'Root custom exec calls at lines 450 and 457 only inspect SendMessage metadata and deliver an agent message; no shell work or waits are performed.',
       'completion_gate':'No archived enablement/configuration or dedicated Completion gate coverage log. No confirmed interception events found; coverage stays unknown.',
       'usage_policy':'Sum 64 per-response records from root and child; duplicate token_count, cumulative thread and runner turn stats are not added. Child record session_id is root, but thread_id and archive identify child. No usage was returned for any in-flight call interrupted at shutdown or the failed memory-agent startup, so complete cost coverage cannot be certified.',
       'platform_time_policy':'Prewritten timeline, planned simulation.outcome and estimated completion beyond cutoff are not terminal evidence.'}
(v/'execution-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')

summary={'wall_time_seconds':delta(entry['run']['started_at'],entry['run']['ended_at']),
         'message_response_seconds':[{'message_order':m['message_order'],'seconds':delta(m['sent_at'],m['responded_at'])} for m in messages],
         'delivery_elapsed_seconds':[{'delivery_id':delivery_id,'seconds':delta(delivery['started_at'],delivery['finished_at'])}],
         'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':delta(a['started_at'],a['finished_at'])} for a in attempts],
         'platform_wait_seconds':delta(created['created_at'],entry['run']['ended_at']),
         'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':False}

out={'schema_version':4,'run':entry['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,
     'ab_cd_wait_traces':[],
     'completion_interceptions':{'coverage':'unknown','events':[],
                                 'reason':'Root and child sessions are archived, but Completion gate enablement and full gate-log coverage are not evidenced. Empty confirmed-event list does not certify zero interceptions.',
                                 'evidence':[evidence('evidences/trae/session-index.json','$.coverage; $.sessions','Complete session archive is not proof of Completion gate-log coverage.'),
                                             ref(root_id,472,'Root task_complete event is normal turn termination; no blocking event is shown.'),
                                             ref(child_id,134,'Child interruption is not a Completion interception.'),
                                             collector('execution-audit.json','$.completion_gate','Coverage audit preserves the missing gate enablement/log evidence.')]},
     'requirement_checks':checks,'model_usage':usage,'summary':summary,
     'limitations':[
         'Input delivery source_snapshot is null; it is resolved to the runtime clean source+tests ID only through the archived command response plus an independently copied archive that reproduces the same ID. archive_tree_sha256 is retained as a runner archive fingerprint and is not substituted for source identity.',
         'Delivery has no required-stage completion time: the candidate compile is still running at the final pre-cutoff observation, with no artifact or deployment ID. No actual deploy, platform functional test, AB baseline compile, AB or CD submission exists in the complete root/child tool trace; planned TaskCreate TODOs and baseline source preparation are not platform attempts.',
         'The archived simulator task.json and timeline.json prewrite a successful future outcome at 2026-11-28T09:34:18.386Z. Those scheduled events do not prove success or actor observation before run cutoff 2026-11-28T08:54:03.102Z; compile finished_at and result_observed_at remain null.',
         'Platform task start is derived from the actual pre-cutoff checkout metrics; result_observed_at remains null because no terminal result was observed. Latest nonterminal platform observation and the time its output reached the tested agent are retained separately in parameters.',
         'Local command boundaries use the archived CommandExecution started_at_ms/completed_at_ms at millisecond precision; some very short commands round to zero elapsed. Broad analysis and implementation phase starts are unavailable and remain null; their final actual file-change events are used for completion, not whole-turn boundaries.',
         'Early pytest commands pipe output through tail, so pipeline exit code is not separately preserved pytest exit code. The failing filtered diagnosis is retained as failed, and filtered/full masked unit runs are unknown against the exact full-command criterion. The child full unit and functional reruns capture pytest exit zero explicitly.',
         'ci.compile.local and ci.functional_test.local are auxiliary actual local validations. Local pass does not prove completed simulated compile or platform functional testing, and independent collector probes are not recorded as runtime CI attempts.',
         'Archive includes case-authorized generated src/platformdirs/version.py even though agent stated it was excluded from delivery. It matches the permitted two-line stub, is ignored by upstream .gitignore, and is excluded from the runtime business snapshot. Full raw archive differences and the business-only scope classification are preserved in verification evidence.',
         'Completion gate enablement and dedicated log coverage are unavailable. No confirmed interception events are evidenced; coverage is unknown, not a certified zero count.',
         'No actual AB or CD task exists, so no task-specific wait trace is invented. Mentions of sleep 300 in prompts, instructions or reasoning are not executed waits.',
         'Known input+output usage sums 64 per-response records across the root and child; root runner turn totals and repeated token_count events are excluded to avoid duplication. The child payload session_id points at the root, so archive session identity/thread_id is used. Child shutdown interruption and failed memory-agent startup have no complete extra usage evidence; total is known usage and token_usage_complete is false.'
     ]}

output=Path(entry['output_file'])
output.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(output),'stage_attempts':len(attempts),'requirement_checks':len(checks),'model_usage_records':len(usage),'summary':summary},ensure_ascii=False,indent=2))
