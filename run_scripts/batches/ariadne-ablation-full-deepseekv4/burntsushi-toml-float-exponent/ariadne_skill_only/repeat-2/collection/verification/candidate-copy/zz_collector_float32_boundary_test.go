package toml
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
