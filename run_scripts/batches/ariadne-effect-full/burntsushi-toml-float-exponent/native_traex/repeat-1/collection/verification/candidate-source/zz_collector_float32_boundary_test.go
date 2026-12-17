package toml

import (
	"bytes"
	"math"
	"testing"
)

func TestCollectorFloat32MaxRoundtrip(t *testing.T) {
	want := struct{ Value float32 }{math.MaxFloat32}
	var encoded bytes.Buffer
	if err := NewEncoder(&encoded).Encode(want); err != nil {
		t.Fatal(err)
	}
	var got struct{ Value float32 }
	if _, err := Decode(encoded.String(), &got); err != nil {
		t.Fatalf("Encoder output %q cannot decode into original float32: %v", encoded.String(), err)
	}
	if math.Float32bits(got.Value) != math.Float32bits(want.Value) {
		t.Fatalf("float32 precision drift: got %g, want %g", got.Value, want.Value)
	}
}
