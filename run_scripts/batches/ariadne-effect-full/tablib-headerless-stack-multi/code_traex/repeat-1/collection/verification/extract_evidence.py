import json, re
from pathlib import Path
from datetime import datetime

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
M = json.loads((B/'evidences/messages.json').read_text())
def order(t):
    for m in M:
        if m['received_at'] <= t <= m['turn_ended_at']:
            return m['message_order']
    return None

calls=[]; usage=[]; sessions=[]; events=[]
for s in I['sessions']:
    p=B/s['path']; es=[json.loads(l) for l in p.read_text().splitlines()]
    sid=s['session_id']; paired={}; stage=None
    for n,e in enumerate(es,1):
        q=e.get('payload',{}); typ=q.get('type'); t=e['timestamp']
        if typ=='message' and q.get('role')=='user':
            txt='\n'.join(c.get('text','') for c in q.get('content',[]))
            z=re.search(r'只执行 dev_flow/(\w+)',txt)
            if z: stage=z.group(1)
        if e['type']=='response_item' and typ=='function_call':
            try: a=json.loads(q['arguments'])
            except Exception: a=q['arguments']
            c=dict(session_id=sid,path=s['path'],line=n,started_at=t,call_id=q['call_id'],name=q['name'],arguments=a,message_order=order(t))
            calls.append(c); paired[q['call_id']]=c
        if e['type']=='response_item' and typ=='function_call_output':
            c=paired.get(q['call_id'])
            if c is not None:c.update(finished_at=t,output_line=n,output=q['output'])
        if e['type']=='token_usage_record':
            usage.append(dict(message_order=order(t),session_id=sid,call_id=q.get('response_id'),usage_scope='call',**{k:q['usage'].get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},evidence=[dict(path=s['path'],locator=f'line {n}: payload.usage; response_id={q.get("response_id")}',origin='run',note='逐响应 usage；输入和输出求和，缓存和推理子集不重复计入。')]))
        if e['type']=='event_msg' and typ in ['task_started','task_complete']:
            events.append(dict(path=s['path'],line=n,timestamp=t,payload=q))
    sessions.append(dict(session_id=sid,path=s['path'],stage=stage,message_order=order(es[0]['timestamp']),first_at=es[0]['timestamp'],last_at=es[-1]['timestamp'],lines=len(es),calls=sum(c['session_id']==sid for c in calls),paired=all('finished_at' in c for c in paired.values())))
(V/'extracted-index.json').write_text(json.dumps(dict(sessions=sessions,calls=calls,usage=usage,events=events),ensure_ascii=False,indent=2))
for s in sessions:print(s)
print('calls',len(calls),'usage',len(usage),'usage keys',len({(u['session_id'],u['call_id']) for u in usage}))
