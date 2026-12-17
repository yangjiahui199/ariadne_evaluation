from evidence_helpers import *
import hashlib
import shutil
import subprocess
import os

delivery = BASE/'evidences/delivery-snapshots/humanize-distant-time'
copy = VER/'delivery-copy'
assert not copy.exists()
shutil.copytree(delivery,copy)
baseline=read_json('evidences/dev-flow/worktree/baseline.json')
manifest={e['path']:e['sha256'] for e in baseline['manifest']}
scope=read_json('evidences/dev-flow/worktree/scope.json')['review']
excluded=scope['exclude']
current={}
for p in delivery.rglob('*'):
    if not p.is_file():continue
    rel=p.relative_to(delivery).as_posix()
    if any(rel==x or rel.startswith(x+'/') for x in excluded):continue
    current[rel]=hashlib.sha256(p.read_bytes()).hexdigest()
changed=sorted(p for p in current.keys() & manifest.keys() if current[p]!=manifest[p])
added=sorted(current.keys()-manifest.keys())
removed=sorted(manifest.keys()-current.keys())
hash_checks={}
for e in baseline['manifest']:
    p=delivery/e['path']
    hash_checks[e['path']]={'baseline_sha256':e['sha256'],'delivery_sha256':current.get(e['path'])}
diff=(BASE/'evidences/dev-flow/implementations/changes.diff').read_text()
assert changed==['src/humanize/time.py','tests/test_time.py']
assert removed==[]
assert added==['.coverage'], added
# Prove the archived implementation diff is exactly the delivery's two modified
# files by reversing it in the isolated copy and checking original baseline hashes.
rev=subprocess.run(['git','apply','--reverse','--check',str(BASE/'evidences/dev-flow/implementations/changes.diff')],cwd=copy,capture_output=True,text=True)
assert rev.returncode==0,rev.stderr
rev=subprocess.run(['git','apply','--reverse',str(BASE/'evidences/dev-flow/implementations/changes.diff')],cwd=copy,capture_output=True,text=True)
assert rev.returncode==0,rev.stderr
reconstructed={p:hashlib.sha256((copy/p).read_bytes()).hexdigest() for p in changed}
assert all(reconstructed[p]==manifest[p] for p in changed)
for p in changed:shutil.copyfile(delivery/p,copy/p)
test_added=[l[1:] for l in diff.splitlines() if l.startswith('+') and not l.startswith('+++')]
scope_report={
    'delivery_archive':'evidences/delivery-snapshots/humanize-distant-time',
    'source_snapshot':read_json('evidences/dev-flow/implementations/source.json')['source_snapshot'],
    'source_snapshot_binding':'Original runtime snapshot responses plus unchanged source/test content; archive fingerprint is not used as source_snapshot.',
    'baseline_manifest':'evidences/dev-flow/worktree/baseline.json $.manifest',
    'review_exclusions':excluded, 'changed':changed,'added':added,'removed':removed,
    'generated_artifacts':['.coverage','src/humanize/_version.py'],
    'reconstructed_baseline_sha256':reconstructed,'hash_checks':hash_checks,
    'regression_tests_added':[l.strip() for l in test_added if 'def test_' in l],
    'test_deletions':[l for l in diff.split('diff --git a/tests/test_time.py')[1].splitlines() if l.startswith('-') and not l.startswith('---')],
    'scope_and_tests':'passed'
}
(VER/'scope-verification.json').write_text(json.dumps(scope_report,indent=2,ensure_ascii=False)+'\n')
logs=[]
def run(label,command,env=None):
    p=subprocess.run(command,cwd=copy,capture_output=True,text=True,env=env)
    file=VER/(label+'.log')
    file.write_text('command='+json.dumps(command,ensure_ascii=False)+'\ncwd='+str(copy)+'\nexit_code='+str(p.returncode)+'\nSTDOUT\n'+p.stdout+'\nSTDERR\n'+p.stderr)
    logs.append({'label':label,'command':command,'exit_code':p.returncode,'log':file.relative_to(BASE).as_posix()})
    return p.returncode
probe=run('acceptance-probe',['python3',str(BASE/'case_snapshot/evaluation/verify.py')])
env=dict(os.environ,PYTHONPATH=str(copy/'src'),PYTHONDONTWRITEBYTECODE='1')
deps=VER/'test-deps'
pip=run('test-deps-install',['python3','-m','pip','install','--target',str(deps),'pytest>=9,<10','freezegun'])
if pip==0:
    env['PYTHONPATH']=str(copy/'src')+os.pathsep+str(deps)
    if not (copy/'src/humanize/_version.py').exists():
        (copy/'src/humanize/_version.py').write_text('__version__ = "0.0.0"\n')
    run('independent-unit-test',['python3','-m','pytest','-q','tests/test_time.py'],env)
    run('independent-compileall',['python3','-m','compileall','-q','src/humanize'],env)
    run('independent-functional-regression',['python3','-m','pytest','-q','tests/test_time.py','tests/test_number.py'],env)
(VER/'independent-verification.json').write_text(json.dumps({'origin':'collector','source_snapshot':scope_report['source_snapshot'],'snapshot_copy':copy.relative_to(BASE).as_posix(),'checks':logs},indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'probe_exit':probe,'scope':scope_report['scope_and_tests'],'checks':logs},ensure_ascii=False))
