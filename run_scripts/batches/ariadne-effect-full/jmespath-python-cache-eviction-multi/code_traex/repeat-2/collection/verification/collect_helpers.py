import json
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[2]
VERIFY = Path(__file__).resolve().parent
INPUT = json.loads((ROOT / 'collection/collect-input.json').read_text())

def read(rel):
    return json.loads((ROOT / rel).read_text())

def stamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def seconds(a, b):
    return (stamp(b) - stamp(a)).total_seconds() if a and b else None

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def session_events():
    for s in INPUT['sessions']:
        for line, raw in enumerate((ROOT / s['path']).read_text().splitlines(), 1):
            x = json.loads(raw)
            x['_path'], x['_line'], x['_session'] = s['path'], line, s['session_id']
            yield x

def tool_pairs():
    calls = {}
    pairs = []
    for x in session_events():
        p = x.get('payload', {})
        if x['type'] == 'response_item' and p.get('type') == 'function_call':
            calls[(x['_session'], p['call_id'])] = x
        elif x['type'] == 'response_item' and p.get('type') == 'function_call_output':
            c = calls.get((x['_session'], p['call_id']))
            if c:
                pairs.append((c, x))
    return sorted(pairs, key=lambda z: stamp(z[0]['timestamp']))

if __name__ == '__main__':
    rows = []
    for c, o in tool_pairs():
        p = c['payload']
        try:
            args = json.loads(p.get('arguments', '{}'))
        except ValueError:
            args = p.get('arguments')
        rows.append({'path': c['_path'], 'call_line': c['_line'], 'output_line': o['_line'],
                     'call_id': p['call_id'], 'name': p.get('name'), 'arguments': args,
                     'submitted_at': c['timestamp'], 'observed_at': o['timestamp'],
                     'output': o['payload'].get('output')})
    (VERIFY / 'tool-index.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    print('Indexed', len(rows), 'paired tool calls')
