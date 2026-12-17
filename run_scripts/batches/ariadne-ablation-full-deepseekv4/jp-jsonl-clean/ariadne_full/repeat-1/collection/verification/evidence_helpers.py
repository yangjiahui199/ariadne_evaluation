import json, re
from pathlib import Path
from functools import lru_cache
RUN = Path(__file__).resolve().parents[2]
VERIFY = Path(__file__).resolve().parent
INPUT = json.loads((RUN/'collection/collect-input.json').read_text())
RECORDS = json.loads((RUN/'collection/tool-events.json').read_text())['records']
@lru_cache(None)
def lines(path):
    return (RUN/path).read_text().splitlines()
def raw(path,line):
    return json.loads(lines(path)[line-1])
def output(r):
    found=[]
    for e in r.get('evidence',{}).get('result_observed_at',[]):
        o=raw(e['path'],e['line']).get('payload',{}).get('output','')
        if isinstance(o,str): found.append(o)
    return '\n'.join(found)
def arguments(r):
    e=r['evidence']['submitted_at'][0]
    p=raw(e['path'],e['line'])['payload']
    a=p.get('arguments',{})
    return json.loads(a) if isinstance(a,str) else a
def json_objects(s):
    decoder=json.JSONDecoder(); result=[]; pos=0
    while pos<len(s):
        m=re.search(r'[\{\[]',s[pos:])
        if not m: break
        pos+=m.start()
        try:
            v,n=decoder.raw_decode(s[pos:]);result.append(v);pos+=n
        except ValueError: pos+=1
    return result
def ev(path,locator,note,origin='run'):
    return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def refs(r,note='原始调用、CommandExecution 与执行方工具返回'):
    merged={}
    for field, es in r.get('evidence',{}).items():
        for e in es: merged.setdefault(e['path'],set()).add(e['line'])
    return [ev(p,'; '.join('L'+str(n) for n in sorted(ls))+'; session_id='+r['session_id']+'; turn_id='+str(r['turn_id'])+'; call_id='+r['call_id'],note) for p,ls in merged.items()]
def ref(r,scope):
    return {k:r[k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
