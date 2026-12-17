// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"bytes"
	"sort"
	"testing"
)

func TestCompare(t *testing.T) {
	base := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")

	cases := []struct {
		name string
		a, b UUID
		want int
	}{
		// Equality.
		{"equal_same", base, base, 0},
		{"equal_reparsed", base, MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"), 0},
		{"equal_nil", Nil, Nil, 0},

		// The sign is decided by the first differing byte; later bytes do not
		// affect it. a[0]=0x02 > b[0]=0x01 even though a[1]=0x00 < b[1]=0xff.
		{"less_first_byte", Nil, UUID{0x01}, -1},
		{"greater_first_byte", UUID{0x01}, Nil, 1},
		{"sign_first_diff_ignores_later", UUID{0x02, 0x00}, UUID{0x01, 0xff}, 1},

		// A difference in the middle of the byte sequence decides the sign.
		{"less_middle_byte", UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x00}, UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x01}, -1},
		{"greater_middle_byte", UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x01}, UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x00}, 1},

		// The last byte (index 15) participates in the comparison: the two
		// values below differ only in their final byte.
		{"less_last_byte", MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d478"), base, -1},
		{"greater_last_byte", base, MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d478"), 1},

		// Bytes are compared as unsigned values (0..255): the high bit is not
		// a sign bit, so 0x00 < 0xff and 0x80 > 0x7f at the same position.
		{"unsigned_00_lt_ff", UUID{0xaa, 0x00}, UUID{0xaa, 0xff}, -1},
		{"unsigned_80_gt_7f", UUID{0xaa, 0x80}, UUID{0xaa, 0x7f}, 1},

		// Byte-wise ordering, not version or timestamp ordering: byte 0 is
		// compared first, so a lower leading byte sorts earlier even when its
		// version nibble (byte 6 high nibble) is higher.
		{"bytewise_not_version", UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x50}, UUID{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10}, -1},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if got := Compare(tc.a, tc.b); got != tc.want {
				t.Fatalf("Compare(%s, %s) = %d, want %d", tc.a, tc.b, got, tc.want)
			}
		})
	}
}

func TestCompareMatchesBytesCompare(t *testing.T) {
	uuids := []UUID{
		Nil,
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
		UUID{0x00, 0x01},
		UUID{0xff},
		UUID{0x80},
		UUID{0x7f},
	}
	for i, a := range uuids {
		for j, b := range uuids {
			if got, want := Compare(a, b), bytes.Compare(a[:], b[:]); got != want {
				t.Fatalf("Compare(uuids[%d], uuids[%d]) = %d, want %d", i, j, got, want)
			}
		}
	}
}

// sign reduces an int to -1, 0, or +1.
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

// comparatorUUIDs is a diverse, pairwise-distinct set of UUIDs spanning all
// 16 bytes and the sign-relevant boundaries 0x00/0x7f/0x80/0xff.
func comparatorUUIDs() []UUID {
	return []UUID{
		Nil,
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d478"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
		UUID{0x00, 0x01},
		UUID{0xff},
		UUID{0x80},
		UUID{0x7f},
		UUID{0x7f, 0xff},
		UUID{0x80, 0x00},
		UUID{0x02, 0x00},
		UUID{0x01, 0xff},
	}
}

func TestCompareAntisymmetric(t *testing.T) {
	uuids := comparatorUUIDs()
	for i, a := range uuids {
		for j, b := range uuids {
			ab, ba := Compare(a, b), Compare(b, a)
			if got, want := sign(ab), -sign(ba); got != want {
				t.Fatalf("antisymmetry violated for uuids[%d], uuids[%d]: sign(Compare(a,b))=%d, -sign(Compare(b,a))=%d", i, j, got, want)
			}
			if (ab == 0) != (ba == 0) {
				t.Fatalf("zero symmetry violated for uuids[%d], uuids[%d]: Compare(a,b)=%d, Compare(b,a)=%d", i, j, ab, ba)
			}
		}
	}
}

func TestCompareTransitive(t *testing.T) {
	uuids := comparatorUUIDs()
	for i, a := range uuids {
		for j, b := range uuids {
			for k, c := range uuids {
				if Compare(a, b) <= 0 && Compare(b, c) <= 0 {
					if got := Compare(a, c); got > 0 {
						t.Fatalf("transitivity violated for uuids[%d] <= uuids[%d] <= uuids[%d]: Compare(a,c)=%d", i, j, k, got)
					}
				}
			}
		}
	}
}

func TestCompareDoesNotModify(t *testing.T) {
	uuids := comparatorUUIDs()
	for i, a := range uuids {
		for j, b := range uuids {
			aBefore, bBefore := a, b
			Compare(a, b)
			if a != aBefore {
				t.Fatalf("Compare modified first operand uuids[%d]: %v -> %v", i, aBefore, a)
			}
			if b != bBefore {
				t.Fatalf("Compare modified second operand uuids[%d]: %v -> %v", j, bBefore, b)
			}
		}
	}
}

func TestComparePreservesString(t *testing.T) {
	uuids := comparatorUUIDs()
	for i, a := range uuids {
		for j, b := range uuids {
			aStr, bStr := a.String(), b.String()
			Compare(a, b)
			if got := a.String(); got != aStr {
				t.Fatalf("Compare changed String of first operand uuids[%d]: %q -> %q", i, aStr, got)
			}
			if got := b.String(); got != bStr {
				t.Fatalf("Compare changed String of second operand uuids[%d]: %q -> %q", j, bStr, got)
			}
		}
	}
}

func TestCompareAsSortComparator(t *testing.T) {
	uuids := comparatorUUIDs()

	// Start from the reverse of the input order so the sort actually reorders.
	got := make([]UUID, len(uuids))
	for i := range uuids {
		got[i] = uuids[len(uuids)-1-i]
	}
	sort.Slice(got, func(i, j int) bool { return Compare(got[i], got[j]) < 0 })
	for i := 1; i < len(got); i++ {
		if Compare(got[i-1], got[i]) > 0 {
			t.Fatalf("sort.Slice with Compare produced out-of-order pair at %d: %s > %s", i-1, got[i-1], got[i])
		}
	}

	// The order must match a byte-wise reference sort.
	want := make([]UUID, len(uuids))
	for i := range uuids {
		want[i] = uuids[len(uuids)-1-i]
	}
	sort.Slice(want, func(i, j int) bool { return bytes.Compare(want[i][:], want[j][:]) < 0 })
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("sort order mismatch at %d: got %s, want %s", i, got[i], want[i])
		}
	}
}
