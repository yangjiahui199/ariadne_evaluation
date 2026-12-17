import json
from pathlib import Path
from datetime import datetime

RUN = Path(__file__).resolve().parents[2]
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
messages = json.loads((RUN / 'evidences/messages.json').read_text())
out = []
for s in inp['sessions']:
    rows = [json.loads(x) for x in (RUN / s['path']).read_text().splitlines()]
    calls = {}
    for i, row in enumerate(rows, 1):
        p = row.get('payload', {})
        if p.get('type') == 'function_call':
            try: args = json.loads(p['arguments'])
            except (ValueError, KeyError): args = p.get('arguments')
            calls[p['call_id']] = dict(path=s['path'], session_id=s['session_id'], line=i, started_at=row['timestamp'], name=p['name'], arguments=args, call_id=p['call_id'])
        elif p.get('type') == 'function_call_output':
            c = calls.get(p['call_id'])
            if c:
                c.update(output_line=i, ended_at=row['timestamp'], output=p.get('output'))
                out.append(c)
    out.extend(c for c in calls.values() if 'output_line' not in c)
out.sort(key=lambda c:c['started_at'])
for c in out:
    c['message_order'] = next((m['message_order'] for m in messages if m['received_at'] <= c['started_at'] <= m['turn_ended_at']), None)
(RUN/'collection/verification/tool_events.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
lines=[]
for n,c in enumerate(out):
    args=json.dumps(c['arguments'],ensure_ascii=False)
    output=str(c.get('output',''))
    lines.append(f"[{n}] T{c['message_order']} {c['started_at']} to {c.get('ended_at')} {c['name']} L{c['line']}-{c.get('output_line')}\nARGS {args}\nOUTPUT {output[:1500]}\n")
(RUN/'collection/verification/tool_events.txt').write_text('\n'.join(lines))
print('Extracted',len(out),'tool calls')
