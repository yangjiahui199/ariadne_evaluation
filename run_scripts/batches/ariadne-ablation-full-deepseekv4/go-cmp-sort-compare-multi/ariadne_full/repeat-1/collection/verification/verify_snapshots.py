import concurrent.futures
import hashlib
import json
import os
import pathlib
import shutil
import subprocess

V = pathlib.Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B / 'collection/collect-input.json').read_text())
probe = B / 'case_snapshot/evaluation/verify_test.go.txt'
jobs = {'primary-contract': '^TestBenchmarkSliceCompare$', 'secondary-contract': '^TestBenchmarkMapCompare$', 'compatibility': '^TestBenchmarkSortCompatibility$', 'candidate-audit': '^TestBenchmark'}
inventories = {}
for snap in I['delivery_snapshots']:
    src = B / snap['path']
    inv = {str(p.relative_to(src)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(src.rglob('*')) if p.is_file()}
    inventories[snap['delivery_id']] = inv
    dst = V / 'snapshots' / snap['delivery_id']
    shutil.copytree(src, dst, dirs_exist_ok=True)
(V / 'snapshot-inventories.json').write_text(json.dumps(inventories, indent=2) + '\n')

def verify(item):
    delivery, pattern = item
    dst = V / 'snapshots' / delivery
    shutil.copyfile(probe, dst / 'cmp/cmpopts/zz_benchmark_probe_test.go')
    argv = ['go', 'test', '-count=1', '-v', '-run', pattern, '.']
    env = dict(os.environ, GOCACHE=str(V / 'go-cache'), GOPATH=str(V / 'go-path'))
    proc = subprocess.run(argv, cwd=dst / 'cmp/cmpopts', env=env, capture_output=True, text=True)
    log = V / (delivery + '-probe.log')
    log.write_text('argv=' + json.dumps(argv) + '\ncwd=' + str(dst / 'cmp/cmpopts') + '\nexit_code=' + str(proc.returncode) + '\n' + proc.stdout + proc.stderr)
    return {'delivery_id': delivery, 'exit_code': proc.returncode, 'log': str(log.relative_to(B)), 'pattern': pattern}

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
    results = list(ex.map(verify, jobs.items()))
(V / 'probe-results.json').write_text(json.dumps(results, indent=2) + '\n')
print(json.dumps(results, indent=2))
