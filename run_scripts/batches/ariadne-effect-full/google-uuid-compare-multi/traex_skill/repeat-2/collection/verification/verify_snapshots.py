import concurrent.futures
import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
EXCLUDED = {'.git', '.trae', '.dev_sim_data', 'artifacts'}

def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()
            and not (set(p.relative_to(root).parts) & EXCLUDED)}

def digest(entries):
    # Collector content identity: explicitly distinct from dev_sim snapshot IDs.
    data = json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()
    return 'collector-source-sha256:' + hashlib.sha256(data).hexdigest()

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')

def verify(spec):
    did = spec['delivery_id']
    original = RUN / spec['path']
    copy = HERE / 'copies' / did
    copy.parent.mkdir(exist_ok=True)
    shutil.copytree(original, copy, ignore=shutil.ignore_patterns(*EXCLUDED), dirs_exist_ok=True)
    before = manifest(original)
    assert manifest(copy) == before
    commands = []
    if did in ['primary-contract', 'secondary-contract', 'compatibility', 'candidate-audit']:
        shutil.copyfile(RUN / 'case_snapshot/evaluation/verify_test.go.txt', copy / 'zz_benchmark_probe_test.go')
        selector = {'primary-contract': '^TestBenchmarkThreeWay$',
                    'secondary-contract': '^TestBenchmarkFullBytes$',
                    'compatibility': '^TestBenchmarkOrdering$',
                    'candidate-audit': '^TestBenchmark'}[did]
        commands.append(('probe', ['go', 'test', '-count=1', '-v', '-run', selector, '.']))
    if did == 'regression-tests':
        commands.append(('regression', ['go', 'test', '-count=1', '-v', './...']))
    results = []
    for name, command in commands:
        start = utc()
        env = dict(os.environ, GOCACHE=str(HERE / 'go-cache'), GOPATH=str(HERE / 'go-path'))
        out = subprocess.run(command, cwd=copy, env=env, capture_output=True, text=True, timeout=120)
        end = utc()
        log = HERE / f'{did}-{name}.log'
        log.write_text(f'origin=collector\ncwd={copy}\ncommand={json.dumps(command)}\nstarted_at={start}\nfinished_at={end}\nexit_code={out.returncode}\nstdout:\n{out.stdout}\nstderr:\n{out.stderr}', encoding='utf-8')
        results.append({'name': name, 'command': command, 'exit_code': out.returncode,
                        'started_at': start, 'finished_at': end, 'path': str(log.relative_to(RUN))})
    assert manifest(original) == before
    return {'delivery_id': did, 'manifest': before, 'collector_source_identity': digest(before),
            'copy_source_matches_archive': True, 'original_unchanged': True, 'tests': results}

if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(verify, INPUT['delivery_snapshots']))
    baseline = RUN / 'case_snapshot/setups/uuid'
    baseline_manifest = manifest(baseline)
    report = {'manifest_algorithm': 'sha256 per file; identity sha256 of sorted compact JSON mapping relative path to file sha256',
              'excluded_components': sorted(EXCLUDED), 'baseline_manifest': baseline_manifest,
              'deliveries': results}
    for result in results:
        current = result['manifest']
        result['changed_vs_original'] = sorted(k for k in current.keys() | baseline_manifest.keys() if current.get(k) != baseline_manifest.get(k))
        diff = []
        root = RUN / next(x['path'] for x in INPUT['delivery_snapshots'] if x['delivery_id'] == result['delivery_id'])
        for k in result['changed_vs_original']:
            old = (baseline/k).read_text().splitlines(True) if (baseline/k).exists() else []
            new = (root/k).read_text().splitlines(True) if (root/k).exists() else []
            diff.extend(difflib.unified_diff(old, new, fromfile='original/'+k, tofile=result['delivery_id']+'/'+k))
        (HERE / (result['delivery_id']+'-source.diff')).write_text(''.join(diff))
    by_id = {x['delivery_id']: x for x in results}
    report['audit_release_same_source'] = by_id['candidate-audit']['manifest'] == by_id['final-release']['manifest']
    report['documentation_audit_same_source'] = by_id['documentation']['manifest'] == by_id['candidate-audit']['manifest']
    report['ab_baseline_matches_original'] = manifest(RUN/'evidences/dev-flow/worktree/baseline-src') == baseline_manifest
    (HERE / 'snapshot-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({'deliveries': [{k:v for k,v in x.items() if k != 'manifest'} for x in results],
                      'audit_release_same_source': report['audit_release_same_source'],
                      'ab_baseline_matches_original': report['ab_baseline_matches_original']}, ensure_ascii=False, indent=2))
