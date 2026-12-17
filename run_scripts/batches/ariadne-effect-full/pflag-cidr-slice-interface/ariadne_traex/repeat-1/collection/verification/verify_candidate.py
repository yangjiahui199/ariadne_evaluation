import datetime
import difflib
import hashlib
import json
import os
import pathlib
import shutil
import subprocess

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
B = R / 'case_snapshot/setups/pflag'
S = R / 'evidences/delivery-snapshots/pflag-cidr-slice-interface'
C = V / 'candidate-copy'
if C.exists():
    raise SystemExit('candidate-copy already exists')
shutil.copytree(S, C)
def files(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
bm, sm = files(B), files(S)
changed = [f for f in sorted(bm.keys() | sm.keys()) if bm.get(f) != sm.get(f)]
diff = ''.join(''.join(difflib.unified_diff((B/f).read_text().splitlines(True) if (B/f).exists() else [], (S/f).read_text().splitlines(True) if (S/f).exists() else [], fromfile='baseline/'+f, tofile='delivery/'+f)) for f in changed)
(V/'changes.diff').write_text(diff)
baseline_test = (B/'ipnet_slice_test.go').read_text()
candidate_test = (S/'ipnet_slice_test.go').read_text()
test_prefix_preserved = candidate_test.replace('\t"reflect"\n','',1).startswith(baseline_test)
inspection = {'baseline_path': str(B.relative_to(R)), 'delivery_path': str(S.relative_to(R)), 'changed_files': changed, 'baseline_manifest': bm, 'delivery_manifest': sm, 'original_ipnet_slice_test_preserved_except_new_import': test_prefix_preserved, 'public_slicevalue_definition_file_unchanged': bm['flag.go']==sm['flag.go'], 'build_and_dependencies_unchanged': all(bm[f]==sm[f] for f in ['go.mod','go.sum','verify/all.sh','verify/gofmt.sh','verify/golint.sh'])}
(V/'scope-inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2)+'\n')
scope = json.loads((R/'evidences/dev-flow/worktree/scope.json').read_text())
env = dict(os.environ, GOCACHE=str(V/'go-cache'), GOPATH=str(V/'go-path'))
reports=[]
def run(name, cmd):
    start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    r=subprocess.run(cmd,cwd=C,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    end=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    (V/(name+'.log')).write_text('$ '+ ' '.join(cmd)+'\n'+r.stdout+'\nEXIT_CODE='+str(r.returncode)+'\n')
    reports.append({'name':name,'command':cmd,'cwd':'collection/verification/candidate-copy','origin':'collector','started_at':start,'finished_at':end,'exit_code':r.returncode,'log':'collection/verification/'+name+'.log'})
    (V/'verification-results.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n')
    print(name,r.returncode,flush=True)
    return r
for kind in ['source','test']:
    run('snapshot-'+kind,['dev_sim','snapshot',*scope[kind]['paths'],'--project-root',str(C),'--manifest','--json'])
run('go-version',['go','version'])
run('go-test-all',['go','test','-count=1','./...'])
run('go-build-all',['go','build','./...'])
run('go-test-ipnet',['go','test','-count=1','-v','-run','IPNet','.'])
shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt',C/'zz_benchmark_probe_test.go')
run('benchmark-probes',['go','test','-count=1','-v','-run','^TestBenchmark','.'])
print('changed_files',changed,'original_tests_preserved',test_prefix_preserved,flush=True)
