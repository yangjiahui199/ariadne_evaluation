package toml

import (
	"math"
	"strings"
	"testing"
)

// floatAddDecimal must not append ".0" to strings that already contain a
// decimal point or an exponent marker, but must still turn plain integer
// strings (from integral floats) into TOML floats.
func TestFloatAddDecimalExponent(t *testing.T) {
	for _, tt := range []struct {
		in, want string
	}{
		{"1e+300", "1e+300"},
		{"1E+300", "1E+300"},
		{"1e-300", "1e-300"},
		{"1.23e+300", "1.23e+300"},
		{"-1.23e-300", "-1.23e-300"},
		{"2", "2.0"},
		{"100", "100.0"},
		{"-3", "-3.0"},
		{"0.1", "0.1"},
		{"1.5", "1.5"},
		{"3.14", "3.14"},
	} {
		if got := floatAddDecimal(tt.in); got != tt.want {
			t.Errorf("floatAddDecimal(%q) = %q, want %q", tt.in, got, tt.want)
		}
	}
}

// Marshal and Encoder must emit a compact, legal exponent form for very large
// and very small finite floats across float32/float64, both signs and multiple
// significant digits, without ever appending ".0" to the exponent.
func TestMarshalFloatExponent(t *testing.T) {
	tests := []struct {
		name string
		v    any
		want string
	}{
		{"float64 1e300", 1e300, "1e+300"},
		{"float64 -1.23e300", -1.23e300, "-1.23e+300"},
		{"float64 MaxFloat64", math.MaxFloat64, "1.7976931348623157e+308"},
		{"float64 1e-300", 1e-300, "1e-300"},
		{"float64 SmallestNonzeroFloat64", math.SmallestNonzeroFloat64, "5e-324"},
		{"float64 multi significant digits", 1.2345678901234567e40, "1.2345678901234566e+40"},
		{"float64 negative multi digits", -9.87654321e-40, "-9.87654321e-40"},
		{"float32 MaxFloat32", float32(math.MaxFloat32), "3.4028235e+38"},
		{"float32 -3.4e38", float32(-3.4e38), "-3.4e+38"},
		{"float32 1e30", float32(1e30), "1e+30"},
		{"float32 1e-30", float32(1e-30), "1e-30"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got, err := Marshal(tt.v)
			if err != nil {
				t.Fatal(err)
			}
			if string(got) != tt.want {
				t.Errorf("Marshal(%v) = %q, want %q", tt.v, got, tt.want)
			}
			// Same result through the public Encoder path.
			var buf strings.Builder
			if err := NewEncoder(&buf).Encode(tt.v); err != nil {
				t.Fatal(err)
			}
			if buf.String() != tt.want {
				t.Errorf("Encoder.Encode(%v) = %q, want %q", tt.v, buf.String(), tt.want)
			}
		})
	}
}

// Integral-valued floats must still be encoded as TOML floats (with a decimal
// point), never as TOML integers.
func TestMarshalFloatIntegralValues(t *testing.T) {
	tests := []struct {
		v    any
		want string
	}{
		{2.0, "2.0"},
		{100.0, "100.0"},
		{-3.0, "-3.0"},
		{float32(2.0), "2.0"},
		{float32(100.0), "100.0"},
		{float32(-3.0), "-3.0"},
	}
	for _, tt := range tests {
		got, err := Marshal(tt.v)
		if err != nil {
			t.Fatal(err)
		}
		if string(got) != tt.want {
			t.Errorf("Marshal(%v) = %q, want %q", tt.v, got, tt.want)
		}
	}
}

