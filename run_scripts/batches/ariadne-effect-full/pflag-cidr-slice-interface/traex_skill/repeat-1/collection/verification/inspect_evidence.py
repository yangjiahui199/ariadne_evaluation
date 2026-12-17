import json
import pathlib
import collections

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(__file__).resolve().parent
session = next((ROOT / 'evidences/trae/sessions').rglob('*.jsonl'))
rows = [json.loads(line) for line in session.read_text().splitlines()]
calls = {}
for line, row in enumerate(rows, 1):
    payload = row.get('payload', {})
    if row['type'] == 'response_item' and payload.get('type') == 'function_call':
        calls[payload['call_id']] = {'call_id': payload['call_id'], 'name': payload['name'], 'args': json.loads(payload['arguments']), 'call_line': line, 'called_at': row['timestamp'], 'events': []}
for line, row in enumerate(rows, 1):
    payload = row.get('payload', {})
    if row['type'] == 'response_item' and payload.get('type') == 'function_call_output':
        call = calls.get(payload['call_id'])
        if call:
            call.update(output_line=line, output_at=row['timestamp'], output=payload['output'])
    item = payload.get('item', {})
    if row['type'] == 'event_msg' and item.get('id') in calls:
        calls[item['id']]['events'].append({'line': line, 'timestamp': row['timestamp'], 'payload': payload})
(OUT / 'tool_index.json').write_text(json.dumps({'session_path': str(session.relative_to(ROOT)), 'calls': list(calls.values())}, ensure_ascii=False, indent=2))
for call in calls.values():
    cmd = call['args'].get('command', '')
    if 200 <= call['call_line'] <= 335 or ('sleep' in cmd and (660 < call['call_line'] < 695 or call['call_line'] > 1780)):
        print(call['call_line'], call['name'], call['call_id'], cmd or call['args'].get('file_path'))
        print('output', call.get('output_line'), str(call.get('output'))[:700])
        for event in call['events']:
            payload = event['payload']; item = payload['item']
            print('event', event['line'], item.get('status'), item.get('exit_code'), payload.get('started_at_ms'), payload.get('completed_at_ms'))
print('unmatched_calls', [c['call_id'] for c in calls.values() if 'output' not in c])
print('tool_counts', dict(collections.Counter(c['name'] for c in calls.values())))
