import json
import pathlib
from collections import Counter

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
calls, usages, errors = [], [], []
for entry in I['sessions']:
    p = R / entry['path']
    if p.is_dir():
        continue
    records = []
    for line, raw in enumerate(p.read_text().splitlines(), 1):
        try:
            j = json.loads(raw)
        except Exception as ex:
            errors.append({'path': entry['path'], 'line': line, 'error': str(ex)})
            continue
        records.append((line, j))
    outputs = {}
    for line, j in records:
        q = j.get('payload', {})
        if j.get('type') == 'response_item' and q.get('type') == 'function_call_output':
            outputs[q.get('call_id')] = {'line': line, 'at': j.get('timestamp'), 'output': q.get('output')}
        if j.get('type') == 'token_usage_record':
            usages.append({'path': entry['path'], 'line': line, 'session': entry['session_id'], 'record': j})
    for line, j in records:
        q = j.get('payload', {})
        if j.get('type') == 'response_item' and q.get('type') == 'function_call':
            args = q.get('arguments')
            try:
                args = json.loads(args)
            except Exception:
                pass
            calls.append({'path': entry['path'], 'line': line, 'session': entry['session_id'], 'at': j.get('timestamp'), 'name': q.get('name'), 'id': q.get('call_id'), 'args': args, 'result': outputs.get(q.get('call_id'))})
for name, obj in [('tool_calls.json', calls), ('usage_records.json', usages), ('parse_errors.json', errors)]:
    (V / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')
print('calls', len(calls), Counter(c['name'] for c in calls), 'usage_records', len(usages), 'errors', errors)
print('usage_sample', json.dumps(usages[0], ensure_ascii=False)[:2600] if usages else None)
selected = []
for c in calls:
    args = json.dumps(c['args'], ensure_ascii=False)
    if c['name'] in ['Bash', 'exec_command', 'functions.exec_command', 'functions.clock__sleep', 'clock__sleep'] or 'sleep' in args or ('go test' in args and len(args) < 15000):
        selected.append(c)
(V / 'selected_calls.json').write_text(json.dumps(selected, ensure_ascii=False, indent=2) + '\n')
print('selected',len(selected))
for c in selected[:8]:
    print(c['path'], c['line'], c['at'], c['name'], json.dumps(c['args'], ensure_ascii=False)[:350], 'result',str(c['result'])[:450])
