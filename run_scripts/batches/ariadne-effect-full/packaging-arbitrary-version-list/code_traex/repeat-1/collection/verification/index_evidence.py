import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
entry = json.loads((ROOT / 'collection/collect-input.json').read_text())
sessions = []
calls = []
for session in entry['sessions']:
    path = session['path']
    rows = [(n, json.loads(line)) for n, line in enumerate((ROOT/path).read_text().splitlines(), 1)]
    outputs = {}
    executions = {}
    for n, row in rows:
        p = row.get('payload', {})
        if row['type'] == 'response_item' and p.get('type') == 'function_call_output':
            outputs.setdefault(p['call_id'], []).append({'line': n, 'timestamp': row['timestamp'], 'output': p.get('output')})
        if row['type'] == 'event_msg' and p.get('type') == 'item_completed' and p.get('item', {}).get('type') == 'CommandExecution':
            executions.setdefault(p['item']['id'], []).append({'line': n, 'timestamp': row['timestamp'], **p})
    for n, row in rows:
        p = row.get('payload', {})
        if row['type'] == 'response_item' and p.get('type') == 'function_call':
            calls.append({'path': path, 'line': n, 'timestamp': row['timestamp'], 'session_id': session['session_id'],
                          'call_id': p['call_id'], 'name': p['name'], 'arguments': json.loads(p['arguments']),
                          'outputs': outputs.get(p['call_id'], []), 'executions': executions.get(p['call_id'], [])})
    usage = [(n, r) for n, r in rows if r['type'] == 'token_usage_record']
    events = [(n, r) for n, r in rows if r['type'] == 'event_msg']
    sessions.append({'path': path, 'session_id': session['session_id'], 'lines': len(rows), 'first': rows[0][1]['timestamp'],
                     'last': rows[-1][1]['timestamp'], 'usage_count': len(usage),
                     'last_usage': usage[-1][1]['payload'] if usage else None,
                     'events': [{'line': n, **r} for n, r in events if r['payload'].get('type') not in ['agent_message', 'agent_reasoning', 'token_count']]})
(OUT/'calls-index.json').write_text(json.dumps(calls, ensure_ascii=False, indent=2))
(OUT/'sessions-index.json').write_text(json.dumps(sessions, ensure_ascii=False, indent=2))
with (OUT/'command-index.txt').open('w') as f:
    for c in calls:
        if c['name'] != 'Bash':
            continue
        command = c['arguments'].get('command', '')
        f.write(f"{c['session_id']} L{c['line']} {c['timestamp']} {c['call_id']}\n{command}\n")
        for o in c['outputs']:
            f.write(f"OUTPUT L{o['line']} {o['timestamp']} {str(o['output'])[:800]}\n")
        f.write('\n')
print('Indexed', len(calls), 'calls from', len(sessions), 'sessions.')
for s in sessions:
    u=s['last_usage'] or {}
    print(s['session_id'], s['first'], s['last'], 'usage records', s['usage_count'], 'thread_usage', u.get('thread_token_usage'))
print('FIRST OUTPUT', json.dumps(calls[0]['outputs'], ensure_ascii=False)[:1300])
