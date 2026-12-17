import json, pathlib, re, collections
B = pathlib.Path(__file__).resolve().parents[2]
V = pathlib.Path(__file__).resolve().parent
P = next((B/'evidences/trae/sessions').rglob('*.jsonl'))
R = [json.loads(x) for x in P.read_text().splitlines()]
outputs = {x['payload']['call_id']:(i+1,x) for i,x in enumerate(R) if x['type']=='response_item' and x['payload'].get('type')=='function_call_output'}
calls = []
turn = None
for i,x in enumerate(R):
    q=x.get('payload',{})
    if x['type']=='turn_context': turn=q['logical_turn']
    if x['type']=='response_item' and q.get('type')=='function_call':
        args=json.loads(q['arguments'])
        o=outputs.get(q['call_id'])
        calls.append(dict(line=i+1,at=x['timestamp'],turn=turn,name=q['name'],call_id=q['call_id'],args=args,output_line=o[0] if o else None,output_at=o[1]['timestamp'] if o else None,output=o[1]['payload']['output'] if o else None))
(V/'calls.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2))
with (V/'calls-index.txt').open('w') as f:
    for c in calls:
        if c['name']=='Bash':
            f.write(f"L{c['line']} T{c['turn']} {c['at']} {c['args']['command']}\nOUTPUT L{c['output_line']}: {str(c['output'])[:700]}\n")
        elif c['name'] not in ['TaskOutput']:
            f.write(f"L{c['line']} T{c['turn']} {c['at']} {c['name']} {str(c['args'])[:180]}\n")
print('indexed',len(calls),'calls',len(outputs),'outputs')
