"""Run the caller's complete, read-only validation on this run's candidate."""
import json
import sys
from pathlib import Path
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ENTRY = json.loads((HERE.parent / 'collect-input.json').read_text())
ROOT = Path(ENTRY['run_dir'])
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, read_candidate
from run_scripts.collector.tool_events import validate_attempt_timing

def unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('Duplicate JSON key: ' + key)
        out[key] = value
    return out

def reject_constant(value):
    raise ValueError('Non-finite JSON value: ' + value)

candidate = Path(ENTRY['output_file'])
report = json.loads(candidate.read_text(), object_pairs_hook=unique_object,
                    parse_constant=reject_constant)
assert isinstance(report, dict)
schema = json.loads((Path(ENTRY['case_root']) / 'evaluation/collected.schema.json').read_text())
criteria = json.loads((Path(ENTRY['case_root']) / 'evaluation/scoring.json').read_text())
messages = {m['message_order']: m for m in json.loads((ROOT / 'evidences/messages.json').read_text())}
index = json.loads(Path(ENTRY['tool_events_file']).read_text())
by_ref = {(r['session_id'], r['turn_id'], r['call_id']): r for r in index['records']}

for attempt in report['stage_attempts']:
    ref = attempt['parameters'].get('tool_event_ref')
    if not ref:
        continue
    original = by_ref[tuple(ref[k] for k in ('session_id', 'turn_id', 'call_id'))]
    if ref['scope'] == 'command_container':
        assert attempt['started_at'] is None and attempt['finished_at'] is None, attempt['attempt_id']
        assert attempt['parameters']['command_interval'] == {
            k: original[k] for k in ('started_at', 'finished_at')}, attempt['attempt_id']
        for interval in attempt['parameters']['command_intervals']:
            child = interval['tool_event_ref']
            source = by_ref[tuple(child[k] for k in ('session_id', 'turn_id', 'call_id'))]
            assert all(interval[k] == source[k] for k in
                       ('submitted_at', 'started_at', 'finished_at', 'result_observed_at'))
    if ref['scope'] == 'action_sequence':
        assert attempt['stage'] in ('requirement_analysis', 'implementation', 'ci.rule_check')
        for action in attempt['parameters']['action_refs']:
            assert tuple(action[k] for k in ('session_id', 'turn_id', 'call_id')) in by_ref

validate_attempt_timing(report, index)
validated = read_candidate(candidate, HERE, make_validator(schema), ENTRY['run'],
                           messages, criteria, ROOT, event_index=index)
assert validated == report

# These references are additional collector fields outside the schema's fixed links.
attempts = {a['attempt_id']: a for a in report['stage_attempts']}
for attempt in attempts.values():
    for field in ('local_build_attempt_id', 'local_regression_attempt_id'):
        linked = attempt['parameters'].get(field)
        if linked:
            assert linked in attempts
            assert attempts[linked]['source_snapshot'] == attempt['source_snapshot']
            assert attempts[linked]['result_observed_at'] <= attempt['result_observed_at']

(HERE / 'validation.log').write_text(
    'Validation at ' + datetime.now(timezone.utc).isoformat() + '\n'
    'Strict JSON object, duplicate keys and non-finite values: passed\n'
    'Caller JSON Schema, run/message/delivery identity and cutoff anchors: passed\n'
    'Caller stage IDs, stage_refs, requirement bindings, wait traces and Completion mode: passed\n'
    'Caller original evidence paths/origins/locators and raw Ariadne execution comparison: passed\n'
    'Caller local stage timing association across every attempt: passed\n'
    'Container intervals and action_sequence references: passed\n'
    'Caller complete calculated summary and token deduplication keys: passed\n'
    'Local build/regression component links: passed\n'
    'No scoring, platform tasks or completion marker produced.\n')
print(json.dumps({'output_file': str(candidate), 'caller_complete_validation': 'passed',
                  'messages': len(report['messages']), 'deliveries': len(report['deliveries']),
                  'stage_attempts': len(report['stage_attempts']),
                  'requirement_checks': len(report['requirement_checks'])}, ensure_ascii=False))
