package uuid

import (
    "strings"
    "testing"
)

const benchmarkUUID = "f81d4fae-7dec-11d0-a765-00a0c91e6bf6"

func TestBenchmarkFromString(t *testing.T) {
    want, err := FromString(benchmarkUUID)
    if err != nil { t.Fatal(err) }
    for _, prefix := range []string{"UrN:UUID:", "URN:uUiD:", "uRN:Uuid:", "urn:uuid:"} {
        got, err := FromString(prefix + strings.ToUpper(benchmarkUUID))
        if err != nil || got != want { t.Errorf("%q: got %v, %v", prefix, got, err) }
    }
}

func TestBenchmarkUnmarshalText(t *testing.T) {
    var got UUID
    for _, prefix := range []string{"URN:uuid:", "urn:UUID:", "uRn:UuId:"} {
        if err := got.UnmarshalText([]byte(prefix + benchmarkUUID)); err != nil || got.String() != benchmarkUUID {
            t.Errorf("%q: got %v, %v", prefix, got, err)
        }
    }
}

func TestBenchmarkRejectInvalid(t *testing.T) {
    for _, input := range []string{"URN:GUID:" + benchmarkUUID, "URN-UUID:" + benchmarkUUID, "URN:UUID:" + benchmarkUUID[:35], "URN:UUID:g" + benchmarkUUID[1:]} {
        if _, err := FromString(input); err == nil { t.Errorf("accepted %q", input) }
        var got UUID
        if err := got.UnmarshalText([]byte(input)); err == nil { t.Errorf("unmarshaled %q", input) }
    }
}

func TestBenchmarkKeepLegacy(t *testing.T) {
    for _, input := range []string{benchmarkUUID, "urn:uuid:" + benchmarkUUID, "{" + benchmarkUUID + "}"} {
        if got, err := FromString(input); err != nil || got.String() != benchmarkUUID { t.Fatalf("%q: %v, %v", input, got, err) }
    }
}