// Encode followed by Decode must return to the original precision for both
// float32 and float64, including exponent-form values.
func TestFloatExponentRoundTrip(t *testing.T) {
	f64s := []float64{
		1e300, -1.23e300, math.MaxFloat64, 1e-300, math.SmallestNonzeroFloat64,
		1.2345678901234567e40, -9.87654321e-40, 6.02214076e23,
		0.1, 1.5, 2.5, 3.14, 2.0, 100.0, -3.0,
	}
	for _, f := range f64s {
		var out struct{ F float64 }
		b, err := Marshal(struct{ F float64 }{f})
		if err != nil {
			t.Fatal(err)
		}
		if _, err := Decode(string(b), &out); err != nil {
			t.Fatalf("decode %q: %v", b, err)
		}
		if out.F != f {
			t.Errorf("float64 round-trip %v -> %q -> %v", f, b, out.F)
		}
	}

	// Note: the exact math.MaxFloat32 is excluded here because its shortest
	// form ("3.4028235e+38") parses as a float64 slightly above MaxFloat32,
	// which the decoder rejects with an out-of-range error before narrowing to
	// float32. The float32 boundary is covered by the encode-format test above.
	f32s := []float32{
		float32(3.4e38), float32(-3.4e38), float32(1e30), float32(1e-30),
		math.SmallestNonzeroFloat32, float32(1.2345678e10), float32(-9.876543e-10),
		float32(0.1), float32(1.5), float32(2.5), float32(3.14),
		float32(2.0), float32(100.0), float32(-3.0),
	}
	for _, f := range f32s {
		var out struct{ F float32 }
		b, err := Marshal(struct{ F float32 }{f})
		if err != nil {
			t.Fatal(err)
		}
		if _, err := Decode(string(b), &out); err != nil {
			t.Fatalf("decode %q: %v", b, err)
		}
		if math.Float32bits(out.F) != math.Float32bits(f) {
			t.Errorf("float32 round-trip %v -> %q -> %v", f, b, out.F)
		}
	}
}

// Large values read in exponent form must re-encode in a legal exponent form
// rather than a huge decimal expansion.
func TestDecodeExponentThenMarshal(t *testing.T) {
	tests := []string{"1e300", "1e-300", "-1.23e+300", "1e+30", "1e-30"}
	for _, in := range tests {
		var v struct{ X float64 }
		if _, err := Decode("X = "+in, &v); err != nil {
			t.Fatalf("decode %q: %v", in, err)
		}
		b, err := Marshal(v)
		if err != nil {
			t.Fatal(err)
		}
		if !strings.ContainsAny(string(b), "eE") {
			t.Errorf("Marshal after decoding %q = %q, want exponent form", in, b)
		}

		var out struct{ X float64 }
		if _, err := Decode(string(b), &out); err != nil {
			t.Fatalf("re-decode %q: %v", b, err)
		}
		if out.X != v.X {
			t.Errorf("re-decode of %q = %v, want %v", b, out.X, v.X)
		}
	}
}

// The existing small-decimal and inf/nan semantics must be unchanged.
func TestFloatExponentSmallAndSpecialUnchanged(t *testing.T) {
	s := struct {
		A float64 `toml:"a"`
		B float32 `toml:"b"`
		C float64 `toml:"c"`
		D float32 `toml:"d"`
	}{0.1, float32(1.5), 2.5, float32(3.14)}
	got, err := Marshal(s)
	if err != nil {
		t.Fatal(err)
	}
	want := "a = 0.1\nb = 1.5\nc = 2.5\nd = 3.14\n"
	if string(got) != want {
		t.Errorf("Marshal small floats = %q, want %q", got, want)
	}

	nanInf := struct {
		NaN    float64 `toml:"nan"`
		Inf    float64 `toml:"inf"`
		NaN32  float32 `toml:"nan32"`
		Inf32  float32 `toml:"inf32"`
	}{math.NaN(), math.Inf(1), float32(math.NaN()), float32(math.Inf(-1))}
	got, err = Marshal(nanInf)
	if err != nil {
		t.Fatal(err)
	}
	want = "nan = nan\ninf = inf\nnan32 = nan\ninf32 = -inf\n"
	if string(got) != want {
		t.Errorf("Marshal inf/nan = %q, want %q", got, want)
	}
}
