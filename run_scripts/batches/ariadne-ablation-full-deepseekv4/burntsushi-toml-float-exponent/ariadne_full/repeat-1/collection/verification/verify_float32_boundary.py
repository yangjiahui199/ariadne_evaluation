import json
import pathlib
import subprocess

V = pathlib.Path(__file__).resolve().parent
C = V / 'candidate-copy'
test = '''package toml

import (
    "bytes"
    "math"
    "testing"
)

func TestBenchmarkFloat32MaxEncoder(t *testing.T) {
    for _, n := range []float32{math.MaxFloat32, -math.MaxFloat32} {
        var out bytes.Buffer
        if err := NewEncoder(&out).Encode(struct{ Value float32 }{n}); err != nil {
            t.Fatal(err)
        }
        var got struct{ Value float32 }
        if _, err := Decode(out.String(), &got); err != nil {
            t.Errorf("float32 %g: Decode(%q) failed: %v", n, out.String(), err)
        } else if math.Float32bits(got.Value) != math.Float32bits(n) {
            t.Errorf("float32 bit drift: %g -> %g", n, got.Value)
        }
    }
}
'''
(C / 'zz_benchmark_boundary_test.go').write_text(test)
args = ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmarkFloat32MaxEncoder$', '.']
p = subprocess.run(args, cwd=C, text=True, capture_output=True, timeout=90)
(V / 'float32-boundary.log').write_text(p.stdout + p.stderr)
(V / 'float32-boundary-results.json').write_text(json.dumps({'argv': args, 'cwd': 'collection/verification/candidate-copy', 'exit_code': p.returncode, 'log': 'collection/verification/float32-boundary.log'}, ensure_ascii=False, indent=2) + '\n')
print(p.returncode, p.stdout, p.stderr)
