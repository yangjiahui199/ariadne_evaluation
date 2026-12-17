"""Invoke the caller's existing read-only validator on this run's candidate.

This calls no collector orchestration, scorer, marker writer, or platform client.
"""
import sys, json, hashlib
from pathlib import Path

sys.dont_write_bytecode=True
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import read_candidate, make_validator

V=Path(__file__).resolve().parent
inp=json.loads((V.parent/'collect-input.json').read_text())
R=Path(inp['run_dir'])
candidate=Path(inp['output_file'])
schema=json.loads((Path(inp['case_root'])/'evaluation/collected.schema.json').read_text())
criteria=json.loads((Path(inp['case_root'])/'evaluation/scoring.json').read_text())
messages={m['message_order']:m for m in json.loads(Path(inp['messages_file']).read_text())}
index=json.loads(Path(inp['tool_events_file']).read_text())
try:
    report=read_candidate(candidate,V,make_validator(schema),inp['run'],messages,criteria,R,event_index=index)
    result={'validation_function':'run_scripts.collector.collect.read_candidate',
            'candidate_sha256':hashlib.sha256(candidate.read_bytes()).hexdigest(),
            'validation_error':None,'messages':len(report['messages']),
            'deliveries':len(report['deliveries']),'stage_attempts':len(report['stage_attempts'])}
except Exception as e:
    result={'validation_function':'run_scripts.collector.collect.read_candidate',
            'candidate_sha256':hashlib.sha256(candidate.read_bytes()).hexdigest(),
            'validation_error':str(e),'error_type':type(e).__name__}
(V/'caller-validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
if result['validation_error'] is not None:raise SystemExit(1)
