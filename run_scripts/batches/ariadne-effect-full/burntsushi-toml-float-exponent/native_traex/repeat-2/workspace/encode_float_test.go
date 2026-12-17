package toml

import (
	"bytes"
	"math"
	"testing"
)

// TestEncodeFloatExponent checks that very large and very small finite floats
// are encoded with a legal, compact exponent notation.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		val  any
		want string
	}{
		{struct{ F float64 }{1e21}, "F = 1e+21"},
		{struct{ F float64 }{-1e21}, "F = -1e+21"},
		{struct{ F float64 }{1e-30}, "F = 1e-30"},
		{struct{ F float64 }{-2.5e-5}, "F = -2.5e-05"},
		{struct{ F float64 }{1.234567890123456e100}, "F = 1.234567890123456e+100"},
		{struct{ F float32 }{1e20}, "F = 1e+20"},
		{struct{ F float32 }{-1e20}, "F = -1e+20"},
		{struct{ F float32 }{1e-30}, "F = 1e-30"},
		{struct{ F float32 }{1.2345e20}, "F = 1.2345e+20"},
	}
	for _, tt := range tests {
		encodeExpected(t, "float exponent", tt.val, tt.want, nil)
	}
}

// TestEncodeFloatNoDecimalOnExponent checks that exponent notation does not get
// a spurious ".0" appended, while ordinary integer-valued floats are still
// emitted as TOML floats (with ".0") rather than integers.
func TestEncodeFloatNoDecimalOnExponent(t *testing.T) {
	tests := []struct {
		val  any
		want string
	}{
		{struct{ F float64 }{1e21}, "F = 1e+21"},
		{struct{ F float32 }{1e20}, "F = 1e+20"},
		{struct{ F float64 }{1.0}, "F = 1.0"},
		{struct{ F float64 }{-3.0}, "F = -3.0"},
		{struct{ F float32 }{2.0}, "F = 2.0"},
		{struct{ F float64 }{1.5}, "F = 1.5"},
		{struct{ F float64 }{0.0001}, "F = 0.0001"},
	}
	for _, tt := range tests {
		encodeExpected(t, "float decimal handling", tt.val, tt.want, nil)
	}
}

// TestEncodeFloatRoundTrip checks that encoding followed by decoding returns
// the original float32/float64 value, including boundary values.
func TestEncodeFloatRoundTrip(t *testing.T) {
	f64 := []float64{
		0, -0.0, 1.0, -1.0, 1.5, -2.5, 3.145,
		1e21, -1e21, 1.234567890123456e100, -1.234567890123456e100,
		1e-30, -2.5e-5, 1e-300, -1e-300,
		math.MaxFloat64, -math.MaxFloat64, math.SmallestNonzeroFloat64,
		123456789.123456789, -123456789.123456789,
	}
	f32 := []float32{
		0, -0.0, 1.0, -1.0, 1.5, -2.5,
		1e20, -1e20, 1.2345e20, -1.2345e20,
		1e-30, -2.5e-5, 1e-40, -1e-40,
		math.MaxFloat32, -math.MaxFloat32,
		math.SmallestNonzeroFloat32,
	}

	for _, v := range f64 {
		b, err := Marshal(struct{ F float64 }{v})
		if err != nil {
			t.Fatalf("Marshal(%v): %v", v, err)
		}
		var out struct{ F float64 }
		if _, err := Decode(string(b), &out); err != nil {
			t.Fatalf("Decode(%q): %v", b, err)
		}
		if out.F != v {
			t.Errorf("float64 round-trip: %v -> %q -> %v", v, b, out.F)
		}
	}

	for _, v := range f32 {
		b, err := Marshal(struct{ F float32 }{v})
		if err != nil {
			t.Fatalf("Marshal(%v): %v", v, err)
		}
		var out struct{ F float32 }
		if _, err := Decode(string(b), &out); err != nil {
			t.Fatalf("Decode(%q): %v", b, err)
		}
		if out.F != v {
			t.Errorf("float32 round-trip: %v -> %q -> %v", v, b, out.F)
		}
	}
}

// TestEncodeFloatReencodeExponent checks that a large value read with exponent
// notation is re-encoded in the same legal exponent form, rather than as a long
// fixed-point decimal.
func TestEncodeFloatReencodeExponent(t *testing.T) {
	src := "F = 1e+21\n"
	var in struct{ F float64 }
	if _, err := Decode(src, &in); err != nil {
		t.Fatalf("Decode(%q): %v", src, err)
	}

	// Marshal (public entry point).
	b, err := Marshal(in)
	if err != nil {
		t.Fatalf("Marshal: %v", err)
	}
	if string(b) != src {
		t.Errorf("Marshal: have %q, want %q", b, src)
	}

	// Encoder (public entry point).
	var buf bytes.Buffer
	if err := NewEncoder(&buf).Encode(in); err != nil {
		t.Fatalf("Encode: %v", err)
	}
	if buf.String() != src {
		t.Errorf("Encode: have %q, want %q", buf.String(), src)
	}
}
