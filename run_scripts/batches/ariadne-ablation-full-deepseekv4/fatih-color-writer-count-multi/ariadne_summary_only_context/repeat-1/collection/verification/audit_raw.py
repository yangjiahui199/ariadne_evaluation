import json, pathlib, re, collections
V=pathlib.Path(__file__).resolve().parent
R=V.parents[1]
I=json.load(open(R/'collection/collect-input.json'))
T=json.load(open(I['tool_events_file']))['records']
A=json.load(open(I['ariadne_execution_file']))
cache={}
def raw(ref):
    if ref['path'] not in cache:
        cache[ref['path']]=[json.loads(s) for s in (R/ref['path']).read_text().splitlines()]
    return cache[ref['path']][ref['line']-1]
def output(t):
    return '\n'.join(str(raw(e)['payload'].get('output','')) for e in t['evidence'].get('result_observed_at',[]))
def args(t):
    e=raw(t['evidence']['submitted_at'][0])
    p=e['payload'].get('arguments',{})
    return json.loads(p) if isinstance(p,str) else p
def objects(s):
    d=json.JSONDecoder();i=0
    while i<len(s):
        j=s.find('{',i)
        if j<0:break
        try:o,n=d.raw_decode(s[j:]);yield o;i=j+n
        except ValueError:i=j+1
def nested(o):
    if isinstance(o,dict):
        yield o
        for v in o.values():yield from nested(v)
    elif isinstance(o,list):
        for v in o:yield from nested(v)
platform={}
for j,t in enumerate(T):
    c=t['command']
    if t['name']!='Bash' or not re.search(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+(create|get|metrics|list)',c) or "<<" in c:continue
    ids=set(re.findall(r'(?:compile|deploy|test|ab|cd)_[a-f0-9]{32}',c))
    for o in objects(output(t)):
        if isinstance(o,dict) and 'status' in o and not (o.get('id') or o.get('task_id')) and len(ids)==1:
            platform.setdefault(next(iter(ids)),[]).append({'index':j,'object':o,'observed_at':t['result_observed_at']})
        for v in nested(o):
            task=v.get('id') or v.get('task_id')
            if not isinstance(task,str) or not re.match(r'^(compile|deploy|test|ab|cd)_[a-f0-9]{32}$',task) or 'status' not in v:continue
            platform.setdefault(task,[]).append({'index':j,'object':v,'observed_at':t['result_observed_at']})
(V/'platform-observations.json').write_text(json.dumps(platform,ensure_ascii=False,indent=2)+'\n')
lines=[]
for n in A['nodes']:
    if n['node_ref'].split('/')[-1] not in ['requirement_plan','implement','ci_test']:continue
    lines.append('NODE '+str(n['message_order'])+' '+n['node_ref'])
    sessions={a['session_id'] for a in n['attempts']}
    for j,t in enumerate(T):
        if t['session_id'] not in sessions:continue
        a=args(t)
        if t['name'] in ['Read','Write','Edit']:
            f=a.get('file_path','')
            if any(z in f for z in ['color.go','color_test.go','README','plan.md','plan.json','analysis.log','review']):
                lines.append(f"{j} {t['name']} {f} {t['submitted_at']} {t['result_observed_at']}")
        elif t['name']=='Bash' and ('git diff' in t['command'] or 'go test' in t['command'] or 'go build' in t['command']):
            c=t['command'].split('/workspace',1)[-1]
            if '<<' not in c and len(c)<1800:
                lines.append(f"{j} Bash {c[:350]} {t['started_at']} {t['finished_at']}\nOUTPUT {output(t)[:900]}")
(V/'local-actions.txt').write_text('\n'.join(lines)+'\n')
print('PLATFORM')
for k,v in platform.items():
    full=[x for x in v if 'created_at' in x['object']]
    last=full[-1] if full else v[-1]
    o=last['object'];print(k,len(v),'first',v[0]['index'],'last',last['index'],o.get('status'),o.get('created_at'),o.get('started_at'),o.get('finished_at'),'result',o.get('result'))
print('local action audit lines',len(lines))
