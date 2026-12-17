package toml

import (
	"math"
	"strconv"
	"strings"
	"testing"
)

// TestEncodeFloatExponent checks that very large and very small finite floats
// encode to a legal, compact TOML float using exponent notation, for both
// float32 and float64, positive and negative values, and values with multiple
// significant digits.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		name string
		in   any
		want string
	}{
		{"float64 1e22", float64(1e22), "1e+22"},
		{"float64 1e100", float64(1e100), "1e+100"},
		{"float64 1e-100", float64(1e-100), "1e-100"},
		{"float64 -1e22", float64(-1e22), "-1e+22"},
		{"float64 1.5e30", float64(1.5e30), "1.5e+30"},
		{"float64 multi-digit significand", 3.141592653589793e22, "3.141592653589793e+22"},
		{"float64 max", math.MaxFloat64, "1.7976931348623157e+308"},
		{"float64 smallest nonzero", math.SmallestNonzeroFloat64, "5e-324"},
		{"float32 1e22", float32(1e22), "1e+22"},
		{"float32 -1e22", float32(-1e22), "-1e+22"},
		{"float32 max", float32(math.MaxFloat32), "3.4028235e+38"},
		{"float32 smallest nonzero", float32(math.SmallestNonzeroFloat32), "1e-45"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			out, err := Marshal(tt.in)
			if err != nil {
				t.Fatalf("Marshal(%v): %v", tt.in, err)
			}
			got := string(out)
			if got != tt.want {
				t.Errorf("Marshal(%v) = %q; want %q", tt.in, got, tt.want)
			}
			if !strings.Contains(got, "e") {
				t.Errorf("Marshal(%v) = %q; expected exponent notation", tt.in, got)
			}
			if strings.Contains(got, ".0") {
				t.Errorf("Marshal(%v) = %q; exponent output must not carry a trailing .0", tt.in, got)
			}
			// The output must be a valid TOML float whose parsed value equals the
			// original at the same bit size.
			assertFloatValueEquals(t, tt.in, got)
		})
	}
}

// TestEncodeFloatNoDotZeroOnExponent pins the exact form for a value whose
// shortest representation is a plain exponent, and ensures no ".0" is appended.
func TestEncodeFloatNoDotZeroOnExponent(t *testing.T) {
	got, err := Marshal(float64(1e22))
	if err != nil {
		t.Fatal(err)
	}
	if string(got) != "1e+22" {
		t.Errorf("Marshal(1e22) = %q; want %q", got, "1e+22")
	}

	// The encoder path through Encoder must agree with Marshal.
	var buf strings.Builder
	if err := NewEncoder(&buf).Encode(float64(1e22)); err != nil {
		t.Fatal(err)
	}
	if buf.String() != "1e+22" {
		t.Errorf("Encoder.Encode(1e22) = %q; want %q", buf.String(), "1e+22")
	}
}

// TestEncodeIntegerValuedFloat ensures integer-valued floats still encode as
// TOML floats (with a ".0") rather than integers.
func TestEncodeIntegerValuedFloat(t *testing.T) {
	tests := []struct {
		in   any
		want string
	}{
		{float64(100), "100.0"},
		{float64(1), "1.0"},
		{float64(0), "0.0"},
		{float32(100), "100.0"},
		{float32(1), "1.0"},
	}

	for _, tt := range tests {
		got, err := Marshal(tt.in)
		if err != nil {
			t.Fatalf("Marshal(%v): %v", tt.in, err)
		}
		if string(got) != tt.want {
			t.Errorf("Marshal(%v) = %q; want %q", tt.in, got, tt.want)
		}
		if !strings.Contains(string(got), ".") {
			t.Errorf("Marshal(%v) = %q; want a TOML float (with decimal)", tt.in, got)
		}
	}
}

// TestEncodeFloatRoundTrip verifies Encode followed by Decode restores the
// original float32/float64 value with no loss of precision.
func TestEncodeFloatRoundTrip(t *testing.T) {
	f64 := []float64{
		0, 1, 100, -100, 0.5, 0.1, 1.5, 0.0001,
		1e22, -1e22, 1e100, 1e-100, 1.5e30,
		3.141592653589793e22, math.MaxFloat64, math.SmallestNonzeroFloat64,
	}
	f32 := []float32{
		0, 1, 100, -100, 0.5, 0.1, 1.5, 0.0001,
		1e22, -1e22, 1e-20, 1.5e20, 1e38,
		float32(math.SmallestNonzeroFloat32),
	}

	for _, v := range f64 {
		out, err := Marshal(struct{ F float64 }{v})
		if err != nil {
			t.Fatalf("Marshal(%v): %v", v, err)
		}
		var back struct{ F float64 }
		if _, err := Decode(string(out), &back); err != nil {
			t.Fatalf("Decode(%q): %v", out, err)
		}
		if back.F != v {
			t.Errorf("float64 round trip %v -> %q -> %v", v, out, back.F)
		}
	}

	for _, v := range f32 {
		out, err := Marshal(struct{ F float32 }{v})
		if err != nil {
			t.Fatalf("Marshal(%v): %v", v, err)
		}
		var back struct{ F float32 }
		if _, err := Decode(string(out), &back); err != nil {
			t.Fatalf("Decode(%q): %v", out, err)
		}
		if back.F != v {
			t.Errorf("float32 round trip %v -> %q -> %v", v, out, back.F)
		}
	}

	// math.MaxFloat32 is the largest finite float32. Its shortest representation
	// "3.4028235e+38", when read back as a float64, slightly exceeds the float32
	// range, so it cannot round-trip through Decode into a float32 field (a
	// pre-existing decoder range check). It must still encode compactly and parse
	// back to the same float32 value at bit size 32.
	out, err := Marshal(float32(math.MaxFloat32))
	if err != nil {
		t.Fatal(err)
	}
	if string(out) != "3.4028235e+38" {
		t.Errorf("Marshal(float32(math.MaxFloat32)) = %q; want %q", out, "3.4028235e+38")
	}
	if got, err := strconv.ParseFloat(string(out), 32); err != nil || got != float64(math.MaxFloat32) {
		t.Errorf("ParseFloat(%q, 32) = %v, %v; want %v", out, got, err, float64(math.MaxFloat32))
	}
}

