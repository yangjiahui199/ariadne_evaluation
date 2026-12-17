package pflag

import (
	"net"
	"testing"
)

func TestIPNetSliceAsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)

	f.VisitAll(func(f *Flag) {
		if _, ok := f.Value.(SliceValue); !ok {
			t.Fatalf("expected flag value to implement SliceValue, got %T", f.Value)
		}
	})
}

func TestIPNetSliceValueAppendAndReplace(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	// Append accepts IPv4 and IPv6 CIDR, trims whitespace and normalizes the
	// network address, preserving input order.
	if err := value.Append(" 192.168.1.1/16 "); err != nil {
		t.Fatal(err)
	}
	if err := value.Append("fd00::/64"); err != nil {
		t.Fatal(err)
	}
	got := value.GetSlice()
	want := []string{"192.168.0.0/16", "fd00::/64"}
	if len(got) != len(want) {
		t.Fatalf("expected GetSlice to return %v, got %v", want, got)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("expected GetSlice to return %v, got %v", want, got)
		}
	}

	// Replace overwrites all values, in the provided order, normalized.
	if err := value.Replace([]string{" 10.0.0.1/8 ", "2001:db8::1/128"}); err != nil {
		t.Fatal(err)
	}
	got = value.GetSlice()
	want = []string{"10.0.0.0/8", "2001:db8::1/128"}
	if len(got) != len(want) {
		t.Fatalf("expected GetSlice to return %v, got %v", want, got)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("expected GetSlice to return %v, got %v", want, got)
		}
	}
}

func TestIPNetSliceValueReplaceClearsEmpty(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue([]net.IPNet{
		getCIDR(net.ParseCIDR("192.168.1.1/16")),
	}, &cidrs)

	if err := value.Replace([]string{}); err != nil {
		t.Fatal(err)
	}
	if got := value.GetSlice(); len(got) != 0 {
		t.Fatalf("expected GetSlice to be empty, got %v", got)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected underlying slice to be empty, got %v", cidrs)
	}
}

func TestIPNetSliceValueRejectsInvalidCIDRs(t *testing.T) {
	initial := []net.IPNet{
		getCIDR(net.ParseCIDR("192.0.2.1/24")),
	}

	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			var cidrs []net.IPNet
			value := newIPNetSliceValue(initial, &cidrs)
			var err error
			if operation == "Append" {
				err = value.Append("not-a-cidr")
			} else {
				err = value.Replace([]string{"2001:db8::/64", "not-a-cidr"})
			}
			if err == nil {
				t.Error("expected an error for an invalid CIDR")
			}
			if len(cidrs) != len(initial) || !equalCIDR(cidrs[0], initial[0]) {
				t.Errorf("invalid input changed the slice: %v", cidrs)
			}
		})
	}
}
