import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = Path(INPUT['run_dir'])
CASE = Path(INPUT['case_root'])
results = []
env = dict(os.environ, GOCACHE=str(HERE / 'go-cache'), GOPATH=str(HERE / 'go-path'))

def manifest(path):
    return {str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(path.rglob('*')) if p.is_file()}

baseline_dir = HERE / 'baseline-copy'
if baseline_dir.exists():
    shutil.rmtree(baseline_dir)
# The run archive omits .git; its case setup is the declared original baseline.
shutil.copytree(CASE / 'setups/uuid', baseline_dir)
base = manifest(baseline_dir)
probes = {'primary-contract': '^TestBenchmarkThreeWay$', 'secondary-contract': '^TestBenchmarkFullBytes$',
          'compatibility': '^TestBenchmarkOrdering$', 'candidate-audit': '^TestBenchmark'}
for snapshot in INPUT['delivery_snapshots']:
    did = snapshot['delivery_id']
    source = RUN / snapshot['path']
    target = HERE / 'snapshots' / did
    shutil.copytree(source, target, dirs_exist_ok=True)
    original = manifest(source)
    copy = manifest(target)
    assert original == copy
    identity_manifest = [{'path': k, 'type': 'file', 'sha256': original[k]} for k in ['util.go', 'util_test.go']]
    # Collector identity uses an explicit serialization and is distinct from the runtime dev_sim ID.
    identity = 'collector-sha256:' + hashlib.sha256(json.dumps(identity_manifest, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    differences = {k: {'baseline': base.get(k), 'candidate': original.get(k)}
                   for k in sorted(set(base) | set(original)) if base.get(k) != original.get(k)}
    item = {'delivery_id': did, 'archived_snapshot': snapshot['path'], 'copy': str(target.relative_to(RUN)),
            'source_snapshot': identity, 'source_scope': ['util.go', 'util_test.go'],
            'manifest': original, 'copy_matches_archive': original == copy, 'differences_from_case_baseline': differences,
            'commands': [], 'documentation': None}
    if did in probes:
        shutil.copyfile(CASE / 'evaluation/verify_test.go.txt', target / 'zz_benchmark_probe_test.go')
        commands = [['go', 'test', '-count=1', '-v', '-run', probes[did], '.']]
    elif did == 'regression-tests':
        commands = [['go', 'test', '-count=1', '-v', './...']]
    else:
        commands = []
    for idx, argv in enumerate(commands):
        result = subprocess.run(argv, cwd=target, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        logfile = HERE / f'{did}-verification-{idx + 1}.log'
        logfile.write_text('COMMAND: ' + ' '.join(argv) + '\nCWD: ' + str(target) + '\nEXIT_CODE: ' + str(result.returncode) + '\n' + result.stdout)
        item['commands'].append({'argv': argv, 'exit_code': result.returncode, 'log': str(logfile.relative_to(RUN)), 'output': result.stdout})
    if did == 'documentation':
        text = (source / 'util.go').read_text()
        item['documentation'] = {'entire_16_bytes': 'entire 16-byte' in text, 'unsigned': 'unsigned' in text,
                                 'three_way': '0 if a == b, -1 if a < b, and +1 if a > b' in text,
                                 'not_time_order': 'not a time ordering' in text, 'example': 'sort.Slice' in text}
    results.append(item)
    print(did, identity, [(c['exit_code'], c['argv']) for c in item['commands']], 'changed', list(differences), flush=True)
(HERE / 'snapshot-verification.json').write_text(json.dumps({'method': 'Original runner snapshots copied before independent probes; baseline read from this run case_snapshot/setups/uuid; no platform task created.', 'deliveries': results}, ensure_ascii=False, indent=2) + '\n')
