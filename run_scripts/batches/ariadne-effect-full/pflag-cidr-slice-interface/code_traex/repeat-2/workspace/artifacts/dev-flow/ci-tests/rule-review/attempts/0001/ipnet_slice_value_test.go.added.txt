package pflag

import (
	"fmt"
	"net"
	"testing"
)

func TestIPNetSliceAsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)

	in := []string{"192.168.1.1/24", "fd00::/64"}
	arg1 := fmt.Sprintf("--cidrs=%s", in[0])
	arg2 := fmt.Sprintf("--cidrs=%s", in[1])
	if err := f.Parse([]string{arg1, arg2}); err != nil {
		t.Fatal("expected no error; got", err)
	}

	flag := f.Lookup("cidrs")
	if flag == nil {
		t.Fatal("expected flag cidrs to be present")
	}
	sv, ok := flag.Value.(SliceValue)
	if !ok {
		t.Fatalf("expected flag.Value to implement SliceValue, got %T", flag.Value)
	}

	if err := sv.Replace([]string{"10.0.0.1/8"}); err != nil {
		t.Fatal(err)
	}
	if len(cidrs) != 1 || cidrs[0].String() != "10.0.0.0/8" {
		t.Fatalf("expected cidrs to be overwritten with '10.0.0.0/8', but got: %v", cidrs)
	}
}

func TestIPNetSliceValueAppendAndReplace(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	if err := value.Append(" 192.168.1.1/24 "); err != nil {
		t.Fatal(err)
	}
	if len(cidrs) != 1 || cidrs[0].String() != "192.168.1.0/24" {
		t.Fatalf("unexpected appended CIDRs: %v", cidrs)
	}

	if err := value.Append("fd00::/64"); err != nil {
		t.Fatal(err)
	}
	if len(cidrs) != 2 || cidrs[1].String() != "fd00::/64" {
		t.Fatalf("unexpected appended CIDRs: %v", cidrs)
	}

	got := value.GetSlice()
	want := []string{"192.168.1.0/24", "fd00::/64"}
	if len(got) != len(want) {
		t.Fatalf("unexpected GetSlice length: got %v, want %v", got, want)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("GetSlice order mismatch: got %v, want %v", got, want)
		}
	}

	if err := value.Replace([]string{" 10.0.0.1/8 ", "2001:db8::/32"}); err != nil {
		t.Fatal(err)
	}
	want = []string{"10.0.0.0/8", "2001:db8::/32"}
	got = value.GetSlice()
	if len(got) != len(want) {
		t.Fatalf("unexpected GetSlice length after Replace: got %v, want %v", got, want)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("Replace order mismatch: got %v, want %v", got, want)
		}
	}

	if err := value.Replace([]string{}); err != nil {
		t.Fatal(err)
	}
	if len(cidrs) != 0 || len(value.GetSlice()) != 0 {
		t.Fatalf("expected empty CIDRs after Replace([]), got: %v", cidrs)
	}
}

func TestIPNetSliceValueRejectsInvalidCIDRs(t *testing.T) {
	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			_, def, _ := net.ParseCIDR("192.0.2.0/24")
			var cidrs []net.IPNet
			value := newIPNetSliceValue([]net.IPNet{*def}, &cidrs)
			var err error
			if operation == "Append" {
				err = value.Append("not-a-cidr")
			} else {
				err = value.Replace([]string{"2001:db8::/32", "192.168.1.1"})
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
