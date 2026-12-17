import json, pathlib, re, collections

B = pathlib.Path(__file__).resolve().parents[2]
V = pathlib.Path(__file__).resolve().parent
messages = json.loads((B / 'evidences/messages.json').read_text())
def order(t):
    for m in messages:
        if m['received_at'] <= t <= m['turn_ended_at']:
            return m['message_order']
    return None
calls=[]; usage=[]; stats=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    rows=[json.loads(l) for l in p.read_text().splitlines()]
    sid=rows[0]['payload']['session_id']; pending={}; tokens=[]
    for line,x in enumerate(rows,1):
        pay=x.get('payload',{})
        if x['type']=='response_item' and pay.get('type') in ('function_call','custom_tool_call'):
            c={'session_id':sid,'call_id':pay['call_id'],'name':pay['name'],'arguments':pay.get('arguments',pay.get('input')),'submitted_at':x['timestamp'],'message_order':order(x['timestamp']),'path':str(p.relative_to(B)),'line':line,'result_line':None,'result_at':None,'output':None}
            calls.append(c);pending[pay['call_id']]=c
        if x['type']=='response_item' and pay.get('type') in ('function_call_output','custom_tool_call_output') and pay.get('call_id') in pending:
            c=pending[pay['call_id']]; c.update(result_at=x['timestamp'],result_line=line,output=pay.get('output'))
        if x['type']=='event_msg' and pay.get('type')=='token_count' and pay.get('info'):
            info=pay['info']; tokens.append({'session_id':sid,'timestamp':x['timestamp'],'message_order':order(x['timestamp']),'path':str(p.relative_to(B)),'line':line,'info':info,'response_id':pay.get('context',{}).get('contextUsage',{}).get('responseId')})
    usage.extend(tokens)
    stats.append({'session_id':sid,'path':str(p.relative_to(B)),'lines':len(rows),'tool_calls':len(pending),'unpaired':sum(c['result_line'] is None for c in pending.values()),'usage_records':len(tokens),'task_complete':sum(x.get('payload',{}).get('type')=='task_complete' for x in rows)})
calls.sort(key=lambda c:c['submitted_at'])
(V/'tool-index.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2))
(V/'usage-index.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2))
(V/'session-coverage.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
with (V/'commands-index.txt').open('w') as f:
    for i,c in enumerate(calls):
        f.write(f"{i} T{c['message_order']} {c['submitted_at']} {c['name']} {c['arguments']}\nRESULT {c['result_at']} {str(c['output'])[:1800]}\n")
print('sessions',len(stats),'calls',len(calls),'usage',len(usage),'unpaired',sum(x['unpaired'] for x in stats))
print('tool names',collections.Counter(c['name'] for c in calls))
for i,c in enumerate(calls):
    if re.search(r'go test|make build|make test|sleep|dev_sim|git diff|query.alias|alias_k037|turns.jsonl',str(c['arguments'])):
        print(i,'T'+str(c['message_order']),c['submitted_at'],c['name'],str(c['arguments'])[:230])
