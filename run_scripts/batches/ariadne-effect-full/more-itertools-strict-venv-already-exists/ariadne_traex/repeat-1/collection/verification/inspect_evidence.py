import json
from pathlib import Path
from collections import Counter

B = Path(__file__).resolve().parents[2]
records = []
types = Counter()
for p in sorted((B / 'evidences/trae/sessions').rglob('*.jsonl')):
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    sid = next((r['payload']['id'] for r in rows if r['type'] == 'session_meta'), p.stem)
    calls = {}
    for n, r in enumerate(rows, 1):
        q = r.get('payload', {})
        types[(r['type'], q.get('type', ''))] += 1
        if r['type'] == 'response_item' and q.get('type') in ['function_call', 'custom_tool_call']:
            calls[q.get('call_id')] = (n, r)
        if r['type'] == 'response_item' and q.get('type') in ['function_call_output', 'custom_tool_call_output']:
            call = calls.get(q.get('call_id'))
            if call:
                cn, c = call
                records.append(dict(session_id=sid, path=str(p.relative_to(B)), call_line=cn, output_line=n,
                                    started_at=c['timestamp'], observed_at=r['timestamp'],
                                    call=c['payload'], output=q))
json.dump(records, open(Path(__file__).parent / 'tool-index.json', 'w'), ensure_ascii=False, indent=2)
print('PAIRED TOOLS',len(records),'TYPES',types)
for x in records:
    c=x['call']; text=str(c.get('arguments',c.get('input','')))
    if any(t in text for t in ['create_env.py','unittest','compileall','diff --','workspace snapshot','sleep','time.sleep','dev_sim get']):
        print(x['path'].split('/')[-1], x['call_line'],x['output_line'],x['started_at'],x['observed_at'],c.get('name'),text[:1800],str(x['output'].get('output',''))[-700:])
