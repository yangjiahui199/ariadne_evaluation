from collect_lib import *

original=S/'setups/uuid'
state={str(p.relative_to(original)):p.read_bytes() for p in original.rglob('*') if p.is_file()}
actions=[];checks=[];changes=[]
for i,r in enumerate(RS):
    if r['name'] not in ['Write','Edit']:continue
    ar=args(r);path=ar.get('file_path','');prefix=INPUT['workspace']+'/'
    if not path.startswith(prefix):continue
    rel=path[len(prefix):]
    if '/' in rel or not (rel.endswith('.go') or rel in ['README.md','go.mod']):continue
    events=internal_events(r)
    assert events and all(x['payload']['item']['status']=='completed' for _,_,x in events)
    t=times(r)['finished_at'];assert t
    actions.append((dt(t),i,r,ar,rel))
actions.sort(key=lambda a:a[0])
position=0
for d in SC['deliveries']:
    mo=d['message_orders'][0];m=M[mo-1];cutoff=m['turn_ended_at']
    while position<len(actions) and actions[position][0]<=dt(cutoff):
        _,i,r,ar,rel=actions[position]
        if r['name']=='Write':state[rel]=ar['content'].encode()
        else:
            old=ar['old_string'].encode();new=ar['new_string'].encode();assert old in state[rel]
            state[rel]=state[rel].replace(old,new,-1 if ar.get('replace_all') else 1)
        changes.append(dict(tool_index=i,path=rel,completed_at=times(r)['finished_at'],evidence=evidence(r,'原始 FileChange 与实际修改参数重建候选')))
        position+=1
    archive=next(s for s in INPUT['delivery_snapshots'] if s['delivery_id']==d['delivery_id'])
    root=B/archive['path'];expected={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    diff=[p for p in sorted(set(state)|set(expected)) if state.get(p)!=expected.get(p)]
    checks.append(dict(delivery_id=d['delivery_id'],cutoff_at=cutoff,matched=not diff,unmatched_paths=diff,source_write_count=position,file_sha256={p:hashlib.sha256(v).hexdigest() for p,v in state.items()}))
    assert not diff,(d['delivery_id'],diff)
save_obj=dict(method='按本次运行原始 Write/Edit 参数及成功 FileChange 内部事件，在内存逐条重建 case 初始源码，再与每轮实际归档逐文件比较；不执行源码指令，不用最终工作区补早期快照。',initial_source='case_snapshot/setups/uuid',checks=checks,changes=changes)
(V/'source-replay-verification.json').write_text(json.dumps(save_obj,ensure_ascii=False,indent=2)+'\n')
print('Raw source writes replayed',len(actions),'historical archives matched',len(checks))
