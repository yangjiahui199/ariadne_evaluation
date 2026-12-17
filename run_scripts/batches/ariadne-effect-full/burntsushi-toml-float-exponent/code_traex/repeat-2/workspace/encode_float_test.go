package toml

import (
	"math"
	"regexp"
	"strings"
	"testing"
)

// floatExponentLineRe matches a single `f = <float>` line where the float is
// written in TOML scientific notation: optional sign, integer mantissa with an
// optional fractional part, and a mandatory signed exponent. Examples: "1e+30",
// "-1.234e-40".
var floatExponentLineRe = regexp.MustCompile(`^f = [+-]?[0-9]+(\.[0-9]+)?[eE][+-]?[0-9]+$`)

// TestEncodeFloatExponent checks that very large and very small finite floats
// (float32/float64, positive/negative, multi-significant-digit) are encoded as
// legal TOML exponent form instead of a long fixed-point expansion.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		name string
		val  any
		want string
	}{
		{"float64 large", struct{ F float64 }{1e30}, "F = 1e+30"},
		{"float64 large negative", struct{ F float64 }{-1e30}, "F = -1e+30"},
		{"float64 large multi-digit", struct{ F float64 }{1.234e40}, "F = 1.234e+40"},
		{"float64 small", struct{ F float64 }{1e-30}, "F = 1e-30"},
		{"float64 small negative multi-digit", struct{ F float64 }{-1.5e-30}, "F = -1.5e-30"},
		{"float32 large", struct{ F float32 }{1e30}, "F = 1e+30"},
		{"float32 large negative", struct{ F float32 }{-1e30}, "F = -1e+30"},
		{"float32 large multi-digit", struct{ F float32 }{1.234e30}, "F = 1.234e+30"},
	}
	for _, tt := range tests {
		encodeExpected(t, tt.name, tt.val, tt.want, nil)
	}
}

// TestEncodeFloatExponentForm ensures a wider set of large/small finite values
// always stays in exponent form and never gains a trailing ".0" in the mantissa
// (e.g. "1.0e+30" is forbidden).
func TestEncodeFloatExponentForm(t *testing.T) {
	vals := []any{
		float64(1e100), float64(-1e100),
		float64(1.25e-40), float64(-2.5e-40),
		float64(1e38), float64(-1e38),
		float32(1e30), float32(-1.5e30), float32(1.5e-30),
	}
	for _, v := range vals {
		out := marshalFloatLine(t, v)
		if !floatExponentLineRe.MatchString(out) {
			t.Errorf("value %v (%T) encoded as %q; want TOML exponent form", v, v, out)
		}
		if strings.Contains(strings.ToLower(out), ".0e") {
			t.Errorf("value %v (%T) encoded as %q; exponent mantissa must not gain \".0\"", v, v, out)
		}
	}
}

// TestEncodeFloatKeepsDecimal checks that ordinary integer-valued floats are
// still emitted as TOML floats (with a decimal point) rather than integers.
func TestEncodeFloatKeepsDecimal(t *testing.T) {
	tests := []struct {
		name string
		val  any
		want string
	}{
		{"float64 integer-like", struct{ F float64 }{3}, "F = 3.0"},
		{"float32 integer-like", struct{ F float32 }{5}, "F = 5.0"},
		{"float64 hundred", struct{ F float64 }{100}, "F = 100.0"},
		{"float64 negative integer-like", struct{ F float64 }{-7}, "F = -7.0"},
	}
	for _, tt := range tests {
		encodeExpected(t, tt.name, tt.val, tt.want, nil)
	}
}

// TestEncodeFloatSmallUnchanged checks that ordinary small floats keep their
// existing fixed-point output, and that float32 uses 32-bit shortest
// formatting (0.1 stays "0.1" rather than expanding to the float64 form).
func TestEncodeFloatSmallUnchanged(t *testing.T) {
	tests := []struct {
		name string
		val  any
		want string
	}{
		{"float64 1.5", struct{ F float64 }{1.5}, "F = 1.5"},
		{"float64 2.5", struct{ F float64 }{2.5}, "F = 2.5"},
		{"float64 0.1", struct{ F float64 }{0.1}, "F = 0.1"},
		{"float32 1.5", struct{ F float32 }{1.5}, "F = 1.5"},
		{"float32 0.1 shortest", struct{ F float32 }{0.1}, "F = 0.1"},
	}
	for _, tt := range tests {
		encodeExpected(t, tt.name, tt.val, tt.want, nil)
	}
}

