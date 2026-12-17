// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"bytes"
	"fmt"
	"sort"
	"testing"
)

func TestCompare(t *testing.T) {
	known := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")

	tests := []struct {
		name string
		a, b UUID
		want int
	}{
		{
			name: "nil uuid equals itself",
			a:    Nil,
			b:    Nil,
			want: 0,
		},
		{
			name: "known uuid equals itself",
			a:    known,
			b:    known,
			want: 0,
		},
		{
			name: "last byte distinguishes a less than b",
			a:    MustParse("00000000-0000-0000-0000-000000000001"),
			b:    MustParse("00000000-0000-0000-0000-000000000002"),
			want: -1,
		},
		{
			name: "last byte distinguishes a greater than b",
			a:    MustParse("00000000-0000-0000-0000-000000000002"),
			b:    MustParse("00000000-0000-0000-0000-000000000001"),
			want: 1,
		},
		{
			// Bytes are compared as unsigned values: 0x80 (128) sorts after
			// 0x7f (127), not before it as it would under signed comparison.
			name: "unsigned bytes 0x80 greater than 0x7f",
			a:    uuidWithByte(0, 0x80),
			b:    uuidWithByte(0, 0x7f),
			want: 1,
		},
		{
			name: "unsigned bytes 0x80 less than 0xff",
			a:    uuidWithByte(0, 0x80),
			b:    uuidWithByte(0, 0xff),
			want: -1,
		},
		{
			// The version/variant nibbles are ordinary bytes: comparison does
			// not reorder UUIDs by version number or timestamp, it only looks
			// at the first byte that differs.
			name: "version nibble compared as a byte",
			a:    MustParse("00000000-0000-1000-0000-000000000000"),
			b:    MustParse("00000000-0000-2000-0000-000000000000"),
			want: -1,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%s, %s) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			if got, want := Compare(tt.b, tt.a), -tt.want; got != want {
				t.Errorf("Compare(%s, %s) = %d, want %d", tt.b, tt.a, got, want)
			}
		})
	}
}

// TestCompareBytePositions verifies that all 16 bytes take part in the
// comparison: two UUIDs that differ at only a single byte are distinguished
// regardless of that byte's position. This covers the first byte, the last
// byte and every position in between.
func TestCompareBytePositions(t *testing.T) {
	for i := 0; i < 16; i++ {
		i := i // capture for older Go loop semantics
		var a, b UUID
		a[i], b[i] = 0x01, 0x02
		t.Run(fmt.Sprintf("byte %d", i), func(t *testing.T) {
			if got := Compare(a, b); got != -1 {
				t.Errorf("Compare(%x, %x) = %d, want -1", a, b, got)
			}
			if got := Compare(b, a); got != 1 {
				t.Errorf("Compare(%x, %x) = %d, want 1", b, a, got)
			}
		})
	}
}

