import hashlib,json
from evidence_helpers import *
def manifest(p):
    return [{'path':str(f.relative_to(p)),'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in sorted(p.rglob('*')) if f.is_file()]
def identity(m):
    return 'source-sha256-'+hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()

# Apply the recorded edit payloads as data in memory. No archived command is executed.
base=B/'case_snapshot/setups/color'
state={str(p.relative_to(base)):p.read_text() for p in base.rglob('*') if p.is_file()}
edits=[];problems=[];snapshots={}
for i,r in enumerate(INDEX):
    ar=args(r);path=ar.get('file_path','')
    if not path.startswith(str(B)+'/workspace/'):continue
    rel=path[len(str(B)+'/workspace/'):]
    if rel not in state or r['name'] not in ['Write','Edit']:continue
    if not output(r).startswith('Successfully '):problems.append({'index':i,'problem':'successful mutation response missing'});continue
    before=state[rel]
    if r['name']=='Write':state[rel]=ar['content']
    else:
        old=ar['old_string'];new=ar['new_string']
        if not old or old not in before:problems.append({'index':i,'problem':'old_string not found'});continue
        state[rel]=before.replace(old,new) if ar.get('replace_all') else before.replace(old,new,1)
    m=[{'path':p,'sha256':hashlib.sha256(state[p].encode()).hexdigest()} for p in sorted(state)]
    edits.append({'index':i,'call_id':r['call_id'],'path':rel,'submitted_at':r['submitted_at'],'observed_at':r['result_observed_at'],'source_snapshot':identity(m),'manifest':m,'evidence':event_evidence(r,'原始成功 Edit/Write payload 在内存中重建候选，未执行被测命令')})
sn=json.loads((V/'snapshot-verification.json').read_text())
for item in I['delivery_snapshots']:
    prior=[e for e in edits if e['observed_at'] and e['observed_at']<=item['snapshot_at']]
    last=prior[-1] if prior else None
    got=last['source_snapshot'] if last else identity(manifest(base))
    snapshots[item['delivery_id']]={'reconstructed_source_snapshot':got,'archive_source_snapshot':sn['snapshots'][item['delivery_id']]['source_snapshot'],'matched':got==sn['snapshots'][item['delivery_id']]['source_snapshot'],'last_edit_index':last['index'] if last else None}
report={'edits':edits,'delivery_matches':snapshots,'problems':problems}
(V/'candidate-timeline.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'matches':snapshots,'problems':problems},ensure_ascii=False))
