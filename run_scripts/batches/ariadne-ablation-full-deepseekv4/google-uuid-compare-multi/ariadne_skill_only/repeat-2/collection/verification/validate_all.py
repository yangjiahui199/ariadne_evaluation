"""Run the caller's complete read-only validation against this one repeat."""

import hashlib
import json
import sys
from pathlib import Path

verification=Path(__file__).resolve().parent
repeat=verification.parent.parent
entry=json.loads((repeat/'collection/collect-input.json').read_text())
case_root=Path(entry['case_root'])
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, read_candidate

protected=[repeat/'collection/collect-input.json',repeat/'collection/tool-events.json',repeat/'evidences/collect-input.json',repeat/'evidences/ablation.json',repeat/'evidences/commands.jsonl',repeat/'evidences/cli-invocations.jsonl',repeat/'evidences/messages.json',repeat/'result.json',verification/'ariadne-execution.json']
protected+=list((case_root/'evaluation').glob('*'))
protected=[p for p in protected if p.is_file()]
before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in protected}
case=json.loads((case_root/'case.json').read_text())
original_messages=json.loads(Path(entry['messages_file']).read_text())
messages={m['message_order']:m for m in original_messages}
assert set(messages)=={m['order'] for m in case['messages']}
criteria=json.loads((case_root/'evaluation/scoring.json').read_text())
schema=json.loads((case_root/'evaluation/collected.schema.json').read_text())
event_index=json.loads(Path(entry['tool_events_file']).read_text())
candidate=Path(entry['output_file'])
report=read_candidate(candidate,verification,make_validator(schema),entry['run'],messages,criteria,repeat,event_index=event_index)
after={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in protected}
assert before==after,'Read-only validation changed a protected input'
result={
    'run_id':report['run']['run_id'],
    'candidate_file':str(candidate),
    'candidate_sha256':hashlib.sha256(candidate.read_bytes()).hexdigest(),
    'validation_entry':'run_scripts.collector.collect.read_candidate',
    'checks':[
        'strict JSON and case schema',
        'run identity and exact runner times',
        'all planned message records, actual times and sequential dispatch',
        'all declared delivery windows, stage references and requirement IDs',
        'all four stage times, run bounds and platform/business status consistency',
        'deduplicated usage and every calculated summary field',
        'all AB/CD wait references and bounds',
        'accepted CLI settings and Completion evidence',
        'all evidence origins, paths and actual line locators',
        'Ariadne full execution recomputed from original archive',
        'all local tool-event associations, scopes and direct-command times',
        'protected inputs and case files unchanged',
    ],
    'counts':{k:len(report[k]) for k in ['messages','deliveries','requirement_checks','stage_attempts','model_usage']},
    'protected_file_sha256':before,
}
(verification/'repair-validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
with (verification/'validation.log').open('a') as stream:
    stream.write('Full caller read_candidate validation passed, including facts, summary, evidence origins, raw Ariadne recomputation and original tool-event matching.\n')
print(json.dumps({k:v for k,v in result.items() if k!='protected_file_sha256'},ensure_ascii=False,indent=2))
