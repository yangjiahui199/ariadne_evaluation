// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"sort"
	"testing"
)

// TestCompare is a table-driven test for the basic lexicographic semantics of
// Compare: equality, less/greater, the first differing byte deciding the
// result, and the last byte (byte[15]) participating in the comparison. Each
// case also asserts the comparator contract: antisymmetry
// (Compare(a, b) == -Compare(b, a)), a return value restricted to -1/0/+1,
// and purity (arguments are not modified and their String representation is
// unchanged).
func TestCompare(t *testing.T) {
	allFF := UUID{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff}
	firstByteDiff := UUID{0x01} // differs from Nil only at byte[0]
	lastByteDiff := UUID{       // differs from Nil only at byte[15]
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01,
	}
	// a has a larger byte[1], but a smaller byte[0]; the first differing byte
	// must decide the result.
	firstByteDecidesA := UUID{
		0x00, 0xff, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
	}
	firstByteDecidesB := UUID{
		0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
	}

	tests := []struct {
		name string
		a, b UUID
		want int
	}{
		{"equal nil", Nil, Nil, 0},
		{"equal all ff", allFF, allFF, 0},
		{"nil less than ff", Nil, allFF, -1},
		{"ff greater than nil", allFF, Nil, 1},
		{"first byte differs", Nil, firstByteDiff, -1},
		{"last byte differs", Nil, lastByteDiff, -1},
		{"first differing byte decides", firstByteDecidesA, firstByteDecidesB, -1},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			a, b := tt.a, tt.b
			if got := Compare(a, b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", a, b, got, tt.want)
			}
			// Return value must always be one of -1, 0, +1.
			switch Compare(a, b) {
			case -1, 0, 1:
			default:
				t.Errorf("Compare(%v, %v) returned an out-of-range value", a, b)
			}
			// Antisymmetry: Compare(a, b) == -Compare(b, a).
			if got := Compare(b, a); got != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", b, a, got, -tt.want)
			}
			// Purity: arguments must not be modified and their String
			// representation must be unchanged.
			aCopy, bCopy := a, b
			aStr, bStr := a.String(), b.String()
			Compare(a, b)
			if a != aCopy || b != bCopy {
				t.Errorf("Compare modified its arguments: a %v -> %v, b %v -> %v", aCopy, a, bCopy, b)
			}
			if got := a.String(); got != aStr {
				t.Errorf("Compare changed a.String(): %q -> %q", aStr, got)
			}
			if got := b.String(); got != bStr {
				t.Errorf("Compare changed b.String(): %q -> %q", bStr, got)
			}
		})
	}
}

// TestCompareEveryBytePosition verifies that every one of the 16 bytes
// participates in the comparison: for each position i, two UUIDs that differ
// only at byte[i] must be ordered by that byte. This covers the complete
// 16-byte representation, including the first byte (byte[0]) and the last
// byte (byte[15]).
func TestCompareEveryBytePosition(t *testing.T) {
	for i := 0; i < 16; i++ {
		lo := UUID{}
		hi := UUID{}
		hi[i] = 0x01

		if got := Compare(lo, hi); got != -1 {
			t.Errorf("byte[%d]: Compare(lo, hi) = %d, want -1", i, got)
		}
		if got := Compare(hi, lo); got != 1 {
			t.Errorf("byte[%d]: Compare(hi, lo) = %d, want 1", i, got)
		}
	}
}

// TestCompareUnsignedBytes verifies that bytes are compared as unsigned
// values in 0..255, not as signed int8 (-128..127): 0x80 must compare greater
// than 0x7F at any byte position.
func TestCompareUnsignedBytes(t *testing.T) {
	at := func(i int, b byte) UUID {
		var u UUID
		u[i] = b
		return u
	}

	tests := []struct {
		name      string
		high, low UUID
	}{
		{"byte 0", at(0, 0x80), at(0, 0x7f)},
		{"byte 6", at(6, 0x80), at(6, 0x7f)},
		{"byte 15", at(15, 0x80), at(15, 0x7f)},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.high, tt.low); got != 1 {
				t.Errorf("Compare(%v, %v) = %d, want 1 (unsigned byte order)", tt.high, tt.low, got)
			}
			if got := Compare(tt.low, tt.high); got != -1 {
				t.Errorf("Compare(%v, %v) = %d, want -1 (unsigned byte order)", tt.low, tt.high, got)
			}
		})
	}
}

