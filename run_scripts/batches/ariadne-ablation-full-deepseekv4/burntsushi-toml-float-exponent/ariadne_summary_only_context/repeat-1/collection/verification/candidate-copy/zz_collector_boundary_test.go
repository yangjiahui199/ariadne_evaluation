package toml
import ("bytes"; "math"; "testing")
func TestCollectorFloat32Boundary(t *testing.T) {
 for _, n := range []float32{math.MaxFloat32, -math.MaxFloat32} {
  var out bytes.Buffer
  if err := NewEncoder(&out).Encode(struct{Value float32}{n}); err != nil { t.Fatal(err) }
  var got struct{Value float32}
  if _, err := Decode(out.String(), &got); err != nil || math.Float32bits(got.Value)!=math.Float32bits(n) { t.Errorf("input=%g encoded=%q decoded=%g error=%v", n, out.String(), got.Value, err) }
 }
}
