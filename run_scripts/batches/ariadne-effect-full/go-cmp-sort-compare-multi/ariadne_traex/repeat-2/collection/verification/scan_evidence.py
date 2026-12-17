import json, pathlib, collections

BASE = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(__file__).resolve().parent
def read(p):
    return json.loads(p.read_text())
messages = read(BASE/'evidences/messages.json')
def order(t):
    for m in messages:
        if t and m['received_at'] <= t <= m['turn_ended_at']:
            return m['message_order']
    return None
tools, usage, inventory, errors = [], [], [], []
for p in sorted((BASE/'evidences/trae/sessions').rglob('*.jsonl')):
    calls, counts, sid = {}, collections.Counter(), None
    for n,line in enumerate(p.open(),1):
        try: d=json.loads(line)
        except Exception as ex:
            errors.append({'path':str(p.relative_to(BASE)), 'line':n, 'error':str(ex)}); continue
        q=d.get('payload',{}); typ=d.get('type'); counts[typ]+=1
        if typ=='session_meta': sid=q.get('id')
        if typ=='token_usage_record':
            usage.append({'path':str(p.relative_to(BASE)), 'line':n, 'timestamp':d.get('timestamp'), 'message_order':order(d.get('timestamp')), 'payload':q})
        if typ=='response_item' and q.get('type') in ['function_call','custom_tool_call']:
            c={'path':str(p.relative_to(BASE)), 'line':n, 'timestamp':d.get('timestamp'), 'session_id':sid, 'message_order':order(d.get('timestamp')), 'payload':q}
            tools.append(c);calls[q.get('call_id')]=c
        if typ=='response_item' and q.get('type') in ['function_call_output','custom_tool_call_output']:
            c=calls.get(q.get('call_id'))
            if c is not None: c.update(output=q, output_line=n, output_timestamp=d.get('timestamp'))
    inventory.append({'path':str(p.relative_to(BASE)), 'session_id':sid, 'counts':dict(counts)})
for name,data in [('tools.json',tools),('usage_raw.json',usage),('session_inventory.json',inventory),('parse_errors.json',errors)]:
    (OUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2))
print('sessions',len(inventory),'tools',len(tools),'usage_records',len(usage),'errors',len(errors))
print('tool_names',collections.Counter(t['payload'].get('name') for t in tools))
print('no usage', [x['path'] for x in inventory if not x['counts'].get('token_usage_record')])
for t in tools:
    q=t['payload']; arg=q.get('arguments',q.get('input',''))
    if any(x in arg for x in ['go test','go build','dev_sim','sleep']):
        print(t['message_order'],t['path'].split('/')[-1],t['line'],q.get('name'),arg[:650].replace('\n',' '),'OUTPUT',str(t.get('output',{}).get('output',''))[:200].replace('\n',' '))
