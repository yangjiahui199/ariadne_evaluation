import json,sys
from pathlib import Path
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate,make_validator
I=json.load(open('../collect-input.json'));R=Path(I['run_dir']);C=json.load(open(I['output_file']));S=json.load(open(R/'case_snapshot/evaluation/scoring.json'));schema=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'));E=json.load(open(I['tool_events_file']));M={m['message_order']:m for m in json.load(open(I['messages_file']))}
validate(C,make_validator(schema),I['run'],M,S,R,event_index=E)
print('PASS: complete caller validator with original run, all messages, delivery scopes, requirement checks, business states, summaries, waits, Completion mode, all evidence origins and locators, raw Ariadne execution, and all associated tool-event timings.')
Path('authoritative-validation-report.json').write_text(json.dumps({'validator':'run_scripts.collector.collect.validate','output_file':I['output_file'],'full_validation_passed':True,'platform_tasks':[{k:a[k] for k in ['task_id','stage','status','platform_status','result_observed_at']} for a in C['stage_attempts'] if a['task_id']]},ensure_ascii=False,indent=2)+'\n')
