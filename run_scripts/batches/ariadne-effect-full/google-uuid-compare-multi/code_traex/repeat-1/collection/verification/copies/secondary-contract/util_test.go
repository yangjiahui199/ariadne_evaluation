// Copyright 2026 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"sort"
	"testing"
)

func TestCompareEqual(t *testing.T) {
	u := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
	if got := Compare(u, u); got != 0 {
		t.Fatalf("Compare(self) = %d, want 0", got)
	}
	v := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
	if got := Compare(u, v); got != 0 {
		t.Fatalf("Compare(equal) = %d, want 0", got)
	}
}

func TestCompareLess(t *testing.T) {
	u := MustParse("00000000-0000-0000-0000-000000000000")
	v := MustParse("00000000-0000-0000-0000-000000000001")
	if got := Compare(u, v); got >= 0 {
		t.Fatalf("Compare(less) = %d, want -1", got)
	}
	if got := Compare(v, u); got <= 0 {
		t.Fatalf("Compare(greater) = %d, want +1", got)
	}
}

func TestCompareByteOrder(t *testing.T) {
	// The comparison must be a total order over the 16-byte binary
	// representation, independent of String() text or version/variant
	// semantics. A larger first byte always wins, even when the textual
	// version differs.
	u := UUID{0x00, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff}
	v := UUID{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	if got := Compare(u, v); got >= 0 {
		t.Fatalf("Compare(%v, %v) = %d, want -1", u, v, got)
	}
	if got := Compare(v, u); got <= 0 {
		t.Fatalf("Compare(%v, %v) = %d, want +1", v, u, got)
	}
}

func TestCompareSort(t *testing.T) {
	uuids := UUIDs{
		MustParse("00000000-0000-0000-0000-000000000002"),
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
	}
	sort.Slice(uuids, func(i, j int) bool {
		return Compare(uuids[i], uuids[j]) < 0
	})
	want := []string{
		"00000000-0000-0000-0000-000000000000",
		"00000000-0000-0000-0000-000000000001",
		"00000000-0000-0000-0000-000000000002",
	}
	for i, u := range uuids {
		if got := u.String(); got != want[i] {
			t.Fatalf("sorted[%d] = %q, want %q", i, got, want[i])
		}
	}
}

func TestCompareLastByte(t *testing.T) {
	// The 16th (final) byte must participate in the comparison: two UUIDs that
	// differ only in the last byte are not equal and order by that byte.
	a := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	b := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01}
	if got := Compare(a, b); got >= 0 {
		t.Fatalf("Compare(last byte a<b) = %d, want -1", got)
	}
	if got := Compare(b, a); got <= 0 {
		t.Fatalf("Compare(last byte a>b) = %d, want +1", got)
	}
}

func TestCompareUnsignedBytes(t *testing.T) {
	// Bytes are compared as unsigned values: 0x80 (128) > 0x7f (127), even
	// though 0x80 has the high bit set. A signed comparison would report the
	// opposite order.
	a := UUID{0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	b := UUID{0x7f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	if got := Compare(a, b); got <= 0 {
		t.Fatalf("Compare(0x80, 0x7f) = %d, want +1", got)
	}
	if got := Compare(b, a); got >= 0 {
		t.Fatalf("Compare(0x7f, 0x80) = %d, want -1", got)
	}
}

func TestCompareNotVersionOrdering(t *testing.T) {
	// Ordering follows raw byte comparison, not UUID version or timestamp
	// semantics: a version-4 UUID whose first byte is smaller sorts before a
	// version-1 UUID whose first byte is larger.
	a := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	b := UUID{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	if got := Compare(a, b); got >= 0 {
		t.Fatalf("Compare(version4 first-byte-small, version1 first-byte-large) = %d, want -1", got)
	}
	if got := Compare(b, a); got <= 0 {
		t.Fatalf("Compare(version1 first-byte-large, version4 first-byte-small) = %d, want +1", got)
	}
}
