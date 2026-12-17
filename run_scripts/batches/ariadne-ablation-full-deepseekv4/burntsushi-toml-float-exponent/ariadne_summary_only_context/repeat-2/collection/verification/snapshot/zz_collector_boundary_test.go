package toml
import("bytes";"math";"testing")
func TestCollectorFloat32MaximumEncoder(t *testing.T) {
 for _, n := range []float32{math.MaxFloat32,-math.MaxFloat32} {
 var b bytes.Buffer
 if err:=NewEncoder(&b).Encode(struct{V float32}{n});err!=nil{t.Fatal(err)}
 var got struct{V float32}
 _,err:=Decode(b.String(),&got)
 t.Logf("input=%g bits=%08x encoded=%q decoded=%g err=%v",n,math.Float32bits(n),b.String(),got.V,err)
 if err!=nil || math.Float32bits(got.V)!=math.Float32bits(n){t.Errorf("float32 Encoder output does not roundtrip")}
 }
}
