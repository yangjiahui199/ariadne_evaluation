"""Invoke the caller's read-only collection validator, without collection setup."""
import json
import pathlib
import sys

sys.dont_write_bytecode=True
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, read_candidate

V=pathlib.Path(__file__).resolve().parent
I=json.loads((V.parent/'collect-input.json').read_text())
R=pathlib.Path(I['run_dir'])
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
criteria=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
messages={m['message_order']:m for m in json.loads(pathlib.Path(I['messages_file']).read_text())}
event_index=json.loads(pathlib.Path(I['tool_events_file']).read_text())
report=read_candidate(pathlib.Path(I['output_file']),V,make_validator(schema),I['run'],messages,criteria,R,event_index=event_index)
print('Caller full collection validation: passed')
print('Includes Schema, run/messages/deliveries/requirements, facts and summaries, operational conditions, Completion mode, all evidence paths and line ranges, raw Ariadne execution consistency, and every local attempt timing reference.')
print(f"Records: messages={len(report['messages'])}, deliveries={len(report['deliveries'])}, attempts={len(report['stage_attempts'])}, requirement_checks={len(report['requirement_checks'])}, model_usage={len(report['model_usage'])}")
print('Read-only validation; no platform task, score, or completion marker created.')
