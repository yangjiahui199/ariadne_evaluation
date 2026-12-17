import concurrent.futures
import datetime
import difflib
import hashlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import tarfile

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
ENTRY = json.loads((B / 'collection/collect-input.json').read_text())
UTC = datetime.timezone.utc
def now():
    return datetime.datetime.now(UTC).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

baseline = V / 'baseline'
baseline.mkdir(exist_ok=True)
commit = '68f36c63123d18d30efa31641da016fe661eb8ff'
archive = subprocess.run(['git', '-C', str(B/'workspace'), 'archive', '--format=tar', commit], capture_output=True, check=True)
with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tf:
    for member in tf.getmembers():
        if member.isfile() and '/' not in member.name:
            (baseline/member.name).write_bytes(tf.extractfile(member).read())

snapshots = {}
previous = baseline
for s in ENTRY['delivery_snapshots']:
    did = s['delivery_id']
    original = B / s['path']
    destination = V / 'copies' / did
    shutil.copytree(original, destination, dirs_exist_ok=True)
    names = sorted(p.name for p in original.iterdir() if p.is_file())
    manifest = [{'path': n, 'sha256': hashlib.sha256((original/n).read_bytes()).hexdigest()} for n in names]
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    changes = []
    prior_changes = []
    for n in names:
        new = (original/n).read_text()
        old = (baseline/n).read_text() if (baseline/n).exists() else ''
        prior = (previous/n).read_text() if (previous/n).exists() else ''
        if new != old:
            changes.append(n)
        if new != prior:
            prior_changes.append(n)
        (V / (did+'-'+n+'.diff')).write_text(''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), fromfile='baseline/'+n, tofile=did+'/'+n)))
    snapshots[did] = {'original_path': s['path'], 'source_snapshot': 'collector-source-sha256:'+digest, 'manifest': manifest, 'changed_from_baseline': changes, 'changed_from_previous': prior_changes, 'all_original_tests_retained': (original/'mapstructure_test.go').read_text().replace('\n\t"time"','').replace((original/'mapstructure_test.go').read_text()[(original/'mapstructure_test.go').read_text().find('func TestDecode_TaggedStructPointer_FromStructToMap('):(original/'mapstructure_test.go').read_text().find('func TestDecode_mapToStruct(')], '') == (baseline/'mapstructure_test.go').read_text()}
    previous = original

audit = B / 'evidences/delivery-snapshots/candidate-audit'
final = B / 'evidences/delivery-snapshots/final-release'
scope = [m['path'] for m in snapshots['candidate-audit']['manifest']]
identity = {'scope': scope, 'audit_final_byte_identical': all((audit/n).read_bytes()==(final/n).read_bytes() for n in scope), 'audit_archived_workspace_byte_identical': all((audit/n).read_bytes()==(B/'workspace'/n).read_bytes() for n in scope), 'baseline_git_commit': commit, 'baseline_files': sorted(p.name for p in baseline.iterdir())}
(V/'snapshot-inspection.json').write_text(json.dumps({'snapshots': snapshots, 'identity': identity}, ensure_ascii=False, indent=2)+'\n')

env = os.environ.copy()
env.update({'GOCACHE': str(V/'go-cache'), 'GOPATH': str(V/'go-path'), 'GOTMPDIR': str(V/'go-tmp'), 'GOENV': 'off', 'GOTOOLCHAIN': 'local', 'GOPROXY': 'off', 'GOSUMDB': 'off'})
for k in ['GOCACHE','GOPATH','GOTMPDIR']:
    pathlib.Path(env[k]).mkdir(exist_ok=True)
cases = {'primary-contract': 'TestBenchmarkTaggedPointer', 'secondary-contract': 'TestBenchmarkSquashAndTag', 'compatibility': 'TestBenchmarkLeafAndReverse', 'regression-tests': '^TestDecode_TaggedStructPointer_FromStructToMap', 'candidate-audit': '^TestBenchmark'}
def verify(pair):
    did, pattern = pair
    cwd = V/'copies'/did
    if did != 'regression-tests':
        shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt', cwd/'zz_benchmark_probe_test.go')
    cmd = ['go','test','-count=1','-v','-run',pattern,'.']
    started = now()
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=60)
    ended = now()
    log = V/(did+'-probe.log')
    log.write_text('origin: collector\ncommand: '+json.dumps(cmd)+'\ncwd: '+str(cwd)+'\nstarted_at: '+started+'\nfinished_at: '+ended+'\nexit_code: '+str(result.returncode)+'\nstdout:\n'+result.stdout+'\nstderr:\n'+result.stderr)
    return {'delivery_id':did, 'command':cmd, 'started_at':started, 'finished_at':ended, 'exit_code':result.returncode, 'log_path':str(log.relative_to(B))}
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    results = list(pool.map(verify, cases.items()))
(V/'verification-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2)+'\n')
print(json.dumps({'tests': results, 'identity': identity, 'changes': {k: {'baseline':v['changed_from_baseline'], 'previous':v['changed_from_previous'], 'old_tests_retained':v['all_original_tests_retained']} for k,v in snapshots.items()}},ensure_ascii=False,indent=2))
