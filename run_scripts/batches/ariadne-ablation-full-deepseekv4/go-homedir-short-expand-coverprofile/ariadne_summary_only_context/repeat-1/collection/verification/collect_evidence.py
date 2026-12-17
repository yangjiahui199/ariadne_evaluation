import json
import re
import hashlib
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B/'collection/collect-input.json').read_text())
RUN = INPUT['run']
DELIVERY = 'go-homedir-short-expand-coverprofile'
SOURCE = 'f2a786fb219681ff020589fdc90fb1d9bcddc3f184c8f5aef1a2bde635946155'
TEST = '6e35b9e1e5843de20211e3c49cf661e578a296cbc193b4ea50146e789ba8c8a3'
records = json.loads((B/'collection/tool-events.json').read_text())['records']
cache = {}
def rows(path):
    if path not in cache:
        cache[path] = [json.loads(line) for line in (B/path).read_text().splitlines()]
    return cache[path]
def ev(path, locator, note, origin='run'):
    return dict(path=path, locator=locator, origin=origin, note=note)
def seconds(a,b):
    if a is None or b is None: return None
    return round((datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),9)
def iso_ms(ms):
    return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def json_objects(output):
    if not isinstance(output,str): return
    decoder=json.JSONDecoder()
    # Read output often includes line numbers. Only literal JSON data in tool
    # output are decoded, never shell commands or source instructions.
    for line in output.splitlines():
        line=re.sub(r'^\s*\d+\t','',line).strip()
        for match in re.finditer(r'\{',line):
            try: obj,_=decoder.raw_decode(line[match.start():])
            except ValueError: continue
            if isinstance(obj,dict): yield obj
            break
raw=[]
for i,r in enumerate(records):
    s=r['evidence']['submitted_at'][0]
    call=rows(s['path'])[s['line']-1]
    p=call['payload']
    assert p['type']=='function_call' and p['call_id']==r['call_id']
    assert call['timestamp']==r['submitted_at']
    args=json.loads(p['arguments'])
    outputs=[]
    evidence=[ev(s['path'],f"L{s['line']}; $.payload.call_id={r['call_id']}",'实际工具调用及提交时间')]
    starts=[]; ends=[]; intervals=[]
    for n,event in enumerate(rows(s['path']),1):
        payload=event.get('payload',{})
        if payload.get('item',{}).get('id')==r['call_id'] and payload.get('type')=='item_completed':
            start=payload.get('started_at_ms');end=payload.get('completed_at_ms')
            if start is not None and end is not None:
                starts.append(iso_ms(start));ends.append(iso_ms(end));intervals.append((n,payload.get('item',{}).get('type')))
                evidence.append(ev(s['path'],f'L{n}; $.payload.started_at_ms/completed_at_ms','对应实际动作起止；CommandExecution 与其他工具动作均核验'))
    for obs in r['observations']:
        event=rows(obs['path'])[obs['line']-1]
        p=event.get('payload',{})
        assert p.get('type')=='function_call_output' and p.get('call_id')==r['call_id']
        outputs.append(dict(timestamp=event['timestamp'],output=p.get('output'),path=obs['path'],line=obs['line']))
        evidence.append(ev(obs['path'],f"L{obs['line']}; $.payload.output",'执行方实际收到的工具返回及观察时间'))
    raw.append(dict(index=i,session_id=r['session_id'],turn_id=r['turn_id'],call_id=r['call_id'],name=r['name'],command=r['command'],args=args,
                    submitted_at=call['timestamp'],started_at=min(starts) if starts else None,finished_at=max(ends) if ends else None,
                    result_observed_at=r['result_observed_at'],outputs=outputs,evidence=evidence,intervals=intervals))

def eref(i): return raw[i]['evidence']
def out(i): return '\n'.join(str(x['output']) for x in raw[i]['outputs'])
def tool_ref(i,scope):
    return {k:raw[i][k] for k in ['session_id','turn_id','call_id']} | dict(scope=scope)
def objs(i):
    return [(obj,o) for o in raw[i]['outputs'] for obj in json_objects(o['output'])]

platform=[]
for i,r in enumerate(raw):
    c=r['command']
    # Hand-written reports and task summaries cannot establish platform facts.
    if r['name']=='Bash' and re.search(r'\bdev_sim (compile|deploy|test|ab|cd) (create|get|metrics)\b',c) and ('<<' not in c or i==354):
        for obj,o in objs(i):
            if obj.get('kind') in ['compile','deploy','test','ab','cd'] and obj.get('id'):
                platform.append(dict(index=i,object=obj,observed_at=o['timestamp'],path=o['path'],line=o['line']))

nav={
    'tool_calls':len(raw),'actual_timed_actions':sum(r['started_at'] is not None for r in raw),
    'index_missing_actual_times':[r['index'] for r in raw if r['started_at'] and records[r['index']]['started_at'] is None],
    'tasks':{},'source_snapshot_responses':[]
}
for p in platform:
    obj=p['object'];tid=obj['id']
    entry=nav['tasks'].setdefault(tid,dict(kind=obj['kind'],observations=[]))
    if obj.get('created_at') and obj.get('parameters') and 'create' in raw[p['index']]['command'] and obj.get('reused') is False:
        entry['create']=dict(index=p['index'],created_at=obj['created_at'],parameters=obj['parameters'])
    if obj.get('finished_at') and obj.get('result') and obj.get('status')=='succeeded':
        entry.setdefault('terminal',dict(index=p['index'],started_at=obj['started_at'],finished_at=obj['finished_at'],observed_at=p['observed_at'],result=obj['result']))
    entry['observations'].append(dict(index=p['index'],status=obj.get('status'),observed_at=p['observed_at']))
for i in [128,182,335,686]:
    for obj,o in objs(i):
        if obj.get('snapshot_id'):
            nav['source_snapshot_responses'].append(dict(index=i,object=obj,observed_at=o['timestamp']))
(V/'raw-evidence-navigation.json').write_text(json.dumps(nav,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    print(json.dumps({k:v for k,v in nav.items() if k!='source_snapshot_responses'},ensure_ascii=False,indent=2)[:16000])
