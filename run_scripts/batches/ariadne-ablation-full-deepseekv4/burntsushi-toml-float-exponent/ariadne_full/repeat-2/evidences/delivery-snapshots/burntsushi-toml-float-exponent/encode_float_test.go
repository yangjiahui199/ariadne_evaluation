package toml

import (
	"math"
	"reflect"
	"strconv"
	"strings"
	"testing"
)

// mustMarshalFloat marshals v and returns the exact TOML text, failing the test
// on any error.
func mustMarshalFloat(t *testing.T, v any) string {
	t.Helper()
	b, err := Marshal(v)
	if err != nil {
		t.Fatalf("Marshal(%v) failed: %v", v, err)
	}
	return string(b)
}

// TestEncodeFloatExponentLarge checks that very large finite floats are encoded
// as a legal, compact TOML exponent instead of a long fixed-point literal.
func TestEncodeFloatExponentLarge(t *testing.T) {
	// [value, minimal-want-substring] covering float64 and float32, positive,
	// negative, and multiple significant digits.
	cases := []struct {
		v    any
		want string
	}{
		{float64(1e30), "1e+30"},
		{float64(-1.5e30), "-1.5e+30"},
		{float64(3.141592653589793e20), "3.141592653589793e+20"},
		{float32(1e20), "1e+20"},
		{float32(-3.4e38), "-3.4e+38"},
		{float32(1.234567e30), "1.234567e+30"},
	}

	for _, c := range cases {
		out := mustMarshalFloat(t, c.v)
		if out != c.want {
			t.Errorf("Marshal(%v) = %q; want %q", c.v, out, c.want)
		}
		if !strings.Contains(out, "e") {
			t.Errorf("Marshal(%v) = %q; want an exponent form", c.v, out)
		}

		// The output must still be a legal TOML float: it must decode back.
		switch c.v.(type) {
		case float32:
			var got struct{ V float32 }
			if _, err := Decode("V = "+out, &got); err != nil {
				t.Errorf("Decode(%q) failed: %v", out, err)
			}
		case float64:
			var got struct{ V float64 }
			if _, err := Decode("V = "+out, &got); err != nil {
				t.Errorf("Decode(%q) failed: %v", out, err)
			}
		}
	}

	// For these values the exponent form must be shorter than the old
	// fixed-point output. (3.141592653589793e20 keeps its shortest exponent
	// form too, but its fixed form is one byte shorter, so only assert the
	// compactness gain for the values where it strictly holds.)
	for _, v := range []float64{1e30, -1.5e30} {
		out := mustMarshalFloat(t, v)
		fixed := strconv.FormatFloat(v, 'f', -1, 64)
		if len(out) >= len(fixed) {
			t.Errorf("Marshal(%v) = %q; not more compact than fixed %q", v, out, fixed)
		}
	}
}

// TestEncodeFloatExponentSmall checks that very small finite floats are encoded
// as a legal TOML exponent rather than a long fixed-point literal.
func TestEncodeFloatExponentSmall(t *testing.T) {
	cases := []struct {
		v    any
		want string
	}{
		{float64(1e-9), "1e-09"},
		{float64(1e-30), "1e-30"},
		{float64(5e-324), "5e-324"},
		{float64(-1.5e-30), "-1.5e-30"},
		{float32(1e-30), "1e-30"},
	}

	for _, c := range cases {
		out := mustMarshalFloat(t, c.v)
		if out != c.want {
			t.Errorf("Marshal(%v) = %q; want %q", c.v, out, c.want)
		}
		if !strings.Contains(out, "e") {
			t.Errorf("Marshal(%v) = %q; want an exponent form", c.v, out)
		}
	}
}

// TestEncodeFloatNoDotInExponent checks that exponent output is not decorated
// with a trailing ".0", while whole-valued floats keep a decimal point so they
// remain TOML floats rather than integers.
func TestEncodeFloatNoDotInExponent(t *testing.T) {
	for _, v := range []any{float64(1e30), float64(-1.5e30), float64(1e-9), float32(1e20)} {
		out := mustMarshalFloat(t, v)
		if strings.Contains(out, ".0") {
			t.Errorf("Marshal(%v) = %q; exponent form must not contain .0", v, out)
		}
	}

	whole := []struct {
		v    any
		want string
	}{
		{float64(3.0), "3.0"},
		{float64(-5.0), "-5.0"},
		{float32(3.0), "3.0"},
		{float32(-5.0), "-5.0"},
	}
	for _, c := range whole {
		out := mustMarshalFloat(t, c.v)
		if out != c.want {
			t.Errorf("Marshal(%v) = %q; want TOML float %q", c.v, out, c.want)
		}
	}
}

