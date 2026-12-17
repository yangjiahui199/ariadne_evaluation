import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = B / I['delivery_snapshots'][0]['path']
C = B / 'case_snapshot'
D = V / 'candidate-copy'
D.mkdir(exist_ok=True)
manifest = []
for p in sorted(S.rglob('*')):
    if p.is_file():
        rel = p.relative_to(S).as_posix()
        dst = D / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dst)
        manifest.append(dict(path=rel, type='file', sha256=hashlib.sha256(p.read_bytes()).hexdigest()))

def snapshot(entries):
    body = 'dev_sim.snapshot/v1\n' + json.dumps(entries, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(body.encode()).hexdigest()

baseline = []
diff = []
changed = []
for p in sorted((C / 'setups/go-homedir').rglob('*')):
    if not p.is_file():
        continue
    rel = p.relative_to(C / 'setups/go-homedir').as_posix()
    baseline.append(dict(path=rel, type='file', sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    a, b = p.read_text(), (D / rel).read_text()
    if a != b:
        changed.append(rel)
        diff.extend(difflib.unified_diff(a.splitlines(True), b.splitlines(True), fromfile='baseline/'+rel, tofile='candidate/'+rel))
(V / 'scope.diff').write_text(''.join(diff))
old = (C / 'setups/go-homedir/homedir.go').read_text()
new = (D / 'homedir.go').read_text()
def outside_expand(s):
    return s[:s.index('func Expand(')] + s[s.index('\nfunc dirUnix('):]
report = dict(
    archive_path=I['delivery_snapshots'][0]['path'],
    archive_manifest=manifest,
    candidate_source_snapshot=snapshot([e for e in manifest if e['path'] in ['homedir.go', 'homedir_test.go']]),
    baseline_source_snapshot=snapshot(baseline),
    changed_files=changed,
    production_outside_expand_unchanged=outside_expand(old) == outside_expand(new),
    archive_files=[e['path'] for e in manifest],
    fixture_in_delivery_archive=(S / 'ci-fixtures/coverage.out/retained.txt').exists(),
    commands=[],
)
env = os.environ.copy()
env.update(GO111MODULE='off', GOCACHE=str(V / 'go-cache'), GOPATH=str(V / 'go-path'), GOTMPDIR=str(V / 'go-tmp'))
Path(env['GOTMPDIR']).mkdir(exist_ok=True)
def run(label, args):
    start = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    r = subprocess.run(args, cwd=D, env=env, capture_output=True, text=True)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    log = V / (label + '.log')
    log.write_text('COMMAND: GO111MODULE=off ' + ' '.join(args) + '\nCWD: '+str(D)+'\nSTARTED: '+start+'\n'+r.stdout+'\nSTDERR:\n'+r.stderr+'\nEXIT_CODE: '+str(r.returncode)+'\nFINISHED: '+end+'\n')
    report['commands'].append(dict(label=label, argv=args, started_at=start, finished_at=end, exit_code=r.returncode, log=log.relative_to(B).as_posix()))
    print(label, 'exit', r.returncode, r.stdout.strip())
run('full-coverage', ['go', 'test', '-count=1', '-coverprofile='+str(V / 'independent-coverage.out'), '.'])
run('build', ['go', 'build', '.'])
run('expand-regression', ['go', 'test', '-count=1', '-run', 'TestExpand', '.'])
shutil.copyfile(C / 'evaluation/verify_test.go.txt', D / 'zz_benchmark_probe_test.go')
run('benchmark-probes', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])
report['candidate_files_still_match_archive'] = all(hashlib.sha256((D/e['path']).read_bytes()).hexdigest() == e['sha256'] for e in manifest)
(V / 'verification-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print('snapshot', report['candidate_source_snapshot'])
