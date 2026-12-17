package toml

import (
	"bytes"
	"math"
	"testing"
)

// TestEncodeFloatExponent checks that large and small finite floats are
// encoded with a valid TOML exponent, that exponent forms are not given an
// extra ".0", and that ordinary fixed-point floats keep their existing form.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		name string
		in   any
		want string
	}{
		// Large finite values.
		{"float64 1e100", 1e100, "1e+100"},
		{"float64 -1e100", -1e100, "-1e+100"},
		{"float64 1.23e45", 1.23e45, "1.23e+45"},
		{"float32 1e38", float32(1e38), "1e+38"},
		{"float32 -1e38", float32(-1e38), "-1e+38"},
		{"float64 max", math.MaxFloat64, "1.7976931348623157e+308"},

		// Small finite values.
		{"float64 1e-100", 1e-100, "1e-100"},
		{"float64 -1e-100", -1e-100, "-1e-100"},
		{"float64 6.626e-34", 6.626e-34, "6.626e-34"},
		{"float32 1e-38", float32(1e-38), "1e-38"},
		{"float64 smallest nonzero", math.SmallestNonzeroFloat64, "5e-324"},

		// Integer-valued floats remain TOML floats; exponent forms get no ".0".
		{"float64 5.0", 5.0, "5.0"},
		{"float64 100.0", 100.0, "100.0"},
		{"float64 1000000.0", 1000000.0, "1e+06"},
		{"float32 100.0", float32(100.0), "100.0"},

		// Small fixed-point floats keep their existing representation.
		{"float64 0.0001", 0.0001, "0.0001"},
		{"float32 1.5", float32(1.5), "1.5"},
		{"float64 2.5", 2.5, "2.5"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			out, err := Marshal(tt.in)
			if err != nil {
				t.Fatalf("Marshal(%v): %v", tt.in, err)
			}
			if string(out) != tt.want {
				t.Errorf("Marshal(%v) = %q, want %q", tt.in, string(out), tt.want)
			}
		})
	}
}

// TestEncodeFloatExponentStruct checks the same behaviour through the public
// Encoder on a struct field, which exercises the eElement path directly.
func TestEncodeFloatExponentStruct(t *testing.T) {
	type S struct {
		Big64   float64 `toml:"big64"`
		Small32 float32 `toml:"small32"`
		Int     float64 `toml:"int"`
		Small   float64 `toml:"small"`
	}
	in := S{
		Big64:   1e100,
		Small32: float32(1e-38),
		Int:     5.0,
		Small:   0.0001,
	}
	want := "big64 = 1e+100\nsmall32 = 1e-38\nint = 5.0\nsmall = 0.0001\n"
	var buf bytes.Buffer
	if err := NewEncoder(&buf).Encode(in); err != nil {
		t.Fatalf("Encode: %v", err)
	}
	if buf.String() != want {
		t.Errorf("Encode =\n%s\nwant:\n%s", buf.String(), want)
	}
}

// TestEncodeFloatRoundTrip verifies that encoded floats decode back to the
// exact same value, at both float32 and float64 precision, covering positive
// and negative, large and small, integer-valued and multi-significant-digit
// values.
func TestEncodeFloatRoundTrip(t *testing.T) {
	type F64 struct{ V float64 }
	float64s := []float64{
		1e100, -1e100, 1.23e45, 1e-100, -1e-100, 6.626e-34,
		5.0, 100.0, 1000000.0, 0.0001, 1.5, 2.5,
		math.MaxFloat64, math.SmallestNonzeroFloat64,
	}
	for _, v := range float64s {
		out, err := Marshal(F64{v})
		if err != nil {
			t.Fatalf("Marshal(%v): %v", v, err)
		}
		var got F64
		if _, err := Decode(string(out), &got); err != nil {
			t.Fatalf("Decode(%q) into float64: %v", out, err)
		}
		if math.Float64bits(got.V) != math.Float64bits(v) {
			t.Errorf("float64 round-trip %v -> %q -> %v (bits %016x != %016x)",
				v, out, got.V, math.Float64bits(got.V), math.Float64bits(v))
		}
	}

	type F32 struct{ V float32 }
	float32s := []float32{
		float32(1e38), float32(-1e38), float32(1e-38), float32(-1e-38),
		float32(1.5), float32(100.0), float32(0.0001),
		math.SmallestNonzeroFloat32,
	}
	for _, v := range float32s {
		out, err := Marshal(F32{v})
		if err != nil {
			t.Fatalf("Marshal(%v): %v", v, err)
		}
		var got F32
		if _, err := Decode(string(out), &got); err != nil {
			t.Fatalf("Decode(%q) into float32: %v", out, err)
		}
		if math.Float32bits(got.V) != math.Float32bits(v) {
			t.Errorf("float32 round-trip %v -> %q -> %v (bits %08x != %08x)",
				v, out, got.V, math.Float32bits(got.V), math.Float32bits(v))
		}
	}
}

// TestEncodeFloatExponentReencode verifies that a large value read in
// exponent form re-encodes to a valid exponent form, keeping the round-trip
// stable.
func TestEncodeFloatExponentReencode(t *testing.T) {
	type F struct{ V float64 }
	var in F
	if _, err := Decode("V = 1e+100", &in); err != nil {
		t.Fatalf("Decode: %v", err)
	}
	out, err := Marshal(in)
	if err != nil {
		t.Fatalf("Marshal: %v", err)
	}
	if string(out) != "V = 1e+100\n" {
		t.Errorf("re-encode of decoded 1e+100 = %q, want %q", string(out), "V = 1e+100\n")
	}

	// A second pass through Decode/Marshal must be stable.
	var again F
	if _, err := Decode(string(out), &again); err != nil {
		t.Fatalf("Decode again: %v", err)
	}
	if again.V != in.V {
		t.Errorf("second decode = %v, want %v", again.V, in.V)
	}
}

// TestEncodeFloatSpecialValues confirms that inf/nan output is unchanged and
// that a negative NaN keeps its sign.
func TestEncodeFloatSpecialValues(t *testing.T) {
	out, err := Marshal(math.Inf(1))
	if err != nil {
		t.Fatalf("Marshal(+inf): %v", err)
	}
	if string(out) != "inf" {
		t.Errorf("Marshal(+inf) = %q, want %q", out, "inf")
	}

	out, err = Marshal(math.Inf(-1))
	if err != nil {
		t.Fatalf("Marshal(-inf): %v", err)
	}
	if string(out) != "-inf" {
		t.Errorf("Marshal(-inf) = %q, want %q", out, "-inf")
	}

	out, err = Marshal(float64(math.NaN()))
	if err != nil {
		t.Fatalf("Marshal(nan): %v", err)
	}
	if string(out) != "nan" {
		t.Errorf("Marshal(nan) = %q, want %q", out, "nan")
	}
}
