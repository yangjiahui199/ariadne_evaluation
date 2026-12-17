import pathlib,json,sys,hashlib
r=pathlib.Path('../..').resolve();v=pathlib.Path('.').resolve()
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate,make_validator,indexed
report=json.loads((v/'candidate.json').read_text());entry=json.loads((r/'collection/collect-input.json').read_text());schema=json.loads((r/'case_snapshot/evaluation/collected.schema.json').read_text());criteria=json.loads((r/'case_snapshot/evaluation/scoring.json').read_text());messages=indexed(json.loads((r/'evidences/messages.json').read_text()),'message_order');events=json.loads((r/'collection/tool-events.json').read_text())
validate(report,make_validator(schema),entry['run'],messages,criteria,r,event_index=events)
log=['Command: python3 validate_runner_rules.py','Validation function: run_scripts.collector.collect.validate','Input: collection/verification/candidate.json','Schema and all runtime collector rules passed, including original tool timing validation.','Read-only validation of this run; no collection runner or platform task executed.',f'Output SHA256: {hashlib.sha256((v/"candidate.json").read_bytes()).hexdigest()}']
(v/'runner-validation.log').write_text('\n'.join(log)+'\n');print('\n'.join(log))
