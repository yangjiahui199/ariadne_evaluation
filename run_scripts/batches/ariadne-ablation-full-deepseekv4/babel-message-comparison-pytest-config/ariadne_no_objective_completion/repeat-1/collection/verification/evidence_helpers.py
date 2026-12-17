import json, pathlib, re, datetime, hashlib, calendar
V = pathlib.Path(__file__).resolve().parent
P = V.parent.parent
INPUT = json.loads((P/'collection/collect-input.json').read_text())
INDEX = json.loads(pathlib.Path(INPUT['tool_events_file']).read_text())
RECORDS = INDEX['records']
RAW = {}
def lines(path):
    if path not in RAW:
        RAW[path] = (P/path).read_text().splitlines()
    return RAW[path]
def event(ref):
    return json.loads(lines(ref['path'])[ref['line']-1])
def args(i):
    r = RECORDS[i]
    a = event(r['evidence']['submitted_at'][0])['payload'].get('arguments','{}')
    try: return json.loads(a)
    except: return {'raw':a}
def output(i):
    r=RECORDS[i]
    return '\n'.join(str(event(z).get('payload',{}).get('output','')) for z in r.get('observations',[]))
def evidence(path,locator,note,origin='run'):
    return dict(path=str(path),locator=locator,origin=origin,note=note)
def refs(i,note='原始调用、CommandExecution 起止和执行方工具返回'):
    r=RECORDS[i]; out=[]; seen=set()
    for field,zz in r['evidence'].items():
        for z in zz:
            key=(z['path'],z['line'])
            if key in seen:continue
            seen.add(key);event(z)
            out.append(evidence(z['path'],f"L{z['line']}; call_id={r['call_id']}",note+'；'+field))
    return out
def dt(s):
    return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def instant_ns(s):
    if s is None:return None
    match=re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,9}))?Z',s)
    if not match:raise ValueError('Expected UTC ISO timestamp: '+s)
    whole=datetime.datetime.strptime(match[1],'%Y-%m-%dT%H:%M:%S')
    return calendar.timegm(whole.timetuple())*1_000_000_000+int((match[2] or '').ljust(9,'0'))
def iso_from_ns(n):
    seconds,fraction=divmod(n,1_000_000_000)
    whole=datetime.datetime.fromtimestamp(seconds,datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
    return whole+('.'+f'{fraction:09d}'.rstrip('0') if fraction else '')+'Z'
def delta(a,b):
    if a is None or b is None:return None
    elapsed=instant_ns(b)-instant_ns(a)
    return elapsed/1_000_000_000 if elapsed>=0 else None
def task_objects(i):
    s=output(i); decoder=json.JSONDecoder(); found=[]
    for m in re.finditer(r'\{',s):
        try: obj,end=decoder.raw_decode(s[m.start():])
        except:continue
        if isinstance(obj,dict) and obj.get('id','').startswith(('compile_','deploy_','test_','ab_','cd_')) and 'status' in obj and 'kind' in obj:
            found.append(obj)
    return found
def platform_api_objects(i):
    """Actual platform API outputs, excluding reads of previously saved responses."""
    r=RECORDS[i]
    if r['name'] not in ['Bash','exec_command']:
        return []
    kinds=set(re.findall(r'\bdev_sim\s+(compile|deploy|test|ab|cd)\s+(?:create|get|details|status|metrics|progress|list|logs)\b',r['command']))
    if not kinds:
        return []
    return [o for o in task_objects(i) if o.get('kind') in kinds]
