// Copyright 2016 Google Inc.  All rights reserved.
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
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%s, %s) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareFirstDifferingByte(t *testing.T) {
	// The first byte that differs decides the result; later byte differences
	// must not affect it. In both cases the last byte differs in the opposite
	// direction from the first differing byte (byte index 8).
	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "first difference decides less",
			a:    UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x00, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0xff},
			b:    UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x01, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x00},
			want: -1,
		},
		{
			name: "first difference decides greater",
			a:    UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x01, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x00},
			b:    UUID{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x00, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0xff},
			want: 1,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%x, %x) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareLastByte(t *testing.T) {
	// All 16 bytes participate. When the first 15 bytes are equal, the 16th
	// (last) byte decides the result.
	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "last byte decides less",
			a:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x00},
			b:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x01},
			want: -1,
		},
		{
			name: "last byte decides greater",
			a:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0xff},
			b:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x00},
			want: 1,
		},
		{
			name: "all bytes equal",
			a:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x7f},
			b:    UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x7f},
			want: 0,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%x, %x) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareUnsignedBytes(t *testing.T) {
	// Each byte is compared as an unsigned 8-bit value, so 0x80..0xFF are
	// greater than 0x00..0x7F, and ordering within 0x80..0xFF is numeric.
	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "0x80 greater than 0x7f",
			a:    UUID{0x80},
			b:    UUID{0x7f},
			want: 1,
		},
		{
			name: "0xff greater than 0x00",
			a:    UUID{0xff},
			b:    UUID{0x00},
			want: 1,
		},
		{
			name: "0x80 less than 0xff",
			a:    UUID{0x80},
			b:    UUID{0xff},
			want: -1,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%x, %x) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareIgnoresVersionAndTimeSemantics(t *testing.T) {
	// Compare treats the 16 bytes as opaque data. A difference in the version
	// nibble (high nibble of byte 6) or in the version-1 timestamp bytes
	// (bytes 0-7) is an ordinary byte difference decided in lexicographic
	// order, not by version or time semantics.
	tests := []struct {
		name string
		a    UUID
		b    UUID
		want int
	}{
		{
			name: "version nibble v1 vs v4",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: -1,
		},
		{
			name: "version nibble v4 vs v1",
			a:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
		{
			name: "timestamp byte difference",
			a:    UUID{0x9e, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			b:    UUID{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
			want: 1,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%x, %x) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareAntisymmetric(t *testing.T) {
	// Compare is antisymmetric: for any a, b, Compare(a, b) == -Compare(b, a),
	// and Compare(a, a) == 0.
	uuids := []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a"),
		MustParse("12345678-1234-5678-1234-567812345678"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
	}
	for _, a := range uuids {
		if got := Compare(a, a); got != 0 {
			t.Errorf("Compare(%s, %s) = %d, want 0", a, a, got)
		}
		for _, b := range uuids {
			ab := Compare(a, b)
			ba := Compare(b, a)
			if ab != -ba {
				t.Errorf("Compare(%s, %s) = %d, Compare(%s, %s) = %d; want antisymmetric", a, b, ab, b, a, ba)
			}
		}
	}
}

func TestCompareTransitiveTotalOrder(t *testing.T) {
	// Compare is transitive and forms a total order, so it can be used as a
	// normal sort comparator.
	a := MustParse("00000000-0000-0000-0000-000000000000")
	b := MustParse("00000000-0000-0000-0000-000000000001")
	c := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")

	if got := Compare(a, b); got != -1 {
		t.Errorf("Compare(a, b) = %d, want -1", got)
	}
	if got := Compare(b, c); got != -1 {
		t.Errorf("Compare(b, c) = %d, want -1", got)
	}
	if got := Compare(a, c); got != -1 {
		t.Errorf("Compare(a, c) = %d, want -1", got)
	}
	if got := Compare(b, a); got != 1 {
		t.Errorf("Compare(b, a) = %d, want 1", got)
	}
	if got := Compare(c, b); got != 1 {
		t.Errorf("Compare(c, b) = %d, want 1", got)
	}
	if got := Compare(c, a); got != 1 {
		t.Errorf("Compare(c, a) = %d, want 1", got)
	}

	uuids := []UUID{
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a"),
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
		MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
		MustParse("12345678-1234-5678-1234-567812345678"),
		MustParse("00000000-0000-0000-0000-000000000001"),
	}
	sort.Slice(uuids, func(i, j int) bool {
		return Compare(uuids[i], uuids[j]) < 0
	})
	for i := 1; i < len(uuids); i++ {
		if got := Compare(uuids[i-1], uuids[i]); got > 0 {
			t.Errorf("sorted order not non-decreasing at %d: Compare(%s, %s) = %d", i-1, uuids[i-1], uuids[i], got)
		}
	}
}

func TestCompareDoesNotMutate(t *testing.T) {
	// Compare must not modify its inputs: the 16-byte values and the String
	// representations of a and b stay unchanged across calls.
	a := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
	b := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a")

	aBytes := a
	bBytes := b
	aStr := a.String()
	bStr := b.String()

	Compare(a, b)
	Compare(b, a)
	Compare(a, a)

	if a != aBytes {
		t.Errorf("Compare mutated a: before %x, after %x", aBytes, a)
	}
	if b != bBytes {
		t.Errorf("Compare mutated b: before %x, after %x", bBytes, b)
	}
	if got := a.String(); got != aStr {
		t.Errorf("Compare changed a.String(): before %q, after %q", aStr, got)
	}
	if got := b.String(); got != bStr {
		t.Errorf("Compare changed b.String(): before %q, after %q", bStr, got)
	}
}

// TestCompareRegressionFiveScenarios covers the five required regression
// scenarios for the public Compare(a, b UUID) int function: equality, the
// first differing byte deciding the result, a difference only in the last
// byte, reverse comparison, and use as an ordinary UUID sort comparator.
func TestCompareRegressionFiveScenarios(t *testing.T) {
	t.Run("equal returns zero", func(t *testing.T) {
		a := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
		b := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
		if got := Compare(a, b); got != 0 {
			t.Errorf("Compare(%s, %s) = %d, want 0", a, b, got)
		}
	})

	t.Run("first differing byte decides", func(t *testing.T) {
		// The first differing byte is at index 3. The last byte differs in the
		// opposite direction, but must not affect the result.
		a := UUID{0x00, 0x01, 0x02, 0x00, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0xff}
		b := UUID{0x00, 0x01, 0x02, 0x01, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x00}
		if got := Compare(a, b); got != -1 {
			t.Errorf("Compare(%x, %x) = %d, want -1", a, b, got)
		}
		if got := Compare(b, a); got != 1 {
			t.Errorf("Compare(%x, %x) = %d, want 1", b, a, got)
		}
	})

	t.Run("tail differs in last byte", func(t *testing.T) {
		// The first 15 bytes are equal; only the 16th (last) byte differs.
		a := UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x00}
		b := UUID{0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x01}
		if got := Compare(a, b); got != -1 {
			t.Errorf("Compare(%x, %x) = %d, want -1", a, b, got)
		}
		if got := Compare(b, a); got != 1 {
			t.Errorf("Compare(%x, %x) = %d, want 1", b, a, got)
		}
	})

	t.Run("reverse comparison", func(t *testing.T) {
		a := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479")
		b := MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a")
		if got := Compare(a, b); got != -1 {
			t.Errorf("Compare(%s, %s) = %d, want -1", a, b, got)
		}
		if got := Compare(b, a); got != 1 {
			t.Errorf("Compare(%s, %s) = %d, want 1", b, a, got)
		}
	})

	t.Run("sort integration", func(t *testing.T) {
		uuids := []UUID{
			MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d47a"),
			MustParse("00000000-0000-0000-0000-000000000000"),
			MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff"),
			MustParse("f47ac10b-58cc-0372-8567-0e02b2c3d479"),
			MustParse("12345678-1234-5678-1234-567812345678"),
			MustParse("00000000-0000-0000-0000-000000000001"),
		}
		sort.Slice(uuids, func(i, j int) bool {
			return Compare(uuids[i], uuids[j]) < 0
		})
		for i := 1; i < len(uuids); i++ {
			if got := Compare(uuids[i-1], uuids[i]); got > 0 {
				t.Errorf("sorted order not non-decreasing at %d: Compare(%s, %s) = %d", i-1, uuids[i-1], uuids[i], got)
			}
		}
	})
}
