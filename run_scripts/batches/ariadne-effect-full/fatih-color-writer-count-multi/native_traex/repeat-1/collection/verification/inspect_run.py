import json, pathlib, collections, datetime

BASE = pathlib.Path(__file__).resolve().parents[2]
VER = pathlib.Path(__file__).resolve().parent
session = next((BASE / 'evidences/trae/sessions').rglob('*.jsonl'))
rows = [json.loads(x) for x in session.read_text().splitlines()]
messages = json.loads((BASE / 'evidences/messages.json').read_text())
def order(ts):
    return next((m['message_order'] for m in messages if m['received_at'] <= ts <= m['turn_ended_at']), None)
calls, outputs, items = {}, {}, collections.defaultdict(list)
for line, r in enumerate(rows, 1):
    p = r.get('payload', {})
    if p.get('type') == 'function_call':
        calls[p['call_id']] = dict(line=line, timestamp=r['timestamp'], name=p['name'], arguments=json.loads(p['arguments']), message_order=order(r['timestamp']))
    if p.get('type') == 'function_call_output':
        outputs[p['call_id']] = dict(line=line, timestamp=r['timestamp'], output=p['output'])
    if p.get('type') == 'item_completed' and p.get('item', {}).get('id'):
        items[p['item']['id']].append(dict(line=line, timestamp=r['timestamp'], item=p['item']))
normalized = []
for call_id, c in calls.items():
    normalized.append(dict(call_id=call_id, **c, output=outputs.get(call_id), items=items.get(call_id, [])))
(VER / 'call-index.json').write_text(json.dumps(dict(session_path=str(session.relative_to(BASE)), calls=normalized), ensure_ascii=False, indent=2))
print('calls', len(calls), 'outputs', len(outputs), 'unmatched', sorted(set(calls) ^ set(outputs)))
for m in messages:
    n = m['message_order']
    print('\nTURN', n)
    for c in normalized:
        if c['message_order'] == n and (c['name'] in ['Read', 'Edit'] or c['name']=='Bash' and ('go test' in c['arguments']['command'] or 'go build' in c['arguments']['command'] or 'git diff' in c['arguments']['command'])):
            print(c['line'], c['name'], str(c['arguments'].get('file_path', c['arguments'].get('command', '')))[:120], 'output', (c.get('output') or {}).get('line'), ((c.get('output') or {}).get('output', '')[:90] if c['name']=='Edit' else ''))
    for line, r in enumerate(rows, 1):
        if order(r['timestamp']) == n and r.get('payload',{}).get('type')=='reasoning':
            s=' '.join(x.get('text','') for x in r['payload'].get('content',[]))
            if n<9 and any(x in s.lower() for x in ['review','scope','signature','dependency','need to','requirement']):
                print('REASON',line,s[:1200])
