"""Run the caller's shared read-only validation on this candidate only."""
import sys, json, pathlib
sys.dont_write_bytecode = True
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate, make_validator

v=pathlib.Path(__file__).resolve().parent
r=v.parents[1]
i=json.loads((r/'collection/collect-input.json').read_text())
j=json.loads(pathlib.Path(i['output_file']).read_text())
schema=json.loads((pathlib.Path(i['case_root'])/'evaluation/collected.schema.json').read_text())
criteria=json.loads((pathlib.Path(i['case_root'])/'evaluation/scoring.json').read_text())
messages={m['message_order']:m for m in json.loads(pathlib.Path(i['messages_file']).read_text())}
events=json.loads(pathlib.Path(i['tool_events_file']).read_text())
try:
    validate(j, make_validator(schema), i['run'], messages, criteria, r, event_index=events)
except Exception as exc:
    (v/'public-validation.log').write_text(type(exc).__name__+': '+str(exc)+'\n')
    raise
else:
    (v/'public-validation.log').write_text('Shared caller validation passed: schema, run identity, all planned messages, delivery windows, stage references, requirements, facts/summary, operational evidence, Completion mode, evidence origins/locators, raw Ariadne sequence and all local attempt timings.\n')
    print((v/'public-validation.log').read_text())
