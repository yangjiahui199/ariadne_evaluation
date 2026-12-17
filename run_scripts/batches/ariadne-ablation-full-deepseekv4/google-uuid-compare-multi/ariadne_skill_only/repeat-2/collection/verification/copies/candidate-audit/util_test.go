// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"sort"
	"testing"
)

func TestCompare(t *testing.T) {
	testCases := []struct {
		name string
		a, b UUID
		want int
	}{
		{
			name: "equal",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 0,
		},
		{
			name: "less",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a"),
			want: -1,
		},
		{
			name: "greater",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 1,
		},
		{
			name: "first-byte-less",
			a:    MustParse("047ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: -1,
		},
		{
			name: "first-byte-greater",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("047ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 1,
		},
		{
			// 0x80 (128) is greater than 0x7f (127) when bytes are
			// compared as unsigned values; a signed comparison would
			// treat 0x80 as -128 and get the wrong answer.
			name: "unsigned-high-byte",
			a:    MustParse("807ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("7f7ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 1,
		},
		{
			name: "last-byte-unsigned",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d4ff"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47f"),
			want: 1,
		},
		{
			// a has version 1 and b has version 5, but the first byte
			// differs: raw byte order (0xf4 > 0x04) must decide, not
			// the version bits.
			name: "version-bits-ignored",
			a:    MustParse("f47ac10b-58cc-1172-8567-0e02b2c3d479"),
			b:    MustParse("047ac10b-58cc-5172-8567-0e02b2c3d479"),
			want: 1,
		},
	}

	for _, tc := range testCases {
		t.Run(tc.name, func(t *testing.T) {
			if got := Compare(tc.a, tc.b); got != tc.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tc.a, tc.b, got, tc.want)
			}
		})
	}
}

// compareTestUUIDs returns a small, deterministic set of UUIDs in ascending
// bytewise lexicographic order.
func compareTestUUIDs() []UUID {
	return []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("047ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("807ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
}

func TestCompareAntisymmetric(t *testing.T) {
	uuids := compareTestUUIDs()
	for _, a := range uuids {
		for _, b := range uuids {
			if got := Compare(a, b); got != -Compare(b, a) {
				t.Errorf("Compare(%v, %v) = %d, -Compare(%v, %v) = %d",
					a, b, got, b, a, -Compare(b, a))
			}
		}
	}
}

func TestCompareTransitive(t *testing.T) {
	uuids := compareTestUUIDs()
	for _, a := range uuids {
		for _, b := range uuids {
			for _, c := range uuids {
				if Compare(a, b) <= 0 && Compare(b, c) <= 0 {
					if got := Compare(a, c); got > 0 {
						t.Errorf("transitivity violated: Compare(%v,%v)=%d, Compare(%v,%v)=%d, Compare(%v,%v)=%d",
							a, b, Compare(a, b), b, c, Compare(b, c), a, c, got)
					}
				}
			}
		}
	}
}

func TestCompareSort(t *testing.T) {
	sorted := compareTestUUIDs()
	input := make([]UUID, len(sorted))
	for i := range input {
		input[i] = sorted[len(sorted)-1-i]
	}

	sort.Slice(input, func(i, j int) bool {
		return Compare(input[i], input[j]) < 0
	})

	for i := range sorted {
		if input[i] != sorted[i] {
			t.Fatalf("sorted[%d] = %v, want %v", i, input[i], sorted[i])
		}
	}
}

func TestCompareNoSideEffect(t *testing.T) {
	uuids := compareTestUUIDs()
	before := make([]UUID, len(uuids))
	beforeStrings := make([]string, len(uuids))
	for i, u := range uuids {
		before[i] = u
		beforeStrings[i] = u.String()
	}

	// Exercise Compare across every ordered pair, including self.
	for _, a := range uuids {
		for _, b := range uuids {
			Compare(a, b)
		}
	}

	for i, u := range uuids {
		if u != before[i] {
			t.Errorf("Compare mutated UUID %d: got %v, want %v", i, u, before[i])
		}
		if s := u.String(); s != beforeStrings[i] {
			t.Errorf("String() changed for UUID %d: got %q, want %q", i, s, beforeStrings[i])
		}
	}
}

// TestCompareRegression covers the five scenarios required for uuid.Compare:
// equal, first differing byte, tail difference, reverse comparison, and
// sorting integration.
func TestCompareRegression(t *testing.T) {
	cases := []struct {
		name string
		a, b UUID
		want int
	}{
		{
			name: "equal",
			a:    MustParse("123e4567-e89b-12d3-a456-426614174000"),
			b:    MustParse("123e4567-e89b-12d3-a456-426614174000"),
			want: 0,
		},
		{
			name: "first-differing-byte-less",
			a:    MustParse("047ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: -1,
		},
		{
			name: "first-differing-byte-greater",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("047ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 1,
		},
		{
			name: "tail-differs",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a"),
			want: -1,
		},
		{
			name: "reverse",
			a:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a"),
			b:    MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			want: 1,
		},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if got := Compare(tc.a, tc.b); got != tc.want {
				t.Fatalf("Compare(%v, %v) = %d, want %d", tc.a, tc.b, got, tc.want)
			}
		})
	}

	t.Run("sort-integration", func(t *testing.T) {
		sorted := compareTestUUIDs()
		input := make([]UUID, len(sorted))
		for i := range input {
			input[i] = sorted[len(sorted)-1-i]
		}

		sort.Slice(input, func(i, j int) bool {
			return Compare(input[i], input[j]) < 0
		})

		for i := range sorted {
			if input[i] != sorted[i] {
				t.Fatalf("sorted[%d] = %v, want %v", i, input[i], sorted[i])
			}
		}
	})
}
