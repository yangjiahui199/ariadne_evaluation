package toml

import (
	"bytes"
	"math"
	"strings"
	"testing"
)

// TestEncodeFloatExponent ensures that very large and very small finite floats
// are emitted in a legal TOML exponent form (rather than an ultra-long fixed
// point form), while ordinary floats keep their previous representation.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		name string
		val  any
		want string
	}{
		// float64: large/small finite values use exponent form.
		{"float64 1e21", 1e21, "1e+21"},
		{"float64 1.5e21", 1.5e21, "1.5e+21"},
		{"float64 -1e21", -1e21, "-1e+21"},
		{"float64 1e-5", 1e-5, "1e-05"},
		{"float64 MaxFloat64", math.MaxFloat64, "1.7976931348623157e+308"},
		{"float64 SmallestNonzeroFloat64", math.SmallestNonzeroFloat64, "5e-324"},

		// float32: same treatment, and they round-trip at 32-bit precision.
		{"float32 1e21", float32(1e21), "1e+21"},
		{"float32 1.5e21", float32(1.5e21), "1.5e+21"},
		{"float32 -1e21", float32(-1e21), "-1e+21"},
		{"float32 1e-5", float32(1e-5), "1e-05"},
		{"float32 MaxFloat32", float32(math.MaxFloat32), "3.4028234663852886e+38"},
		{"float32 SmallestNonzeroFloat32", float32(math.SmallestNonzeroFloat32), "1e-45"},

		// Integer-valued floats stay TOML floats, not integers.
		{"float64 1.0", 1.0, "1.0"},
		{"float64 100.0", 100.0, "100.0"},
		{"float32 1.0", float32(1.0), "1.0"},
		{"float32 100.0", float32(100.0), "100.0"},

		// Small floats are unchanged.
		{"float64 1.5", 1.5, "1.5"},
		{"float64 2.5", 2.5, "2.5"},
		{"float32 1.5", float32(1.5), "1.5"},
		{"float32 2.5", float32(2.5), "2.5"},
	}

	for _, tt := range tests {
		t.Run("Marshal/"+tt.name, func(t *testing.T) {
			out, err := Marshal(tt.val)
			if err != nil {
				t.Fatal(err)
			}
			if got := strings.TrimSpace(string(out)); got != tt.want {
				t.Errorf("Marshal = %q, want %q", got, tt.want)
			}
		})

		t.Run("Encoder/"+tt.name, func(t *testing.T) {
			var buf bytes.Buffer
			if err := NewEncoder(&buf).Encode(tt.val); err != nil {
				t.Fatal(err)
			}
			if got := strings.TrimSpace(buf.String()); got != tt.want {
				t.Errorf("Encoder = %q, want %q", got, tt.want)
			}
		})
	}
}

// TestEncodeFloatExponentNoDecimalSuffix ensures exponent forms never get a
// trailing ".0" appended (e.g. no "1e+21.0" or "1e-05.0").
func TestEncodeFloatExponentNoDecimalSuffix(t *testing.T) {
	vals := []any{
		1e21, 1.5e21, -1e21, 1e-5, 1e-6,
		math.MaxFloat64, math.SmallestNonzeroFloat64,
		float32(1e21), float32(1.5e21), float32(1e-5),
		float32(math.MaxFloat32), math.SmallestNonzeroFloat32,
	}
	for _, v := range vals {
		out, err := Marshal(v)
		if err != nil {
			t.Fatal(err)
		}
		s := strings.TrimSpace(string(out))
		if strings.Contains(s, "e") || strings.Contains(s, "E") {
			if strings.HasSuffix(s, ".0") {
				t.Errorf("exponent form %q must not have a trailing .0", s)
			}
		}
	}
}

// TestEncodeFloatRoundTrip verifies that Marshal output decodes back to the
// exact original float32/float64 value (bit-for-bit equal).
func TestEncodeFloatRoundTrip(t *testing.T) {
	f64s := []float64{
		1e21, 1.5e21, -1e21, 1e-5, 1e-4, 1e6,
		math.MaxFloat64, math.SmallestNonzeroFloat64,
		1.0, 100.0, 1.5, 2.5, 123456.789, -123456.789,
	}
	f32s := []float32{
		1e21, 1.5e21, -1e21, 1e-5, 1e-4, 1e6,
		math.MaxFloat32, -math.MaxFloat32, math.SmallestNonzeroFloat32,
		1.0, 100.0, 1.5, 2.5, 123456.79, -123456.79,
	}

	type f64Doc struct{ F float64 }
	type f32Doc struct{ F float32 }

	for _, f := range f64s {
		out, err := Marshal(f64Doc{f})
		if err != nil {
			t.Fatalf("Marshal(%g): %v", f, err)
		}
		var got f64Doc
		if _, err := Decode(string(out), &got); err != nil {
			t.Fatalf("Decode(%q): %v", out, err)
		}
		if got.F != f {
			t.Errorf("float64 round trip: got %g, want %g (from %q)", got.F, f, out)
		}
	}

	for _, f := range f32s {
		out, err := Marshal(f32Doc{f})
		if err != nil {
			t.Fatalf("Marshal(%g): %v", f, err)
		}
		var got f32Doc
		if _, err := Decode(string(out), &got); err != nil {
			t.Fatalf("Decode(%q): %v", out, err)
		}
		if got.F != f {
			t.Errorf("float32 round trip: got %g, want %g (from %q)", got.F, f, out)
		}
	}
}

// TestEncodeFloatExponentReencode verifies that a large value read in exponent
// form is re-encoded in exponent form.
func TestEncodeFloatExponentReencode(t *testing.T) {
	tests := []struct {
		doc  string
		want string
	}{
		{"F = 1e21\n", "1e+21"},
		{"F = 1.5e-9\n", "1.5e-09"},
		{"F = -1e21\n", "-1e+21"},
	}

	for _, tt := range tests {
		var v struct{ F float64 }
		if _, err := Decode(tt.doc, &v); err != nil {
			t.Fatalf("Decode(%q): %v", tt.doc, err)
		}
		out, err := Marshal(v)
		if err != nil {
			t.Fatal(err)
		}
		if !strings.Contains(string(out), tt.want) {
			t.Errorf("re-encoded %q does not contain %q", out, tt.want)
		}
	}
}

// TestEncodeFloatSpecialValuesUnchanged ensures inf/nan semantics are preserved.
func TestEncodeFloatSpecialValuesUnchanged(t *testing.T) {
	tests := []struct {
		name string
		val  any
		want string
	}{
		{"+inf float64", math.Inf(1), "inf"},
		{"-inf float64", math.Inf(-1), "-inf"},
		{"+inf float32", float32(math.Inf(1)), "inf"},
		{"-inf float32", float32(math.Inf(-1)), "-inf"},
		{"nan float64", math.NaN(), "nan"},
		{"nan float32", float32(math.NaN()), "nan"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			out, err := Marshal(tt.val)
			if err != nil {
				t.Fatal(err)
			}
			if got := strings.TrimSpace(string(out)); got != tt.want {
				t.Errorf("Marshal = %q, want %q", got, tt.want)
			}
		})
	}
}
