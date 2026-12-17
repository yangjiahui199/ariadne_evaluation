"""Run the caller's complete read-only validation without launching collection."""
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, validate

verification=Path(__file__).resolve().parent
root=verification.parents[1]
inputs=json.loads((root/'collection/collect-input.json').read_text())
candidate=Path(inputs['output_file'])
report=json.loads(candidate.read_text())
schema=json.loads((root/'case_snapshot/evaluation/collected.schema.json').read_text())
criteria=json.loads((root/'case_snapshot/evaluation/scoring.json').read_text())
messages={m['message_order']:m for m in json.loads(Path(inputs['messages_file']).read_text())}
event_index=json.loads(Path(inputs['tool_events_file']).read_text())

validate(report,make_validator(schema),inputs['run'],messages,criteria,root,event_index=event_index)
print(json.dumps(dict(
    validator='run_scripts.collector.collect.validate',
    candidate_path=str(candidate),
    candidate_sha256=hashlib.sha256(candidate.read_bytes()).hexdigest(),
    checks=['schema','run_identity','planned_messages','delivery_windows','stage_and_requirement_refs',
            'time_order_and_summary','operational_facts','completion_mode','evidence_origins_and_locators',
            'ariadne_raw_execution','tool_event_timing'],
    validation_passed=True,
),ensure_ascii=False,indent=2))
