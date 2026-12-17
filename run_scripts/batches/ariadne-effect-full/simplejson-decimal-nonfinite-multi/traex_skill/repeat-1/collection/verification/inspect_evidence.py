import json
from pathlib import Path

BASE = Path.cwd().parents[1]
INPUT = json.loads((BASE / 'collection/collect-input.json').read_text())
SESSION = BASE / INPUT['sessions'][0]['path']
ROWS = [json.loads(line) for line in SESSION.read_text().splitlines()]
OUTS = {r['payload']['call_id']: (i+1, r) for i, r in enumerate(ROWS) if r.get('payload', {}).get('type') == 'function_call_output'}
turn = 0
events = []
for i, r in enumerate(ROWS):
    p = r.get('payload', {})
    if r['type'] == 'turn_context':
        turn = p['logical_turn']
    if p.get('type') == 'function_call':
        args = json.loads(p['arguments'])
        out = OUTS.get(p['call_id'])
        events.append(dict(line=i+1, timestamp=r['timestamp'], turn=turn, name=p['name'], call_id=p['call_id'], args=args,
            output_line=out[0] if out else None, output_timestamp=out[1]['timestamp'] if out else None, output=out[1]['payload']['output'] if out else None))
(Path.cwd() / 'tool-events.json').write_text(json.dumps(events, indent=2, ensure_ascii=False))
for e in events:
    if e['turn'] <= 8 and e['name'] not in ('Read', 'Grep'):
        args = e['args']
        print(e['turn'], e['line'], e['timestamp'], e['name'], json.dumps(args, ensure_ascii=False)[:250], '=>', e['output_line'], e['output_timestamp'], str(e['output'])[-650:])
