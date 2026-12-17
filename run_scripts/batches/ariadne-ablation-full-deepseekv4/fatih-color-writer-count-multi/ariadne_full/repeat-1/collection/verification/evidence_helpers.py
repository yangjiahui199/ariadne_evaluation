import json, re
from pathlib import Path
from datetime import datetime, timezone
V=Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
INDEX=json.loads(Path(I['tool_events_file']).read_text())['records']
A=json.loads(Path(I['ariadne_execution_file']).read_text())
MESSAGES=json.loads(Path(I['messages_file']).read_text())
CACHE={}
def rows(path):
    if path not in CACHE:CACHE[path]=[json.loads(l) for l in (B/path).read_text().splitlines()]
    return CACHE[path]
def ev(path,locator,note,origin='run'):
    return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def original(ref):return rows(ref['path'])[ref['line']-1]
def args(r):
    rr=r['evidence'].get('submitted_at',[])
    if not rr:return {}
    a=original(rr[0])['payload'].get('arguments',{})
    if isinstance(a,str):
        try:return json.loads(a)
        except ValueError:return {'raw':a}
    return a
def output(r):
    out=[]
    for ref in r['evidence'].get('result_observed_at',[]):
        d=original(ref)['payload'].get('output','')
        out.append(d if isinstance(d,str) else json.dumps(d,ensure_ascii=False))
    return '\n'.join(out)
def event_evidence(r,note='关联的原始调用、CommandExecution 及执行方收到的返回'):
    result=[];seen=set()
    for refs in r['evidence'].values():
        for ref in refs:
            key=(ref['path'],ref['line'])
            if key not in seen:
                seen.add(key);result.append(ev(ref['path'],'L'+str(ref['line']),note))
    return result
def json_objects(text):
    decoder=json.JSONDecoder();out=[];i=0
    while i<len(text):
        j=text.find('{',i)
        if j<0:break
        try:d,n=decoder.raw_decode(text[j:]);out.append(d);i=j+n
        except ValueError:i=j+1
    return out
def utc_ms(ms):return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def raw_times(r):
    t={k:None for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    for ref in r['evidence'].get('submitted_at',[]):t['submitted_at']=original(ref).get('timestamp');break
    for ref in r['evidence'].get('started_at',[])+r['evidence'].get('finished_at',[]):
        d=original(ref);payload=d.get('payload',{});item=payload.get('item',{})
        if item.get('type')=='CommandExecution':
            for k,ms in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
                value=payload.get(ms,item.get(ms))
                if isinstance(value,(int,float)):t[k]=utc_ms(value)
        elif item.get('type') in ['FileChange','McpToolCall']:
            # Public index references actual internal timestamps for these tools.
            for k in ['started_at','finished_at']:t[k]=r.get(k)
    t['result_observed_at']=r.get('result_observed_at')
    return t
def tool_ref(r,scope):return {'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'scope':scope}
def node_records(n):
    ss={x['session_id'] for x in n['attempts']}
    return [(i,r) for i,r in enumerate(INDEX) if r['session_id'] in ss]

if __name__=='__main__':
    import sys
    mode=sys.argv[1]
    if mode=='node':
        order=int(sys.argv[2]);kind=sys.argv[3]
        for n in A['nodes']:
            if n['message_order']==order and n['node_ref'].endswith('/'+kind):
                print('NODE',n['step_id'])
                for i,r in node_records(n):
                    ar=args(r);target=ar.get('file_path') or ar.get('path') or ar.get('relative_path')
                    cmd=r['command'].replace(str(B)+'/workspace','WORKSPACE')
                    print(i,r['name'],r['submitted_at'],target or cmd[:220].replace('\n',' '))
    elif mode=='output':
        for a in sys.argv[2:]:
            i=int(a);r=INDEX[i];print('INDEX',i,r['command'].replace(str(B)+'/workspace','WORKSPACE'));print(output(r))
    elif mode=='platform':
        tasks={}
        for i,r in enumerate(INDEX):
            if not re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|status|metrics)',r['command']):continue
            for d in json_objects(output(r)):
                if isinstance(d,dict) and re.match(r'^(compile|deploy|test|ab|cd)_',str(d.get('id',''))) and d.get('kind'):
                    tasks.setdefault(d['id'],[]).append({'index':i,'observed_at':r['result_observed_at'],'data':d})
        (V/'platform-observations.json').write_text(json.dumps(tasks,ensure_ascii=False,indent=2)+'\n')
        for tid,oo in tasks.items():
            term=[o for o in oo if o['data'].get('status') in ['succeeded','failed','canceled']]
            print(tid,len(oo),'create',oo[0]['index'],'first terminal',term[0]['index'] if term else None,'last',oo[-1]['index'])
