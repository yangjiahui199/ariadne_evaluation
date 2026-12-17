import json, pathlib, datetime, hashlib, re
from decimal import Decimal
V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
T=json.loads((B/I['tool_events_file']).read_text())['records']
A=json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
M=json.loads(pathlib.Path(I['messages_file']).read_text())
_lines={}
def lines(path):
    if path not in _lines:_lines[path]=(B/path).read_text().splitlines()
    return _lines[path]
def raw(ref):return json.loads(lines(ref['path'])[ref['line']-1])
def args(i):
    r=raw(T[i]['evidence']['submitted_at'][0])
    return json.loads(r['payload'].get('arguments','{}'))
def out(i):
    return '\n'.join(str(raw(r)['payload'].get('output','')) for r in T[i]['evidence'].get('result_observed_at',[]))
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def tev(i):
    d={}
    for k,refs in T[i]['evidence'].items():
        for r in refs:
            key=(r['path'],r['line']);d.setdefault(key,[]).append(k)
    return [ev(p,'L'+str(n),'实际工具事件：'+', '.join(ks)) for (p,n),ks in d.items()]
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def exact_seconds(t):
    if t is None:return None
    match=re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z',t)
    if not match:raise ValueError('Expected UTC ISO timestamp: '+t)
    whole=datetime.datetime.fromisoformat(match[1]+'+00:00')
    epoch=datetime.datetime(1970,1,1,tzinfo=datetime.timezone.utc)
    delta=whole-epoch
    return Decimal(delta.days*86400+delta.seconds)+Decimal('0.'+(match[2] or '0'))
def elapsed(a,b):return float(exact_seconds(b)-exact_seconds(a)) if a and b else None
def order(t):
    if not t:return None
    for m in reversed(M):
        if m['received_at'] and dt(t)>=dt(m['received_at']):return m['message_order']
    return None
def delivery(o):return next((d['delivery_id'] for d in S['deliveries'] if o in d['message_orders']),None)
def source_write(i):
    a=args(i);p=a.get('file_path','')
    return T[i]['name'] in ['Edit','Write'] and p and '/artifacts/' not in p and '/.ariadne/' not in p and '/.trae/' not in p and pathlib.Path(p).name in ['color.go','color_test.go','README.md','doc.go','go.mod','go.sum','color_windows.go']
def check_times(i):
    x=T[i]
    r=raw(x['evidence']['submitted_at'][0]);assert r['timestamp']==x['submitted_at']
    for k in ['started_at','finished_at']:
        if x[k]:
            r=raw(x['evidence'][k][0]);p=r['payload'];it=p.get('item',{})
            assert p.get('type')=='item_completed',(i,p)
            key='started_at_ms' if k=='started_at' else 'completed_at_ms'
            val=p.get(key,it.get(key))
            if val is None:val=it.get('payload',{}).get(key)
            assert val is not None,(i,r)
            got=datetime.datetime.fromtimestamp(val/1000,datetime.timezone.utc)
            assert abs((got-dt(x[k])).total_seconds())<0.001,(i,k,r)
    for r in x['evidence'].get('result_observed_at',[]):assert raw(r)['payload']['call_id']==x['call_id']
def snapshot_id(files):return 'sha256:'+hashlib.sha256(json.dumps(files,sort_keys=True,separators=(',',':')).encode()).hexdigest()
