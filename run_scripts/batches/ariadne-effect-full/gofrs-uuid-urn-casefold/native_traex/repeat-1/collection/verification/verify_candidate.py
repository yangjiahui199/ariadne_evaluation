import json
import pathlib
import shutil
import subprocess
import datetime
import hashlib
import difflib

v = pathlib.Path(__file__).resolve().parent
b = v.parent.parent
inp = json.loads((b / 'collection/collect-input.json').read_text())
src = b / inp['delivery_snapshots'][0]['path']
dst = v / 'candidate-copy'
shutil.copytree(src, dst, dirs_exist_ok=True)
baseline = b / 'case_snapshot/setups/uuid'
def files(root):
    return {str(p.relative_to(root)): p for p in root.rglob('*') if p.is_file() and '.git' not in p.relative_to(root).parts}
s, base = files(src), files(baseline)
report = {'added': [], 'removed': [], 'modified': [], 'unchanged': [], 'sha256': {}}
diffs = []
for name in sorted(s.keys() | base.keys()):
    if name not in base: report['added'].append(name)
    elif name not in s: report['removed'].append(name)
    elif s[name].read_bytes() != base[name].read_bytes():
        report['modified'].append(name)
        diffs.extend(difflib.unified_diff(base[name].read_text().splitlines(True), s[name].read_text().splitlines(True), fromfile='baseline/'+name, tofile='candidate/'+name))
    else: report['unchanged'].append(name)
    if name in s: report['sha256'][name] = hashlib.sha256(s[name].read_bytes()).hexdigest()
report['scope_passed'] = report['modified'] == ['codec.go'] and not report['removed'] and all(n.endswith('_test.go') for n in report['added'])
(v/'scope-inspection.json').write_text(json.dumps(report, indent=2)+'\n')
(v/'candidate.diff').write_text(''.join(diffs))
results = []
commands = [
    ('unit', 'GOTOOLCHAIN=go1.25.0 go test -count=1 ./...'),
    ('build', 'GOTOOLCHAIN=go1.25.0 go build ./...'),
    ('functional', "GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' ."),
]
for label, cmd in commands + [('probe', 'GOTOOLCHAIN=go1.25.0 go test -count=1 -v -run ^TestBenchmark .')]:
    if label == 'probe': shutil.copyfile(b/'case_snapshot/evaluation/verify_test.go.txt', dst/'zz_benchmark_probe_test.go')
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    with (v/(label+'.log')).open('w') as log:
        log.write('Command: '+cmd+'\nWorking directory: '+str(dst)+'\nStarted at: '+start+'\n'); log.flush()
        r = subprocess.run(cmd, shell=True, cwd=dst, stdout=log, stderr=subprocess.STDOUT, executable='/bin/bash')
        end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
        log.write('\nExit code: '+str(r.returncode)+'\nFinished at: '+end+'\n')
    results.append({'label':label,'command':cmd,'exit_code':r.returncode,'started_at':start,'finished_at':end,'path':'collection/verification/'+label+'.log'})
    print(label, r.returncode, flush=True)
(v/'verification-results.json').write_text(json.dumps(results,indent=2)+'\n')
