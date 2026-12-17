import json, pathlib, re, hashlib, collections

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
inp = json.loads((R/'collection/collect-input.json').read_text())
messages = json.loads((R/'evidences/messages.json').read_text())
def order(t):
    for m in messages:
        if m['received_at'] and m['turn_ended_at'] and m['received_at'] <= t <= m['turn_ended_at']:
            return m['message_order']
    return None
calls, usages = [], []
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
    rows = [json.loads(l) for l in p.open()]
    sid = next((d['payload']['session_id'] for d in rows if d['type']=='session_meta'),p.stem)
    outputs = {d['payload'].get('call_id'):(i,d) for i,d in enumerate(rows,1) if d['type']=='response_item' and d['payload'].get('type') in ['function_call_output','custom_tool_call_output']}
    for i,d in enumerate(rows,1):
        q=d.get('payload',{})
        if d['type']=='response_item' and q.get('type') in ['function_call','custom_tool_call']:
            j,o=outputs.get(q.get('call_id'),(None,{}))
            raw=q.get('arguments',q.get('input',''))
            try: args=json.loads(raw)
            except (ValueError,TypeError):args=raw
            calls.append(dict(path=str(p.relative_to(R)),line=i,output_line=j,session_id=sid,call_id=q.get('call_id'),name=q.get('name'),args=args,started_at=d['timestamp'],finished_at=o.get('timestamp'),output=o.get('payload',{}).get('output'),message_order=order(d['timestamp'])))
        if d['type']=='token_usage_record':
            usages.append(dict(path=str(p.relative_to(R)),line=i,time=d['timestamp'],message_order=order(d['timestamp']),payload=q))
calls.sort(key=lambda x:x['started_at'])
(V/'tool-index.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2))
(V/'usage-index.json').write_text(json.dumps(usages,ensure_ascii=False,indent=2))
with (V/'relevant-tools.txt').open('w') as f:
    for n,c in enumerate(calls):
        a=json.dumps(c['args'],ensure_ascii=False)
        if c['name'] in ['Bash','exec_command'] and re.search(r'unittest|build_ext|git diff|dev_sim|snapshot|sleep|time\.sleep',a):
            f.write(f"INDEX {n} T{c['message_order']} {c['started_at']} -> {c['finished_at']} {c['path']}:{c['line']}/{c['output_line']}\n{a}\nOUTPUT {str(c['output'])[:2200]}\n\n")
print('calls',len(calls),'usage records',len(usages),'sessions',len(list((R/'evidences/trae/sessions').rglob('*.jsonl'))))
