package toml

import (
    "bytes"
    "math"
    "strings"
    "testing"
)

func TestBenchmarkFloat64Exponent(t *testing.T) {
    for _, n := range []float64{7.25e31, -3.7e26, 4.5e-22} {
        input := struct{ Number float64 }{n}
        out, err := Marshal(input)
        if err != nil { t.Fatal(err) }
        if !strings.ContainsAny(string(out), "eE") || strings.HasSuffix(strings.TrimSpace(string(out)), ".0") {
            t.Errorf("expected exponent for %g, got %q", n, out)
        }
        var got struct{ Number float64 }
        if _, err := Decode(string(out), &got); err != nil || got.Number != n { t.Errorf("decoded %g; want %g: %v", got.Number, n, err) }
    }
}

func TestBenchmarkFloat32Encoder(t *testing.T) {
    for _, n := range []float32{1.25e22, -7.5e-19} {
        var out bytes.Buffer
        if err := NewEncoder(&out).Encode(struct{ Value float32 }{n}); err != nil { t.Fatal(err) }
        if !strings.ContainsAny(out.String(), "eE") || !strings.Contains(out.String(), "e+") && !strings.Contains(out.String(), "e-") { t.Errorf("expected exponent for %g, got %q", n, out.String()) }
        var got struct{ Value float32 }
        if _, err := Decode(out.String(), &got); err != nil || math.Float32bits(got.Value) != math.Float32bits(n) { t.Errorf("decoded %g; want %g: %v", got.Value, n, err) }
    }
}

func TestBenchmarkFloatTypeCompat(t *testing.T) {
    data := map[string]float64{"finite": 4, "small": 0.125, "posinf": math.Inf(1), "neginf": math.Inf(-1), "nan": math.NaN()}
    encoded, err := Marshal(data)
    if err != nil { t.Fatal(err) }
    var decoded map[string]any
    if _, err := Decode(string(encoded), &decoded); err != nil { t.Fatal(err) }
    if decoded["finite"] != float64(4) || decoded["small"] != float64(0.125) { t.Fatalf("non-exponent type drift: %v", decoded) }
    if !math.IsInf(decoded["posinf"].(float64), 1) || !math.IsInf(decoded["neginf"].(float64), -1) || !math.IsNaN(decoded["nan"].(float64)) { t.Fatal(decoded) }
}

func TestBenchmarkDecodeEncodeRoundtrip(t *testing.T) {
    var decoded struct{ Reading float64 }
    if _, err := Decode("Reading = 6.5e+23\n", &decoded); err != nil { t.Fatal(err) }
    encoded, err := Marshal(decoded)
    if err != nil { t.Fatal(err) }
    if !strings.Contains(string(encoded), "e+23") { t.Fatalf("lost exponent: %q", encoded) }
    var roundtrip struct{ Reading float64 }
    if _, err := Decode(string(encoded), &roundtrip); err != nil || roundtrip != decoded { t.Fatalf("%+v != %+v; %v", roundtrip, decoded, err) }
}
