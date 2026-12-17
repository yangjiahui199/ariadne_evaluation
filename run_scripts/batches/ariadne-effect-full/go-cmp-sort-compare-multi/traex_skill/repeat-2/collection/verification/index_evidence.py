import json, pathlib, collections, hashlib

BASE = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(__file__).resolve().parent
inp = json.load(open(BASE / 'collection/collect-input.json'))
messages = json.load(open(inp['messages_file']))
session = BASE / inp['sessions'][0]['path']
rows = [json.loads(x) for x in open(session)]
def order_at(t):
    return next((m['message_order'] for m in messages if m['received_at'] <= t <= m['turn_ended_at']), None)
outputs = {x['payload']['call_id']: (i+1,x) for i,x in enumerate(rows) if x['type']=='response_item' and x['payload'].get('type')=='function_call_output'}
tools=[]
for i,x in enumerate(rows):
    p=x['payload']
    if x['type']=='response_item' and p.get('type')=='function_call':
        oi,o=outputs.get(p['call_id'],(None,{}))
        tools.append(dict(index=len(tools),line=i+1,output_line=oi,started_at=x['timestamp'],returned_at=o.get('timestamp'),message_order=order_at(x['timestamp']),call_id=p['call_id'],name=p['name'],arguments=json.loads(p['arguments']),output=o.get('payload',{}).get('output')))
stdout=[]
for m in messages:
    p=BASE / f"evidences/commands/turn-{m['message_order']:02}.stdout"
    for i,line in enumerate(open(p)):
        x=json.loads(line)
        if x['type']=='item.completed':
            stdout.append(dict(message_order=m['message_order'],line=i+1,path=str(p.relative_to(BASE)),item=x['item']))
index={'session_path':str(session.relative_to(BASE)),'tools':tools,'stdout_items':stdout}
(OUT/'evidence-index.json').write_text(json.dumps(index,ensure_ascii=False,indent=2)+'\n')
print('tool names',collections.Counter(x['name'] for x in tools))
print('stdout item types',collections.Counter(x['item']['type'] for x in stdout))
print('paired tools',len(tools),len(outputs))
usage=[(i+1,x) for i,x in enumerate(rows) if x['type']=='token_usage_record']
print('usage count',len(usage),'unique response ids',len(set(x['payload']['response_id'] for _,x in usage)))
print('last usage',json.dumps(usage[-1],ensure_ascii=False))
for x in tools:
    if x['name']!='Bash': continue
    cmd=x['arguments'].get('command','')
    if 'sleep' in cmd or 'metrics' in cmd: continue
    print(f"TOOL {x['index']} T{x['message_order']} L{x['line']}/{x['output_line']} {x['started_at']} -> {x['returned_at']} {cmd[:700]}")
    print(str(x['output'])[:1000])
