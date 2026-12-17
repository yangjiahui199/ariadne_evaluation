import json, pathlib, datetime, re
BASE=pathlib.Path(__file__).resolve().parents[2]
HERE=pathlib.Path(__file__).resolve().parent
INPUT=json.loads((BASE/'collection/collect-input.json').read_text())
INDEX=json.loads((BASE/'collection/tool-events.json').read_text())['records']
EXEC=json.loads((HERE/'ariadne-execution.json').read_text())
_cache={}
def lines(path):
    if path not in _cache:_cache[path]=(BASE/path).read_text().splitlines()
    return _cache[path]
def raw(loc):return json.loads(lines(loc['path'])[loc['line']-1])
def outputs(r):
    return '\n'.join(str(raw(x).get('payload',{}).get('output','')) for x in r['evidence'].get('result_observed_at',[]))
def ev(path,locator,note,origin='run'):return dict(path=str(path),locator=locator,origin=origin,note=note)
def refs(r,note='实际调用、CommandExecution 与执行方收到的原始返回'):
    out=[];seen=set()
    for ls in r['evidence'].values():
        for x in ls:
            k=(x['path'],x['line'])
            if k not in seen:out.append(ev(x['path'],f"L{x['line']}",note));seen.add(k)
    return out
def seconds(a,b):
    if not a or not b:return None
    return round((datetime.datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),9)
def json_objects(text):
    dec=json.JSONDecoder();out=[];pos=0
    while pos<len(text):
        m=re.search(r'[\{\[]',text[pos:])
        if not m:break
        pos+=m.start()
        try:
            x,n=dec.raw_decode(text[pos:]);out.append(x);pos+=n
        except ValueError:pos+=1
    return out
def live_platform_call(r):
    """Identify direct simulator CLI actions, excluding later reads of archived responses."""
    return r['name']=='Bash' and bool(re.search(
        r'(?:^|&&|;|\n|\|)\s*dev_sim\s+(?:compile|deploy|test|ab|cd)\s+(?:create|get|metrics|status|list|logs)\b',
        r['command']))
def local_stage_actions(command):
    """Count actual build/test/review actions, not output filters or coverage rendering."""
    actions=[]
    for m in re.finditer(r'(?:^|&&|;|\n)\s*go\s+(test|build)\b',command):
        actions.append('ci.unit_test' if m[1]=='test' else 'ci.local_build')
    if re.search(r'(?:^|&&|;|\n)\s*gofmt\s+-l\b',command):
        actions.append('ci.rule_check')
    return actions
def local_stage_scope(command):
    return 'command_container' if len(local_stage_actions(command))>1 else 'stage_command'
def node_records(n):
    ids={a['session_id'] for a in n['attempts']}
    return [(i,r) for i,r in enumerate(INDEX) if r['session_id'] in ids and r['submitted_at'] and n['submitted_at']<=r['submitted_at']<=n['result_available_at']]
if __name__=='__main__':
    for i,n in enumerate(EXEC['nodes']):
        if n['node_ref'].endswith(('requirement_plan','implement','ci_test')):
            rr=node_records(n)
            print('NODE',i,n['message_order'],n['node_ref'])
            for j,r in rr:
                c=r['command']
                if r['name'] in ['Edit','Write'] or re.search(r'git diff|go test -count=1|go build|snapshot',c):
                    print(j,r['name'],r['submitted_at'],c[:190].replace('\n',' | '))
