import json, pathlib, collections, re
B=pathlib.Path(__file__).resolve().parents[2]
V=pathlib.Path(__file__).resolve().parent
I=json.loads((B/'collection/collect-input.json').read_text())
messages=json.loads((B/'evidences/messages.json').read_text())
def order(t):
    for m in messages:
        if m['received_at'] <= t <= m['turn_ended_at']: return m['message_order']
    return None
commands=[]; sessions=[]; usages=[]
for entry in I['sessions']:
    path=entry['path']; rows=[json.loads(l) for l in (B/path).open()]
    calls={}; outputs={}; usage_count=0
    for n,d in enumerate(rows,1):
        q=d.get('payload',{})
        if q.get('type')=='function_call': calls[q['call_id']]=(n,d)
        elif q.get('type')=='function_call_output': outputs[q['call_id']]=(n,d)
        elif d['type']=='token_usage_record':
            usage_count+=1
            usages.append(dict(path=path,line=n,timestamp=d['timestamp'],payload=q,message_order=order(d['timestamp'])))
    for cid,(n,d) in calls.items():
        q=d['payload'];o=outputs.get(cid)
        try:a=json.loads(q.get('arguments','{}'))
        except: a={}
        commands.append(dict(path=path,line=n,end_line=o[0] if o else None,session_id=entry['session_id'],call_id=cid,name=q['name'],args=a,start=d['timestamp'],end=o[1]['timestamp'] if o else None,output=o[1]['payload']['output'] if o else None,message_order=order(d['timestamp'])))
    sessions.append(dict(path=path,session_id=entry['session_id'],first=rows[0]['timestamp'],last=rows[-1]['timestamp'],calls=len(calls),outputs=len(outputs),usages=usage_count,task_complete=sum(d.get('payload',{}).get('type')=='task_complete' for d in rows)))
commands.sort(key=lambda c:c['start'])
events=[]
for p in sorted((B/'evidences/dev-flow/code-flow').glob('*/*/events.jsonl')):
    for n,l in enumerate(p.open(),1):
        d=json.loads(l)
        if d.get('type')=='item.completed' and d.get('item',{}).get('type')=='command_execution':
            events.append(dict(path=str(p.relative_to(B)),line=n,**d['item']))
for c in commands:
    cmd=c['args'].get('command',c['args'].get('cmd'))
    matches=[e for e in events if e['command']==cmd and e['aggregated_output']==c['output']]
    if len(matches)==1:c['exit_code']=matches[0]['exit_code'];c['event_path']=matches[0]['path'];c['event_line']=matches[0]['line']
for name,data in [('commands-index',commands),('sessions-index',sessions),('usage-index',usages)]:
    (V/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2))
print(json.dumps(sessions,indent=2))
print('Commands',len(commands),'usage records',len(usages),'event commands',len(events))
