import json
import hashlib
import os
import shutil
import subprocess
from pathlib import Path
from datetime import datetime, timezone

B = Path(__file__).resolve().parents[2]
V = Path(__file__).resolve().parent
S = B / 'evidences/delivery-snapshots/gofrs-uuid-urn-casefold'
W = V / 'candidate-worktree'
shutil.copytree(S, W, dirs_exist_ok=True)
baseline = B / 'case_snapshot/setups/uuid'
def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}
a, c = manifest(baseline), manifest(S)
scope = {'baseline': 'case_snapshot/setups/uuid', 'candidate': str(S.relative_to(B)),
         'added': sorted(c.keys()-a.keys()), 'deleted': sorted(a.keys()-c.keys()),
         'modified': sorted(k for k in a.keys() & c.keys() if a[k] != c[k]),
         'unchanged': sorted(k for k in a.keys() & c.keys() if a[k] == c[k]),
         'baseline_manifest': a, 'candidate_manifest': c}
(V/'scope-verification.json').write_text(json.dumps(scope, indent=2)+'\n')
diff = subprocess.run(['diff','-u',str(baseline/'codec.go'),str(S/'codec.go')],capture_output=True,text=True)
(V/'codec.diff').write_text(diff.stdout)
commands = [('regression',['go','test','-count=1','./...']),
            ('build',['go','build','./...']),
            ('focused',['go','test','-count=1','-run','FromString|Unmarshal|Parse','.'])]
records=[]
env = dict(os.environ, GOTOOLCHAIN='go1.25.0', GOCACHE=str(V/'go-cache'), GOPATH=str(V/'go-path'))
toolchain = Path('/root/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.25.0.linux-amd64/bin')
env['PATH'] = str(toolchain) + os.pathsep + env['PATH']
for name in ['regression', 'build', 'focused', 'probe']:
    log = V/(name+'.log')
    if log.exists(): shutil.copyfile(log, V/(name+'-initial.log'))
prior = V/'verification-results.json'
if prior.exists(): shutil.copyfile(prior, V/'verification-results-initial.json')
def stamp(): return datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
def run(name,args):
    start=stamp()
    p=subprocess.run(args,cwd=W,env=env,capture_output=True,text=True)
    end=stamp()
    (V/(name+'.log')).write_text('COMMAND: GOTOOLCHAIN=go1.25.0 '+__import__('shlex').join(args)+'\n'+p.stdout+p.stderr+'\nEXIT_CODE='+str(p.returncode)+'\n')
    records.append({'name':name,'argv':args,'env':{'GOTOOLCHAIN':'go1.25.0'},'cwd':str(W.relative_to(B)),
                    'toolchain_bin': str(toolchain), 'started_at':start,'finished_at':end,'exit_code':p.returncode,'log':str((V/(name+'.log')).relative_to(B))})
    print(name,p.returncode,flush=True)
for name,args in commands:run(name,args)
shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',W/'zz_benchmark_probe_test.go')
run('probe',['go','test','-count=1','-v','-run','^TestBenchmark','.'])
(V/'verification-results.json').write_text(json.dumps({'commands':records,'scope':scope},ensure_ascii=False,indent=2)+'\n')
