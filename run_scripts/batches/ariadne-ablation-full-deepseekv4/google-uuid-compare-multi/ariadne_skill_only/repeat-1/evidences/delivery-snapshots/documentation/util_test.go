// Copyright 2024 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"bytes"
	"reflect"
	"sort"
	"testing"
)

func TestCompare(t *testing.T) {
	uuids := []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("00000000-0000-0000-0000-00000000ffff"),
		MustParse("00000000-0000-0000-0000-000000010000"),
		MustParse("00000000-0000-0000-0000-000100000000"),
		MustParse("7fffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("80000000-0000-0000-0000-000000000000"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}

	for _, a := range uuids {
		for _, b := range uuids {
			want := bytes.Compare(a[:], b[:])
			if got := Compare(a, b); got != want {
				t.Errorf("Compare(%s, %s) = %d, want %d", a, b, got, want)
			}
		}
	}
}

func TestCompareSign(t *testing.T) {
	lo := MustParse("00000000-0000-0000-0000-000000000000")
	hi := MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff")

	cases := []struct {
		a, b UUID
		want int
	}{
		{lo, lo, 0},
		{hi, hi, 0},
		{lo, hi, -1},
		{hi, lo, 1},
	}
	for _, c := range cases {
		if got := Compare(c.a, c.b); got != c.want {
			t.Errorf("Compare(%s, %s) = %d, want %d", c.a, c.b, got, c.want)
		}
	}
}

func TestCompareLexicographic(t *testing.T) {
	// The first differing byte decides the order, so a higher leading byte
	// wins even when every trailing byte is smaller.
	a := MustParse("80000000-0000-0000-0000-000000000000")
	b := MustParse("7fffffff-ffff-ffff-ffff-ffffffffffff")
	if got := Compare(a, b); got != 1 {
		t.Errorf("Compare(%s, %s) = %d, want 1", a, b, got)
	}
	if got := Compare(b, a); got != -1 {
		t.Errorf("Compare(%s, %s) = %d, want -1", b, a, got)
	}
}

func TestCompareEachByte(t *testing.T) {
	// Every one of the 16 bytes participates in the comparison. For each byte
	// position, flip that single byte in an otherwise zero UUID and verify the
	// result.
	for i := 0; i < 16; i++ {
		var lo, hi UUID
		hi[i] = 1
		if got := Compare(lo, hi); got != -1 {
			t.Errorf("byte %d: Compare(lo, hi) = %d, want -1", i, got)
		}
		if got := Compare(hi, lo); got != 1 {
			t.Errorf("byte %d: Compare(hi, lo) = %d, want 1", i, got)
		}
	}
}

func TestCompareFirstDifferingByte(t *testing.T) {
	// The first byte that differs decides the result, even when a later byte
	// is larger in the other UUID.
	a := MustParse("00000000-0000-0000-0000-000000000100")
	b := MustParse("00000000-0000-0000-0000-0000000000ff")
	// a differs from b at byte 14 (0x01 vs 0x00); b has a larger final byte
	// (0xff vs 0x00), but that must not matter.
	if got := Compare(a, b); got != 1 {
		t.Errorf("Compare(%s, %s) = %d, want 1", a, b, got)
	}
	if got := Compare(b, a); got != -1 {
		t.Errorf("Compare(%s, %s) = %d, want -1", b, a, got)
	}
}

func TestCompareLastByte(t *testing.T) {
	// The sixteenth byte is the final byte of the UUID and must participate in
	// the comparison.
	a := MustParse("00000000-0000-0000-0000-000000000000")
	b := MustParse("00000000-0000-0000-0000-000000000001")
	if got := Compare(a, b); got != -1 {
		t.Errorf("Compare(%s, %s) = %d, want -1", a, b, got)
	}
	if got := Compare(b, a); got != 1 {
		t.Errorf("Compare(%s, %s) = %d, want 1", b, a, got)
	}

	// Bytes are compared as unsigned values, so 0x80 (128) is greater than
	// 0x7f (127) even at the final byte.
	hi := MustParse("00000000-0000-0000-0000-000000000080")
	lo := MustParse("00000000-0000-0000-0000-00000000007f")
	if got := Compare(hi, lo); got != 1 {
		t.Errorf("Compare(%s, %s) = %d, want 1", hi, lo, got)
	}
	if got := Compare(lo, hi); got != -1 {
		t.Errorf("Compare(%s, %s) = %d, want -1", lo, hi, got)
	}
}

func TestCompareUnsignedBytes(t *testing.T) {
	// 0x80 has its high bit set; interpreted as a signed byte it would be
	// negative, but the comparison is unsigned, so 0x80 > 0x7f.
	a := MustParse("00000000-0000-0000-8000-000000000000")
	b := MustParse("00000000-0000-0000-7f00-000000000000")
	if got := Compare(a, b); got != 1 {
		t.Errorf("Compare(%s, %s) = %d, want 1", a, b, got)
	}
	if got := Compare(b, a); got != -1 {
		t.Errorf("Compare(%s, %s) = %d, want -1", b, a, got)
	}
}

func TestCompareNotVersionOrTime(t *testing.T) {
	// Version: a carries version 1 and b version 4, but the byte-wise
	// comparison is decided by byte 0, so a (0x02...) > b (0x01...) regardless
	// of version.
	a := MustParse("02000000-0000-1000-0000-000000000000")
	b := MustParse("01000000-0000-4000-0000-000000000000")
	if got := Compare(a, b); got != 1 {
		t.Errorf("Compare(%s, %s) = %d, want 1", a, b, got)
	}
	if got := Compare(b, a); got != -1 {
		t.Errorf("Compare(%s, %s) = %d, want -1", b, a, got)
	}

	// Time: for RFC 4122 v1 the least significant timestamp bits (time_low)
	// are stored first, so byte-wise order does not follow timestamp order.
	// a has a larger time_low but a far smaller overall timestamp than b.
	a = MustParse("ffffffff-0000-1000-0000-000000000000")
	b = MustParse("00000000-0000-1001-0000-000000000000")
	if got := Compare(a, b); got != 1 {
		t.Errorf("Compare(%s, %s) = %d, want 1", a, b, got)
	}
	if got := Compare(b, a); got != -1 {
		t.Errorf("Compare(%s, %s) = %d, want -1", b, a, got)
	}
}

func TestCompareAntisymmetric(t *testing.T) {
	// For any a and b, Compare(a, b) == -Compare(b, a). Because Compare only
	// returns -1, 0 or 1, this asserts opposite signs with equality mapping to 0.
	uuids := []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("7fffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("80000000-0000-0000-0000-000000000000"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
	for _, a := range uuids {
		for _, b := range uuids {
			ab := Compare(a, b)
			ba := Compare(b, a)
			if ab != -ba {
				t.Errorf("Compare(%s, %s) = %d, Compare(%s, %s) = %d, want opposite signs", a, b, ab, b, a, ba)
			}
		}
	}
}

func TestCompareTransitive(t *testing.T) {
	// If Compare(a, b) <= 0 and Compare(b, c) <= 0 then Compare(a, c) <= 0.
	// The nested loop covers equal and strict-less-than combinations.
	uuids := []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("7fffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("80000000-0000-0000-0000-000000000000"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
	for _, a := range uuids {
		for _, b := range uuids {
			for _, c := range uuids {
				if Compare(a, b) <= 0 && Compare(b, c) <= 0 {
					if got := Compare(a, c); got > 0 {
						t.Errorf("transitivity violated: Compare(%s, %s) <= 0 and Compare(%s, %s) <= 0 but Compare(%s, %s) = %d", a, b, b, c, a, c, got)
					}
				}
			}
		}
	}
}

func TestCompareSort(t *testing.T) {
	// Compare must be usable as the less function for ordinary UUID sorting,
	// producing the same byte-wise lexicographic order as bytes.Compare.
	uuids := []UUID{
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("7fffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("80000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("00000000-0000-0000-0000-00000000ffff"),
	}

	got := append([]UUID(nil), uuids...)
	want := append([]UUID(nil), uuids...)

	sort.Slice(got, func(i, j int) bool { return Compare(got[i], got[j]) < 0 })
	sort.Slice(want, func(i, j int) bool { return bytes.Compare(want[i][:], want[j][:]) < 0 })

	if !reflect.DeepEqual(got, want) {
		t.Errorf("sort by Compare = %v, want %v", got, want)
	}
	for i := 1; i < len(got); i++ {
		if Compare(got[i-1], got[i]) > 0 {
			t.Errorf("result not sorted at %d: %s > %s", i, got[i-1], got[i])
		}
	}
}

func TestCompareDoesNotMutate(t *testing.T) {
	// Compare must not modify its arguments; the 16 bytes and the String
	// representation must be unchanged after every pairwise comparison.
	uuids := []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
	for i, a := range uuids {
		orig := a
		origStr := a.String()
		for _, b := range uuids {
			_ = Compare(a, b)
			_ = Compare(b, a)
		}
		if a != orig {
			t.Errorf("Compare modified UUID %d: got %s, want %s", i, a, orig)
		}
		if got := a.String(); got != origStr {
			t.Errorf("String representation changed: got %q, want %q", got, origStr)
		}
	}
}

func TestCompareRegression(t *testing.T) {
	// Regression coverage for Compare as a lexicographic UUID comparator. Each
	// subtest maps to a required scenario and is discovered and run by
	// `go test -count=1 ./...`.

	t.Run("Equal", func(t *testing.T) {
		// (1) Equal: Compare returns 0.
		u := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
		if got := Compare(u, u); got != 0 {
			t.Errorf("Compare(%s, %s) = %d, want 0", u, u, got)
		}
	})

	t.Run("FirstDifferingByte", func(t *testing.T) {
		// (2) The first byte that differs decides the result, even when a later
		// byte is larger in the other UUID.
		a := MustParse("00000000-0000-0000-0000-000000000100")
		b := MustParse("00000000-0000-0000-0000-0000000000ff")
		if got := Compare(a, b); got != 1 {
			t.Errorf("Compare(%s, %s) = %d, want 1", a, b, got)
		}
		if got := Compare(b, a); got != -1 {
			t.Errorf("Compare(%s, %s) = %d, want -1", b, a, got)
		}
	})

	t.Run("TailDifference", func(t *testing.T) {
		// (3) A difference in the tail, including the final (16th) byte,
		// participates in the comparison.
		a := MustParse("00000000-0000-0000-0000-000000000000")
		b := MustParse("00000000-0000-0000-0000-000000000001")
		if got := Compare(a, b); got != -1 {
			t.Errorf("Compare(%s, %s) = %d, want -1", a, b, got)
		}
		// Unsigned comparison at the final byte: 0x80 > 0x7f.
		c := MustParse("00000000-0000-0000-0000-000000000080")
		d := MustParse("00000000-0000-0000-0000-00000000007f")
		if got := Compare(c, d); got != 1 {
			t.Errorf("Compare(%s, %s) = %d, want 1", c, d, got)
		}
	})

	t.Run("Reverse", func(t *testing.T) {
		// (4) Swapping the arguments negates the sign: Compare(a,b) == -Compare(b,a).
		a := MustParse("00000000-0000-0000-0000-000000000000")
		b := MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff")
		if got, want := Compare(a, b), -Compare(b, a); got != want {
			t.Errorf("Compare(a,b) = %d, -Compare(b,a) = %d, want opposite signs", got, want)
		}
	})

	t.Run("SortIntegration", func(t *testing.T) {
		// (5) Compare can be used as the less function for ordinary UUID sorting.
		uuids := []UUID{
			MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			MustParse("00000000-0000-0000-0000-000000000000"),
			MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
			MustParse("80000000-0000-0000-0000-000000000000"),
			MustParse("7fffffff-ffff-ffff-ffff-ffffffffffff"),
		}
		sort.Slice(uuids, func(i, j int) bool { return Compare(uuids[i], uuids[j]) < 0 })
		for i := 1; i < len(uuids); i++ {
			if Compare(uuids[i-1], uuids[i]) > 0 {
				t.Errorf("result not sorted at %d: %s > %s", i, uuids[i-1], uuids[i])
			}
		}
	})
}
