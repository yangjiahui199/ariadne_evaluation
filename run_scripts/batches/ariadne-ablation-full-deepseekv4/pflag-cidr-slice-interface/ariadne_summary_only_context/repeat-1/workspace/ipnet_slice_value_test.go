package pflag

import (
	"net"
	"reflect"
	"testing"
)

func mustIPNet(t *testing.T, s string) net.IPNet {
	t.Helper()
	_, n, err := net.ParseCIDR(s)
	if err != nil {
		t.Fatalf("invalid CIDR %q: %v", s, err)
	}
	return *n
}

func TestIPNetSliceValueAsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := NewFlagSet("test", ContinueOnError)
	f.IPNetSliceVar(&cidrs, "cidrs", []net.IPNet{}, "cidr list")

	sv, ok := f.Lookup("cidrs").Value.(SliceValue)
	if !ok {
		t.Fatal("expected ipNetSliceValue to implement SliceValue")
	}

	if got := sv.GetSlice(); len(got) != 0 {
		t.Fatalf("expected empty GetSlice, got: %v", got)
	}
}

func TestIPNetSliceValueAppend(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	inputs := []string{
		"192.168.1.1/24",
		"fd00::2/64",
		" 10.0.0.1/8 ",
	}
	for _, in := range inputs {
		if err := value.Append(in); err != nil {
			t.Fatalf("Append(%q) returned error: %v", in, err)
		}
	}

	if len(cidrs) != len(inputs) {
		t.Fatalf("expected %d CIDRs, got %d: %v", len(inputs), len(cidrs), cidrs)
	}

	want := []string{"192.168.1.0/24", "fd00::/64", "10.0.0.0/8"}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected GetSlice: want %v, got %v", want, got)
	}
}

func TestIPNetSliceValueReplace(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue([]net.IPNet{mustIPNet(t, "192.168.1.1/24")}, &cidrs)

	replacement := []string{
		"fd00::2/64",
		" 203.0.113.1/24 ",
	}
	if err := value.Replace(replacement); err != nil {
		t.Fatalf("Replace returned error: %v", err)
	}

	want := []string{"fd00::/64", "203.0.113.0/24"}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected GetSlice after Replace: want %v, got %v", want, got)
	}
}

func TestIPNetSliceValueReplaceEmpty(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue([]net.IPNet{mustIPNet(t, "192.168.1.1/24")}, &cidrs)

	if err := value.Replace([]string{}); err != nil {
		t.Fatalf("Replace([]) returned error: %v", err)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected empty slice after Replace([]), got: %v", cidrs)
	}
	if got := value.GetSlice(); len(got) != 0 {
		t.Fatalf("expected empty GetSlice, got: %v", got)
	}

	// nil input must also clear the current value.
	if err := value.Append("192.168.1.1/24"); err != nil {
		t.Fatalf("Append returned error: %v", err)
	}
	if err := value.Replace(nil); err != nil {
		t.Fatalf("Replace(nil) returned error: %v", err)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected empty slice after Replace(nil), got: %v", cidrs)
	}
}

func TestIPNetSliceValueRejectsInvalidCIDR(t *testing.T) {
	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			var cidrs []net.IPNet
			initial := []net.IPNet{mustIPNet(t, "192.0.2.1/32")}
			value := newIPNetSliceValue(initial, &cidrs)

			var err error
			if operation == "Append" {
				err = value.Append("not-a-cidr")
			} else {
				err = value.Replace([]string{"2001:db8::1/64", "bad"})
			}
			if err == nil {
				t.Fatal("expected an error for an invalid CIDR")
			}
			if len(cidrs) != 1 || !reflect.DeepEqual(cidrs[0], initial[0]) {
				t.Fatalf("invalid input changed the slice: %v", cidrs)
			}
		})
	}
}
