import concurrent.futures
import datetime as dt
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

V = Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B / 'collection/collect-input.json').read_text())
tools = json.loads((V / 'normalized-tools.json').read_text())
candidate = json.loads(next(c for c in tools if c['line'] == 635)['output'].splitlines()[1])
baseline = json.loads(next(c for c in tools if c['line'] == 641)['output'].splitlines()[1])
scope = ['README.md', 'mapstructure.go', 'mapstructure_test.go']
reports = {}
for s in inp['delivery_snapshots']:
    did = s['delivery_id']
    src = B / s['path']
    dest = V / 'copies' / did
    shutil.copytree(src, dest)
    manifest = [{'path': name, 'type': 'file', 'sha256': hashlib.sha256((src/name).read_bytes()).hexdigest()} for name in scope]
    cid = 'collector-source-sha256:' + hashlib.sha256(json.dumps(manifest, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()
    if manifest == candidate['manifest']:
        cid = candidate['snapshot_id']
    changes = {}
    for p in sorted(src.rglob('*')):
        if not p.is_file():
            continue
        name = p.relative_to(src).as_posix()
        original = B / 'case_snapshot/setups/mapstructure' / name
        if not original.exists() or p.read_bytes() != original.read_bytes():
            changes[name] = ''.join(difflib.unified_diff(original.read_text().splitlines(True) if original.exists() else [], p.read_text().splitlines(True), fromfile='baseline/'+name, tofile=did+'/'+name))
    reports[did] = dict(source_snapshot=cid, scope=scope, manifest=manifest, archived_path=s['path'], copy_path=dest.relative_to(B).as_posix(), snapshot_at=s['snapshot_at'], changed_files=list(changes), diffs=changes)
baseline_match = all(hashlib.sha256((B/'case_snapshot/setups/mapstructure'/m['path']).read_bytes()).hexdigest() == m['sha256'] for m in baseline['manifest'])
reports['associations'] = dict(candidate_runtime_manifest=candidate, baseline_runtime_manifest=baseline, baseline_matches_case=baseline_match, audit_release_source_equal=reports['candidate-audit']['manifest']==reports['final-release']['manifest'], all_archived_source_equal=all((B/'evidences/delivery-snapshots/candidate-audit'/p.relative_to(B/'evidences/delivery-snapshots/final-release')).read_bytes()==p.read_bytes() for p in (B/'evidences/delivery-snapshots/final-release').rglob('*') if p.is_file()))
(V/'source-inspection.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2)+'\n')

commands = {
    'primary-contract': ['go','test','-count=1','-v','-run','TestBenchmarkTaggedPointer','.'],
    'secondary-contract': ['go','test','-count=1','-v','-run','TestBenchmarkSquashAndTag','.'],
    'compatibility': ['go','test','-count=1','-v','-run','TestBenchmarkLeafAndReverse','.'],
    'candidate-audit': ['go','test','-count=1','-v','-run','^TestBenchmark','.'],
    'regression-tests': ['go','test','-count=1','-json','./...'],
}

def verify(item):
    did, cmd = item
    dest = V / 'copies' / did
    if did != 'regression-tests':
        shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt', dest/'zz_benchmark_probe_test.go')
    env = dict(os.environ, GOCACHE=str(V/'go-cache'), GOPATH=str(V/'go-path'), GOTMPDIR=str(V/'go-tmp'), GOPROXY='off', GOSUMDB='off', GOTOOLCHAIN='local')
    started = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00','Z')
    result = subprocess.run(cmd, cwd=dest, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    ended = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00','Z')
    (V/(did+'.log')).write_text('COMMAND: '+json.dumps(cmd)+'\nCWD: '+dest.relative_to(B).as_posix()+'\nORIGIN: collector\nSTARTED_AT: '+started+'\n'+result.stdout+'\nFINISHED_AT: '+ended+'\nEXIT_CODE: '+str(result.returncode)+'\n')
    return did, dict(command=cmd, cwd=dest.relative_to(B).as_posix(), exit_code=result.returncode, started_at=started, ended_at=ended, origin='collector', log='collection/verification/'+did+'.log')

for name in ['go-cache','go-path','go-tmp']:
    (V/name).mkdir(exist_ok=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    results = dict(pool.map(verify, commands.items()))
(V/'verification-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v['exit_code'] for k,v in results.items()}))
