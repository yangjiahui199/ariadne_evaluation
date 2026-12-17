import json
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parents[2]
INPUT = json.loads((BASE / 'collection/collect-input.json').read_text())
SESSION_PATH = INPUT['sessions'][0]['path']
EVENTS = [json.loads(l) for l in (BASE / SESSION_PATH).read_text().splitlines()]
calls = []
outputs = {}
turn = 0
for line, event in enumerate(EVENTS, 1):
    payload = event.get('payload', {})
    if event['type'] == 'event_msg' and payload['type'] == 'task_started':
        turn += 1
    if event['type'] == 'response_item' and payload['type'] == 'function_call':
        calls.append(dict(line=line, message_order=turn, timestamp=event['timestamp'],
                          call_id=payload['call_id'], name=payload['name'],
                          arguments=json.loads(payload['arguments'])))
    if event['type'] == 'response_item' and payload['type'] == 'function_call_output':
        outputs[payload['call_id']] = dict(line=line, timestamp=event['timestamp'], output=payload['output'])
for call in calls:
    call['result'] = outputs.get(call['call_id'])
(BASE / 'collection/verification/session_index.json').write_text(
    json.dumps(dict(origin=SESSION_PATH, calls=calls), ensure_ascii=False, indent=2) + '\n')
print('Paired calls:', len(calls), 'outputs:', len(outputs), 'missing:', sum(c['result'] is None for c in calls))
print('Tool types:', Counter(c['name'] for c in calls))
