import json, collections
from pathlib import Path
B=Path(__file__).resolve().parents[2]
V=Path(__file__).resolve().parent
I=json.loads((B/'collection/collect-input.json').read_text())
M=json.loads((B/'evidences/messages.json').read_text())
def mo(t):
    return next((m['message_order'] for m in M if t and m['received_at']<=t<=m['turn_ended_at']),None)
calls=[];usage=[];stats=[]
for s in I['sessions']:
    p=B/s['path']
    if not p.is_file(): continue
    fc={};out={};uc=[];counts=collections.Counter()
    for n,l in enumerate(p.open(),1):
        x=json.loads(l);y=x.get('payload',{});counts[(x.get('type'),y.get('type'))]+=1
        if x['type']=='response_item' and y.get('type') in ['function_call','custom_tool_call']:
            fc[y['call_id']]={'session_id':s['session_id'],'call_id':y['call_id'],'path':s['path'],'line':n,'time':x['timestamp'],'name':y.get('name'),'arguments':y.get('arguments',y.get('input')),'message_order':mo(x['timestamp'])}
        if x['type']=='response_item' and y.get('type') in ['function_call_output','custom_tool_call_output']:
            out[y['call_id']]={'output_line':n,'output_time':x['timestamp'],'output':y.get('output')}
        if x['type']=='token_usage_record':uc.append({'session_id':s['session_id'],'path':s['path'],'line':n,'record':x,'message_order':mo(x['timestamp'])})
    for cid,c in fc.items(): c.update(out.get(cid,{}));calls.append(c)
    usage+=uc
    stats.append({'session_id':s['session_id'],'calls':len(fc),'outputs':len(out),'usage':len(uc),'missing_outputs':list(set(fc)-set(out))})
calls.sort(key=lambda x:x['time']);usage.sort(key=lambda x:x['record']['timestamp'])
(V/'tool-index.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2))
(V/'usage-index.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2))
(V/'session-inventory.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
print('sessions',len(stats),'tools',len(calls),'usage',len(usage),'missing outputs',sum(len(x['missing_outputs']) for x in stats))
print('token sample',json.dumps(usage[0],ensure_ascii=False)[:2400])
for c in calls:
    a=c.get('arguments') or ''
    if any(k in a for k in ['python3 -m pytest','compileall','dev_sim ', 'sleep ', 'time.sleep']):
        print(calls.index(c),c['message_order'],c['time'],c.get('output_time'),c['name'],a[:240].replace('\n',' '))
