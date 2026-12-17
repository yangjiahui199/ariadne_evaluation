package pflag

import (
    "net"
    "reflect"
    "testing"
)

func benchmarkCidrFlag(t *testing.T) (SliceValue, *[]net.IPNet) {
    t.Helper()
    flags := NewFlagSet("bench-cidrs", ContinueOnError)
    var bound []net.IPNet
    flags.IPNetSliceVar(&bound, "networks", nil, "networks")
    value, ok := flags.Lookup("networks").Value.(SliceValue)
    if !ok {
        t.Fatal("IPNetSlice value does not implement SliceValue")
    }
    if err := flags.Parse([]string{"--networks=198.51.100.8/24,2001:db8:5::ab/64"}); err != nil {
        t.Fatal(err)
    }
    if got := value.GetSlice(); !reflect.DeepEqual(got, []string{"198.51.100.0/24", "2001:db8:5::/64"}) {
        t.Fatalf("old syntax parsed to %v", got)
    }
    return value, &bound
}

func TestBenchmarkInterface(t *testing.T) {
    benchmarkCidrFlag(t)
}

func TestBenchmarkAppend(t *testing.T) {
    value, bound := benchmarkCidrFlag(t)
    if err := value.Append(" 203.0.113.53/25 "); err != nil { t.Fatal(err) }
    if err := value.Append("2001:db8:9::4/48"); err != nil { t.Fatal(err) }
    want := []string{"198.51.100.0/24", "2001:db8:5::/64", "203.0.113.0/25", "2001:db8:9::/48"}
    if got := value.GetSlice(); !reflect.DeepEqual(got, want) || len(*bound) != len(want) { t.Fatalf("got %v; want %v", got, want) }
}

func TestBenchmarkReplaceAndEmpty(t *testing.T) {
    value, bound := benchmarkCidrFlag(t)
    if err := value.Replace([]string{" 2001:db8:3::2/48 ", "192.0.2.67/26"}); err != nil { t.Fatal(err) }
    if out := value.GetSlice(); !reflect.DeepEqual(out, []string{"2001:db8:3::/48", "192.0.2.64/26"}) { t.Fatal(out) }
    if err := value.Replace(nil); err != nil || len(*bound) != 0 || len(value.GetSlice()) != 0 { t.Fatalf("clear: %v, %v", err, *bound) }
}

func TestBenchmarkAtomicErrors(t *testing.T) {
    value, _ := benchmarkCidrFlag(t)
    before := append([]string(nil), value.GetSlice()...)
    if err := value.Append("192.0.2.1/99"); err == nil { t.Fatal("invalid append accepted") }
    if got := value.GetSlice(); !reflect.DeepEqual(got, before) { t.Fatalf("append mutated %v", got) }
    if err := value.Replace([]string{"2001:db8:4::/48", "garbage"}); err == nil { t.Fatal("invalid replace accepted") }
    if got := value.GetSlice(); !reflect.DeepEqual(got, before) { t.Fatalf("replace mutated %v", got) }
}
