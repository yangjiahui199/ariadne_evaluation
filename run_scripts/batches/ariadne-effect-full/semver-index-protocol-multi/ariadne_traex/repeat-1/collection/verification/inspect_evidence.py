import json, pathlib, collections, re
B=pathlib.Path(__file__).resolve().parents[2]
V=pathlib.Path(__file__).resolve().parent
def read(p): return json.loads(p.read_text())
msgs=read(B/'evidences/messages.json')
def order(t):
    return next((m['message_order'] for m in msgs if m['received_at']<=t<=m['turn_ended_at']),None)
calls=[]; usage=[]; texts=[]; sessions=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    ds=[json.loads(l) for l in p.read_text().splitlines()]; sid=None; results={}
    for i,d in enumerate(ds,1):
        pl=d.get('payload',{})
        if d.get('type')=='session_meta': sid=pl.get('id',pl.get('session_id'))
        if pl.get('type')=='function_call_output': results[pl['call_id']]={'line':i,'time':d.get('timestamp'),'output':pl.get('output')}
    sessions.append({'path':str(p.relative_to(B)),'session_id':sid,'lines':len(ds)})
    for i,d in enumerate(ds,1):
        pl=d.get('payload',{});t=d.get('timestamp')
        if pl.get('type')=='function_call':
            a=pl.get('arguments')
            try:a=json.loads(a)
            except (ValueError,TypeError):pass
            calls.append({'path':str(p.relative_to(B)),'session_id':sid,'line':i,'time':t,'message_order':order(t),'call_id':pl['call_id'],'name':pl['name'],'args':a,'result':results.get(pl['call_id'])})
        if d.get('type')=='token_usage_record': usage.append({'path':str(p.relative_to(B)),'line':i,'time':t,'message_order':order(t),'payload':pl})
        if pl.get('type')=='message' and pl.get('role')=='assistant': texts.append({'path':str(p.relative_to(B)),'line':i,'time':t,'message_order':order(t),'text':pl.get('content')})
(V/'tool-index.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2))
(V/'usage-index.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2))
(V/'assistant-index.json').write_text(json.dumps(texts,ensure_ascii=False,indent=2))
(V/'session-index.json').write_text(json.dumps(sessions,ensure_ascii=False,indent=2))
print('sessions',len(sessions),'calls',len(calls),'usage',len(usage),'types',collections.Counter(c['name'] for c in calls))
for c in calls:
    a=c['args']; st=json.dumps(a,ensure_ascii=False)
    if c['name']=='Bash' and (c['message_order']!=9 or any(w in st for w in ['pytest','compileall','sleep','time.sleep','monitor','dev_sim snapshot','git diff','git status'])):
        r=c['result']; print(c['message_order'],c['time'],c['line'],c['call_id'],st[:1000], '\nRESULT',str(r and r['output'])[-1400:])
