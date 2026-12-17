// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"sort"
	"testing"
)

func TestCompare(t *testing.T) {
	var allOnes UUID
	for i := range allOnes {
		allOnes[i] = 0xff
	}

	firstByteDiff := UUID{0x01}
	lastByteDiff := UUID{15: 0x01}

	tests := []struct {
		name string
		a, b UUID
		want int
	}{
		{"equal-nil", Nil, Nil, 0},
		{"equal-same-value", MustParse("f47ac10b-58cc-4372-0567-0e02b2c3d479"), MustParse("f47ac10b-58cc-4372-0567-0e02b2c3d479"), 0},
		{"less-first-byte", Nil, firstByteDiff, -1},
		{"greater-first-byte", firstByteDiff, Nil, 1},
		{"less-last-byte", Nil, lastByteDiff, -1},
		{"greater-last-byte", lastByteDiff, Nil, 1},
		{"less-prefix-same-later-diff", UUID{0x00, 0x01}, UUID{0x00, 0x02}, -1},
		{"less-nil-vs-all-ones", Nil, allOnes, -1},
		{"greater-all-ones-vs-nil", allOnes, Nil, 1},
		// 0x80 (128) must sort after 0x00, proving each byte is compared as
		// an unsigned value rather than a signed 8-bit integer.
		{"less-high-bit-first-byte", UUID{0x00}, UUID{0x80}, -1},
		{"greater-high-bit-first-byte", UUID{0x80}, UUID{0x00}, 1},
		{"less-high-bit-last-byte", UUID{15: 0x00}, UUID{15: 0x80}, -1},
		// Only the first differing byte decides; larger later bytes do not
		// override an earlier difference.
		{"first-differing-byte-decides", UUID{0x01, 0x00}, UUID{0x02, 0xff}, -1},
		// The whole 16-byte sequence participates: when bytes 0-14 are equal
		// and only the 16th byte differs, that byte decides.
		{"sixteenth-byte-decides", UUID{14: 0xab, 15: 0x00}, UUID{14: 0xab, 15: 0x01}, -1},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			if rev := Compare(tt.b, tt.a); rev != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d (antisymmetry)", tt.b, tt.a, rev, -tt.want)
			}
		})
	}
}

// TestCompareIgnoresVersionVariantTimestamp verifies that Compare orders UUIDs
// solely by their raw 16-byte sequence, without interpreting the embedded
// version nibble, variant bits, or timestamp fields.
func TestCompareIgnoresVersionVariantTimestamp(t *testing.T) {
	tests := []struct {
		name string
		a, b UUID
		want int
	}{
		{
			// The version is the high nibble of byte 6. a carries version 6
			// and b carries version 1, but a's first byte is smaller, so raw
			// byte order wins over the version nibble.
			name: "byte-order-beats-version",
			a:    UUID{0x00, 0, 0, 0, 0, 0, 0x60},
			b:    UUID{0x01, 0, 0, 0, 0, 0, 0x10},
			want: -1,
		},
		{
			// The variant is the top bits of byte 8. a carries the RFC 4122
			// variant (10xx) and b carries the NCS variant (0xxx), but a's
			// first byte is smaller, so raw byte order wins over the variant
			// bits.
			name: "byte-order-beats-variant",
			a:    UUID{0x00, 0, 0, 0, 0, 0, 0, 0, 0x80},
			b:    UUID{0x01, 0, 0, 0, 0, 0, 0, 0, 0x00},
			want: -1,
		},
		{
			// Timestamp fields occupy bytes 0-7 for version 1. When those
			// bytes are equal the comparison continues into the clock
			// sequence and node bytes, proving Compare is not a
			// timestamp-only ordering.
			name: "continues-past-timestamp",
			a:    UUID{10: 0x00},
			b:    UUID{10: 0x01},
			want: -1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			if rev := Compare(tt.b, tt.a); rev != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d (antisymmetry)", tt.b, tt.a, rev, -tt.want)
			}
		})
	}
}

// compareTestSet returns a representative set of UUID values used to exercise
// the ordering properties of Compare. It spans the full byte range, equal and
// non-equal values, first-byte and last-byte differences, and the 0x80 high
// bit so that unsigned comparison is exercised.
func compareTestSet() []UUID {
	var allOnes UUID
	for i := range allOnes {
		allOnes[i] = 0xff
	}
	return []UUID{
		Nil,
		allOnes,
		{0x01},
		{0x80},
		{0x00, 0x01},
		{0x00, 0x02},
		{0x01, 0x00},
		{0x02, 0xff},
		{14: 0xab, 15: 0x00},
		{14: 0xab, 15: 0x01},
		{15: 0x01},
		MustParse("f47ac10b-58cc-4372-0567-0e02b2c3d479"),
	}
}

// TestCompareAntisymmetric verifies that Compare is antisymmetric over the
// representative test set: Compare(a, b) == -Compare(b, a) for every pair, and
// Compare(a, b) == 0 if and only if a and b have identical underlying bytes.
func TestCompareAntisymmetric(t *testing.T) {
	uuids := compareTestSet()
	for _, a := range uuids {
		for _, b := range uuids {
			ab := Compare(a, b)
			ba := Compare(b, a)
			if ab != -ba {
				t.Errorf("Compare(%v, %v) = %d but Compare(%v, %v) = %d: not antisymmetric", a, b, ab, b, a, ba)
			}
			if (ab == 0) != (a == b) {
				t.Errorf("Compare(%v, %v) = %d: zero result must match byte equality (%t)", a, b, ab, a == b)
			}
		}
	}
}

