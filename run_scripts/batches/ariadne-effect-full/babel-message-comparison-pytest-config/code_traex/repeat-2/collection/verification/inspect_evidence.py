import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
INPUT = json.loads((ROOT/'collection/collect-input.json').read_text())
CALLS=[]
EVENTS=[]
for s in INPUT['sessions']:
    p=ROOT/s['path']
    calls={}
    for i,l in enumerate(p.open(),1):
        d=json.loads(l); q=d.get('payload',{}); t=q.get('type')
        if d['type']=='response_item' and t=='function_call':
            c=dict(path=s['path'],line=i,time=d['timestamp'],session=s['session_id'],name=q['name'],call_id=q['call_id'],arguments=json.loads(q['arguments']),outputs=[])
            calls[q['call_id']]=c;CALLS.append(c)
        elif d['type']=='response_item' and t=='function_call_output':
            if q['call_id'] in calls:calls[q['call_id']]['outputs'].append(dict(line=i,time=d['timestamp'],output=q['output']))
        if d['type']=='event_msg':EVENTS.append(dict(path=s['path'],line=i,time=d['timestamp'],payload=q))
(Path(__file__).parent/'tool-index.json').write_text(json.dumps(CALLS,ensure_ascii=False,indent=2))
if __name__=='__main__':
    import re
    for c in CALLS:
        a=c['arguments'];cmd=a.get('command','')
        if re.search(r'pytest|compileall|dev_sim (compile|deploy|test|ab|cd) (create|cancel|get)|git diff|snapshot diff',cmd):
            outs='\n'.join(o['output'] for o in c['outputs'])
            print('\nCALL',c['path'].split('/')[-1],c['line'],c['time'],c['call_id'])
            print(cmd[:1500]);print('OUT',outs[:2200] if len(outs)<6000 else outs[-1600:])
