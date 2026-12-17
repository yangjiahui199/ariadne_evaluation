// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"bytes"
	"sort"
	"testing"
)

// uuidBytes returns a UUID with every byte set to fill, then the byte-index
// overrides applied. Samples are built from raw byte values so the tests
// verify byte-wise unsigned ordering over the full 16 bytes, not
// canonical-string ordering or version/timestamp semantics.
func uuidBytes(fill byte, overrides map[int]byte) UUID {
	var u UUID
	for i := range u {
		u[i] = fill
	}
	for i, v := range overrides {
		u[i] = v
	}
	return u
}

func TestCompare(t *testing.T) {
	tests := []struct {
		name   string
		a, b   UUID
		wantAB int
	}{
		{
			name:   "equal",
			a:      uuidBytes(0x00, nil),
			b:      uuidBytes(0x00, nil),
			wantAB: 0,
		},
		{
			name:   "first_byte_a_less",
			a:      uuidBytes(0x00, nil),
			b:      uuidBytes(0x00, map[int]byte{0: 0x01}),
			wantAB: -1,
		},
		{
			name:   "first_byte_a_greater_unsigned",
			a:      uuidBytes(0x00, map[int]byte{0: 0x80}),
			b:      uuidBytes(0x00, map[int]byte{0: 0x7f}),
			wantAB: 1,
		},
		{
			name:   "middle_byte_1_a_less",
			a:      uuidBytes(0x00, nil),
			b:      uuidBytes(0x00, map[int]byte{1: 0x01}),
			wantAB: -1,
		},
		{
			name:   "middle_byte_7_a_greater",
			a:      uuidBytes(0x00, map[int]byte{7: 0x01}),
			b:      uuidBytes(0x00, nil),
			wantAB: 1,
		},
		{
			// The first difference at byte 14 decides -1 even though a's later
			// byte 15 (0xff) is greater than b's (0x00): only the first
			// differing byte determines the result.
			name:   "middle_byte_14_ignores_later_byte",
			a:      uuidBytes(0x00, map[int]byte{15: 0xff}),
			b:      uuidBytes(0x00, map[int]byte{14: 0x01}),
			wantAB: -1,
		},
		{
			name:   "last_byte_a_less",
			a:      uuidBytes(0xff, map[int]byte{15: 0xfe}),
			b:      uuidBytes(0xff, nil),
			wantAB: -1,
		},
		{
			name:   "last_byte_a_greater",
			a:      uuidBytes(0xff, nil),
			b:      uuidBytes(0xff, map[int]byte{15: 0xfe}),
			wantAB: 1,
		},
		{
			// The 16th byte (index 15) is compared as an unsigned value, so
			// 0x80 > 0x7f rather than the reverse a signed interpretation
			// would give.
			name:   "last_byte_unsigned_0x80_gt_0x7f",
			a:      uuidBytes(0x00, map[int]byte{15: 0x80}),
			b:      uuidBytes(0x00, map[int]byte{15: 0x7f}),
			wantAB: 1,
		},
		{
			// Byte 6's high nibble is the version field (0x40 = v4, 0x10 = v1).
			// The raw byte value decides the order; no version or timestamp
			// interpretation is applied.
			name:   "version_nibble_raw_order",
			a:      uuidBytes(0x00, map[int]byte{6: 0x40}),
			b:      uuidBytes(0x00, map[int]byte{6: 0x10}),
			wantAB: 1,
		},
		{
			// Byte 8's high bits are the variant field (0x80 = RFC 4122,
			// 0x00 = NCS). They are compared as raw bytes, not masked away.
			name:   "variant_bits_raw_order",
			a:      uuidBytes(0x00, map[int]byte{8: 0x80}),
			b:      uuidBytes(0x00, nil),
			wantAB: 1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			// Snapshot the inputs so the test can verify Compare is a pure
			// function: it must leave the 16-byte value and the String form
			// unchanged.
			aBefore := tt.a
			bBefore := tt.b
			aStrBefore := tt.a.String()
			bStrBefore := tt.b.String()

			if got := Compare(tt.a, tt.b); got != tt.wantAB {
				t.Errorf("Compare(a, b) = %d, want %d", got, tt.wantAB)
			}
			if got := Compare(tt.b, tt.a); got != -tt.wantAB {
				t.Errorf("Compare(b, a) = %d, want %d", got, -tt.wantAB)
			}
			// Antisymmetry also requires each UUID to compare equal to itself.
			if got := Compare(tt.a, tt.a); got != 0 {
				t.Errorf("Compare(a, a) = %d, want 0", got)
			}
			if got := Compare(tt.b, tt.b); got != 0 {
				t.Errorf("Compare(b, b) = %d, want 0", got)
			}

			// Pure function: the inputs must not be modified.
			if tt.a != aBefore || tt.b != bBefore {
				t.Errorf("Compare mutated its inputs: a=%v (was %v), b=%v (was %v)", tt.a, aBefore, tt.b, bBefore)
			}
			if got := tt.a.String(); got != aStrBefore {
				t.Errorf("Compare changed a's String form: %q -> %q", aStrBefore, got)
			}
			if got := tt.b.String(); got != bStrBefore {
				t.Errorf("Compare changed b's String form: %q -> %q", bStrBefore, got)
			}
		})
	}
}

