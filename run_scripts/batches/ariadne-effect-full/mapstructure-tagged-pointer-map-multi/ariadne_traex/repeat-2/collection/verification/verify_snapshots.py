import concurrent.futures
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent
INPUT = json.loads((ROOT.parent / 'collect-input.json').read_text())
RUN = Path(INPUT['run_dir'])
BASE = Path(INPUT['case_root']) / 'setups/mapstructure'
PROBE = Path(INPUT['case_root']) / 'evaluation/verify_test.go.txt'
env = os.environ.copy()
env.update(GOCACHE=str(ROOT / 'go-cache'), GOPATH=str(ROOT / 'go-path'), GOTOOLCHAIN='local')

def run_one(s):
    name = s['delivery_id']
    source = RUN / s['path']
    dst = ROOT / 'copies' / name
    shutil.copytree(source, dst, dirs_exist_ok=True)
    logdir = ROOT / 'logs' / name
    logdir.mkdir(parents=True, exist_ok=True)
    manifest = [{'path': str(p.relative_to(source)), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                for p in sorted(source.rglob('*')) if p.is_file()]
    changed = []
    diff = ''
    for m in manifest:
        p = source / m['path']
        b = BASE / m['path']
        if not b.exists() or p.read_bytes() != b.read_bytes():
            changed.append(m['path'])
            diff += ''.join(difflib.unified_diff(b.read_text().splitlines(True) if b.exists() else [],
                                                p.read_text().splitlines(True),
                                                fromfile='baseline/' + m['path'], tofile=name + '/' + m['path']))
    (logdir / 'baseline.diff').write_text(diff)
    identity = 'collected-source-sha256:' + hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    record = dict(delivery_id=name, source_snapshot=identity, manifest=manifest, changed_files=changed,
                  snapshot_at=s['snapshot_at'], snapshot_path=s['path'], commands=[])
    patterns = {'primary-contract': '^TestBenchmarkTaggedPointer$',
                'secondary-contract': '^TestBenchmarkSquashAndTag$',
                'compatibility': '^TestBenchmarkLeafAndReverse$',
                'candidate-audit': '^TestBenchmark'}
    cmds = []
    if name in patterns:
        shutil.copyfile(PROBE, dst / 'zz_benchmark_probe_test.go')
        cmds.append(('probe', ['go', 'test', '-count=1', '-v', '-run', patterns[name], '.']))
    if name == 'regression-tests':
        cmds.append(('regression', ['go', 'test', '-count=1', '-v', './...']))
    for label, cmd in cmds:
        result = subprocess.run(cmd, cwd=dst, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = '$ ' + ' '.join(cmd) + '\n' + result.stdout + '\nexit_code: ' + str(result.returncode) + '\n'
        (logdir / (label + '.log')).write_text(log)
        record['commands'].append(dict(label=label, command=cmd, exit_code=result.returncode,
                                       log_path=str((logdir / (label + '.log')).relative_to(RUN))))
    (logdir / 'manifest.json').write_text(json.dumps(record, indent=2))
    return record

if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run_one, INPUT['delivery_snapshots']))
    (ROOT / 'verification-results.json').write_text(json.dumps(results, indent=2))
    print(json.dumps([dict(delivery_id=x['delivery_id'], source_snapshot=x['source_snapshot'], changed_files=x['changed_files'], commands=x['commands']) for x in results], indent=2))
