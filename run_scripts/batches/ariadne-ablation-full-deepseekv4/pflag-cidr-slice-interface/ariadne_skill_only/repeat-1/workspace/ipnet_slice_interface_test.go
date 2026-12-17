package pflag

import (
	"net"
	"reflect"
	"testing"
)

func mustCIDR(t *testing.T, s string) net.IPNet {
	t.Helper()
	_, n, err := net.ParseCIDR(s)
	if err != nil {
		t.Fatalf("bad test CIDR %q: %v", s, err)
	}
	return *n
}

func TestIPNetSliceAsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)

	arg := "--cidrs=192.168.1.1/24,fd00::/64"
	if err := f.Parse([]string{arg}); err != nil {
		t.Fatal("expected no error; got", err)
	}

	fl := f.Lookup("cidrs")
	if fl == nil {
		t.Fatal("expected cidrs flag to be registered")
	}
	val, ok := fl.Value.(SliceValue)
	if !ok {
		t.Fatalf("expected IPNetSlice flag Value to implement SliceValue, got %T", fl.Value)
	}

	if err := val.Append("10.0.0.1/8"); err != nil {
		t.Fatal(err)
	}
	want := []string{"192.168.1.0/24", "fd00::/64", "10.0.0.0/8"}
	if got := val.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("GetSlice() = %v, want %v", got, want)
	}
}

func TestIPNetSliceValueAppend(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	tests := []struct {
		in   string
		want string
	}{
		{"192.168.1.1/24", "192.168.1.0/24"},
		{"  10.0.0.1/8  ", "10.0.0.0/8"},
		{"2001:db8::1/64", "2001:db8::/64"},
		{" fd00::1/64 ", "fd00::/64"},
	}

	for i, test := range tests {
		if err := value.Append(test.in); err != nil {
			t.Fatalf("Append(%q) error: %v", test.in, err)
		}
		if got := value.GetSlice()[i]; got != test.want {
			t.Fatalf("Append(%q) produced %q, want %q", test.in, got, test.want)
		}
	}

	want := []string{"192.168.1.0/24", "10.0.0.0/8", "2001:db8::/64", "fd00::/64"}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("GetSlice() = %v, want %v", got, want)
	}
}

func TestIPNetSliceValueReplace(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue([]net.IPNet{mustCIDR(t, "192.0.2.1/24")}, &cidrs)

	if err := value.Replace([]string{" 2001:db8::1/48 ", "10.0.0.1/16"}); err != nil {
		t.Fatal(err)
	}

	want := []string{"2001:db8::/48", "10.0.0.0/16"}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("GetSlice() = %v, want %v", got, want)
	}
}

func TestIPNetSliceValueGetSlice(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue([]net.IPNet{
		mustCIDR(t, "192.168.1.1/24"),
		mustCIDR(t, "fd00::/64"),
	}, &cidrs)

	want := []string{"192.168.1.0/24", "fd00::/64"}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("GetSlice() = %v, want %v", got, want)
	}
}

func TestIPNetSliceValueRejectsInvalidCIDR(t *testing.T) {
	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			var cidrs []net.IPNet
			value := newIPNetSliceValue([]net.IPNet{mustCIDR(t, "192.0.2.1/24")}, &cidrs)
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

func TestIPNetSliceValueReplaceEmpty(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue([]net.IPNet{mustCIDR(t, "192.0.2.1/24")}, &cidrs)

	if err := value.Replace([]string{}); err != nil {
		t.Fatal(err)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected empty slice after Replace([]), got %v", cidrs)
	}
	if got := value.GetSlice(); len(got) != 0 {
		t.Fatalf("GetSlice() = %v, want empty", got)
	}
}
