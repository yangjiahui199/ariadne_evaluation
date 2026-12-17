package toml

import (
	"bytes"
	"math"
	"strings"
	"testing"
)

// marshalFloat marshals v with both Marshal and Encoder and asserts that the
// two public entry points produce identical output. It returns the trimmed TOML.
func marshalFloat(t *testing.T, v any) string {
	t.Helper()

	got, err := Marshal(v)
	if err != nil {
		t.Fatalf("Marshal(%v) failed: %s", v, err)
	}

	var buf bytes.Buffer
	if err := NewEncoder(&buf).Encode(v); err != nil {
		t.Fatalf("Encoder.Encode(%v) failed: %s", v, err)
	}
	if buf.String() != string(got) {
		t.Fatalf("Marshal and Encoder disagree for %v:\nMarshal: %q\nEncoder: %q",
			v, string(got), buf.String())
	}

	return strings.TrimSpace(string(got))
}

func TestEncodeFloatExponentFormat(t *testing.T) {
	tests := []struct {
		name string
		in   any
		want string
	}{
		{"float64 large positive", struct{ V float64 }{1e300}, "V = 1e+300"},
		{"float64 large negative", struct{ V float64 }{-1e300}, "V = -1e+300"},
		{"float64 small positive", struct{ V float64 }{1e-300}, "V = 1e-300"},
		{"float64 small negative", struct{ V float64 }{-1e-300}, "V = -1e-300"},
		{"float64 many digits large", struct{ V float64 }{1.2345678901234567e300}, "V = 1.2345678901234567e+300"},
		{"float32 large positive", struct{ V float32 }{3.4e38}, "V = 3.4e+38"},
		{"float32 large negative", struct{ V float32 }{-3.4e38}, "V = -3.4e+38"},
		{"float32 subnormal", struct{ V float32 }{1.4e-45}, "V = 1e-45"},
		{"float32 many digits large", struct{ V float32 }{1.2345678e38}, "V = 1.2345678e+38"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := marshalFloat(t, tt.in); got != tt.want {
				t.Errorf("wrong output:\nwant: %q\nhave: %q", tt.want, got)
			}
		})
	}
}

// Exponent forms are already valid TOML floats and must not get a ".0" glued
// on, which would make "1e+300.0" (invalid per the float grammar intent).
func TestEncodeFloatExponentNoTrailingDotZero(t *testing.T) {
	for _, v := range []any{
		struct{ V float64 }{1e300},
		struct{ V float64 }{-1e300},
		struct{ V float64 }{1e-300},
		struct{ V float32 }{3.4e38},
		struct{ V float32 }{1.4e-45},
	} {
		got := marshalFloat(t, v)
		if strings.Contains(got, ".0") {
			t.Errorf("output %q unexpectedly contains .0", got)
		}
	}
}

func TestEncodeFloatIntegerValued(t *testing.T) {
	tests := []struct {
		name string
		in   any
		want string
	}{
		{"float64 two", struct{ V float64 }{2.0}, "V = 2.0"},
		{"float64 negative two", struct{ V float64 }{-2.0}, "V = -2.0"},
		{"float32 two", struct{ V float32 }{2.0}, "V = 2.0"},
		{"float64 million", struct{ V float64 }{1000000.0}, "V = 1e+06"},
		{"float32 million", struct{ V float32 }{1000000.0}, "V = 1e+06"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got := marshalFloat(t, tt.in)
			if got != tt.want {
				t.Errorf("wrong output:\nwant: %q\nhave: %q", tt.want, got)
			}
			// Must remain a TOML float, never a bare integer.
			if !strings.Contains(got, ".") && !strings.Contains(got, "e") && !strings.Contains(got, "E") {
				t.Errorf("output %q looks like an integer, not a float", got)
			}
		})
	}
}

func TestEncodeFloatRoundtrip(t *testing.T) {
	type f32v struct{ V float32 }
	type f64v struct{ V float64 }

	f32s := []float32{
		3.4e38, -3.4e38,
		1.4e-45, -1.4e-45,
		1.2345678e38, -1.2345678e38,
		float32(math.SmallestNonzeroFloat32),
		0.1, 1.5, 2.5, -2.5,
	}
	for _, v := range f32s {
		b, err := Marshal(f32v{v})
		if err != nil {
			t.Fatalf("Marshal(float32 %v) failed: %s", v, err)
		}
		var out f32v
		if _, err := Decode(string(b), &out); err != nil {
			t.Fatalf("Decode(%q) failed: %s", string(b), err)
		}
		if out.V != v {
			t.Errorf("float32 roundtrip mismatch:\ninput: %v (%x)\noutput: %v (%x)\ntoml: %q",
				v, math.Float32bits(v), out.V, math.Float32bits(out.V), string(b))
		}
	}

	f64s := []float64{
		1e300, -1e300,
		1e-300, -1e-300,
		1.2345678901234567e300, -1.2345678901234567e-300,
		math.MaxFloat64, math.SmallestNonzeroFloat64,
		0.1, 1.5, 2.5, -2.5, math.Pi,
		123456789.123456789, -123456789.123456789,
	}
	for _, v := range f64s {
		b, err := Marshal(f64v{v})
		if err != nil {
			t.Fatalf("Marshal(float64 %v) failed: %s", v, err)
		}
		var out f64v
		if _, err := Decode(string(b), &out); err != nil {
			t.Fatalf("Decode(%q) failed: %s", string(b), err)
		}
		if out.V != v {
			t.Errorf("float64 roundtrip mismatch:\ninput: %v (%x)\noutput: %v (%x)\ntoml: %q",
				v, math.Float64bits(v), out.V, math.Float64bits(out.V), string(b))
		}
	}
}

// A large value read in from exponent form must re-encode as a valid exponent
// form rather than an unwieldy decimal expansion.
func TestEncodeFloatReencodeExponent(t *testing.T) {
	var m map[string]any
	if _, err := Decode("v = 1e300", &m); err != nil {
		t.Fatal(err)
	}

	got := marshalFloat(t, m)
	if got != "v = 1e+300" {
		t.Errorf("re-encoded exponent form:\nwant: %q\nhave: %q", "v = 1e+300", got)
	}
}

// Special values and small existing floats keep their previous semantics.
func TestEncodeFloatSpecialAndSmallSemantics(t *testing.T) {
	tests := []struct {
		name string
		in   any
		want string
	}{
		{"float64 nan", struct{ V float64 }{math.NaN()}, "V = nan"},
		{"float64 negative nan", struct{ V float64 }{math.Copysign(math.NaN(), -1)}, "V = -nan"},
		{"float64 inf", struct{ V float64 }{math.Inf(1)}, "V = inf"},
		{"float64 negative inf", struct{ V float64 }{math.Inf(-1)}, "V = -inf"},
		{"float32 nan", struct{ V float32 }{float32(math.NaN())}, "V = nan"},
		{"float32 inf", struct{ V float32 }{float32(math.Inf(1))}, "V = inf"},
		{"float32 negative inf", struct{ V float32 }{float32(math.Inf(-1))}, "V = -inf"},
		{"float64 1.5", struct{ V float64 }{1.5}, "V = 1.5"},
		{"float64 2.5", struct{ V float64 }{2.5}, "V = 2.5"},
		{"float64 0.1", struct{ V float64 }{0.1}, "V = 0.1"},
		{"float32 1.5", struct{ V float32 }{1.5}, "V = 1.5"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := marshalFloat(t, tt.in); got != tt.want {
				t.Errorf("wrong output:\nwant: %q\nhave: %q", tt.want, got)
			}
		})
	}
}
