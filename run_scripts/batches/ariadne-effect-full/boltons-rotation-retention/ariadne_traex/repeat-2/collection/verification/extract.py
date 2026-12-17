import json, re
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
inp = json.loads((BASE/'collection/collect-input.json').read_text())
calls=[]; usage=[]; sessions=[]
for session in inp['sessions']:
    f=BASE/session['path']
    if not f.is_file(): continue
    rows=[json.loads(l) for l in f.open()]
    responses={r['payload'].get('call_id'):(i,r) for i,r in enumerate(rows,1) if r.get('type')=='response_item' and r.get('payload',{}).get('type')=='function_call_output'}
    for i,r in enumerate(rows,1):
        p=r.get('payload',{})
        if r.get('type')=='response_item' and p.get('type')=='function_call':
            try: args=json.loads(p.get('arguments','{}'))
            except Exception: args={'raw':p.get('arguments')}
            oi,orr=responses.get(p.get('call_id'),(None,None))
            calls.append(dict(path=session['path'],line=i,at=r['timestamp'],name=p.get('name'),call_id=p.get('call_id'),args=args,output_line=oi,output_at=orr['timestamp'] if orr else None,output=orr['payload'].get('output') if orr else None))
        if r.get('type')=='token_usage_record':
            usage.append(dict(path=session['path'],line=i,at=r['timestamp'],payload=p))
    sessions.append(dict(path=session['path'],session_id=session['session_id'],lines=len(rows),types=dict(Counter(r['type'] for r in rows)),first=rows[0]['timestamp'],last=rows[-1]['timestamp']))
(OUT/'extracted_calls.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2))
(OUT/'extracted_usage.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2))
(OUT/'session_inventory.json').write_text(json.dumps(sessions,ensure_ascii=False,indent=2))
print('Sessions',len(sessions),'calls',len(calls),'usage',len(usage),'unpaired calls',sum(x['output_line'] is None for x in calls))
for c in calls:
    if c['name']=='Bash' and any(k in c['args'].get('command','') for k in ['sleep','time.sleep','pytest','compileall']):
        cmd=c['args']['command']
        if 'sleep' not in cmd or 'time.sleep' in cmd or re.search(r'for |while ',cmd):
            print(c['path'].split('/')[-1],c['line'],c['at'],cmd[:700],str(c['output'])[:300])
print('Wait calls',sum(c['name']=='Bash' and 'sleep' in c['args'].get('command','') for c in calls))