// TestCompareNotVersionOrTimeOrdering verifies that Compare is a pure
// byte-by-byte lexicographic ordering, not a version-nibble or timestamp
// ordering. When an earlier byte differs, it decides the result even if it
// contradicts the version nibble; and identical timestamp bytes (0..7) still
// compare by the remaining bytes.
func TestCompareNotVersionOrTimeOrdering(t *testing.T) {
	// a has the smaller byte[0] (0x00) but version 4 (byte[6] = 0x40); b has
	// the larger byte[0] (0x01) but version 1 (byte[6] = 0x10). A
	// version-first ordering would rank a above b; byte order puts a < b.
	versionA := UUID{}
	versionA[6] = 0x40
	versionB := UUID{0x01}
	versionB[6] = 0x10

	// a and b share the first 8 bytes (timestamp field) and differ only at
	// byte[15] (node field); a timestamp-only ordering would treat them as
	// equal, but the full 16-byte order makes a < b.
	timeA := UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08}
	timeB := timeA
	timeB[15] = 0x01

	tests := []struct {
		name   string
		a, b   UUID
		wantAB int
	}{
		{"byte order decides over version nibble", versionA, versionB, -1},
		{"remaining bytes decide after equal timestamp", timeA, timeB, -1},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.wantAB {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.wantAB)
			}
			if got := Compare(tt.b, tt.a); got != -tt.wantAB {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.b, tt.a, got, -tt.wantAB)
			}
		})
	}
}

// TestCompareTransitivity verifies the transitivity of Compare, which is
// required for it to act as a valid sort comparator: a<b and b<c imply a<c,
// and a==b and b==c imply a==c.
func TestCompareTransitivity(t *testing.T) {
	byte0Lo := UUID{}
	byte0Mid := UUID{0x01}
	byte0Hi := UUID{0x02}

	byte1Lo := UUID{0x01}
	byte1Mid := UUID{0x01, 0x01}
	byte1Hi := UUID{0x01, 0x02}

	equal := UUID{0x12, 0x34, 0x56, 0x78, 0x9a, 0xbc, 0xde, 0xf0, 0x12, 0x34, 0x56, 0x78, 0x9a, 0xbc, 0xde, 0xf0}

	tests := []struct {
		name                   string
		a, b, c                UUID
		wantAB, wantBC, wantAC int
	}{
		{"strict transitivity at byte 0", byte0Lo, byte0Mid, byte0Hi, -1, -1, -1},
		{"strict transitivity at byte 1", byte1Lo, byte1Mid, byte1Hi, -1, -1, -1},
		{"equal transitivity", equal, equal, equal, 0, 0, 0},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.wantAB {
				t.Fatalf("premise Compare(a, b) = %d, want %d", got, tt.wantAB)
			}
			if got := Compare(tt.b, tt.c); got != tt.wantBC {
				t.Fatalf("premise Compare(b, c) = %d, want %d", got, tt.wantBC)
			}
			if got := Compare(tt.a, tt.c); got != tt.wantAC {
				t.Errorf("Compare(a, c) = %d, want %d (transitivity)", got, tt.wantAC)
			}
		})
	}
}

// TestCompareSortStable verifies that Compare works as a plain sort
// comparator: after sorting with sort.SliceStable the slice is non-decreasing
// (adjacent Compare <= 0) and preserves the original multiset of UUIDs.
func TestCompareSortStable(t *testing.T) {
	nilUUID := Nil
	a := UUID{0x01}
	b := UUID{0x01, 0x01}
	c := UUID{0x02}
	d := UUID{0x7f}
	e := UUID{0x80}

	tests := []struct {
		name string
		in   []UUID
	}{
		{"mixed with duplicates", []UUID{e, nilUUID, c, a, b, a, d}},
		{"already sorted", []UUID{nilUUID, a, b, c, d, e}},
		{"reverse sorted", []UUID{e, d, c, b, a, nilUUID}},
		{"all equal", []UUID{a, a, a, a}},
		{"single element", []UUID{nilUUID}},
		{"empty", []UUID{}},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			sorted := append([]UUID(nil), tt.in...)
			sort.SliceStable(sorted, func(i, j int) bool {
				return Compare(sorted[i], sorted[j]) < 0
			})

			// Non-decreasing: adjacent elements must not be in descending order.
			for i := 1; i < len(sorted); i++ {
				if got := Compare(sorted[i-1], sorted[i]); got > 0 {
					t.Fatalf("sorted[%d]=%v > sorted[%d]=%v (Compare=%d)", i-1, sorted[i-1], i, sorted[i], got)
				}
			}
			// The multiset must be unchanged by sorting.
			if !sameMultiset(tt.in, sorted) {
				t.Errorf("sort changed the set of elements: in=%v out=%v", tt.in, sorted)
			}
		})
	}
}

// sameMultiset reports whether a and b contain the same UUIDs with the same
// multiplicity.
func sameMultiset(a, b []UUID) bool {
	if len(a) != len(b) {
		return false
	}
	counts := make(map[UUID]int, len(a))
	for _, u := range a {
		counts[u]++
	}
	for _, u := range b {
		counts[u]--
		if counts[u] < 0 {
			return false
		}
	}
	for _, n := range counts {
		if n != 0 {
			return false
		}
	}
	return true
}
