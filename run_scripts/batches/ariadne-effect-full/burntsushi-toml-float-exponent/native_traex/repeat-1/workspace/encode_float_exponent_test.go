package toml

import (
	"bytes"
	"math"
	"strings"
	"testing"
)

// TestEncodeFloatExponent checks that very large and very small finite floats
// are encoded with a valid, compact exponent form instead of a long fixed-point
// representation, while ordinary floats keep their existing representation.
func TestEncodeFloatExponent(t *testing.T) {
	tests := []struct {
		name  string
		input any
		want  string
	}{
		{"float64 large", 1e21, "1e+21"},
		{"float64 negative large", -1e21, "-1e+21"},
		{"float64 small", 1e-10, "1e-10"},
		{"float64 negative small", -1e-10, "-1e-10"},
		{"float64 multi-digit", 1.23456789e8, "1.23456789e+08"},
		{"float64 max", math.MaxFloat64, "1.7976931348623157e+308"},
		{"float64 smallest nonzero", math.SmallestNonzeroFloat64, "5e-324"},
		{"float32 large", float32(1e21), "1e+21"},
		{"float32 negative", float32(-1.5e-7), "-1.5e-07"},
		{"float32 small", float32(1e-10), "1e-10"},
		{"float32 multi-digit", float32(1.2345678e7), "1.2345678e+07"},
		{"integer-valued float64", 3.0, "3.0"},
		{"negative integer-valued float64", -3.0, "-3.0"},
		{"integer-valued float32", float32(3), "3.0"},
		{"ordinary small float", 0.1, "0.1"},
		{"ordinary float", 1.5, "1.5"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var buf bytes.Buffer
			if err := NewEncoder(&buf).Encode(struct{ X any }{tt.input}); err != nil {
				t.Fatal(err)
			}

			got := buf.String()
			want := "X = " + tt.want + "\n"
			if got != want {
				t.Errorf("encode %v (%T)\nhave: %q\nwant: %q", tt.input, tt.input, got, want)
			}

			// Exponent forms must be valid TOML floats without an extra ".0".
			if strings.ContainsAny(tt.want, "eE") && strings.Contains(got, ".0") {
				t.Errorf("exponent output %q unexpectedly contains \".0\"", got)
			}
		})
	}
}

// TestEncodeFloatExponentRoundtrip verifies that decoding an encoded float
// returns the exact original float32 or float64 value.
func TestEncodeFloatExponentRoundtrip(t *testing.T) {
	floats64 := []float64{
		1e21, -1e21, 1e-10, -1e-10, 1.23456789e8, 3.0, -3.0, 0.1, 1.5,
		6.626e-34, 5e22, 3e2, math.Pi, math.MaxFloat64,
		math.SmallestNonzeroFloat64, 5e-324,
	}
	for _, v := range floats64 {
		b, err := Marshal(struct{ X float64 }{v})
		if err != nil {
			t.Fatalf("marshal %v: %v", v, err)
		}
		var got struct{ X float64 }
		if _, err := Decode(string(b), &got); err != nil {
			t.Fatalf("decode %q: %v", b, err)
		}
		if got.X != v {
			t.Errorf("float64 roundtrip %v: got %v (%q)", v, got.X, b)
		}
	}

	floats32 := []float32{
		1e21, -1e21, 1e-10, -1e-10, 1.2345678e7, 3.0, -3.0, 0.1, 1.5,
		3.14e2, 6.626e-30, 1e-45, math.SmallestNonzeroFloat32,
	}
	for _, v := range floats32 {
		b, err := Marshal(struct{ X float32 }{v})
		if err != nil {
			t.Fatalf("marshal %v: %v", v, err)
		}
		var got struct{ X float32 }
		if _, err := Decode(string(b), &got); err != nil {
			t.Fatalf("decode %q: %v", b, err)
		}
		if got.X != v {
			t.Errorf("float32 roundtrip %v: got %v (%q)", v, got.X, b)
		}
	}
}

// TestEncodeFloatExponentReencode verifies that a large value read from an
// exponent form is re-encoded with a legal exponent form.
func TestEncodeFloatExponentReencode(t *testing.T) {
	var m map[string]any
	if _, err := Decode("x = 1e21\ny = -3.14e-8\n", &m); err != nil {
		t.Fatal(err)
	}

	b, err := Marshal(m)
	if err != nil {
		t.Fatal(err)
	}

	want := "x = 1e+21\ny = -3.14e-08\n"
	if string(b) != want {
		t.Errorf("re-encode exponent input\nhave: %q\nwant: %q", b, want)
	}
}
