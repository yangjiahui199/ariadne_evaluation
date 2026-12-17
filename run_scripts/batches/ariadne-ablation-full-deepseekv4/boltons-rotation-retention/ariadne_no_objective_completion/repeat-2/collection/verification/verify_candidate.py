import json,hashlib,shutil,subprocess,sys,os,ast
from pathlib import Path
root=Path(__file__).resolve().parents[2]
v=root/'collection/verification'
src=root/'evidences/delivery-snapshots/boltons-rotation-retention'
dst=v/'candidate-workspace'
shutil.copytree(src,dst,dirs_exist_ok=True)
base=json.load(open(root/'evidences/dev-flow/worktree/baseline.json'))
review=json.load(open(root/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review.manifest.json'))
bmap={m['path']:m['sha256'] for m in base['manifest']}
rmap={m['path']:m['sha256'] for m in review['manifest']}
check={p:hashlib.sha256((src/p).read_bytes()).hexdigest()==h for p,h in rmap.items()}
changed=sorted(p for p in rmap if bmap.get(p)!=rmap[p])
diff=(root/'evidences/dev-flow/implementations/changes.diff').read_text()
mod=ast.parse((src/'tests/test_fileutils.py').read_text())
new_names=['test_rotate_file_full_window_keep','test_rotate_file_keep_one_multiple_rotations','test_rotate_file_sparse_backups','test_rotate_file_extension_numbering','test_rotate_file_keep_zero_raises']
tests={n.name:('tmp_path' in [a.arg for a in n.args.args]) for n in mod.body if isinstance(n,ast.FunctionDef) and n.name in new_names}
report={'archived_candidate':str(src.relative_to(root)),'source_snapshot':json.load(open(root/'evidences/dev-flow/implementations/source.json'))['snapshots']['source_snapshot'],'review_snapshot':review['snapshot_id'],'review_manifest_entry_count':len(rmap),'all_runtime_review_hashes_match_archive':all(check.values()),'mismatches':[p for p,ok in check.items() if not ok],'changed':changed,'added':sorted(set(rmap)-set(bmap)),'removed':sorted(set(bmap)-set(rmap)),'new_tests_tmp_path':tests,'production_change':diff.split('diff --git a/boltons/fileutils.py')[1].split('diff --git a/tests/test_fileutils.py')[0],'scope_passed':all(check.values()) and changed==['CHANGELOG.md','boltons/fileutils.py','tests/test_fileutils.py'] and len(tests)==5 and all(tests.values())}
(v/'scope-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
cmd=[sys.executable,str(root/'case_snapshot/evaluation/verify.py')]
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(v))
r=subprocess.run(cmd,cwd=dst,env=env,text=True,capture_output=True)
(v/'requirement-verification.log').write_text('cwd='+str(dst)+'\ncommand='+str(cmd)+'\norigin=collector; independent verification only\n'+r.stdout+r.stderr+'\nexit_code='+str(r.returncode)+'\n')
print(json.dumps({'scope_passed':report['scope_passed'],'probe_exit':r.returncode,'probe_output':r.stdout+r.stderr},ensure_ascii=False))