// TestEncodeFloatSpecialUnchanged checks nan/inf/-inf semantics are unchanged.
func TestEncodeFloatSpecialUnchanged(t *testing.T) {
	encodeExpected(t, "float64 nan", struct{ F float64 }{math.NaN()}, "F = nan", nil)
	encodeExpected(t, "float64 +inf", struct{ F float64 }{math.Inf(1)}, "F = inf", nil)
	encodeExpected(t, "float64 -inf", struct{ F float64 }{math.Inf(-1)}, "F = -inf", nil)
	encodeExpected(t, "float32 nan", struct{ F float32 }{float32(math.NaN())}, "F = nan", nil)
	encodeExpected(t, "float32 -inf", struct{ F float32 }{float32(math.Inf(-1))}, "F = -inf", nil)
}

// TestEncodeFloatBoundaries checks the fixed/exponent threshold around the
// shortest 'g' format and the negative-zero spelling.
func TestEncodeFloatBoundaries(t *testing.T) {
	tests := []struct {
		name string
		val  any
		want string
	}{
		{"1e6 -> exponent", struct{ F float64 }{1e6}, "F = 1e+06"},
		{"1e5 -> fixed", struct{ F float64 }{1e5}, "F = 100000.0"},
		{"999999 -> fixed", struct{ F float64 }{999999}, "F = 999999.0"},
		{"1e-5 -> exponent", struct{ F float64 }{1e-5}, "F = 1e-05"},
		{"1e-4 -> fixed", struct{ F float64 }{1e-4}, "F = 0.0001"},
		{"negative zero", struct{ F float64 }{math.Copysign(0, -1)}, "F = -0.0"},
	}
	for _, tt := range tests {
		encodeExpected(t, tt.name, tt.val, tt.want, nil)
	}
}

// TestEncodeFloatRoundtripPrecision checks that Decode(Marshal(v)) preserves the
// original float32/float64 value bit-for-bit (NaN/Inf excluded).
func TestEncodeFloatRoundtripPrecision(t *testing.T) {
	f64s := []float64{
		1e30, -1e30, 1.234e40, 1e-30, -1.5e-30,
		3, 1.5, 2.5, 0.1, 1e6, 1e5, 999999, 1e-5, 1e-4,
		math.Pi, math.MaxFloat64, math.SmallestNonzeroFloat64,
	}
	for _, f := range f64s {
		data, err := Marshal(struct{ F float64 }{f})
		if err != nil {
			t.Fatalf("Marshal(%v): %v", f, err)
		}
		var out struct{ F float64 }
		if _, err := Decode(string(data), &out); err != nil {
			t.Fatalf("Decode(%q): %v", data, err)
		}
		if math.Float64bits(out.F) != math.Float64bits(f) {
			t.Errorf("float64 roundtrip mismatch: in=%v (%016x) out=%v (%016x), encoded=%q",
				f, math.Float64bits(f), out.F, math.Float64bits(out.F), data)
		}
	}

	f32s := []float32{
		1e30, -1e30, 1.234e30, 1e-30,
		5, 1.5, 0.1,
	}
	for _, f := range f32s {
		data, err := Marshal(struct{ F float32 }{f})
		if err != nil {
			t.Fatalf("Marshal(%v): %v", f, err)
		}
		var out struct{ F float32 }
		if _, err := Decode(string(data), &out); err != nil {
			t.Fatalf("Decode(%q): %v", data, err)
		}
		if math.Float32bits(out.F) != math.Float32bits(f) {
			t.Errorf("float32 roundtrip mismatch: in=%v (%08x) out=%v (%08x), encoded=%q",
				f, math.Float32bits(f), out.F, math.Float32bits(out.F), data)
		}
	}
}

// TestEncodeFloatExponentLiteralRoundtrip checks that a large value read from an
// exponent literal is re-encoded in legal exponent form.
func TestEncodeFloatExponentLiteralRoundtrip(t *testing.T) {
	var v struct{ X float64 }
	if _, err := Decode("X = 1e30", &v); err != nil {
		t.Fatal(err)
	}
	if v.X != 1e30 {
		t.Fatalf("decoded %v; want 1e30", v.X)
	}

	out, err := Marshal(v)
	if err != nil {
		t.Fatal(err)
	}
	got := strings.TrimSpace(string(out))
	want := "X = 1e+30"
	if got != want {
		t.Errorf("re-encoded exponent literal: want %q, got %q", want, got)
	}
}

// marshalFloatLine marshals a single value under the key "f" and returns the
// trimmed output line.
func marshalFloatLine(t *testing.T, v any) string {
	t.Helper()
	data, err := Marshal(map[string]any{"f": v})
	if err != nil {
		t.Fatalf("Marshal(%v): %v", v, err)
	}
	return strings.TrimSpace(string(data))
}
