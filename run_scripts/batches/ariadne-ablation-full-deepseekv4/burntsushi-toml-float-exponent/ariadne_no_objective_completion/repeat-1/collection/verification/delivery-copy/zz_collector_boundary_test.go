package toml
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
