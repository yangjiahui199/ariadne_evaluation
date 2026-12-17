"""Run the caller's read-only validation entry without collection or scoring."""
import json
import pathlib
import sys
from evidence_lib import HERE, INPUT, RUN

sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate, make_validator

report=json.load(open(INPUT['output_file']))
schema=json.load(open(RUN/'case_snapshot/evaluation/collected.schema.json'))
criteria=json.load(open(RUN/'case_snapshot/evaluation/scoring.json'))
messages={m['message_order']:m for m in json.load(open(INPUT['messages_file']))}
event_index=json.load(open(INPUT['tool_events_file']))
validate(report,make_validator(schema),INPUT['run'],messages,criteria,RUN,event_index=event_index)
print(json.dumps({'caller_read_only_validation':'passed','run_id':report['run']['run_id'],
                  'schema':True,'identity_and_messages':True,'delivery_scopes_and_references':True,
                  'facts_and_all_summaries':True,'operational_facts':True,'completion_mode':True,
                  'evidence_paths_and_origins':True,'raw_ariadne_execution':True,'attempt_timing':True},ensure_ascii=False))
