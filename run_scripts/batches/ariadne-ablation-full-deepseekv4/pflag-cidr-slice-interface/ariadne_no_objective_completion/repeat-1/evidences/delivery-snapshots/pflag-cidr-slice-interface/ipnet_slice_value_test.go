package pflag

import (
	"net"
	"reflect"
	"testing"
)

func ipnetMustParse(t *testing.T, s string) net.IPNet {
	t.Helper()
	_, n, err := net.ParseCIDR(s)
	if err != nil {
		t.Fatalf("invalid test CIDR %q: %v", s, err)
	}
	return *n
}

// TestIPNetSliceValueAsSliceValue verifies that the value registered through
// IPNetSliceVar is assertable as the existing SliceValue interface.
func TestIPNetSliceValueAsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := NewFlagSet("test", ContinueOnError)
	f.IPNetSliceVar(&cidrs, "cidrs", []net.IPNet{}, "command separated list!")

	v := f.Lookup("cidrs").Value
	sv, ok := v.(SliceValue)
	if !ok {
		t.Fatalf("flag value %T does not implement SliceValue", v)
	}

	if err := sv.Replace([]string{" 192.168.1.1/24 "}); err != nil {
		t.Fatalf("Replace via SliceValue failed: %v", err)
	}
	if got := sv.GetSlice(); !reflect.DeepEqual(got, []string{"192.168.1.0/24"}) {
		t.Fatalf("unexpected GetSlice after Replace: %v", got)
	}
}

// TestIPNetSliceValueAppendNormalizationAndOrder verifies Append trims
// whitespace, normalizes the network address and appends in input order.
func TestIPNetSliceValueAppendNormalizationAndOrder(t *testing.T) {
	var cidrs []net.IPNet
	v := newIPNetSliceValue(nil, &cidrs)

	if err := v.Append(" 192.168.1.1/24 "); err != nil {
		t.Fatalf("Append IPv4 failed: %v", err)
	}
	if err := v.Append(" fd00:0:0:0:0:0:0:2/64 "); err != nil {
		t.Fatalf("Append IPv6 failed: %v", err)
	}
	if err := v.Append("10.0.0.9/8"); err != nil {
		t.Fatalf("Append second IPv4 failed: %v", err)
	}

	want := []string{"192.168.1.0/24", "fd00::/64", "10.0.0.0/8"}
	if got := v.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected GetSlice:\nwant %v\ngot  %v", want, got)
	}
}

// TestIPNetSliceValueReplace verifies Replace overwrites the whole list with
// normalized values in order, and an empty collection clears the value.
func TestIPNetSliceValueReplace(t *testing.T) {
	var cidrs []net.IPNet
	v := newIPNetSliceValue([]net.IPNet{ipnetMustParse(t, "192.168.1.1/24")}, &cidrs)

	if err := v.Replace([]string{" 10.0.0.1/24 ", "2001:db8::1/48"}); err != nil {
		t.Fatalf("Replace failed: %v", err)
	}
	want := []string{"10.0.0.0/24", "2001:db8::/48"}
	if got := v.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected GetSlice after Replace:\nwant %v\ngot  %v", want, got)
	}

	if err := v.Replace([]string{}); err != nil {
		t.Fatalf("Replace with empty collection failed: %v", err)
	}
	if got := v.GetSlice(); len(got) != 0 {
		t.Fatalf("expected empty GetSlice after Replace([]), got %v", got)
	}
	if len(cidrs) != 0 {
		t.Fatalf("expected backing slice to be empty, got %v", cidrs)
	}
}

// TestIPNetSliceValueRejectsInvalid verifies Append and Replace return an error
// on invalid CIDR and leave the original list unchanged.
func TestIPNetSliceValueRejectsInvalid(t *testing.T) {
	for _, operation := range []string{"Append", "Replace"} {
		t.Run(operation, func(t *testing.T) {
			var cidrs []net.IPNet
			v := newIPNetSliceValue([]net.IPNet{ipnetMustParse(t, "192.0.2.1/32")}, &cidrs)

			var err error
			if operation == "Append" {
				err = v.Append("not-a-cidr")
			} else {
				err = v.Replace([]string{"2001:db8::1", "not-a-cidr"})
			}
			if err == nil {
				t.Fatal("expected an error for an invalid CIDR")
			}
			if len(cidrs) != 1 || cidrs[0].String() != "192.0.2.1/32" {
				t.Errorf("invalid input changed the slice: %v", cidrs)
			}
			if got := v.GetSlice(); !reflect.DeepEqual(got, []string{"192.0.2.1/32"}) {
				t.Errorf("invalid input changed GetSlice: %v", got)
			}
		})
	}
}

// TestIPNetSliceValueGetSliceAfterParse verifies command-line CSV assignment
// stays compatible and GetSlice returns normalized values.
func TestIPNetSliceValueGetSliceAfterParse(t *testing.T) {
	var cidrs []net.IPNet
	f := NewFlagSet("test", ContinueOnError)
	f.IPNetSliceVar(&cidrs, "cidrs", []net.IPNet{}, "command separated list!")

	if err := f.Parse([]string{"--cidrs=192.168.1.1/24,fd00:0:0:0:0:0:0:2/64"}); err != nil {
		t.Fatalf("parse failed: %v", err)
	}

	sv, ok := f.Lookup("cidrs").Value.(SliceValue)
	if !ok {
		t.Fatalf("flag value does not implement SliceValue")
	}
	want := []string{"192.168.1.0/24", "fd00::/64"}
	if got := sv.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("unexpected GetSlice after parse:\nwant %v\ngot  %v", want, got)
	}

	got, err := f.GetIPNetSlice("cidrs")
	if err != nil {
		t.Fatalf("GetIPNetSlice failed: %v", err)
	}
	if len(got) != 2 || got[0].String() != "192.168.1.0/24" || got[1].String() != "fd00::/64" {
		t.Fatalf("unexpected GetIPNetSlice result: %v", got)
	}
}
