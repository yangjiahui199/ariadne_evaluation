import pathlib,json,collections,datetime,re
V=pathlib.Path(__file__).resolve().parent; B=V.parents[1]
I=json.loads((B/'collection/collect-input.json').read_text())
S=B/I['sessions'][0]['path']
calls=[];sessions=[];usage=[]
for ent in I['sessions'][1:]:
    p=B/ent['path']; cc={}; counts=collections.Counter(); toks=[]
    if not p.exists():sessions.append({'session_id':ent['session_id'],'missing':True});continue
    for n,l in enumerate(p.open(),1):
        o=json.loads(l);a=o.get('payload',{});counts[o.get('type')]+=1
        if a.get('type')=='function_call':
            c={'session_id':ent['session_id'],'path':ent['path'],'line':n,'call_id':a.get('call_id'),'name':a.get('name'),'started_at':o.get('timestamp'),'arguments':a.get('arguments'),'outputs':[]}
            calls.append(c);cc[a.get('call_id')]=c
        if a.get('type')=='function_call_output':
            c=cc.get(a.get('call_id'))
            if c:c['outputs'].append({'line':n,'timestamp':o.get('timestamp'),'output':a.get('output')})
        if a.get('type')=='token_count':toks.append({'line':n,'time':o.get('timestamp'),'payload':a})
    sessions.append({'session_id':ent['session_id'],'path':ent['path'],'counts':dict(counts),'calls':len(cc),'token_events':len(toks),'last_token_event':toks[-1] if toks else None})
events=[]
for n,l in enumerate((S/'events.jsonl').open(),1):
    o=json.loads(l)
    if o['type'] not in ['handler.output_chunk','output_analysis.output_chunk','node_summary.output_chunk']:
        events.append({'line':n,**o})
for n,l in enumerate((S/'model_usage/usage.jsonl').open(),1):usage.append({'line':n,**json.loads(l)})
out={'calls':calls,'sessions':sessions,'events':events,'usage':usage}
(V/'evidence-index.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print('sessions',len(sessions),'calls',len(calls),'usage',len(usage),'events',len(events))
print('tool names',collections.Counter(c['name'] for c in calls))
print('usage statuses',collections.Counter((u.get('status'),u.get('counted'),u.get('usage_scope')) for u in usage))
for c in calls:
    if c['name'] in ['Bash','exec_command']:
        try:a=json.loads(c['arguments']);cmd=a.get('command',a.get('cmd',''))
        except:cmd=c['arguments'] or ''
        if re.search(r'go test|go build|\bsleep\b|time\.sleep|dev_sim (ab|cd|compile|deploy|test) create',cmd):
            print(c['started_at'],c['session_id'],c['line'],cmd[:420].replace('\n',' | '),'OUT',str(c['outputs'][-1] if c['outputs'] else '')[:240])
