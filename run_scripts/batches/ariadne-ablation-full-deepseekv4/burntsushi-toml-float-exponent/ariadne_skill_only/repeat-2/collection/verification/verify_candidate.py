import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

V = Path(__file__).resolve().parent
R = V.parent.parent
entry = json.loads((R / 'collection/collect-input.json').read_text())
src = R / entry['delivery_snapshots'][0]['path']
baseline = R / 'case_snapshot/setups/toml'
copy = V / 'candidate-copy'
shutil.copytree(src, copy)
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
original = {str(p.relative_to(src)): digest(p) for p in src.rglob('*') if p.is_file()}
base = {str(p.relative_to(baseline)): digest(p) for p in baseline.rglob('*') if p.is_file()}
changes = [{'path': n, 'change': 'added' if n not in base else 'deleted' if n not in original else 'modified',
            'baseline_sha256': base.get(n), 'candidate_sha256': original.get(n)}
           for n in sorted(set(original) | set(base)) if original.get(n) != base.get(n)]
diff = ''.join(difflib.unified_diff((baseline/'encode.go').read_text().splitlines(True),
                                 (src/'encode.go').read_text().splitlines(True),
                                 fromfile='baseline/encode.go', tofile='candidate/encode.go'))
(V/'scope.diff').write_text(diff)
report = {'source_archive': str(src.relative_to(R)), 'snapshot_record': entry['delivery_snapshots'][0],
          'baseline_source': 'case_snapshot/setups/toml', 'baseline_files': len(base),
          'candidate_files': len(original), 'changes': changes, 'candidate_files_sha256': original,
          'scope_passed': len(changes) == 2 and {x['path'] for x in changes} == {'encode.go', 'encode_float_test.go'},
          'original_read_only': True}
(V/'scope-inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
env = os.environ.copy()
env.update(GOCACHE=str(V/'go-cache'), GOPATH=str(V/'go-path'), GOTOOLCHAIN='local')
results = []
def run(name, command):
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    p = subprocess.run(command, cwd=copy, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    ended = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    (V/(name+'.log')).write_text(p.stdout)
    result = {'name': name, 'argv': command, 'cwd': str(copy.relative_to(R)), 'origin': 'collector',
              'started_at': started, 'finished_at': ended, 'exit_code': p.returncode, 'log': 'collection/verification/'+name+'.log'}
    results.append(result)
    (V/'independent-verification.json').write_text(json.dumps({'commands': results}, indent=2)+'\n')
    print(name, 'exit_code='+str(p.returncode), flush=True)
run('local-unit', ['go','test','-count=1','./...'])
run('local-build', ['go','build','./...'])
run('local-functional', ['go','test','-count=1','-run','Encode|Roundtrip|RoundTrip|Toml','.'])
shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt', copy/'zz_benchmark_probe_test.go')
run('benchmark-probe', ['go','test','-count=1','-v','-run','^TestBenchmark','.'])
# Reproduce the explicit finite float32 counterexample already observed during this run.
(copy/'zz_collector_float32_boundary_test.go').write_text('''package toml
import ("bytes"; "math"; "testing")
func TestCollectorFloat32MaximumRoundtrip(t *testing.T) {
  n := float32(math.MaxFloat32)
  var b bytes.Buffer
  if err := NewEncoder(&b).Encode(struct{ V float32 }{n}); err != nil { t.Fatal(err) }
  var got struct{ V float32 }
  _, err := Decode(b.String(), &got)
  if err != nil || math.Float32bits(got.V) != math.Float32bits(n) {
    t.Fatalf("encoded=%q decoded=%g want=%g error=%v", b.String(), got.V, n, err)
  }
}
''')
run('float32-boundary', ['go','test','-count=1','-v','-run','^TestCollectorFloat32MaximumRoundtrip$','.'])
after = {str(p.relative_to(src)): digest(p) for p in src.rglob('*') if p.is_file()}
assert original == after
print('original archive unchanged', flush=True)
