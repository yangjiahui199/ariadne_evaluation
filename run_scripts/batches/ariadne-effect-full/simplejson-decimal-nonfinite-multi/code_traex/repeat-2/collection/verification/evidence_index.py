import json
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parents[2]
V = Path(__file__).resolve().parent
inp = json.loads((BASE/'collection/collect-input.json').read_text())
messages = json.loads((BASE/'evidences/messages.json').read_text())
def order(t):
    return next((m['message_order'] for m in messages if m['received_at'] <= t <= m['turn_ended_at']), None)

calls = []
usage = []
sessions = []
for s in inp['sessions']:
    path = BASE/s['path']
    events = [json.loads(l) for l in path.open()]
    fc = {}
    us = []
    for ln,d in enumerate(events,1):
        p = d.get('payload',{})
        if d['type'] == 'response_item' and p.get('type') == 'function_call':
            try: args = json.loads(p.get('arguments','{}'))
            except Exception: args = {'raw':p.get('arguments')}
            c = dict(session_id=s['session_id'],path=s['path'],line=ln,call_id=p['call_id'],name=p['name'],args=args,started_at=d['timestamp'],finished_at=None,output=None,output_line=None,message_order=order(d['timestamp']))
            fc[p['call_id']]=c
            calls.append(c)
        elif d['type'] == 'response_item' and p.get('type') == 'function_call_output':
            c = fc.get(p.get('call_id'))
            if c:
                c.update(finished_at=d['timestamp'], output=p.get('output'),output_line=ln)
        elif d['type'] == 'token_usage_record':
            us.append(dict(session_id=s['session_id'],path=s['path'],line=ln,time=d['timestamp'],payload=p))
    usage.extend(us)
    sessions.append(dict(**s,first_at=events[0]['timestamp'],last_at=events[-1]['timestamp'],event_count=len(events),calls=len(fc),outputs=sum(c['finished_at'] is not None for c in fc.values()),usage_count=len(us),task_ends=[{'line':i,'time':d['timestamp']} for i,d in enumerate(events,1) if d['type']=='event_msg' and d.get('payload',{}).get('type')=='task_complete']))
(V/'event-index.json').write_text(json.dumps(dict(sessions=sessions,calls=calls,usage=usage),ensure_ascii=False,indent=2))
print(json.dumps(dict(sessions=len(sessions),calls=len(calls),usage=len(usage),unpaired=sum(c['finished_at'] is None for c in calls),names=dict(Counter(c['name'] for c in calls))),ensure_ascii=False))