// TestReencodeExponentValue verifies that a large value read from exponent form
// is re-encoded with a legal exponent form rather than degrading to a long
// fixed-point representation.
func TestReencodeExponentValue(t *testing.T) {
	var v struct {
		F64 float64
		F32 float32
	}
	if _, err := Decode("F64 = 1e+22\nF32 = 1e+22\n", &v); err != nil {
		t.Fatal(err)
	}

	out, err := Marshal(v)
	if err != nil {
		t.Fatal(err)
	}
	s := string(out)
	if !strings.Contains(s, "e") {
		t.Errorf("re-encoded output %q; expected exponent notation", s)
	}

	var back struct {
		F64 float64
		F32 float32
	}
	if _, err := Decode(s, &back); err != nil {
		t.Fatalf("re-decode failed: %v\n%s", err, s)
	}
	if back.F64 != 1e22 {
		t.Errorf("F64 = %v; want 1e22", back.F64)
	}
	if back.F32 != float32(1e22) {
		t.Errorf("F32 = %v; want %v", back.F32, float32(1e22))
	}
}

// TestEncodeSmallFloatUnchanged ensures ordinary small/medium finite floats keep
// their fixed-point encoding and round-trip exactly.
func TestEncodeSmallFloatUnchanged(t *testing.T) {
	tests := []struct {
		in   any
		want string
	}{
		{float64(0.5), "0.5"},
		{float64(0.1), "0.1"},
		{float64(1.5), "1.5"},
		{float64(0.0001), "0.0001"},
		{float32(0.5), "0.5"},
		{float32(1.5), "1.5"},
	}

	for _, tt := range tests {
		got, err := Marshal(tt.in)
		if err != nil {
			t.Fatalf("Marshal(%v): %v", tt.in, err)
		}
		if string(got) != tt.want {
			t.Errorf("Marshal(%v) = %q; want %q", tt.in, got, tt.want)
		}
		assertDecodesTo(t, tt.in, string(got))
	}
}

// TestEncodeSpecialFloatValues ensures inf/-inf/nan (and their signs) keep their
// existing encoding.
func TestEncodeSpecialFloatValues(t *testing.T) {
	tests := []struct {
		in   any
		want string
	}{
		{float64(math.Inf(1)), "inf"},
		{float64(math.Inf(-1)), "-inf"},
		{float64(math.NaN()), "nan"},
		{float64(math.Copysign(math.NaN(), -1)), "-nan"},
		{float32(math.Inf(1)), "inf"},
		{float32(math.Inf(-1)), "-inf"},
		{float32(math.NaN()), "nan"},
	}

	for _, tt := range tests {
		got, err := Marshal(tt.in)
		if err != nil {
			t.Fatalf("Marshal(%v): %v", tt.in, err)
		}
		if string(got) != tt.want {
			t.Errorf("Marshal(%v) = %q; want %q", tt.in, got, tt.want)
		}
	}
}

// assertDecodesTo decodes the produced TOML value and checks it equals the
// original Go value at the same precision.
func assertDecodesTo(t *testing.T, in any, out string) {
	t.Helper()
	switch v := in.(type) {
	case float64:
		var back struct{ F float64 }
		if _, err := Decode("F = "+out+"\n", &back); err != nil {
			t.Fatalf("Decode(%q): %v", out, err)
		}
		if back.F != v {
			t.Errorf("decoded %v from %q; want %v", back.F, out, v)
		}
	case float32:
		var back struct{ F float32 }
		if _, err := Decode("F = "+out+"\n", &back); err != nil {
			t.Fatalf("Decode(%q): %v", out, err)
		}
		if back.F != v {
			t.Errorf("decoded %v from %q; want %v", back.F, out, v)
		}
	default:
		t.Fatalf("assertDecodesTo: unsupported type %T", in)
	}
}

// assertFloatValueEquals parses the produced TOML float at the matching bit size
// and checks it equals the original Go value.
func assertFloatValueEquals(t *testing.T, in any, out string) {
	t.Helper()
	var (
		bitSize int
		want    float64
	)
	switch v := in.(type) {
	case float64:
		bitSize, want = 64, v
	case float32:
		bitSize, want = 32, float64(v)
	default:
		t.Fatalf("assertFloatValueEquals: unsupported type %T", in)
	}
	got, err := strconv.ParseFloat(out, bitSize)
	if err != nil {
		t.Fatalf("ParseFloat(%q, %d): %v", out, bitSize, err)
	}
	if got != want {
		t.Errorf("parsed %v from %q; want %v", got, out, want)
	}
}

// TestEncodeFloatExponentIsLegalTOML ensures every exponent output is a single
// token that strconv.ParseFloat accepts, independent of the exact spelling.
func TestEncodeFloatExponentIsLegalTOML(t *testing.T) {
	values := []float64{
		1e22, 1e100, 1e-100, -1e22, 1.5e30,
		3.141592653589793e22, math.MaxFloat64, math.SmallestNonzeroFloat64,
	}
	for _, v := range values {
		out, err := Marshal(v)
		if err != nil {
			t.Fatal(err)
		}
		if _, err := strconv.ParseFloat(string(out), 64); err != nil {
			t.Errorf("Marshal(%v) = %q is not a valid float: %v", v, out, err)
		}
	}
}
