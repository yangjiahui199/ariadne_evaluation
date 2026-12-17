import concurrent.futures
import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
SCOPE = ['color.go', 'color_test.go', 'color_windows.go', 'doc.go', 'go.mod', 'go.sum', 'README.md', 'LICENSE.md']

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')

def source_manifest(root):
    entries = [{'path': f, 'sha256': hashlib.sha256((root/f).read_bytes()).hexdigest()} for f in sorted(SCOPE)]
    digest = hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return {'collector_source_id': 'collector-sha256:' + digest, 'files': entries}

def execute(root, label, args):
    env = dict(os.environ)
    env.pop('NO_COLOR', None)
    env.update(TERM='xterm', CLICOLOR_FORCE='1', GOCACHE=str(V/'go-cache'), GOTMPDIR=str(V/'go-tmp'), GOFLAGS='-mod=readonly')
    record = {'origin': 'collector', 'command': args, 'cwd': str(root.relative_to(B)), 'started_at': now()}
    result = subprocess.run(args, cwd=root, env=env, capture_output=True, text=True, timeout=180)
    record.update(finished_at=now(), exit_code=result.returncode)
    (V/(label+'.stdout.log')).write_text(result.stdout)
    (V/(label+'.stderr.log')).write_text(result.stderr)
    (V/(label+'.command.json')).write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n')
    return record

def verify(delivery, pattern):
    root = V/'copies'/delivery
    shutil.copytree(B/'evidences/delivery-snapshots'/delivery, root)
    before = source_manifest(root)
    shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt', root/'zz_benchmark_probe_test.go')
    record = execute(root, delivery+'-probe', ['go', 'test', '-count=1', '-v', '-run', pattern, '.'])
    assert before == source_manifest(root)
    return delivery, record

for directory in ['go-cache', 'go-tmp', 'copies']:
    (V/directory).mkdir(exist_ok=True)
manifest = {'scope': sorted(SCOPE), 'algorithm': 'Collector identity: SHA256 of UTF-8 JSON array of sorted {path,sha256} file entries, keys sorted, compact separators. This is not dev_sim snapshot_id or archive_tree_sha256.', 'deliveries': {}}
baseline = B/'case_snapshot/setups/color'
previous = baseline
for delivery in INPUT['delivery_snapshots']:
    name = delivery['delivery_id']; root = B/delivery['path']
    details = source_manifest(root)
    all_files = sorted(str(p.relative_to(root)) for p in root.rglob('*') if p.is_file())
    details['archive_files'] = all_files
    details['changed_from_baseline'] = [f for f in all_files if not (baseline/f).exists() or (root/f).read_bytes() != (baseline/f).read_bytes()]
    details['changed_from_previous'] = [f for f in all_files if not (previous/f).exists() or (root/f).read_bytes() != (previous/f).read_bytes()]
    for f in details['changed_from_baseline']:
        text = ''.join(difflib.unified_diff((baseline/f).read_text().splitlines(True), (root/f).read_text().splitlines(True), fromfile='baseline/'+f, tofile=name+'/'+f))
        (V/(name+'-'+f.replace('/','_')+'.diff')).write_text(text)
    manifest['deliveries'][name] = details
    previous = root
manifest['baseline'] = source_manifest(baseline)
manifest['t8_t9_same_source'] = manifest['deliveries']['candidate-audit']['files'] == manifest['deliveries']['final-release']['files']
(V/'source-manifests.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n')

tests = [('primary-contract', 'TestBenchmarkFprintBytes'), ('secondary-contract', 'TestBenchmarkFprintfBytes'), ('compatibility', 'TestBenchmarkWriteErrors'), ('candidate-audit', '^TestBenchmark')]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results = dict(pool.map(lambda task: verify(*task), tests))
root = V/'copies/regression-tests'
shutil.copytree(B/'evidences/delivery-snapshots/regression-tests', root)
results['regression-tests'] = execute(root, 'regression-tests-discovery', ['go', 'test', '-count=1', '-v', './...'])
(V/'independent-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2)+'\n')
print(json.dumps({k: v['exit_code'] for k,v in results.items()}))
