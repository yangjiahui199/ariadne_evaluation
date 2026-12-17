import pathlib,json,collections,re
R=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
inp=json.load(open(R/'collection/collect-input.json')); msgs=json.load(open(R/'evidences/messages.json'))
def order(ts):
    return next((m['message_order'] for m in msgs if m['received_at']<=ts<=m['turn_ended_at']),None)
calls=[]; usage=[]; session_summary=[]
for ss in inp['sessions']:
    entries=[json.loads(x) for x in (R/ss['path']).read_text().splitlines()]
    start=next((x['timestamp'] for x in entries if x.get('payload',{}).get('type')=='task_started'),None)
    outputs={x['payload']['call_id']:(n,x) for n,x in enumerate(entries,1) if x.get('payload',{}).get('type')=='function_call_output'}
    nus=0
    for n,x in enumerate(entries,1):
        p=x.get('payload',{})
        if p.get('type')=='function_call':
            try:a=json.loads(p.get('arguments','{}'))
            except:a={}
            on,ox=outputs.get(p['call_id'],(None,{}))
            calls.append({'session_id':ss['session_id'],'message_order':order(x['timestamp']),'path':ss['path'],'line':n,'timestamp':x['timestamp'],'call_id':p['call_id'],'name':p['name'],'args':a,'output_line':on,'output_timestamp':ox.get('timestamp'),'output':ox.get('payload',{}).get('output')})
        if x.get('type')=='token_usage_record' and p.get('usage'):
            nus+=1;usage.append({'session_id':ss['session_id'],'message_order':order(x['timestamp']),'line':n,'path':ss['path'],'timestamp':x['timestamp'],'call_id':p.get('response_id'),'usage':p['usage']})
    session_summary.append({'session_id':ss['session_id'],'path':ss['path'],'started_at':start,'lines':len(entries),'usage_records':nus})
(V/'event-index.json').write_text(json.dumps({'calls':calls,'usage':usage,'sessions':session_summary},ensure_ascii=False,indent=2)+'\n')
interesting=[]
for c in calls:
    cmd=c['args'].get('command','')
    if c['name']=='Bash' and any(s in cmd for s in ['go test','go build','git diff','gofmt','sleep ','time.sleep','dev_sim ab create','dev_sim cd create','dev_sim compile create','dev_sim deploy create','dev_sim test create']):
        interesting.append({k:v for k,v in c.items() if k not in ['output','args']}|{'command':cmd,'output_tail':str(c['output'])[-450:]})
(V/'action-index.json').write_text(json.dumps(interesting,indent=2,ensure_ascii=False)+'\n')
print('calls',len(calls),'usage',len(usage),'sessions',len(session_summary),'interesting',len(interesting))
for c in interesting:
    if c['message_order']==9 and ('create ' in c['command'] or 'go build' in c['command']): print(json.dumps(c,ensure_ascii=False)[:1700])
