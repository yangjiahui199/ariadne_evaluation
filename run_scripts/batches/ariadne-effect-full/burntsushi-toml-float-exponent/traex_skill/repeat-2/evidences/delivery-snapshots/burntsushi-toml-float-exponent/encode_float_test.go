package toml

import (
	"math"
	"testing"
)

// TestEncodeFloatExponent checks that very large and very small finite floats
// are encoded using legal TOML exponent notation, that the exponent form is not
// given a trailing ".0", and that integer-valued and small floats keep their
// float (rather than integer) representation.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		label string
		val   any
		want  string
	}{
		// Large/small finite floats use exponent notation.
		{"float64 large positive", 1e30, "1e+30"},
		{"float64 large negative", -1e30, "-1e+30"},
		{"float64 multi-digit significand", 1234567890123456789.0, "1.2345678901234568e+18"},
		{"float64 exponent with fraction", 1.5e10, "1.5e+10"},
		{"float64 small", 1e-7, "1e-07"},
		{"float64 scientific fraction", 6.626e-34, "6.626e-34"},
		{"float64 avogadro", 6.02e23, "6.02e+23"},
		{"float32 large positive", float32(1e30), "1e+30"},
		{"float32 multi-digit significand", float32(123456789), "1.2345679e+08"},
		{"float32 large", float32(6.02e23), "6.02e+23"},
		{"float32 negative exponent fraction", float32(-3.25e10), "-3.25e+10"},
		{"float32 small", float32(1e-7), "1e-07"},

		// Integer-valued floats stay TOML floats.
		{"float64 integer-valued", 1.0, "1.0"},
		{"float64 larger integer-valued", 100.0, "100.0"},
		{"float32 integer-valued", float32(2), "2.0"},

		// Small floats keep their existing fixed-point representation.
		{"float64 fixed fraction", 3.14, "3.14"},
		{"float32 fixed fraction", float32(1.5), "1.5"},
		{"float64 fixed small fraction", 0.0001, "0.0001"},
	}

	for _, tt := range tests {
		encodeExpected(t, tt.label, tt.val, tt.want, nil)
	}
}

// TestEncodeFloatRoundTripPrecision checks that encoding and then decoding
// returns the original float32 and float64 values with their exact precision.
func TestEncodeFloatRoundTripPrecision(t *testing.T) {
	f32s := []float32{
		0, 1.5, -2.25, 3.14, 0.1, 0.3,
		1e30, -1e30, 1e38, 6.02e23, 123456792, 1e-7, 1e-30,
		math.SmallestNonzeroFloat32,
	}
	for _, v := range f32s {
		b, err := Marshal(struct{ F float32 }{v})
		if err != nil {
			t.Fatalf("Marshal float32 %v: %v", v, err)
		}
		var out struct{ F float32 }
		if _, err := Decode(string(b), &out); err != nil {
			t.Fatalf("Decode %q: %v", string(b), err)
		}
		if math.Float32bits(out.F) != math.Float32bits(v) {
			t.Errorf("float32 roundtrip: %v -> %q -> %v (bits %08x != %08x)",
				v, string(b), out.F, math.Float32bits(out.F), math.Float32bits(v))
		}
	}

	f64s := []float64{
		0, 1.5, -2.25, 3.141592653589793, 0.1,
		1e30, -1e30, 6.02e23, 1234567890123456789.0, 1e-7, 1e-300,
		9007199254740993.0, math.MaxFloat64, math.SmallestNonzeroFloat64,
	}
	for _, v := range f64s {
		b, err := Marshal(struct{ F float64 }{v})
		if err != nil {
			t.Fatalf("Marshal float64 %v: %v", v, err)
		}
		var out struct{ F float64 }
		if _, err := Decode(string(b), &out); err != nil {
			t.Fatalf("Decode %q: %v", string(b), err)
		}
		if math.Float64bits(out.F) != math.Float64bits(v) {
			t.Errorf("float64 roundtrip: %v -> %q -> %v (bits %016x != %016x)",
				v, string(b), out.F, math.Float64bits(out.F), math.Float64bits(v))
		}
	}
}

// TestEncodeFloatExponentReencode checks that large values read from exponent
// form are re-encoded preserving a legal exponent form.
func TestEncodeFloatExponentReencode(t *testing.T) {
	const in = "x = 1e30\ny = 6.02e23\nz = 1e-7\n"

	var v map[string]float64
	if _, err := Decode(in, &v); err != nil {
		t.Fatalf("Decode: %v", err)
	}

	b, err := Marshal(v)
	if err != nil {
		t.Fatalf("Marshal: %v", err)
	}
	const want = "x = 1e+30\ny = 6.02e+23\nz = 1e-07\n"
	if string(b) != want {
		t.Errorf("re-encoded exponent values:\nhave:\n%s\nwant:\n%s", string(b), want)
	}
}
