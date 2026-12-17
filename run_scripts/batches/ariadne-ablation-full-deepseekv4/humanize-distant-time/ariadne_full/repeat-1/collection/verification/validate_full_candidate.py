import json
from pathlib import Path
import sys
import traceback

sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, read_candidate

V = Path(__file__).resolve().parent
B = V.parent.parent
def load(path):
    return json.loads((B / path).read_text())
inp = load('collection/collect-input.json')
schema = load('case_snapshot/evaluation/collected.schema.json')
criteria = load('case_snapshot/evaluation/scoring.json')
messages = {m['message_order']: m for m in load('evidences/messages.json')}
try:
    report = read_candidate(V / 'candidate.json', V, make_validator(schema), inp['run'],
                            messages, criteria, B, event_index=load('collection/tool-events.json'))
    result = {'status': 'passed', 'validator': 'run_scripts.collector.collect.read_candidate',
              'checks': ['schema', 'run identity and times', 'all planned messages', 'delivery windows',
                         'unique stages and platform tasks', 'all requirement checks', 'calculated summaries',
                         'operational facts', 'Completion mode', 'evidence provenance and locators',
                         'raw Ariadne execution', 'tool-event scope and timing'],
              'messages': len(report['messages']), 'stage_attempts': len(report['stage_attempts'])}
except Exception as e:
    result = {'status': 'failed', 'error': str(e), 'traceback': traceback.format_exc()}
(V / 'full-candidate-validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(result, ensure_ascii=False, indent=2))
sys.exit(0 if result['status'] == 'passed' else 1)
