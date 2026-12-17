import json, hashlib, shutil, subprocess, datetime, pathlib
V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
SRC = B / 'evidences/delivery-snapshots/burntsushi-toml-float-exponent'
DST = V / 'candidate-copy'
if DST.exists():
    raise SystemExit('candidate-copy already exists; refusing to overwrite')
shutil.copytree(SRC, DST)
review = json.loads((B/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_manifest.json').read_text())
baseline = json.loads((B/'evidences/dev-flow/worktree/baseline.json').read_text())
manifest = {e['path']:e['sha256'] for e in review['manifest']}
actual = {str(p.relative_to(SRC)):hashlib.sha256(p.read_bytes()).hexdigest() for p in SRC.rglob('*') if p.is_file()}
bm = {e['path']:e['sha256'] for e in baseline['manifest']}
report = {
    'source_snapshot':json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot'],
    'review_snapshot':review['snapshot_id'],
    'review_manifest_entries':len(manifest),
    'candidate_files':len(actual),
    'missing_from_candidate':sorted(set(manifest)-set(actual)),
    'different_from_review':sorted(p for p in set(manifest)&set(actual) if manifest[p]!=actual[p]),
    'extra_candidate_files':sorted(set(actual)-set(manifest)),
    'baseline_comparison':{
        'added':sorted(set(manifest)-set(bm)),
        'removed':sorted(set(bm)-set(manifest)),
        'changed':sorted(p for p in set(manifest)&set(bm) if manifest[p]!=bm[p])
    }
}
(V/'snapshot-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
records=[]
def run(args,name):
    start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    with (V/(name+'.log')).open('w') as f:
        f.write('command: '+repr(args)+'\ncwd: '+str(DST)+'\n'); f.flush()
        result=subprocess.run(args,cwd=DST,stdout=f,stderr=subprocess.STDOUT)
        f.write('\nexit_code: '+str(result.returncode)+'\n')
    end=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    records.append({'name':name,'argv':args,'cwd':str(DST.relative_to(B)),'started_at':start,'finished_at':end,'exit_code':result.returncode,'log':str((V/(name+'.log')).relative_to(B))})
    (V/'verification-commands.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
    print(name,'exit',result.returncode,flush=True)
run(['go','test','-count=1','./...'],'local-unit')
run(['go','build','./...'],'local-build')
run(['go','test','-count=1','-run','Encode|Roundtrip|RoundTrip|Toml','.'],'local-functional')
shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',DST/'zz_benchmark_probe_test.go')
run(['go','test','-count=1','-v','-run','^TestBenchmark','.'],'benchmark-probe')
boundary='''package toml
import ("bytes"; "math"; "testing")
func TestCollectorFloat32Boundary(t *testing.T) {
 for _, n := range []float32{math.MaxFloat32, -math.MaxFloat32} {
  var out bytes.Buffer
  if err := NewEncoder(&out).Encode(struct{Value float32}{n}); err != nil { t.Fatal(err) }
  var got struct{Value float32}
  if _, err := Decode(out.String(), &got); err != nil || math.Float32bits(got.Value)!=math.Float32bits(n) { t.Errorf("input=%g encoded=%q decoded=%g error=%v", n, out.String(), got.Value, err) }
 }
}
'''
(DST/'zz_collector_boundary_test.go').write_text(boundary)
run(['go','test','-count=1','-v','-run','^TestCollectorFloat32Boundary','.'],'float32-boundary')
