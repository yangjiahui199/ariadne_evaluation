"""Call shared read-only collection validation; do not run collection or scoring."""
import json
from pathlib import Path
from run_scripts.collector.collect import validate, indexed
from run_scripts.evaluator.input_checks import make_validator

V=Path(__file__).resolve().parent
B=V.parent.parent
entry=json.loads((B/'collection/collect-input.json').read_text())
report=json.loads(Path(entry['output_file']).read_text())
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
criteria=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
messages=indexed(json.loads(Path(entry['messages_file']).read_text()),'message_order')
index=json.loads(Path(entry['tool_events_file']).read_text())
validate(report,make_validator(schema),entry['run'],messages,criteria,B,event_index=index)
print('Official collection.validate passed: schema, identity, messages, deliveries, stage links, facts, summaries, operational facts, completion mode, evidence provenance, raw external execution and attempt timing')
