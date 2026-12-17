from collect_lib import I, E, R, M, B, V, raw, output, json_objects
from summary_utils import compute_summary, timestamp_seconds
import json, hashlib, re

c = json.load(open(I['output_file']))
assert c['run'] == I['run']
for actual, original in zip(c['messages'], M):
    for field in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']:
        assert actual[field] == original[field], (actual['message_order'], field)
registry = {(r['session_id'], r['turn_id'], r['call_id']): r for r in R}
observations = json.load(open(V/'platform-observations.json'))
checked_tool_refs = 0

def check_refs(value):
    global checked_tool_refs
    if isinstance(value, dict):
        if {'session_id', 'turn_id', 'call_id', 'scope'} <= value.keys():
            key = (value['session_id'], value['turn_id'], value['call_id'])
            assert key in registry, key
            record = registry[key]
            ref = record['evidence']['submitted_at'][0]
            call = raw(ref['path'], ref['line'])
            assert call['payload']['type'] == 'function_call'
            assert call['payload']['call_id'] == value['call_id']
            assert call['timestamp'] == record['submitted_at']
            checked_tool_refs += 1
        for item in value.values():
            check_refs(item)
    elif isinstance(value, list):
        for item in value:
            check_refs(item)

check_refs(c)
scopes_checked = 0
for a in c['stage_attempts']:
    ref = a['parameters'].get('tool_event_ref')
    if ref is None:
        continue
    record = registry[(ref['session_id'], ref['turn_id'], ref['call_id'])]
    scopes_checked += 1
    if ref['scope'] == 'action_sequence':
        assert a['stage'] in ['requirement_analysis', 'implementation', 'ci.rule_check'], (a['attempt_id'], 'command stage cannot use action_sequence')
        calls = a['parameters']['action_call_ids']
        assert len(calls) > 1
        actions = [registry[(ref['session_id'], ref['turn_id'], call_id)] for call_id in calls]
        assert a['submitted_at'] == min((r['submitted_at'] for r in actions), key=timestamp_seconds)
        assert a['started_at'] == min((r['started_at'] for r in actions if r['started_at']), key=timestamp_seconds)
        if a['finished_at'] is not None:
            assert a['finished_at'] == max((r['finished_at'] for r in actions if r['finished_at']), key=timestamp_seconds)
        assert a['evidence']
    elif a['task_id'] is None and ref['scope'] == 'stage_command':
        for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
            assert a[key] == record[key], (a['attempt_id'], key)
    elif a['task_id'] is None and ref['scope'] == 'command_container':
        assert a['started_at'] is None and a['finished_at'] is None, a['attempt_id']
        for key in ['started_at', 'finished_at', 'result_observed_at']:
            assert a['parameters']['command_interval'][key] == record[key], (a['attempt_id'], key)
        assert a['submitted_at'] == record['submitted_at']
        assert a['result_observed_at'] == record['result_observed_at']
for a in c['stage_attempts']:
    if not a['task_id']:
        continue
    ref = a['parameters']['tool_event_ref']
    record = registry[(ref['session_id'], ref['turn_id'], ref['call_id'])]
    assert a['submitted_at'] == record['submitted_at']
    terminal = next(o for o in observations[a['task_id']]
                    if o['response'].get('created_at') and o['response']['status'] in ['succeeded', 'failed', 'canceled'])
    r = R[terminal['record']]
    archived = next(j for j in json_objects(output(r))
                    if isinstance(j, dict) and j.get('id') == a['task_id'] and j.get('finished_at'))
    assert a['started_at'] == archived['started_at']
    assert a['finished_at'] == archived['finished_at']
    assert a['result_observed_at'] == r['result_observed_at']
    assert a['parameters']['platform_result'] == archived['result']

snapshot_audit = json.load(open(V/'snapshot-verification.json'))
for d in c['deliveries']:
    archived = next(s for s in I['delivery_snapshots'] if s['delivery_id'] == d['delivery_id'])
    root = B/archived['path']
    entries = [{'path': str(p.relative_to(root)), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
               for p in sorted(root.rglob('*')) if p.is_file()]
    assert entries == snapshot_audit[d['delivery_id']]['entries']
    identifier = 'sha256:' + hashlib.sha256(json.dumps(entries, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    assert d['source_snapshot'] == identifier
    assert d['snapshot_at'] == archived['snapshot_at']

for u in c['model_usage']:
    e = u['evidence'][0]
    line = int(re.match(r'L(\d+)', e['locator'])[1])
    original = raw(e['path'], line)['payload']['info']['last_token_usage']
    for field in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
        assert u[field] == original.get(field)

for intercepted in c['completion_interceptions']['events']:
    e = intercepted['evidence'][0]
    line = int(re.match(r'L(\d+)', e['locator'])[1])
    original = raw(e['path'], line)
    assert original['type'] == 'completion_gate.evaluated'
    assert original['status'] == 'incomplete_continue'
    assert original['completion_gate_id'] == intercepted['event_id']
    assert original['created_at'] == intercepted['occurred_at']

assert c['summary'] == compute_summary(c)
report = {
    'run_and_all_message_fields_match_runner': True,
    'tool_event_refs_checked_against_raw_calls': checked_tool_refs,
    'stage_scopes_and_command_boundaries_checked': scopes_checked,
    'all_platform_times_and_results_match_raw_responses': True,
    'all_delivery_content_identifiers_match_archived_sources': True,
    'all_model_usage_fields_match_raw_token_records': True,
    'completion_interceptions_match_original_events': True,
    'all_summary_fields_recomputed_at_original_timestamp_precision': True,
    'platform_wait_seconds': c['summary']['platform_wait_seconds'],
    'candidate_sha256': hashlib.sha256((V/'candidate.json').read_bytes()).hexdigest(),
}
(V/'repair-audit.log').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
