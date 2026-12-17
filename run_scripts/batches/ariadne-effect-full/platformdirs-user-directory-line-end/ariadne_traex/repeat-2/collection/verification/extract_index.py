import json
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
calls = {}
executions = {}
usage = []
sessions = []
for p in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    sid = None
    counts = {'calls': 0, 'outputs': 0, 'usage': 0, 'turns': [], 'complete_turns': []}
    for i, line in enumerate(p.read_text().splitlines(), 1):
        x = json.loads(line)
        v = x.get('payload', {})
        if x['type'] == 'session_meta':
            sid = v.get('session_id', v.get('id'))
        if x['type'] == 'token_usage_record':
            usage.append({'path': str(p.relative_to(B)), 'line': i, 'timestamp': x['timestamp'], 'payload': v})
            counts['usage'] += 1
        if v.get('type') in ['task_started', 'task_complete']:
            counts['turns' if v['type'] == 'task_started' else 'complete_turns'].append(v.get('turn_id'))
        if v.get('type') == 'item_completed' and v.get('item', {}).get('type') == 'CommandExecution':
            item = v['item']
            executions[(sid, item['id'])] = {'line': i, 'event_timestamp': x['timestamp'],
                'started_at_ms': v.get('started_at_ms'), 'completed_at_ms': v.get('completed_at_ms'),
                'status': item.get('status'), 'exit_code': item.get('exit_code'), 'duration': item.get('duration')}
        if x['type'] == 'response_item' and v.get('type') in ['function_call', 'custom_tool_call']:
            args = json.loads(v['arguments']) if 'arguments' in v else {'input': v.get('input')}
            k = (sid, v['call_id'])
            calls[k] = {'session_id': sid, 'call_id': v['call_id'], 'name': v['name'], 'args': args,
                        'submitted_at': x['timestamp'], 'path': str(p.relative_to(B)), 'line': i}
            counts['calls'] += 1
        if x['type'] == 'response_item' and v.get('type') in ['function_call_output', 'custom_tool_call_output']:
            k = (sid, v['call_id'])
            if k not in calls:
                raise ValueError(('unpaired output', p, i))
            calls[k].update(output=v['output'], observed_at=x['timestamp'], output_line=i)
            counts['outputs'] += 1
    sessions.append({'session_id': sid, 'path': str(p.relative_to(B)), **counts})
for key, ex in executions.items():
    if key in calls:
        calls[key]['execution'] = ex
out = {'sessions': sessions, 'calls': sorted(calls.values(), key=lambda c: c['submitted_at']), 'usage': usage}
(V / 'run-index.json').write_text(json.dumps(out, ensure_ascii=False, indent=2))
print('Indexed sessions / calls / usage:', len(sessions), len(calls), len(usage))
for c in out['calls']:
    cmd = c['args'].get('command', '')
    if ('sleep' not in cmd and any(k in cmd for k in ['pytest -q', 'compileall', 'dev_sim compile create', 'dev_sim deploy create', 'dev_sim test create', 'dev_sim ab create', 'dev_sim cd create'])):
        print(c['call_id'], c['submitted_at'], c.get('observed_at'), cmd[:320].replace('\n', ' '))
        print('OUTPUT', str(c.get('output'))[:400])
