import json
from pathlib import Path
from datetime import datetime

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
INDEX = json.loads((HERE.parent / 'tool-events.json').read_text())['records']
EXECUTION = json.loads((HERE / 'ariadne-execution.json').read_text())
MESSAGES = json.loads((RUN / 'evidences/messages.json').read_text())
_cache = {}

def raw(path):
    if path not in _cache:
        _cache[path] = [json.loads(l) for l in (RUN / path).read_text().splitlines()]
    return _cache[path]

def refs(record, fields=None):
    out = []
    for field, entries in record['evidence'].items():
        if fields is not None and field not in fields:
            continue
        for entry in entries:
            # Read each indexed original event; navigation itself is never evidence.
            raw(entry['path'])[entry['line'] - 1]
            ev = evidence(entry['path'], f"L{entry['line']}", f"{field}; session={record['session_id']}; turn={record['turn_id']}; call={record['call_id']}")
            if ev not in out:
                out.append(ev)
    return out

def payload(record, field='submitted_at'):
    e = record['evidence'].get(field, [])
    return raw(e[0]['path'])[e[0]['line'] - 1]['payload'] if e else {}

def output(record):
    p = payload(record, 'result_observed_at')
    o = p.get('output', '')
    return o if isinstance(o, str) else json.dumps(o, ensure_ascii=False)

def args(record):
    a = payload(record).get('arguments', {})
    if isinstance(a, str):
        try:
            return json.loads(a)
        except ValueError:
            return {'raw': a}
    return a

def evidence(path, locator, note, origin='run'):
    return {'path': path, 'locator': locator, 'origin': origin, 'note': note}

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def seconds(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 6) if start and end and dt(end) >= dt(start) else None

def message_for(time):
    for m in MESSAGES:
        if time and m['received_at'] <= time <= m['turn_ended_at']:
            return m['message_order']
    return None

def tool_ref(record, scope):
    return {k: record[k] for k in ('session_id', 'turn_id', 'call_id')} | {'scope': scope}
