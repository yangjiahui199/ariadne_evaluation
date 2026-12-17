import json
from pathlib import Path

B = Path(__file__).resolve().parents[2]
V = Path(__file__).resolve().parent
session = next((B / 'evidences/trae/sessions').rglob('*.jsonl'))
rows = [json.loads(line) for line in session.read_text().splitlines()]
messages = json.loads((B / 'evidences/messages.json').read_text())
def order(t):
    for m in messages:
        if m['received_at'] <= t <= m['turn_ended_at']:
            return m['message_order']
    return None
outputs = {r['payload']['call_id']: (i, r) for i, r in enumerate(rows, 1)
           if r['type'] == 'response_item' and r['payload'].get('type') == 'function_call_output'}
calls = []
for i, r in enumerate(rows, 1):
    p = r.get('payload', {})
    if r['type'] != 'response_item' or p.get('type') != 'function_call':
        continue
    oi, out = outputs.get(p['call_id'], (None, {}))
    calls.append(dict(line=i, output_line=oi, call_id=p['call_id'], name=p['name'],
                      arguments=json.loads(p['arguments']), submitted_at=r['timestamp'],
                      observed_at=out.get('timestamp'), order=order(r['timestamp']),
                      output=out.get('payload', {}).get('output')))
(V / 'parsed_calls.json').write_text(json.dumps(calls, ensure_ascii=False, indent=2))
with (V / 'calls_index.txt').open('w') as f:
    for c in calls:
        a=c['arguments']; cmd=a.get('command', str(a))
        out=c['output'] or ''
        f.write(f"L{c['line']}/{c['output_line']} T{c['order']} {c['submitted_at']} -> {c['observed_at']} {c['name']} {c['call_id']}\n{cmd}\nOUTPUT: {str(out)[:350]}\n\n")
print('Parsed', len(calls), 'tool pairs; names:', sorted(set(c['name'] for c in calls)))
