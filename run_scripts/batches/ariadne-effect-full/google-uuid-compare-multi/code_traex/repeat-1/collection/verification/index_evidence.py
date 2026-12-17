import json, pathlib, collections, re
BASE = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(__file__).resolve().parent
inp = json.loads((BASE/'collection/collect-input.json').read_text())
messages = json.loads((BASE/'evidences/messages.json').read_text())
def order(t):
    return next((m['message_order'] for m in reversed(messages) if t >= m['received_at']), None)
records = []; usage = []; sessions = []; calls = {}
for spec in inp['sessions']:
    path = spec['path']; data = [json.loads(l) for l in (BASE/path).read_text().splitlines()]
    ss = {'path':path,'session_id':spec['session_id'],'events':len(data),'types':dict(collections.Counter(x['type'] for x in data))}
    for n,x in enumerate(data,1):
        p=x.get('payload',{}); t=x['timestamp']
        if x['type']=='token_usage_record': usage.append({'path':path,'line':n,'timestamp':t,'payload':p,'message_order':order(t)})
        if x['type']=='response_item' and p.get('type')=='function_call':
            args=json.loads(p['arguments']); cid=p['call_id']
            calls[(spec['session_id'],cid)]={'path':path,'line':n,'timestamp':t,'session_id':spec['session_id'],'call_id':cid,'name':p['name'],'arguments':args,'message_order':order(t),'completions':[]}
        if x['type']=='event_msg' and p.get('type')=='item_completed':
            item=p['item']; cid=item.get('id'); key=(spec['session_id'],cid)
            if item.get('type')=='CommandExecution' and key in calls:
                calls[key]['completions'].append({'line':n,'timestamp':t,'item':item})
        if x['type']=='response_item' and p.get('type')=='function_call_output':
            key=(spec['session_id'],p['call_id'])
            if key in calls: calls[key]['output']={'line':n,'timestamp':t,'text':p['output']}
    ss['first_at']=data[0]['timestamp'];ss['last_at']=data[-1]['timestamp'];sessions.append(ss)
records=sorted(calls.values(),key=lambda x:x['timestamp'])
(OUT/'evidence-index.json').write_text(json.dumps({'sessions':sessions,'calls':records,'usage':usage},ensure_ascii=False,indent=2))
for m in messages:
    o=m['message_order'];cs=[r for r in records if r['message_order']==o and r['name']=='Bash']
    print('TURN',o,'bash',len(cs))
    for r in cs:
        cmd=r['arguments'].get('command','')
        if re.search(r'(?<![\w])go (?:test|build) ',cmd) and not re.search(r'^(?:cat|python).*',cmd,re.S):
            comps=r['completions'];last=comps[-1] if comps else {};item=last.get('item',{})
            print(r['timestamp'],r['call_id'],cmd[:210].replace('\n',' '),'exit',item.get('exit_code'),'last',last.get('timestamp'))
print('WAIT CALLS')
for r in records:
    cmd=r['arguments'].get('command','')
    if r['name']=='Bash' and re.search(r'\bsleep\s|time\.sleep\(',cmd):
        print(r['timestamp'],r['call_id'],cmd[:220].replace('\n',' '),'completed',[(c['item'].get('source'),c['item'].get('status'),c['item'].get('exit_code'),c['timestamp']) for c in r['completions']])
