package toml

import (
	"math"
	"strings"
	"testing"
)

// TestEncodeFloatExponent checks that very large and very small finite floats
// are encoded with a compact, valid TOML exponent instead of a long decimal
// expansion. It covers float32/float64, positive/negative values, and multiple
// significant digits, and confirms that integer-valued floats are still written
// as TOML floats rather than integers.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		name string
		in   any
		want string
	}{
		{"float64 large", struct{ V float64 }{1e100}, "V = 1e+100\n"},
		{"float64 large negative", struct{ V float64 }{-1e100}, "V = -1e+100\n"},
		{"float64 large fraction", struct{ V float64 }{1.5e100}, "V = 1.5e+100\n"},
		{"float64 large many digits", struct{ V float64 }{1.2345678901234567e100}, "V = 1.2345678901234567e+100\n"},
		{"float64 small", struct{ V float64 }{1e-100}, "V = 1e-100\n"},
		{"float64 small negative", struct{ V float64 }{-1e-100}, "V = -1e-100\n"},

		{"float32 large", struct{ V float32 }{1e20}, "V = 1e+20\n"},
		{"float32 large negative", struct{ V float32 }{-1e20}, "V = -1e+20\n"},
		{"float32 large fraction", struct{ V float32 }{1.5e20}, "V = 1.5e+20\n"},
		{"float32 small", struct{ V float32 }{1e-20}, "V = 1e-20\n"},

		// Integer-valued floats must still be encoded as TOML floats.
		{"float64 integer value", struct{ V float64 }{20}, "V = 20.0\n"},
		{"float32 integer value", struct{ V float32 }{3}, "V = 3.0\n"},

		// Ordinary small floats keep their existing decimal representation.
		{"float64 decimal", struct{ V float64 }{0.1}, "V = 0.1\n"},
		{"float64 decimal fraction", struct{ V float64 }{1.5}, "V = 1.5\n"},
		{"float32 decimal", struct{ V float32 }{0.1}, "V = 0.1\n"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			have, err := Marshal(tt.in)
			if err != nil {
				t.Fatal(err)
			}
			if string(have) != tt.want {
				t.Errorf("\nhave: %q\nwant: %q", have, tt.want)
			}

			// Marshal and Encoder must agree.
			var buf strings.Builder
			if err := NewEncoder(&buf).Encode(tt.in); err != nil {
				t.Fatal(err)
			}
			if buf.String() != tt.want {
				t.Errorf("\nencoder have: %q\nwant: %q", buf.String(), tt.want)
			}
		})
	}
}

// TestEncodeFloatExponentNoTrailingDecimal confirms that values written in
// exponent notation never get a spurious ".0" appended.
func TestEncodeFloatExponentNoTrailingDecimal(t *testing.T) {
	vals := []any{
		struct{ V float64 }{1e100},
		struct{ V float64 }{1.5e-100},
		struct{ V float32 }{1e20},
		struct{ V float32 }{-1.5e-20},
	}

	for _, v := range vals {
		out, err := Marshal(v)
		if err != nil {
			t.Fatal(err)
		}
		s := strings.TrimSpace(string(out))
		val := s[strings.Index(s, "= ")+2:]
		if !strings.ContainsAny(val, "eE") {
			t.Errorf("expected exponent notation, got %q", val)
		}
		if strings.HasSuffix(val, ".0") || strings.Contains(val, ".0e") {
			t.Errorf("exponent notation should not contain a trailing \".0\": %q", val)
		}
	}
}

// TestEncodeFloatRoundTrip verifies that a value encoded and then decoded lands
// back on the exact original float32/float64 bit pattern.
func TestEncodeFloatRoundTrip(t *testing.T) {
	f64s := []float64{
		0, math.Copysign(0, -1), 1, 20, 100000, 1e6,
		1e100, -1e100, 1.5e100, 1e-100, 1.2345678901234567e100,
		0.1, 1.5, 3.141592653589793,
		math.MaxFloat64, math.SmallestNonzeroFloat64,
	}
	f32s := []float32{
		0, float32(math.Copysign(0, -1)), 1, 3, 100000, 1e6,
		1e20, -1e20, 1.5e20, 1e30, 1e-20, 0.1, 1.5,
		float32(math.SmallestNonzeroFloat32),
	}

	check := func(t *testing.T, in, out any) {
		t.Helper()
		data, err := Marshal(in)
		if err != nil {
			t.Fatal(err)
		}
		if _, err := Decode(string(data), out); err != nil {
			t.Fatalf("decode %q: %s", data, err)
		}
	}

	for _, f := range f64s {
		in := struct{ V float64 }{f}
		var out struct{ V float64 }
		check(t, in, &out)
		if math.Float64bits(in.V) != math.Float64bits(out.V) {
			t.Errorf("float64 round-trip: %v (%x) -> %v (%x)",
				in.V, math.Float64bits(in.V), out.V, math.Float64bits(out.V))
		}
	}

	for _, f := range f32s {
		in := struct{ V float32 }{f}
		var out struct{ V float32 }
		check(t, in, &out)
		if math.Float32bits(in.V) != math.Float32bits(out.V) {
			t.Errorf("float32 round-trip: %v (%x) -> %v (%x)",
				in.V, math.Float32bits(in.V), out.V, math.Float32bits(out.V))
		}
	}
}

// TestEncodeFloatExponentReadIn verifies that a large value read in exponent
// notation is re-encoded in a valid exponent form.
func TestEncodeFloatExponentReadIn(t *testing.T) {
	var v map[string]any
	if _, err := Decode("x = 1e+100", &v); err != nil {
		t.Fatal(err)
	}

	out, err := Marshal(v)
	if err != nil {
		t.Fatal(err)
	}
	if want := "x = 1e+100\n"; string(out) != want {
		t.Errorf("\nhave: %q\nwant: %q", out, want)
	}

	// Also make sure it stays a float64 and round-trips exactly.
	if f, ok := v["x"].(float64); !ok || f != 1e100 {
		t.Errorf("decoded value is %T %v, want float64 1e100", v["x"], v["x"])
	}
}
