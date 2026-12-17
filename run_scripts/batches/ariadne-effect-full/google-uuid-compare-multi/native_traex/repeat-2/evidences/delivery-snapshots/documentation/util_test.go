// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"reflect"
	"sort"
	"testing"
)

func TestCompare(t *testing.T) {
	tests := []struct {
		name string
		a, b string
		want int
	}{
		{
			name: "equal",
			a:    "00000000-0000-0000-0000-000000000000",
			b:    "00000000-0000-0000-0000-000000000000",
			want: 0,
		},
		{
			name: "first differing byte decides order",
			a:    "00000000-0000-0000-0000-000000000000",
			b:    "01000000-0000-0000-0000-000000000000",
			want: -1,
		},
		{
			name: "first differing byte decides order reverse",
			a:    "02000000-0000-0000-0000-000000000000",
			b:    "01000000-0000-0000-0000-000000000000",
			want: 1,
		},
		{
			name: "last byte participates in comparison",
			a:    "00000000-0000-0000-0000-000000000000",
			b:    "00000000-0000-0000-0000-000000000001",
			want: -1,
		},
		{
			name: "last byte participates in comparison reverse",
			a:    "00000000-0000-0000-0000-000000000010",
			b:    "00000000-0000-0000-0000-00000000000f",
			want: 1,
		},
		{
			// 0x80 (128) must sort after 0x7f (127), so bytes are
			// compared as unsigned values, not signed int8.
			name: "bytes compare as unsigned high bit",
			a:    "00000000-0000-0000-0000-000000000080",
			b:    "00000000-0000-0000-0000-00000000007f",
			want: 1,
		},
		{
			name: "bytes compare as unsigned max",
			a:    "00000000-0000-0000-0000-0000000000ff",
			b:    "00000000-0000-0000-0000-000000000000",
			want: 1,
		},
		{
			// The version 4 UUID (0x40 in byte 6) sorts before the
			// version 1 UUID (0x10 in byte 6) because the first byte
			// (0x01 < 0x02) decides the result, not the version nibble.
			name: "ordering is byte order not version order",
			a:    "01000000-0000-4000-8000-000000000000",
			b:    "02000000-0000-1000-8000-000000000000",
			want: -1,
		},
		{
			// Two v1 UUIDs share identical timestamp bytes (0-7) and
			// differ only in the node field (bytes 10-15). The last byte
			// decides the result, so comparison is not time ordering.
			name: "ordering is byte order not time order",
			a:    "00000000-0000-1000-8000-000000000000",
			b:    "00000000-0000-1000-8000-000000000001",
			want: -1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			a, b := MustParse(tt.a), MustParse(tt.b)
			if got := Compare(a, b); got != tt.want {
				t.Errorf("Compare(%s, %s) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareLexicographic(t *testing.T) {
	// Listed in ascending lexicographic (byte-wise) order.
	uuids := []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("00000000-0000-0000-0000-00000000000f"),
		MustParse("00000000-0000-0000-0000-000000000010"),
		MustParse("00000000-0000-0000-0000-000000000100"),
		MustParse("00000000-0000-0000-0000-000000010000"),
		MustParse("00000000-0000-0000-0000-000001000000"),
		MustParse("00000000-0000-0000-0000-000100000000"),
		MustParse("00000000-0000-0000-0000-010000000000"),
		MustParse("00000000-0000-0000-0001-000000000000"),
		MustParse("00000000-0000-0000-0100-000000000000"),
		MustParse("00000000-0000-0001-0000-000000000000"),
		MustParse("00000000-0000-0100-0000-000000000000"),
		MustParse("00000000-0001-0000-0000-000000000000"),
		MustParse("00000000-0100-0000-0000-000000000000"),
		MustParse("00000001-0000-0000-0000-000000000000"),
		MustParse("10000000-0000-0000-0000-000000000000"),
	}

	for i, a := range uuids {
		for j, b := range uuids {
			got := Compare(a, b)
			want := 0
			if i < j {
				want = -1
			} else if i > j {
				want = 1
			}
			if got != want {
				t.Errorf("Compare(%s, %s) = %d, want %d", a, b, got, want)
			}
		}
	}
}

// testUUIDs returns a diverse set of distinct UUIDs used by the comparator
// property tests.
func testUUIDs() []UUID {
	return []UUID{
		MustParse("f47ac10b-58cc-4372-a567-0e02b2c3d479"),
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("01000000-0000-4000-8000-000000000000"),
		MustParse("02000000-0000-1000-8000-000000000000"),
		MustParse("00000000-0000-1000-8000-000000000001"),
		MustParse("00000000-0000-0000-0000-000000000080"),
		MustParse("6ba7b810-9dad-11d1-80b4-00c04fd430c8"),
	}
}

func TestCompareSort(t *testing.T) {
	uuids := testUUIDs()
	want := make([]string, len(uuids))
	for i, u := range uuids {
		want[i] = u.String()
	}

	sort.Slice(uuids, func(i, j int) bool {
		return Compare(uuids[i], uuids[j]) < 0
	})

	for i := 0; i < len(uuids)-1; i++ {
		if got := Compare(uuids[i], uuids[i+1]); got > 0 {
			t.Errorf("uuids not sorted at %d: Compare(%s, %s) = %d", i, uuids[i], uuids[i+1], got)
		}
	}

	// Sorting must not modify any UUID value or its string form: the sorted
	// UUIDs' strings must remain the same multiset as the originals.
	sort.Strings(want)
	got := make([]string, len(uuids))
	for i, u := range uuids {
		got[i] = u.String()
	}
	if !reflect.DeepEqual(got, want) {
		t.Errorf("sort changed UUID values or their string form:\n got %v\nwant %v", got, want)
	}
}

func TestCompareAntisymmetric(t *testing.T) {
	uuids := testUUIDs()
	for _, a := range uuids {
		for _, b := range uuids {
			if ab, ba := Compare(a, b), Compare(b, a); ab != -ba {
				t.Errorf("Compare(%s, %s) = %d, Compare(%s, %s) = %d, want antisymmetric", a, b, ab, b, a, ba)
			}
		}
	}
}

func TestCompareTransitive(t *testing.T) {
	uuids := testUUIDs()
	for _, a := range uuids {
		for _, b := range uuids {
			for _, c := range uuids {
				if Compare(a, b) < 0 && Compare(b, c) < 0 && Compare(a, c) >= 0 {
					t.Errorf("not transitive: %s < %s < %s but Compare(%s, %s) = %d", a, b, c, a, c, Compare(a, c))
				}
				if Compare(a, b) == 0 && Compare(b, c) == 0 && Compare(a, c) != 0 {
					t.Errorf("equality not transitive: %s == %s == %s but Compare(%s, %s) = %d", a, b, c, a, c, Compare(a, c))
				}
			}
		}
	}
}

func TestCompareDoesNotModify(t *testing.T) {
	a := MustParse("f47ac10b-58cc-4372-a567-0e02b2c3d479")
	b := MustParse("00000000-0000-0000-0000-000000000000")
	as, bs := a.String(), b.String()
	Compare(a, b)
	if a.String() != as || b.String() != bs {
		t.Errorf("Compare modified its arguments: got (%s, %s), want (%s, %s)", a, b, as, bs)
	}
}

// TestCompareRegression locks in the Compare contract: equal values compare
// equal, the first differing byte decides the result, the final byte is the
// last position considered, and reversing the operands negates the result.
func TestCompareRegression(t *testing.T) {
	// Bounds are expressed as raw byte values without relying on another API
	// constant: Nil is 16 zero bytes and its upper bound is 16 0xff bytes.
	nilUUID := UUID{}
	maxUUID := UUID{
		0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
		0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
	}

	cases := []struct {
		name string
		a, b UUID
		want int
	}{
		{"equal nil", nilUUID, nilUUID, 0},
		{"equal max", maxUUID, maxUUID, 0},
		{"first differing byte", nilUUID, MustParse("01000000-0000-0000-0000-000000000000"), -1},
		{"tail last byte", nilUUID, MustParse("00000000-0000-0000-0000-000000000001"), -1},
		{"tail last byte reverse", MustParse("00000000-0000-0000-0000-000000000010"), MustParse("00000000-0000-0000-0000-00000000000f"), 1},
		{"nil vs max", nilUUID, maxUUID, -1},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if got := Compare(tc.a, tc.b); got != tc.want {
				t.Errorf("Compare(%s, %s) = %d, want %d", tc.a, tc.b, got, tc.want)
			}
			if rev := Compare(tc.b, tc.a); rev != -tc.want {
				t.Errorf("Compare(%s, %s) = %d, want %d (reversed operands)", tc.b, tc.a, rev, -tc.want)
			}
		})
	}
}

// TestCompareRegressionSort uses Compare directly as the sort comparator and
// verifies the result is fully ordered.
func TestCompareRegressionSort(t *testing.T) {
	uuids := []UUID{
		MustParse("6ba7b810-9dad-11d1-80b4-00c04fd430c8"),
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("f47ac10b-58cc-4372-a567-0e02b2c3d479"),
		MustParse("00000000-0000-0000-0000-000000000080"),
	}
	sort.Slice(uuids, func(i, j int) bool { return Compare(uuids[i], uuids[j]) < 0 })
	for i := 0; i+1 < len(uuids); i++ {
		if Compare(uuids[i], uuids[i+1]) > 0 {
			t.Fatalf("not sorted at %d: %s > %s", i, uuids[i], uuids[i+1])
		}
	}
}
