package toml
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
