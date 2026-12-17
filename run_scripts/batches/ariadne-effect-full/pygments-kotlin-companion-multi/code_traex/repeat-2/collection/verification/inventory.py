import json, pathlib, re, collections
B = pathlib.Path(__file__).resolve().parents[2]
V = pathlib.Path(__file__).resolve().parent
I = json.load(open(B/'collection/collect-input.json'))
messages = json.load(open(I['messages_file']))
def order(t):
    return next((m['message_order'] for m in messages if m['received_at'] <= t <= m['turn_ended_at']), None)
calls = []
usage = []
sessions = []
for entry in I['sessions']:
    p = B/entry['path']; pending = {}; counts = collections.Counter(); tokens=[]; starts=[]; ends=[]
    for line, text in enumerate(p.read_text().splitlines(),1):
        o = json.loads(text); q = o.get('payload',{}); counts[(o['type'],q.get('type'))] += 1
        if o['type']=='event_msg' and q.get('type')=='task_started': starts.append(o['timestamp'])
        if o['type']=='event_msg' and q.get('type')=='task_complete': ends.append(o['timestamp'])
        if o['type']=='response_item' and q.get('type')=='function_call':
            try: args=json.loads(q['arguments'])
            except (ValueError,TypeError): args={'raw':q.get('arguments')}
            c=dict(path=entry['path'],line=line,call_id=q['call_id'],name=q['name'],args=args,started_at=o['timestamp'],message_order=order(o['timestamp']),finished_at=None,output=None,output_line=None)
            calls.append(c);pending[q['call_id']]=c
        if o['type']=='response_item' and q.get('type')=='function_call_output':
            c=pending.pop(q['call_id'],None)
            if c: c.update(finished_at=o['timestamp'],output=q['output'],output_line=line)
        if o['type']=='token_usage_record':
            tokens.append(q)
            usage.append(dict(path=entry['path'],line=line,message_order=order(o['timestamp']),**q))
    sessions.append(dict(path=entry['path'],session_id=entry['session_id'],starts=starts,ends=ends,calls=counts[('response_item','function_call')],outputs=counts[('response_item','function_call_output')],usage=len(tokens),final_usage=tokens[-1].get('thread_token_usage') if tokens else None,unpaired=list(pending)))
calls.sort(key=lambda c:c['started_at'])
(V/'tool-index.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2))
(V/'usage-index.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2))
(V/'session-coverage.json').write_text(json.dumps(sessions,ensure_ascii=False,indent=2))
print('sessions',len(sessions),'calls',len(calls),'usage',len(usage),'unpaired',sum(len(s['unpaired']) for s in sessions))
for c in calls:
    command=c['args'].get('command','')
    if c['name'] in ['Bash','bash'] and (re.search(r'(?<![\w])sleep\s*\(?',command) or 'time.sleep' in command):
        print('WAIT',c['started_at'],c['finished_at'],c['call_id'],command[:700])
