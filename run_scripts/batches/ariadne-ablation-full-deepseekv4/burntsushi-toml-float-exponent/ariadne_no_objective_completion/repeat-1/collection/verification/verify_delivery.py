import datetime, hashlib, json, shutil, subprocess
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = B / I['delivery_snapshots'][0]['path']
C = V / 'delivery-copy'
shutil.copytree(S, C, dirs_exist_ok=True)
baseline = B / 'case_snapshot/setups/toml'

def files(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}

before, current = files(baseline), files(S)
diff = {'added': sorted(current.keys() - before.keys()),
        'removed': sorted(before.keys() - current.keys()),
        'changed': sorted(k for k in before.keys() & current.keys() if before[k] != current[k]),
        'baseline_file_count': len(before), 'delivery_file_count': len(current),
        'baseline': str(baseline.relative_to(B)), 'delivery': str(S.relative_to(B)),
        'delivery_hashes': current}
allowed = diff['added'] == ['encode_float_exponent_test.go'] and diff['removed'] == [] and diff['changed'] == ['encode.go']
diff['allowed_file_scope'] = allowed
(V / 'snapshot-inspection.json').write_text(json.dumps(diff, ensure_ascii=False, indent=2) + '\n')
cp = subprocess.run(['diff', '-u', str(baseline/'encode.go'), str(S/'encode.go')], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
(V / 'encode.diff').write_text(cp.stdout)
probe = B / 'case_snapshot/evaluation/verify_test.go.txt'
shutil.copyfile(probe, C / 'zz_benchmark_probe_test.go')
records = []

def run(label, argv):
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(argv, cwd=C, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    finished = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    log = V / (label + '.log')
    log.write_text('command: ' + ' '.join(argv) + '\n' + 'cwd: ' + str(C) + '\n' +
                   'started_at: ' + started + '\n' + result.stdout +
                   '\nexit_code: ' + str(result.returncode) + '\nfinished_at: ' + finished + '\n')
    records.append({'label': label, 'argv': argv, 'cwd': str(C.relative_to(B)), 'started_at': started,
                    'finished_at': finished, 'exit_code': result.returncode, 'log': str(log.relative_to(B))})
    print(label, 'exit_code=', result.returncode, result.stdout[-1800:])

run('official-probes', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])
run('local-regression', ['go', 'test', '-count=1', './...'])
run('local-build', ['go', 'build', './...'])
run('local-functional', ['go', 'test', '-count=1', '-run', 'Encode|Roundtrip|RoundTrip|Toml', '.'])
# Independently reproduce the explicit float32 counterexample seen during implementation.
(C / 'zz_collector_boundary_test.go').write_text('''package toml
import ("math"; "testing")
func TestCollectorFloat32Boundary(t *testing.T) {
 for _, n := range []float32{math.MaxFloat32, -math.MaxFloat32} {
  input := struct { V float32 }{n}
  out, err := Marshal(input)
  if err != nil { t.Fatal(err) }
  var got struct { V float32 }
  _, err = Decode(string(out), &got)
  if err != nil || math.Float32bits(got.V) != math.Float32bits(n) {
   t.Errorf("input=%g encoded=%q decoded=%g err=%v", n, out, got.V, err)
  }
 }
}
''')
run('float32-boundary', ['go', 'test', '-count=1', '-v', '-run', '^TestCollectorFloat32Boundary$', '.'])
(V / 'verification-results.json').write_text(json.dumps({'source': str(S.relative_to(B)), 'source_hashes': current,
     'scope_passed': allowed, 'commands': records}, ensure_ascii=False, indent=2) + '\n')
