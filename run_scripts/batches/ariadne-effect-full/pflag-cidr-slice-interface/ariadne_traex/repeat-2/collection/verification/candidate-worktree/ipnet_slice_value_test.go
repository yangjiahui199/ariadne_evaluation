package pflag

import (
	"net"
	"reflect"
	"testing"
)

func newIPNetSliceValueFlagSet(ipsp *[]net.IPNet) *FlagSet {
	f := NewFlagSet("test", ContinueOnError)
	f.IPNetSliceVar(ipsp, "cidrs", []net.IPNet{}, "comma separated list!")
	return f
}

func TestIPNetSliceValueImplementsSliceValue(t *testing.T) {
	var cidrs []net.IPNet
	f := newIPNetSliceValueFlagSet(&cidrs)

	val := f.Lookup("cidrs")
	if val == nil {
		t.Fatal("expected flag cidrs to be registered")
	}
	if _, ok := val.Value.(SliceValue); !ok {
		t.Fatalf("expected flag Value to implement SliceValue, got %T", val.Value)
	}
}

func TestIPNetSliceValueAppend(t *testing.T) {
	var cidrs []net.IPNet
	f := newIPNetSliceValueFlagSet(&cidrs)
	sv := f.Lookup("cidrs").Value.(SliceValue)

	if err := sv.Append(" 192.168.1.1/24 "); err != nil {
		t.Fatalf("Append returned error: %s", err)
	}
	if err := sv.Append("fd00::1/64"); err != nil {
		t.Fatalf("Append returned error: %s", err)
	}

	want := []string{"192.168.1.0/24", "fd00::/64"}
	if got := sv.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("GetSlice() = %v, want %v", got, want)
	}
}

func TestIPNetSliceValueReplace(t *testing.T) {
	var cidrs []net.IPNet
	f := newIPNetSliceValueFlagSet(&cidrs)
	sv := f.Lookup("cidrs").Value.(SliceValue)

	if err := sv.Append("fd00::/64"); err != nil {
		t.Fatalf("Append returned error: %s", err)
	}

	if err := sv.Replace([]string{"10.0.0.1/8", " 2001:db8::/32 "}); err != nil {
		t.Fatalf("Replace returned error: %s", err)
	}

	want := []string{"10.0.0.0/8", "2001:db8::/32"}
	if got := sv.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("GetSlice() = %v, want %v", got, want)
	}
}

func TestIPNetSliceValueReplaceEmpty(t *testing.T) {
	var cidrs []net.IPNet
	f := newIPNetSliceValueFlagSet(&cidrs)
	sv := f.Lookup("cidrs").Value.(SliceValue)

	if err := sv.Append("192.168.1.1/24"); err != nil {
		t.Fatalf("Append returned error: %s", err)
	}

	if err := sv.Replace([]string{}); err != nil {
		t.Fatalf("Replace returned error: %s", err)
	}

	if got := sv.GetSlice(); len(got) != 0 {
		t.Fatalf("GetSlice() = %v, want empty list", got)
	}
}

func TestIPNetSliceValueAppendInvalidKeepsOriginal(t *testing.T) {
	var cidrs []net.IPNet
	f := newIPNetSliceValueFlagSet(&cidrs)
	sv := f.Lookup("cidrs").Value.(SliceValue)

	if err := sv.Append("10.0.0.0/8"); err != nil {
		t.Fatalf("Append returned error: %s", err)
	}
	before := sv.GetSlice()

	if err := sv.Append("not-a-cidr"); err == nil {
		t.Fatal("expected error from Append with invalid CIDR")
	}

	if after := sv.GetSlice(); !reflect.DeepEqual(before, after) {
		t.Fatalf("original list changed after failed Append: before=%v after=%v", before, after)
	}
}

func TestIPNetSliceValueReplaceInvalidKeepsOriginal(t *testing.T) {
	var cidrs []net.IPNet
	f := newIPNetSliceValueFlagSet(&cidrs)
	sv := f.Lookup("cidrs").Value.(SliceValue)

	if err := sv.Replace([]string{"10.0.0.0/8", "fd00::/64"}); err != nil {
		t.Fatalf("Replace returned error: %s", err)
	}
	before := sv.GetSlice()

	if err := sv.Replace([]string{"10.0.0.0/8", "bad"}); err == nil {
		t.Fatal("expected error from Replace with invalid CIDR")
	}

	if after := sv.GetSlice(); !reflect.DeepEqual(before, after) {
		t.Fatalf("original list changed after failed Replace: before=%v after=%v", before, after)
	}
}

func TestIPNetSliceValueCommandLineAndReadCompatibility(t *testing.T) {
	var cidrs []net.IPNet
	f := newIPNetSliceValueFlagSet(&cidrs)

	// Existing command line assignment with quotes, CSV and whitespace must keep working.
	arg := `--cidrs="192.168.1.1/24,  fd00::1/64 "`
	if err := f.Parse([]string{arg}); err != nil {
		t.Fatalf("Parse returned error: %s", err)
	}

	want := []string{"192.168.1.0/24", "fd00::/64"}

	got, err := f.GetIPNetSlice("cidrs")
	if err != nil {
		t.Fatalf("GetIPNetSlice returned error: %s", err)
	}
	if len(got) != len(want) {
		t.Fatalf("GetIPNetSlice len = %d, want %d", len(got), len(want))
	}
	for i, n := range got {
		if n.String() != want[i] {
			t.Fatalf("GetIPNetSlice[%d] = %s, want %s", i, n.String(), want[i])
		}
	}

	sv := f.Lookup("cidrs").Value.(SliceValue)
	if gotSlice := sv.GetSlice(); !reflect.DeepEqual(gotSlice, want) {
		t.Fatalf("GetSlice() = %v, want %v", gotSlice, want)
	}
}

func TestIPNetSliceValueAppendKeepsInputOrder(t *testing.T) {
	var cidrs []net.IPNet
	f := newIPNetSliceValueFlagSet(&cidrs)
	sv := f.Lookup("cidrs").Value.(SliceValue)

	inputs := []string{
		" 10.0.0.1/8 ",
		"fd00::1/64",
		" 192.168.1.1/24 ",
		"2001:db8::1/32",
	}
	for _, in := range inputs {
		if err := sv.Append(in); err != nil {
			t.Fatalf("Append(%q) returned error: %s", in, err)
		}
	}

	want := []string{"10.0.0.0/8", "fd00::/64", "192.168.1.0/24", "2001:db8::/32"}
	if got := sv.GetSlice(); !reflect.DeepEqual(got, want) {
		t.Fatalf("GetSlice() = %v, want %v", got, want)
	}
}