// TestCompareMatchesBytesCompare asserts that Compare is exactly the raw
// byte-wise ordering, so no interpretation of version, variant or timestamp
// fields can change the result.
func TestCompareMatchesBytesCompare(t *testing.T) {
	uuids := []UUID{
		Nil,
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("00000000-0000-1000-8000-000000000000"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
	for _, a := range uuids {
		for _, b := range uuids {
			if got, want := Compare(a, b), bytes.Compare(a[:], b[:]); got != want {
				t.Errorf("Compare(%s, %s) = %d, want bytes.Compare = %d", a, b, got, want)
			}
		}
	}
}

// uuidWithByte returns a UUID with every byte zero except the byte at index i.
func uuidWithByte(i int, b byte) UUID {
	var u UUID
	u[i] = b
	return u
}

// compareTestUUIDs returns a fixed, diverse set of UUIDs used by the
// ordering-property tests. It includes three value-equal UUIDs (Nil, the zero
// value and an explicitly parsed all-zero UUID) plus distinct values that
// differ at the last byte, in the version/variant bytes and across the whole
// 16-byte range, so antisymmetry, transitivity and no-mutation are exercised
// over both equal and strictly ordered inputs.
func compareTestUUIDs() []UUID {
	return []UUID{
		Nil,
		UUID{},
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("00000000-0000-1000-8000-000000000000"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
}

// TestCompareAntisymmetry verifies Compare is antisymmetric: for every pair
// of UUIDs in the sample set, Compare(a, b) == -Compare(b, a), and every UUID
// compares equal to itself.
func TestCompareAntisymmetry(t *testing.T) {
	uuids := compareTestUUIDs()
	for _, a := range uuids {
		if got := Compare(a, a); got != 0 {
			t.Errorf("Compare(%s, %s) = %d, want 0", a, a, got)
		}
		for _, b := range uuids {
			ab, ba := Compare(a, b), Compare(b, a)
			if ab != -ba {
				t.Errorf("Compare(%s, %s) = %d, Compare(%s, %s) = %d, want antisymmetry", a, b, ab, b, a, ba)
			}
		}
	}
}

// TestCompareTransitivity verifies Compare is transitive: a < b and b < c
// imply a < c, and a == b and b == c imply a == c.
func TestCompareTransitivity(t *testing.T) {
	uuids := compareTestUUIDs()
	for _, a := range uuids {
		for _, b := range uuids {
			for _, c := range uuids {
				ab, bc, ac := Compare(a, b), Compare(b, c), Compare(a, c)
				if ab < 0 && bc < 0 && ac >= 0 {
					t.Errorf("Compare(%s, %s) < 0 and Compare(%s, %s) < 0, but Compare(%s, %s) = %d, want < 0", a, b, b, c, a, c, ac)
				}
				if ab == 0 && bc == 0 && ac != 0 {
					t.Errorf("Compare(%s, %s) == 0 and Compare(%s, %s) == 0, but Compare(%s, %s) = %d, want 0", a, b, b, c, a, c, ac)
				}
			}
		}
	}
}

// TestCompareDoesNotMutate verifies Compare is a pure function: calling it
// does not change either argument's underlying 16-byte value.
func TestCompareDoesNotMutate(t *testing.T) {
	uuids := compareTestUUIDs()
	for _, a := range uuids {
		for _, b := range uuids {
			aBefore, bBefore := a, b
			Compare(a, b)
			if a != aBefore {
				t.Errorf("Compare(%s, %s) mutated a: %x -> %x", a, b, aBefore, a)
			}
			if b != bBefore {
				t.Errorf("Compare(%s, %s) mutated b: %x -> %x", a, b, bBefore, b)
			}
		}
	}
}

// TestComparePreservesString verifies Compare does not change either
// argument's String representation.
func TestComparePreservesString(t *testing.T) {
	uuids := compareTestUUIDs()
	for _, a := range uuids {
		for _, b := range uuids {
			aBefore, bBefore := a.String(), b.String()
			Compare(a, b)
			if got := a.String(); got != aBefore {
				t.Errorf("Compare(%s, %s) changed a.String(): %q -> %q", a, b, aBefore, got)
			}
			if got := b.String(); got != bBefore {
				t.Errorf("Compare(%s, %s) changed b.String(): %q -> %q", a, b, bBefore, got)
			}
		}
	}
}

// TestCompareSortSlice verifies that Compare can be used directly as the less
// function for the standard library sort: sorting a shuffled slice of UUIDs
// with sort.Slice produces a sequence that is non-decreasing under Compare,
// and the sort only permutes elements without changing any UUID's 16-byte
// value or String representation.
func TestCompareSortSlice(t *testing.T) {
	unsorted := []UUID{
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("00000000-0000-1000-8000-000000000000"),
		Nil,
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("00000000-0000-0000-0000-000000000000"),
	}

	// Snapshot each input UUID's value and String form before sorting so the
	// no-mutation guarantee can be checked against the sorted result.
	type snapshot struct {
		value UUID
		str   string
	}
	before := make([]snapshot, len(unsorted))
	for i, u := range unsorted {
		before[i] = snapshot{value: u, str: u.String()}
	}

	sorted := append([]UUID(nil), unsorted...)
	sort.Slice(sorted, func(i, j int) bool {
		return Compare(sorted[i], sorted[j]) < 0
	})

	// The sorted sequence must be non-decreasing under Compare.
	for i := 1; i < len(sorted); i++ {
		if c := Compare(sorted[i-1], sorted[i]); c > 0 {
			t.Errorf("Compare(sorted[%d]=%s, sorted[%d]=%s) = %d, want <= 0", i-1, sorted[i-1], i, sorted[i], c)
		}
	}

	// Sorting must be a pure permutation: every sorted element matches a
	// pre-sort snapshot by value and String form, and every snapshot is still
	// present. This proves no UUID's value or String representation changed.
	matched := make([]bool, len(before))
	for _, u := range sorted {
		found := false
		for j, s := range before {
			if !matched[j] && u == s.value && u.String() == s.str {
				matched[j] = true
				found = true
				break
			}
		}
		if !found {
			t.Errorf("sorted slice contains a UUID whose value or String form was not present before sorting: %s", u)
		}
	}
	for j, s := range before {
		if !matched[j] {
			t.Errorf("sorted slice lost pre-sort UUID %s (%q)", s.value, s.str)
		}
	}
}
