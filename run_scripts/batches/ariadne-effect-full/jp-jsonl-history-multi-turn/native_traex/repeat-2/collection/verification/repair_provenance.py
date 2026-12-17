import json,pathlib,hashlib
B=pathlib.Path(__file__).resolve().parents[2]
V=pathlib.Path(__file__).resolve().parent
I=json.loads((B/'collection/collect-input.json').read_text())
E=json.loads((B/'evidences/collect-input.json').read_text())
for key in ('run','sources','sessions','delivery_snapshots'):
    assert I[key]==E[key], 'archived runner metadata mismatch: '+key
session_path=I['sessions'][0]['path']
row=json.loads((B/session_path).read_text().splitlines()[7])
assert row['payload']['role']=='user'
text='\n'.join(c.get('text','') for c in row['payload']['content'])
assert text.strip()==(B/'case_snapshot/messages/001-task.md').read_text().strip()
target=pathlib.Path(I['output_file'])
before=target.read_bytes()
candidate=json.loads(before)
changes=[]
def walk(value,location='$'):
    if isinstance(value,dict):
        if set(value)=={'path','locator','origin','note'}:
            if value['path']=='collection/collect-input.json' and value['origin']=='run':
                old=dict(value)
                value['path']='evidences/collect-input.json'
                value['note']+='；已核对该运行归档与收集入口的对应元数据完全一致。'
                changes.append(dict(location=location,before=old,after=dict(value)))
            elif value['path']=='case_snapshot/messages/001-task.md' and value['origin']=='run':
                old=dict(value)
                value.update(path=session_path,locator='line 8',note='本次运行实际收到的 T1 原文；已逐字核对其与本 case T1 文本一致，独立别名验收期望仅取该原文。')
                changes.append(dict(location=location,before=old,after=dict(value)))
        for k,v in value.items():walk(v,location+'.'+k)
    elif isinstance(value,list):
        for i,v in enumerate(value):walk(v,f'{location}[{i}]')
walk(candidate)
assert len(changes)==14, f'unexpected provenance change count: {len(changes)}'
target.write_text(json.dumps(candidate,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
builder=V/'build_collection.py'
source=builder.read_text()
assert source.count("ev('collection/collect-input.json',")==2
source=source.replace("ev('collection/collect-input.json',","ev('evidences/collect-input.json',")
old="ev('case_snapshot/messages/001-task.md',req if req.startswith('alias_k') else 'original reference table','独立别名验收期望仅取本 case T1')"
assert old in source
source=source.replace(old,"se(8,'本次运行实际收到的 T1 原文与本 case T1 逐字一致；独立别名验收期望仅取该原文')")
builder.write_text(source)
report=dict(output_file=str(target.relative_to(B)),before_sha256=hashlib.sha256(before).hexdigest(),after_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),archived_metadata_matches=True,runtime_t1_matches_case_text=True,evidence_reference_changes=changes,unchanged_fields='运行身份、时间、快照、阶段业务结果、需求判定、等待、usage 与 summary 均未修改。')
(V/'provenance-repair.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'corrected_references':len(changes),'output_file':str(target.relative_to(B))},ensure_ascii=False))
