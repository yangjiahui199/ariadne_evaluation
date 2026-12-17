import json, re, hashlib
from pathlib import Path
BASE = Path(__file__).resolve().parents[2]
V = Path(__file__).resolve().parent
INPUT = json.loads((BASE/'collection/collect-input.json').read_text())
INDEX = json.loads(Path(INPUT['tool_events_file']).read_text())['records']
EX = json.loads(Path(INPUT['ariadne_execution_file']).read_text())
MESSAGES = json.loads(Path(INPUT['messages_file']).read_text())
RAW = {}
def lines(path):
    if path not in RAW:
        RAW[path] = [json.loads(x) for x in (BASE/path).read_text().splitlines()]
    return RAW[path]
def original(i, key='result_observed_at'):
    r=INDEX[i]
    refs=r['evidence'].get(key,[])
    return [(ref, lines(ref['path'])[ref['line']-1]) for ref in refs]
def out(i):
    return '\n'.join(str(e.get('payload',{}).get('output','')) for _,e in original(i))
def args(i):
    e=original(i,'submitted_at')[0][1]['payload']
    a=e.get('arguments',{})
    return json.loads(a) if isinstance(a,str) else a
def json_objects(s):
    dec=json.JSONDecoder();pos=0
    while pos<len(s):
        m=re.search(r'[\{\[]',s[pos:])
        if not m:break
        j=pos+m.start()
        try:
            obj,end=dec.raw_decode(s[j:]);yield obj;pos=j+end
        except ValueError:pos=j+1
def identity(root):
    files=sorted(p for p in root.rglob('*') if p.is_file() and (p.relative_to(root).parts[0]=='cmp' or p.name=='go.mod'))
    entries=[{'path':str(p.relative_to(root)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]
    digest=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return 'collector-sha256:'+digest,entries
if __name__=='__main__':
    for i,r in enumerate(INDEX):
        c=r.get('command') or ''
        if 'go test' in c or 'go build' in c:
            o=out(i)
            if re.search(r'^(ok\s|FAIL\b|[?]\s)',o,re.M):
                print(i,r['submitted_at'],r['started_at'],r['finished_at'],c.split('/workspace')[-1].replace('\n',' ')[:280], '\nOUTPUT',o[-350:])
