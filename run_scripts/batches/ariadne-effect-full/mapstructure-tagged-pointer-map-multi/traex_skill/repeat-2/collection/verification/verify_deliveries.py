import difflib
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parents[1]
inp = json.loads((BASE / 'collection/collect-input.json').read_text())
baseline = BASE / 'case_snapshot/setups/mapstructure'
def manifest(path):
    return {str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(path.rglob('*')) if p.is_file()}
def fingerprint(entries):
    return 'collector-sha256:' + hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
records = []
for snap in inp['delivery_snapshots']:
    did = snap['delivery_id']
    src = BASE / snap['path']
    entries = manifest(src)
    target = ROOT / 'copies' / did
    if target.exists():
        raise RuntimeError('Refusing to overwrite existing verification copy: ' + str(target))
    shutil.copytree(src, target)
    record = dict(delivery_id=did, archived_path=snap['path'],
                  source_snapshot=fingerprint(entries), files_sha256=entries,
                  copy_path=str(target.relative_to(BASE)), baseline_changed_files=[],
                  tests=[])
    diff = []
    for name in sorted(set(entries) | set(manifest(baseline))):
        old = baseline / name
        new = src / name
        old_bytes = old.read_bytes() if old.exists() else b''
        new_bytes = new.read_bytes() if new.exists() else b''
        if old_bytes != new_bytes:
            record['baseline_changed_files'].append(name)
            diff.extend(difflib.unified_diff(old_bytes.decode().splitlines(True), new_bytes.decode().splitlines(True), fromfile='baseline/'+name, tofile=did+'/'+name))
    (ROOT / (did + '.diff')).write_text(''.join(diff))
    patterns = {'primary-contract': '^TestBenchmarkTaggedPointer$',
                'secondary-contract': '^TestBenchmarkSquashAndTag$',
                'compatibility': '^TestBenchmarkLeafAndReverse$',
                'candidate-audit': '^TestBenchmark'}
    commands = []
    if did in patterns:
        shutil.copyfile(BASE / 'case_snapshot/evaluation/verify_test.go.txt', target / 'zz_benchmark_probe_test.go')
        commands.append(('probe', ['go', 'test', '-count=1', '-v', '-run', patterns[did], '.']))
    if did == 'regression-tests':
        commands.append(('regression', ['go', 'test', '-count=1', '-v', './...']))
    env = os.environ.copy()
    env.update(GOCACHE=str(ROOT / 'go-cache'), GOPATH=str(ROOT / 'go-path'), GOTMPDIR=str(ROOT / 'go-tmp'))
    for d in ['go-cache', 'go-path', 'go-tmp']:
        (ROOT / d).mkdir(exist_ok=True)
    for label, command in commands:
        started = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        result = subprocess.run(command, cwd=target, env=env, text=True, capture_output=True, timeout=120)
        ended = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        log = ROOT / (did + '-' + label + '.log')
        log.write_text('origin=collector\ncwd='+str(target)+'\ncommand='+ ' '.join(command) + '\nstarted_at='+started+'\n'+result.stdout+result.stderr+'\nexit_code='+str(result.returncode)+'\nfinished_at='+ended+'\n')
        record['tests'].append(dict(command=command, exit_code=result.returncode, log=str(log.relative_to(BASE)), started_at=started, finished_at=ended))
        print(did, label, 'exit_code', result.returncode, flush=True)
    assert manifest(src) == entries, 'Original snapshot changed'
    records.append(record)
report = dict(origin='collector', fingerprint_algorithm='sha256(canonical JSON mapping relative path to file SHA256); includes every archived source, test, documentation and workflow file', deliveries=records,
              t8_t9_source_equal=records[-2]['files_sha256']==records[-1]['files_sha256'])
(ROOT / 'verification_results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print('T8/T9 full source scope equal:', report['t8_t9_source_equal'])
