// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"sort"
	"testing"
)

func TestCompare(t *testing.T) {
	for _, tt := range []struct {
		name string
		a, b UUID
		want int
	}{
		{"equal nil", Nil, Nil, 0},
		{"equal max", Max, Max, 0},
		{"equal parsed", MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"), MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"), 0},
		{"nil less than max", Nil, Max, -1},
		{"max greater than nil", Max, Nil, 1},
		{"first byte less", MustParse("01000000-0000-0000-0000-000000000000"), MustParse("02000000-0000-0000-0000-000000000000"), -1},
		{"first byte greater", MustParse("02000000-0000-0000-0000-000000000000"), MustParse("01000000-0000-0000-0000-000000000000"), 1},
		{"last byte less", MustParse("00000000-0000-0000-0000-000000000001"), MustParse("00000000-0000-0000-0000-000000000002"), -1},
		{"last byte greater", MustParse("00000000-0000-0000-0000-000000000002"), MustParse("00000000-0000-0000-0000-000000000001"), 1},
	} {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			if got := Compare(tt.b, tt.a); got != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.b, tt.a, got, -tt.want)
			}
		})
	}
}

func TestCompareFull16BytesAndBoundaries(t *testing.T) {
	// v1 and v7 UUIDs that differ only at the version nibble (byte 6).
	v1 := MustParse("00000000-0000-1000-8000-000000000000")
	v7 := MustParse("00000000-0000-7000-8000-000000000000")

	for _, tt := range []struct {
		name string
		a, b UUID
		want int
	}{
		{
			// The first differing byte decides the result, even though every
			// later byte of the smaller UUID is larger.
			name: "first differing byte decides despite larger tail",
			a:    MustParse("01ffffffffffffffffffffffffffffff"),
			b:    MustParse("02000000000000000000000000000000"),
			want: -1,
		},
		{
			// The 16th byte participates when the first 15 bytes are equal.
			name: "last byte participates with equal prefix",
			a:    MustParse("fffffffffffffffffffffffffffffffe"),
			b:    MustParse("ffffffffffffffffffffffffffffffff"),
			want: -1,
		},
		{
			// Bytes are compared as unsigned values: 0x80 > 0x7f even though
			// 0x80 has its sign bit set.
			name: "unsigned 0x80 greater than 0x7f",
			a:    MustParse("80000000000000000000000000000000"),
			b:    MustParse("7fffffffffffffffffffffffffffffff"),
			want: 1,
		},
		{
			name: "unsigned 0x80 greater than 0x01",
			a:    MustParse("80000000000000000000000000000000"),
			b:    MustParse("01000000000000000000000000000000"),
			want: 1,
		},
		{
			// The version nibble is just another byte (0x10 < 0x70), not a
			// version-number or timestamp ordering.
			name: "version nibble compared as raw byte",
			a:    v1,
			b:    v7,
			want: -1,
		},
		{
			// A v7 UUID with a smaller leading byte sorts before a v1 UUID with
			// a larger leading byte: comparison is byte order, not version.
			name: "byte order not version number",
			a:    MustParse("10000000-0000-7000-8000-000000000000"),
			b:    MustParse("20000000-0000-1000-8000-000000000000"),
			want: -1,
		},
	} {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			if got := Compare(tt.b, tt.a); got != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.b, tt.a, got, -tt.want)
			}
		})
	}
}

func TestCompareSortingComparator(t *testing.T) {
	// A mix of UUIDs spanning low, high and sign-bit-set leading bytes, plus a
	// near-duplicate pair differing only in the last byte, to exercise the
	// comparator properties on realistic sort inputs.
	uuids := []UUID{
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("80000000-0000-0000-0000-000000000000"),
		MustParse("7fffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d478"),
	}

	// Antisymmetry and reflexivity across all ordered pairs.
	for i, a := range uuids {
		if got := Compare(a, a); got != 0 {
			t.Errorf("Compare(%v, %v) = %d, want 0", a, a, got)
		}
		for j, b := range uuids {
			if ab, ba := Compare(a, b), Compare(b, a); ab != -ba {
				t.Errorf("antisymmetry violated for (%d,%d): Compare(%v,%v)=%d, Compare(%v,%v)=%d",
					i, j, a, b, ab, b, a, ba)
			}
		}
	}

	// Transitivity across all triples: Compare(a,b) <= 0 and Compare(b,c) <= 0
	// must imply Compare(a,c) <= 0.
	for i, a := range uuids {
		for j, b := range uuids {
			if Compare(a, b) > 0 {
				continue
			}
			for k, c := range uuids {
				if Compare(b, c) > 0 {
					continue
				}
				if got := Compare(a, c); got > 0 {
					t.Errorf("transitivity violated for (%d,%d,%d): Compare(%v,%v)<=0 and Compare(%v,%v)<=0 but Compare(%v,%v)=%d",
						i, j, k, a, b, b, c, a, c, got)
				}
			}
		}
	}

	// Snapshot the values and String() representations before any mutation.
	before := make([]UUID, len(uuids))
	copy(before, uuids)
	beforeStrings := make(map[string]bool, len(uuids))
	for _, u := range uuids {
		beforeStrings[u.String()] = true
	}

	// Sort using Compare as the comparator.
	sort.Slice(uuids, func(i, j int) bool { return Compare(uuids[i], uuids[j]) < 0 })

	// The slice must now be in ascending order.
	for i := 1; i < len(uuids); i++ {
		if Compare(uuids[i-1], uuids[i]) > 0 {
			t.Errorf("slice not sorted ascending at index %d: %v > %v", i, uuids[i-1], uuids[i])
		}
	}

	// Values must be unchanged (as a multiset) and each String() representation
	// must remain one of the pre-sort representations.
	sort.Slice(before, func(i, j int) bool { return Compare(before[i], before[j]) < 0 })
	for i := range uuids {
		if uuids[i] != before[i] {
			t.Errorf("UUID value changed at index %d: got %v, want %v", i, uuids[i], before[i])
		}
		if !beforeStrings[uuids[i].String()] {
			t.Errorf("String() representation changed for %v: %q not in pre-sort set", uuids[i], uuids[i].String())
		}
	}
}
