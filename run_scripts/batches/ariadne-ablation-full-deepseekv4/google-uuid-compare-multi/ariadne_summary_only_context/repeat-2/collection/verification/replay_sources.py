from evidence_lib import *
import hashlib

INSPECTION=json.loads((V/'snapshot-inspection.json').read_text())
base=json.loads((R/'evidences/dev-flow/worktree/baseline.json').read_text())
names=[m['path'] for m in base['manifest'] if not m['path'].startswith(('.ariadne/','.claude/','.codex/','.trae/','artifacts/'))]
BASE={n:(R/'evidences/delivery-snapshots/final-release'/n).read_text() for n in names}
for m in base['manifest']:
    if m['path'] in BASE:
        assert hashlib.sha256(BASE[m['path']].encode()).hexdigest()==m['sha256']
state=dict(BASE)
def manifest():
    return [{'path':n,'sha256':hashlib.sha256(c.encode()).hexdigest()} for n,c in sorted(state.items())]
def identity():
    return 'collector-source-sha256:'+hashlib.sha256(json.dumps(manifest(),sort_keys=True,separators=(',',':')).encode()).hexdigest()
states={}; mutations=[]; conflicts=[]
for i,r in sorted(enumerate(INDEX),key=lambda x:dt(x[1]['submitted_at'])):
    a=args(r);p=a.get('file_path','');name=p.removeprefix(str(R/'workspace')+'/');before=identity();changed=[]
    if r['name'] in ['Edit','Write'] and (name in names or name.endswith('_test.go')) and name and '/' not in name:
        if 'Successfully' not in output(r) and 'updated' not in output(r).lower():
            conflicts.append({'index':i,'reason':'Source write result needs verification','output':output(r)})
        if r['name']=='Write':state[name]=a['content']
        else:
            old=a['old_string'];new=a['new_string'];assert old in state[name],(i,name)
            state[name]=state[name].replace(old,new) if a.get('replace_all') else state[name].replace(old,new,1)
        changed.append(name)
    if i==1000:
        state['util.go']=BASE['util.go'];state.pop('util_test.go',None);changed=['util.go','util_test.go']
    elif i==1206:
        content=(R/'evidences/delivery-snapshots/regression-tests/util_test.go').read_text()
        blob=hashlib.sha1(('blob '+str(len(content.encode()))+'\0').encode()+content.encode()).hexdigest()
        assert blob=='bc619ef8890b391b27680ffad5007a6551ac4c7c'
        state['util_test.go']=content;changed=['util_test.go']
    elif i==1333:
        state['util.go']=BASE['util.go'];state['README.md']=BASE['README.md'];state.pop('util_test.go',None);changed=['util.go','README.md','util_test.go']
    after=identity();states[str(i)]={'before':before,'after':after}
    if changed:
        mutations.append({'index':i,'submitted_at':r['submitted_at'],'observed_at':r['result_observed_at'],'files':changed,'before':before,'after':after,'manifest':manifest(),'evidence':refs(r)})
delivery_matches=[]
for s in INSPECTION:
    past=[m for m in mutations if dt(m['observed_at'])<=dt(s['snapshot_at'])]
    current=past[-1]['after'] if past else 'baseline'
    delivery_matches.append({'delivery_id':s['delivery_id'],'replayed':current,'archived':s['source_snapshot'],'equal':current==s['source_snapshot']})
    assert current==s['source_snapshot'],delivery_matches[-1]
dump('source-replay.json',{'method':'Replay actual successful Write/Edit plus the three explicit restore commands over baseline public source/test/docs. sha256 of canonical JSON path/sha256 manifest, excluding runtime infrastructure and reports. Archive tree fingerprints are not used as runtime source IDs.','mutations':mutations,'states':states,'delivery_matches':delivery_matches,'conflicts':conflicts})
print('Replayed',len(mutations),'source mutations; all',len(delivery_matches),'delivery snapshots match. Conflicts:',conflicts)
