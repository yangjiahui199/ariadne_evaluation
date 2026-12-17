import json, collections, re
from evidence_helpers import *

usage=[]; seen=set(); audit=[]; issues=[]
runtime_sessions={json.loads(l)['agent_session_id'] for l in lines(ROOT+'/model_usage/usage.jsonl')}
for s in ENTRY['sessions']:
    path=s['path']
    if not path.endswith('.jsonl'):
        continue
    sid=s['session_id']; calls=[]; completions=[]; count=0; sums=collections.Counter(); last_total=None; turns=set(); custom=[]; task_events=collections.Counter()
    for ln,line in enumerate(lines(path),1):
        x=json.loads(line);p=x.get('payload',{});typ=p.get('type')
        if dt(x.get('timestamp')) and dt(x['timestamp'])>dt(ENTRY['run']['ended_at']):
            continue
        if x['type']=='token_usage_record':
            call=p.get('call_id') or p.get('turn_id','unknown')+':'+p.get('response_id','unknown')
            key=(sid,call)
            if key in seen:
                continue
            seen.add(key);u=p.get('usage',{});count+=1
            sums.update({k:v for k,v in u.items() if isinstance(v,int)})
            last_total=p.get('thread_token_usage')
            usage.append({'message_order':1,'session_id':sid,'call_id':call,'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(path,f'L{ln}; $.payload.usage; turn_id={p.get("turn_id")}; response_id={p.get("response_id")}', '逐调用 usage；session_id + turn_id + response_id 去重；缓存及推理字段为子集，不重复加总')]})
        if typ=='function_call':calls.append((ln,p['call_id'],p['name']))
        if typ=='custom_tool_call':custom.append((ln,p['call_id'],p.get('input','')))
        if typ=='function_call_output':completions.append(p['call_id'])
        if typ in ['task_started','task_complete']:task_events[typ]+=1
    if sid in runtime_sessions and count==0:issues.append('missing token_usage_record '+sid)
    if last_total and any(sums.get(k,0)!=last_total.get(k,0) for k in ['input_tokens','output_tokens']):issues.append('usage sum differs from last cumulative '+sid)
    audit.append({'session_id':sid,'path':path,'line_count':len(lines(path)),'model_calls':count,'call_usage_totals':dict(sums),'last_thread_usage':last_total,'function_calls':len(calls),'function_outputs':len(completions),'missing_outputs':[c for _,c,_ in calls if c not in completions],'custom_calls':custom,'task_events':dict(task_events)})
(V/'model-usage-collected.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2)+'\n')
(V/'session-audit.json').write_text(json.dumps({'runtime_session_count':len(runtime_sessions),'archived_sessions_scanned':len(audit),'sessions':audit,'issues':issues},ensure_ascii=False,indent=2)+'\n')
print('SESSIONS',len(audit),'CALLS',len(usage),'TOTAL',sum(x['input_tokens']+x['output_tokens'] for x in usage),'ISSUES',issues[:10],flush=True)