// TestEncodeFloatRoundTrip checks Marshal→Decode round-trips values back to
// their exact float32/float64 bit pattern.
func TestEncodeFloatRoundTrip(t *testing.T) {
	f32 := []float32{
		0, 1, -1, 3.0, -5.0,
		1e20, -1e20, 3.4e38, -3.4e38, 1.5e-30, -1.5e-30,
		0.1, 0.5, 1.5, 0.0001,
		1.234567e30, -1.234567e30,
		math.SmallestNonzeroFloat32,
	}
	for _, v := range f32 {
		data := mustMarshalFloat(t, struct{ V float32 }{v})
		var out struct{ V float32 }
		if _, err := Decode(data, &out); err != nil {
			t.Fatalf("Decode(%q) for float32 %v: %v", data, v, err)
		}
		if math.Float32bits(out.V) != math.Float32bits(v) {
			t.Errorf("float32 %v round-trip: got %v (0x%08x), want (0x%08x), toml=%q",
				v, out.V, math.Float32bits(out.V), math.Float32bits(v), data)
		}
	}

	f64 := []float64{
		0, 1, -1, 3.0, -5.0,
		1e30, -1.5e30, 3.141592653589793e20, 1e-9, 1e-30, 5e-324, -5e-324,
		0.1, 0.5, 1.5, 0.0001,
		1.2345678901234567e30, -1.2345678901234567e30,
		math.MaxFloat64, math.SmallestNonzeroFloat64,
	}
	for _, v := range f64 {
		data := mustMarshalFloat(t, struct{ V float64 }{v})
		var out struct{ V float64 }
		if _, err := Decode(data, &out); err != nil {
			t.Fatalf("Decode(%q) for float64 %v: %v", data, v, err)
		}
		if math.Float64bits(out.V) != math.Float64bits(v) {
			t.Errorf("float64 %v round-trip: got %v, toml=%q", v, out.V, data)
		}
	}
}

// TestEncodeFloatExponentReencode checks that a large value read in exponent
// form is re-encoded as a legal exponent form rather than degrading back to a
// long fixed-point representation.
func TestEncodeFloatExponentReencode(t *testing.T) {
	const tomlIn = "x = 1e30\n"
	var m map[string]any
	if _, err := Decode(tomlIn, &m); err != nil {
		t.Fatal(err)
	}

	out := mustMarshalFloat(t, m)
	if !strings.Contains(out, "1e+30") {
		t.Errorf("re-encoded %q; want exponent form 1e+30", out)
	}
	if !strings.Contains(out, "e") {
		t.Errorf("re-encoded %q; want exponent form", out)
	}

	var m2 map[string]any
	if _, err := Decode(out, &m2); err != nil {
		t.Fatalf("Decode(re-encoded %q) failed: %v", out, err)
	}
	if !reflect.DeepEqual(m, m2) {
		t.Errorf("re-encode round-trip mismatch: have %v, want %v", m2, m)
	}
}

// TestEncodeFloatSmallFixed checks ordinary small floats keep their fixed-point
// encoding, and are still round-trippable.
func TestEncodeFloatSmallFixed(t *testing.T) {
	cases := []struct {
		v    float64
		want string
	}{
		{0.1, "0.1"},
		{0.5, "0.5"},
		{1.5, "1.5"},
		{0.0001, "0.0001"},
	}
	for _, c := range cases {
		out := mustMarshalFloat(t, c.v)
		if out != c.want {
			t.Errorf("Marshal(%v) = %q; want %q", c.v, out, c.want)
		}
		if strings.ContainsAny(out, "eE") {
			t.Errorf("Marshal(%v) = %q; ordinary small float must stay fixed-point", c.v, out)
		}

		var got struct{ V float64 }
		if _, err := Decode("V = "+out, &got); err != nil {
			t.Fatalf("Decode(%q) failed: %v", out, err)
		}
		if math.Float64bits(got.V) != math.Float64bits(c.v) {
			t.Errorf("float64 %v round-trip: got %v, toml=%q", c.v, got.V, out)
		}
	}
}

// TestEncodeFloatInfNaN checks inf/nan (and signed nan) keep their existing
// semantics.
func TestEncodeFloatInfNaN(t *testing.T) {
	negNaN := math.Float64frombits(0xFFF8000000000001)

	cases := []struct {
		v    any
		want string
	}{
		{math.Inf(1), "inf"},
		{math.Inf(-1), "-inf"},
		{math.NaN(), "nan"},
		{negNaN, "-nan"},
		{float32(math.Inf(1)), "inf"},
		{float32(math.Inf(-1)), "-inf"},
		{float32(math.NaN()), "nan"},
	}
	for _, c := range cases {
		out := mustMarshalFloat(t, c.v)
		if out != c.want {
			t.Errorf("Marshal(%v) = %q; want %q", c.v, out, c.want)
		}
	}
}
