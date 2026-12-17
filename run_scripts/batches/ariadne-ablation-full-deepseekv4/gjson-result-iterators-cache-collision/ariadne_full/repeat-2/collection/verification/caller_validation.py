import json,pathlib,sys
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator,read_candidate,indexed
b=pathlib.Path('../..').resolve();v=pathlib.Path('.').resolve();i=json.loads((b/'collection/collect-input.json').read_text());s=json.loads((b/'case_snapshot/evaluation/collected.schema.json').read_text());criteria=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text());messages=indexed(json.loads((b/'evidences/messages.json').read_text()),'message_order');index=json.loads((b/'collection/tool-events.json').read_text())
x=read_candidate(pathlib.Path(i['output_file']),v,make_validator(s),i['run'],messages,criteria,b,event_index=index)
print(json.dumps({'caller_validation':'passed','run_id':x['run']['run_id'],'all_validation_components':['schema','run_identity','all_planned_messages','delivery_windows','stage_references','all_requirement_checks','stage_time_order','summary_values','wait_bounds','completion_mode','all_evidence_provenance','all_evidence_locators','ariadne_raw_execution_match','all_original_tool_timings'],'no_scoring':True,'no_marker_created':True}))
