package toml

import (
	"math"
	"strings"
	"testing"
)

// marshalFloatValue encodes a single float value under the key "v" and returns
// the TOML document. This exercises the same public Marshal path (and therefore
// eElement) used by all other float values.
func marshalFloatValue(t *testing.T, v any) string {
	t.Helper()
	b, err := Marshal(map[string]any{"v": v})
	if err != nil {
		t.Fatalf("Marshal(%v): %v", v, err)
	}
	return string(b)
}

// TestEncodeFloatExponent checks that very large and very small finite floats
// are emitted in a legal, compact exponent (scientific) form for both float32
// and float64, positive and negative values, and multi-digit significands, while
// ordinary values keep their previous representation.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		name string
		v    any
		want string
	}{
		{"float64 large positive", float64(1e300), "1e+300"},
		{"float64 large negative", float64(-1e300), "-1e+300"},
		{"float64 small positive", float64(1e-300), "1e-300"},
		{"float64 small negative", float64(-1e-300), "-1e-300"},
		{"float64 many significant digits", float64(1.2345678901234567e300), "1.2345678901234567e+300"},
		{"float64 small many significant digits", float64(-1.5e-300), "-1.5e-300"},
		{"float32 max", float32(math.MaxFloat32), "3.4028235e+38"},
		{"float32 min subnormal", float32(math.SmallestNonzeroFloat32), "1e-45"},

		// Integer-valued floats must stay TOML floats, not bare integers.
		{"float64 integer one", float64(1), "1.0"},
		{"float32 integer three", float32(3), "3.0"},
		{"float64 negative integer", float64(-42), "-42.0"},

		// Ordinary small floats keep their decimal representation.
		{"float64 fraction", float64(1.5), "1.5"},
		{"float64 half", float64(0.5), "0.5"},
		{"float64 negative half", float64(-0.5), "-0.5"},
		{"float32 fraction", float32(-2.7182817), "-2.7182817"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got := marshalFloatValue(t, tt.v)
			if want := "v = " + tt.want + "\n"; got != want {
				t.Errorf("Marshal(%v)\nhave: %q\nwant: %q", tt.v, got, want)
			}
		})
	}
}

// TestEncodeFloatExponentNoExtraDot checks that exponent-form output is never
// followed by an extra ".0" (e.g. "1e+300.0"), which would be invalid TOML.
func TestEncodeFloatExponentNoExtraDot(t *testing.T) {
	vals := []any{
		float64(1e300), float64(-1e300), float64(1e-300), float64(1.2345678901234567e300),
		float32(math.MaxFloat32), float32(math.SmallestNonzeroFloat32),
	}
	for _, v := range vals {
		got := marshalFloatValue(t, v)
		if strings.Contains(got, ".0") {
			t.Errorf("Marshal(%v) = %q contains a spurious \".0\" in exponent form", v, got)
		}
		if !strings.ContainsAny(got, "eE") {
			t.Errorf("Marshal(%v) = %q does not use exponent notation", v, got)
		}
	}
}

// TestEncodeFloatRoundtrip verifies that a decoded round-trip restores the
// original float64 and float32 bit patterns, including large, small, negative
// and multi-digit-significand values.
func TestEncodeFloatRoundtrip(t *testing.T) {
	f64s := []float64{
		1e300, -1e300, 1e-300, -1e-300, 1.2345678901234567e300,
		math.MaxFloat64, math.SmallestNonzeroFloat64, 9007199254740991,
		3.141592653589793, -0.0,
	}
	for _, v := range f64s {
		out := marshalFloatValue(t, v)
		var got struct{ V float64 }
		if _, err := Decode(out, &got); err != nil {
			t.Fatalf("Decode(%q) after Marshal(%v): %v", out, v, err)
		}
		if math.Float64bits(got.V) != math.Float64bits(v) {
			t.Errorf("float64 roundtrip: Marshal(%v) = %q decoded to %v", v, out, got.V)
		}
	}

	f32s := []float32{
		math.MaxFloat32, math.SmallestNonzeroFloat32, -2.7182817,
		3.4028235e38, 1e-20, 1e20, 3.0,
	}
	for _, v := range f32s {
		out := marshalFloatValue(t, v)
		// TOML floats decode to float64; a float32 round-trip is "exactly the
		// original float32" once the decoded value is converted back to
		// float32. This also avoids the decoder's strict float32 range check
		// on the shortest representation of values near MaxFloat32.
		var got struct{ V float64 }
		if _, err := Decode(out, &got); err != nil {
			t.Fatalf("Decode(%q) after Marshal(%v): %v", out, v, err)
		}
		if math.Float32bits(float32(got.V)) != math.Float32bits(v) {
			t.Errorf("float32 roundtrip: Marshal(%v) = %q decoded to %v", v, out, got.V)
		}
	}
}

// TestEncodeFloatExponentReEncode checks that a large value read in exponent
// form is still re-encoded in a legal exponent form, not degraded to a long
// fixed-point decimal.
func TestEncodeFloatExponentReEncode(t *testing.T) {
	var in struct{ X float64 }
	if _, err := Decode("x = 1e300\n", &in); err != nil {
		t.Fatalf("Decode: %v", err)
	}
	if in.X != 1e300 {
		t.Fatalf("decoded value = %v, want 1e300", in.X)
	}

	b, err := Marshal(map[string]any{"x": in.X})
	if err != nil {
		t.Fatalf("Marshal: %v", err)
	}
	out := string(b)
	if !strings.ContainsAny(out, "eE") {
		t.Errorf("re-encoded value %q does not use exponent notation", out)
	}
	if strings.Contains(out, ".0") {
		t.Errorf("re-encoded value %q contains a spurious \".0\"", out)
	}

	var back struct{ X float64 }
	if _, err := Decode(out, &back); err != nil {
		t.Fatalf("Decode(%q): %v", out, err)
	}
	if math.Float64bits(back.X) != math.Float64bits(in.X) {
		t.Errorf("re-encode roundtrip: got %v want %v", back.X, in.X)
	}
}

// TestEncodeFloatSpecialValues confirms that inf/nan semantics and ordinary
// small-float output are unchanged by the exponent-format change.
func TestEncodeFloatSpecialValues(t *testing.T) {
	tests := []struct {
		name string
		v    any
		want string
	}{
		{"float64 nan", float64(math.NaN()), "nan"},
		{"float64 positive inf", float64(math.Inf(1)), "inf"},
		{"float64 negative inf", float64(math.Inf(-1)), "-inf"},
		{"float32 nan", float32(math.NaN()), "nan"},
		{"float32 negative inf", float32(math.Inf(-1)), "-inf"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got := marshalFloatValue(t, tt.v)
			if want := "v = " + tt.want + "\n"; got != want {
				t.Errorf("Marshal(%v)\nhave: %q\nwant: %q", tt.v, got, want)
			}
		})
	}
}
