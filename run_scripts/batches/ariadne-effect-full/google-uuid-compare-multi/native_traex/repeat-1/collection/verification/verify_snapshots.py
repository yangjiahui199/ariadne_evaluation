import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
RUN = ROOT.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
CASE = Path(INPUT['case_root'])
BASE = CASE / 'setups/uuid'

def manifest(path):
    result = []
    for p in sorted(path.rglob('*')):
        rel = p.relative_to(path)
        if any(x.startswith('.') for x in rel.parts):
            continue
        if p.is_file():
            result.append({'path': rel.as_posix(), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    return result

base = manifest(BASE)
reports = {}
for d in INPUT['delivery_snapshots']:
    name = d['delivery_id']
    source = RUN / d['path']
    files = manifest(source)
    raw = json.dumps(files, sort_keys=True, separators=(',', ':')).encode()
    sid = 'collected-source-sha256:' + hashlib.sha256(raw).hexdigest()
    before = {x['path']: x['sha256'] for x in base}
    after = {x['path']: x['sha256'] for x in files}
    changes = [{'path': p, 'before': before.get(p), 'after': after.get(p)}
               for p in sorted(before.keys() | after.keys()) if before.get(p) != after.get(p)]
    copy = ROOT / 'copies' / name
    copy.mkdir(parents=True, exist_ok=True)
    for x in files:
        target = copy / x['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / x['path'], target)
    report = {'delivery_id': name, 'source_path': d['path'], 'source_snapshot': sid,
              'fingerprint_method': 'SHA256 of UTF-8 compact JSON sorted by keys, sorted path manifest of non-hidden regular files; each entry path and content SHA256; no runtime/archive hash substitution.',
              'manifest': files, 'changes_from_case_baseline': changes,
              'allowed_scope': all(x['path'] == 'util.go' or x['path'].endswith('_test.go') or x['path'] == 'README.md' for x in changes),
              'collector_commands': []}
    pattern = {'primary-contract': '^TestBenchmarkThreeWay$', 'secondary-contract': '^TestBenchmarkFullBytes$',
               'compatibility': '^TestBenchmarkOrdering$', 'candidate-audit': '^TestBenchmark'}.get(name)
    cmds = []
    if pattern:
        shutil.copyfile(CASE / 'evaluation/verify_test.go.txt', copy / 'zz_benchmark_probe_test.go')
        cmds.append(['go', 'test', '-count=1', '-v', '-run', pattern, '.'])
    if name == 'regression-tests':
        cmds.extend([['go', 'test', '-list', '^TestCompareRegression$', '.'],
                     ['go', 'test', '-count=1', '-v', './...']])
    env = dict(os.environ, GOCACHE=str(ROOT / 'go-cache'), GOPATH=str(ROOT / 'go-path'),
               GOTOOLCHAIN='local', GOPROXY='off', GOSUMDB='off')
    for idx, cmd in enumerate(cmds, 1):
        start = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        r = subprocess.run(cmd, cwd=copy, env=env, text=True, capture_output=True)
        end = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        log = ROOT / f'{name}-verify-{idx}.log'
        log.write_text('origin=collector\ncommand=' + json.dumps(cmd) + '\ncwd=' + str(copy) +
                       '\nstarted_at=' + start + '\nfinished_at=' + end + '\nexit_code=' + str(r.returncode) +
                       '\nSTDOUT\n' + r.stdout + '\nSTDERR\n' + r.stderr)
        report['collector_commands'].append({'command': cmd, 'exit_code': r.returncode,
                                             'log': log.relative_to(RUN).as_posix()})
    report_path = ROOT / (name + '-inspection.json')
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    reports[name] = report
    print(name, sid, 'changes:', [x['path'] for x in changes],
          'checks:', [x['exit_code'] for x in report['collector_commands']], flush=True)
(ROOT / 'snapshot-comparison.json').write_text(json.dumps({
    'origin': 'collector', 'scope': 'same non-hidden regular-file manifest for all deliveries',
    't8_t9_equal': reports['candidate-audit']['manifest'] == reports['final-release']['manifest'],
    'source_snapshots': {k: v['source_snapshot'] for k, v in reports.items()},
    'all_original_test_files_identical': all(all(
        next((x['sha256'] for x in v['manifest'] if x['path'] == b['path']), None) == b['sha256']
        for b in base if b['path'].endswith('_test.go')) for v in reports.values())
}, indent=2) + '\n')
