package pflag

import (
	"net"
	"reflect"
	"testing"
)

func TestIPNetSliceAsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)

	if err := f.Parse([]string{"--cidrs=192.168.1.1/24,fd00::/64"}); err != nil {
		t.Fatal("expected no error; got", err)
	}

	var found SliceValue
	f.VisitAll(func(f *Flag) {
		if val, ok := f.Value.(SliceValue); ok {
			found = val
		}
	})
	if found == nil {
		t.Fatal("expected IPNetSlice flag Value to implement SliceValue")
	}

	if err := found.Replace([]string{"10.0.0.1/16"}); err != nil {
		t.Fatal(err)
	}
	if len(cidrs) != 1 || cidrs[0].String() != "10.0.0.0/16" {
		t.Fatalf("expected cidrs to be overwritten with 10.0.0.0/16, but got: %v", cidrs)
	}
}

func TestIPNetSliceValueAppend(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	if err := value.Append(" 192.168.1.1/24 "); err != nil {
		t.Fatal(err)
	}
	if err := value.Append("2001:db8::1/32"); err != nil {
		t.Fatal(err)
	}

	got := value.GetSlice()
	want := []string{"192.168.1.0/24", "2001:db8::/32"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected appended CIDRs: got %v want %v", got, want)
	}
}

func TestIPNetSliceValueReplaceAndGetSlice(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	if err := value.Replace([]string{" 10.0.0.1/16 ", "fd00:0:0:0:0:0:0:2/64"}); err != nil {
		t.Fatal(err)
	}

	got := value.GetSlice()
	want := []string{"10.0.0.0/16", "fd00::/64"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected replaced CIDRs: got %v want %v", got, want)
	}
}

func TestIPNetSliceValueReplaceEmptyClears(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue([]net.IPNet{mustParseCIDR(t, "192.168.1.1/24")}, &cidrs)

	if err := value.Replace([]string{}); err != nil {
		t.Fatal(err)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected empty replacement to clear the slice, got: %v", cidrs)
	}
	if got := value.GetSlice(); len(got) != 0 {
		t.Fatalf("expected empty GetSlice, got: %v", got)
	}
}

func TestIPNetSliceValueRejectsInvalidCIDR(t *testing.T) {
	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			var cidrs []net.IPNet
			value := newIPNetSliceValue([]net.IPNet{mustParseCIDR(t, "192.0.2.1/24")}, &cidrs)

			var err error
			if operation == "Append" {
				err = value.Append("not-a-cidr")
			} else {
				err = value.Replace([]string{"2001:db8::1/32", "not-a-cidr"})
			}
			if err == nil {
				t.Error("expected an error for an invalid CIDR")
			}
			if len(cidrs) != 1 || cidrs[0].String() != "192.0.2.0/24" {
				t.Errorf("invalid input changed the slice: %v", cidrs)
			}
		})
	}
}

func mustParseCIDR(t *testing.T, s string) net.IPNet {
	t.Helper()
	_, n, err := net.ParseCIDR(s)
	if err != nil {
		t.Fatalf("invalid CIDR %q: %v", s, err)
	}
	return *n
}
