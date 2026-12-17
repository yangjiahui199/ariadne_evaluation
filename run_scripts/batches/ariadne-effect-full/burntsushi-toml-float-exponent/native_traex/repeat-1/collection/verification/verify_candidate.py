import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

V = Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B / 'collection/collect-input.json').read_text())
S = B / I['delivery_snapshots'][0]['path']
BASE = B / 'case_snapshot/setups/toml'
logs = V / 'logs'
logs.mkdir(exist_ok=True)
candidate = V / 'candidate-source'
baseline = V / 'baseline-source'
shutil.copytree(S, candidate)
shutil.copytree(BASE, baseline)

def manifest(p):
    return {str(f.relative_to(p)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(p.rglob('*')) if f.is_file()}

before = manifest(BASE)
after = manifest(S)
changes = {'added': sorted(after.keys() - before.keys()),
           'removed': sorted(before.keys() - after.keys()),
           'modified': sorted(k for k in before.keys() & after.keys() if before[k] != after[k])}
report = {'snapshot_path': I['delivery_snapshots'][0]['path'],
          'baseline_path': 'case_snapshot/setups/toml',
          'baseline_manifest': before, 'candidate_manifest': after, 'changes': changes,
          'candidate_copy_exact': manifest(candidate) == after,
          'baseline_copy_exact': manifest(baseline) == before}
(logs / 'source-inspection.json').write_text(json.dumps(report, indent=2) + '\n')
diff = ''.join(difflib.unified_diff((BASE/'encode.go').read_text().splitlines(True),
                                 (S/'encode.go').read_text().splitlines(True),
                                 fromfile='baseline/encode.go', tofile='candidate/encode.go'))
(logs / 'encode.diff').write_text(diff)

env = os.environ.copy()
env.update({'GOCACHE': str(V/'go-cache'), 'GOPATH': str(V/'go-path'), 'GOPROXY': 'off', 'GOSUMDB': 'off'})
def run(name, argv, cwd):
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    p = subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    log = logs / (name + '.log')
    log.write_text('COMMAND: ' + json.dumps(argv) + '\nCWD: ' + str(cwd) + '\nSTARTED_AT: '+start+'\n' + p.stdout + '\nEXIT_CODE: ' + str(p.returncode) + '\nFINISHED_AT: '+end+'\n')
    print(name, p.returncode, p.stdout[-700:], flush=True)
    return {'name': name, 'command': argv, 'cwd': str(cwd.relative_to(B)), 'exit_code': p.returncode,
            'started_at': start, 'finished_at': end, 'log': str(log.relative_to(B))}

results = []
results.append(run('candidate-snapshot', ['dev_sim', 'snapshot', '.', '--project-root', str(candidate), '--exclude', '.trae', '--json'], candidate))
results.append(run('baseline-snapshot', ['dev_sim', 'snapshot', '.', '--project-root', str(baseline), '--exclude', '.trae', '--json'], baseline))
results.append(run('go-version', ['go', 'version'], candidate))
results.append(run('local-unit', ['go','test','-count=1','./...'], candidate))
results.append(run('local-build', ['go','build','./...'], candidate))
results.append(run('local-functional', ['go','test','-count=1','-run','Encode|Roundtrip|RoundTrip|Toml','.'], candidate))
shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt', candidate/'zz_benchmark_probe_test.go')
results.append(run('benchmark-probes', ['go','test','-count=1','-v','-run','^TestBenchmark','.'], candidate))
(logs/'verification-results.json').write_text(json.dumps(results, indent=2)+'\n')
