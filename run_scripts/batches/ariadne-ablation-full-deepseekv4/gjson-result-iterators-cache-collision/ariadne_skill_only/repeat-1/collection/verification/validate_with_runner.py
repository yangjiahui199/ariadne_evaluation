import json, sys, hashlib
from pathlib import Path

HERE=Path(__file__).resolve().parent
RUN=HERE.parent.parent
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate, make_validator

inp=json.loads((RUN/'collection/collect-input.json').read_text())
candidate=Path(inp['output_file'])
report=json.loads(candidate.read_text())
schema=json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
criteria=json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
messages={m['message_order']:m for m in json.loads(Path(inp['messages_file']).read_text())}
index=json.loads(Path(inp['tool_events_file']).read_text())
validate(report,make_validator(schema),inp['run'],messages,criteria,RUN,event_index=index)
result={'validator':'run_scripts.collector.collect.validate','passed':True,'scope':'full collection validation including schema, facts, operational constraints, Completion mode, evidence origins, raw Ariadne execution, and tool timing','output_sha256':hashlib.sha256(candidate.read_bytes()).hexdigest()}
(HERE/'runner-validation-repair-2.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
