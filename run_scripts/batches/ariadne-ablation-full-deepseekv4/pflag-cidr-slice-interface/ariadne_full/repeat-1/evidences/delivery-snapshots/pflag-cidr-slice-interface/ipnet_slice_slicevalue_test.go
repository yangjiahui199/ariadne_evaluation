package pflag

import (
	"fmt"
	"net"
	"reflect"
	"strings"
	"testing"
)

func TestIPNetSAsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)

	flag := f.Lookup("cidrs")
	if flag == nil {
		t.Fatal("expected to look up flag cidrs")
	}
	val, ok := flag.Value.(SliceValue)
	if !ok {
		t.Fatal("expected flag Value to implement SliceValue")
	}
	if err := val.Append("192.0.2.1/24"); err != nil {
		t.Fatal("expected no error from Append; got", err)
	}
	got := val.GetSlice()
	want := []string{"192.0.2.0/24"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice %v but got %v", want, got)
	}
}

func TestIPNetSliceValueAppend(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue(nil, &cidrs)

	// IPv4 with surrounding whitespace normalizes to the network address.
	if err := value.Append(" 192.168.1.1/24 "); err != nil {
		t.Fatal("expected no error from Append; got", err)
	}
	// IPv6 with surrounding whitespace appends in input order.
	if err := value.Append(" fd00::/64 "); err != nil {
		t.Fatal("expected no error from Append; got", err)
	}
	if err := value.Append("10.0.0.1/16"); err != nil {
		t.Fatal("expected no error from Append; got", err)
	}

	got := value.GetSlice()
	want := []string{"192.168.1.0/24", "fd00::/64", "10.0.0.0/16"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice %v but got %v", want, got)
	}
	if len(cidrs) != 3 {
		t.Fatalf("expected 3 CIDRs appended but got %d", len(cidrs))
	}
}

func TestIPNetSliceValueReplace(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue([]net.IPNet{}, &cidrs)

	if err := value.Replace([]string{" 10.0.0.1/8 ", "2001:db8::1/48"}); err != nil {
		t.Fatal("expected no error from Replace; got", err)
	}
	got := value.GetSlice()
	want := []string{"10.0.0.0/8", "2001:db8::/48"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice %v but got %v", want, got)
	}

	// Replacing again overwrites the previous list.
	if err := value.Replace([]string{"192.0.2.1/24"}); err != nil {
		t.Fatal("expected no error from Replace; got", err)
	}
	got = value.GetSlice()
	want = []string{"192.0.2.0/24"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice %v but got %v", want, got)
	}
}

func TestIPNetSliceValueReplaceEmptyClears(t *testing.T) {
	var cidrs []net.IPNet
	value := newIPNetSliceValue([]net.IPNet{
		getCIDR(net.ParseCIDR("192.0.2.1/24")),
	}, &cidrs)

	if err := value.Replace([]string{}); err != nil {
		t.Fatal("expected no error from Replace; got", err)
	}
	got := value.GetSlice()
	if len(got) != 0 {
		t.Fatalf("expected empty GetSlice but got %v", got)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected empty underlying slice but got %v", cidrs)
	}
}

func TestIPNetSliceValueRejectsInvalidCIDR(t *testing.T) {
	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			var cidrs []net.IPNet
			original := []net.IPNet{getCIDR(net.ParseCIDR("192.0.2.1/24"))}
			value := newIPNetSliceValue(original, &cidrs)

			var err error
			if operation == "Append" {
				err = value.Append("not-a-cidr")
			} else {
				err = value.Replace([]string{"2001:db8::1/48", "bad"})
			}
			if err == nil {
				t.Error("expected an error for an invalid CIDR")
			}
			if !reflect.DeepEqual(cidrs, original) {
				t.Errorf("invalid input changed the slice: got %v, want %v", cidrs, original)
			}
			got := value.GetSlice()
			want := []string{"192.0.2.0/24"}
			if !reflect.DeepEqual(got, want) {
				t.Errorf("invalid input changed GetSlice: got %v, want %v", got, want)
			}
		})
	}
}

func TestIPNetSliceValueSetAndCSVCompatibility(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)

	vals := []string{"192.168.1.1/24", "fd00::/64"}
	arg := fmt.Sprintf("--cidrs=%s", strings.Join(vals, ","))
	if err := f.Parse([]string{arg}); err != nil {
		t.Fatal("expected no error; got", err)
	}

	// Set/CSV parsing still works after the value implements SliceValue.
	getIPNet, err := f.GetIPNetSlice("cidrs")
	if err != nil {
		t.Fatal("got an error from GetIPNetSlice():", err)
	}
	if len(getIPNet) != 2 {
		t.Fatalf("expected 2 CIDRs but got %d", len(getIPNet))
	}

	flag := f.Lookup("cidrs")
	if flag == nil {
		t.Fatal("expected to look up flag cidrs")
	}
	val, ok := flag.Value.(SliceValue)
	if !ok {
		t.Fatal("expected flag Value to implement SliceValue")
	}
	got := val.GetSlice()
	want := []string{"192.168.1.0/24", "fd00::/64"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("expected GetSlice %v but got %v", want, got)
	}
}
