"""Invoke the caller's complete read-only validation without running collection."""
import json,sys,traceback
from pathlib import Path
sys.path.insert(0,'/data00/dev_sim_benchmark')
import jsonschema
from run_scripts.collector.collect import validate

V=Path(__file__).resolve().parent
R=V.parent.parent
entry=json.loads((R/'collection/collect-input.json').read_text())
report=json.loads(Path(entry['output_file']).read_text())
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
criteria=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
messages={m['message_order']:m for m in json.loads(Path(entry['messages_file']).read_text())}
validator=jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker())
try:
    validate(report,validator,entry['run'],messages,criteria,R,
             event_index=json.loads(Path(entry['tool_events_file']).read_text()))
    log={'validation':'passed','validator':'run_scripts.collector.collect.validate',
         'scope':['schema','run identity','all planned message times and dispatch',
                  'delivery windows and stage references','requirement scope and snapshots',
                  'all stage timelines and summary arithmetic','operational facts',
                  'Objective/Completion mode','all evidence origins, paths and locators',
                  'outer Ariadne sequence against raw archive','original tool timing references'],
         'notes':'Read-only validation of this candidate; no scores or completion marker generated.'}
except Exception as exc:
    log={'validation':'failed','error_type':type(exc).__name__,'error':str(exc),'traceback':traceback.format_exc()}
(V/'caller-validation.log').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(log,ensure_ascii=False,indent=2))
raise SystemExit(log['validation']!='passed')
