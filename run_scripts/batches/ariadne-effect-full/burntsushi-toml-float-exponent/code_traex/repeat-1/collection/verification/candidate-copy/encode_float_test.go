package toml

import (
	"bytes"
	"math"
	"strings"
	"testing"
)

// marshalFloat marshals v through the public Marshal API and returns the
// trimmed TOML document.
func marshalFloat(t *testing.T, v any) string {
	t.Helper()
	b, err := Marshal(v)
	if err != nil {
		t.Fatalf("Marshal(%v) failed: %s", v, err)
	}
	return strings.TrimSpace(string(b))
}

// Large and small finite floats must use a legal TOML exponent form for both
// float32 and float64, positive and negative, with multi-digit significands.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		name string
		v    any
		want string
	}{
		{"float64 large positive", 1e100, "v = 1e+100"},
		{"float64 multi-digit significand", 6.02e23, "v = 6.02e+23"},
		{"float64 negative small", -1.5e-10, "v = -1.5e-10"},
		{"float64 smallest subnormal", math.SmallestNonzeroFloat64, "v = 5e-324"},
		{"float32 large positive", float32(1e30), "v = 1e+30"},
		{"float32 multi-digit significand", float32(6.02e23), "v = 6.02e+23"},
		{"float32 negative small", float32(-1.5e-10), "v = -1.5e-10"},
		{"float32 smallest subnormal", float32(math.SmallestNonzeroFloat32), "v = 1e-45"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if have := marshalFloat(t, map[string]any{"v": tt.v}); have != tt.want {
				t.Errorf("\nhave: %s\nwant: %s", have, tt.want)
			}
		})
	}
}

// Integer-valued floats must still be encoded as TOML floats (with a decimal
// point), never as TOML integers. Exponent forms must not gain a trailing ".0".
func TestEncodeFloatIntegerValued(t *testing.T) {
	tests := []struct {
		name string
		v    any
		want string
	}{
		{"float64 one", 1.0, "v = 1.0"},
		{"float64 hundred", 100.0, "v = 100.0"},
		{"float64 negative integer", -7.0, "v = -7.0"},
		{"float32 one", float32(1.0), "v = 1.0"},
		{"float32 hundred", float32(100.0), "v = 100.0"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if have := marshalFloat(t, map[string]any{"v": tt.v}); have != tt.want {
				t.Errorf("\nhave: %s\nwant: %s", have, tt.want)
			}
		})
	}

	// Exponent output must not carry a trailing ".0".
	have := marshalFloat(t, map[string]any{"v": 1e100})
	if strings.Contains(have, ".0") {
		t.Errorf("exponent form must not append .0: %q", have)
	}
}

// The public Marshal API must produce output that decodes back to the same
// float32 and float64 values (preserving each one's own precision).
func TestEncodeFloatRoundTrip(t *testing.T) {
	type doc struct {
		F32 float32 `toml:"f32"`
		F64 float64 `toml:"f64"`
	}
	inputs := []doc{
		{F32: float32(1e30), F64: 1e100},
		{F32: float32(6.02e23), F64: 6.02e23},
		{F32: float32(-1.5e-10), F64: -1.5e-10},
		{F32: float32(1.0), F64: 1.0},
		{F32: float32(100.0), F64: 100.0},
		{F32: float32(0.5), F64: 0.5},
	}
	for _, in := range inputs {
		b, err := Marshal(in)
		if err != nil {
			t.Fatalf("Marshal(%+v): %s", in, err)
		}
		var out doc
		if _, err := Decode(string(b), &out); err != nil {
			t.Fatalf("Decode(%q): %s", string(b), err)
		}
		if out.F32 != in.F32 {
			t.Errorf("float32 round trip mismatch: want %v, got %v (encoded %q)", in.F32, out.F32, string(b))
		}
		if out.F64 != in.F64 {
			t.Errorf("float64 round trip mismatch: want %v, got %v (encoded %q)", in.F64, out.F64, string(b))
		}
	}
}

// Values read from exponent-form TOML must re-encode keeping a legal exponent
// form, and still decode back to the same value.
func TestEncodeFloatExponentRoundTrip(t *testing.T) {
	var m map[string]any
	if _, err := Decode("v = 1e100\n", &m); err != nil {
		t.Fatal(err)
	}
	b, err := Marshal(m)
	if err != nil {
		t.Fatal(err)
	}
	got := strings.TrimSpace(string(b))
	if !strings.Contains(got, "e") {
		t.Errorf("re-encoded value lost exponent form: %q", got)
	}
	var m2 map[string]any
	if _, err := Decode(got, &m2); err != nil {
		t.Fatalf("re-encoded value %q does not decode: %s", got, err)
	}
	if m2["v"] != m["v"] {
		t.Errorf("value mismatch after re-encode: want %v, got %v", m["v"], m2["v"])
	}
}

// inf/nan special values keep their existing encoding semantics.
func TestEncodeFloatSpecial(t *testing.T) {
	tests := []struct {
		name string
		v    any
		want string
	}{
		{"inf", math.Inf(1), "v = inf"},
		{"negative inf", math.Inf(-1), "v = -inf"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if have := marshalFloat(t, map[string]any{"v": tt.v}); have != tt.want {
				t.Errorf("\nhave: %s\nwant: %s", have, tt.want)
			}
		})
	}
	if have := marshalFloat(t, map[string]any{"v": math.NaN()}); have != "v = nan" {
		t.Errorf("\nhave: %s\nwant: %s", have, "v = nan")
	}
}

// The public Encoder API must produce the same exponent form as Marshal.
func TestEncodeFloatEncoderPath(t *testing.T) {
	var buf bytes.Buffer
	if err := NewEncoder(&buf).Encode(map[string]any{"v": 1e100}); err != nil {
		t.Fatal(err)
	}
	if want := "v = 1e+100\n"; buf.String() != want {
		t.Errorf("\nhave: %q\nwant: %q", buf.String(), want)
	}
}
