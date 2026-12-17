"""Run the caller's read-only validation functions on this repeat only."""
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
if sys.version_info[:2]==(3,13):
    sys.path.insert(0,str(HERE/'validation-deps'))
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator,validate
from run_scripts.collector.tool_events import validate_attempt_timing

entry=json.loads((HERE.parent/'collect-input.json').read_text())
run_dir=Path(entry['run_dir'])
candidate=Path(entry['output_file'])
report=json.loads(candidate.read_text())
schema=json.loads((Path(entry['case_root'])/'evaluation/collected.schema.json').read_text())
criteria=json.loads((Path(entry['case_root'])/'evaluation/scoring.json').read_text())
messages={m['message_order']:m for m in json.loads(Path(entry['messages_file']).read_text())}
index=json.loads(Path(entry['tool_events_file']).read_text())

# Audit each timing record individually as well as validating the whole report.
for attempt in report['stage_attempts']:
    validate_attempt_timing({'run':report['run'],'stage_attempts':[attempt]},index)
validate(report,make_validator(schema),entry['run'],messages,criteria,run_dir,event_index=index)
log='Caller complete validate(): passed\n'
log+='All stage command scope/timing checks: passed\n'
log+='Raw outer Ariadne execution and Completion CLI checks: passed\n'
log+='Evidence, schema, IDs, message/delivery windows, and summaries: passed\n'
log+=f'Stage attempts: {len(report["stage_attempts"])}\n'
log+=f'Candidate SHA256: {hashlib.sha256(candidate.read_bytes()).hexdigest()}\n'
(HERE/'caller-validation.log').write_text(log)
print(log,end='')
