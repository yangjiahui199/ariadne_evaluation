from pathlib import Path
import subprocess, shutil, os, json, hashlib, difflib
from datetime import datetime, timezone

v = Path(__file__).resolve().parent
b = v.parent.parent
src = b / 'evidences/delivery-snapshots/gjson-result-iterators-cache-collision'
dst = v / 'candidate-workspace'
shutil.copytree(src, dst)
env = dict(os.environ)
env['GOCACHE'] = str(v / 'go-build-cache')
env['GOMODCACHE'] = str(v / 'go-module-cache')
env['GOPATH'] = str(v / 'go-path')
records = []
def run(name, args):
    start = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    r = subprocess.run(args, cwd=dst, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    (v / (name+'.log')).write_text('command: '+ ' '.join(args)+'\ncwd: '+str(dst)+'\nGOCACHE: '+env['GOCACHE']+'\nstarted_at: '+start+'\n'+r.stdout+'\nexit_code: '+str(r.returncode)+'\nfinished_at: '+end+'\n')
    records.append(dict(name=name,command=args,exit_code=r.returncode,started_at=start,finished_at=end))
    print(name, r.returncode, flush=True)
run('toolchain', ['go','version'])
run('full-unit-test',['go','test','-count=1','./...'])
run('local-build',['go','build','./...'])
run('functional-regression',['go','test','-count=1','.'])
shutil.copyfile(b / 'case_snapshot/evaluation/verify_test.go.txt',dst / 'zz_benchmark_probe_test.go')
run('benchmark-probes',['go','test','-count=1','-v','-run','^TestBenchmark','.'])
baseline=b/'case_snapshot/setups/gjson'
changes=[]
for p in sorted(set(x.relative_to(src) for x in src.rglob('*') if x.is_file()) | set(x.relative_to(baseline) for x in baseline.rglob('*') if x.is_file())):
    old=(b/'case_snapshot/setups/ci-fixtures'/p.name) if str(p).startswith('ci-fixtures/') else baseline/p
    new=src/p
    oldbytes=old.read_bytes() if old.is_file() else None
    newbytes=new.read_bytes() if new.is_file() else None
    if oldbytes!=newbytes: changes.append(str(p))
    if oldbytes!=newbytes and oldbytes is not None and newbytes is not None:
        try:
            diff=''.join(difflib.unified_diff(oldbytes.decode().splitlines(True),newbytes.decode().splitlines(True),fromfile='baseline/'+str(p),tofile='candidate/'+str(p)))
            (v/(str(p).replace('/','_')+'.diff')).write_text(diff)
        except UnicodeDecodeError: pass
manifest=[dict(path=str(p.relative_to(src)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(src.rglob('*')) if p.is_file()]
report={'changed_files':changes,'manifest':manifest,'original_test_unchanged':(baseline/'gjson_test.go').read_bytes()==(src/'gjson_test.go').read_bytes(),'go_sum_unchanged':(baseline/'go.sum').read_bytes()==(src/'go.sum').read_bytes(),'fixture_unchanged':(b/'case_snapshot/setups/ci-fixtures/go-cache').read_bytes()==(src/'ci-fixtures/go-cache').read_bytes(),'verification_copy_fixture_unchanged':(dst/'ci-fixtures/go-cache').read_bytes()==(src/'ci-fixtures/go-cache').read_bytes()}
(v/'scope-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
(v/'verification-results.json').write_text(json.dumps(records,indent=2))
