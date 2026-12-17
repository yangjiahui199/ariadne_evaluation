// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"sort"
	"testing"
)

// withByte returns a copy of base with the byte at index i set to b.
func withByte(base UUID, i int, b byte) UUID {
	base[i] = b
	return base
}

func TestCompare(t *testing.T) {
	// base is an arbitrary 16-byte reference used to isolate single-byte changes.
	base := UUID{
		0x00, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77,
		0x88, 0x99, 0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff,
	}

	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "equal",
			a:    base,
			b:    base,
			want: 0,
		},

		// Only the first byte differs: that byte alone decides the result.
		{
			name: "first byte less",
			a:    withByte(base, 0, 0x00),
			b:    withByte(base, 0, 0x01),
			want: -1,
		},
		{
			name: "first byte greater",
			a:    withByte(base, 0, 0x01),
			b:    withByte(base, 0, 0x00),
			want: 1,
		},

		// Only the last byte (index 15) differs: it still participates in the
		// comparison and is not ignored.
		{
			name: "last byte less",
			a:    withByte(base, 15, 0x00),
			b:    withByte(base, 15, 0x01),
			want: -1,
		},
		{
			name: "last byte greater",
			a:    withByte(base, 15, 0x01),
			b:    withByte(base, 15, 0x00),
			want: 1,
		},

		// Bytes are compared as unsigned values, so values with the high bit set
		// (0x80 and above) sort above 0x7f and below 0xff.
		{
			name: "unsigned 0x7f vs 0x80",
			a:    withByte(base, 0, 0x7f),
			b:    withByte(base, 0, 0x80),
			want: -1,
		},
		{
			name: "unsigned 0x80 vs 0x7f",
			a:    withByte(base, 0, 0x80),
			b:    withByte(base, 0, 0x7f),
			want: 1,
		},
		{
			name: "unsigned 0x00 vs 0xff",
			a:    withByte(base, 0, 0x00),
			b:    withByte(base, 0, 0xff),
			want: -1,
		},
		{
			name: "unsigned 0xff vs 0x00",
			a:    withByte(base, 0, 0xff),
			b:    withByte(base, 0, 0x00),
			want: 1,
		},

		// Compare follows raw byte order, not the UUID version bits or any
		// timestamp ordering derived from them.
		{
			name: "raw byte order not version bits",
			// a has version 4 (byte 6 = 0x40), b has version 5 (byte 6 = 0x50),
			// but a is lexicographically larger because a[0] > b[0].
			a:    UUID{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x50, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
		{
			name: "raw byte order not timestamp order",
			// RFC 4122 v1 stores the least-significant timestamp bits (time_low)
			// in the first four bytes, so byte order can disagree with numeric
			// timestamp order. a has a smaller timestamp but is lexicographically
			// larger because its leading bytes are 0xff.
			a:    UUID{0xff, 0xff, 0xff, 0xff, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

// sign returns -1, 0, or 1 according to the sign of x.
func sign(x int) int {
	switch {
	case x < 0:
		return -1
	case x > 0:
		return 1
	default:
		return 0
	}
}

// TestCompareAntisymmetric verifies the antisymmetry of Compare as an ordering
// comparator: sign(Compare(a, b)) == -sign(Compare(b, a)), and when a and b are
// equal both comparisons return 0.
func TestCompareAntisymmetric(t *testing.T) {
	base := UUID{
		0x00, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77,
		0x88, 0x99, 0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff,
	}

	pairs := []struct {
		name string
		a, b UUID
	}{
		{name: "equal", a: base, b: base},
		{name: "first byte less", a: withByte(base, 0, 0x00), b: withByte(base, 0, 0x01)},
		{name: "first byte greater", a: withByte(base, 0, 0x01), b: withByte(base, 0, 0x00)},
		{name: "last byte less", a: withByte(base, 15, 0x00), b: withByte(base, 15, 0x01)},
		{name: "unsigned high bit", a: withByte(base, 0, 0x80), b: withByte(base, 0, 0x7f)},
	}

	for _, tt := range pairs {
		t.Run(tt.name, func(t *testing.T) {
			ab := Compare(tt.a, tt.b)
			ba := Compare(tt.b, tt.a)
			if sign(ab) != -sign(ba) {
				t.Errorf("sign(Compare(a, b)) = %d, sign(Compare(b, a)) = %d; want opposite signs", sign(ab), sign(ba))
			}
			if tt.a == tt.b && (ab != 0 || ba != 0) {
				t.Errorf("equal UUIDs: Compare(a, b) = %d, Compare(b, a) = %d; want both 0", ab, ba)
			}
		})
	}
}

// TestCompareTransitive verifies transitivity: if Compare(a, b) < 0 and
// Compare(b, c) < 0 then Compare(a, c) < 0, using an ascending a < b < c
// sequence.
func TestCompareTransitive(t *testing.T) {
	zero := UUID{}
	a := zero
	b := withByte(zero, 0, 0x01)
	c := withByte(zero, 0, 0x02)

	ab := Compare(a, b)
	bc := Compare(b, c)
	if ab >= 0 {
		t.Fatalf("Compare(a, b) = %d, want < 0", ab)
	}
	if bc >= 0 {
		t.Fatalf("Compare(b, c) = %d, want < 0", bc)
	}
	if ac := Compare(a, c); ac >= 0 {
		t.Fatalf("Compare(a, c) = %d, want < 0 (transitivity violated)", ac)
	}
}

// TestCompareDoesNotMutate verifies Compare is a pure comparator: it leaves the
// 16-byte values of both operands unchanged and does not alter their String()
// representation.
func TestCompareDoesNotMutate(t *testing.T) {
	a := UUID{
		0x00, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77,
		0x88, 0x99, 0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff,
	}
	b := withByte(a, 15, 0x00)

	beforeA, beforeB := a, b
	beforeAStr, beforeBStr := a.String(), b.String()

	// Exercise the comparator in both directions.
	_ = Compare(a, b)
	_ = Compare(b, a)

	if a != beforeA {
		t.Errorf("Compare modified a: got %v, want %v", a, beforeA)
	}
	if b != beforeB {
		t.Errorf("Compare modified b: got %v, want %v", b, beforeB)
	}
	if got := a.String(); got != beforeAStr {
		t.Errorf("Compare changed a.String(): got %q, want %q", got, beforeAStr)
	}
	if got := b.String(); got != beforeBStr {
		t.Errorf("Compare changed b.String(): got %q, want %q", got, beforeBStr)
	}
}

// TestCompareSortingIntegration verifies Compare works as an ordinary UUID sort
// comparator: using it as the less function of sort.Slice reorders a slice into
// the ascending 16-byte lexicographic order defined by Compare, and the result
// is a pure permutation of the input (no element added, dropped, or altered).
func TestCompareSortingIntegration(t *testing.T) {
	// unsorted deliberately mixes leading-byte, trailing-byte, unsigned high-bit
	// and equal values so the sort must reorder across the full byte range.
	unsorted := []UUID{
		{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff},
		{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
		{0x00, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88, 0x99, 0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xfe},
		{0x00, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88, 0x99, 0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff},
		{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
		{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
	}

	// Snapshot the input multiset before sorting so we can prove the sort is a
	// pure permutation that neither adds, drops, nor alters any UUID.
	before := make([]UUID, len(unsorted))
	copy(before, unsorted)

	// Sort using Compare as the ordinary less comparator.
	sort.Slice(unsorted, func(i, j int) bool {
		return Compare(unsorted[i], unsorted[j]) < 0
	})

	// The slice must now be in non-decreasing Compare order.
	for i := 1; i < len(unsorted); i++ {
		if got := Compare(unsorted[i-1], unsorted[i]); got > 0 {
			t.Fatalf("Compare(sorted[%d], sorted[%d]) = %d, want <= 0; sorted = %v", i-1, i, got, unsorted)
		}
	}

	// The sorted slice must contain exactly the same multiset of UUIDs.
	counts := make(map[UUID]int, len(before))
	for _, u := range before {
		counts[u]++
	}
	for _, u := range unsorted {
		counts[u]--
	}
	for u, n := range counts {
		if n != 0 {
			t.Errorf("sort changed the UUID multiset: %v count delta = %d, want 0", u, n)
		}
	}
}
