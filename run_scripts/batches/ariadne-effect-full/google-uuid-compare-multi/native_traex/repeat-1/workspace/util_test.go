// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"sort"
	"testing"
)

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

func TestCompareOrderingProperties(t *testing.T) {
	inputs := []string{
		"00000000-0000-0000-0000-000000000000",
		"00000000-0000-0000-0000-000000000001",
		"00000000-0000-f000-0000-000000000000",
		"7fffffff-ffff-ffff-ffff-ffffffffffff",
		"80000000-0000-0000-0000-000000000000",
		"f0000000-0000-1000-0000-000000000000",
		"f47ac10b-58cc-0372-8567-0e02b2c3d479",
		"ffffffff-ffff-ffff-ffff-ffffffffffff",
	}
	uuids := make([]UUID, len(inputs))
	for i, s := range inputs {
		uuids[i] = MustParse(s)
	}

	// Antisymmetry: Compare(a, b) == -Compare(b, a) for every pair.
	for _, a := range uuids {
		for _, b := range uuids {
			ab := Compare(a, b)
			ba := Compare(b, a)
			if ab != -ba {
				t.Errorf("antisymmetry violated: Compare(%s, %s) = %d, Compare(%s, %s) = %d",
					a, b, ab, b, a, ba)
			}
		}
	}

	// Transitivity: Compare(a, b) < 0 && Compare(b, c) < 0 implies
	// Compare(a, c) < 0 for every triple.
	for _, a := range uuids {
		for _, b := range uuids {
			for _, c := range uuids {
				if Compare(a, b) < 0 && Compare(b, c) < 0 && Compare(a, c) >= 0 {
					t.Errorf("transitivity violated for %s < %s < %s", a, b, c)
				}
			}
		}
	}
}

func TestCompareSorting(t *testing.T) {
	input := []string{
		"ffffffff-ffff-ffff-ffff-ffffffffffff",
		"00000000-0000-0000-0000-000000000001",
		"f47ac10b-58cc-0372-8567-0e02b2c3d479",
		"00000000-0000-0000-0000-000000000000",
		"80000000-0000-0000-0000-000000000000",
		"7fffffff-ffff-ffff-ffff-ffffffffffff",
		"f0000000-0000-1000-0000-000000000000",
		"00000000-0000-f000-0000-000000000000",
	}
	got := make([]UUID, len(input))
	for i, s := range input {
		got[i] = MustParse(s)
	}

	// Snapshot the original byte values and String representations before
	// sorting so we can prove sorting does not mutate either.
	origValues := make([]UUID, len(got))
	copy(origValues, got)
	origStrings := make([]string, len(got))
	for i, u := range got {
		origStrings[i] = u.String()
	}

	sort.Slice(got, func(i, j int) bool { return Compare(got[i], got[j]) < 0 })

	// Result must be in raw-byte lexicographic order.
	want := []string{
		"00000000-0000-0000-0000-000000000000",
		"00000000-0000-0000-0000-000000000001",
		"00000000-0000-f000-0000-000000000000",
		"7fffffff-ffff-ffff-ffff-ffffffffffff",
		"80000000-0000-0000-0000-000000000000",
		"f0000000-0000-1000-0000-000000000000",
		"f47ac10b-58cc-0372-8567-0e02b2c3d479",
		"ffffffff-ffff-ffff-ffff-ffffffffffff",
	}
	for i, s := range want {
		if got[i].String() != s {
			t.Errorf("sort result[%d] = %s, want %s", i, got[i], s)
		}
	}

	// The multiset of UUID values is unchanged: sorting only reorders.
	sort.Slice(origValues, func(i, j int) bool { return Compare(origValues[i], origValues[j]) < 0 })
	for i := range origValues {
		if got[i] != origValues[i] {
			t.Errorf("UUID value changed by sort: got %s, want %s", got[i], origValues[i])
		}
	}

	// The multiset of String representations is unchanged.
	sort.Strings(origStrings)
	var gotStrings []string
	for _, u := range got {
		gotStrings = append(gotStrings, u.String())
	}
	sort.Strings(gotStrings)
	for i := range origStrings {
		if gotStrings[i] != origStrings[i] {
			t.Errorf("String representation changed by sort: got %q, want %q", gotStrings[i], origStrings[i])
		}
	}
}

func TestCompareRegression(t *testing.T) {
	// Regression coverage for the public Compare function. Every case is
	// checked in both directions so reverse comparison is always exercised.
	cases := []struct {
		name string
		a, b string
		want int // Compare(a, b)
	}{
		{"equal", "f47ac10b-58cc-0372-8567-0e02b2c3d479", "f47ac10b-58cc-0372-8567-0e02b2c3d479", 0},
		{"nil equal", "00000000-0000-0000-0000-000000000000", "00000000-0000-0000-0000-000000000000", 0},
		{"first byte differs", "00000000-0000-0000-0000-000000000000", "10000000-0000-0000-0000-000000000000", -1},
		{"first differing byte dominates", "00000000-0000-0000-0000-0000000000ff", "00000000-0000-0000-0000-ff0000000000", -1},
		{"tail differs", "00000000-0000-0000-0000-000000000000", "00000000-0000-0000-0000-000000000001", -1},
	}
	for _, tc := range cases {
		a := MustParse(tc.a)
		b := MustParse(tc.b)
		if got := Compare(a, b); got != tc.want {
			t.Errorf("%s: Compare(%s, %s) = %d, want %d", tc.name, a, b, got, tc.want)
		}
		// Reverse comparison must negate the forward result.
		if got, want := Compare(b, a), -tc.want; got != want {
			t.Errorf("%s reverse: Compare(%s, %s) = %d, want %d", tc.name, b, a, got, want)
		}
	}

	// Sorting integration: sort.Slice with Compare must produce byte order.
	got := []UUID{
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("00000000-0000-0000-0000-000000000000"),
	}
	sort.Slice(got, func(i, j int) bool { return Compare(got[i], got[j]) < 0 })
	want := []string{
		"00000000-0000-0000-0000-000000000000",
		"00000000-0000-0000-0000-000000000001",
		"ffffffff-ffff-ffff-ffff-ffffffffffff",
	}
	for i := range want {
		if got[i].String() != want[i] {
			t.Errorf("sort integration[%d] = %s, want %s", i, got[i], want[i])
		}
	}
}
