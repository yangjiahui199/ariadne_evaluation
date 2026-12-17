package pflag

import (
	"net"
	"reflect"
	"testing"
)

func TestIPNetSAsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)

	in := []string{"192.168.1.1/24", "fd00:0:0:0:0:0:0:2/64"}
	if err := f.Parse([]string{"--cidrs=" + in[0], "--cidrs=" + in[1]}); err != nil {
		t.Fatal("expected no error; got", err)
	}

	val, ok := f.Lookup("cidrs").Value.(SliceValue)
	if !ok {
		t.Fatal("expected ipNetSliceValue to implement SliceValue")
	}

	if err := val.Replace([]string{"10.0.0.1/16"}); err != nil {
		t.Fatal("expected no error; got", err)
	}
	if len(cidrs) != 1 || cidrs[0].String() != "10.0.0.0/16" {
		t.Fatalf("expected cidrs to be overwritten with '10.0.0.0/16', but got: %v", cidrs)
	}
}

func TestIPNetSliceValueAppend(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	if err := value.Append(" 192.168.1.1/24 "); err != nil {
		t.Fatal(err)
	}
	if err := value.Append("fd00:0:0:0:0:0:0:2/64"); err != nil {
		t.Fatal(err)
	}

	got := value.GetSlice()
	want := []string{"192.168.1.0/24", "fd00::/64"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected appended CIDRs: got %v, want %v", got, want)
	}
	if len(cidrs) != 2 || cidrs[0].String() != want[0] || cidrs[1].String() != want[1] {
		t.Fatalf("unexpected underlying CIDRs: %v", cidrs)
	}
}

func TestIPNetSliceValueReplace(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	if err := value.Replace([]string{" 192.168.1.1/24 ", "fd00:0:0:0:0:0:0:2/64"}); err != nil {
		t.Fatal(err)
	}

	got := value.GetSlice()
	want := []string{"192.168.1.0/24", "fd00::/64"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected replaced CIDRs: got %v, want %v", got, want)
	}

	if err := value.Replace([]string{}); err != nil {
		t.Fatal(err)
	}
	if got := value.GetSlice(); len(got) != 0 {
		t.Fatalf("expected empty replacement to clear the slice, got %v", got)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected underlying slice to be empty, got %v", cidrs)
	}
}

func TestIPNetSliceValueRejectsInvalidCIDRs(t *testing.T) {
	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			var cidrs []net.IPNet
			value := newIPNetSliceValue(
				[]net.IPNet{mustParseIPNet(t, "192.0.2.0/24")},
				&cidrs,
			)

			var err error
			if operation == "Append" {
				err = value.Append("not-a-cidr")
			} else {
				err = value.Replace([]string{"2001:db8::1/64", "not-a-cidr"})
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

func mustParseIPNet(t *testing.T, s string) net.IPNet {
	t.Helper()
	_, n, err := net.ParseCIDR(s)
	if err != nil {
		t.Fatal(err)
	}
	return *n
}
