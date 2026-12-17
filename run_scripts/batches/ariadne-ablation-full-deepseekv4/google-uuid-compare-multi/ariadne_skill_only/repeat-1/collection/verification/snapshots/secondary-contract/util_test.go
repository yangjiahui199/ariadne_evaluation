// Copyright 2024 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"bytes"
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
