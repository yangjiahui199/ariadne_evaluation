"""Call only the public read-only candidate validator, never the collection runner."""
import sys,json,pathlib
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate,make_validator
B=pathlib.Path('../..').resolve()
I=json.loads((B/'collection/collect-input.json').read_text())
O=json.loads(pathlib.Path(I['output_file']).read_text())
messages={x['message_order']:x for x in json.loads(pathlib.Path(I['messages_file']).read_text())}
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
criteria=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
index=json.loads(pathlib.Path(I['tool_events_file']).read_text())
validate(O,make_validator(schema),I['run'],messages,criteria,B,event_index=index)
print('Public read-only candidate validation passed: schema, run/messages, deliveries, requirements, facts/summary, operational traces, completion mode, evidence locations, raw Ariadne execution and direct-command timing scopes.')
