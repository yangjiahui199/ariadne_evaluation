import os, json, hashlib, shutil, subprocess, difflib
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
S = B/'case_snapshot/setups/go-cmp'

def manifest(root, source_only=False):
    out=[]
    for p in sorted(root.rglob('*')):
        rel=p.relative_to(root).as_posix()
        if source_only and not (rel=='go.mod' or rel.startswith('cmp/')): continue
        if p.is_symlink(): typ='symlink'; content=os.readlink(p).encode()
        elif p.is_file(): typ='file'; content=p.read_bytes()
        else: continue
        out.append(dict(path=rel,type=typ,sha256=hashlib.sha256(content).hexdigest()))
    return out

def digest(m): return hashlib.sha256(json.dumps(m,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

records={}
for d in I['delivery_snapshots']:
    name=d['delivery_id']; src=B/d['path']; dest=V/'copies'/name
    shutil.copytree(src,dest)
    full=manifest(src); m=manifest(src,True)
    records[name]=dict(original_path=d['path'],snapshot_at=d['snapshot_at'],archive_tree_sha256=d['archive_tree_sha256'],source_scope=['cmp','go.mod'],source_manifest=m,source_manifest_sha256=digest(m),archive_file_manifest=full)
    baseline=manifest(S)
    old={x['path']:x for x in baseline}; new={x['path']:x for x in full}
    changes=[p for p in sorted(set(old)|set(new)) if old.get(p)!=new.get(p)]
    records[name]['changed_paths_from_case_baseline']=changes
    log=[]
    for p in changes:
        a=(S/p).read_text().splitlines(True) if (S/p).is_file() else []
        z=(src/p).read_text().splitlines(True) if (src/p).is_file() else []
        log.extend(difflib.unified_diff(a,z,fromfile='case_baseline/'+p,tofile=name+'/'+p))
    (V/(name+'-inspection.log')).write_text('Original archived candidate: '+d['path']+'\nChanged paths: '+json.dumps(changes)+'\n'+''.join(log))

last=records['final-release']['source_manifest']
for name,r in records.items():
    r['equal_to_final_source']=r['source_manifest']==last
    r['source_snapshot']=('892f191c40a01c4bd26d4f6ba76bf4096cc9d4575e61404c66bbdc7cf189dc9a' if r['equal_to_final_source'] else 'collector-manifest-sha256:'+r['source_manifest_sha256'])
(V/'snapshot-manifests.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
probe=B/'case_snapshot/evaluation/verify_test.go.txt'
for name in ['primary-contract','secondary-contract','compatibility','candidate-audit']:
    shutil.copyfile(probe,V/'copies'/name/'cmp/cmpopts/zz_benchmark_probe_test.go')
doc=V/'copies/documentation/cmp/cmpopts/sort.go'
(V/'documentation-godoc.log').write_text('\n'.join(f'{i}: {s}' for i,s in enumerate(doc.read_text().splitlines(),1))+'\n')
print(json.dumps({k:{'source_snapshot':r['source_snapshot'],'changed_paths':r['changed_paths_from_case_baseline'],'equal_to_final_source':r['equal_to_final_source']} for k,r in records.items()},indent=2))
