"""Read-only full validation of this run's persisted collection candidate."""
import hashlib
import json
import sys
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, validate, indexed, validate_operational_facts
from run_scripts.collector.facts import validate_evidence, validate_facts, evidence_rows
from run_scripts.collector.tool_events import validate_attempt_timing
from run_scripts.collector.run_support import validate_completion_mode
from run_scripts.collector.ariadne_execution import load_execution

V = Path(__file__).resolve().parent
B = V.parent.parent
def read(p):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate JSON key: '+key)
            result[key] = value
        return result
    return json.loads(Path(p).read_text(), object_pairs_hook=unique,
                      parse_constant=lambda token: (_ for _ in ()).throw(ValueError('invalid JSON constant '+token)))

I = read(B/'collection/collect-input.json')
REPORT = read(I['output_file'])
SCHEMA = read(B/'case_snapshot/evaluation/collected.schema.json')
CRITERIA = read(B/'case_snapshot/evaluation/scoring.json')
EVENTS = read(I['tool_events_file'])
ACTUAL = indexed(read(I['messages_file']), 'message_order')
CASE = read(B/'case_snapshot/case.json')
MESSAGES = {m['order']: ACTUAL.get(m['order'], {'message_order': m['order'], 'sent_at':None,
            'received_at':None, 'responded_at':None, 'turn_ended_at':None}) for m in CASE['messages']}
VALIDATOR = make_validator(SCHEMA)
ATTEMPTS = indexed(REPORT['stage_attempts'], 'attempt_id')
DELIVERIES = indexed(REPORT['deliveries'], 'delivery_id')

def custom_associations():
    assert REPORT['run'] == I['run']
    archived = read(B/'evidences/collect-input.json')
    assert archived['run'] == I['run'] and archived['delivery_snapshots'] == I['delivery_snapshots']
    assert len({a['task_id'] for a in REPORT['stage_attempts'] if a['task_id']}) == sum(bool(a['task_id']) for a in REPORT['stage_attempts'])
    for d in REPORT['deliveries']:
        assert len({r['attempt_id'] for r in d['stage_refs']}) == len(d['stage_refs'])
    seen = set()
    for u in REPORT['model_usage']:
        key = (u['session_id'], u['call_id'], u['usage_scope'])
        assert key not in seen
        seen.add(key)
    for e in evidence_rows(REPORT):
        assert e['locator'] and (B/e['path']).exists()
        assert e['path'] != 'collection/tool-events.json'
    result = read(V/'snapshot-verification.json')
    d = REPORT['deliveries'][0]
    assert result['source']['result']['snapshot_id'] == d['source_snapshot']
    assert result['test']['result']['snapshot_id'] == read(B/'evidences/dev-flow/implementations/source.json')['test_snapshot']

CHECKS = [
    ('schema', lambda: VALIDATOR.validate(REPORT)),
    ('evidence_paths_origins_and_locators', lambda: validate_evidence(REPORT, B)),
    ('fact_times_associations_summary_and_usage', lambda: validate_facts(REPORT)),
    ('operational_facts', lambda: validate_operational_facts(REPORT, CRITERIA, ATTEMPTS, DELIVERIES)),
    ('objective_completion_mode', lambda: validate_completion_mode(REPORT, B)),
    ('ariadne_execution_raw_verification', lambda: load_execution(REPORT, B, verify_raw=True)),
    ('all_local_attempt_timing', lambda: validate_attempt_timing(REPORT, EVENTS)),
    ('delivery_snapshot_and_usage_associations', custom_associations),
    ('complete_runner_validation', lambda: validate(REPORT, VALIDATOR, I['run'], MESSAGES,
                                                   CRITERIA, B, event_index=EVENTS)),
]
rows=[]
for name, check in CHECKS:
    try:
        check()
        rows.append({'check':name,'status':'passed'})
        print(name+': passed', flush=True)
    except Exception as error:
        rows.append({'check':name,'status':'failed','error':str(error),'traceback':traceback.format_exc()})
        print(name+': failed: '+str(error), flush=True)

report={'candidate_path':str(Path(I['output_file']).relative_to(B)),
        'candidate_sha256':hashlib.sha256(Path(I['output_file']).read_bytes()).hexdigest(),
        'checks':rows,'all_passed':all(row['status']=='passed' for row in rows)}
(V/'full-validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
(V/'full-validation.log').write_text('\n'.join(row['check']+': '+row['status']+
    (' — '+row['error'] if row['status']=='failed' else '') for row in rows)+'\n')
sys.exit(0 if report['all_passed'] else 1)
