import json, traceback
from pathlib import Path
from run_scripts.collector.collect import make_validator, validate

v=Path(__file__).resolve().parent
b=v.parent.parent
entry=json.loads((b/'collection/collect-input.json').read_text())
report=json.loads(Path(entry['output_file']).read_text())
schema=json.loads((b/'case_snapshot/evaluation/collected.schema.json').read_text())
criteria=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text())
messages={m['message_order']:m for m in json.loads(Path(entry['messages_file']).read_text())}
index=json.loads(Path(entry['tool_events_file']).read_text())
try:
    validate(report,make_validator(schema),entry['run'],messages,criteria,b,event_index=index)
except Exception:
    (v/'caller-validation.log').write_text(traceback.format_exc())
    raise
(v/'caller-validation.log').write_text('PASS: full shared collector.validate; schema, run/message identity, sequential dispatch, delivery windows, stage/task/reference uniqueness, all applicable requirement pairs, timing/order, summaries, Completion CLI mode, recursive evidence provenance, raw Ariadne execution reconstruction, and raw tool event timing. No completion marker generated.\n')
print('Full caller validation: PASS')
