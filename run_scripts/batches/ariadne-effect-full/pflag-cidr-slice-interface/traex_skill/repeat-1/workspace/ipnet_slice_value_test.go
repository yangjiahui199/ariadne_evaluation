package pflag

import (
	"net"
	"reflect"
	"testing"
)

func mustCIDR(s string) net.IPNet {
	_, n, err := net.ParseCIDR(s)
	if err != nil {
		panic(err)
	}
	return *n
}

func TestIPNetSliceValueImplementsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := NewFlagSet("test", ContinueOnError)
	f.IPNetSliceVar(&cidrs, "cidrs", []net.IPNet{}, "Command separated list!")

	flag := f.Lookup("cidrs")
	if flag == nil {
		t.Fatal("expected flag cidrs to be registered")
	}
	if _, ok := flag.Value.(SliceValue); !ok {
		t.Fatalf("expected IPNetSlice flag Value to implement SliceValue, got %T", flag.Value)
	}
}

func TestIPNetSliceValueAppend(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	if err := value.Append(" 192.168.1.1/24 "); err != nil {
		t.Fatal(err)
	}
	if err := value.Append("fd00::1/64"); err != nil {
		t.Fatal(err)
	}

	want := []string{"192.168.1.0/24", "fd00::/64"}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected GetSlice: got %v want %v", got, want)
	}
	if len(cidrs) != 2 || cidrs[0].String() != want[0] || cidrs[1].String() != want[1] {
		t.Fatalf("unexpected stored CIDRs: %v", cidrs)
	}
}

func TestIPNetSliceValueReplace(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue([]net.IPNet{mustCIDR("10.0.0.1/8")}, &cidrs)

	if err := value.Replace([]string{" 192.168.1.1/24 ", " 2001:db8::1/48 "}); err != nil {
		t.Fatal(err)
	}

	want := []string{"192.168.1.0/24", "2001:db8::/48"}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected replacement GetSlice: got %v want %v", got, want)
	}
	if len(cidrs) != 2 || cidrs[0].String() != want[0] || cidrs[1].String() != want[1] {
		t.Fatalf("unexpected replacement CIDRs: %v", cidrs)
	}

	if err := value.Replace([]string{}); err != nil {
		t.Fatal(err)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected empty slice after empty Replace, got %v", cidrs)
	}
	if got := value.GetSlice(); len(got) != 0 {
		t.Fatalf("expected empty GetSlice, got %v", got)
	}
}

func TestIPNetSliceValueRejectsInvalidCIDRs(t *testing.T) {
	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			var cidrs []net.IPNet
			value := newIPNetSliceValue([]net.IPNet{mustCIDR("192.0.2.1/24")}, &cidrs)
			var err error
			if operation == "Append" {
				err = value.Append("not-a-cidr")
			} else {
				err = value.Replace([]string{"2001:db8::1/48", "not-a-cidr"})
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
