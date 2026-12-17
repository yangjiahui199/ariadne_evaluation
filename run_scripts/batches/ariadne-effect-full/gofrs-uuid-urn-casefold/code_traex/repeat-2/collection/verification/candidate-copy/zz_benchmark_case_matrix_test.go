package uuid

import (
    "strings"
    "testing"
)

func TestBenchmarkAllASCIIPrefixCases(t *testing.T) {
    want, err := FromString(benchmarkUUID)
    if err != nil { t.Fatal(err) }
    var reused UUID
    for mask := 0; mask < 128; mask++ {
        prefix := []byte("urn:uuid:")
        bit := 0
        for i, c := range prefix {
            if c >= 'a' && c <= 'z' {
                if mask & (1 << bit) != 0 { prefix[i] = c - ('a' - 'A') }
                bit++
            }
        }
        for _, body := range []string{benchmarkUUID, strings.ToUpper(benchmarkUUID), strings.ReplaceAll(benchmarkUUID, "-", "")} {
            input := string(prefix) + body
            got, err := FromString(input)
            if err != nil || got != want || got.String() != benchmarkUUID { t.Fatalf("FromString %q: %v %v", input, got, err) }
            if err := reused.UnmarshalText([]byte(input)); err != nil || reused != want { t.Fatalf("UnmarshalText %q: %v %v", input, reused, err) }
        }
    }
}
