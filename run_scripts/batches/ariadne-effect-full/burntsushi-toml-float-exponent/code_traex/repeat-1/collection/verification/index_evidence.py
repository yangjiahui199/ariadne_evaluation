import json
from pathlib import Path

B = Path(__file__).resolve().parents[2]
V = Path(__file__).resolve().parent
inp = json.loads((B/'collection/collect-input.json').read_text())
index=[]
stats=[]
for s in inp['sessions']:
    p=B/s['path']
    events=[(i,json.loads(l)) for i,l in enumerate(p.read_text().splitlines(),1)]
    outputs={d['payload']['call_id']:(i,d) for i,d in events if d['type']=='response_item' and d['payload']['type']=='function_call_output'}
    for i,d in events:
        pl=d.get('payload',{})
        if d['type']=='response_item' and pl['type']=='function_call':
            oi,od=outputs.get(pl['call_id'],(None,{}))
            index.append({'session_id':s['session_id'],'path':s['path'],'line':i,'timestamp':d['timestamp'],'call_id':pl['call_id'],'name':pl['name'],'arguments':pl['arguments'],'output_line':oi,'output_at':od.get('timestamp'),'output':od.get('payload',{}).get('output')})
    usages=[(i,d) for i,d in events if d['type']=='token_usage_record']
    stats.append({'session_id':s['session_id'],'path':s['path'],'first_at':events[0][1]['timestamp'],'last_at':events[-1][1]['timestamp'],'calls':sum(1 for a in index if a['session_id']==s['session_id']),'unpaired_calls':sum(a['output_line'] is None for a in index if a['session_id']==s['session_id']),'usage_records':len(usages),'usage_sum':{k:sum(d['payload']['usage'].get(k,0) for _,d in usages) for k in ['input_tokens','output_tokens','total_tokens']},'last_thread_usage':usages[-1][1]['payload'].get('thread_token_usage')})
(V/'tool_index.json').write_text(json.dumps(index,ensure_ascii=False,indent=2)+'\n')
(V/'session_audit.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n')
with (V/'tool_index.txt').open('w') as f:
    for n,a in enumerate(index):
        f.write(f"INDEX {n} {a['timestamp']} {a['name']} {a['path']}:{a['line']} -> {a['output_at']}:{a['output_line']}\n{a['arguments']}\nOUTPUT {str(a['output'])[:2200]}\n\n")
print(json.dumps(stats,ensure_ascii=False,indent=2))
