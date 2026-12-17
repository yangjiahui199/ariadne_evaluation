import json, pathlib, collections
B=pathlib.Path(__file__).resolve().parents[2]
V=pathlib.Path(__file__).resolve().parent
inp=json.loads((B/'collection/collect-input.json').read_text())
msgs=json.loads((B/'evidences/messages.json').read_text())
calls=[]; usages=[]; sessions=[]
def order(t):
    for m in msgs:
        if m['received_at']<=t<=m['turn_ended_at']: return m['message_order']
    return None
for ss in inp['sessions']:
    p=B/ss['path']; pending={}; counts=collections.Counter(); first=None; last=None
    for ln,l in enumerate(p.open(),1):
        d=json.loads(l); t=d['timestamp']; pl=d.get('payload',{}); counts[(d['type'],pl.get('type'))]+=1
        first=first or t;last=t
        if d['type']=='response_item' and pl.get('type')=='function_call':
            try:args=json.loads(pl.get('arguments','{}'))
            except:args={'raw':pl.get('arguments')}
            pending[pl['call_id']]={'session_id':ss['session_id'],'path':ss['path'],'line':ln,'id':pl['call_id'],'name':pl['name'],'args':args,'start':t,'order':order(t)}
        elif d['type']=='response_item' and pl.get('type')=='function_call_output':
            c=pending.pop(pl['call_id'],None)
            if c:
                c.update(end=t,out=pl.get('output'),output_line=ln);calls.append(c)
        elif d['type']=='token_usage_record':
            usages.append({'session_id':ss['session_id'],'path':ss['path'],'line':ln,'order':order(t),'time':t,'payload':pl})
    calls.extend(pending.values())
    sessions.append({'session_id':ss['session_id'],'path':ss['path'],'first':first,'last':last,'counts':{str(k):v for k,v in counts.items()},'unpaired':len(pending)})
calls.sort(key=lambda c:c['start'])
(V/'evidence-index.json').write_text(json.dumps({'calls':calls,'usages':usages,'sessions':sessions},ensure_ascii=False,indent=2))
print('sessions',len(sessions),'calls',len(calls),'usage',len(usages),'unpaired',sum(s['unpaired'] for s in sessions))
for c in calls:
    cmd=c['args'].get('command','')
    if ('go test' in cmd or 'go build' in cmd) and len(cmd)<1500:
        print(c['order'],c['start'],c['end'],c['path'].split('/')[-1],c['line'],cmd[:350],str(c['out'])[-180:])
print('SLEEP COUNTS',collections.Counter((c['order'],c['name']) for c in calls if 'sleep' in c['args'].get('command','')))
