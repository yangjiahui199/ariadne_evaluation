import json,sys
from pathlib import Path
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate,make_validator,indexed
p=Path('../collect-input.json');i=json.loads(p.read_text());root=Path(i['run_dir']);case=Path(i['case_root']);report=json.loads(Path(i['output_file']).read_text());criteria=json.loads((case/'evaluation/scoring.json').read_text());schema=json.loads((case/'evaluation/collected.schema.json').read_text());messages=indexed(json.loads(Path(i['messages_file']).read_text()),'message_order');event_index=json.loads(Path(i['tool_events_file']).read_text())
validate(report,make_validator(schema),i['run'],messages,criteria,root,event_index=event_index)
print('Full runner collection validator passed, including source boundaries, facts, external Ariadne evidence and tool-event timing. No scoring or runtime tasks invoked.')
