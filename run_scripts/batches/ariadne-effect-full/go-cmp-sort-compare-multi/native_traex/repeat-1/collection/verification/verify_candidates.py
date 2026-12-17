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
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())

def fingerprint(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file() and not any(x in p.relative_to(root).parts for x in ['.git', '.trae'])}

def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

report = {'origin': 'collector', 'source_scope': 'all archived source, tests, documentation and go.mod; no .git/.trae/cache/build/report', 'snapshots': {}, 'tests': []}
baseline = fingerprint(B / 'case_snapshot/setups/go-cmp')
prior = baseline
for snap in I['delivery_snapshots']:
    did = snap['delivery_id']
    src = B / snap['path']
    dest = V / 'copies' / did
    dest.parent.mkdir(exist_ok=True)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns('.git', '.trae'), dirs_exist_ok=True)
    f = fingerprint(src)
    # A collector identifier names archived content and is not a runtime snapshot claim.
    archive_id = 'archived-source-sha256:' + hashlib.sha256(json.dumps(f, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    report['snapshots'][did] = {'archive_source_id': archive_id, 'path': snap['path'], 'files': f,
        'changed_from_baseline': sorted(k for k in f.keys() & baseline.keys() if f[k] != baseline[k]),
        'added_from_baseline': sorted(f.keys() - baseline.keys()), 'removed_from_baseline': sorted(baseline.keys() - f.keys()),
        'changed_from_previous': sorted(k for k in f.keys() & prior.keys() if f[k] != prior[k]),
        'copy_matches_archive_before_probe': fingerprint(dest) == f}
    prior = f
    if did in ['primary-contract', 'secondary-contract', 'compatibility', 'candidate-audit']:
        shutil.copyfile(B / 'case_snapshot/evaluation/verify_test.go.txt', dest / 'cmp/cmpopts/zz_benchmark_probe_test.go')
        pattern = {'primary-contract': 'TestBenchmarkSliceCompare', 'secondary-contract': 'TestBenchmarkMapCompare',
                   'compatibility': 'TestBenchmarkSortCompatibility', 'candidate-audit': '^TestBenchmark'}[did]
        cmd = ['go', 'test', '-count=1', '-v', '-run', pattern, '.']
        cwd = dest / 'cmp/cmpopts'
    elif did == 'regression-tests':
        cmd = ['go', 'test', '-count=1', '-v', '-run', 'TestSortCompare|TestSortSlices', './cmp/cmpopts/']
        cwd = dest
    else:
        continue
    log = V / (did + '.test.log')
    env = os.environ.copy()
    env.update({'GOCACHE': str(V / 'go-cache'), 'GOMODCACHE': str(V / 'go-mod-cache'), 'GOTOOLCHAIN': 'local'})
    start = now()
    result = subprocess.run(cmd, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    end = now()
    log.write_text('origin=collector\ncommand=' + json.dumps(cmd) + '\ncwd=' + str(cwd) + '\nstarted_at=' + start + '\n' + result.stdout + '\nexit_code=' + str(result.returncode) + '\nfinished_at=' + end + '\n')
    report['tests'].append({'delivery_id': did, 'command': cmd, 'cwd': str(cwd.relative_to(B)), 'started_at': start,
                            'finished_at': end, 'exit_code': result.returncode, 'log': str(log.relative_to(B))})
    print(did, 'exit_code=' + str(result.returncode), flush=True)
    # Save inspection diffs, including test deletions/changes, in the verification directory.
for did, info in report['snapshots'].items():
    dst = V / (did + '.diff.log')
    text = []
    import difflib
    for rel in info['changed_from_baseline']:
        old = (B / 'case_snapshot/setups/go-cmp' / rel).read_text().splitlines(keepends=True)
        new = (B / info['path'] / rel).read_text().splitlines(keepends=True)
        text.extend(difflib.unified_diff(old, new, fromfile='baseline/' + rel, tofile=did + '/' + rel))
    dst.write_text('origin=collector; baseline/candidate evidence compared read-only\n' + ''.join(text))
report['t8_t9_all_source_equal'] = report['snapshots']['candidate-audit']['files'] == report['snapshots']['final-release']['files']
(V / 'verification-results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
