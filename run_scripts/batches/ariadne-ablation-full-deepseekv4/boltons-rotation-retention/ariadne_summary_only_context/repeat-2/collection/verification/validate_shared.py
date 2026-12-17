"""Run the caller's read-only validation functions on this run's candidate."""
import json
import hashlib
import sys
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate, make_validator, validate_operational_facts
from run_scripts.collector.tool_events import validate_attempt_timing
from run_scripts.collector.facts import validate_facts, validate_evidence
from run_scripts.collector.run_support import validate_completion_mode
from run_scripts.collector.ariadne_execution import load_execution

V = Path(__file__).resolve().parent
I = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(I['run_dir'])
P = Path(I['output_file'])
X = json.loads(P.read_text())
S = json.loads((Path(I['case_root']) / 'evaluation/scoring.json').read_text())
SCHEMA = json.loads((Path(I['case_root']) / 'evaluation/collected.schema.json').read_text())
INDEX = json.loads(Path(I['tool_events_file']).read_text())
MESSAGES = {m['message_order']: m for m in json.loads(Path(I['messages_file']).read_text())}
VALIDATOR = make_validator(SCHEMA)
attempts = {a['attempt_id']: a for a in X['stage_attempts']}
deliveries = {d['delivery_id']: d for d in X['deliveries']}

def all_schema_errors():
    errors = list(VALIDATOR.iter_errors(X))
    if errors:
        raise ValueError('\n'.join(f'{e.json_path}: {e.message}' for e in errors))

checks = [
    ('shared_schema_all_fields', all_schema_errors),
    ('shared_facts_and_summaries', lambda: validate_facts(X)),
    ('shared_all_evidence', lambda: validate_evidence(X, R)),
    ('shared_all_attempt_timings', lambda: validate_attempt_timing(X, INDEX)),
    ('shared_operational_facts', lambda: validate_operational_facts(X, S, attempts, deliveries)),
    ('shared_completion_mode', lambda: validate_completion_mode(X, R)),
    ('shared_raw_outer_execution', lambda: load_execution(X, R, verify_raw=True)),
    ('caller_complete_validate', lambda: validate(X, VALIDATOR, I['run'], MESSAGES, S, R, event_index=INDEX)),
]
results = []
for label, function in checks:
    try:
        function()
        results.append({'check': label, 'status': 'passed', 'error': None})
    except Exception as error:
        results.append({'check': label, 'status': 'failed', 'error': str(error), 'traceback': traceback.format_exc()})
report = {'status': 'passed' if all(c['status'] == 'passed' for c in results) else 'failed', 'candidate_sha256': hashlib.sha256(P.read_bytes()).hexdigest(), 'validation_implementation': '/data00/dev_sim_benchmark/run_scripts/collector/collect.py:validate', 'read_only_validation': True, 'checks': results}
(V / 'shared-validation-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
raise SystemExit(0 if report['status'] == 'passed' else 1)
