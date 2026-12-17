package pflag

import (
	"net"
	"reflect"
	"testing"
)

func mustCIDR(t *testing.T, s string) string {
	t.Helper()
	_, n, err := net.ParseCIDR(s)
	if err != nil {
		t.Fatalf("invalid CIDR in test %q: %v", s, err)
	}
	return n.String()
}

func TestIPNetSliceAsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)

	if err := f.Parse([]string{"--cidrs=192.168.1.1/24,fd00::/64"}); err != nil {
		t.Fatal("expected no error; got", err)
	}

	val, ok := f.Lookup("cidrs").Value.(SliceValue)
	if !ok {
		t.Fatal("expected IPNetSlice flag Value to implement SliceValue")
	}

	if err := val.Replace([]string{" 10.0.0.1/16 ", " 2001:db8::/32 "}); err != nil {
		t.Fatal(err)
	}

	want := []string{mustCIDR(t, "10.0.0.1/16"), mustCIDR(t, "2001:db8::/32")}
	if got := val.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice() to be %v, got %v", want, got)
	}
}

func TestIPNetSliceValueAppend(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	if err := value.Append(" 192.168.1.1/24 "); err != nil {
		t.Fatal(err)
	}
	if err := value.Append(" fd00::/64 "); err != nil {
		t.Fatal(err)
	}
	if err := value.Append("10.0.0.1/16"); err != nil {
		t.Fatal(err)
	}

	want := []string{
		mustCIDR(t, "192.168.1.1/24"),
		mustCIDR(t, "fd00::/64"),
		mustCIDR(t, "10.0.0.1/16"),
	}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice() to be %v, got %v", want, got)
	}
	if len(cidrs) != 3 {
		t.Fatalf("expected 3 appended CIDRs, got %d", len(cidrs))
	}
	for i, n := range cidrs {
		if n.String() != want[i] {
			t.Fatalf("expected cidrs[%d] to be %s, got %s", i, want[i], n.String())
		}
	}
}

func TestIPNetSliceValueReplace(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	if err := value.Replace([]string{" 192.168.1.1/24 ", " fd00::/64 ", "10.0.0.1/16"}); err != nil {
		t.Fatal(err)
	}

	want := []string{
		mustCIDR(t, "192.168.1.1/24"),
		mustCIDR(t, "fd00::/64"),
		mustCIDR(t, "10.0.0.1/16"),
	}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice() to be %v, got %v", want, got)
	}

	// Replace again to verify the value is fully overwritten, not appended.
	if err := value.Replace([]string{"2001:db8::/32"}); err != nil {
		t.Fatal(err)
	}
	want = []string{mustCIDR(t, "2001:db8::/32")}
	if got := value.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice() to be %v after second Replace, got %v", want, got)
	}
}

func TestIPNetSliceValueReplaceEmpty(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue([]net.IPNet{mustCIDRAsIPNet(t, "192.168.1.1/24")}, &cidrs)

	if err := value.Replace([]string{}); err != nil {
		t.Fatal(err)
	}
	if got := value.GetSlice(); len(got) != 0 {
		t.Fatalf("expected empty GetSlice() after Replace([]), got %v", got)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected empty slice after Replace([]), got %v", cidrs)
	}
}

func TestIPNetSliceValueRejectsInvalidCIDRs(t *testing.T) {
	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			var cidrs []net.IPNet
			value := newIPNetSliceValue([]net.IPNet{mustCIDRAsIPNet(t, "192.168.1.1/24")}, &cidrs)
			var err error
			if operation == "Append" {
				err = value.Append("not-a-cidr")
			} else {
				err = value.Replace([]string{"2001:db8::/32", "not-a-cidr"})
			}
			if err == nil {
				t.Error("expected an error for an invalid CIDR")
			}
			if len(cidrs) != 1 || cidrs[0].String() != mustCIDR(t, "192.168.1.1/24") {
				t.Errorf("invalid input changed the slice: %v", cidrs)
			}
		})
	}
}

func mustCIDRAsIPNet(t *testing.T, s string) net.IPNet {
	t.Helper()
	_, n, err := net.ParseCIDR(s)
	if err != nil {
		t.Fatalf("invalid CIDR in test %q: %v", s, err)
	}
	return *n
}
