import json, pathlib, datetime, re, hashlib
import shlex
from decimal import Decimal

V = pathlib.Path(__file__).resolve().parent
INPUT = json.loads((V.parent/'collect-input.json').read_text())
B = pathlib.Path(INPUT['run_dir'])
S = pathlib.Path(INPUT['case_root'])
INDEX = json.loads(pathlib.Path(INPUT['tool_events_file']).read_text())
RS = INDEX['records']
A = json.loads(pathlib.Path(INPUT['ariadne_execution_file']).read_text())
M = json.loads(pathlib.Path(INPUT['messages_file']).read_text())
SC = json.loads((S/'evaluation/scoring.json').read_text())
CACHE = {}
INTERNAL = {}

def readlines(p):
    if p not in CACHE: CACHE[p] = (B/p).read_text().splitlines()
    return CACHE[p]

def raw(p,n): return json.loads(readlines(p)[n-1])

def ref(p, loc, note, origin='run'):
    return dict(path=str(p),locator=loc,origin=origin,note=note)

def internal_events(r):
    key=(r['session_id'],r['turn_id'],r['call_id'])
    if key in INTERNAL:return INTERNAL[key]
    out=[]
    for e in r['evidence'].get('submitted_at',[]):
        end=max([v['line'] for v in r['evidence'].get('result_observed_at',[]) if v['path']==e['path']],default=e['line'])
        for n in range(e['line'],end+1):
            x=raw(e['path'],n);p=x.get('payload',{});item=p.get('item',{})
            if x.get('type')=='event_msg' and p.get('type')=='item_completed' and item.get('id')==r['call_id'] and p.get('thread_id')==r['session_id'] and p.get('turn_id')==r['turn_id']:
                out.append((e['path'],n,x))
    INTERNAL[key]=out
    return out

def evidence(r,note='实际工具调用、内部执行事件及返回观测'):
    out=[]; seen=set()
    for key,es in r['evidence'].items():
        for e in es:
            t=(e['path'],e['line'])
            if t not in seen:
                out.append(ref(e['path'],f"L{e['line']}",note+'; '+key));seen.add(t)
    for p,n,x in internal_events(r):
        if (p,n) not in seen:
            out.append(ref(p,f'L{n}; $.payload.started_at_ms; $.payload.completed_at_ms',note+'; 原始匹配的 '+x['payload']['item']['type']+' 内部起止（索引漏项回查）'));seen.add((p,n))
    return out

def args(r):
    es=r['evidence'].get('submitted_at',[])
    if not es: return {}
    p=raw(es[0]['path'],es[0]['line'])['payload']
    try: return json.loads(p.get('arguments','{}'))
    except (ValueError,TypeError): return {}

def output(r):
    parts=[]
    for e in r['evidence'].get('result_observed_at',[]):
        x=raw(e['path'],e['line']);o=x['payload'].get('output','')
        if not isinstance(o,str): o=json.dumps(o,ensure_ascii=False)
        parts.append(o)
    return '\n'.join(parts)

def iso(ms):
    return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

def dt(t):
    if t is None:return None
    return datetime.datetime.fromisoformat(re.sub(r'(\.\d{6})\d+(?=Z$)',r'\1',t).replace('Z','+00:00'))

def epoch_decimal(t):
    if t is None:return None
    m=re.fullmatch(r'(.*?)(?:\.(\d+))?Z',t)
    if not m:raise ValueError('UTC ISO timestamp required: '+t)
    whole=datetime.datetime.fromisoformat(m[1]).replace(tzinfo=datetime.timezone.utc)
    return Decimal(int(whole.timestamp()))+Decimal('0.'+(m[2] or '0'))

def epoch_iso(t):
    whole=int(t);fraction=t-Decimal(whole)
    stamp=datetime.datetime.fromtimestamp(whole,datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
    tail=format(fraction,'f')[1:].rstrip('0') if fraction else ''
    return stamp+tail+'Z'

def times(r):
    result=dict(submitted_at=None,started_at=None,finished_at=None,result_observed_at=None)
    es=r['evidence'].get('submitted_at',[])
    if es: result['submitted_at']=raw(es[0]['path'],es[0]['line'])['timestamp']
    for kind in ['started_at','finished_at']:
        for e in r['evidence'].get(kind,[]):
            x=raw(e['path'],e['line']);p=x['payload'];item=p.get('item',{})
            key='started_at_ms' if kind=='started_at' else 'completed_at_ms'
            ms=p.get(key,item.get(key))
            if ms is not None:result[kind]=iso(ms)
    for _,_,x in internal_events(r):
        p=x['payload'];item=p['item']
        if item.get('type') not in ['CommandExecution','FileChange']:continue
        for field,key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
            ms=p.get(key,item.get(key))
            if ms is not None:result[field]=iso(ms)
    es=r['evidence'].get('result_observed_at',[])
    if es:result['result_observed_at']=raw(es[-1]['path'],es[-1]['line'])['timestamp']
    return result

def objs(text):
    decoder=json.JSONDecoder();start=0
    while start<len(text):
        pos=text.find('{',start)
        if pos<0:break
        try:
            value,n=decoder.raw_decode(text[pos:]);yield value;start=pos+n
        except ValueError:start=pos+1

def message_at(t):
    if t is None:return None
    for m in M:
        if dt(m['received_at'])<=dt(t)<=dt(m['turn_ended_at']):return m['message_order']
    return None

def delivery_at(t):
    mo=message_at(t)
    return next((d['delivery_id'] for d in SC['deliveries'] if mo in d['message_orders']),None)

def short(c): return c.replace(INPUT['workspace'],'WORKSPACE')

def is_simple_local_test(command):
    # Treat a single-line command dedicated to one go test invocation as the
    # stage action. Timestamp/exit reporting and head/tee only report that action.
    # Quoted descriptions such as "COMMAND: go test ..." are not invocations.
    # Multiline scripts and commands doing other work retain a container interval.
    if '\n' in command:return False
    lexer=shlex.shlex(command,posix=True,punctuation_chars=';&|{}<>')
    lexer.whitespace_split=True
    tokens=list(lexer)
    tests=sum(left=='go' and right=='test' for left,right in zip(tokens,tokens[1:]))
    other_work=any(t in ['mkdir','cat','tail','python','python3','gofmt','git','dev_sim','sleep'] for t in tokens)
    return tests==1 and not other_work

if __name__=='__main__':
    nav=[]
    for i,r in enumerate(RS):
        ar=args(r); nav.append(dict(index=i,session_id=r['session_id'],message_order=message_at(r['submitted_at']),**times(r),name=r['name'],arguments=ar,output=output(r),evidence=evidence(r)))
    (V/'raw-tool-review.json').write_text(json.dumps(nav,ensure_ascii=False,indent=2))
    print('Loaded',len(nav),'raw matched tool records')
