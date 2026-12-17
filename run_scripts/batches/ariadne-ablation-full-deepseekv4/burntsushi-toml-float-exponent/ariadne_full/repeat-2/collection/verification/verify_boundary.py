from investigate import B,V,I
import shutil,subprocess,json,datetime
p=V/'boundary-copy'
shutil.copytree(B/I['delivery_snapshots'][0]['path'],p,dirs_exist_ok=True)
(p/'zz_benchmark_boundary_test.go').write_text('''package toml
import ("bytes"; "math"; "testing")
func TestBenchmarkFloat32MaxBoundary(t *testing.T) {
    for _, n := range []float32{math.MaxFloat32, -math.MaxFloat32} {
        var encoded bytes.Buffer
        if err := NewEncoder(&encoded).Encode(struct{ Value float32 }{n}); err != nil { t.Fatal(err) }
        var decoded struct{ Value float32 }
        _, err := Decode(encoded.String(), &decoded)
        if err != nil || math.Float32bits(decoded.Value) != math.Float32bits(n) {
            t.Errorf("Encoder float32 %g encoded %q; Decode value %g error %v; expected original bits %08x", n, encoded.String(), decoded.Value, err, math.Float32bits(n))
        }
    }
}
''')
argv=['go','test','-count=1','-v','-run','^TestBenchmarkFloat32MaxBoundary$','.']
start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
r=subprocess.run(argv,cwd=p,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
(V/'boundary.log').write_text(r.stdout)
(V/'boundary-results.json').write_text(json.dumps({'argv':argv,'cwd':str(p.relative_to(B)),'started_at':start,'finished_at':datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z'),'exit_code':r.returncode,'log_path':'collection/verification/boundary.log'},indent=2)+'\n')
print(r.stdout);print('exit_code',r.returncode)
