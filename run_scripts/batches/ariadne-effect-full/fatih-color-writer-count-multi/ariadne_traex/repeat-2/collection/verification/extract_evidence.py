import json, re, collections
from pathlib import Path

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R/'collection/collect-input.json').read_text())
messages = json.loads((R/'evidences/messages.json').read_text())
def message_at(t):
    for m in messages:
        if m['received_at'] <= t <= m['turn_ended_at']:
            return m['message_order']
    return None
calls=[]; usage=[]; session_stats=[]
for p in sorted((R/'evidences/trae/sessions').rglob('rollout*.jsonl')):
    rows=[json.loads(l) for l in p.open()]
    meta=next((x['payload'] for x in rows if x['type']=='session_meta'),{})
    sid=meta.get('session_id',meta.get('id'))
    bycall={}; nusage=0
    for n,d in enumerate(rows,1):
        pl=d.get('payload',{}); typ=pl.get('type'); ts=d.get('timestamp')
        if ts>I['run']['ended_at']:continue
        if d['type']=='response_item' and typ in ['function_call','custom_tool_call']:
            a=pl.get('arguments',pl.get('input',''))
            if isinstance(a,str):
                try:a=json.loads(a)
                except ValueError:pass
            rec={'path':str(p.relative_to(R)),'line':n,'timestamp':ts,'session_id':sid,'call_id':pl.get('call_id'),'name':pl.get('name'),'arguments':a,'message_order':message_at(ts)}
            calls.append(rec);bycall[pl.get('call_id')]=rec
        elif d['type']=='response_item' and typ in ['function_call_output','custom_tool_call_output']:
            rec=bycall.get(pl.get('call_id'))
            if rec:rec.update(output=pl.get('output'),output_line=n,output_at=ts)
        if d['type']=='token_usage_record':
            u=pl.get('usage');nusage+=1
            if u:
                usage.append({'message_order':message_at(ts),'session_id':sid,'call_id':'usage-ordinal-'+str(d['ordinal']),'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[{'path':str(p.relative_to(R)),'locator':f'L{n} payload.usage; ordinal={d["ordinal"]}','origin':'run','note':'逐响应 token_usage_record；与 token_count 镜像不重复计入。response_id 可跨响应重用，采用 session 内原始 ordinal 唯一定位。'}]})
    session_stats.append({'path':str(p.relative_to(R)),'session_id':sid,'rows':len(rows),'usage_records':nusage,'calls':len(bycall),'paired_calls':sum('output_at' in x for x in bycall.values()),'task_started':sum(x.get('payload',{}).get('type')=='task_started' for x in rows),'task_complete':sum(x.get('payload',{}).get('type')=='task_complete' for x in rows)})
(V/'tool_calls.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2))
(V/'usage_records.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2))
(V/'session_coverage.json').write_text(json.dumps(session_stats,ensure_ascii=False,indent=2))
interesting=[]
for c in calls:
    a=c['arguments']; cmd=a.get('command',a.get('cmd','')) if isinstance(a,dict) else str(a)
    if c['name']=='Bash' and any(s in cmd for s in ['go test','go build','sleep','dev_sim ', 'rule_report', 'analysis.log','plan.json','implementation.json']):
        interesting.append({k:c.get(k) for k in ['path','line','timestamp','output_at','message_order','name','call_id']}|{'command':cmd,'output_excerpt':str(c.get('output',''))[-1100:]})
(V/'interesting_calls.json').write_text(json.dumps(interesting,ensure_ascii=False,indent=2))
print('sessions',len(session_stats),'calls',len(calls),'usage',len(usage),'unpaired',sum(s['calls']-s['paired_calls'] for s in session_stats),'usage absent',sum(s['usage_records']==0 for s in session_stats))
print('interesting',len(interesting))
for c in interesting:
    if ('go test' in c['command'] or 'go build' in c['command']) and not any(x in c['command'] for x in ['cat ','echo ','python','printf','grep','for f in']):
        print(c['timestamp'],c['message_order'],c['path'].split('/')[-1],c['line'],c['command'][:240],c['output_excerpt'][-300:])
