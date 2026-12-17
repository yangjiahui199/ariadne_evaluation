package toml
import("bytes";"math";"testing")
func TestCollectorFloat32MaxEncoderRoundtrip(t *testing.T) {
 for _, n := range []float32{math.MaxFloat32, -math.MaxFloat32} {
  var buf bytes.Buffer
  if err := NewEncoder(&buf).Encode(struct{F float32}{n}); err != nil {t.Fatal(err)}
  var got struct{F float32}
  _, err := Decode(buf.String(), &got)
  t.Logf("input_bits=%08x encoded=%q decoded_bits=%08x error=%v",math.Float32bits(n),buf.String(),math.Float32bits(got.F),err)
  if err != nil || math.Float32bits(got.F)!=math.Float32bits(n) {t.Errorf("float32 maximum finite value did not roundtrip")}
 }
}
