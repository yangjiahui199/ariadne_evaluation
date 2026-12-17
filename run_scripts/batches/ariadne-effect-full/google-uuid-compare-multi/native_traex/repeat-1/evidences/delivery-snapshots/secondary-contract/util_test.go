// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

func TestCompare(t *testing.T) {
	a := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
	b := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
	if got := Compare(a, b); got != 0 {
		t.Errorf("Compare(%s, %s) = %d, want 0", a, b, got)
	}
	if got := Compare(Nil, Nil); got != 0 {
		t.Errorf("Compare(Nil, Nil) = %d, want 0", got)
	}
	if got := Compare(a, a); got != 0 {
		t.Errorf("Compare(a, a) = %d, want 0", got)
	}

	less := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
	greater := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a")
	if got := Compare(less, greater); got != -1 {
		t.Errorf("Compare(%s, %s) = %d, want -1", less, greater, got)
	}
	if got := Compare(greater, less); got != 1 {
		t.Errorf("Compare(%s, %s) = %d, want 1", greater, less, got)
	}

	// A difference in an earlier byte dominates a difference in a later byte.
	early := MustParse("00000000-0000-0000-0000-0000000000ff")
	late := MustParse("00000000-0000-0000-0000-ff0000000000")
	if got := Compare(early, late); got != -1 {
		t.Errorf("Compare(%s, %s) = %d, want -1", early, late, got)
	}
	if got := Compare(late, early); got != 1 {
		t.Errorf("Compare(%s, %s) = %d, want 1", late, early, got)
	}
}

func TestCompareLexicographic(t *testing.T) {
	// Compare must order by raw bytes, not by textual representation or
	// version semantics.
	inputs := []string{
		"00000000-0000-0000-0000-000000000000",
		"f47ac10b-58cc-0372-8567-0e02b2c3d479",
		"f47ac10b-58cc-0372-8567-0e02b2c3d47a",
		"ffffffff-ffff-ffff-ffff-ffffffffffff",
	}
	for i := 0; i < len(inputs); i++ {
		for j := 0; j < len(inputs); j++ {
			a := MustParse(inputs[i])
			b := MustParse(inputs[j])
			got := Compare(a, b)
			var want int
			switch {
			case i < j:
				want = -1
			case i > j:
				want = 1
			default:
				want = 0
			}
			if got != want {
				t.Errorf("Compare(%s, %s) = %d, want %d", a, b, got, want)
			}
		}
	}
}

func TestCompareByteByByte(t *testing.T) {
	// Cases pin down the byte-wise semantics of Compare:
	//   - the first differing byte decides the result,
	//   - the final (16th) byte participates in the comparison,
	//   - bytes are compared as unsigned values (0x80 > 0x7f),
	//   - ordering follows raw bytes, not version or timestamp bits.
	cases := []struct {
		a, b string
		want int
	}{
		// Difference only in the last byte still yields an ordering.
		{"00000000-0000-0000-0000-000000000000", "00000000-0000-0000-0000-000000000001", -1},
		{"00000000-0000-0000-0000-000000000001", "00000000-0000-0000-0000-000000000000", 1},

		// The first differing byte dominates every later byte.
		{"00000000-0000-0000-0000-0000000000ff", "00000000-0000-0000-0000-ff0000000000", -1},
		{"ff000000-0000-0000-0000-000000000000", "00000000-ffff-ffff-ffff-ffffffffffff", 1},

		// Bytes compare unsigned: 0x80 sorts after 0x7f (not -128 < 127).
		{"7fffffff-ffff-ffff-ffff-ffffffffffff", "80000000-0000-0000-0000-000000000000", -1},
		{"80000000-0000-0000-0000-000000000000", "7fffffff-ffff-ffff-ffff-ffffffffffff", 1},
		{"00000000-0000-0000-0000-00000000007f", "00000000-0000-0000-0000-000000000080", -1},

		// Ordering follows raw bytes, not the version nibble (byte 6, high
		// nibble): a version-15 UUID sorts before a version-1 UUID when its
		// leading byte is smaller.
		{"00000000-0000-f000-0000-000000000000", "f0000000-0000-1000-0000-000000000000", -1},
		{"f0000000-0000-1000-0000-000000000000", "00000000-0000-f000-0000-000000000000", 1},
	}
	for _, tc := range cases {
		a := MustParse(tc.a)
		b := MustParse(tc.b)
		if got := Compare(a, b); got != tc.want {
			t.Errorf("Compare(%s, %s) = %d, want %d", a, b, got, tc.want)
		}
	}
}
