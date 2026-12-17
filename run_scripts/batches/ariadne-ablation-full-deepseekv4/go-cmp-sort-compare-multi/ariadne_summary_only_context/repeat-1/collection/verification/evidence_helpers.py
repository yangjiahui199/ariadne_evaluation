import json, pathlib, re, hashlib, datetime, shlex
from decimal import Decimal
V=pathlib.Path(__file__).resolve().parent
I=json.loads((V.parent/'collect-input.json').read_text())
B=pathlib.Path(I['run_dir'])
T=json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
A=json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
M=json.loads(pathlib.Path(I['messages_file']).read_text())
RAW={}
def lines(path):
    if path not in RAW: RAW[path]=(B/path).read_text().splitlines()
    return RAW[path]
def raw(ref): return json.loads(lines(ref['path'])[ref['line']-1])
def output(r):
    return '\n'.join(str(raw(x).get('payload',{}).get('output','')) for x in r['evidence'].get('result_observed_at',[]))
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
def tev(r,note='实际调用、CommandExecution 区间及执行方收到结果'):
    result=[]; seen=set()
    for refs in r['evidence'].values():
        for x in refs:
            key=(x['path'],x['line'])
            if key not in seen:seen.add(key);result.append(ev(x['path'],f"L{x['line']}",note))
    return result
def objs(s):
    dec=json.JSONDecoder();pos=0;result=[]
    while pos<len(s):
        m=re.search(r'[\{\[]',s[pos:])
        if not m:break
        pos+=m.start()
        try:d,n=dec.raw_decode(s[pos:]);result.append(d);pos+=n
        except ValueError:pos+=1
    return result
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def instant(s):
    if s is None:return None
    m=re.fullmatch(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z',s)
    if not m:raise ValueError('invalid UTC timestamp '+str(s))
    date=datetime.datetime.fromisoformat(m[1]).replace(tzinfo=datetime.timezone.utc)
    delta=date-datetime.datetime(1970,1,1,tzinfo=datetime.timezone.utc)
    return Decimal(delta.days*86400+delta.seconds)+Decimal('0.'+(m[2] or '0'))
def elapsed(s,e):return float(max(Decimal(0),instant(e)-instant(s))) if s and e else None
def whole(p,note,origin='run'):
    p=str(p);return ev(p,'L1-L'+str(len((B/p).read_text().splitlines())),note,origin)
def node_tools(n):
    sids={x['session_id'] for x in n['attempts']}
    return [(j,r) for j,r in enumerate(T) if r['session_id'] in sids and r['submitted_at']>=n['started_at'] and r['submitted_at']<=n['result_available_at']]
def executable(command):
    # Remove quoted heredoc data before detecting actual shell actions.
    return re.sub(r"<<\s*['\"]?([A-Za-z_][A-Za-z_0-9]*)['\"]?[^\n]*\n.*?\n\1(?=\n|$)", '', command, flags=re.S)

def local_command_scope(command):
    """Distinguish one local stage command from a compound command container.

    Read shell text as data. Quoted command examples in echo/printf are not
    executed Go commands. Grouped pipelines and multiple Go test/build actions
    have no independently measured internal phase interval in this archive.
    """
    lex=shlex.shlex(executable(command),posix=True,punctuation_chars=True)
    lex.whitespace_split=True;lex.commenters=''
    try:tokens=list(lex)
    except ValueError:return 'command_container'
    if any(t in ['(',')','{','}','for','while','until','if','case'] for t in tokens):return 'command_container'
    actions=[]
    for i,t in enumerate(tokens[:-1]):
        if t=='go' and tokens[i+1] in ['test','build']:
            actions.append(tokens[i+1])
            if tokens[i+1]=='test':
                end=next((j for j in range(i+2,len(tokens)) if tokens[j] in ['&&',';','|','||']),len(tokens))
                targets=[arg for arg in tokens[i+2:end] if arg.startswith('./')]
                if len(targets)>1 and '|' in tokens[end:]:return 'command_container'
        # go tool cover reports the same unit test's coverage profile; it is
        # part of that stage, not an additional test or compilation action.
    return 'command_container' if len(actions)>1 else 'stage_command'

# The navigation index omits FileChange timing in this archive. Recover the
# actual Read/Write/Edit/Bash item completion payloads without modifying it.
TIMING_AUDIT={'recovered_fields':[], 'conflicts':[], 'matched_command_execution':0, 'matched_file_change':0}
ITEMS={}
for r in T:
    refs=r['evidence'].get('submitted_at',[])
    if not refs:continue
    path=refs[0]['path']
    if path not in ITEMS:
        index={}
        for li,l in enumerate(lines(path),1):
            e=json.loads(l);p=e.get('payload',{});it=p.get('item',{})
            if p.get('type')=='item_completed' and it.get('id'):
                index[(p.get('turn_id'),it['id'])]=(li,p)
        ITEMS[path]=index
    matched=ITEMS[path].get((r['turn_id'],r['call_id']))
    if not matched:continue
    li,p=matched;itype=p['item'].get('type')
    if itype not in ['CommandExecution','FileChange']:continue
    TIMING_AUDIT['matched_command_execution' if itype=='CommandExecution' else 'matched_file_change']+=1
    for field,key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        ms=p.get(key)
        if not isinstance(ms,(int,float)):continue
        value=datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
        if r[field] is None:
            TIMING_AUDIT['recovered_fields'].append({'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'field':field,'value':value,'path':path,'line':li,'item_type':itype})
        elif r[field]!=value:
            TIMING_AUDIT['conflicts'].append({'call_id':r['call_id'],'field':field,'index_value':r[field],'raw_value':value,'path':path,'line':li})
        r[field]=value
        r['evidence'][field]=[{'path':path,'line':li}]
