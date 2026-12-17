import json, hashlib, shutil, subprocess, sys, difflib, ast
from pathlib import Path
from datetime import datetime, timezone

V=Path(__file__).resolve().parent
B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
BASE=B/'case_snapshot/setups/jmespath.py'
paths=sorted(str(p.relative_to(BASE)) for p in BASE.rglob('*') if p.is_file())
def manifest(root):
    return [{'path':p,'sha256':hashlib.sha256((root/p).read_bytes()).hexdigest()} for p in paths]
def identify(m):
    return 'collector-sha256:'+hashlib.sha256(json.dumps(m,separators=(',',':')).encode()).hexdigest()
results={}
for snap in I['delivery_snapshots']:
    did=snap['delivery_id']; root=B/snap['path']; copy=V/'copies'/did
    copy.mkdir(parents=True,exist_ok=True)
    for p in paths:
        dest=copy/p;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(root/p,dest)
    m=manifest(root); changes=[]; diff=[]
    for p in paths:
        old=(BASE/p).read_bytes();new=(root/p).read_bytes()
        if old!=new:
            changes.append(p)
            try:diff.extend(difflib.unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),fromfile='baseline/'+p,tofile=did+'/'+p))
            except UnicodeDecodeError:diff.append('binary difference '+p+'\n')
    (V/(did+'.diff')).write_text(''.join(diff))
    data={'source_snapshot':identify(m),'scope':paths,'manifest':m,'changed_files':changes,'extra_files':[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and str(p.relative_to(root)) not in paths],'tests':[]}
    named={'primary-contract':['CacheProbe.test_fifo'],'secondary-contract':['CacheProbe.test_fallback'],'compatibility':['CacheProbe.test_legacy_cache_api'],'candidate-audit':[]}
    commands=[]
    if did in named:commands.append(['python3','-B',str(B/'case_snapshot/evaluation/verify.py')]+named[did])
    if did=='regression-tests':commands.append(['python3','-B','-m','unittest','-v','tests.test_parser','tests.test_search'])
    for n,cmd in enumerate(commands,1):
        start=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
        run=subprocess.run(cmd,cwd=copy,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
        log=V/(did+f'.test-{n}.log');log.write_text('origin: collector\ncwd: '+str(copy)+'\ncommand: '+json.dumps(cmd)+'\nstarted_at: '+start+'\n'+run.stdout+'\nexit_code: '+str(run.returncode)+'\n')
        data['tests'].append({'command':cmd,'exit_code':run.returncode,'log':str(log.relative_to(B))})
    results[did]=data
audit=results['candidate-audit'];final=results['final-release']
comparison={'candidate_audit_equals_final_release':audit['manifest']==final['manifest'],'scope':paths,'source_snapshot_audit':audit['source_snapshot'],'source_snapshot_final':final['source_snapshot'],'excluded_extras':{'candidate-audit':audit['extra_files'],'final-release':final['extra_files']},'definition':'SHA256 of sorted baseline-file manifest; every original source, test, documentation and config file is included. Run infrastructure and generated files are excluded. This is a collector candidate identity, not the archive_tree_sha256 or platform compile ref.'}
(V/'snapshot-comparison.json').write_text(json.dumps(comparison,ensure_ascii=False,indent=2))
(V/'verification-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
for did,d in results.items():print(did,d['source_snapshot'],d['changed_files'],[t['exit_code'] for t in d['tests']])
print('T8/T9 equal:',comparison['candidate_audit_equals_final_release'])