// TestCompareTransitive verifies that Compare is transitive over the
// representative test set: if Compare(a, b) <= 0 and Compare(b, c) <= 0 then
// Compare(a, c) <= 0, and equality is transitive (if both comparisons are zero
// then the third is zero too).
func TestCompareTransitive(t *testing.T) {
	uuids := compareTestSet()
	for _, a := range uuids {
		for _, b := range uuids {
			for _, c := range uuids {
				ab := Compare(a, b)
				bc := Compare(b, c)
				ac := Compare(a, c)
				if ab <= 0 && bc <= 0 && ac > 0 {
					t.Errorf("Compare not transitive: Compare(%v, %v) = %d, Compare(%v, %v) = %d, but Compare(%v, %v) = %d", a, b, ab, b, c, bc, a, c, ac)
				}
				if ab == 0 && bc == 0 && ac != 0 {
					t.Errorf("equality not transitive: Compare(%v, %v) = %d, Compare(%v, %v) = %d, but Compare(%v, %v) = %d", a, b, ab, b, c, bc, a, c, ac)
				}
			}
		}
	}
}

// TestCompareNonMutating verifies that Compare is a pure function: calling it,
// in either argument order, must not modify the underlying 16 bytes of either
// operand and must not change either operand's String() representation.
func TestCompareNonMutating(t *testing.T) {
	uuids := compareTestSet()
	for _, a := range uuids {
		for _, b := range uuids {
			aBefore, bBefore := a, b
			aStr, bStr := a.String(), b.String()

			Compare(a, b)
			Compare(b, a)

			if a != aBefore {
				t.Errorf("Compare(%v, %v) modified a: was %v, now %v", aBefore, bBefore, aBefore, a)
			}
			if b != bBefore {
				t.Errorf("Compare(%v, %v) modified b: was %v, now %v", aBefore, bBefore, bBefore, b)
			}
			if got := a.String(); got != aStr {
				t.Errorf("Compare(%v, %v) changed a.String(): was %q, now %q", aBefore, bBefore, aStr, got)
			}
			if got := b.String(); got != bStr {
				t.Errorf("Compare(%v, %v) changed b.String(): was %q, now %q", aBefore, bBefore, bStr, got)
			}
		}
	}
}

// TestCompareRegressionScenarios explicitly covers the five regression scenarios
// for Compare: equal values, the first differing byte, a trailing difference,
// reverse comparison, and sorting integration via sort.Slice.
func TestCompareRegressionScenarios(t *testing.T) {
	sample := MustParse("f47ac10b-58cc-4372-0567-0e02b2c3d479")

	t.Run("equal", func(t *testing.T) {
		if got := Compare(Nil, Nil); got != 0 {
			t.Errorf("Compare(Nil, Nil) = %d, want 0", got)
		}
		if got := Compare(sample, sample); got != 0 {
			t.Errorf("Compare(sample, sample) = %d, want 0", got)
		}
		// Two distinct values with identical bytes must still compare equal.
		if got := Compare(sample, MustParse("f47ac10b-58cc-4372-0567-0e02b2c3d479")); got != 0 {
			t.Errorf("Compare(sample, re-parsed sample) = %d, want 0", got)
		}
	})

	t.Run("first-differing-byte", func(t *testing.T) {
		// Only the first differing byte decides: a's second byte (0xff) is
		// larger than b's (0x00), but b's first byte is larger, so a < b.
		a := UUID{0x01, 0xff}
		b := UUID{0x02, 0x00}
		if got := Compare(a, b); got != -1 {
			t.Errorf("Compare(%v, %v) = %d, want -1", a, b, got)
		}
	})

	t.Run("tail-differing", func(t *testing.T) {
		// Bytes 0-14 are equal; only the final (16th) byte differs.
		a := UUID{14: 0xab, 15: 0x00}
		b := UUID{14: 0xab, 15: 0x01}
		if got := Compare(a, b); got != -1 {
			t.Errorf("Compare(%v, %v) = %d, want -1", a, b, got)
		}
	})

	t.Run("reverse-comparison", func(t *testing.T) {
		a := UUID{0x10, 0x20}
		b := UUID{0x10, 0x21}
		forward := Compare(a, b)
		reverse := Compare(b, a)
		if forward != -1 {
			t.Errorf("Compare(%v, %v) = %d, want -1", a, b, forward)
		}
		if reverse != 1 {
			t.Errorf("Compare(%v, %v) = %d, want 1", b, a, reverse)
		}
		if reverse != -forward {
			t.Errorf("Compare(%v, %v) = %d, want %d (antisymmetry)", b, a, reverse, -forward)
		}
	})

	t.Run("sorting-integration", func(t *testing.T) {
		got := []UUID{
			{0x80},
			sample,
			{15: 0x01},
			Nil,
			{0x00, 0x02},
			{0x01},
			{0x00, 0x01},
		}
		// Byte-wise unsigned lexicographic order, ascending.
		want := []UUID{
			Nil,
			{15: 0x01},
			{0x00, 0x01},
			{0x00, 0x02},
			{0x01},
			{0x80},
			sample,
		}
		sort.Slice(got, func(i, j int) bool { return Compare(got[i], got[j]) < 0 })
		if len(got) != len(want) {
			t.Fatalf("sorted length = %d, want %d", len(got), len(want))
		}
		for i := range want {
			if Compare(got[i], want[i]) != 0 {
				t.Errorf("sorted[%d] = %v, want %v", i, got[i], want[i])
			}
		}
	})
}
