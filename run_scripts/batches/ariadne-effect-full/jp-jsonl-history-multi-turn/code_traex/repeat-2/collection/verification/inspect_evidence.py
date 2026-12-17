import json, pathlib, collections, re
B=pathlib.Path(__file__).resolve().parents[2]
V=pathlib.Path(__file__).resolve().parent
rows=[]; types=collections.Counter(); usage=[]
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
    sid=None; calls={}
    for n,line in enumerate(p.read_text().splitlines(),1):
        d=json.loads(line); q=d.get('payload',{}); types[(d.get('type'),q.get('type'))]+=1
        if d.get('type')=='session_meta': sid=q.get('session_id',q.get('id'))
        if d.get('type')=='response_item' and q.get('type') in ('function_call','custom_tool_call'):
            calls[q.get('call_id')]=(d,n,q)
        if d.get('type')=='response_item' and q.get('type') in ('function_call_output','custom_tool_call_output'):
            c=calls.get(q.get('call_id'))
            if c:
                rows.append(dict(session_id=sid,path=str(p.relative_to(B)),call_line=c[1],output_line=n,started_at=c[0]['timestamp'],finished_at=d['timestamp'],call=c[2],output=q))
        if d.get('type')=='event_msg' and q.get('type')=='token_count': usage.append(dict(session_id=sid,path=str(p.relative_to(B)),line=n,timestamp=d['timestamp'],payload=q))
(V/'tool_pairs.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
(V/'usage_raw.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2))
print('types',types,'pairs',len(rows),'usage',len(usage))
for x in rows:
    s=json.dumps(x['call'],ensure_ascii=False)
    if any(t in s for t in ['go test','make build','make test','time.sleep','sleep ','Completion','001-task.md']):
        out=str(x['output'].get('output',''))
        print(x['started_at'],x['path'].split('/')[-1],x['call_line'],x['output_line'],s[:380], 'OUTPUT',out[:170])
if usage: print('usage sample',usage[0])
