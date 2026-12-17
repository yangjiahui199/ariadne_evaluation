package pflag

import (
	"net"
	"reflect"
	"testing"
)

func TestIPNetSliceValueImplementsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)

	val := f.Lookup("cidrs").Value
	sv, ok := val.(SliceValue)
	if !ok {
		t.Fatalf("expected IPNetSliceVar flag Value to implement SliceValue, got %T", val)
	}
	if len(sv.GetSlice()) != 0 {
		t.Fatalf("expected empty initial slice, got %v", sv.GetSlice())
	}
}

func TestIPNetSliceValueAppend(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)
	sv := f.Lookup("cidrs").Value.(SliceValue)

	inputs := []string{
		" 192.168.1.1/16 ",
		"fd00::2/64",
		"10.0.0.1/24",
		" 2001:db8::1/32\t",
	}
	for _, in := range inputs {
		if err := sv.Append(in); err != nil {
			t.Fatalf("Append(%q) returned unexpected error: %v", in, err)
		}
	}

	want := []string{"192.168.0.0/16", "fd00::/64", "10.0.0.0/24", "2001:db8::/32"}
	got := sv.GetSlice()
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("GetSlice() = %v, want %v", got, want)
	}

	// The backing flag storage must reflect the same values in order.
	if len(cidrs) != len(want) {
		t.Fatalf("backing []net.IPNet length = %d, want %d", len(cidrs), len(want))
	}
	for i, n := range cidrs {
		if n.String() != want[i] {
			t.Fatalf("cidrs[%d] = %s, want %s", i, n.String(), want[i])
		}
	}
}

func TestIPNetSliceValueReplace(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)
	sv := f.Lookup("cidrs").Value.(SliceValue)

	if err := sv.Append("192.168.1.1/16"); err != nil {
		t.Fatalf("Append returned unexpected error: %v", err)
	}

	replacement := []string{" 10.0.0.1/8 ", "fd00::/64", "172.16.0.1/12"}
	if err := sv.Replace(replacement); err != nil {
		t.Fatalf("Replace returned unexpected error: %v", err)
	}

	want := []string{"10.0.0.0/8", "fd00::/64", "172.16.0.0/12"}
	if got := sv.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("GetSlice() = %v, want %v", got, want)
	}
	if len(cidrs) != len(want) {
		t.Fatalf("backing []net.IPNet length = %d, want %d", len(cidrs), len(want))
	}
}

func TestIPNetSliceValueReplaceEmpty(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)
	sv := f.Lookup("cidrs").Value.(SliceValue)

	if err := sv.Append("192.168.1.1/16"); err != nil {
		t.Fatalf("Append returned unexpected error: %v", err)
	}
	if err := sv.Append("fd00::/64"); err != nil {
		t.Fatalf("Append returned unexpected error: %v", err)
	}

	if err := sv.Replace([]string{}); err != nil {
		t.Fatalf("Replace([]) returned unexpected error: %v", err)
	}
	if got := sv.GetSlice(); len(got) != 0 {
		t.Fatalf("GetSlice() = %v, want empty slice", got)
	}
	if len(cidrs) != 0 {
		t.Fatalf("backing []net.IPNet length = %d, want 0", len(cidrs))
	}
}

func TestIPNetSliceValueAppendInvalid(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)
	sv := f.Lookup("cidrs").Value.(SliceValue)

	if err := sv.Append("192.168.1.1/16"); err != nil {
		t.Fatalf("Append returned unexpected error: %v", err)
	}
	before := sv.GetSlice()

	for _, in := range []string{"not-a-cidr", "192.168.1.1", "fd00::", "300.1.1.1/24"} {
		if err := sv.Append(in); err == nil {
			t.Fatalf("Append(%q) expected error, got nil", in)
		}
	}

	if got := sv.GetSlice(); !reflect.DeepEqual(got, before) {
		t.Fatalf("GetSlice() changed after invalid Append: got %v, want %v", got, before)
	}
	if len(cidrs) != len(before) {
		t.Fatalf("backing []net.IPNet length = %d, want %d", len(cidrs), len(before))
	}
}

func TestIPNetSliceValueReplaceInvalid(t *testing.T) {
	var cidrs []net.IPNet
	f := setUpIPNetFlagSet(&cidrs)
	sv := f.Lookup("cidrs").Value.(SliceValue)

	if err := sv.Append("192.168.1.1/16"); err != nil {
		t.Fatalf("Append returned unexpected error: %v", err)
	}
	if err := sv.Append("fd00::/64"); err != nil {
		t.Fatalf("Append returned unexpected error: %v", err)
	}
	before := sv.GetSlice()

	for _, replacement := range [][]string{
		{"10.0.0.1/8", "not-a-cidr"},
		{"192.168.1.1", "fd00::/64"},
	} {
		if err := sv.Replace(replacement); err == nil {
			t.Fatalf("Replace(%v) expected error, got nil", replacement)
		}
	}

	if got := sv.GetSlice(); !reflect.DeepEqual(got, before) {
		t.Fatalf("GetSlice() changed after invalid Replace: got %v, want %v", got, before)
	}
	if len(cidrs) != len(before) {
		t.Fatalf("backing []net.IPNet length = %d, want %d", len(cidrs), len(before))
	}
}
