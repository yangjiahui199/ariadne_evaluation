package pflag

import (
	"net"
	"reflect"
	"testing"
)

func TestIPNetSliceFlagValueImplementsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)

	if err := f.Parse([]string{"--cidrs=192.168.1.1/24,fd00::/64"}); err != nil {
		t.Fatal("expected no error; got", err)
	}

	val, ok := f.Lookup("cidrs").Value.(SliceValue)
	if !ok {
		t.Fatal("expected ipNetSliceValue to implement SliceValue")
	}

	want := []string{"192.168.1.0/24", "fd00::/64"}
	if got := val.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice %v but got %v", want, got)
	}
}

func TestIPNetSliceValueAppend(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	if err := value.Append(" 192.168.1.1/24 "); err != nil {
		t.Fatal("expected no error; got", err)
	}
	if err := value.Append(" fd00::/64 "); err != nil {
		t.Fatal("expected no error; got", err)
	}

	want := []string{"192.168.1.0/24", "fd00::/64"}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice %v but got %v", want, got)
	}
	if len(cidrs) != 2 || cidrs[0].String() != "192.168.1.0/24" || cidrs[1].String() != "fd00::/64" {
		t.Fatalf("unexpected appended CIDRs: %v", cidrs)
	}
}

func TestIPNetSliceValueReplace(t *testing.T) {
	var cidrs []net.IPNet
	_, n, _ := net.ParseCIDR("192.0.2.1/24")
	value := newIPNetSliceValue([]net.IPNet{*n}, &cidrs)

	if err := value.Replace([]string{" 10.0.0.1/16 ", " 2001:db8::/32 "}); err != nil {
		t.Fatal("expected no error; got", err)
	}

	want := []string{"10.0.0.0/16", "2001:db8::/32"}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice %v but got %v", want, got)
	}

	if err := value.Replace([]string{}); err != nil {
		t.Fatal("expected no error; got", err)
	}
	if got := value.GetSlice(); len(got) != 0 {
		t.Fatalf("expected empty slice after Replace([]string{}), got %v", got)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected empty cidrs after Replace([]string{}), got %v", cidrs)
	}
}

func TestIPNetSliceValueRejectsInvalidCIDRs(t *testing.T) {
	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			var cidrs []net.IPNet
			_, n, _ := net.ParseCIDR("192.0.2.1/24")
			value := newIPNetSliceValue([]net.IPNet{*n}, &cidrs)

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
