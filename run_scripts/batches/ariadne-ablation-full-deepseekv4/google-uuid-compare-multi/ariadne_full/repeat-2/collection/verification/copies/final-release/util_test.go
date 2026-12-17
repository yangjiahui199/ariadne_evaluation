// Copyright 2026 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"sort"
	"testing"
)

func TestCompare(t *testing.T) {
	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "equal nil uuid",
			a:    UUID{},
			b:    UUID{},
			want: 0,
		},
		{
			name: "equal non-zero uuid",
			a:    MustParse("12345678-90ab-cdef-1234-567890abcdef"),
			b:    MustParse("12345678-90ab-cdef-1234-567890abcdef"),
			want: 0,
		},
		{
			name: "a less than b at first byte",
			a:    UUID{0x00},
			b:    UUID{0x01},
			want: -1,
		},
		{
			name: "a greater than b at first byte",
			a:    UUID{0x01},
			b:    UUID{0x00},
			want: 1,
		},
		{
			name: "a less than b at middle byte",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
			want: -1,
		},
		{
			name: "a greater than b at middle byte",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
		{
			name: "a less than b at last byte",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
			want: -1,
		},
		{
			name: "a greater than b at last byte",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
		{
			name: "unsigned byte comparison",
			a:    UUID{0x80},
			b:    UUID{0x7f},
			want: 1,
		},
		{
			name: "first differing byte decides regardless of later bytes",
			a:    UUID{0: 0x01, 1: 0xff},
			b:    UUID{0: 0x02, 1: 0x00},
			want: -1,
		},
		{
			name: "raw byte order not version-based ordering",
			// byte 6's high nibble holds the UUID version (4 vs 1), but the
			// raw byte at index 0 (0x01 vs 0x02) still determines the result.
			a:    UUID{0: 0x01, 6: 0x40},
			b:    UUID{0: 0x02, 6: 0x10},
			want: -1,
		},
		{
			name: "bytes after timestamp region decide result",
			// v1 UUIDs store the timestamp in bytes 0-7; identical leading
			// bytes with a difference at byte 8 must still be reflected.
			a:    UUID{0: 0x00, 1: 0x00, 2: 0x00, 3: 0x00, 4: 0x00, 5: 0x00, 6: 0x10, 7: 0x00, 8: 0x80},
			b:    UUID{0: 0x00, 1: 0x00, 2: 0x00, 3: 0x00, 4: 0x00, 5: 0x00, 6: 0x10, 7: 0x00, 8: 0x00},
			want: 1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			if got := Compare(tt.b, tt.a); got != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d (antisymmetry)", tt.b, tt.a, got, -tt.want)
			}
		})
	}
}

func TestCompareAntisymmetry(t *testing.T) {
	uuids := []UUID{
		{},
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("12345678-90ab-cdef-1234-567890abcdef"),
		MustParse("80000000-0000-0000-0000-000000000000"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
	for i, a := range uuids {
		for j, b := range uuids {
			ab, ba := Compare(a, b), Compare(b, a)
			if ab != -ba {
				t.Errorf("antisymmetry violated: Compare(%d, %d) = %d, Compare(%d, %d) = %d", i, j, ab, j, i, ba)
			}
		}
	}
}

func TestCompareNilMinimumAndMaxUpperBound(t *testing.T) {
	nilUUID := UUID{} // 16 zero bytes: the minimum value.
	maxUUID := UUID{  // 16 0xff bytes: the maximum value, no separate API constant.
		0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
		0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
	}
	sample := []UUID{
		nilUUID,
		maxUUID,
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("12345678-90ab-cdef-1234-567890abcdef"),
		MustParse("80000000-0000-0000-0000-000000000000"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
	for _, u := range sample {
		if got := Compare(nilUUID, u); got > 0 {
			t.Errorf("Compare(nil, %v) = %d, want <= 0 (nil is the minimum)", u, got)
		}
		if got := Compare(maxUUID, u); got < 0 {
			t.Errorf("Compare(max, %v) = %d, want >= 0 (max is the maximum)", u, got)
		}
	}
	if got := Compare(nilUUID, maxUUID); got != -1 {
		t.Errorf("Compare(nil, max) = %d, want -1", got)
	}
	if got := Compare(maxUUID, nilUUID); got != 1 {
		t.Errorf("Compare(max, nil) = %d, want 1", got)
	}
}

func TestCompareTransitivity(t *testing.T) {
	uuids := []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("00000000-0000-0000-0000-00000000ffff"),
		MustParse("12345678-90ab-cdef-1234-567890abcdef"),
		MustParse("80000000-0000-0000-0000-000000000000"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
	for i, a := range uuids {
		for j, b := range uuids {
			if Compare(a, b) > 0 {
				continue
			}
			for k, c := range uuids {
				if Compare(b, c) <= 0 && Compare(a, c) > 0 {
					t.Errorf("transitivity violated: Compare(%d, %d) <= 0 and Compare(%d, %d) <= 0, but Compare(%d, %d) > 0", i, j, j, k, i, k)
				}
			}
		}
	}
}

func TestCompareAsSortComparator(t *testing.T) {
	got := []UUID{
		MustParse("12345678-90ab-cdef-1234-567890abcdef"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("00000000-0000-0000-0000-000000000000"),
	}
	want := []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("12345678-90ab-cdef-1234-567890abcdef"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
	sort.Slice(got, func(i, j int) bool { return Compare(got[i], got[j]) < 0 })
	for i := range got {
		if got[i] != want[i] {
			t.Fatalf("sort order mismatch at %d: got %v, want %v", i, got[i], want[i])
		}
	}
}

func TestCompareDoesNotModifyInputs(t *testing.T) {
	a := MustParse("12345678-90ab-cdef-1234-567890abcdef")
	b := MustParse("87654321-00ab-cdef-1234-567890abcdef")
	aBefore, bBefore := a, b

	Compare(a, b)
	Compare(b, a)
	Compare(a, a)

	if a != aBefore {
		t.Errorf("Compare modified a: %v -> %v", aBefore, a)
	}
	if b != bBefore {
		t.Errorf("Compare modified b: %v -> %v", bBefore, b)
	}
}

func TestCompareDoesNotChangeString(t *testing.T) {
	a := MustParse("12345678-90ab-cdef-1234-567890abcdef")
	b := MustParse("87654321-00ab-cdef-1234-567890abcdef")
	aStr, bStr := a.String(), b.String()

	Compare(a, b)
	Compare(b, a)

	if got := a.String(); got != aStr {
		t.Errorf("Compare changed String representation of a: %q -> %q", aStr, got)
	}
	if got := b.String(); got != bStr {
		t.Errorf("Compare changed String representation of b: %q -> %q", bStr, got)
	}
}
