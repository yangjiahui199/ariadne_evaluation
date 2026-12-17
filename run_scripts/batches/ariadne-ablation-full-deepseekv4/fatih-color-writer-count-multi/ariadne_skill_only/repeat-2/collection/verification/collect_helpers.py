import json, pathlib, datetime, hashlib, re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B/'collection/collect-input.json').read_text())
INDEX = json.loads(pathlib.Path(INPUT['tool_events_file']).read_text())
R = INDEX['records']
CACHE = {}

def jsonl(path):
    path = pathlib.Path(path)
    if not path.is_absolute(): path = B/path
    key = str(path)
    if key not in CACHE:
        CACHE[key] = [json.loads(l) for l in path.read_text().splitlines()]
    return CACHE[key]

def raw(e):
    return jsonl(e['path'])[e['line']-1]

def call(i):
    r=R[i]
    e=r['evidence']['submitted_at'][0]
    d=raw(e)
    assert d['payload']['call_id']==r['call_id']
    assert d['payload']['type']=='function_call'
    return d

def args(i):
    return json.loads(call(i)['payload']['arguments'])

def output(i):
    parts=[]
    for e in R[i]['evidence'].get('result_observed_at',[]):
        d=raw(e)
        assert d['payload']['call_id']==R[i]['call_id']
        assert d['payload']['type']=='function_call_output'
        parts.append(str(d['payload']['output']))
    return '\n'.join(parts)

def ev(path,locator,note,origin='run'):
    return dict(path=str(path),locator=locator,origin=origin,note=note)

def refs(i,note='原始调用、CommandExecution 实际命令区间及执行方收到的响应'):
    r=R[i];out=[]; seen=set()
    for key,ee in r['evidence'].items():
        for e in ee:
            pair=(e['path'],e['line'])
            if pair in seen: continue
            seen.add(pair)
            out.append(ev(e['path'],f"L{e['line']}; call_id={r['call_id']}",note+'；字段 '+key))
    return out

def dt(t):
    return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None

def iso_ms(ms):
    return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

def elapsed(a,b):
    return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None

def objects(s):
    decoder=json.JSONDecoder(); pos=0
    while pos<len(s):
        k=s.find('{',pos)
        if k<0: break
        try:
            o,n=decoder.raw_decode(s[k:]);pos=k+n
            if isinstance(o,dict): yield o
        except json.JSONDecodeError: pos=k+1

def write(name,d):
    (V/name).write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':
    issues=[]
    for i,r in enumerate(R):
        d=call(i)
        if d['timestamp']!=r['submitted_at']: issues.append([i,'submit mismatch'])
        for key in ['started_at','finished_at']:
            es=r['evidence'].get(key,[])
            for e in es:
                d=raw(e);p=d['payload'];it=p.get('item',{})
                assert it.get('id')==r['call_id']
                stamp=p.get('started_at_ms' if key=='started_at' else 'completed_at_ms',it.get('started_at_ms' if key=='started_at' else 'completed_at_ms'))
                if stamp is not None and iso_ms(stamp)!=r[key]: issues.append([i,key,'time mismatch'])
        output(i)
    write('tool-association-audit.json',{'records_checked':len(R),'issues':issues,'note':'仅导航核验；最终证据引用原始 JSONL'})
    print('checked',len(R),'issues',issues)
