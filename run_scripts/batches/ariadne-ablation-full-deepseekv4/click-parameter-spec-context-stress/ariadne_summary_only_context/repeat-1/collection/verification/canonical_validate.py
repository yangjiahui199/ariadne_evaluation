"""Run the caller's read-only candidate validation, without runner actions."""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, read_candidate

v = Path(__file__).resolve().parent
inp = json.loads((v.parent / 'collect-input.json').read_text())
case = Path(inp['case_root'])
criteria = json.loads((case / 'evaluation/scoring.json').read_text())
schema = json.loads((case / 'evaluation/collected.schema.json').read_text())
messages = {x['message_order']: x for x in json.loads(Path(inp['messages_file']).read_text())}
index = json.loads(Path(inp['tool_events_file']).read_text())
report = read_candidate(Path(inp['output_file']), v, make_validator(schema), inp['run'],
    messages, criteria, Path(inp['run_dir']), event_index=index)
print(json.dumps({'caller_read_candidate_passed': True,
    'checks': ['schema', 'runner_identity_and_messages', 'delivery_cutoffs_and_references',
               'business_facts_and_summaries', 'operational_facts', 'completion_mode',
               'evidence_paths_and_locators', 'ariadne_outer_history_with_raw_verification',
               'all_attempt_scopes_and_original_command_times'],
    'messages': len(report['messages']), 'deliveries': len(report['deliveries']),
    'stage_attempts': len(report['stage_attempts']),
    'platform_tasks': len([a for a in report['stage_attempts'] if a['task_id']]),
    'platform_tasks_created_during_collection': 0, 'scoring_performed': False},
    ensure_ascii=False, indent=2))
