package toml

import (
	"bytes"
	"math"
	"strings"
	"testing"
)

// TestEncodeFloatExponent checks that the public Marshal entry point emits a
// compact, legal exponent form for very large and very small finite floats,
// covering float32/float64, positive/negative signs and multiple significant
// digits, and that the exponent never gets an extra ".0" appended.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		name string
		in   any
		want string
	}{
		{"float64 large positive", 1e300, "1e+300"},
		{"float64 small negative", -1.5e-300, "-1.5e-300"},
		{"float64 multi-digit negative", -6.02214076e23, "-6.02214076e+23"},
		{"float64 multi-digit positive", 1.234567890123456e100, "1.234567890123456e+100"},
		{"float64 max", math.MaxFloat64, "1.7976931348623157e+308"},
		{"float32 large positive", float32(2.5e38), "2.5e+38"},
		{"float32 large negative", float32(-2.5e38), "-2.5e+38"},
		{"float32 smallest nonzero", float32(math.SmallestNonzeroFloat32), "1e-45"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			out, err := Marshal(tt.in)
			if err != nil {
				t.Fatal(err)
			}
			if got := string(out); got != tt.want {
				t.Errorf("Marshal(%v) = %q, want %q", tt.in, got, tt.want)
			}
			assertExponentHasNoDotZero(t, string(out))
		})
	}
}

// TestEncodeFloatExponentViaEncoder exercises the public Encoder entry point
// directly, rather than only Marshal.
func TestEncodeFloatExponentViaEncoder(t *testing.T) {
	var buf bytes.Buffer
	err := NewEncoder(&buf).Encode(struct {
		Big float64 `toml:"big"`
		Neg float32 `toml:"neg"`
	}{
		Big: 1e300,
		Neg: float32(-1.5e-30),
	})
	if err != nil {
		t.Fatal(err)
	}
	want := "big = 1e+300\nneg = -1.5e-30\n"
	if got := buf.String(); got != want {
		t.Errorf("Encode = %q, want %q", got, want)
	}
	assertExponentHasNoDotZero(t, buf.String())
}

// TestEncodeFloatIntegerValued ensures integer-valued floats are still emitted
// as TOML floats (with a decimal point) rather than integers.
func TestEncodeFloatIntegerValued(t *testing.T) {
	tests := []struct {
		name string
		in   any
		want string
	}{
		{"float32 42", float32(42), "42.0"},
		{"float64 42", 42.0, "42.0"},
		{"float64 -42", -42.0, "-42.0"},
		{"float64 zero", 0.0, "0.0"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			out, err := Marshal(tt.in)
			if err != nil {
				t.Fatal(err)
			}
			if got := string(out); got != tt.want {
				t.Errorf("Marshal(%v) = %q, want %q", tt.in, got, tt.want)
			}
		})
	}
}

// TestEncodeFloatSmallValuesUnchanged confirms ordinary small floats keep the
// existing fixed-point semantics (no regressions from the exponent switch).
func TestEncodeFloatSmallValuesUnchanged(t *testing.T) {
	tests := []struct {
		name string
		in   any
		want string
	}{
		{"3.145", 3.145, "3.145"},
		{"1.5", 1.5, "1.5"},
		{"0.5", 0.5, "0.5"},
		{"-2.5", -2.5, "-2.5"},
		{"float32 1.5", float32(1.5), "1.5"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			out, err := Marshal(tt.in)
			if err != nil {
				t.Fatal(err)
			}
			if got := string(out); got != tt.want {
				t.Errorf("Marshal(%v) = %q, want %q", tt.in, got, tt.want)
			}
		})
	}
}

// TestEncodeFloatRoundTrip verifies Encode -> Decode returns float32 and
// float64 to their original (respective) precision.
func TestEncodeFloatRoundTrip(t *testing.T) {
	type floats struct {
		F32 float32
		F64 float64
	}

	tests := []floats{
		{F32: float32(2.5e38), F64: 1e300},
		{F32: float32(-2.5e38), F64: -1.5e-300},
		{F32: float32(math.SmallestNonzeroFloat32), F64: math.SmallestNonzeroFloat64},
		{F32: float32(3.145), F64: 6.02214076e23},
		{F32: float32(1.5), F64: 42.0},
		{F32: float32(3e38), F64: math.MaxFloat64},
		{F32: float32(0), F64: -0.0},
	}
	for i, in := range tests {
		data, err := Marshal(in)
		if err != nil {
			t.Fatalf("Marshal(%d): %v", i, err)
		}

		var out floats
		if _, err := Decode(string(data), &out); err != nil {
			t.Fatalf("Decode(%d) %q: %v", i, data, err)
		}
		if out.F32 != in.F32 {
			t.Errorf("float32 round trip %d: got %v, want %v (%q)",
				i, out.F32, in.F32, data)
		}
		if out.F64 != in.F64 {
			t.Errorf("float64 round trip %d: got %v, want %v (%q)",
				i, out.F64, in.F64, data)
		}
	}
}

// TestEncodeFloatExponentReencode verifies that a large value read in exponent
// form is re-encoded in a legal exponent form (not expanded to fixed-point).
func TestEncodeFloatExponentReencode(t *testing.T) {
	var in struct {
		X float64
	}
	if _, err := Decode("X = 1e+300\n", &in); err != nil {
		t.Fatal(err)
	}

	data, err := Marshal(in)
	if err != nil {
		t.Fatal(err)
	}
	if got := string(data); got != "X = 1e+300\n" {
		t.Errorf("re-encode = %q, want %q", got, "X = 1e+300\n")
	}
	assertExponentHasNoDotZero(t, string(data))
}

// TestEncodeFloatSpecialValuesUnchanged confirms nan/-nan/inf/-inf output is
// unchanged for both float32 and float64.
func TestEncodeFloatSpecialValuesUnchanged(t *testing.T) {
	type floats struct {
		F64 float64 `toml:"f64"`
		F32 float32 `toml:"f32"`
	}
	tests := []struct {
		name string
		in   floats
		want string
	}{
		{"nan", floats{math.NaN(), float32(math.NaN())}, "f64 = nan\nf32 = nan\n"},
		{"-nan", floats{negNaN(), float32(negNaN())}, "f64 = -nan\nf32 = -nan\n"},
		{"inf", floats{math.Inf(1), float32(math.Inf(1))}, "f64 = inf\nf32 = inf\n"},
		{"-inf", floats{math.Inf(-1), float32(math.Inf(-1))}, "f64 = -inf\nf32 = -inf\n"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			out, err := Marshal(tt.in)
			if err != nil {
				t.Fatal(err)
			}
			if got := string(out); got != tt.want {
				t.Errorf("Marshal = %q, want %q", got, tt.want)
			}
		})
	}
}

// negNaN returns a negative (sign bit set) NaN.
func negNaN() float64 {
	return math.Copysign(math.NaN(), -1)
}

func assertExponentHasNoDotZero(t *testing.T, s string) {
	t.Helper()
	for _, part := range strings.Fields(s) {
		if e := strings.IndexAny(part, "eE"); e >= 0 && strings.Contains(part[e:], ".0") {
			t.Errorf("exponent form %q contains an extra .0", part)
		}
	}
}
