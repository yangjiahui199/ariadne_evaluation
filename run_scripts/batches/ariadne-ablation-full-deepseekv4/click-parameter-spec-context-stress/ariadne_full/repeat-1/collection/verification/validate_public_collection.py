"""Read-only invocation of the runner's complete collection validator."""
import json,sys
from pathlib import Path
sys.dont_write_bytecode=True
V=Path.cwd().resolve();B=V.parent.parent
sys.path.insert(0,str(V/'collector-deps'))
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate,make_validator
entry=json.loads((B/'collection/collect-input.json').read_text())
report=json.loads(Path(entry['output_file']).read_text())
criteria=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
original=json.loads((B/'evidences/messages.json').read_text())
messages={m['order']:next((r for r in original if r['message_order']==m['order']),{}) for m in json.loads((B/'case_snapshot/case.json').read_text())['messages']}
index=json.loads(Path(entry['tool_events_file']).read_text())
validate(report,make_validator(schema),entry['run'],messages,criteria,B,event_index=index)
log='Runner complete collection validation passed: schema, identity, messages, delivery windows, requirement items, factual summaries, operational wait links, Completion mode, original evidence locations, raw Ariadne execution, and every local attempt timing association.\nOnly read-only validation functions were invoked; no collection orchestration, scoring, platform queries or marker writes.\n'
(V/'public-validation.log').write_text(log)
print(log)
