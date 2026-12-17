package toml

import (
 "bytes"
 "math"
 "testing"
)

func TestCollectorFloat32MaxEncoderRoundtrip(t *testing.T) {
 for _, n := range []float32{math.MaxFloat32, -math.MaxFloat32} {
  var out bytes.Buffer
  if err := NewEncoder(&out).Encode(struct{ Value float32 }{n}); err != nil { t.Fatal(err) }
  var got struct{ Value float32 }
  _, err := Decode(out.String(), &got)
  if err != nil || math.Float32bits(got.Value) != math.Float32bits(n) {
   t.Errorf("NewEncoder(%g) = %q; Decode to float32 got %g; err=%v", n, out.String(), got.Value, err)
  }
 }
}
