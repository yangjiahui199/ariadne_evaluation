"""Run the caller's complete read-only collection checks; never run or score a task."""
import json,sys
from pathlib import Path
import jsonschema
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import read_candidate

V=Path.cwd().resolve();R=V.parent.parent;inp=json.load(open(V.parent/'collect-input.json'))
schema=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'))
validator=jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker())
original_messages=json.load(open(inp['messages_file']));messages={x['message_order']:x for x in original_messages}
criteria=json.load(open(R/'case_snapshot/evaluation/scoring.json'));index=json.load(open(inp['tool_events_file']))
report={'check':'caller read_candidate / validate, including facts, evidence provenance, outer raw equality and tool-event timing','run_id':inp['run']['run_id']}
try:
    candidate=read_candidate(Path(inp['output_file']),V,validator,inp['run'],messages,criteria,R,event_index=index)
    report.update({'errors':[],'candidate':str(Path(inp['output_file']).relative_to(R)),'stage_attempts':len(candidate['stage_attempts']),'requirements':len(candidate['requirement_checks']),'platform_wait_seconds':candidate['summary']['platform_wait_seconds']})
except Exception as error:
    report['errors']=[type(error).__name__+': '+str(error)]
    (V/'runner-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise
(V/'runner-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
