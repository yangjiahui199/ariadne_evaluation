import json
from pathlib import Path
from collections import Counter

B = Path(__file__).resolve().parents[2]
V = Path(__file__).resolve().parent
inp = json.loads((B / 'collection/collect-input.json').read_text())
session = B / inp['sessions'][0]['path']
events = []
for n, line in enumerate(session.open(), 1):
    event = json.loads(line)
    event['line'] = n
    events.append(event)
calls = {}
order = None
turns = {}
for e in events:
    p = e['payload']
    if e['type'] == 'turn_context':
        order = p['logical_turn']
        turns[p['turn_id']] = order
    if e['type'] == 'response_item' and p.get('type') == 'function_call':
        calls[p['call_id']] = {'line': e['line'], 'at': e['timestamp'], 'order': order, 'name': p['name'], 'args': json.loads(p['arguments']), 'output': None, 'output_line': None, 'observed_at': None}
    if e['type'] == 'response_item' and p.get('type') == 'function_call_output':
        c = calls[p['call_id']]
        c.update(output=p['output'], output_line=e['line'], observed_at=e['timestamp'])
    if e['type'] == 'event_msg' and p.get('type') == 'item_completed':
        item = p.get('item', {})
        cid = item.get('id')
        if cid in calls:
            calls[cid].setdefault('execution_events', []).append(dict(line=e['line'], at=e['timestamp'], started_at_ms=p.get('started_at_ms'), completed_at_ms=p.get('completed_at_ms'), item=item))
(V / 'tool-index.json').write_text(json.dumps(calls, ensure_ascii=False, indent=2))
with (V / 'tool-index.txt').open('w') as f:
    for cid, c in calls.items():
        f.write(f"T{c['order']} L{c['line']}-{c['output_line']} {c['at']} {cid} {c['name']} {json.dumps(c['args'],ensure_ascii=False)}\n")
        f.write('OUTPUT: ' + str(c['output'])[:1000] + '\n\n')
print('indexed', len(events), 'events', len(calls), 'calls')
print('tool names', Counter(c['name'] for c in calls.values()))
