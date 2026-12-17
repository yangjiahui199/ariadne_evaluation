"""Run the caller's read-only validation; do not collect, score, or mark success."""
import json
import sys
import traceback
from pathlib import Path

sys.dont_write_bytecode=True
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate, make_validator

V=Path(__file__).resolve().parent
B=V.parent.parent
entry=json.loads((B/'collection/collect-input.json').read_text())
report=json.loads(Path(entry['output_file']).read_text())
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
criteria=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
messages={m['message_order']:m for m in json.loads(Path(entry['messages_file']).read_text())}
event_index=json.loads(Path(entry['tool_events_file']).read_text())
try:
    validate(report,make_validator(schema),entry['run'],messages,criteria,B,event_index=event_index)
except Exception:
    (V/'caller-validation-error.log').write_text(traceback.format_exc())
    raise
result={'validation_function':'run_scripts.collector.collect.validate','schema_and_run_identity_checked':True,'all_planned_messages_and_deliveries_checked':True,'summary_and_operational_facts_checked':True,'completion_mode_checked':True,'all_evidence_origins_and_locators_checked':True,'outer_ariadne_trace_rebuilt_and_matched':True,'original_tool_attempt_timing_checked':True,'candidate_file':str(Path(entry['output_file']).relative_to(B)),'platform_wait_seconds':report['summary']['platform_wait_seconds'],'scoring_performed':False,'completion_marker_created':False}
(V/'caller-validation-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
