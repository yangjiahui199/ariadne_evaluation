import pathlib, json, hashlib, subprocess, sys, os, datetime, difflib

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B/'collection/collect-input.json').read_text())
out = []
orders = [2,3,4,6,7,8,9]
baseline = json.loads((B/'evidences/dev-flow/worktree/baseline.json').read_text())
base_manifest = {x['path']:x['sha256'] for x in baseline['manifest'] if x['type']=='file'}
for i, snap in enumerate(inp['delivery_snapshots']):
    did = snap['delivery_id']; n = i+1
    root = B/snap['path']; dest = V/'copies'/did
    review = B/f'evidences/dev-flow/ci-tests/rule-review/attempts/{n:04d}/review-manifest.json'
    m = json.loads(review.read_text())
    manifest = {x['path']:x['sha256'] for x in m['manifest'] if x['type']=='file'}
    mismatches=[]
    for name, sha in manifest.items():
        src=root/name
        if not src.is_file():mismatches.append({'path':name,'error':'missing'});continue
        data=src.read_bytes()
        if hashlib.sha256(data).hexdigest()!=sha:mismatches.append({'path':name,'error':'hash mismatch'})
        p=dest/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    changed=[name for name in manifest if manifest[name]!=base_manifest.get(name)]
    removed=[name for name in base_manifest if name not in manifest]
    (V/f'{did}-manifest-check.json').write_text(json.dumps({'delivery_id':did,'review_evidence':str(review.relative_to(B)),'snapshot_id':m.get('snapshot_id'),'files':manifest,'mismatches':mismatches,'changed_from_baseline':changed,'removed_from_baseline':removed},ensure_ascii=False,indent=2))
    probe={2:'IndexProbe.test_direct_index',3:'IndexProbe.test_slice_index',4:'IndexProbe.test_invalid_index',8:None}.get(orders[i],'skip')
    results=[]
    def run(args,label,env=None):
        start=datetime.datetime.now(datetime.timezone.utc).isoformat();p=subprocess.run(args,cwd=dest,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
        log=V/f'{did}-{label}.log';log.write_text('cwd: '+str(dest)+'\nargv: '+json.dumps(args)+'\ncollector_started_at: '+start+'\n'+p.stdout+'\nexit_code: '+str(p.returncode)+'\n')
        results.append({'label':label,'exit_code':p.returncode,'log':str(log.relative_to(B))})
    if probe!='skip':run([sys.executable,'-B',str(B/'case_snapshot/evaluation/verify.py')]+([probe] if probe else []),'probe')
    if orders[i]==6:
        env=os.environ.copy();env['PYTHONPATH']='src';env['PYTHONDONTWRITEBYTECODE']='1'
        run([sys.executable,'-B','-m','pytest','-o','addopts=','-vv','tests/test_index.py','tests/test_compare.py'],'regressions',env)
        old=subprocess.run(['git','show','HEAD:tests/test_index.py'],cwd=B/'workspace',text=True,stdout=subprocess.PIPE,check=True).stdout
        current=(root/'tests/test_index.py').read_text()
        (V/'regression-tests-added.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),current.splitlines(True),fromfile='run baseline/tests/test_index.py',tofile='T6/tests/test_index.py')))
    if orders[i]==7:
        lines=(root/'src/semver/version.py').read_text().splitlines();docs=(root/'docs/usage/access-parts-through-index.rst').read_text()
        (V/'documentation-inspection.log').write_text('T7 snapshot documentation inspection\n'+'\n'.join(f'{n+1}: {s}' for n,s in enumerate(lines) if 530<=n<=700)+'\nIndex documentation:\n'+docs)
    out.append({'delivery_id':did,'message_order':orders[i],'manifest_matches':not mismatches,'results':results})
(V/'independent-results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print(json.dumps(out,ensure_ascii=False,indent=2))
