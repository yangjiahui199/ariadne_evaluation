"""Invoke the archived-run collector's read-only candidate validation function."""
import json
import pathlib
import sys

from jsonschema import Draft202012Validator

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate

entry = json.loads((B / 'collection/collect-input.json').read_text())
report = json.loads(pathlib.Path(entry['output_file']).read_text())
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
criteria = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
messages = {m['message_order']: m for m in json.loads(pathlib.Path(entry['messages_file']).read_text())}
event_index = json.loads(pathlib.Path(entry['tool_events_file']).read_text())
validate(report, Draft202012Validator(schema), entry['run'], messages, criteria, B, event_index=event_index)
print(json.dumps({'validation': 'run_scripts.collector.collect.validate', 'read_only_validation': True,
    'candidate_file': entry['output_file'], 'schema_and_run_identity': 'passed',
    'messages_deliveries_requirement_checks': 'passed', 'stage_time_scopes': 'passed',
    'facts_and_summary': 'passed', 'operational_evidence': 'passed',
    'completion_cli_evidence': 'passed', 'evidence_paths_and_locations': 'passed',
    'outer_ariadne_execution_matches_raw': 'passed'}, ensure_ascii=False, indent=2))
