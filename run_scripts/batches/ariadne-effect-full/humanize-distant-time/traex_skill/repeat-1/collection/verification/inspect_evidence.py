import json
import pathlib
import re
import collections

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SESSION = RUN / INPUT['sessions'][0]['path']
events = [json.loads(line) for line in SESSION.read_text().splitlines()]
calls = {}
outputs = {}
executions = {}
for line, event in enumerate(events, 1):
    payload = event.get('payload', {})
    kind = payload.get('type')
    if kind == 'function_call':
        calls[payload['call_id']] = {'line': line, 'timestamp': event['timestamp'], 'name': payload['name'], 'arguments': json.loads(payload['arguments'])}
    if kind == 'function_call_output':
        outputs[payload['call_id']] = {'line': line, 'timestamp': event['timestamp'], 'output': payload['output']}
    item = payload.get('item', {})
    if item.get('type') == 'CommandExecution':
        executions[item['id']] = {'line': line, 'timestamp': event['timestamp'], 'started_at_ms': payload.get('started_at_ms'), 'completed_at_ms': payload.get('completed_at_ms'), 'item': item}
audit = []
for call_id, call in calls.items():
    row = {'call_id': call_id, **call, 'output': outputs.get(call_id), 'execution': executions.get(call_id)}
    audit.append(row)
(HERE / 'tool_audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
print('calls', len(calls), 'outputs', len(outputs), 'executions', len(executions))
print('tool_names', dict(collections.Counter(call['name'] for call in calls.values())))
print('missing outputs', sorted(calls.keys() - outputs.keys()))
print('bash missing execution', [k for k,v in calls.items() if v['name'] == 'Bash' and k not in executions])
for row in audit:
    args = row['arguments']
    cmd = args.get('command', '')
    if (row['name'] in ('Edit', 'Write') or ' create ' in cmd or ' get ' in cmd or 'diff' in cmd or 'snapshot' in cmd or 'pytest' in cmd or 'compileall' in cmd) and 'sleep' not in cmd:
        out = re.sub(r'\x1b\[[0-9;]*m', '', (row.get('output') or {}).get('output', ''))
        print(row['line'], row['timestamp'], row['call_id'], row['name'], (cmd or args.get('file_path', ''))[:350], 'OUTPUT', out[-500:].replace('\n', ' '))
print('sleep counts', dict(collections.Counter(re.findall(r'\bsleep\s+(\d+)', row['arguments'].get('command', ''))[0] for row in audit if re.search(r'\bsleep\s+(\d+)', row['arguments'].get('command', '')))))
