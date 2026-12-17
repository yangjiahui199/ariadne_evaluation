import json
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
calls = []
usage = []
coverage = []
for path in sorted((BASE / 'evidences/trae/sessions').rglob('*.jsonl')):
    rows = [json.loads(s) for s in path.read_text().splitlines()]
    sid = rows[0]['payload']['session_id']
    paired = {}
    for line, row in enumerate(rows, 1):
        payload = row.get('payload', {})
        if row['type'] == 'token_usage_record':
            usage.append({'path': str(path.relative_to(BASE)), 'line': line, 'timestamp': row['timestamp'], **payload})
        if row['type'] == 'response_item' and payload.get('type') == 'function_call':
            item = {'path': str(path.relative_to(BASE)), 'line': line, 'session_id': sid, 'submitted_at': row['timestamp'], 'name': payload['name'], 'call_id': payload['call_id'], 'arguments': json.loads(payload['arguments']), 'responses': []}
            calls.append(item)
            paired[payload['call_id']] = item
        if row['type'] == 'response_item' and payload.get('type') == 'function_call_output':
            if payload['call_id'] in paired:
                paired[payload['call_id']]['responses'].append({'line': line, 'timestamp': row['timestamp'], 'output': payload.get('output')})
    coverage.append({'path': str(path.relative_to(BASE)), 'session_id': sid, 'first_timestamp': rows[0]['timestamp'], 'last_timestamp': rows[-1]['timestamp'], 'lines': len(rows), 'usage_records': sum(x['type'] == 'token_usage_record' for x in rows), 'unpaired_calls': [x['call_id'] for x in paired.values() if not x['responses']], 'task_complete': any(x.get('payload', {}).get('type') == 'task_complete' for x in rows)})
calls.sort(key=lambda x: x['submitted_at'])
(OUT / 'tool-index.json').write_text(json.dumps(calls, ensure_ascii=False, indent=2))
(OUT / 'usage-index.json').write_text(json.dumps(usage, ensure_ascii=False, indent=2))
(OUT / 'session-coverage.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2))
with (OUT / 'commands-review.txt').open('w') as f:
    for i, x in enumerate(calls):
        if x['name'] not in ['Bash', 'TaskOutput']: continue
        f.write(f"\nINDEX {i} {x['submitted_at']} {x['path']}:{x['line']} {x['name']}\n")
        f.write(json.dumps(x['arguments'], ensure_ascii=False) + '\n')
        for r in x['responses']:
            f.write(f"RESPONSE line={r['line']} time={r['timestamp']}\n{str(r['output'])[:1600]}\n")
print('sessions', len(coverage), 'calls', len(calls), 'usage', len(usage), 'unpaired', sum(len(x['unpaired_calls']) for x in coverage))
print('tool names', dict(Counter(x['name'] for x in calls)))
