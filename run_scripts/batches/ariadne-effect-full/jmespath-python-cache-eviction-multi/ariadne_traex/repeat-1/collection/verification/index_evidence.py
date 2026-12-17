import json, pathlib, collections
BASE = pathlib.Path(__file__).resolve().parents[2]
V = pathlib.Path(__file__).resolve().parent
inp=json.load(open(BASE/'collection/collect-input.json'))
messages=json.load(open(inp['messages_file']))
def order(t):
    return next((m['message_order'] for m in messages if t and m['received_at']<=t<=m['turn_ended_at']),None)
calls=[]; usages=[]; sessions=[]
for p in sorted((BASE/'evidences/trae/sessions').rglob('*.jsonl')):
    rows=[json.loads(l) for l in p.read_text().splitlines()]
    sid=next(x['payload'].get('session_id',x['payload'].get('id')) for x in rows if x['type']=='session_meta')
    out={x['payload']['call_id']:(n,x) for n,x in enumerate(rows,1) if x['type']=='response_item' and x['payload']['type'] in ('function_call_output','custom_tool_call_output')}
    sessions.append({'session_id':sid,'path':str(p.relative_to(BASE)),'first':rows[0]['timestamp'],'last':rows[-1]['timestamp'],'usage_records':sum(x['type']=='token_usage_record' for x in rows)})
    for n,x in enumerate(rows,1):
        if x['timestamp']>inp['run']['ended_at']:continue
        y=x.get('payload',{});kind=y.get('type')
        if x['type']=='response_item' and kind in ('function_call','custom_tool_call'):
            on,ox=out.get(y['call_id'],(None,None))
            calls.append({'session_id':sid,'path':str(p.relative_to(BASE)),'line':n,'time':x['timestamp'],'message_order':order(x['timestamp']),'name':y['name'],'call_id':y['call_id'],'arguments':y.get('arguments',y.get('input')),'output_line':on,'output_time':ox['timestamp'] if ox else None,'output':ox['payload']['output'] if ox else None})
        if x['type']=='token_usage_record':
            usages.append({'session_id':sid,'call_id':y['turn_id']+':'+y['response_id'],'raw_response_id':y['response_id'],'raw_turn_id':y['turn_id'],'message_order':order(x['timestamp']),'usage_scope':'call','path':str(p.relative_to(BASE)),'line':n,'time':x['timestamp'],**y['usage']})
calls.sort(key=lambda x:x['time'])
(V/'tool_index.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2))
(V/'usage_index.json').write_text(json.dumps(usages,ensure_ascii=False,indent=2))
(V/'session_inventory.json').write_text(json.dumps(sessions,ensure_ascii=False,indent=2))
with open(V/'relevant_calls.txt','w') as f:
    for i,c in enumerate(calls):
        a=c['arguments'] or ''
        if c['name'] in ['Bash','exec_command'] and any(s in a for s in ['unittest','compileall','dev_sim','sleep','sha256','git diff']):
            f.write(f"INDEX {i} T{c['message_order']} {c['time']} {c['name']} {c['path']}:{c['line']} -> {c['output_line']}\n{a}\nOUTPUT {str(c['output'])[:1800]}\n\n")
print('sessions',len(sessions),'calls',len(calls),'usage',len(usages),'unpaired',sum(c['output_line'] is None for c in calls))
