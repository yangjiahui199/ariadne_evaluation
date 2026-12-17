package toml

import (
	"math"
	"strings"
	"testing"
)

// TestEncodeFloatExponent verifies that very large and very small finite
// floats are encoded in compact, legal exponent form rather than fixed-point
// decimals, for float32 and float64, positive and negative values, and values
// with multiple significant digits.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		name string
		in   any
		want string
	}{
		{"float64 large positive", 1e30, "1e+30"},
		{"float64 large negative", -1e30, "-1e+30"},
		{"float64 small positive", 1e-30, "1e-30"},
		{"float64 small negative", -1e-30, "-1e-30"},
		{"float64 multiple significant digits", 3.14e200, "3.14e+200"},
		{"float64 negative multiple significant digits", -3.14e-200, "-3.14e-200"},
		{"float64 integer-valued large", 123456789.0, "1.23456789e+08"},
		{"float32 large positive", float32(1e30), "1e+30"},
		{"float32 large negative", float32(-1e30), "-1e+30"},
		{"float32 small positive", float32(1e-30), "1e-30"},
		{"float32 small negative", float32(-1e-30), "-1e-30"},
		{"float32 multiple significant digits", float32(3.14e30), "3.14e+30"},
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
			// Exponent output must not carry a trailing ".0".
			if strings.ContainsAny(got, "eE") && strings.HasSuffix(got, ".0") {
				t.Errorf("exponent output has a trailing .0: %q", got)
			}
		})
	}
}

// TestEncodeFloatWholeNumberAndSmall verifies that whole-number floats are
// still emitted as TOML floats (with a ".0"), and that ordinary small floats
// keep their existing fixed-point representation.
func TestEncodeFloatWholeNumberAndSmall(t *testing.T) {
	tests := []struct {
		in   any
		want string
	}{
		{1.0, "1.0"},
		{float32(1.0), "1.0"},
		{-1.0, "-1.0"},
		{0.0, "0.0"},
		{100.0, "100.0"},
		{2.5, "2.5"},
		{float32(1.5), "1.5"},
		{3.145, "3.145"},
	}

	for _, tt := range tests {
		out, err := Marshal(tt.in)
		if err != nil {
			t.Fatalf("Marshal(%v): %v", tt.in, err)
		}
		if got := string(out); got != tt.want {
			t.Errorf("Marshal(%v) = %q; want %q", tt.in, got, tt.want)
		}
	}
}

// TestEncodeFloatRoundTrip verifies that after Decode, float32 and float64
// values round-trip back to their original precision.
func TestEncodeFloatRoundTrip(t *testing.T) {
	type vals struct {
		F32A float32
		F32B float32
		F32C float32
		F64A float64
		F64B float64
		F64C float64
	}

	in := vals{
		F32A: float32(1e30),
		F32B: float32(-3.14e30),
		F32C: float32(1.5),
		F64A: 3.14e200,
		F64B: -1e-100,
		F64C: 1.5,
	}

	out, err := Marshal(in)
	if err != nil {
		t.Fatalf("Marshal: %v", err)
	}

	var got vals
	if _, err := Decode(string(out), &got); err != nil {
		t.Fatalf("Decode(%q): %v", out, err)
	}
	if got != in {
		t.Errorf("round trip mismatch:\n got: %+v\nwant: %+v\nencoded: %s", got, in, out)
	}
}

// TestEncodeFloatReencodeExponent verifies that a float read from exponent
// form re-encodes to a legal exponent form.
func TestEncodeFloatReencodeExponent(t *testing.T) {
	src := "f = 1e30\ng = -3.14e-200\n"

	var m map[string]any
	if _, err := Decode(src, &m); err != nil {
		t.Fatalf("Decode: %v", err)
	}

	out, err := Marshal(m)
	if err != nil {
		t.Fatalf("Marshal: %v", err)
	}
	got := string(out)

	for _, want := range []string{"f = 1e+30", "g = -3.14e-200"} {
		if !strings.Contains(got, want) {
			t.Errorf("re-encoded output %q missing %q", got, want)
		}
	}
}

// TestEncodeFloatSpecialValues verifies that inf and nan semantics are
// unchanged.
func TestEncodeFloatSpecialValues(t *testing.T) {
	tests := []struct {
		in   any
		want string
	}{
		{math.Inf(1), "inf"},
		{math.Inf(-1), "-inf"},
		{float32(math.Inf(1)), "inf"},
		{float32(math.Inf(-1)), "-inf"},
	}

	for _, tt := range tests {
		out, err := Marshal(tt.in)
		if err != nil {
			t.Fatalf("Marshal(%v): %v", tt.in, err)
		}
		if got := string(out); got != tt.want {
			t.Errorf("Marshal(%v) = %q; want %q", tt.in, got, tt.want)
		}
	}

	// NaN (positive and negative) still encodes as "nan".
	for _, v := range []any{math.NaN(), float32(math.NaN())} {
		out, err := Marshal(v)
		if err != nil {
			t.Fatalf("Marshal(%v): %v", v, err)
		}
		if got := string(out); got != "nan" {
			t.Errorf("Marshal(%v) = %q; want %q", v, got, "nan")
		}
	}
}
