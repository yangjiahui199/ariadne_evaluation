import json
from pathlib import Path
from collections import Counter

B = Path(__file__).resolve().parents[2]
V = Path(__file__).resolve().parent
inp = json.loads((B/'collection/collect-input.json').read_text())
messages = json.loads((B/'evidences/messages.json').read_text())
index = {'sessions': [], 'tools': [], 'usage': [], 'texts': []}
for spec in inp['sessions']:
    path = spec['path']
    rows = [json.loads(x) for x in (B/path).read_text().splitlines()]
    order = next((m['message_order'] for m in messages if m['received_at'] <= rows[0]['timestamp'] <= m['turn_ended_at']), None)
    rec = {'path':path,'session_id':spec['session_id'],'message_order':order,'first':rows[0]['timestamp'],'last':rows[-1]['timestamp'],'types':dict(Counter(r['type'] for r in rows)),'event_types':dict(Counter(r.get('payload',{}).get('type') for r in rows if r['type']=='event_msg'))}
    index['sessions'].append(rec)
    calls = {}
    for n,r in enumerate(rows,1):
        p = r.get('payload',{})
        if r['type']=='token_usage_record':
            index['usage'].append({'path':path,'line':n,'timestamp':r['timestamp'],'message_order':order,'session_id':spec['session_id'],**p})
        if p.get('type')=='function_call':
            c={'path':path,'line':n,'timestamp':r['timestamp'],'message_order':order,'session_id':spec['session_id'],'name':p['name'],'call_id':p['call_id'],'arguments':p.get('arguments'),'output':None,'output_line':None,'output_timestamp':None}
            calls[p['call_id']]=c
            index['tools'].append(c)
        elif p.get('type')=='function_call_output':
            if p['call_id'] in calls:
                calls[p['call_id']].update(output=p.get('output'),output_line=n,output_timestamp=r['timestamp'])
        elif p.get('type')=='message' and p.get('role')=='assistant':
            index['texts'].append({'path':path,'line':n,'timestamp':r['timestamp'],'message_order':order,'content':p.get('content'),'channel':p.get('channel')})
(V/'event-index.json').write_text(json.dumps(index,ensure_ascii=False,indent=2))
print('sessions',len(index['sessions']),'tools',len(index['tools']),'usage',len(index['usage']))
for s in index['sessions']: print(s['message_order'],s['session_id'],s['first'],s['last'],s['types'],s['event_types'])
print('tool names',Counter(c['name'] for c in index['tools']))
