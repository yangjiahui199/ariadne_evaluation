package pflag

import (
	"net"
	"reflect"
	"testing"
)

func TestIPNetAsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := NewFlagSet("test", ContinueOnError)
	f.IPNetSliceVar(&cidrs, "cidrs", []net.IPNet{}, "CIDR list")

	if err := f.Parse([]string{"--cidrs=192.168.1.1/24,fd00::/64"}); err != nil {
		t.Fatal("expected no error; got", err)
	}

	fl := f.Lookup("cidrs")
	if fl == nil {
		t.Fatal("expected flag cidrs to exist")
	}
	sv, ok := fl.Value.(SliceValue)
	if !ok {
		t.Fatalf("expected Value to implement SliceValue, got %T", fl.Value)
	}

	if err := sv.Replace([]string{"10.0.0.1/16"}); err != nil {
		t.Fatal("expected no error; got", err)
	}
	if len(cidrs) != 1 || cidrs[0].String() != "10.0.0.0/16" {
		t.Fatalf("expected cidrs to be overwritten with 10.0.0.0/16, got: %v", cidrs)
	}

	got := sv.GetSlice()
	if !reflect.DeepEqual(got, []string{"10.0.0.0/16"}) {
		t.Fatalf("unexpected GetSlice result: %v", got)
	}
}

func TestIPNetSliceValueAppendAndReplace(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	if err := value.Append(" 192.168.1.1/24 "); err != nil {
		t.Fatal(err)
	}
	if err := value.Append(" 2001:db8::1/64 "); err != nil {
		t.Fatal(err)
	}

	want := []string{"192.168.1.0/24", "2001:db8::/64"}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected appended CIDRs: got %v want %v", got, want)
	}

	if err := value.Replace([]string{"10.0.0.1/16", " fd00::/64 "}); err != nil {
		t.Fatal(err)
	}
	want = []string{"10.0.0.0/16", "fd00::/64"}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected replaced CIDRs: got %v want %v", got, want)
	}

	if err := value.Replace([]string{}); err != nil {
		t.Fatal(err)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected empty replace to clear the slice, got: %v", cidrs)
	}
	if got := value.GetSlice(); len(got) != 0 {
		t.Fatalf("expected empty GetSlice, got: %v", got)
	}
}

func TestIPNetSliceValueRejectsInvalidCIDRs(t *testing.T) {
	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			var cidrs []net.IPNet
			value := newIPNetSliceValue([]net.IPNet{mustCIDR("192.0.2.0/24")}, &cidrs)

			var err error
			if operation == "Append" {
				err = value.Append("not-a-cidr")
			} else {
				err = value.Replace([]string{"2001:db8::/32", "not-a-cidr"})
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

func mustCIDR(s string) net.IPNet {
	_, n, err := net.ParseCIDR(s)
	if err != nil {
		panic(err)
	}
	return *n
}