// TestCompareTransitive verifies the comparator is transitive: a strictly
// ascending chain built from raw bytes must stay ordered under Compare, so
// Compare(x, y) < 0 whenever x precedes y in the chain.
func TestCompareTransitive(t *testing.T) {
	// The chain ascends lexicographically. It crosses the signed 0x7f/0x80
	// boundary at the first byte and then advances to later bytes, exercising
	// unsigned comparison and multiple byte positions in one order relation.
	chain := []UUID{
		uuidBytes(0x00, nil),                   // 00 00 ... 00
		uuidBytes(0x00, map[int]byte{0: 0x01}), // 01 00 ... 00
		uuidBytes(0x00, map[int]byte{0: 0x7f}), // 7f 00 ... 00
		uuidBytes(0x00, map[int]byte{0: 0x80}), // 80 00 ... 00
		uuidBytes(0x00, map[int]byte{0: 0xff}), // ff 00 ... 00
		uuidBytes(0xff, nil),                   // ff ff ... ff
	}
	for i := range chain {
		for j := i + 1; j < len(chain); j++ {
			if got := Compare(chain[i], chain[j]); got >= 0 {
				t.Errorf("Compare(chain[%d], chain[%d]) = %d, want < 0", i, j, got)
			}
			if got := Compare(chain[j], chain[i]); got <= 0 {
				t.Errorf("Compare(chain[%d], chain[%d]) = %d, want > 0", j, i, got)
			}
		}
	}
}

// TestCompareSortIntegration verifies Compare works as a sort comparator:
// sorting a set of UUIDs with Compare yields the same ascending order as
// sorting by the raw 16-byte unsigned lexicographic value. The reference order
// is computed independently with bytes.Compare over the byte slices, so this
// test does not depend on the Compare implementation it exercises.
func TestCompareSortIntegration(t *testing.T) {
	// A deliberately shuffled sample that exercises the first byte, a middle
	// byte, the last byte, and the 0x7f/0x80 unsigned boundary.
	samples := []UUID{
		uuidBytes(0xff, nil),                    // ff ff ... ff
		uuidBytes(0x00, map[int]byte{0: 0x01}),  // 01 00 ... 00
		uuidBytes(0x00, nil),                    // 00 00 ... 00
		uuidBytes(0x00, map[int]byte{15: 0x80}), // 00 ... 00 80
		uuidBytes(0x00, map[int]byte{0: 0x80}),  // 80 00 ... 00
		uuidBytes(0x80, nil),                    // 80 80 ... 80
		uuidBytes(0x00, map[int]byte{14: 0x01}), // 00 ... 01 00
		uuidBytes(0x00, map[int]byte{0: 0x7f}),  // 7f 00 ... 00
	}

	// Reference ascending order by the raw 16-byte unsigned lexicographic
	// value, computed independently of Compare.
	want := append([]UUID(nil), samples...)
	sort.Slice(want, func(i, j int) bool {
		return bytes.Compare(want[i][:], want[j][:]) < 0
	})

	// Actual order using Compare as the sort comparator.
	got := append([]UUID(nil), samples...)
	sort.Slice(got, func(i, j int) bool {
		return Compare(got[i], got[j]) < 0
	})

	if len(got) != len(want) {
		t.Fatalf("sorted length = %d, want %d", len(got), len(want))
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("sorted[%d] = %v, want %v", i, got[i], want[i])
		}
	}
	// The sorted result must be strictly ascending under Compare itself.
	for i := 1; i < len(got); i++ {
		if c := Compare(got[i-1], got[i]); c >= 0 {
			t.Errorf("Compare(sorted[%d], sorted[%d]) = %d, want < 0", i-1, i, c)
		}
	}
}
