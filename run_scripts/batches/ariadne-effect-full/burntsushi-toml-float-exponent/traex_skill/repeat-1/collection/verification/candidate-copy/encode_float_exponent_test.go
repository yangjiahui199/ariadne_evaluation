package toml_test

import (
	"bytes"
	"math"
	"testing"

	toml "github.com/BurntSushi/toml"
)

// TestEncodeFloatExponent verifies that the public Marshal and Encoder entry
// points emit legal, compact exponent notation for very large and very small
// finite floats, while keeping the existing fixed-point representation for
// ordinary small floats and for integer-valued floats.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		name string
		in   any
		want string
	}{
		{"float64 large positive", float64(1e21), "v = 1e+21\n"},
		{"float64 large negative", float64(-1e21), "v = -1e+21\n"},
		{"float64 very large", float64(1e100), "v = 1e+100\n"},
		{"float64 small positive", float64(1e-7), "v = 1e-07\n"},
		{"float64 very small", float64(6.626e-34), "v = 6.626e-34\n"},
		{"float64 multi-digit significand", float64(1.2345678912345679e8), "v = 1.2345678912345679e+08\n"},
		{"float32 large positive", float32(1e10), "v = 1e+10\n"},
		{"float32 large negative", float32(-1e10), "v = -1e+10\n"},
		{"float32 small positive", float32(1e-6), "v = 1e-06\n"},
		{"float32 multi-digit significand", float32(1.5e10), "v = 1.5e+10\n"},
		{"integer-valued float64", float64(1), "v = 1.0\n"},
		{"integer-valued float32", float32(2), "v = 2.0\n"},
		{"small float64 unchanged", float64(2.5), "v = 2.5\n"},
		{"small float32 unchanged", float32(1.5), "v = 1.5\n"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			t.Run("Marshal", func(t *testing.T) {
				b, err := toml.Marshal(map[string]any{"v": tt.in})
				if err != nil {
					t.Fatalf("Marshal: %v", err)
				}
				if string(b) != tt.want {
					t.Errorf("Marshal output = %q, want %q", b, tt.want)
				}
			})
			t.Run("Encoder", func(t *testing.T) {
				var buf bytes.Buffer
				if err := toml.NewEncoder(&buf).Encode(map[string]any{"v": tt.in}); err != nil {
					t.Fatalf("Encoder: %v", err)
				}
				if buf.String() != tt.want {
					t.Errorf("Encoder output = %q, want %q", buf.String(), tt.want)
				}
			})
		})
	}
}

// TestFloatExponentRoundTrip verifies that exponent-formatted output decodes
// back to the original bit-exact float32 or float64 value.
func TestFloatExponentRoundTrip(t *testing.T) {
	type doc32 struct {
		V float32
	}
	type doc64 struct {
		V float64
	}

	float32s := []float32{
		1e10, -1e10, 1e-6, 1.5e10, 3.1415927, 1e38,
	}
	for _, in := range float32s {
		b, err := toml.Marshal(map[string]any{"v": in})
		if err != nil {
			t.Fatalf("Marshal(float32 %v): %v", in, err)
		}
		var out doc32
		if err := toml.Unmarshal(b, &out); err != nil {
			t.Fatalf("Unmarshal(float32 %v): %v\n%s", in, err, b)
		}
		if math.Float32bits(out.V) != math.Float32bits(in) {
			t.Errorf("float32 %v round-trip: got %v (%08x), want %v (%08x)",
				in, out.V, math.Float32bits(out.V), in, math.Float32bits(in))
		}
	}

	float64s := []float64{
		1e21, -1e21, 1e-7, 6.626e-34, 1.2345678912345679e8,
		math.MaxFloat64, math.SmallestNonzeroFloat64, 1e100, -1e-100, 3.141592653589793,
	}
	for _, in := range float64s {
		b, err := toml.Marshal(map[string]any{"v": in})
		if err != nil {
			t.Fatalf("Marshal(float64 %v): %v", in, err)
		}
		var out doc64
		if err := toml.Unmarshal(b, &out); err != nil {
			t.Fatalf("Unmarshal(float64 %v): %v\n%s", in, err, b)
		}
		if math.Float64bits(out.V) != math.Float64bits(in) {
			t.Errorf("float64 %v round-trip: got %v (%016x), want %v (%016x)",
				in, out.V, math.Float64bits(out.V), in, math.Float64bits(in))
		}
	}
}

// TestFloatExponentRoundTripReEncode verifies that a large value read in
// exponent form re-encodes using a legal exponent form (without an appended
// ".0").
func TestFloatExponentRoundTripReEncode(t *testing.T) {
	tests := []string{
		"v = 1e+21\n",
		"v = 6.626e-34\n",
		"v = -1e+21\n",
	}
	for _, doc := range tests {
		var m map[string]any
		if err := toml.Unmarshal([]byte(doc), &m); err != nil {
			t.Fatalf("Unmarshal(%q): %v", doc, err)
		}
		b, err := toml.Marshal(m)
		if err != nil {
			t.Fatalf("Marshal(%q): %v", doc, err)
		}
		if string(b) != doc {
			t.Errorf("re-encoded %q, want %q", b, doc)
		}
	}
}

// TestEncodeFloatSpecialValues verifies inf and nan semantics are unchanged.
func TestEncodeFloatSpecialValues(t *testing.T) {
	tests := []struct {
		in   any
		want string
	}{
		{math.Inf(1), "v = inf\n"},
		{math.Inf(-1), "v = -inf\n"},
		{float32(math.Inf(1)), "v = inf\n"},
		{float32(math.Inf(-1)), "v = -inf\n"},
		{math.NaN(), "v = nan\n"},
		{float32(math.NaN()), "v = nan\n"},
	}
	for _, tt := range tests {
		b, err := toml.Marshal(map[string]any{"v": tt.in})
		if err != nil {
			t.Fatalf("Marshal(%v): %v", tt.in, err)
		}
		if string(b) != tt.want {
			t.Errorf("Marshal(%v) = %q, want %q", tt.in, b, tt.want)
		}
	}
}
