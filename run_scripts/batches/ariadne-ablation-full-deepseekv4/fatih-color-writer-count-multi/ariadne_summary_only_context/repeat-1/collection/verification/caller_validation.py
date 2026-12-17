"""Run only the caller's read-only candidate validation functions."""
import json
import pathlib
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate, make_validator

V = pathlib.Path(__file__).resolve().parent
R = V.parents[1]
I = json.load(open(R/'collection/collect-input.json'))
report = json.load(open(I['output_file']))
schema = json.load(open(R/'case_snapshot/evaluation/collected.schema.json'))
criteria = json.load(open(R/'case_snapshot/evaluation/scoring.json'))
messages = {m['message_order']: m for m in json.load(open(I['messages_file']))}
events = json.load(open(I['tool_events_file']))
try:
    validate(report, make_validator(schema), I['run'], messages, criteria, R, event_index=events)
except Exception as exc:
    (V/'caller-validation.log').write_text('Read-only caller validation failed:\n'+str(exc)+'\n')
    raise
else:
    (V/'caller-validation.log').write_text('Read-only caller validation passed.\nSchema, run identity, planned messages, dispatch, deliveries, stage references, requirements, facts, operational checks, Completion mode, evidence paths/origins, raw Ariadne execution and original command timing checked.\nNo platform action or completion marker was created.\n')
    print((V/'caller-validation.log').read_text())
