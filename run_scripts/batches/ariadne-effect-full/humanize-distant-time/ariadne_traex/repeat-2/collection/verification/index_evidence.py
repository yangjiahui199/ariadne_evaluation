import json
from pathlib import Path
from collections import Counter

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
calls, tokens, sessions = [], [], []
for s in I['sessions']:
    p = B / s['path']
    if not p.is_file():
        continue
    rows = [(n, json.loads(line)) for n, line in enumerate(p.read_text().splitlines(), 1) if line.strip()]
    outs = {r['payload']['call_id']: (n, r) for n, r in rows if r['type'] == 'response_item' and r['payload'].get('type') == 'function_call_output'}
    for n, r in rows:
        q = r['payload']
        if r['type'] == 'response_item' and q.get('type') == 'function_call':
            try:
                args = json.loads(q['arguments'])
            except (ValueError, KeyError):
                args = {'raw': q.get('arguments')}
            outn, out = outs.get(q['call_id'], (None, None))
            calls.append({'path': s['path'], 'line': n, 'session_id': s['session_id'], 'call_id': q['call_id'], 'name': q['name'], 'arguments': args, 'started_at': r['timestamp'], 'finished_at': out['timestamp'] if out else None, 'output_line': outn, 'output': out['payload']['output'] if out else None})
        if r['type'] == 'token_usage_record':
            tokens.append({'path': s['path'], 'line': n, 'timestamp': r['timestamp'], **q})
    sessions.append({'session_id': s['session_id'], 'path': s['path'], 'rows': len(rows), 'unpaired_calls': sum(1 for c in calls if c['session_id'] == s['session_id'] and c['finished_at'] is None), 'token_records': sum(1 for t in tokens if t['session_id'] == s['session_id']), 'types': dict(Counter(r['type'] for _, r in rows))})
calls.sort(key=lambda c: c['started_at'])
(V/'evidence-index.json').write_text(json.dumps({'sessions': sessions, 'calls': calls, 'tokens': tokens}, ensure_ascii=False, indent=2))
print('sessions',len(sessions),'calls',len(calls),'token_records',len(tokens),'unpaired',sum(s['unpaired_calls'] for s in sessions))
for c in calls:
    cmd=c['arguments'].get('command','')
    if c['name']=='Bash' and len(cmd)<1700 and any(x in cmd for x in ['pytest','compileall','compile create','deploy create','test create','ab create','cd create','git archive']):
        print(c['path'].split('/')[-1],c['line'],c['output_line'],c['started_at'],c['finished_at'],cmd.replace('\n','\\n')[:900], '\nOUTPUT',str(c['output'])[-650:])
