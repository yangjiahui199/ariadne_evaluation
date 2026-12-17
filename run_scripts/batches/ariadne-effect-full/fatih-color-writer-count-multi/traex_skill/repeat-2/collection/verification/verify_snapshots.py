import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
LOG = V / 'acceptance'
LOG.mkdir(exist_ok=True)

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')

def manifest(root):
    entries = []
    for p in sorted(root.rglob('*')):
        if p.is_file():
            entries.append({'path': p.relative_to(root).as_posix(), 'type': 'file', 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    h = hashlib.sha256(('dev_sim.snapshot/v1\n' + json.dumps(entries, separators=(',', ':'), ensure_ascii=False)).encode()).hexdigest()
    return {'source_snapshot': h, 'entries': entries}

baseline = Path(I['case_root']) / 'setups/color'
baseline_manifest = manifest(baseline)
report = {'created_at': now(), 'hash_algorithm': 'dev_sim.snapshot/v1 + LF + compact JSON of sorted path,type,sha256 entries; reproduced from archived client source, not by running dev_sim', 'baseline': baseline_manifest, 'deliveries': {}, 'checks': []}
prev = baseline
for s in I['delivery_snapshots']:
    did = s['delivery_id']
    src = B / s['path']
    dst = V / 'copies' / did
    dst.parent.mkdir(exist_ok=True)
    shutil.copytree(src, dst, dirs_exist_ok=False)
    info = manifest(src)
    changed = []
    previous_changed = []
    diffs = []
    names = sorted({p.relative_to(src).as_posix() for p in src.rglob('*') if p.is_file()} | {p.relative_to(baseline).as_posix() for p in baseline.rglob('*') if p.is_file()})
    for name in names:
        p, q = baseline / name, src / name
        a, z = (p.read_bytes() if p.exists() else b''), (q.read_bytes() if q.exists() else b'')
        if a != z:
            changed.append(name)
            diffs.extend(difflib.unified_diff(a.decode().splitlines(True), z.decode().splitlines(True), fromfile='baseline/' + name, tofile=did + '/' + name))
        pp = prev / name
        if (pp.read_bytes() if pp.exists() else b'') != z:
            previous_changed.append(name)
    (LOG / (did + '.diff')).write_text(''.join(diffs))
    info.update({'archive_path': s['path'], 'copy_path': dst.relative_to(B).as_posix(), 'changed_from_baseline': changed, 'changed_from_previous_delivery': previous_changed, 'source_snapshot_declared_at_runtime': s['source_snapshot'], 'snapshot_at': s['snapshot_at']})
    report['deliveries'][did] = info
    prev = src

env = os.environ.copy()
env.pop('NO_COLOR', None)
env.update({'TERM': 'xterm', 'CLICOLOR_FORCE': '1', 'GOCACHE': str(V / 'go-cache'), 'GOPATH': str(V / 'go-path'), 'TMPDIR': str(V / 'tmp')})
Path(env['TMPDIR']).mkdir(exist_ok=True)
for did, pattern in [('primary-contract', '^TestBenchmarkFprintBytes$'), ('secondary-contract', '^TestBenchmarkFprintfBytes$'), ('compatibility', '^TestBenchmarkWriteErrors$'), ('regression-tests', '^TestColor_FprintFprintf'), ('candidate-audit', '^TestBenchmark')]:
    dst = V / 'copies' / did
    if did != 'regression-tests':
        shutil.copyfile(Path(I['case_root']) / 'evaluation/verify_test.go.txt', dst / 'zz_benchmark_probe_test.go')
    cmd = ['go', 'test', '-count=1', '-v', '-run', pattern, '.']
    begin = now()
    r = subprocess.run(cmd, cwd=dst, env=env, capture_output=True, text=True, timeout=180)
    end = now()
    log = LOG / (did + '.test.log')
    log.write_text('origin=collector\nstarted_at=' + begin + '\ncwd=' + str(dst) + '\ncommand=env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 ' + ' '.join(cmd) + '\n' + r.stdout + r.stderr + '\nexit_code=' + str(r.returncode) + '\nfinished_at=' + end + '\n')
    report['checks'].append({'delivery_id': did, 'command': cmd, 'started_at': begin, 'finished_at': end, 'exit_code': r.returncode, 'log_path': log.relative_to(B).as_posix()})
    print(did, 'exit_code', r.returncode, flush=True)

report['t8_t9_same_source'] = report['deliveries']['candidate-audit']['source_snapshot'] == report['deliveries']['final-release']['source_snapshot']
(LOG / 'snapshot-inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print('T8/T9 same source:', report['t8_t9_same_source'], flush=True)
