// Copyright 2024 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"fmt"
	"sort"
	"testing"
)

func TestCompare(t *testing.T) {
	low := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	high := UUID{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff}
	last := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01}

	// first01 sorts after first00RestFF even though every later byte of first01
	// (0x00) is smaller than the matching byte of first00RestFF (0xff): the first
	// differing byte decides the result.
	first01 := UUID{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	first00RestFF := UUID{0x00, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff}

	// Bytes are compared unsigned: 0x80 > 0x7f > 0x00.
	byte80 := UUID{0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	byte7f := UUID{0x7f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}

	// Both carry version 4 (uuid[6] >> 4 == 4), but differ only in the low nibble
	// of the same byte. Byte-wise comparison still orders them by the raw byte,
	// so ordering is not derived from version semantics.
	ver40 := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	ver4f := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x4f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}

	// Byte 8 is the variant/clk_seq_hi region, outside the version 1 timestamp
	// fields (bytes 0-7). A difference there still affects ordering.
	node80 := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}

	tests := []struct {
		name string
		a, b UUID
		want int
	}{
		{"equal", low, low, 0},
		{"self", high, high, 0},
		{"less", low, high, -1},
		{"greater", high, low, 1},
		{"differs in last byte", low, last, -1},
		{"first byte decides over later larger bytes", first01, first00RestFF, 1},
		{"unsigned 0x80 greater than 0x7f", byte80, byte7f, 1},
		{"unsigned 0x7f greater than 0x00", byte7f, low, 1},
		{"unsigned 0x00 less than 0x80", low, byte80, -1},
		{"same version orders by raw byte", ver40, ver4f, -1},
		{"byte after timestamp region participates", low, node80, -1},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := Compare(tt.a, tt.b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
			// Compare must be antisymmetric.
			if got := Compare(tt.b, tt.a); got != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", tt.b, tt.a, got, -tt.want)
			}
		})
	}
}

func TestCompareSortComparator(t *testing.T) {
	// Deterministic set of distinct UUIDs listed in ascending byte-wise order.
	ascending := []UUID{
		{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
		{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01},
		{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x02},
		{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
		{0x7f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
		{0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
		{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff},
	}

	// Antisymmetry: Compare(a, b) == -Compare(b, a) for every ordered pair,
	// and equal UUIDs compare to zero.
	for i, a := range ascending {
		for j, b := range ascending {
			if ab, ba := Compare(a, b), Compare(b, a); ab != -ba {
				t.Errorf("antisymmetry violated for pair (%d,%d): Compare = %d, reverse = %d", i, j, ab, ba)
			}
			if a == b && Compare(a, b) != 0 {
				t.Errorf("equal UUIDs (%d,%d) compared non-zero: %d", i, j, Compare(a, b))
			}
		}
	}

	// Transitivity: a < b and b < c implies a < c for every ordered triple.
	for i, a := range ascending {
		for j, b := range ascending {
			for k, c := range ascending {
				if Compare(a, b) < 0 && Compare(b, c) < 0 && Compare(a, c) >= 0 {
					t.Errorf("transitivity violated for triple (%d,%d,%d)", i, j, k)
				}
			}
		}
	}

	// As a sort comparator, Compare must order a shuffled (here reversed) slice
	// back into ascending order.
	reversed := make([]UUID, len(ascending))
	for i := range ascending {
		reversed[i] = ascending[len(ascending)-1-i]
	}
	sort.SliceStable(reversed, func(i, j int) bool {
		return Compare(reversed[i], reversed[j]) < 0
	})
	for i := range reversed {
		if reversed[i] != ascending[i] {
			t.Fatalf("sort produced wrong element at index %d: got %v, want %v", i, reversed[i], ascending[i])
		}
	}
	for i := 1; i < len(reversed); i++ {
		if Compare(reversed[i-1], reversed[i]) >= 0 {
			t.Errorf("adjacent pair (%d,%d) not strictly ascending", i-1, i)
		}
	}

	// Compare must not modify either UUID or change its String representation.
	a := UUID{0x12, 0x34, 0x56, 0x78, 0x9a, 0xbc, 0xde, 0xf0, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88}
	b := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01}
	aBefore, bBefore := a, b
	aStr, bStr := a.String(), b.String()
	Compare(a, b)
	if a != aBefore || b != bBefore {
		t.Errorf("Compare mutated its inputs: a %v -> %v, b %v -> %v", aBefore, a, bBefore, b)
	}
	if a.String() != aStr || b.String() != bStr {
		t.Errorf("Compare changed String representation: a %q -> %q, b %q -> %q", aStr, a.String(), bStr, b.String())
	}
}

// TestCompareRegression pins the acceptance criteria for Compare so the
// behavior is covered by `go test -count=1 ./...`: equality, first differing
// byte decides, trailing (last byte) difference, reverse ordering, and
// integration with sort.
func TestCompareRegression(t *testing.T) {
	zero := UUID{}
	one := UUID{0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01}
	firstFF := UUID{0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	first00RestFF := UUID{0x00, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff}
	high := UUID{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff}

	// Equality: identical values compare to zero.
	if got := Compare(zero, zero); got != 0 {
		t.Errorf("Compare(zero, zero) = %d, want 0", got)
	}
	if got := Compare(high, high); got != 0 {
		t.Errorf("Compare(high, high) = %d, want 0", got)
	}

	// First differing byte decides the result even though every later byte of
	// firstFF is smaller than the matching byte of first00RestFF.
	if got := Compare(firstFF, first00RestFF); got != 1 {
		t.Errorf("Compare(firstFF, first00RestFF) = %d, want 1", got)
	}

	// Trailing difference: the last byte participates in the comparison.
	if got := Compare(zero, one); got != -1 {
		t.Errorf("Compare(zero, one) = %d, want -1", got)
	}

	// Reverse ordering negates the result.
	if got := Compare(one, zero); got != 1 {
		t.Errorf("Compare(one, zero) = %d, want 1", got)
	}

	// Sort integration: a reversed list sorts back into ascending order.
	values := []UUID{high, firstFF, one, first00RestFF, zero}
	sort.Slice(values, func(i, j int) bool {
		return Compare(values[i], values[j]) < 0
	})
	want := []UUID{zero, one, first00RestFF, firstFF, high}
	for i := range values {
		if values[i] != want[i] {
			t.Errorf("sort order mismatch at index %d: got %v, want %v", i, values[i], want[i])
		}
	}
}

// ExampleCompare demonstrates the -1/0/+1 result of comparing UUIDs by their
// raw 16 bytes, where ordering differs only after the time-like leading bytes.
func ExampleCompare() {
	a := MustParse("6ba7b810-9dad-11d1-80b4-00c04fd430c8")
	b := MustParse("6ba7b811-9dad-11d1-80b4-00c04fd430c8")
	fmt.Println(Compare(a, b))
	fmt.Println(Compare(b, a))
	fmt.Println(Compare(a, a))
	// Output:
	// -1
	// 1
	// 0
}
